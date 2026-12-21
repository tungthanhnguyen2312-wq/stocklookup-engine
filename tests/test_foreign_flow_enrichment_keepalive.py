"""Offline tests for keep-alive ThreadLocalSessionPool reuse in foreign-flow enrichment.

No test here performs a real network call: all DNSE responses are deterministic local
fixtures, following ``tests/test_current_foreign_flow_enrichment_operation.py``.
"""
from __future__ import annotations

from pathlib import Path

import pytest

import current_foreign_flow_enrichment_operation as op
import stocklookup_core.acquisition.dnse_bulk_market_data as bulk_md
import stocklookup_core.acquisition.vn_time as vn_time
import stocklookup_core.evidence.dnse_foreign_flow_store as store
import stocklookup_core.research.current_foreign_flow_retention as retention

ROOT = Path(__file__).resolve().parents[1]
SESSION = "2026-09-18"
COHORT = ("EVF", "FPT", "HPG", "NVL", "PAN", "PNJ", "POW", "PVD", "QNS", "SSI", "VNM")


class _Response:
    def __init__(self, body: dict, status_code: int = 200, headers: dict | None = None):
        self._body = body
        self.status_code = status_code
        self.headers = headers or {}

    def json(self):
        return self._body


def _record(symbol: str, session: str = SESSION, buy: int = 100, sell: int = 40) -> dict:
    return {
        "symbol": symbol,
        "boardId": "G1",
        "marketId": "STO",
        "time": f"{session} 14:45:00.000",
        "totalBuyTradedAmount": buy,
        "totalSellTradedAmount": sell,
        "totalBuyVolume": 999,
        "totalSellVolume": 500,
        "foreignerBuyPossibleQuantity": 9,
    }


def _symbol_from_url(url: str) -> str:
    return url.rstrip("/").split("/")[-2]


def _manifest():
    return retention.build_manifest_from_root(ROOT, SESSION)


@pytest.fixture(autouse=True)
def _no_real_credentials(monkeypatch):
    for key in ("DNSE_API_KEY", "DNSE_API_SECRET", "LIVESPEED_API_KEY", "LIVESPEED_API_SECRET"):
        monkeypatch.delenv(key, raising=False)


# ---------------------------------------------------------------------------
# (a) request_get=None with network: single pool, reused across all calls,
#     and closed even when an exception is raised.
# ---------------------------------------------------------------------------
def test_pool_created_once_reused_for_every_call_and_closed(tmp_path, monkeypatch):
    created_pools: list[_FakePool] = []

    class _FakePool:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict, set[str], object]] = []
            self.closed = False
            self.close_count = 0
            created_pools.append(self)

        def get(self, url, *, params, headers, timeout):
            assert not self.closed
            self.calls.append((url, dict(params), set(headers.keys()), timeout))
            return _Response({"foreigners": [_record(_symbol_from_url(url))]})

        def close(self) -> None:
            self.closed = True
            self.close_count += 1

    seen_request_gets: list[object] = []
    real_process_ticker = op._process_ticker

    def spy_process_ticker(**kwargs):
        seen_request_gets.append(kwargs["request_get"])
        return real_process_ticker(**kwargs)

    monkeypatch.setattr(op, "ThreadLocalSessionPool", _FakePool)
    monkeypatch.setattr(op, "_process_ticker", spy_process_ticker)

    operation = op.acquire_foreign_flow_for_manifest(
        _manifest(),
        runtime_root=tmp_path,
        allow_network=True,
        api_key="k",
        api_secret="s",
        request_get=None,
        sleep=lambda _s: None,
    )

    assert operation["status"] == op.STATUS_COMPLETE
    assert operation["complete_count"] == len(COHORT)
    assert operation["network"]["network_calls_made"] == len(COHORT)
    assert len(created_pools) == 1
    pool = created_pools[0]
    assert len(pool.calls) == len(COHORT)
    assert seen_request_gets == [pool.get] * len(COHORT)
    assert pool.closed is True
    assert pool.close_count == 1


