"""Offline tests for DNSE thread-local HTTP session reuse in liquidity scale-out."""
from __future__ import annotations

import hashlib
import http.client
import json
import ssl
import threading
import types
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
from requests.packages.urllib3 import exceptions as u3_exc  # urllib3 via requests (not a declared dependency)

from stocklookup_core.acquisition import dnse_bulk_market_data as bulk
from stocklookup_core.research.market_wide_current_liquidity_research import content_identity
from tools import run_market_wide_current_liquidity_research as liquidity


class _FakeResponse:
    def __init__(self, status_code: int, payload=None, text: str = "", headers=None) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.headers = {} if headers is None else headers

    def json(self):
        if self._payload is None:
            raise ValueError("no json body")
        return self._payload


def _fixture_response(url: str, params: dict) -> _FakeResponse:
    path = urlsplit(url).path
    if path.endswith("/trades/latest"):
        symbol = path.split("/")[2]
        if symbol == "ERR1":
            raise requests.exceptions.ConnectionError("simulated transport failure")
        if symbol == "REJ1":
            return _FakeResponse(429, {"message": "rate limited"}, headers={"Retry-After": "1"})
        return _FakeResponse(
            200,
            {
                "trades": [
                    {
                        "boardId": "G1",
                        "time": "2026-12-21 14:59:00",
                        "matchPrice": 25.5,
                        "matchQtty": 1000,
                        "avgPrice": 25.2,
                        "totalVolumeTraded": 50000,
                        "grossTradeAmount": 1260000000,
                    }
                ]
            },
        )
    if path == "/price/ohlc":
        symbol = params.get("symbol")
        if symbol == "INC1":
            return _FakeResponse(200, {"t": [], "v": []})
        if symbol == "REJ1":
            return _FakeResponse(500, {"message": "server error"})
        return _FakeResponse(200, {"t": [1797811200], "v": [50000]})
    return _FakeResponse(404, {"message": "unknown"})


def _write_snapshot(tmp_path: Path, symbols: list[str]) -> Path:
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(
            {
                "snapshot_identity": "p3f9b:test_reuse_v1",
                "records": {sym: {"symbol": sym} for sym in symbols},
            }
        ),
        encoding="utf-8",
    )
    return snapshot


def _patch_creds(monkeypatch) -> None:
    monkeypatch.setattr(liquidity.dnse_secrets_env, "ensure_credentials_loaded", lambda: None)
    monkeypatch.setattr(liquidity, "credentials_for_request", lambda: ("test-key", "test-secret"))


def _read_tree_bytes(root: Path) -> dict[Path, bytes]:
    return {p.relative_to(root): p.read_bytes() for p in sorted(root.rglob("*.json"))}


