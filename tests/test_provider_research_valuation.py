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
        "surfaces": {s: "ALLOWED" for s in d3.PRIVATE_SURFACES} | {d3.PUBLIC_SURFACE: "STATUS_ONLY"},
        "retrieval_date": "2026-11-29", "rights_verification": "SYNTHETIC_TEST_ONLY",
        "source": "SYNTHETIC_TEST_ONLY", "attribution": d3.ATTRIBUTION,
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
    {"surfaces": {}}, {"surfaces": {"LOCAL": "STATUS_ONLY"}}, {"derived_research": False},
    {"source_sha256": "c" * 64}, {"canonical_fields": []}, {"review_decision_id": None}, {"terms_evidence_ref": None},
])
def test_rights_exact_fields_and_distribution_required(grant_change):
    args = case()
    args["rights"]["grants"][0].update(grant_change)
    assert all(item["value"] is None for item in d3.evaluate(**args).values())


@pytest.mark.parametrize("provider", ["Vietstock", "VIETSTOCK_FINANCE_STANDARD", "Vietstock Finance Standard"])
def test_owner_vietstock_grant_allows_private_research_and_denies_public_values(provider):
    from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT, OWNER_ATTRIBUTION
    rights = d3.load_rights()
    grants = rights["grants"]
    assert {g["provider"] for g in grants if g["status"] == "REVIEWED_ALLOWED"} == {"VCI", "KBS", "Vietstock"}
    assert all(g["surfaces"][d3.PUBLIC_SURFACE] != "ALLOWED" for g in grants)
    grant = next(g for g in grants if g["grant_id"] == OWNER_GRANT)
    assert grant["rights_verification"] == "OWNER_CONFIRMED_PAID_ACCOUNT_PERSONAL_RESEARCH"
    assert grant["surfaces"][d3.PUBLIC_SURFACE] == "DENY"
    args = case()
    args["rights"] = rights
    for row in args["rows"]:
        row["source_lineage"]["provider"] = provider
    for surface in d3.PRIVATE_SURFACES:
        result = d3.evaluate(**args, surface=surface)
        assert result["EPS"]["value"] == 10
        assert result["EPS"]["tier"] == "PROVIDER_RESEARCH"
        assert result["EPS"]["attribution"] == OWNER_ATTRIBUTION
        assert result["EPS"]["rights_grant_ids"] == [OWNER_GRANT]
    assert all(item["value"] is None for item in d3.evaluate(**args, surface=d3.PUBLIC_SURFACE).values())
    public = d3.project_surface(result)
    for item in public.values():
        assert item.get("value") is None
        if item.get("distribution_status") == "DENY":
            assert item["availability"] == "UNAVAILABLE"
            assert "freshness" not in item and "source_fact_refs" not in item
    assert d3.project_surface(public) == public
    # An unrelated grant cannot open Vietstock or a news source.
    args["rights"] = case()["rights"]
    assert all(item["value"] is None for item in d3.evaluate(**args).values())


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
    assert extended == legacy  # Empty inputs must not grow artifacts or change their identities.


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


@pytest.mark.parametrize("surface", sorted(d3.PRIVATE_SURFACES))
def test_private_surfaces_keep_values_attribution_and_verification(surface):
    args = case()
    result = d3.evaluate(**args, surface=surface)
    assert result["P/E"]["value"] == 10
    assert result["P/E"]["distribution_surface"] == surface
    assert result["P/E"]["attribution"] == d3.ATTRIBUTION
    assert result["P/E"]["rights_verification"] == "SYNTHETIC_TEST_ONLY"
    assert d3.project_surface(result, surface, rights=args["rights"]) == result


def test_public_strips_legacy_and_new_values_operands_peers_and_formatted_aliases():
    args = case()
    methods = d3.evaluate(**args)
    methods["P/B_CURRENT_RESEARCH"] = {"status": "RESEARCH_USABLE", "value": 1.2,
        "numerator_value_vnd": 999, "peer_relative": {"percentile": 80},
        "common_shareholder_comparison": {"multiple": 1.2}, "freshness": {"period_age_days": 20}}
    private = {"valuation": {"method_diagnostics": methods, "pe_value": 10,
                              "summary": "P/B is 1.2"}, "close": 5000}
    original = deepcopy(private)
    public = d3.project_surface(private)
    assert private == original
    assert public["close"] == 5000
    assert public["valuation"]["pe_value"] is None
    assert public["valuation"]["summary"] is None
    for metric, item in public["valuation"]["method_diagnostics"].items():
        assert item["value"] is None, metric
        assert "numerator_value_vnd" not in item and "peer_relative" not in item
    assert public["valuation"]["method_diagnostics"]["P/B_CURRENT_RESEARCH"]["freshness"] == {"period_age_days": 20}
    assert all(item["value"] is None for item in d3.evaluate(**args, surface=d3.PUBLIC_SURFACE).values())
    with pytest.raises(ValueError, match="UNKNOWN_DISTRIBUTION_SURFACE"):
        d3.project_surface(private, "TYPO")


