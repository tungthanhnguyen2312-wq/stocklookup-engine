"""D3 synthetic contract cases. Fixture grants are never real licence evidence."""
from copy import deepcopy

import pytest

from stocklookup_core.valuation import provider_research_valuation as d3
from stocklookup_core.valuation import current_research_valuation_context as owner
from stocklookup_core.decision.integrated_investment_decision_product import _select_headline_method, evaluate_valuation_context
from stocklookup_core.decision.investment_decision_workspace_projection import _valuation_view
from polymorphic_current_strategy_classification import _valuation_requirement


def case():
    amounts = {"attributable_net_income": 100, "shareholders_equity": 500,
               "revenue": 2000, "operating_profit": 140, "depreciation_and_amortization": 20,
               "total_interest_bearing_debt": 200, "cash_and_cash_equivalents": 50, "total_assets": 1000}
    stocks = {"shareholders_equity", "total_interest_bearing_debt", "cash_and_cash_equivalents", "total_assets"}
    monetary = {"currency": "VND", "native_scale": "units", "normalized_unit": "VND", "multiplier_to_vnd": 1,
                "basis_status": "RESEARCH_CONTRACT_QUALIFIED", "basis_source": "SYNTHETIC_TEST_SCHEMA"}
    rows = [{"ticker": "TEST", "canonical_metric": name, "reported_value": value,
             "source_status": "provider_reported", "lineage_complete": True, "source_conflicts": [],
             "source_lineage": {"provider": "VCI", "source_file": "SYNTHETIC_TEST_ONLY", "source_sha256": "a" * 64, "fact_id": name},
             "statement_scope": "consolidated", "monetary_basis": monetary,
             "native_period_label": "2025", "period_start": "2025-01-01", "period_end": "2025-12-31",
             "period_semantic_state": "POINT_IN_TIME_BALANCE_SHEET" if name in stocks else "ANNUAL",
             "knowledge_available_at": "2026-01-01T10:00:00+07:00", "knowledge_time_basis": "RETAINED_ACQUISITION_RECORD"}
            for name, value in amounts.items()]
    rights = {"schema": d3.RIGHTS_SCHEMA, "grants": [{"provider": "VCI", "source_sha256": "a" * 64,
        "canonical_fields": list(amounts), "status": "REVIEWED_ALLOWED", "derived_research": True,
        "ai_handoff_distribution": True, "dashboard_distribution": True,
        "grant_id": "SYNTHETIC_TEST_ONLY", "review_decision_id": "SYNTHETIC_TEST_ONLY",
        "terms_evidence_ref": "SYNTHETIC_TEST_ONLY", "terms_sha256": "b" * 64}]}
    share = {"value": 10, "research_proxy_eligible": True, "authority": "provider_reported_lagged",
             "retained_evidence": {"unit": "shares"}, "status": "PROVIDER_REPORTED_LAGGED"}
    return dict(ticker="TEST", entity="corporate", session="2026-02-01", rows=rows, share=share,
                market_cap={"status": "RESEARCH_USABLE", "value": 1000, "monetary_basis": monetary}, rights=rights)


def test_formulas_and_tier_never_official_or_pit():
    result = d3.evaluate(**case())
    expected = {"P/E": 10, "P/B": 2, "P/S": .5, "EPS": 10, "BVPS": 50, "EBITDA": 160,
                "EV": 1150, "EV/EBITDA": 1150 / 160, "EV/Sales": .575,
                "earnings_yield": .1, "ROE": .2, "ROA": .1}
    for metric, value in expected.items():
        item = result[metric]
        assert item["value"] == pytest.approx(value), item
        assert item["status"] == "RESEARCH_USABLE"
        assert item["tier"] == "PROVIDER_RESEARCH"
        assert {"NOT_OFFICIAL", "HISTORICAL_PIT_UNKNOWN"} <= set(item["labels"])
        assert item["share_basis_label"] == "LAGGED_PROVIDER_SHARES"
        assert item["historical_pit_eligible"] is False
        assert item["source_fact_refs"] and item["rights_grant_ids"]
        assert item["freshness"]["period_age_days"] == 32
    assert result["P/E_TTM"]["value"] is None
    assert _valuation_requirement({"metrics": result})["status"] == "BLOCKED"


@pytest.mark.parametrize("grant_change", [
    {"ai_handoff_distribution": False}, {"dashboard_distribution": False}, {"derived_research": False},
    {"source_sha256": "c" * 64}, {"canonical_fields": []}, {"review_decision_id": None}, {"terms_sha256": None},
])
def test_rights_exact_fields_and_distribution_required(grant_change):
    args = case()
    args["rights"]["grants"][0].update(grant_change)
    assert all(item["value"] is None for item in d3.evaluate(**args).values())


def test_no_real_grants_and_vietstock_stays_closed_even_with_a_grant():
    assert d3.load_rights()["grants"] == []
    args = case()
    args["rights"]["grants"][0]["provider"] = "Vietstock Finance Standard"
    for row in args["rows"]:
        row["source_lineage"]["provider"] = "Vietstock Finance Standard"
    result = d3.evaluate(**args)
    assert all(item["value"] is None for item in result.values())
    assert "VIETSTOCK_VALUATION_USE_CLOSED_REMOTE_DISCLOSURE_NOT_ESTABLISHED" in result["EPS"]["blocker_reason_codes"]