def test_pooled_and_plain_paths_produce_byte_identical_batches_and_artifact(tmp_path, monkeypatch):
    _patch_creds(monkeypatch)
    symbols = ["AAA", "BBB", "CCC", "ERR1", "INC1", "REJ1", "ZZZ"]
    snapshot = _write_snapshot(tmp_path, symbols)

    plain_calls = []
    plain_lock = threading.Lock()

    def plain_get(url, *, params, headers, timeout):
        with plain_lock:
            plain_calls.append((url, dict(params), set(headers.keys()), timeout))
        return _fixture_response(url, params)

    pooled_calls = []
    pooled_lock = threading.Lock()
    created_sessions = []

    class _TrackingFakeSession:
        def __init__(self) -> None:
            self.closed = False
            self.call_count = 0

        def get(self, url, *, params, headers, timeout):
            assert not self.closed
            self.call_count += 1
            with pooled_lock:
                pooled_calls.append((url, dict(params), set(headers.keys()), timeout))
            return _fixture_response(url, params)

        def close(self) -> None:
            self.closed = True

    def make_session():
        sess = _TrackingFakeSession()
        created_sessions.append(sess)
        return sess

    baseline_dir = tmp_path / "baseline"
    pooled_dir = tmp_path / "pooled"

    liquidity.all_batches(snapshot, baseline_dir, 3, "2026-12-21", 2, request_get=plain_get)
    liquidity.all_batches(snapshot, pooled_dir, 3, "2026-12-21", 2, session_factory=make_session)

    baseline_files = _read_tree_bytes(baseline_dir)
    pooled_files = _read_tree_bytes(pooled_dir)
    assert set(baseline_files.keys()) == {
        Path("batches/batch-000.json"),
        Path("batches/batch-001.json"),
        Path("batches/batch-002.json"),
        Path("market_wide_current_liquidity_research_artifact.json"),
    }
    assert baseline_files == pooled_files

    for rel, b_bytes in baseline_files.items():
        assert hashlib.sha256(b_bytes).hexdigest() == hashlib.sha256(pooled_files[rel]).hexdigest()

    baseline_artifact = json.loads(
        baseline_files[Path("market_wide_current_liquidity_research_artifact.json")].decode("utf-8")
    )
    pooled_artifact = json.loads(
        pooled_files[Path("market_wide_current_liquidity_research_artifact.json")].decode("utf-8")
    )
    assert baseline_artifact["artifact_identity"] == pooled_artifact["artifact_identity"]
    assert baseline_artifact["artifact_sha256"] == pooled_artifact["artifact_sha256"]
    assert content_identity(pooled_artifact)["artifact_sha256"] == pooled_artifact["artifact_sha256"]

    # Same request count, URLs, params, header names, and timeouts; zero extra retries.
    assert len(plain_calls) == len(symbols) * 2
    assert len(pooled_calls) == len(symbols) * 2
    assert sorted(plain_calls, key=lambda x: (x[0], sorted(x[1].items()))) == sorted(
        pooled_calls, key=lambda x: (x[0], sorted(x[1].items()))
    )
    for _url, _params, header_keys, timeout in pooled_calls:
        assert header_keys == {"Date", "X-Signature", "x-api-key", "version"}
        assert timeout == (5.0, 15.0)

    # Pooled sessions were reused across batches and cleanly closed.
    assert 1 <= len(created_sessions) <= 2
    assert sum(s.call_count for s in created_sessions) == len(symbols) * 2
    assert all(s.closed for s in created_sessions)


@pytest.mark.parametrize(
    "exc_factory",
    [
        lambda: requests.exceptions.ConnectionError("Remote end closed connection; secret=s3cr3t"),
        lambda: requests.exceptions.ConnectionError(
            u3_exc.ProtocolError("Connection aborted.", http.client.RemoteDisconnected("closed; secret=s3cr3t"))
        ),
        lambda: requests.exceptions.SSLError(
            u3_exc.MaxRetryError(
                None,
                "/trades/latest",
                reason=u3_exc.SSLError(ssl.SSLEOFError(8, "EOF occurred in violation of protocol; secret=s3cr3t")),
            )
        ),
        lambda: requests.exceptions.SSLError("certificate verify failed; secret=s3cr3t"),
        lambda: requests.exceptions.ChunkedEncodingError("IncompleteRead; secret=s3cr3t"),
        lambda: requests.exceptions.ReadTimeout("read timed out; secret=s3cr3t"),
        lambda: requests.exceptions.ConnectTimeout("connect timed out; secret=s3cr3t"),
        lambda: ConnectionResetError("connection reset on reused idle socket; secret=s3cr3t"),
        lambda: TimeoutError("socket timed out; secret=s3cr3t"),
    ],
)
def test_session_exception_classified_identically_to_requests_get(monkeypatch, exc_factory):
    plain_attempts = []
    session_attempts = []

    def fake_requests_get(*_args, **_kwargs):
        plain_attempts.append(1)
        raise exc_factory()

    monkeypatch.setattr(requests, "get", fake_requests_get)
    old_result = bulk.fetch_capability_raw(
        "trades_latest", api_key="k", api_secret="s3cr3t", symbol="VNM", query={}
    )

    class _FailingSession:
        def __init__(self) -> None:
            self.closed = False

        def get(self, *_args, **_kwargs):
            session_attempts.append(1)
            raise exc_factory()

        def close(self) -> None:
            self.closed = True

    created = []

    def factory():
        sess = _FailingSession()
        created.append(sess)
        return sess

    with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1, session_factory=factory) as pool:
        new_result = bulk.fetch_capability_raw(
            "trades_latest",
            api_key="k",
            api_secret="s3cr3t",
            symbol="VNM",
            query={},
            request_get=pool,
        )

    # First call on a fresh session is never a reused socket, so zero retries happen.
    assert len(plain_attempts) == 1
    assert len(session_attempts) == 1
    assert old_result["ok"] is False
    assert new_result["ok"] is False
    assert new_result["error_code"] == old_result["error_code"]
    assert bulk.is_retryable(new_result) is bulk.is_retryable(old_result) is True
    assert liquidity._norm(new_result) == liquidity._norm(old_result)
    assert "s3cr3t" not in json.dumps(new_result)
    assert len(created) == 1 and created[0].closed