def test_official_denominator_requires_independent_public_price_rights():
    method = {"tier": "QUALIFIED_OFFICIAL", "status": "RESEARCH_USABLE", "value": 5,
              "numerator_price_input": {"provider": "TEST_PRICE", "source_sha256": "a" * 64}}
    blocked = d3.public_method(method, "P/E", rights={})
    assert blocked["value"] is None
    assert blocked["distribution_reason"] == "PUBLIC_PRICE_INPUT_DISTRIBUTION_RIGHTS_UNVERIFIED"
    rights = {"price_input_grants": [{"status": "REVIEWED_ALLOWED", "provider": "TEST_PRICE",
        "source_sha256": "a" * 64, "grant_id": "SYNTHETIC", "terms_evidence_ref": "SYNTHETIC",
        "surfaces": {d3.PUBLIC_SURFACE: "ALLOWED"}}]}
    assert d3.public_method(method, "P/E", rights=rights)["value"] == 5
    assert d3.public_method(method, "ROE", rights={})["value"] == 5


def test_public_workspace_read_model_removes_legacy_numbers():
    from stocklookup_core.decision.workspace_public_read_model import build_public_read_model
    payload = {"cards": {"TEST": {"valuation": {"method_diagnostics": {
        "P/B_CURRENT_RESEARCH": {"status": "RESEARCH_USABLE", "value": 1.2}}}}}}
    _, shards = build_public_read_model(payload)
    card = next(iter(shards.values()))["tickers"]["TEST"]
    assert card["valuation"]["method_diagnostics"]["P/B_CURRENT_RESEARCH"]["value"] is None


def test_private_projection_checks_target_surface_and_keeps_all_labels():
    args = case()
    methods = d3.evaluate(**args)
    private = d3.project_surface(methods, "PRIVATE_AI_HANDOFF", rights=args["rights"])
    assert private["EPS"]["value"] == 10
    assert private["EPS"]["distribution_surface"] == "PRIVATE_AI_HANDOFF"
    for key in d3.METHOD_FIELDS:
        if key != "distribution_surface":
            assert private["EPS"][key] == methods["EPS"][key]
    args["rights"]["grants"][0]["surfaces"]["PRIVATE_CONSUMER"] = "DENY"
    denied = d3.project_surface(methods, "PRIVATE_CONSUMER", rights=args["rights"])
    assert denied["EPS"]["value"] is None
    assert "source_fact_refs" not in denied["EPS"]


def test_public_projection_aliases_provider_tiers_and_idempotence():
    payload = {"pe_multiple": 12.3, "pb_multiple": "1.25", "ps_multiple": 1, "ps_ttm": 2,
               "financial": {"authority_tier": "PROVIDER_RESEARCH", "value": 500,
                             "operands": {"profit": 100}}, "close": 12345}
    public = d3.project_surface(payload)
    assert public["close"] == 12345
    assert all(public[k] is None for k in ("pe_multiple", "pb_multiple", "ps_multiple", "ps_ttm"))
    assert public["financial"]["value"] is None
    assert "operands" not in public["financial"]
    assert d3.project_surface(public) == public


def test_public_projection_preserves_exact_lineage_without_exempting_numeric_bodies():
    refs = {"valuation": {"artifact_identity": "valuation:fixture", "contract_version": "v1",
                          "session": "2026-11-28", "freshness_state": "CURRENT_SESSION_COHERENT"}}
    payload = {"source": {"input_artifacts": refs, "output_artifacts": {"valuation": "valuation:out"}},
               "source_artifact_identities": {"current_valuation": "valuation:fixture"},
               "valuation": {"methods": {"P/E": {"value": 10, "status": "RESEARCH_USABLE"}}}}
    before = deepcopy(payload)
    public = d3.project_surface(payload)
    assert public["source"] == payload["source"]
    assert public["source_artifact_identities"] == payload["source_artifact_identities"]
    assert public["valuation"]["methods"]["P/E"]["value"] is None
    assert public["valuation"]["methods"]["P/E"]["distribution_status"] == "STATUS_ONLY"
    assert d3.project_surface(public) == public and payload == before
    # A numeric body under a lineage key is not an identity reference.
    forged = {"source": {"input_artifacts": {"valuation": {"artifact_identity": "valuation:fixture", "value": 10}}}}
    restricted = d3.project_surface(forged)["source"]["input_artifacts"]["valuation"]
    assert restricted["value"] is None


@pytest.mark.parametrize("filename,content", [
    ("screen_snapshot.csv", "ticker,pb_multiple,close\nTEST,1.2,5000\n"),
    ("analysis_latest.json", '{"TEST":{"valuation":{"pb_multiple":1.2},"close":5000}}'),
    ("macro_snapshot.js", 'window.TEST = {"TEST":{"pb_multiple":1.2,"close":5000}};\n'),
])
def test_publisher_projects_legacy_assets_without_changing_source(tmp_path, filename, content):
    from publish_dashboard import public_artifact_content
    source = tmp_path / filename
    source.write_text(content, encoding="utf-8")
    public = public_artifact_content(source)
    assert "1.2" not in public
    assert "5000" in public
    assert source.read_text(encoding="utf-8") == content
