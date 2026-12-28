"""D3 synthetic contract cases. Fixture grants are never real licence evidence."""
from copy import deepcopy

import pytest

from stocklookup_core.valuation import provider_research_valuation as d3
from stocklookup_core.valuation import current_research_valuation_context as owner
from stocklookup_core.decision.integrated_investment_decision_product import _select_headline_method, evaluate_valuation_context
from stocklookup_core.decision.investment_decision_workspace_projection import _valuation_view
from stocklookup_core.evidence.polymorphic_current_strategy_classification import _valuation_requirement


def case(extra_amounts=None):
    amounts = {"attributable_net_income": 100, "shareholders_equity": 500,
               "revenue": 2000, "operating_profit": 140, "depreciation_and_amortization": 20,
               "total_interest_bearing_debt": 200, "cash_and_cash_equivalents": 50, "total_assets": 1000}
    stocks = {"shareholders_equity", "total_interest_bearing_debt", "cash_and_cash_equivalents", "total_assets",
              "parent_equity", "total_equity", "investments_in_associates", "non_controlling_interests"}
    monetary = {"currency": "VND", "native_scale": "units", "normalized_unit": "VND", "multiplier_to_vnd": 1,
                "basis_status": "RESEARCH_CONTRACT_QUALIFIED", "basis_source": "SYNTHETIC_TEST_SCHEMA"}
    amounts.update(extra_amounts or {})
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


NCI = {"parent_equity": 500, "total_equity": 560}  # NCI = 60 at book value


