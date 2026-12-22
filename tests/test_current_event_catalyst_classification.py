"""Focused contract tests for current event catalyst semantics."""
from __future__ import annotations

from stocklookup_core.research import current_event_catalyst_classification as cec
import stocklookup_core.decision.current_thesis_case_context as thesis
import stocklookup_core.valuation.current_valuation_opportunity_integration as integration


SESSION = "2026-09-11"


def _official(*, event_type="CASH_DIVIDEND", event_state="UPCOMING", **extra):
    event = {
        "event_id": "official-event:1", "event_type": event_type, "event_state": event_state,
        "materiality_status": "PRICE_SHARE_AFFECTING", "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
        "ex_date": "2026-09-12", "warnings": ["No event impact, probability, score, target, or recommendation is derived."],
    }
    event.update(extra)
    return event


def _official_artifact(records):
    return {"contract_version": cec.OFFICIAL_CONTRACT, "artifact_identity": "official:1", "research_session": SESSION, "records": records}


def test_production_event_state_qualified_dividend_is_informational():
    item = cec.classify_event(_official(), contract_version=cec.OFFICIAL_CONTRACT)
    assert item["eligible"] is False
    assert item["catalyst_class"] == cec.INFORMATIONAL
    assert item["event_state"] == "UPCOMING"
    assert item["reason_codes"] == ["DIVIDEND_IS_NOT_AUTOMATICALLY_BULLISH"]


def test_agm_is_neutral_information_not_a_positive_catalyst():
    item = cec.classify_event(_official(event_type="AGM", event_state="RECENT", materiality_status="INFORMATIONAL_GOVERNANCE"), contract_version=cec.OFFICIAL_CONTRACT)
    assert item["eligible"] is False
    assert item["catalyst_class"] == cec.NEUTRAL_INFORMATION


def test_unknown_official_state_degrades_explicitly_without_acceptance():
    item = cec.classify_event(_official(event_state="MADE_UP_STATE"), contract_version=cec.OFFICIAL_CONTRACT)
    assert item["catalyst_class"] == cec.UNRESOLVED
    assert item["reason_codes"] == ["UNRECOGNIZED_EVENT_STATE"]


def test_legacy_status_is_version_aware_and_adverse_is_not_active_catalyst():
    event = {"event_id": "legacy:1", "event_type": "CASH_DIVIDEND", "event_status": "CANCELLED"}
    legacy = cec.classify_event(event, contract_version=cec.CORPORATE_CONTRACT)
    current = cec.classify_event(event, contract_version=cec.OFFICIAL_CONTRACT)
    assert legacy["catalyst_class"] == cec.NEGATIVE_CATALYST
    assert legacy["eligible"] is False
    assert current["reason_codes"] == ["UNRECOGNIZED_EVENT_STATE"]


def test_boilerplate_warning_never_changes_event_classification():
    clean = cec.classify_event(_official(warnings=[]), contract_version=cec.OFFICIAL_CONTRACT)
    warned = cec.classify_event(_official(), contract_version=cec.OFFICIAL_CONTRACT)
    assert clean["catalyst_class"] == warned["catalyst_class"] == cec.INFORMATIONAL


def test_past_and_incomplete_dates_preserve_source_temporal_semantics_without_inference():
    past = cec.classify_event(_official(event_state="PAST"), contract_version=cec.OFFICIAL_CONTRACT)
    incomplete = cec.classify_event(_official(event_state="DATE_INCOMPLETE", ex_date=None), contract_version=cec.OFFICIAL_CONTRACT)
    assert past["catalyst_class"] == cec.INELIGIBLE
    assert past["temporal_status"] == "PAST_PER_SOURCE_CONTRACT"
    assert incomplete["catalyst_class"] == cec.UNRESOLVED
    assert incomplete["event_date"] is None


def test_event_identity_deduplication_and_ordering_are_deterministic():
    first = _official(event_id="official-event:b")
    second = _official(event_id="official-event:a")
    rows = cec.classify_events([first, first, second], contract_version=cec.OFFICIAL_CONTRACT)
    assert [item["source_event_identity"] for item in rows] == ["official-event:a", "official-event:b"]


def test_informational_event_retains_thesis_lineage():
    events = _official_artifact({"AAA": {"ticker": "AAA", "events": [_official()]}})
    artifact = thesis.build_artifact(as_of_session=SESSION, requested_at="t", daily_tickers={"AAA"}, financial_analysis_product_context=None, events=events)
    record = artifact["records"]["AAA"]
    assert record["case_classes_present"] == []
    assert record["catalysts"] == []
    assert record["retained_event_context"][0]["source_event_identity"] == "official-event:1"
    assert record["method_versions"]["catalyst_classification"] == cec.METHOD_VERSION


