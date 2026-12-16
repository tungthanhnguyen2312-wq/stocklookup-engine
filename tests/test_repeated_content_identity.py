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


@pytest.mark.parametrize("before,after", [(True, 1), (True, 1.0), (False, 0), (False, 0.0)])
def test_cached_boolean_mutation_cannot_reuse_numeric_identity(before, after):
    value = {"nested": [before]}
    original = market.repeated_content_identity(value, kind="k")
    value["nested"][0] = after
    assert market.repeated_content_identity(value, kind="k") == market.content_identity(value, kind="k")
    assert market.content_identity(value, kind="k") != original
    assert market._REPEATED_IDENTITY_CACHE == {}


def test_concurrent_identity_checks_survive_cache_eviction():
    from concurrent.futures import ThreadPoolExecutor
    values = [{"nested": [str(i), bool(i % 2)]} for i in range(24)]
    def check(i):
        value = values[i % len(values)]
        return market.repeated_content_identity(value, kind="k") == market.content_identity(value, kind="k")
    with ThreadPoolExecutor(max_workers=4) as workers:
        assert all(workers.map(check, range(1000)))
    assert len(market._REPEATED_IDENTITY_CACHE) <= market._REPEATED_IDENTITY_CACHE_SIZE


def test_cache_is_bounded_and_private():
    kind = "k"
    values = [{"s": [str(i)]} for i in range(20)]
    for v in values:
        market.repeated_content_identity(v, kind=kind)
    assert len(market._REPEATED_IDENTITY_CACHE) == market._REPEATED_IDENTITY_CACHE_SIZE
    snap = next(iter(market._REPEATED_IDENTITY_CACHE.values()))[0]
    assert all(snap is not v for v in values) and snap == values[-market._REPEATED_IDENTITY_CACHE_SIZE]


def test_governed_chain_and_bars_still_refuse_tampered_calendar():
    import stocklookup_core.evidence.canonical_market_bars as bars
    import stocklookup_core.evidence.governed_session_chain as chain
    cal = _calendar()
    cal["knowledge_cutoff"] = "2026-12-04T09:00:00+00:00"
    cal.update(market.content_identity(cal, kind="governed_calendar_evidence_at_cutoff"))
    tampered = copy.deepcopy(cal)
    tampered["sessions"].append("2026-12-05")
    with pytest.raises(ValueError, match="GOVERNED_CALENDAR_PROJECTION_INVALID"):
        chain.are_consecutive_governed_sessions("2026-12-03", "2026-12-04", "2026-12-04T10:00:00+00:00", tampered)
    args = dict(ticker="VNM", timeframe="1W", period_session="2026-12-03",
                knowledge_cutoff="2026-12-04T10:00:00+00:00", source_identity="retained:test")
    # Exercise the actual aggregation path (the 1D fast path does not check calendars).
    valid = _governed_calendar()
    rows = [dict(session=day, open=10, high=15, low=9, close=12, volume=100,
                 provider="DNSE", dataset="DNSE_OHLC_1D", price_unit="SOURCE_PRICE_UNIT_UNDOCUMENTED",
                 price_basis="CURRENT_DESCRIPTIVE_DNSE_REST_ADJUSTED_RETROSPECTIVE_RAW_AS_TRADED_NOT_PROMOTED",
                 qualification="CURRENT_MARKET_DESCRIPTIVE_QUALIFIED_ONLY", retrieved_at="2026-12-04T09:00:00Z")
            for day in ("2026-12-03", "2026-12-04")]
    assert bars.derive(rows, calendar_evidence=valid, **args)["close"] == 12
    for header in ("artifact_sha256", "artifact_identity"):
        bad = copy.deepcopy(valid)
        bad[header] = "tampered"
        with pytest.raises(ValueError, match="CALENDAR_PROJECTION_IDENTITY_INVALID"):
            bars.derive(rows, calendar_evidence=bad, **args)
    with pytest.raises(ValueError, match="CALENDAR_PROJECTION_IDENTITY_INVALID"):
        bars.derive(rows, calendar_evidence=tampered, **args)


def _governed_calendar():
    cal = _calendar()
    for key in ("artifact_identity", "artifact_sha256"):
        cal.pop(key)
    cal.update({"knowledge_cutoff": "2026-12-04T09:00:00+00:00", "overlap_disagreements": [],
                "segments": [{"start": "2026-12-01", "end": "2026-12-04", "source_identities": ["dnse:x"],
                              "sessions": ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]}]})
    cal.update(market.content_identity(cal, kind="governed_calendar_evidence_at_cutoff"))
    return cal