def test_formulas_and_tier_never_official_or_pit():
    result = d3.evaluate(**case(NCI))
    expected = {"P/E": 10, "P/B": 2, "P/S": .5, "EPS": 10, "BVPS": 50, "EBITDA": 160,
                "EV": 1210, "EV/EBITDA": 1210 / 160, "EV/Sales": .605,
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
    assert {g["provider"] for g in grants if g["status"] == "REVIEWED_ALLOWED"} == {"VCI", "KBS", "Vietstock", "Algolab"}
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
    for metric in methods:
        item = public["valuation"]["method_diagnostics"][metric]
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
        if key != "distribution_surface" and key in methods["EPS"]:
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


def retained_shape_case():
    """Synthetic values in the real semantic-envelope shape; never source evidence."""
    args = case()
    for row in args["rows"]:
        row["statement_family"] = ("balance_sheet" if row["period_semantic_state"] == "POINT_IN_TIME_BALANCE_SHEET"
                                   else "income_statement")
        row["monetary_basis"] = {}
        row["retrieval_or_observation_timestamp"] = row.pop("knowledge_available_at")
        row.pop("knowledge_time_basis")
        row.update(timestamp_root_cause=None, metadata_missing={"timestamp": False})
    return args


def pinned_verdict():
    from pathlib import Path
    from stocklookup_core.financial.provider_financial_monetary_basis_verdict import resolve
    return resolve(Path(__file__).resolve().parents[1])


def test_pinned_vci_balance_proof_and_retained_acquisition_time_unblock_bvps_only():
    args = retained_shape_case()
    original = deepcopy(args)
    args["semantic_basis_verdict"] = pinned_verdict()
    result = d3.evaluate(**args)
    assert result["BVPS"]["value"] == 50
    assert result["P/B"]["value"] == 2
    assert result["EPS"]["value"] is None  # income has no shape proof
    assert "NCI_NOT_DEDUCTED" in result["BVPS"]["labels"]
    ref = result["BVPS"]["source_fact_refs"][0]
    assert ref["monetary_basis_source"].endswith(":VCI:balance_sheet")
    assert result["BVPS"]["freshness"]["knowledge_available_at"] == "2026-01-01T10:00:00+07:00"
    assert args["rows"] == original["rows"]


def test_verdict_tamper_and_other_provider_never_borrow_vci_units():
    args = retained_shape_case()
    verdict = pinned_verdict()
    verdict["semantic_basis_registry"]["contracts"]["VCI:balance_sheet"]["multiplier_to_vnd"] = 1000000
    args["semantic_basis_verdict"] = verdict
    assert d3.evaluate(**args)["BVPS"]["value"] is None
    args["semantic_basis_verdict"] = pinned_verdict()
    args["rights"]["grants"][0]["provider"] = "KBS"
    for row in args["rows"]:
        row["source_lineage"]["provider"] = "KBS"
    assert d3.evaluate(**args)["BVPS"]["value"] is None


@pytest.mark.parametrize("difference", ["ticker", "period_end", "native_period_label", "statement_family", "source_sha256", "source_file", "provider"])
def test_scope_transport_requires_exact_payload_statement_period(difference):
    row = retained_shape_case()["rows"][1]
    row["native_period_label"] = "2025-Q4"
    donor = deepcopy(row)
    donor["source_lineage"]["fact_id"] = "synthetic_scope_donor"
    row["statement_scope"] = "unknown"
    if difference in {"source_sha256", "source_file", "provider"}:
        donor["source_lineage"][difference] = "different"
    else:
        donor[difference] = "different"
    assert d3.prepare_rows([row, donor], pinned_verdict())[0]["statement_scope"] == "unknown"


def test_scope_transport_provenance_and_conflicts_without_zero_nci_inference():
    row = retained_shape_case()["rows"][1]
    donor = deepcopy(row)
    donor["source_lineage"]["fact_id"] = "synthetic_scope_donor"
    row["statement_scope"] = "unknown"
    prepared = d3.prepare_rows([row, donor], pinned_verdict())[0]
    assert prepared["statement_scope"] == "consolidated"
    assert prepared["scope_evidence"]["source_fact_refs"][0]["fact_id"] == "synthetic_scope_donor"
    assert d3.prepare_rows([row], pinned_verdict())[0]["statement_scope"] == "unknown"
    conflicting = deepcopy(donor)
    conflicting["statement_scope"] = "separate"
    prepared = d3.prepare_rows([row, donor, conflicting], pinned_verdict())[0]
    assert "PROVIDER_SCOPE_CONFLICT" in prepared["blocker_reason_codes"]


@pytest.mark.parametrize("change", [
    {"metadata_missing": {"timestamp": True}}, {"timestamp_root_cause": "MISSING"},
    {"retrieval_or_observation_timestamp": None}, {"lineage_complete": False},
])
def test_acquisition_time_transport_requires_retained_metadata(change):
    row = retained_shape_case()["rows"][1]
    row.update(change)
    assert "knowledge_available_at" not in d3.prepare_rows([row], pinned_verdict())[0]


def test_transported_time_still_rejects_future_and_naive_observations():
    args = retained_shape_case()
    args["semantic_basis_verdict"] = pinned_verdict()
    for timestamp, code in [("2027-01-01T00:00:00+07:00", "PROVIDER_INPUT_AFTER_DECISION_SESSION"),
                            ("2026-01-01", "PROVIDER_FRESHNESS_OR_KNOWLEDGE_TIME_UNRESOLVED")]:
        for row in args["rows"]:
            row["retrieval_or_observation_timestamp"] = timestamp
        assert code in d3.evaluate(**args)["BVPS"]["blocker_reason_codes"]


def test_annual_label_is_accepted_only_with_annual_duration_and_consistent_year():
    args = case()
    assert d3.evaluate(**args)["P/E"]["value"] == 10
    args["rows"][0]["native_period_label"] = "2024"
    assert "PROVIDER_REPORTING_PERIOD_CONFLICT" in d3.evaluate(**args)["P/E"]["blocker_reason_codes"]
    args["rows"][0].update(native_period_label="2025", period_start="2025-10-01")
    assert "PROVIDER_PERIOD_DURATION_CONFLICT" in d3.evaluate(**args)["P/E"]["blocker_reason_codes"]


def test_quarter_parent_is_never_fabricated_into_annual_or_ttm():
    args = case()
    for row in args["rows"]:
        row["native_period_label"] = "2025-Q4"
        if row["period_semantic_state"] == "ANNUAL":
            row.update(period_semantic_state="STANDALONE_QUARTER", period_start="2025-10-01")
    result = d3.evaluate(**args)
    assert result["EPS"]["value"] == 10
    for method, duration in [("P/E", "ANNUAL"), ("P/E_TTM", "TTM")]:
        assert result[method]["value"] is None
        expected = ("PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL" if duration == "ANNUAL"
                    else "PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED")
        assert expected in result[method]["blocker_reason_codes"]


def test_parent_aliases_are_explicit_and_total_profit_is_excluded():
    for alias in d3.PARENT:
        args = case()
        args["rows"][0]["canonical_metric"] = alias
        args["rights"]["grants"][0]["canonical_fields"].append(alias)
        assert d3.evaluate(**args)["P/E"]["value"] == 10
    args = case()
    args["rows"][0]["canonical_metric"] = "net_income"
    assert d3.evaluate(**args)["P/E"]["value"] is None


def test_not_applicable_is_preserved_and_repaired_entity_has_no_stale_blocker():
    args = case()
    methods = {"P/B": {"status": "NOT_APPLICABLE", "value": None, "blocker_reason_codes": ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]}}
    before = deepcopy(methods)
    d3.apply(methods, **args)
    assert methods["P/B"] == before["P/B"]
    args["rights"] = {}
    methods = {"P/E": {"status": "INPUT_BLOCKED", "value": None, "blocker_reason_codes": [
        "ENTITY_CLASS_UNRESOLVED", "PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS"]}}
    d3.apply(methods, **args)
    assert "ENTITY_CLASS_UNRESOLVED" not in methods["P/E"]["blocker_reason_codes"]
    from stocklookup_core.evidence.entity_classification_contract import resolve_current_research_entity_applicability
    resolved = resolve_current_research_entity_applicability(["A32", "SYNTHETIC_UNCLASSIFIED"])["records"]
    assert resolved["A32"]["entity_class"] == "corporate"
    assert resolved["SYNTHETIC_UNCLASSIFIED"]["entity_class"] == "unknown"


