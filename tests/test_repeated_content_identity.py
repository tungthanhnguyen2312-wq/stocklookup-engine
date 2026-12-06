"""Phase 1-A.2: repeated calendar identity checks reuse one digest, exactly."""
import copy

import pytest

import stocklookup_core.evidence.prospective_market_snapshot_contract as market


def _calendar():
    body = {"contract_version": "governed_calendar_evidence_at_cutoff/v1", "sessions": ["2026-12-03", "2026-12-04"],
            "segments": [{"start": "2026-12-03", "end": "2026-12-04", "sessions": ["2026-12-03", "2026-12-04"]}],
            "sources": [{"source": {"data_availability_is_not_calendar_validity": True}, "known_at": None}],
            "status": "SUPPORTED_SEGMENTS"}
    body.update(market.content_identity(body, kind="governed_calendar_evidence_at_cutoff"))
    return body


@pytest.fixture(autouse=True)
def _empty_cache():
    market._REPEATED_IDENTITY_CACHE.clear()
    yield
    market._REPEATED_IDENTITY_CACHE.clear()


def test_reuse_equals_full_identity_and_skips_rehash(monkeypatch):
    cal = _calendar()
    kind = "governed_calendar_evidence_at_cutoff"
    first = market.repeated_content_identity(cal, kind=kind)
    calls = []
    monkeypatch.setattr(market, "canonical", lambda v: calls.append(1) or b"never")
    assert market.repeated_content_identity(cal, kind=kind) == first == {
        "artifact_sha256": cal["artifact_sha256"], "artifact_identity": cal["artifact_identity"]}
    assert calls == []


@pytest.mark.parametrize("mutate", [
    lambda c: c["sessions"].append("2026-12-05"),
    lambda c: c["segments"][0].__setitem__("end", "2026-12-05"),
    lambda c: c["sources"][0]["source"].__setitem__("data_availability_is_not_calendar_validity", False),
    lambda c: c.__setitem__("status", "UNAVAILABLE"),
])
def test_any_change_recomputes(mutate):
    cal = _calendar()
    kind = "governed_calendar_evidence_at_cutoff"
    market.repeated_content_identity(cal, kind=kind)
    mutate(cal)
    assert market.repeated_content_identity(cal, kind=kind) == market.content_identity(cal, kind=kind)
    assert market.repeated_content_identity(cal, kind=kind)["artifact_sha256"] != _calendar()["artifact_sha256"]


def test_numeric_trees_are_never_memoized():
    value = {"a": 1, "b": ["x"]}
    market.repeated_content_identity(value, kind="k")
    assert market._REPEATED_IDENTITY_CACHE == {}
    value["a"] = True  # True == 1 but serializes differently
    assert market.repeated_content_identity(value, kind="k") == market.content_identity(value, kind="k")


def test_cache_is_bounded_and_private():
    kind = "k"
    values = [{"s": [str(i)]} for i in range(20)]
    for v in values:
        market.repeated_content_identity(v, kind=kind)
    assert len(market._REPEATED_IDENTITY_CACHE) == market._REPEATED_IDENTITY_CACHE_SIZE
    snap = next(iter(market._REPEATED_IDENTITY_CACHE.values()))[0]
    assert all(snap is not v for v in values) and snap == values[-market._REPEATED_IDENTITY_CACHE_SIZE]


def test_governed_chain_and_bars_still_refuse_tampered_calendar():
    import canonical_market_bars as bars
    import governed_session_chain as chain
    cal = _calendar()
    cal["knowledge_cutoff"] = "2026-12-04T09:00:00+00:00"
    cal.update(market.content_identity(cal, kind="governed_calendar_evidence_at_cutoff"))
    tampered = copy.deepcopy(cal)
    tampered["sessions"].append("2026-12-05")
    with pytest.raises(ValueError, match="GOVERNED_CALENDAR_PROJECTION_INVALID"):
        chain.are_consecutive_governed_sessions("2026-12-03", "2026-12-04", "2026-12-04T10:00:00+00:00", tampered)
    assert "repeated_content_identity" in bars.derive.__code__.co_names or "snapshot_contract" in bars.derive.__code__.co_names