def test_flow_store_pair_proof_memo_equals_direct_proof_and_refuses_tampering(monkeypatch):
    import stocklookup_core.evidence.dnse_foreign_flow_store as store
    import stocklookup_core.evidence.governed_session_chain as chain
    store._PAIR_PROOF_MEMO.clear()

    cal = _governed_calendar()
    cutoff = "2026-12-04T10:00:00+00:00"
    pairs = [("2026-12-01", "2026-12-02"), ("2026-12-02", "2026-12-04"), ("2026-12-03", "2026-12-04")]
    direct = [chain.are_consecutive_governed_sessions(a, b, cutoff, cal) for a, b in pairs]
    first = [store._governed_pair_proof(a, b, cutoff, cal) for a, b in pairs]
    calls = []
    original = chain.are_consecutive_governed_sessions
    monkeypatch.setattr(chain, "are_consecutive_governed_sessions", lambda *a: calls.append(a) or original(*a))
    again = [store._governed_pair_proof(a, b, cutoff, cal) for a, b in pairs]
    assert first == again == direct and not calls  # every repeat is a memo hit
    again[0]["sessions"].append("mutated")
    again[0]["state"] = "mutated"
    assert store._governed_pair_proof(*pairs[0], cutoff, cal) == direct[0]  # callers get their own dict and sessions
    assert again[1]["source_identities"] is cal["segments"][0]["source_identities"]  # same aliasing as a direct call
    changed = copy.deepcopy(cal)
    changed["segments"][0]["sessions"].remove("2026-12-03")
    changed.update(market.content_identity({k: v for k, v in changed.items() if k not in ("artifact_identity", "artifact_sha256")},
                                           kind="governed_calendar_evidence_at_cutoff"))
    assert store._governed_pair_proof("2026-12-02", "2026-12-04", cutoff, changed)["state"] == "TRUE"
    assert calls  # a changed calendar is a different key, so it is recomputed
    tampered = copy.deepcopy(cal)
    tampered["sessions"].append("2026-12-05")
    for _ in range(2):  # failures are never memoized
        with pytest.raises(ValueError, match="GOVERNED_CALENDAR_PROJECTION_INVALID"):
            store._governed_pair_proof("2026-12-01", "2026-12-02", cutoff, tampered)
    store._PAIR_PROOF_MEMO.clear()


@pytest.mark.parametrize("header", ["artifact_sha256", "artifact_identity"])
@pytest.mark.parametrize("mutation", ["corrupt", "missing"])
def test_warm_pair_proof_rejects_corrupt_or_missing_identity_header(header, mutation):
    import stocklookup_core.evidence.dnse_foreign_flow_store as store
    store._PAIR_PROOF_MEMO.clear()
    cal = _governed_calendar()
    args = ("2026-12-01", "2026-12-02", "2026-12-04T10:00:00+00:00")
    assert store._governed_pair_proof(*args, cal)["state"] == "TRUE"
    if mutation == "corrupt":
        cal[header] = "tampered"
    else:
        cal.pop(header)
    for _ in range(2):
        with pytest.raises(ValueError, match="GOVERNED_CALENDAR_PROJECTION_INVALID"):
            store._governed_pair_proof(*args, cal)


def test_pair_memo_does_not_share_provenance_across_equal_calendars():
    import stocklookup_core.evidence.dnse_foreign_flow_store as store
    import stocklookup_core.evidence.governed_session_chain as chain
    store._PAIR_PROOF_MEMO.clear()
    first = _governed_calendar()
    second = copy.deepcopy(first)
    args = ("2026-12-01", "2026-12-02", "2026-12-04T10:00:00+00:00")
    a = store._governed_pair_proof(*args, first)
    b = store._governed_pair_proof(*args, second)
    assert a == b == chain.are_consecutive_governed_sessions(*args, second)
    assert b["source_identities"] is second["segments"][0]["source_identities"]
    a["source_identities"].append("first-calendar-mutation")
    assert store._governed_pair_proof(*args, second) == b


@pytest.mark.parametrize("calendar,cutoff", [(None, "invalid"), ({"contract_version": "other"}, []),
                                           (_governed_calendar(), [])])
def test_pair_memo_preserves_direct_input_validation(calendar, cutoff):
    import stocklookup_core.evidence.dnse_foreign_flow_store as store
    import stocklookup_core.evidence.governed_session_chain as chain
    args = ("2026-12-01", "2026-12-02", cutoff, calendar)
    try:
        expected = chain.are_consecutive_governed_sessions(*args)
    except Exception as error:
        with pytest.raises(type(error), match=str(error)):
            store._governed_pair_proof(*args)
    else:
        assert store._governed_pair_proof(*args) == expected