def test_sessions_closed_after_normal_and_failed_runs(tmp_path, monkeypatch):
    _patch_creds(monkeypatch)
    created: list[object] = []

    class _ClosableSession:
        def __init__(self) -> None:
            self.closed = False

        def get(self, url, *, params, headers, timeout):
            return _fixture_response(url, params)

        def close(self) -> None:
            self.closed = True

    def factory():
        sess = _ClosableSession()
        created.append(sess)
        return sess

    # 1. Context manager closes all worker sessions and rejects post-close calls.
    with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1, session_factory=factory) as pool:
        with ThreadPoolExecutor(max_workers=3) as ex:
            list(ex.map(lambda _: pool.session(), range(12)))
    assert 1 <= len(created) <= 3
    assert all(s.closed for s in created)
    with pytest.raises(RuntimeError, match="SESSION_POOL_CLOSED"):
        pool.session()

    # 2. Direct single-batch call closes owned sessions.
    created.clear()
    snapshot = _write_snapshot(tmp_path, ["AAA", "BBB", "CCC", "DDD"])
    out_single = tmp_path / "single"
    liquidity.batch(snapshot, out_single, 0, 2, "2026-12-21", 2, session_factory=factory)
    assert 1 <= len(created) <= 2
    assert all(s.closed for s in created)

    # 3. Direct batch failure still closes owned sessions.
    created.clear()
    original_one = liquidity._one

    def boom_on_bbb(t, *args):
        if t == "BBB":
            raise RuntimeError("boom")
        return original_one(t, *args)

    monkeypatch.setattr(liquidity, "_one", boom_on_bbb)
    with pytest.raises(RuntimeError, match="boom"):
        liquidity.batch(snapshot, tmp_path / "fail_single", 0, 2, "2026-12-21", 2, session_factory=factory)
    assert all(s.closed for s in created)

    # 4. all_batches mid-run failure preserves completed batch-000 and closes all sessions.
    created.clear()

    def boom_on_ccc(t, *args):
        if t == "CCC":
            raise RuntimeError("batch1 boom")
        return original_one(t, *args)

    monkeypatch.setattr(liquidity, "_one", boom_on_ccc)
    out_fail_all = tmp_path / "fail_all"
    with pytest.raises(RuntimeError, match="batch1 boom"):
        liquidity.all_batches(snapshot, out_fail_all, 2, "2026-12-21", 2, session_factory=factory)
    assert (out_fail_all / "batches/batch-000.json").exists()
    assert not (out_fail_all / "batches/batch-001.json").exists()
    assert len(created) >= 1 and all(s.closed for s in created)

    # 5. Reusing all completed batches creates zero sessions.
    monkeypatch.setattr(liquidity, "_one", original_one)
    created.clear()
    liquidity.all_batches(snapshot, out_fail_all, 2, "2026-12-21", 2, session_factory=factory)
    assert len(created) >= 1 and all(s.closed for s in created)
    created.clear()
    liquidity.all_batches(snapshot, out_fail_all, 2, "2026-12-21", 2, session_factory=factory)
    assert created == []


def test_default_session_mounts_http_adapters_sized_one_by_one_with_zero_retries(tmp_path, monkeypatch):
    with bulk.ThreadLocalSessionPool() as pool:
        sess = pool.session()
        assert isinstance(sess, requests.Session)
        assert sess.verify is True
        https_adapter = sess.adapters["https://"]
        http_adapter = sess.adapters["http://"]
        assert https_adapter is not http_adapter
        for adapter in (https_adapter, http_adapter):
            assert adapter._pool_connections == 1
            assert adapter._pool_maxsize == 1
            assert adapter.max_retries.total == 0
            assert adapter.max_retries.read is False

    # Verify batch() and all_batches() mount 1/1 per thread-local session even with workers > 1.
    _patch_creds(monkeypatch)
    seen_pool_sizes: list[tuple[int, int]] = []
    seen_rates: list[float | None] = []
    real_pool_cls = bulk.ThreadLocalSessionPool

    def spy_pool(*, pool_connections=1, pool_maxsize=1, session_factory=None, max_requests_per_second=None):
        seen_pool_sizes.append((pool_connections, pool_maxsize))
        seen_rates.append(max_requests_per_second)
        return real_pool_cls(
            pool_connections=pool_connections,
            pool_maxsize=pool_maxsize,
            session_factory=session_factory,
        )

    class _QuickSession:
        def get(self, url, *, params, headers, timeout):
            return _fixture_response(url, params)

        def close(self) -> None:
            pass

    monkeypatch.setattr(liquidity, "ThreadLocalSessionPool", spy_pool)
    snapshot = _write_snapshot(tmp_path, ["AAA", "BBB", "CCC", "DDD"])
    liquidity.batch(snapshot, tmp_path / "b1", 0, 2, "2026-12-21", 4, session_factory=_QuickSession)
    liquidity.all_batches(snapshot, tmp_path / "b_all", 2, "2026-12-21", 4, session_factory=_QuickSession)
    assert seen_pool_sizes == [(1, 1), (1, 1)]
    assert seen_rates == [liquidity.DNSE_MAX_REQUESTS_PER_SECOND] * 2 == [30.0, 30.0]