def test_pool_closed_even_when_exception_is_raised(tmp_path, monkeypatch):
    created_pools: list[_FakePool] = []

    class _FakePool:
        def __init__(self) -> None:
            self.calls: list[str] = []
            self.closed = False
            self.close_count = 0
            created_pools.append(self)

        def get(self, url, *, params, headers, timeout):
            assert not self.closed
            self.calls.append(_symbol_from_url(url))
            return _Response({"foreigners": [_record(_symbol_from_url(url))]})

        def close(self) -> None:
            self.closed = True
            self.close_count += 1

    real_process_ticker = op._process_ticker
    processed = {"count": 0}

    def boom_on_second_ticker(**kwargs):
        processed["count"] += 1
        if processed["count"] == 2:
            raise RuntimeError("simulated mid-operation failure")
        return real_process_ticker(**kwargs)

    monkeypatch.setattr(op, "ThreadLocalSessionPool", _FakePool)
    monkeypatch.setattr(op, "_process_ticker", boom_on_second_ticker)

    with pytest.raises(RuntimeError, match="simulated mid-operation failure"):
        op.acquire_foreign_flow_for_manifest(
            _manifest(),
            runtime_root=tmp_path,
            allow_network=True,
            api_key="k",
            api_secret="s",
            request_get=None,
            sleep=lambda _s: None,
        )

    assert len(created_pools) == 1
    pool = created_pools[0]
    assert len(pool.calls) == 1
    assert pool.closed is True
    assert pool.close_count == 1


# ---------------------------------------------------------------------------
# (b) Explicit request_get is used unchanged and no pool is created.
# ---------------------------------------------------------------------------
def test_explicit_request_get_used_unchanged_and_no_pool_created(tmp_path, monkeypatch):
    def forbid_pool(*_args, **_kwargs):
        raise AssertionError("ThreadLocalSessionPool must not be created when request_get is explicit")

    calls: list[str] = []

    def custom_get(url, *, params, headers, timeout):
        calls.append(_symbol_from_url(url))
        return _Response({"foreigners": [_record(_symbol_from_url(url))]})

    seen_request_gets: list[object] = []
    real_process_ticker = op._process_ticker

    def spy_process_ticker(**kwargs):
        seen_request_gets.append(kwargs["request_get"])
        return real_process_ticker(**kwargs)

    monkeypatch.setattr(op, "ThreadLocalSessionPool", forbid_pool)
    monkeypatch.setattr(op, "_process_ticker", spy_process_ticker)

    operation = op.acquire_foreign_flow_for_manifest(
        _manifest(),
        runtime_root=tmp_path,
        allow_network=True,
        api_key="k",
        api_secret="s",
        request_get=custom_get,
        sleep=lambda _s: None,
    )

    assert operation["status"] == op.STATUS_COMPLETE
    assert operation["complete_count"] == len(COHORT)
    assert len(calls) == len(COHORT)
    assert all(getter is custom_get for getter in seen_request_gets)


# ---------------------------------------------------------------------------
# (c) allow_network=False (and unavailable credentials) create no pool.
# ---------------------------------------------------------------------------
def test_allow_network_false_creates_no_pool(tmp_path, monkeypatch):
    def forbid_pool(*_args, **_kwargs):
        raise AssertionError("ThreadLocalSessionPool must not be created when allow_network=False")

    monkeypatch.setattr(op, "ThreadLocalSessionPool", forbid_pool)

    operation = op.acquire_foreign_flow_for_manifest(
        _manifest(),
        runtime_root=tmp_path,
        allow_network=False,
    )

    assert operation["status"] == op.STATUS_PENDING_NETWORK
    assert operation["network"]["allow_network"] is False
    assert operation["network"]["network_calls_made"] == 0
    assert all(
        record["state"] == op.NETWORK_DISABLED_PENDING_ACQUISITION
        for record in operation["records"].values()
    )


def test_unavailable_credentials_under_live_flag_creates_no_pool(tmp_path, monkeypatch):
    def forbid_pool(*_args, **_kwargs):
        raise AssertionError("ThreadLocalSessionPool must not be created when credentials are unavailable")

    monkeypatch.setattr(op, "ThreadLocalSessionPool", forbid_pool)

    operation = op.acquire_foreign_flow_for_manifest(
        _manifest(),
        runtime_root=tmp_path,
        allow_network=True,
        secrets_file=str(tmp_path / "no_such_secrets.env"),
    )

    assert operation["status"] == op.STATUS_FAILED_OPERATIONAL
    assert operation["network"]["credentials_available"] is False
    assert operation["network"]["network_calls_made"] == 0
    assert all(record["state"] == op.CREDENTIAL_UNAVAILABLE for record in operation["records"].values())