def composed_debt_case():
    args = retained_shape_case()
    debt = next(r for r in args["rows"] if r["canonical_metric"] == "total_interest_bearing_debt")
    for field, amount, observation in [("short_term_interest_bearing_debt", 70, "short-observation"),
                                        ("long_term_interest_bearing_debt", 130, "long-observation")]:
        part = deepcopy(debt)
        part.update(canonical_metric=field, reported_value=amount)
        part["source_lineage"].update(fact_id=field, source_observation_ids=[observation])
        args["rows"].append(part)
    debt["source_lineage"].update(provider=None, source_sha256=None, source_file=None,
                                  source_observation_ids=["short-observation", "long-observation"])
    debt.update(lineage_complete=False, missing_lineage_fields=["provider", "source_sha256", "source_file"],
                blocker_reason_codes=["FINANCIAL_REVIEW_LINEAGE_INCOMPLETE"],
                retrieval_or_observation_timestamp=None, timestamp_root_cause="G_RAW_OBSERVATION_MISSING_SCRAPED_AT_COLUMN",
                metadata_missing={"timestamp": True})
    args["semantic_basis_verdict"] = pinned_verdict()
    return args


def test_composed_debt_lineage_repaired_only_from_exact_retained_operands():
    args = composed_debt_case()
    original = deepcopy(args["rows"])
    result = d3.evaluate(**args)
    # The pinned VCI verdict does not cover parent/total equity, so the NCI leg of the bridge is
    # honestly unresolved and EV is blocked -- but the repaired debt component itself is intact.
    assert result["EV"]["value"] is None
    assert result["EV"]["blocker_reason_codes"] == ["EV_NCI_UNRESOLVED"]
    debt = next(c for c in result["EV"]["ev_bridge"]["components"] if c["component"].startswith("interest_bearing_debt"))
    assert debt["value"] == 200 and debt["status"] == "QUALIFIED_INPUT"
    assert args["rows"] == original
    assert d3.project_surface(result)["EV"]["value"] is None


@pytest.mark.parametrize("mismatch", ["sum", "observation_id", "source_sha256", "period", "scope", "timestamp", "conflict", "missing_operand", "duplicate_operand"])
def test_composed_debt_cannot_be_reconstructed_from_near_matches(mismatch):
    args = composed_debt_case()
    short = next(r for r in args["rows"] if r["canonical_metric"] == "short_term_interest_bearing_debt")
    if mismatch == "sum":
        short["reported_value"] += 1
    elif mismatch == "observation_id":
        short["source_lineage"]["source_observation_ids"] = ["different"]
    elif mismatch == "source_sha256":
        short["source_lineage"]["source_sha256"] = "different"
    elif mismatch == "period":
        short["period_end"] = "2025-09-30"
    elif mismatch == "scope":
        short["statement_scope"] = "standalone"
    elif mismatch == "timestamp":
        short["retrieval_or_observation_timestamp"] = "2026-01-02T10:00:00+07:00"
    elif mismatch == "conflict":
        short["source_conflicts"] = ["SYNTHETIC_CONFLICT"]
    elif mismatch == "missing_operand":
        args["rows"].remove(short)
    else:
        args["rows"].append(deepcopy(short))
    result = d3.evaluate(**args)["EV"]
    assert result["value"] is None
    assert "PROVIDER_DERIVED_COMPONENT_LINEAGE_UNRESOLVED" in result["blocker_reason_codes"]


def ttm_case(*, ytd=False, weighted=False):
    import calendar
    args = case()
    template = args["rows"][0]
    args["rows"] = [r for r in args["rows"] if r["canonical_metric"] not in d3.PARENT]
    args["share"]["observation_date"] = "2026-01-01"
    for q, amount in enumerate((10, 20, 30, 40), 1):
        row = deepcopy(template)
        row.update(native_period_label=f"2025-Q{q}", period_end=f"2025-{q * 3:02d}-{calendar.monthrange(2025, q * 3)[1]}",
                   period_start=f"2025-{1 if ytd else q * 3 - 2:02d}-01", statement_family="income_statement",
                   period_semantic_state="YTD_CUMULATIVE_INTERIM" if ytd else "STANDALONE_QUARTER",
                   reported_value=sum((10, 20, 30, 40)[:q]) if ytd else amount)
        row["source_lineage"].update(fact_id=f"profit-Q{q}", raw_item_id="attributable_to_parent_company")
        if ytd:
            row.update(reported_cumulative_state="cumulative_ytd", period_semantic_method="SYNTHETIC_EXPLICIT_YTD",
                       period_semantic_evidence={"source_sha256": "a" * 64, "provider_label": "year-to-date"})
        args["rows"].append(row)
        if weighted:
            wa = deepcopy(row)
            wa.update(canonical_metric=d3.WEIGHTED_SHARES, reported_value=5 + q,
                      period_start=f"2025-{q * 3 - 2:02d}-01", period_semantic_state="STANDALONE_QUARTER",
                      unit="shares", share_basis="weighted_average_basic", share_adjustment_basis="SYNTHETIC_COMPARABLE_2025",
                      basic_earnings_parent_profit_reconciled=True)
            wa["source_lineage"].update(fact_id=f"weighted-Q{q}", raw_item_id="weighted_average_basic_shares")
            args["rows"].append(wa)
    args["rights"]["grants"][0]["canonical_fields"].append(d3.WEIGHTED_SHARES)
    return args


