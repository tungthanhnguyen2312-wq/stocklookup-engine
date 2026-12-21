"""Offline tests for DNSE thread-local HTTP session reuse in liquidity scale-out."""
from __future__ import annotations

import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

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
        lambda: requests.exceptions.ReadTimeout("read timed out; secret=s3cr3t"),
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

    with bulk.ThreadLocalSessionPool(pool_connections=2, pool_maxsize=2, session_factory=factory) as pool:
        new_result = bulk.fetch_capability_raw(
            "trades_latest",
            api_key="k",
            api_secret="s3cr3t",
            symbol="VNM",
            query={},
            request_get=pool,
        )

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
    with bulk.ThreadLocalSessionPool(pool_connections=3, pool_maxsize=3, session_factory=factory) as pool:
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


def test_default_session_mounts_http_adapters_sized_to_workers_with_zero_retries():
    with bulk.ThreadLocalSessionPool(pool_connections=12, pool_maxsize=12) as pool:
        sess = pool.session()
        assert isinstance(sess, requests.Session)
        assert sess.verify is True
        https_adapter = sess.adapters["https://"]
        http_adapter = sess.adapters["http://"]
        assert https_adapter is not http_adapter
        for adapter in (https_adapter, http_adapter):
            assert adapter._pool_connections == 12
            assert adapter._pool_maxsize == 12
            assert adapter.max_retries.total == 0
            assert adapter.max_retries.read is False


def test_local_http_server_reuses_tcp_connections_and_matches_baseline_bytes(tmp_path, monkeypatch):
    _patch_creds(monkeypatch)
    symbols = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
    snapshot = _write_snapshot(tmp_path, symbols)

    accepted_connections = 0
    conn_lock = threading.Lock()
    request_count = 0

    class _KeepAliveHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            nonlocal request_count
            with conn_lock:
                request_count += 1
            parsed = urlsplit(self.path)
            qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}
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
        pooled_dir = tmp_path / "http_pooled"
        liquidity.all_batches(snapshot, pooled_dir, 3, "2026-12-21", 2)
        pooled_conns = accepted_connections
        pooled_reqs = request_count
        assert pooled_reqs == len(symbols) * 2
        assert 1 <= pooled_conns <= 2
        assert _read_tree_bytes(baseline_dir) == _read_tree_bytes(pooled_dir)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_reused_keepalive_connection_drop_surfaces_without_extra_retries(monkeypatch):
    for var in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")

    seen = 0
    lock = threading.Lock()

    class _DropSecondHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            nonlocal seen
            with lock:
                seen += 1
                current = seen
            if current == 2:
                # Simulate abrupt server drop on a reused keep-alive connection.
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

    server = ThreadingHTTPServer(("127.0.0.1", 0), _DropSecondHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setattr(bulk, "BASE_URL", f"http://127.0.0.1:{port}")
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
        # Exactly 2 attempts total (zero hidden retries on the dropped reused socket).
        assert seen == 2
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