def test_local_http_server_reuses_tcp_connections_blocks_cookies_and_preserves_signed_headers(
    tmp_path, monkeypatch
):
    _patch_creds(monkeypatch)
    symbols = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
    snapshot = _write_snapshot(tmp_path, symbols)

    accepted_connections = 0
    conn_lock = threading.Lock()
    request_count = 0
    set_cookie_sent = 0
    received_cookies: list[str] = []
    received_signed: list[tuple[str, dict[str, str | None]]] = []

    class _KeepAliveHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            nonlocal request_count, set_cookie_sent
            parsed = urlsplit(self.path)
            qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            cookie_hdr = self.headers.get("Cookie")
            signed_hdrs = {
                k: self.headers.get(k) for k in ("Date", "X-Signature", "x-api-key", "version")
            }
            with conn_lock:
                request_count += 1
                current = request_count
                set_cookie_sent += 1
                if cookie_hdr is not None or "cookie" in {k.lower() for k in self.headers.keys()}:
                    received_cookies.append(str(cookie_hdr))
                received_signed.append((parsed.path, signed_hdrs))
            fake = _fixture_response(f"http://127.0.0.1{parsed.path}", qs)
            body = json.dumps(fake.json()).encode("utf-8")
            self.send_response(fake.status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Set-Cookie", f"dnse_sess=req-{current}; Path=/")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            pass

    class _CountingServer(ThreadingHTTPServer):
        def get_request(self):
            nonlocal accepted_connections
            conn, addr = super().get_request()
            with conn_lock:
                accepted_connections += 1
            return conn, addr

    server = _CountingServer(("127.0.0.1", 0), _KeepAliveHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for var in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
        monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
        monkeypatch.setattr(bulk, "BASE_URL", f"http://127.0.0.1:{port}")

        baseline_dir = tmp_path / "http_baseline"
        liquidity.all_batches(
            snapshot, baseline_dir, 3, "2026-12-21", 2, request_get=bulk._default_request_get
        )
        baseline_conns = accepted_connections
        baseline_reqs = request_count
        assert baseline_reqs == len(symbols) * 2
        assert baseline_conns == len(symbols) * 2

        accepted_connections = 0
        request_count = 0
        set_cookie_sent = 0
        received_cookies.clear()
        received_signed.clear()

        sent_signed: list[tuple[str, dict[str, str]]] = []
        sent_lock = threading.Lock()
        real_auth_headers = bulk.auth_headers

        def spy_auth_headers(api_key: str, api_secret: str, method: str, path: str) -> dict[str, str]:
            hdrs = real_auth_headers(api_key, api_secret, method, path)
            with sent_lock:
                sent_signed.append((path, dict(hdrs)))
            return hdrs

        monkeypatch.setattr(bulk, "auth_headers", spy_auth_headers)

        pooled_dir = tmp_path / "http_pooled"
        liquidity.all_batches(snapshot, pooled_dir, 3, "2026-12-21", 2)
        pooled_conns = accepted_connections
        pooled_reqs = request_count
        assert pooled_reqs == len(symbols) * 2
        assert 1 <= pooled_conns <= 2
        assert _read_tree_bytes(baseline_dir) == _read_tree_bytes(pooled_dir)

        # Handler sent Set-Cookie on every response; zero Cookie headers ever came back.
        assert set_cookie_sent == len(symbols) * 2
        assert received_cookies == []

        # Per-request signed headers received equal the exact values sent for each request (no bleed-over).
        assert len(sent_signed) == len(symbols) * 2
        assert len(received_signed) == len(symbols) * 2
        sent_by_sig = {hdrs["X-Signature"]: (path, hdrs) for path, hdrs in sent_signed}
        assert len(sent_by_sig) == len(symbols) * 2
        received_by_sig = {hdrs["X-Signature"]: (path, hdrs) for path, hdrs in received_signed}
        assert received_by_sig == sent_by_sig
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_local_http_server_stale_keepalive_drop_retries_once_and_matches_baseline_bytes(
    tmp_path, monkeypatch
):
    _patch_creds(monkeypatch)
    symbols = ["AAA", "BBB", "CCC", "DDD"]
    snapshot = _write_snapshot(tmp_path, symbols)

    conn_lock = threading.Lock()
    accepted_connections = 0
    total_requests = 0
    dropped_reused: list[tuple[int, str]] = []
    drop_armed = True

    class _StaleKeepAliveHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def handle(self):
            self._conn_requests = 0
            super().handle()

        def do_GET(self):
            nonlocal total_requests, drop_armed
            self._conn_requests += 1
            parsed = urlsplit(self.path)
            qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            with conn_lock:
                total_requests += 1
                should_drop = self._conn_requests == 2 and drop_armed
                if should_drop:
                    drop_armed = False
                    dropped_reused.append((self.client_address[1], parsed.path))
            if should_drop:
                # Simulate server closing the kept-alive socket between two requests before any response.
                self.close_connection = True
                return
            fake = _fixture_response(f"http://127.0.0.1{parsed.path}", qs)
            body = json.dumps(fake.json()).encode("utf-8")
            self.send_response(fake.status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            pass

    class _CountingServer(ThreadingHTTPServer):
        def get_request(self):
            nonlocal accepted_connections
            conn, addr = super().get_request()
            with conn_lock:
                accepted_connections += 1
            return conn, addr

    server = _CountingServer(("127.0.0.1", 0), _StaleKeepAliveHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for var in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
        monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
        monkeypatch.setattr(bulk, "BASE_URL", f"http://127.0.0.1:{port}")

        baseline_dir = tmp_path / "stale_baseline"
        liquidity.all_batches(
            snapshot, baseline_dir, 2, "2026-12-21", 1, request_get=bulk._default_request_get
        )
        assert dropped_reused == []
        assert accepted_connections == len(symbols) * 2

        accepted_connections = 0
        total_requests = 0
        dropped_reused.clear()
        drop_armed = True

        pooled_dir = tmp_path / "stale_pooled"
        liquidity.all_batches(snapshot, pooled_dir, 2, "2026-12-21", 1)

        # Exactly one reused-socket drop happened, retried once on a fresh TCP connection,
        # and the remaining requests reused that second connection.
        assert len(dropped_reused) == 1
        assert accepted_connections == 2
        assert total_requests == len(symbols) * 2 + 1
        assert _read_tree_bytes(baseline_dir) == _read_tree_bytes(pooled_dir)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_reused_keepalive_double_drop_and_partial_body_retry_limits(monkeypatch):
    for var in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")

    seen = 0
    lock = threading.Lock()
    mode = "double_drop"

    class _FaultHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            nonlocal seen
            with lock:
                seen += 1
                current = seen
            if mode == "double_drop" and current in (2, 3):
                # Drop both the reused socket and the single fresh retry before any response.
                self.close_connection = True
                return
            if mode == "partial_body" and current == 2:
                # Start sending a 200 response then cut off mid-body: must NOT be retried.
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", "100")
                self.end_headers()
                self.wfile.write(b'{"trades":')
                self.wfile.flush()
                self.close_connection = True
                return
            body = json.dumps({"trades": []}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), _FaultHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setattr(bulk, "BASE_URL", f"http://127.0.0.1:{port}")

        # 1. Double drop: retries at most once on a fresh connection, then classifies like per-call.
        with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1) as pool:
            first = bulk.fetch_capability_raw(
                "trades_latest", api_key="k", api_secret="s", symbol="AAA", query={}, request_get=pool
            )
            second = bulk.fetch_capability_raw(
                "trades_latest", api_key="k", api_secret="s", symbol="BBB", query={}, request_get=pool
            )
        assert first["ok"] is True
        assert second["ok"] is False
        assert second["error_code"] == "request_failed_ConnectionError"
        assert bulk.is_retryable(second) is True
        assert seen == 3

        # 2. Mid-body drop after response headers started: zero retries, ChunkedEncodingError surfaced.
        mode = "partial_body"
        seen = 0
        with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1) as pool:
            first = bulk.fetch_capability_raw(
                "trades_latest", api_key="k", api_secret="s", symbol="AAA", query={}, request_get=pool
            )
            second = bulk.fetch_capability_raw(
                "trades_latest", api_key="k", api_secret="s", symbol="BBB", query={}, request_get=pool
            )
        assert first["ok"] is True
        assert second["ok"] is False
        assert second["error_code"] == "request_failed_ChunkedEncodingError"
        assert bulk.is_retryable(second) is True
        assert seen == 2
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize(
    ("exc_factory", "expected_error_code"),
    [
        (
            lambda: requests.exceptions.ConnectionError(
                u3_exc.ProtocolError("Connection aborted.", http.client.RemoteDisconnected("closed"))
            ),
            "request_failed_ConnectionError",
        ),
        (
            lambda: requests.exceptions.ConnectionError(
                u3_exc.ProtocolError("Connection aborted.", ConnectionResetError("reset"))
            ),
            "request_failed_ConnectionError",
        ),
        (
            lambda: requests.exceptions.ConnectionError(
                u3_exc.ProtocolError("Connection aborted.", BrokenPipeError("broken pipe"))
            ),
            "request_failed_ConnectionError",
        ),
        (
            lambda: requests.exceptions.SSLError(
                u3_exc.MaxRetryError(
                    None,
                    "/trades/latest",
                    reason=u3_exc.SSLError(ssl.SSLEOFError(8, "EOF occurred in violation of protocol")),
                )
            ),
            "request_failed_SSLError",
        ),
        (
            lambda: requests.exceptions.SSLError("[SSL: UNEXPECTED_EOF_WHILE_READING] EOF"),
            "request_failed_SSLError",
        ),
    ],
)
def test_stale_keepalive_error_types_retry_once_on_fresh_session(exc_factory, expected_error_code):
    created: list[object] = []

    class _ScriptedSession:
        def __init__(self, idx: int) -> None:
            self.idx = idx
            self.closed = False
            self.calls = 0

        def get(self, url, *, params, headers, timeout):
            self.calls += 1
            if self.idx == 0 and self.calls == 2:
                raise exc_factory()
            return _fixture_response(url, params)

        def close(self) -> None:
            self.closed = True

    def factory():
        sess = _ScriptedSession(len(created))
        created.append(sess)
        return sess

    with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1, session_factory=factory) as pool:
        r1 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="AAA", request_get=pool)
        r2 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="BBB", request_get=pool)

    assert r1["ok"] is True
    assert r2["ok"] is True
    assert len(created) == 2
    assert created[0].calls == 2 and created[0].closed is True
    assert created[1].calls == 1 and created[1].closed is True

    # If the fresh retry also raises the same error, fail after 1 retry with exact classification.
    created.clear()

    class _AlwaysFailAfterFirstSession:
        def __init__(self, idx: int) -> None:
            self.idx = idx
            self.closed = False
            self.calls = 0

        def get(self, url, *, params, headers, timeout):
            self.calls += 1
            if self.idx == 0 and self.calls == 1:
                return _fixture_response(url, params)
            raise exc_factory()

        def close(self) -> None:
            self.closed = True

    def failing_factory():
        sess = _AlwaysFailAfterFirstSession(len(created))
        created.append(sess)
        return sess

    with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1, session_factory=failing_factory) as pool:
        ok1 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="AAA", request_get=pool)
        fail2 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="BBB", request_get=pool)

    assert ok1["ok"] is True
    assert fail2["ok"] is False
    assert fail2["error_code"] == expected_error_code
    assert bulk.is_retryable(fail2) is True
    assert len(created) == 2
    assert created[0].calls == 2 and created[0].closed is True
    assert created[1].calls == 1 and created[1].closed is True