@pytest.mark.parametrize("ytd", [False, True])
def test_four_standalone_quarters_or_proven_ytd_and_distinct_eps(ytd):
    args = ttm_case(ytd=ytd, weighted=True)
    result = d3.evaluate(**args)
    days = [90, 91, 92, 92]
    weighted = sum(d * s for d, s in zip(days, (6, 7, 8, 9))) / 365
    expected = {"P/E_TTM": 10, "EPS_TTM_PROXY_CURRENT_SHARES": 10,
                "EPS_TTM_WEIGHTED_AVG": 100 / weighted, "earnings_yield_TTM": .1, "ROE_TTM": .2, "ROA_TTM": .1}
    for metric, value in expected.items():
        item = result[metric]
        assert item["value"] == pytest.approx(value), item
        assert item["method"] == d3.TTM_METHOD
        assert item["quarters_used"] == [f"2025-Q{q}" for q in range(1, 5)]
        assert item["quarter_vintages"] and item["source_fact_refs"]
        assert set(d3.LABELS) <= set(item["labels"])
        assert item["freshness"]["maximum_latest_completed_quarter_lag"] == 4
        assert d3.project_surface(result)[metric]["value"] is None
    assert result["P/E_TTM"]["eps_basis"] == "EPS_TTM_PROXY_CURRENT_SHARES"
    assert result["EPS_TTM_PROXY_CURRENT_SHARES"]["display_label"] == "earnings per current share proxy"
    assert result["EPS_TTM_PROXY_CURRENT_SHARES"]["share_basis_date"] == "2026-01-01"
    assert result["EPS_TTM_WEIGHTED_AVG"]["share_basis_label"] == "WEIGHTED_AVERAGE_BASIC"
    assert "EPS_TTM" not in result
    assert result["P/E"]["value"] is None  # no annual denominator invented


@pytest.mark.parametrize("failure,code", [
    ("gap", "PROVIDER_TTM_QUARTER_GAP"),
    ("scope", "PROVIDER_TTM_SCOPE_BASIS_OR_PARENT_IDENTITY_MISMATCH"),
    ("scale", "PROVIDER_TTM_SCOPE_BASIS_OR_PARENT_IDENTITY_MISMATCH"),
    ("period", "PROVIDER_PERIOD_DURATION_CONFLICT"),
    ("ca", "PROVIDER_TTM_CORPORATE_ACTION_OR_PERIOD_COMPARABILITY_UNRESOLVED"),
    ("fiscal", "PROVIDER_TTM_CORPORATE_ACTION_OR_PERIOD_COMPARABILITY_UNRESOLVED"),
    ("stale", "PROVIDER_FINANCIAL_PERIOD_STALE"),
    ("future", "PROVIDER_INPUT_AFTER_DECISION_SESSION"),
    ("vintage", "PROVIDER_TTM_VINTAGE_UNRESOLVED"),
    ("restatement", "PROVIDER_TTM_RESTATEMENT_CONFLICT"),
])
def test_ttm_fail_closed(failure, code):
    args = ttm_case()
    row = next(r for r in args["rows"] if r["canonical_metric"] in d3.PARENT)
    if failure == "gap":
        args["rows"].remove(row)
    elif failure == "scope":
        row["statement_scope"] = "separate"
    elif failure == "scale":
        row["monetary_basis"] = {**row["monetary_basis"], "multiplier_to_vnd": 1000}
    elif failure == "period":
        row["period_start"] = "2025-02-01"
    elif failure == "ca":
        row["corporate_action_conflict"] = True
    elif failure == "fiscal":
        row["fiscal_year_change"] = True
    elif failure == "stale":
        args["session"] = "2027-02-01"
    elif failure == "future":
        row["knowledge_available_at"] = "2027-01-01T00:00:00+07:00"
    elif failure == "vintage":
        row.pop("knowledge_available_at")
    else:
        args["rows"].append({**row, "reported_value": 999})
    item = d3.evaluate(**args)["P/E_TTM"]
    assert item["value"] is None
    assert code in item["blocker_reason_codes"]


def test_ttm_latest_restatement_wins_without_fallback_or_order_dependence():
    args = ttm_case()
    row = next(r for r in args["rows"] if r["canonical_metric"] in d3.PARENT)
    revised = deepcopy(row)
    revised.update(reported_value=15, knowledge_available_at="2026-01-02T10:00:00+07:00")
    args["rows"].append(revised)
    first = d3.evaluate(**args)
    assert first["P/E_TTM"]["value"] == pytest.approx(1000 / 105)
    assert first["P/E_TTM"]["quarter_vintages"][0]["vintage"] == revised["knowledge_available_at"]
    args["rows"].reverse()
    assert d3.evaluate(**args) == first
    revised["monetary_basis"] = {}
    assert d3.evaluate(**args)["P/E_TTM"]["value"] is None


@pytest.mark.parametrize("failure", ["label", "identity", "snapshot"])
def test_ytd_differencing_needs_explicit_identity_and_compatible_vintage(failure):
    args = ttm_case(ytd=True)
    row = [r for r in args["rows"] if r["canonical_metric"] in d3.PARENT][1]
    if failure == "label":
        row.pop("reported_cumulative_state")
    elif failure == "identity":
        row["period_semantic_evidence"] = {}
    else:
        row["source_lineage"]["source_file"] = "DIFFERENT_SNAPSHOT"
    assert d3.evaluate(**args)["P/E_TTM"]["value"] is None