def test_neutral_or_unresolved_event_does_not_create_a_thesis_catalyst_or_drop_ticker():
    events = _official_artifact({
        "AAA": {"ticker": "AAA", "events": [_official(event_type="AGM", event_state="RECENT", materiality_status="INFORMATIONAL_GOVERNANCE")]},
        "BBB": {"ticker": "BBB", "events": [_official(event_state="UNKNOWN")]},
    })
    artifact = thesis.build_artifact(as_of_session=SESSION, requested_at="t", daily_tickers={"AAA", "BBB", "CCC"}, financial_analysis_product_context=None, events=events)
    assert set(artifact["records"]) == {"AAA", "BBB", "CCC"}
    assert all(not artifact["records"][ticker]["catalysts"] for ticker in artifact["records"])


def test_opportunity_and_security_consume_current_event_state_through_the_boundary():
    watchlist = {"session": SESSION, "artifact_identity": "watch:1", "records": {"AAA": {"entry_state": "BASE_BUILDING", "entry_action": "ACCUMULATE"}}}
    valuation = {"valuation_session": SESSION, "artifact_identity": "val:1", "records": {"AAA": {}}}
    events = _official_artifact({"AAA": {"ticker": "AAA", "events": [_official()]}})
    result = integration.build_artifacts(as_of_session=SESSION, watchlist=watchlist, valuation=valuation, events=events, requested_at="t")
    opportunity = result["opportunity_context"]["records"]["AAA"]
    assert opportunity["catalyst"]["status"] == "WATCH_FOR_EXECUTION"
    assert opportunity["catalyst"]["event_classifications"][0]["event_state"] == "UPCOMING"
    assert result["security_decision_context"]["records"]["AAA"]["as_of_session"] == SESSION


def test_calendar_defaults_and_exact_axis_direction_reuse():
    for event_type in ("CASH_DIVIDEND", "STOCK_DIVIDEND", "BONUS", "RIGHTS"):
        event = _official(event_type=event_type)
        expected = cec.POTENTIAL_RISK if event_type == "RIGHTS" else cec.INFORMATIONAL
        assert cec.classify_event(event, contract_version=cec.OFFICIAL_CONTRACT)["catalyst_class"] == expected
    event = _official(event_type="RIGHTS", normalized_event_id="normalized:1")
    matched = {"normalized:1": {"event_id": "normalized:1", "classification": "MIXED", "reason_codes": ["AXIS_REASON"]}}
    item = cec.classify_event(event, contract_version=cec.OFFICIAL_CONTRACT, axis_events=matched)
    assert item["catalyst_class"] == "MIXED"
    assert item["corporate_intelligence_event_id"] == "normalized:1"
    assert item["source_event_identity"] == "official-event:1"
    from stocklookup_core.decision import opportunity_context as opportunity
    record = thesis.build_ticker_case(ticker="AAA", as_of_session=SESSION, fa_record=None,
                                      event_record={"events": [event]}, event_contract_version=cec.OFFICIAL_CONTRACT,
                                      axis_events=matched)
    result = opportunity._catalyst_axis(events_record={"events": [event]}, thesis=record,
                                       decision_session=SESSION, events_session=SESSION, events_identity="event:1",
                                       thesis_session=SESSION, thesis_identity="thesis:1",
                                       events_contract_version=cec.OFFICIAL_CONTRACT)
    assert result["event_classifications"][0]["catalyst_class"] == "MIXED"
    assert result["qualified_current_catalysts"] == []
    assert cec.classify_event(_official(event_type="RIGHTS"), contract_version=cec.OFFICIAL_CONTRACT, axis_events=matched)["catalyst_class"] == cec.POTENTIAL_RISK


def test_rights_risk_is_not_adverse_and_old_thesis_cannot_resurrect_positive():
    from stocklookup_core.decision import opportunity_context as opportunity
    event = _official(event_type="RIGHTS")
    record = thesis.build_ticker_case(ticker="AAA", as_of_session=SESSION, fa_record=None,
                                      event_record={"events": [event]}, event_contract_version=cec.OFFICIAL_CONTRACT)
    assert record["counter_thesis_evidence"] == ["RIGHTS_POTENTIAL_RISK"]
    assert record["risk_evidence"][0]["value"] == cec.POTENTIAL_RISK
    assert record["catalysts"] == []
    old_thesis = {"catalysts": [{"catalyst_class": "POSITIVE_CATALYST", "event_type": "RIGHTS"}]}
    for events in ({"events": [event]}, None):
        result = opportunity._catalyst_axis(events_record=events, thesis=old_thesis, decision_session=SESSION,
                                           events_session=SESSION, events_identity="event:1", thesis_session=SESSION,
                                           thesis_identity="thesis:1", events_contract_version=cec.OFFICIAL_CONTRACT)
        assert result["status"] == "WATCH_FOR_EXECUTION"
        assert result["qualified_current_catalysts"] == []
        assert result["adverse_events"] == []
        assert result["event_classifications"][0]["catalyst_class"] == cec.POTENTIAL_RISK
        from stocklookup_core.decision import security_decision_context as security
        inference = security.infer_research_stance({"catalyst": result})
        assert inference["counter_thesis"] == ["RIGHTS_POTENTIAL_RISK"]
        assert "QUALIFIED_CATALYST_PRESENT" not in inference["reasons"]