@pytest.mark.parametrize(
    ("exc_factory", "expected_error_code"),
    [
        (lambda: requests.exceptions.ConnectTimeout("connect timeout"), "request_failed_ConnectTimeout"),
        (lambda: requests.exceptions.ReadTimeout("read timeout"), "request_failed_ReadTimeout"),
        (lambda: requests.exceptions.ChunkedEncodingError("truncated body"), "request_failed_ChunkedEncodingError"),
        (
            lambda: requests.exceptions.SSLError(
                u3_exc.MaxRetryError(
                    None,
                    "/trades/latest",
                    reason=u3_exc.SSLError(ssl.SSLCertVerificationError(1, "cert verify failed")),
                )
            ),
            "request_failed_SSLError",
        ),
        (
            lambda: requests.exceptions.ConnectionError(
                u3_exc.MaxRetryError(None, "/trades/latest", reason=u3_exc.NewConnectionError(None, "refused"))
            ),
            "request_failed_ConnectionError",
        ),
        (
            lambda: requests.exceptions.ConnectionError(
                u3_exc.ProtocolError("Connection broken", u3_exc.IncompleteRead(5, 95))
            ),
            "request_failed_ConnectionError",
        ),
        (
            lambda: requests.exceptions.HTTPError("500", response=_FakeResponse(500)),
            "request_failed_HTTPError",
        ),
    ],
)
def test_non_stale_errors_are_never_retried_even_on_reused_session(exc_factory, expected_error_code):
    created: list[object] = []

    class _NoRetrySession:
        def __init__(self) -> None:
            self.closed = False
            self.calls = 0

        def get(self, url, *, params, headers, timeout):
            self.calls += 1
            if self.calls == 1:
                return _fixture_response(url, params)
            raise exc_factory()

        def close(self) -> None:
            self.closed = True

    def factory():
        sess = _NoRetrySession()
        created.append(sess)
        return sess

    with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1, session_factory=factory) as pool:
        r1 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="AAA", request_get=pool)
        r2 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="BBB", request_get=pool)

    assert r1["ok"] is True
    assert r2["ok"] is False
    assert r2["error_code"] == expected_error_code
    assert len(created) == 1
    assert created[0].calls == 2 and created[0].closed is True