@pytest.mark.parametrize("entity,raw", [("bank", "net_profit_atttributable_to_the_equity_holders_of_the_bank"),
    ("securities", "profit_after_tax_for_shareholders_of_the_parents_company"),
    ("finance_company", "net_profit_attributable_to_the_equity_holders_of_the_bank")])
def test_ttm_sector_parent_line_must_match_own_form(entity, raw):
    args = ttm_case()
    args["entity"] = entity
    assert "PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:" + entity in d3.evaluate(**args)["P/E_TTM"]["blocker_reason_codes"]
    for row in args["rows"]:
        if row["canonical_metric"] in d3.PARENT:
            row["source_lineage"]["raw_item_id"] = raw
    assert d3.evaluate(**args)["P/E_TTM"]["value"] == 10


@pytest.mark.parametrize("failure", ["missing", "ytd", "unit", "basis", "adjustment", "earnings", "period", "date"])
def test_weighted_average_eps_cannot_use_current_or_unproven_shares(failure):
    args = ttm_case(weighted=True)
    row = next(r for r in args["rows"] if r["canonical_metric"] == d3.WEIGHTED_SHARES)
    if failure == "missing":
        args["rows"].remove(row)
    elif failure == "ytd":
        row["period_semantic_state"] = "YEAR_TO_DATE"
    elif failure == "unit":
        row["unit"] = "unknown"
    elif failure == "basis":
        row["share_basis"] = "current"
    elif failure == "adjustment":
        row["share_adjustment_basis"] = "DIFFERENT"
    elif failure == "earnings":
        row["basic_earnings_parent_profit_reconciled"] = False
    elif failure == "period":
        row["period_end"] = "2025-03-30"
    else:
        row["knowledge_available_at"] = "2027-01-01T00:00:00+07:00"
    result = d3.evaluate(**args)
    assert result["EPS_TTM_PROXY_CURRENT_SHARES"]["value"] == 10
    assert result["EPS_TTM_WEIGHTED_AVG"]["value"] is None
    assert "WEIGHTED_AVERAGE_SHARES_UNAVAILABLE" in result["EPS_TTM_WEIGHTED_AVG"]["blocker_reason_codes"]


def test_ttm_precedence_private_projection_and_share_ca_gate():
    args = ttm_case(weighted=True)
    methods = {"P/E_TTM": {"status": "RESEARCH_USABLE", "value": 7, "evidence_tier": "D2"},
               "EPS_TTM_WEIGHTED_AVG": {"status": "READY", "value": 12, "tier": "QUALIFIED_OFFICIAL"}}
    before = deepcopy(methods)
    d3.apply(methods, **args)
    assert all(methods[k] == v for k, v in before.items())
    args["share"]["research_proxy_eligible"] = False
    result = d3.evaluate(**args)
    assert result["EPS_TTM_PROXY_CURRENT_SHARES"]["value"] is None
    assert result["EPS_TTM_WEIGHTED_AVG"]["value"] is not None
    row = owner.evaluate_ticker_valuation(ticker="TEST", feature_record=None,
        valuation_record={"entity_class": "corporate", "share_basis_input": args["share"], "metrics": {"market_cap": args["market_cap"]}},
        decision_session=args["session"], provider_financial_rows=args["rows"], provider_valuation_rights=args["rights"])
    axis = owner.valuation_axis(ticker="TEST", decision_session=args["session"], valuation_artifact=None,
        feature_store=None, row=row, freshness={"freshness_status": "CURRENT"})
    cockpit = _valuation_view({"valuation": axis})
    for metric in ("P/E_TTM", "EPS_TTM_WEIGHTED_AVG", "ROE_TTM"):
        for key in d3.METHOD_FIELDS:
            if key in row["methods"][metric]:
                assert cockpit["method_diagnostics"][metric][key] == row["methods"][metric][key]


def test_later_failed_parent_vintage_survives_materializer_filter():
    args = ttm_case()
    row = deepcopy(next(r for r in args["rows"] if r["canonical_metric"] in d3.PARENT))
    row.update(source_status="conflicted", source_conflicts=["SYNTHETIC_RESTATEMENT_CONFLICT"],
               knowledge_available_at="2026-01-03T10:00:00+07:00")
    args["rows"].append(row)
    args["rows"] = [r for r in args["rows"] if d3.retain_candidate(r)]
    assert d3.evaluate(**args)["P/E_TTM"]["value"] is None
    assert d3.retain_candidate(row)
    row["canonical_metric"] = "revenue"
    assert not d3.retain_candidate(row)


