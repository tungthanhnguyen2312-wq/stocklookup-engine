from __future__ import annotations

import copy

import pytest

from historical_backfill_delivery import identified, write_stable
from next_session_preparation import build, classify, shortlist, verify_identity


def baseline():
    bar = {"open": 9.8, "high": 10.2, "low": 9.6, "close": 10.0, "volume": 100}
    row = {"prior_session_class": "ADJACENT_COHORT_PREVIOUS_SESSION", "momentum_20d": .05,
           "close_vs_ma20": "BELOW", "rvol20": .9, "session_return": .02,
           "industry_overlay": "Test", "exchange_overlay": "HSX", "close_location_value": .7,
           "structure": {"breakout_event": "NONE", "market_structure_state": "EARLY_BULLISH_REVERSAL"}}
    return {
        "analysis": {"target_session": "2026-09-25", "canonical_content_sha256": "analysis:sha",
                     "content": {"per_ticker": {"AAA": row},
                                 "market_regime_breadth": {
                                     "trend_breadth": {"descriptor": "BREADTH_NEGATIVE", "input_statistics": {"positive_count": 1, "positive_share": 1.0, "denominator": 1}},
                                     "momentum_breadth": {"descriptor": "MOMENTUM_BREADTH_NEGATIVE", "input_statistics": {"positive_count": 1, "positive_share": 1.0}},
                                     "session_return_breadth": {"descriptor": "SESSION_RETURN_BREADTH_MIXED"},
                                     "trend_participation": {"descriptor": "NARROW"}},
                                 "breadth_and_returns": {"breadth": {"advancing": 1, "declining": 0, "unchanged": 0}},
                                 "relative_volume": {"distribution": {"median": .9}},
                                 "group_overlay": {"industry": {"net_positive_group_count": 1, "strongest_groups_descriptive": ["Test"],
                                                                "weakest_groups_descriptive": ["Other"]}}}},
        "manifest": {"manifest_identity": "manifest:sha"},
        "recovery": {"artifact_identity": "recovery:sha", "per_ticker": {"AAA": {
            "session_bar": bar, "technical_context_latest_20": {"ma_20": 10.5},
            "acquired_at": "2026-09-27T08:22:00+07:00"}}},
        "quality": {"candidate_count": 2, "exact_session_count": 1,
                    "disposition_tickers": {"EXACT_SESSION_OBSERVED": ["AAA"], "PRIOR_SESSION_ONLY": ["BBB"]}},
        "session_artifacts": {"evidence_packet": {"artifact_identity": "packet:sha"}},
    }


def test_same_baseline_same_projection_and_shortlist(monkeypatch):
    import dnse_bulk_market_data
    monkeypatch.setattr(dnse_bulk_market_data, "fetch_capability_raw",
                        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("PROVIDER_CALLED")))
    source = baseline()
    a, b = build(source, "2026-09-28"), build(copy.deepcopy(source), "2026-09-28")
    assert a == b
    assert shortlist(a) == shortlist(b)
    assert a["provider_calls"] == 0 and a["publication"] == "LOCAL_ONLY"
    assert a["pit_status"] == "NOT_PIT_QUALIFIED"


def test_non_exact_cannot_enter_preparation():
    source = baseline()
    source["analysis"]["content"]["per_ticker"]["BBB"] = copy.deepcopy(source["analysis"]["content"]["per_ticker"]["AAA"])
    source["analysis"]["content"]["per_ticker"]["BBB"]["industry_overlay"] = "Strong current overlay"
    source["recovery"]["per_ticker"]["BBB"] = copy.deepcopy(source["recovery"]["per_ticker"]["AAA"])
    product = build(source, "2026-09-28")
    assert product["records"]["BBB"]["eligibility"] == "EXCLUDED"
    assert product["records"]["BBB"]["preparation_state"] == "INSUFFICIENT_EVIDENCE"
    assert product["records"]["BBB"]["confirmation_conditions"] == []
    assert product["coverage"]["next_session_prep_eligible"] == 1


def test_early_probe_requires_future_confirmation_and_low_invalidation():
    source = baseline()
    row = classify(source["analysis"]["content"]["per_ticker"]["AAA"],
                   source["recovery"]["per_ticker"]["AAA"],
                   momentum_bucket="UPPER_MIDDLE", sector_bucket=None,
                   market_percentile=.6, sector_percentile=None, rvol_median=.8,
                   baseline_session="2026-09-25")
    assert row["preparation_state"] == "EARLY_BOTTOM_PROBE_CANDIDATE"
    assert row["tactical_rule_id"] == "R6_EARLY_REVERSAL_CANDIDATE"
    assert any(c["future_metric"] == "session_close" and c["baseline_value"] == 10.5 for c in row["confirmation_conditions"])
    assert row["invalidation_conditions"] == [{
        "future_metric": "session_low", "operator": "<", "baseline_value": 9.6,
        "baseline_session": "2026-09-25", "comparison_basis": "SAME_DNSE_ADJUSTED_RETROSPECTIVE_BASIS"}]
    assert "SECTOR_LABEL_CURRENT_OVERLAY_NOT_PIT" in row["warnings"]
    assert row["sector_context"]["temporal_status"] == "CURRENT_OVERLAY_NOT_PIT"


def test_negative_day_is_not_called_technical_rebound():
    source = baseline()
    row = source["analysis"]["content"]["per_ticker"]["AAA"]
    row.update(momentum_20d=-.01, session_return=-.01)
    result = classify(row, source["recovery"]["per_ticker"]["AAA"],
                      momentum_bucket="UPPER_MIDDLE", sector_bucket=None,
                      market_percentile=.6, sector_percentile=None, rvol_median=.8,
                      baseline_session="2026-09-25")
    assert result["rebound_assessment"] == "STABILIZATION_UNCONFIRMED"


def test_artifact_identity_and_local_idempotence(tmp_path):
    payload = identified("sample", {"operating_mode": "HISTORICAL_BACKFILL"})
    verify_identity(payload, "SAMPLE")
    bad = {**payload, "operating_mode": "ORDINARY_DAILY"}
    with pytest.raises(ValueError, match="IDENTITY_MISMATCH"):
        verify_identity(bad, "SAMPLE")
    path = tmp_path / "next_session_preparation.json"
    latest = tmp_path / "LATEST.json"
    latest.write_text("owner pointer", encoding="utf-8")
    write_stable(path, payload)
    before = path.read_bytes()
    write_stable(path, payload)
    assert path.read_bytes() == before
    assert latest.read_text(encoding="utf-8") == "owner pointer"
    with pytest.raises(ValueError, match="IMMUTABLE_BACKFILL_CONFLICT"):
        write_stable(path, bad)


def test_next_session_must_follow_baseline():
    with pytest.raises(ValueError, match="NEXT_SESSION_MUST_FOLLOW_BASELINE"):
        build(baseline(), "2026-09-25")