def test_connection_close_response_prevents_retry_on_next_request():
    created: list[object] = []

    class _ConnCloseSession:
        def __init__(self) -> None:
            self.closed = False
            self.calls = 0

        def get(self, url, *, params, headers, timeout):
            self.calls += 1
            if self.calls == 1:
                resp = _fixture_response(url, params)
                resp.headers = {"Connection": "close"}
                return resp
            raise requests.exceptions.ConnectionError(
                u3_exc.ProtocolError("Connection aborted.", http.client.RemoteDisconnected("closed"))
            )

        def close(self) -> None:
            self.closed = True

    def factory():
        sess = _ConnCloseSession()
        created.append(sess)
        return sess

    with bulk.ThreadLocalSessionPool(pool_connections=1, pool_maxsize=1, session_factory=factory) as pool:
        r1 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="AAA", request_get=pool)
        r2 = bulk.fetch_capability_raw("trades_latest", api_key="k", api_secret="s", symbol="BBB", request_get=pool)

    assert r1["ok"] is True
    assert r2["ok"] is False
    assert r2["error_code"] == "request_failed_ConnectionError"
    assert len(created) == 1
    assert created[0].calls == 2 and created[0].closed is True


def test_pool_paces_requests_pool_wide_and_rejects_non_positive_rate():
    import threading as _threading
    import time as _time

    from stocklookup_core.acquisition.dnse_bulk_market_data import ThreadLocalSessionPool

    class _Session:
        def get(self, *args, **kwargs):
            return types.SimpleNamespace(status_code=200, headers={}, raw=None)

        def close(self):
            pass

    with pytest.raises(ValueError, match="POSITIVE_REQUEST_RATE_REQUIRED"):
        ThreadLocalSessionPool(max_requests_per_second=0)

    pool = ThreadLocalSessionPool(session_factory=_Session, max_requests_per_second=50)
    start = _time.monotonic()
    threads = [_threading.Thread(target=lambda: [pool.get("https://example.invalid/x") for _ in range(5)]) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = _time.monotonic() - start
    pool.close()
    # 20 requests at 50 req/s across 4 threads: slots 0..19 x 20 ms, the last starts at >= 380 ms.
    assert elapsed >= 0.37

    unpaced = ThreadLocalSessionPool(session_factory=_Session)
    start = _time.monotonic()
    for _ in range(20):
        unpaced.get("https://example.invalid/x")
    assert _time.monotonic() - start < 0.2
    unpaced.close()