def test_sector_ttm_old_unimplemented_na_becomes_specific_input_blocker():
    args = ttm_case()
    args["entity"] = "finance_company"
    methods = {"P/E_TTM": {"status": "NOT_APPLICABLE", "value": None,
                           "blocker_reason_codes": ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]}}
    d3.apply(methods, **args)
    assert methods["P/E_TTM"]["status"] == "INPUT_BLOCKED"
    assert "PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:finance_company" in methods["P/E_TTM"]["blocker_reason_codes"]
    official = {"P/E_TTM": {"status": "NOT_APPLICABLE", "tier": "QUALIFIED_OFFICIAL", "value": None,
                            "blocker_reason_codes": ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]}}
    before = deepcopy(official)
    d3.apply(official, **args)
    assert official["P/E_TTM"] == before["P/E_TTM"]


def test_ttm_latest_quarter_freshness_boundary_and_previous_year_bridge():
    args = ttm_case()
    args["session"] = "2026-12-30"  # session quarter minus latest = 4
    assert d3.evaluate(**args)["P/E_TTM"]["value"] == 10
    args["session"] = "2027-01-01"
    assert "PROVIDER_FINANCIAL_PERIOD_STALE" in d3.evaluate(**args)["P/E_TTM"]["blocker_reason_codes"]
    args = ttm_case()
    parents = [r for r in args["rows"] if r["canonical_metric"] in d3.PARENT]
    parents[0].update(native_period_label="2024-Q4", period_start="2024-10-01", period_end="2024-12-31")
    parents[3].update(native_period_label="2025-Q1", period_start="2025-01-01", period_end="2025-03-31")
    assert d3.evaluate(**args)["P/E_TTM"]["quarters_used"] == ["2024-Q4", "2025-Q1", "2025-Q2", "2025-Q3"]


def test_ytd_window_requires_preceding_operand_but_standalone_does_not():
    import calendar
    args = ttm_case(ytd=True)
    template = deepcopy(next(r for r in args["rows"] if r["canonical_metric"] in d3.PARENT))
    next_q = deepcopy(template)
    next_q.update(native_period_label="2026-Q1", period_start="2026-01-01", period_end="2026-03-31", reported_value=5)
    args["rows"].append(next_q)
    args["session"] = "2026-05-01"
    assert d3.evaluate(**args)["P/E_TTM"]["value"] == pytest.approx(1000 / 95)
    args["rows"] = [r for r in args["rows"] if r.get("native_period_label") != "2025-Q1"]
    assert "PROVIDER_TTM_YTD_PREDECESSOR_UNAVAILABLE" in d3.evaluate(**args)["P/E_TTM"]["blocker_reason_codes"]
    for row in args["rows"]:
        if row["canonical_metric"] in d3.PARENT:
            year, q = map(int, row["native_period_label"].split("-Q"))
            row.update(period_semantic_state="STANDALONE_QUARTER", period_start=f"{year}-{q*3-2:02d}-01", reported_value=10)
    assert d3.evaluate(**args)["P/E_TTM"]["value"] == 25


def test_ttm_negative_profit_is_not_positive_pe_but_yield_and_eps_survive():
    args = ttm_case()
    for row in args["rows"]:
        if row["canonical_metric"] in d3.PARENT:
            row["reported_value"] = -10
    result = d3.evaluate(**args)
    assert result["P/E_TTM"]["value"] is None
    assert result["earnings_yield_TTM"]["value"] == -.04
    assert result["EPS_TTM_PROXY_CURRENT_SHARES"]["value"] == -4


def test_empty_provider_materializer_methods_always_have_status():
    import stocklookup_core.research.canonical_daily_financial_v2_materialization as materializer
    args = case()
    result = materializer.build_evaluated_valuation_artifact(
        engine_artifact={"artifact_identity": "SYNTHETIC", "records": {}},
        raw_valuation_artifact={"records": {"TEST": {"entity_class": "corporate",
            "share_basis_input": args["share"], "metrics": {"market_cap": args["market_cap"]}}}},
        product_tickers=["TEST"], requested_at="2026-02-01T00:00:00+07:00",
        official_financial_facts=[], semantic_rows=[], decision_session=args["session"])
    assert all("status" in item for item in result["records"]["TEST"]["methods"].values())


def test_ttm_knowledge_clock_compares_instants_across_offsets():
    args = ttm_case()
    parents = [r for r in args["rows"] if r["canonical_metric"] in d3.PARENT]
    parents[0]["knowledge_available_at"] = "2026-01-01T04:00:00+00:00"
    assert d3.evaluate(**args)["P/E_TTM"]["freshness"]["knowledge_available_at"] == "2026-01-01T04:00:00+00:00"


def test_new_session_preserves_authority_but_exposes_newer_provider_window(monkeypatch):
    candidate = {"status": "RESEARCH_USABLE", "value": 13250 / 2283.1468079945357,
        "period_start": "2025-10-01", "period_end": "2026-09-30", "tier": "PROVIDER_RESEARCH",
        "provider": "VietstockOwner", "method_id": "P/E_TTM"}
    monkeypatch.setattr(d3, "evaluate", lambda **kwargs: {"P/E_TTM": candidate})
    headline = {"status": "RESEARCH_USABLE", "value": 6.827,
                "period_end": "2026-06-30", "evidence_tier": "DUAL_READER_REVIEWED_TRANSCRIPTION"}
    methods = {"P/E_TTM": headline}
    d3.apply(methods, rows=[], session="2026-12-02", entity="corporate")
    assert methods["P/E_TTM"] is headline
    assert headline["value"] == 6.827
    assert headline["evidence_tier"] == "DUAL_READER_REVIEWED_TRANSCRIPTION"
    assert headline["basis_alternatives"][0]["period_end"] == "2026-09-30"
    assert headline["precedence_note"] == "TIER_PRECEDENCE_PRESERVED_COMPARE_WINDOWS_NO_NEW_WINNER"