@pytest.mark.parametrize("entity", ["bank", "securities", "finance_company", "insurance"])
def test_financial_sector_na_and_parent_profit_still_usable(entity):
    args = case()
    args["entity"] = entity
    result = d3.evaluate(**args)
    for metric in d3.INDUSTRIAL:
        assert result[metric]["status"] == "NOT_APPLICABLE"
        assert result[metric]["value"] is None
    assert result["P/E"]["value"] == 10


def test_unknown_entity_never_guessed():
    args = case()
    args["entity"] = "unknown"
    result = d3.evaluate(**args)
    assert all(item["value"] is None and "ENTITY_CLASS_UNRESOLVED" in item["blocker_reason_codes"] for item in result.values())


def test_retained_blanket_ban_becomes_field_scoped_reason_without_a_value():
    args = case()
    args["rights"] = {}
    methods = {"P/E": {"status": "INPUT_BLOCKED", "value": None,
        "blocker_reason_codes": ["PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS"]}}
    d3.apply(methods, **args)
    assert methods["P/E"]["value"] is None
    assert methods["P/E"]["blocker_reason_codes"] == [d3.RIGHTS_BLOCKED]


@pytest.mark.parametrize("change,reason", [
    ({"monetary_basis": {}}, "PROVIDER_MONETARY_BASIS_UNRESOLVED"),
    ({"statement_scope": "unknown"}, "PROVIDER_STATEMENT_SCOPE_UNRESOLVED"),
    ({"knowledge_available_at": "2026-01-01"}, "PROVIDER_FRESHNESS_OR_KNOWLEDGE_TIME_UNRESOLVED"),
    ({"knowledge_available_at": "2027-01-01T00:00:00+07:00"}, "PROVIDER_INPUT_AFTER_DECISION_SESSION"),
    ({"period_semantic_state": "UNKNOWN_DURATION"}, "PROVIDER_PERIOD_DURATION_UNRESOLVED"),
    ({"reported_value": float("nan")}, "PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED"),
])
def test_semantics_fail_closed(change, reason):
    args = case()
    args["rows"][0].update(change)
    value, blocker = d3.qualify(args["rows"][0], session=args["session"], rights=args["rights"])
    assert value is None and blocker == reason


def test_no_total_profit_alias_no_debt_alias_and_no_ebitda_without_da():
    args = case()
    args["rows"] = [r for r in args["rows"] if r["canonical_metric"] not in
                    {"attributable_net_income", "total_interest_bearing_debt", "depreciation_and_amortization"}]
    args["rows"].append({**args["rows"][0], "canonical_metric": "net_income", "reported_value": 999})
    result = d3.evaluate(**args)
    assert all(result[k]["value"] is None for k in ("P/E", "EPS", "EV", "EBITDA", "EV/EBITDA"))


def test_period_and_provider_mismatches_block_derived_values():
    args = case()
    next(r for r in args["rows"] if r["canonical_metric"] == "shareholders_equity")["period_end"] = "2025-09-30"
    assert d3.evaluate(**args)["ROE"]["value"] is None


def test_official_and_d2_precedence_and_legacy_paths_unchanged():
    args = case()
    methods = {"P/E": {"status": "READY", "value": 7, "tier": "QUALIFIED_OFFICIAL"},
               "P/E_TTM": {"status": "RESEARCH_USABLE", "value": 8, "evidence_tier": "D2"},
               "P/B": {"status": "PE_NOT_MEANINGFUL", "value": None}}
    before = deepcopy(methods)
    d3.apply(methods, **args)
    assert all(methods[k] == v for k, v in before.items())
    assert _select_headline_method({"P/E": before["P/E"], "P/E_TTM": {"tier": d3.TIER, "status": "RESEARCH_USABLE", "value": 2}}, "P/E")[0] == "P/E"
    # Calls without provider input retain the original shape and results.
    record = {"entity_class": "corporate", "share_basis_input": args["share"], "metrics": {"market_cap": args["market_cap"]}}
    legacy = owner.evaluate_ticker_valuation(ticker="TEST", feature_record=None, valuation_record=record, decision_session=args["session"])
    extended = owner.evaluate_ticker_valuation(ticker="TEST", feature_record=None, valuation_record=record,
        decision_session=args["session"], provider_financial_rows=[], provider_valuation_rights={})
    assert "EPS" not in legacy["methods"]
    assert {k: extended["methods"][k] for k in legacy["methods"]} == legacy["methods"]


def test_label_propagation_to_axis_full_universe_summary_and_cockpit():
    args = case()
    record = {"entity_class": "corporate", "share_basis_input": args["share"], "metrics": {"market_cap": args["market_cap"]}}
    row = owner.evaluate_ticker_valuation(ticker="TEST", feature_record=None, valuation_record=record,
        decision_session=args["session"], provider_financial_rows=args["rows"], provider_valuation_rights=args["rights"])
    row = owner.attach_peer_relative({"TEST": row})["TEST"]
    assert row["peer_relative"]["P/E"]["status"] == "NOT_COMPARABLE"
    axis = owner.valuation_axis(ticker="TEST", decision_session=args["session"], valuation_artifact=None,
        feature_store=None, row=row, freshness={"freshness_status": "CURRENT"})
    cockpit = _valuation_view({"valuation": axis})
    summary = evaluate_valuation_context(row, {}, decision_session=args["session"])[0]
    assert summary["research_metrics"]["EPS"]["tier"] == d3.TIER
    assert summary["pe_basis"]["tier"] == d3.TIER
    for metric in d3.NEW_METRICS:
        for key in d3.METHOD_FIELDS:
            if key in row["methods"][metric]:
                assert cockpit["method_diagnostics"][metric][key] == row["methods"][metric][key]