# ---------------------------------------------------------------------------
# (d) Operation output is byte-identical between a fake per-call getter and
#     the same fake behind ThreadLocalSessionPool.
# ---------------------------------------------------------------------------
def test_operation_output_byte_identical_between_per_call_getter_and_pool_path(tmp_path, monkeypatch):
    fixed_now = "2026-09-18T15:30:00+07:00"
    monkeypatch.setattr(op, "vn_now_iso", lambda: fixed_now)
    monkeypatch.setattr(vn_time, "vn_now_iso", lambda: fixed_now)

    def deterministic_response(url: str, params: dict) -> _Response:
        symbol = _symbol_from_url(url)
        if symbol == "NVL":
            return _Response({"message": "rate limited"}, status_code=429)
        if symbol == "PVD":
            return _Response({"foreigners": []})
        if symbol == "HPG" and "nextPageToken" not in params:
            return _Response(
                {"foreigners": [_record("HPG", buy=100, sell=40)], "nextPageToken": "cursor-1"}
            )
        return _Response({"foreigners": [_record(symbol, buy=100, sell=40)]})

    per_call_requests: list[tuple[str, dict, set[str], object]] = []
    per_call_sleeps: list[float] = []

    def per_call_get(url, *, params, headers, timeout):
        per_call_requests.append((url, dict(params), set(headers.keys()), timeout))
        return deterministic_response(url, params)

    pooled_requests: list[tuple[str, dict, set[str], object]] = []
    pooled_sleeps: list[float] = []
    created_sessions: list[object] = []

    class _FakeSession:
        def __init__(self) -> None:
            self.closed = False
            self.call_count = 0

        def get(self, url, *, params, headers, timeout):
            assert not self.closed
            self.call_count += 1
            pooled_requests.append((url, dict(params), set(headers.keys()), timeout))
            return deterministic_response(url, params)

        def close(self) -> None:
            self.closed = True

    def make_fake_session():
        sess = _FakeSession()
        created_sessions.append(sess)
        return sess

    created_pools: list[bulk_md.ThreadLocalSessionPool] = []

    def make_real_pool_with_fake_session():
        pool = bulk_md.ThreadLocalSessionPool(session_factory=make_fake_session)
        created_pools.append(pool)
        return pool

    manifest = _manifest()
    per_call_root = tmp_path / "per_call"
    pooled_root = tmp_path / "pooled"

    per_call_op = op.acquire_foreign_flow_for_manifest(
        manifest,
        runtime_root=per_call_root,
        allow_network=True,
        api_key="k",
        api_secret="s",
        request_get=per_call_get,
        sleep=per_call_sleeps.append,
        max_retries=1,
        backoff_seconds=0.0,
    )

    monkeypatch.setattr(op, "ThreadLocalSessionPool", make_real_pool_with_fake_session)
    pooled_op = op.acquire_foreign_flow_for_manifest(
        manifest,
        runtime_root=pooled_root,
        allow_network=True,
        api_key="k",
        api_secret="s",
        request_get=None,
        sleep=pooled_sleeps.append,
        max_retries=1,
        backoff_seconds=0.0,
    )

    per_call_snapshot = op.write_operation_snapshot(tmp_path / "per_call_op.json", per_call_op)
    pooled_snapshot = op.write_operation_snapshot(tmp_path / "pooled_op.json", pooled_op)

    assert per_call_snapshot.read_bytes() == pooled_snapshot.read_bytes()
    assert per_call_op["operation_sha256"] == pooled_op["operation_sha256"]
    assert per_call_op["operation_identity"] == pooled_op["operation_identity"]
    assert per_call_op["status"] == pooled_op["status"] == op.STATUS_PARTIAL
    assert per_call_op["complete_count"] == pooled_op["complete_count"] == 9
    assert per_call_op["failed_count"] == pooled_op["failed_count"] == 1
    assert per_call_op["session_issue_count"] == pooled_op["session_issue_count"] == 1

    # Exact request sequence, kwargs, and pacing preserved.
    assert per_call_requests == pooled_requests
    assert per_call_sleeps == pooled_sleeps

    # Real ThreadLocalSessionPool created once, reused one session across all calls, and closed.
    assert len(created_pools) == 1
    assert len(created_sessions) == 1
    assert created_sessions[0].call_count == len(pooled_requests)
    assert created_sessions[0].closed is True

    # Stored VALUE observations match across both runtimes.
    for ticker in COHORT:
        assert store.read_observations(per_call_root, ticker) == store.read_observations(pooled_root, ticker)