def test_new_session_evaluation_emits_window_and_uncheckable_pair_without_price():
    args = ttm_case(weighted=True)
    args["session"] = "2026-12-02"
    row = owner.evaluate_ticker_valuation(ticker="TEST", feature_record=None,
        valuation_record={"entity_class": "corporate", "share_basis_input": args["share"],
                          "metrics": {"market_cap": args["market_cap"]}},
        decision_session=args["session"], provider_financial_rows=args["rows"], provider_valuation_rights=args["rights"])
    pe = row["methods"]["P/E_TTM"]
    assert pe["period_end"]
    assert pe["earnings_window"]["end"] == pe["period_end"]
    assert pe["valuation_consistency"]["coherent_pair"] is False
    assert "SAME_SESSION_PRICE_UNAVAILABLE" in pe["valuation_consistency"]["reason_codes"]


def test_provider_alternative_does_not_inherit_official_public_grant():
    item = {"tier": "QUALIFIED_OFFICIAL", "value": 6.827,
        "price_input": {"provider": "DNSE", "source_sha256": "a" * 64},
        "basis_alternatives": [{"tier": "PROVIDER_RESEARCH", "value": 5.8}],
        "valuation_consistency": {"status": "INCONSISTENT", "coherent_pair": False,
                                  "pe_times_eps_price_relative_gap": .17}}
    rights = {"price_input_grants": [{"status": "REVIEWED_ALLOWED", "provider": "DNSE",
        "source_sha256": "a" * 64, "terms_evidence_ref": "fixture", "grant_id": "price-fixture",
        "surfaces": {"PUBLIC_DASHBOARD": "ALLOWED"}}]}
    public = d3.public_method(item, "P/E_TTM", rights=rights)
    assert public["value"] == 6.827
    assert "basis_alternatives" not in public
    assert public["valuation_consistency"] == {"status": "INCONSISTENT", "coherent_pair": False}
    assert item["basis_alternatives"][0]["value"] == 5.8


def test_last_trade_cap_dependent_methods_are_observe_only():
    args = case(NCI)
    args['market_cap'].update(price_basis='LAST_TRADE_AS_OF', last_trade_session='2026-01-30',
                              price_age_sessions=1, price_freshness='STALE_PRICE_LAST_TRADE',
                              price_contract='LAST_TRADE_AS_OF_RESEARCH_PRICE/v1',
                              price_calendar='OBSERVED_DNSE_MARKET_DATES', event_window_identity='SYNTHETIC')
    methods = d3.evaluate(**args)
    for name in ('P/B', 'P/S', 'P/E', 'EV', 'EV/Sales', 'P/E_TTM', 'P/S_TTM'):
        assert methods[name]['screen_eligible'] is False
        assert 'PRICE_LAST_TRADE_NOT_SESSION' in methods[name]['warnings']
        assert methods[name]['last_trade_session'] == '2026-01-30'
    assert methods['P/B']['value'] == 2
    assert methods['BVPS']['value'] == 50
    assert 'price_basis' not in methods['BVPS']
    assert d3.project_surface(methods)['P/B']['value'] is None
    summary, supports, counters, _ = evaluate_valuation_context({'methods': methods}, None)
    assert summary['status'] == 'UNAVAILABLE' and summary['screen_eligible'] is False
    assert not supports and not counters
    from stocklookup_core.decision.private_local_valuation_index import index_record
    indexed = index_record('TEST', {'methods': methods}, rights=args['rights'])
    assert indexed['metrics']['pb']['screen_eligible'] is False
    assert 'WARNING:PRICE_LAST_TRADE_NOT_SESSION' in indexed['metrics']['pb']['screen_ineligible_reasons']


def test_local_last_trade_cell_explicitly_ineligible():
    from stocklookup_core.decision.private_local_valuation_index import _cell
    cell = _cell("P/B", {"status": "RESEARCH_USABLE", "value": 2,
                         "price_basis": "LAST_TRADE_AS_OF", "screen_eligible": True,
                         "is_actionable": True})
    assert cell["screen_eligible"] is False
    assert cell["is_actionable"] is False

def test_algolab_owner_method_fallback_preserves_vietstock():
    args = case()
    args["rights"] = d3.load_rights()
    args["session"] = "2026-02-01"
    template = args["rows"][0]
    v = {**template, "source_class": "V-OWNER", "native_period_label": "2025-Q4",
         "period_semantic_state": "TTM", "ttm_operand_provenance": ["v"],
         "knowledge_time_basis": "VENDOR_DATES_ONLY_NOT_PIT",
         "source_lineage": {**template["source_lineage"], "provider": "VietstockOwner"}}
    a = {**v, "source_class": "ALGOLAB-OWNER", "reported_value": 120,
         "source_lineage": {**v["source_lineage"], "provider": "AlgolabOwner"}}
    before, after = {}, {}
    d3.apply(before, **{**args, "rows": [v]})
    d3.apply(after, **{**args, "rows": [v, a]})
    assert before["P/E_TTM"]["value"] == after["P/E_TTM"]["value"] == 10
    assert after["P/E_TTM"]["provider"] == "VietstockOwner"
    assert after["P/E_TTM"]["algolab_cross_source_diagnostic"]["warning"] is True
    fallback = {}
    d3.apply(fallback, **{**args, "rows": [a]})
    assert fallback["P/E_TTM"]["provider"] == "AlgolabOwner"


def test_rights_grant_qualify_and_contains_vietstock_support_subclasses():
    from collections.abc import Mapping
    from stocklookup_core.acquisition import vietstock_policy as vp

    class DictSub(dict):
        pass

    class ListSub(list):
        pass

    class StrSub(str):
        pass

    class ReadOnlyMap(Mapping):
        def __init__(self, data):
            self._data = data
        def __getitem__(self, k):
            return self._data[k]
        def __iter__(self):
            return iter(self._data)
        def __len__(self):
            return len(self._data)

    assert vp.contains_vietstock(DictSub({"a": ListSub([StrSub("Vietstock")])})) is True
    assert vp.contains_vietstock(ReadOnlyMap({"k": ListSub([vp.REASON, vp._INDEPENDENT_OFFICIAL_ROUTE])})) is False
    assert vp.contains_vietstock(ReadOnlyMap({StrSub("vietstock_key"): 1})) is True

    args = case()
    row = DictSub({**args["rows"][0], "source_lineage": DictSub(args["rows"][0]["source_lineage"]),
                   "monetary_basis": DictSub(args["rows"][0]["monetary_basis"])})
    rights = DictSub({**args["rights"], "grants": ListSub([
        DictSub({**g, "canonical_fields": ListSub(g["canonical_fields"])}) for g in args["rights"]["grants"]
    ])})
    assert d3.rights_grant(row, rights) == d3.rights_grant(args["rows"][0], args["rights"])
    assert d3.qualify(row, session=args["session"], rights=rights) == d3.qualify(
        args["rows"][0], session=args["session"], rights=args["rights"]
    )
    tainted = DictSub({**row, "nested": ListSub([DictSub({"note": StrSub("Vietstock leak")})])})
    assert d3.rights_grant(tainted, rights) == (None, d3.RIGHTS_BLOCKED)
    assert d3.qualify(tainted, session=args["session"], rights=rights) == (None, d3.RIGHTS_BLOCKED)


def test_contains_algolab_matches_reference_on_random_inputs_and_subclasses():
    import random
    from collections.abc import Mapping

    class DictSub(dict): pass
    class ListSub(list): pass
    class StrSub(str): pass
    class ReadOnlyMap(Mapping):
        def __init__(self, data): self._data = data
        def __getitem__(self, k): return self._data[k]
        def __iter__(self): return iter(self._data)
        def __len__(self): return len(self._data)

    markers = ("AlgolabOwner", "D3_ALGOLAB_OWNER", d3.ALGOLAB_GRANT,
               "PROVIDER_RESEARCH_ALGOLAB_OWNER", "algolab_cross_source_diagnostic", "ALGOLAB_NOT_SHARED")
    assert all(any(stem in m for stem in ("Algolab", "ALGOLAB", "algolab")) for m in markers)

    def reference(payload):
        if isinstance(payload, Mapping):
            return any(reference(k) or reference(v) for k, v in payload.items())
        if isinstance(payload, (list, tuple)):
            return any(reference(v) for v in payload)
        return isinstance(payload, str) and payload in set(markers)

    rng = random.Random(20261228)
    pool = ["clean", "algolab", "Algolab", "AlgolabOwner_extra", "VietstockOwner", "", *markers]

    def gen(depth):
        kind = rng.randint(0, 6 if depth < 3 else 3)
        if kind == 0: return rng.choice([None, True, False, 0, 1, -7, 3.14])
        if kind == 1:
            s = rng.choice(pool)
            return StrSub(s) if rng.random() < 0.25 else s
        if kind == 2: return rng.randint(-100, 100)
        if kind == 3: return rng.random()
        if kind == 4:
            items = [gen(depth + 1) for _ in range(rng.randint(0, 4))]
            return rng.choice((list, tuple, ListSub))(items)
        d = {rng.choice(pool): gen(depth + 1) for _ in range(rng.randint(0, 4))}
        if rng.random() < 0.2:
            d[StrSub(rng.choice(pool))] = gen(depth + 1)
        return rng.choice((dict, DictSub, ReadOnlyMap))(d)

    for _ in range(250):
        sample = gen(0)
        assert d3.contains_algolab(sample) == reference(sample)


def test_public_projection_withholds_values_inside_list_subclasses():
    class History(list):
        pass
    rows = [{"pe": 12.5}]
    for key in ("valuation_history", "pe", "other"):
        assert d3.project_surface({key: History(rows)}, rights={}) == d3.project_surface({key: rows}, rights={})
    assert "12.5" not in repr(d3.project_surface({"valuation_history": History(rows)}, rights={}))
