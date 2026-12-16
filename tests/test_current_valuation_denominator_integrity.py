"""Generic acceptance cases for valuation denominator integrity.

The cases describe situations. They do not special-case issuer symbols.
"""
from __future__ import annotations

import json

import pytest

import stocklookup_core.valuation.current_valuation_denominator_integrity as integrity


def test_consistent_multiple_keeps_the_provider_value():
    row = integrity.diagnose_multiple({
        "method_id": "P/E", "provider_multiple": 10.0, "price": 100.0, "denominator": 10.0,
        "price_unit": "VND", "denominator_unit": "VND",
        "price_currency": "VND", "denominator_currency": "VND",
        "price_share_basis": "outstanding", "denominator_share_basis": "outstanding",
        "price_period": "2026Q2", "denominator_period": "2026Q2",
        "entity_class": "industrial", "method_applicable": True,
        "earnings_quality": {"recurring_decomposition_qualified": True},
    })
    assert row["status"] == integrity.CONSISTENT
    assert row["provider_multiple"] == 10.0
    assert row["arithmetic_multiple"] == 10.0
    assert row["provider_multiple_replaced"] is False
    assert row["strict_valuation_use"] == integrity.STRICT_ALLOWED


def test_arithmetic_disagreement_does_not_replace_the_provider_multiple():
    row = integrity.diagnose_multiple({
        "method_id": "P/B", "provider_multiple": 0.4, "price": 100.0, "denominator": 50.0,
        "price_unit": "VND", "denominator_unit": "VND",
        "price_currency": "VND", "denominator_currency": "VND",
        "price_share_basis": "outstanding", "denominator_share_basis": "outstanding",
        "price_period": "2026Q2", "denominator_period": "2026Q2",
        "method_applicable": True,
    })
    assert row["status"] == integrity.INCONSISTENT_DENOMINATOR
    assert row["provider_multiple"] == 0.4
    assert row["arithmetic_multiple"] == 2.0
    assert row["strict_valuation_use"] == integrity.STRICT_QUARANTINED


def test_period_share_basis_and_pending_action_fail_closed_separately():
    common = {"method_id": "P/E", "provider_multiple": 8, "price": 80, "denominator": 10,
              "price_unit": "VND", "denominator_unit": "VND", "price_currency": "VND", "denominator_currency": "VND",
              "method_applicable": True, "earnings_quality": {"recurring_decomposition_qualified": True}}
    period = integrity.diagnose_multiple({**common, "price_share_basis": "outstanding", "denominator_share_basis": "outstanding",
                                          "price_period": "2026Q2", "denominator_period": "2024Q4"})
    shares = integrity.diagnose_multiple({**common, "price_share_basis": "outstanding", "denominator_share_basis": "weighted_average",
                                          "price_period": "2026Q2", "denominator_period": "2026Q2"})
    pending = integrity.diagnose_multiple({**common, "price_share_basis": "outstanding", "denominator_share_basis": "outstanding",
                                           "price_period": "2026Q2", "denominator_period": "2026Q2",
                                           "corporate_action_lifecycle": "PENDING"})
    assert period["status"] == integrity.PERIOD_MISMATCH
    assert shares["status"] == integrity.SHARE_BASIS_MISMATCH
    assert pending["status"] == integrity.CORPORATE_ACTION_PENDING


def test_disposal_gain_flag_quarantines_a_cheap_looking_multiple_without_inventing_recurring_earnings():
    quality = integrity.classify_earnings_quality({
        "component_flags": ["disposal_gain"], "provenance": ["statement_note:other_income"],
    })
    assert quality["status"] == integrity.NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE
    assert quality["recurring_earnings"] is None
    row = integrity.diagnose_multiple({
        "method_id": "P/E", "provider_multiple": 4.0, "price": 40.0, "denominator": 10.0,
        "price_unit": "VND", "denominator_unit": "VND", "price_currency": "VND", "denominator_currency": "VND",
        "price_share_basis": "outstanding", "denominator_share_basis": "outstanding",
        "price_period": "2026Q2", "denominator_period": "2026Q2", "method_applicable": True,
        "earnings_quality": {"component_flags": ["disposal_gain"], "provenance": ["statement_note:other_income"]},
    })
    assert row["status"] == integrity.CONSISTENT
    assert row["strict_valuation_use"] == integrity.STRICT_QUARANTINED
    assert integrity.NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE in row["reason_codes"]


def test_provision_shock_without_decomposition_stays_unqualified():
    quality = integrity.classify_earnings_quality({"component_flags": ["unusual_provision"], "provenance": ["income_statement:provision"]})
    assert quality["status"] == integrity.NON_RECURRING_COMPONENT_PRESENT_OR_POSSIBLE
    assert quality["strict_recurring_multiple_allowed"] is False


def test_securities_and_finance_are_not_forced_through_industrial_ev_ebitda():
    securities = integrity.diagnose_multiple({
        "method_id": "EV/EBITDA", "entity_class": "securities", "provider_multiple": 6,
        "price": 60, "denominator": 10, "price_unit": "VND", "denominator_unit": "VND",
        "price_currency": "VND", "denominator_currency": "VND",
    })
    finance = integrity.diagnose_multiple({
        "method_id": "EV/EBITDA", "entity_class": "finance_company", "provider_multiple": 6,
        "price": 60, "denominator": 10,
    })
    assert securities["status"] == integrity.NOT_COMPARABLE
    assert finance["status"] == integrity.NOT_COMPARABLE


def test_planned_issuance_does_not_become_executed_shares_or_an_inferred_ex_date():
    binding = integrity.project_corporate_event_binding({
        "event_type": "ISSUANCE", "event_status": "PLANNED", "known_at": "2026-10-01",
        "event_date": "2026-11-01", "record_date": "2026-10-20", "share_delta": 1_000_000,
        "dilution_status": "DILUTION_POSSIBLE", "freshness": "CURRENT",
        "evidence_tier": "OFFICIAL_QUALIFIED",
    })
    assert binding["ex_date"] is None
    assert binding["ex_date_inferred"] is False
    assert binding["executed_share_delta"] is None
    assert binding["planned_shares_converted_to_executed"] is False
    assert binding["lifecycle"] == "PLANNED"
    assert binding["issuer_route_promoted"] is False


def test_missing_claim_blocks_only_the_dependent_use():
    assert integrity.classify_claim(None) == integrity.CLAIM_MISSING
    assert integrity.classify_claim({"conflict": True, "value": 1}) == integrity.CLAIM_CONFLICT
    assert integrity.classify_claim({"stale": True, "value": 1}) == integrity.CLAIM_STALE
    assert integrity.classify_claim({"proxy": True, "value": 1}) == integrity.CLAIM_PROXY
    assert integrity.classify_claim({"warning": True, "value": 1}) == integrity.CLAIM_DATA_WARNING
    assert integrity.classify_claim({"inference": True, "value": 1}) == integrity.CLAIM_INFERENCE
    assert integrity.classify_claim({"value": 12}) == integrity.CLAIM_FACT
    assert integrity.dependent_use_blocked(integrity.CLAIM_MISSING, use_requires_field=True) is True
    assert integrity.dependent_use_blocked(integrity.CLAIM_MISSING, use_requires_field=False) is False
    assert integrity.dependent_use_blocked(integrity.CLAIM_FACT, use_requires_field=True) is False


def test_coverage_keeps_the_full_denominator_and_does_not_hide_gaps():
    rows = [
        {"ticker": "A", "fundamentals": "QUALIFIED_CURRENT", "valuation": "USABLE", "corporate_intelligence": "CURRENT", "corporate_action": "NOT_RELEVANT"},
        {"ticker": "B", "fundamentals": "RETAINED_STALE", "valuation": "QUARANTINED", "corporate_intelligence": "HISTORICAL", "corporate_action": "RELEVANT", "sector_specialist_required": True},
        {"ticker": "C", "fundamentals": "NO_EVIDENCE", "valuation": "UNAVAILABLE", "corporate_intelligence": "NO_EVIDENCE"},
    ]
    summary = integrity.summarize_coverage(rows, universe_denominator=1683)
    assert summary["universe_denominator"] == 1683
    assert summary["classified_rows"] == 3
    assert summary["unclassified_universe_members"] == 1680
    assert summary["counts"]["no_evidence"] == 1681
    assert summary["counts"]["valuation_QUARANTINED"] == 1
    assert summary["counts"]["fundamentals_RETAINED_STALE"] == 1
    assert summary["low_coverage_visible"] is True


def test_focus_situations_are_representable_without_ticker_branches():
    """The nine live names are situations, not hard-coded symbols."""
    situations = {
        "strong_fundamentals_weak_chart": {"fundamentals": "QUALIFIED_CURRENT", "valuation": "USABLE", "corporate_intelligence": "CURRENT"},
        "non_recurring_earnings": {"fundamentals": "QUALIFIED_CURRENT", "valuation": "QUARANTINED"},
        "capital_intensive_catalyst": {"fundamentals": "QUALIFIED_CURRENT", "valuation": "USABLE", "corporate_action": "RELEVANT"},
        "securities_semantics": {"sector_specialist_required": True, "valuation": "QUARANTINED"},
        "finance_company_semantics": {"sector_specialist_required": True, "valuation": "QUARANTINED"},
        "share_issuance": {"corporate_action": "RELEVANT", "valuation": "QUARANTINED"},
        "rights_dilution": {"corporate_action": "RELEVANT", "valuation": "QUARANTINED"},
        "provision_impairment": {"fundamentals": "QUALIFIED_CURRENT", "valuation": "QUARANTINED"},
        "established_uptrend": {"fundamentals": "QUALIFIED_CURRENT", "valuation": "USABLE"},
    }
    assert len(situations) == 9
    classified = [integrity.classify_coverage_row({"ticker": name, **fields}) for name, fields in situations.items()]
    assert sum(row["valuation"] == "QUARANTINED" for row in classified) >= 5
    assert any(row["sector_specialist_required"] for row in classified)


def _ttm(value, **overrides):
    return {"value": value, "period_start": "2025-10-01", "period_end": "2026-09-30",
            "period_semantics": "TTM", "currency": "VND", "scale": "units",
            "statement_scope": "consolidated", "method": "retained_test_ttm",
            "source_fact_refs": [{"fact_id": "fact"}], **overrides}


def _balance(value, end):
    return _ttm(value, period_end=end, period_semantics="POINT_IN_TIME_BALANCE_SHEET")


@pytest.mark.parametrize("invalid", [None, True, float("nan"), float("inf")])
def test_invalid_cash_operand_cannot_become_an_available_metric(invalid):
    result = integrity.quality_metrics(_ttm(100, earnings_line="PARENT_ATTRIBUTABLE"),
                                       {"operating_cash_flow": [_ttm(invalid)]})
    assert result["cfo_to_net_profit_ttm"]["status"] == "UNAVAILABLE"
    assert result["accruals_ratio_ttm"]["status"] == "UNAVAILABLE"
    json.dumps(result, allow_nan=False)


def test_official_component_requires_both_ingress_callback_and_document_admission(monkeypatch):
    from stocklookup_core.evidence import official_document_qualification as admission
    row = {"canonical_metric": "investment_property_disposal_result", "currency": "VND",
           "unit_scale": 1, "normalized_value": 11}
    monkeypatch.setattr(admission, "admit_retained_financial_fact", lambda *a, **k: {"state": "ADMITTED"})
    params = {"cutoff": "2026-11-30T15:00:00+07:00"}
    assert integrity.admit_official_quality_rows([row], **params) == []
    assert integrity.admit_official_quality_rows([row], component_is_admitted=lambda r: False, **params) == []
    assert integrity.admit_official_quality_rows([row], component_is_admitted=lambda r: r is row, **params) == [row]
    monkeypatch.setattr(admission, "admit_retained_financial_fact", lambda *a, **k: {"state": "REJECTED"})
    assert integrity.admit_official_quality_rows([row], component_is_admitted=lambda r: True, **params) == []


def test_private_delivery_carries_quality_and_public_delivery_carries_status_only():
    from stocklookup_core.decision.ai_research_session_delivery import _attach_pe_ttm_context
    from stocklookup_core.valuation.provider_research_valuation import project_surface

    context = integrity.build_pe_ttm_context(
        {"RETAINED_TTM": {"method": {"value": 5},
                          "profit": _ttm(100, earnings_line="PARENT_ATTRIBUTABLE"),
                          "quality_rows": {"operating_cash_flow": [_ttm(-20)]}}},
        ticker="ABC", session="2026-11-30", share={}, price={}, market_cap={})
    operation = {integrity.PE_TTM_CONTEXT_MEMBER: {
        "records": {"ABC": context}, "source_evaluated_valuation_identity": "K6"}}
    private, public = {}, {}
    _attach_pe_ttm_context(private, operation, surface="PRIVATE_AI_HANDOFF")
    _attach_pe_ttm_context(public, operation, surface="PUBLIC_DASHBOARD")
    block = private[integrity.PE_TTM_CONTEXT_MEMBER]["records"]["ABC"]
    assert block["methods"]["RETAINED_TTM"]["quality_metrics"]["cfo_to_net_profit_ttm"]["value"] == -0.2
    assert block["assessment_limits"]["cycle_position"] == "UNKNOWN"
    assert block["assessment_limits"]["accounting_policy_changes"] == "UNKNOWN"
    assert public[integrity.PE_TTM_CONTEXT_MEMBER] == {"records": {
        "ABC": {"status": "AVAILABLE", "distribution_status": "STATUS_ONLY"}}}
    assert project_surface(private)[integrity.PE_TTM_CONTEXT_MEMBER]["records"] == public[integrity.PE_TTM_CONTEXT_MEMBER]["records"]


def test_ttm_cash_conversion_labels_total_and_parent_pat_and_checks_vintage():
    parent = _ttm(100, earnings_line="PARENT_ATTRIBUTABLE")
    rows = {"operating_cash_flow": [_ttm(-20)], "net_income": [_ttm(80)]}
    total = integrity.quality_metrics(parent, rows)["cfo_to_net_profit_ttm"]
    assert total["status"] == "AVAILABLE"
    assert total["value"] == -0.25
    assert total["net_profit_line"] == "TOTAL_PROFIT_AFTER_TAX"
    rows.pop("net_income")
    fallback = integrity.quality_metrics(parent, rows)["cfo_to_net_profit_ttm"]
    assert fallback["value"] == -0.2
    assert fallback["net_profit_line"] == "PARENT_ATTRIBUTABLE"
    rows["operating_cash_flow"][0]["reporting_vintages"] = [{"report_date": "2026-11-05"}]
    assert integrity.quality_metrics(parent, rows)["cfo_to_net_profit_ttm"] == {
        "status": "UNAVAILABLE", "reason": "COMPATIBLE_OPERATING_CASH_FLOW_TTM_UNAVAILABLE"}
    rows["operating_cash_flow"] = [_ttm(0)]
    assert integrity.quality_metrics(parent, rows)["cfo_to_net_profit_ttm"]["value"] == 0
    assert integrity.quality_metrics({**parent, "value": 0}, rows)["cfo_to_net_profit_ttm"]["reason"] == "ZERO_NET_PROFIT_TTM"


def test_accruals_use_two_positive_total_assets_at_exact_endpoints():
    anchor = _ttm(100, earnings_line="PARENT_ATTRIBUTABLE")
    rows = {"operating_cash_flow": [_ttm(40)],
            "total_assets": [_balance(1000, "2025-09-30"), _balance(1400, "2026-09-30")]}
    assert integrity.quality_metrics(anchor, rows)["accruals_ratio_ttm"]["value"] == 0.05
    rows["total_assets"][0]["value"] = -1
    assert integrity.quality_metrics(anchor, rows)["accruals_ratio_ttm"]["reason"] == "NONPOSITIVE_TOTAL_ASSETS"
    rows["total_assets"][0]["period_end"] = "2025-09-29"
    assert integrity.quality_metrics(anchor, rows)["accruals_ratio_ttm"] == {
        "status": "UNAVAILABLE", "reason": "MATCHED_BEGINNING_AND_ENDING_TOTAL_ASSETS_UNAVAILABLE"}


def test_receivables_and_revenue_growth_compare_matching_years_and_keep_component_rates():
    anchor = _ttm(100, earnings_line="PARENT_ATTRIBUTABLE")
    rows = {"revenue": [_ttm(220), _ttm(200, period_start="2024-10-01", period_end="2025-09-30")],
            "receivables": [_balance(100, "2025-09-30"), _balance(130, "2026-09-30")]}
    metric = "receivables_growth_vs_revenue_growth"
    result = integrity.quality_metrics(anchor, rows)[metric]
    assert result["value"] == pytest.approx(20)
    assert result["receivables_growth_pct"] == pytest.approx(30)
    assert result["revenue_growth_pct"] == pytest.approx(10)
    rows["revenue"][1]["value"] = 0
    assert integrity.quality_metrics(anchor, rows)[metric]["reason"] == "INVALID_GROWTH_BASE_OR_CURRENT_VALUE"
    rows["revenue"][1]["statement_scope"] = "separate"
    assert integrity.quality_metrics(anchor, rows)[metric]["reason"] == "MATCHED_CURRENT_AND_PRIOR_REVENUE_TTM_UNAVAILABLE"
    assert integrity.quality_metrics(anchor, {})[metric]["reason"] == "MATCHED_RECEIVABLES_BALANCES_UNAVAILABLE"


@pytest.mark.parametrize("field", integrity.COMPONENTS)
def test_gain_screen_respects_scope_and_strict_ten_percent_threshold(field):
    parent = _ttm(100, earnings_line="PARENT_ATTRIBUTABLE")
    metric = "non_recurring_candidate"
    assert integrity.quality_metrics(parent, {})[metric]["status"] == "UNAVAILABLE"
    assert integrity.quality_metrics(parent, {field: [_ttm(10)]})[metric]["value"] is False
    result = integrity.quality_metrics(parent, {field: [_ttm(11)]})[metric]
    assert result["value"] is True
    assert result["flag"] == "NON_RECURRING_CANDIDATE"
    assert result["screened_lines"][0]["pct_of_abs_parent_pat"] == 11
    assert integrity.quality_metrics(parent, {field: [_ttm(11, currency="USD")]})[metric]["status"] == "UNAVAILABLE"
    assert integrity.quality_metrics({**parent, "value": 0}, {field: [_ttm(11)]})[metric]["status"] == "UNAVAILABLE"


def test_share_quality_flags_keep_outstanding_and_issued_share_evidence_distinct():
    point = {"identity": "common_shares_outstanding", "share_class": "common_outstanding",
             "unit": "shares", "value": 100, "citation_id": "period-end",
             "effective_date": "2026-09-30", "qualification_state": "QUALIFIED",
             "knowledge_available_at": "2026-10-31T14:00:00+07:00"}
    share = {"share_concept": "common_shares_outstanding", "value": 110,
             "authoritative_current_market_cap_eligible": True, "source_artifact_identity": "current",
             "retained_evidence": {"coverage_through_session": True, "as_of_session": "2026-11-30"},
             "official_share_observation": point}
    params = {"end": "2026-09-30", "price_session": "2026-11-30", "cutoff": "2026-11-30T15:00:00+07:00"}
    result = integrity.share_flags(share, weighted_average=_ttm(96), **params)
    assert result["dilution_since_period_end"]["value"] is True
    assert result["dilution_since_period_end"]["change_pct"] == 10
    assert result["weighted_average_vs_outstanding"]["value"] == 4
    assert result["weighted_average_vs_outstanding"]["flag"] == "WEIGHTED_AVERAGE_OUTSTANDING_GAP"
    assert integrity.share_flags(share, weighted_average=_ttm(98), **params)["weighted_average_vs_outstanding"]["flag"] is None
    result = integrity.share_flags({**share, "share_concept": "ISSUED_SHARES"}, weighted_average=None, **params)
    assert result["dilution_since_period_end"]["status"] == result["weighted_average_vs_outstanding"]["status"] == "UNAVAILABLE"
    result = integrity.share_flags(share, weighted_average=_ttm(96), **{**params, "cutoff": "2026-10-01T15:00:00+07:00"})
    assert result["dilution_since_period_end"]["status"] == result["weighted_average_vs_outstanding"]["status"] == "UNAVAILABLE"
    event = {"disposition": "EXECUTED_WITH_RESULTING_SHARES", "execution_date": "2026-11-20",
             "event_id": "share-event", "known_on": "2026-11-21", "resulting_shares": 120}
    share["authoritative_current_market_cap_eligible"] = False
    share["retained_evidence"]["subsequent_qualified_share_changing_events"] = [event]
    result = integrity.share_flags(share, weighted_average=None, **params)["dilution_since_period_end"]
    assert result["value"] is True
    assert result["change_pct"] == 20
    assert result["comparison_date"] == event["execution_date"]
    assert result["basis"] == "EXECUTED_RESULTING_SHARES_POINT"
    event["disposition"] = "PLANNED_NOT_EXECUTION"
    assert integrity.share_flags(share, weighted_average=None, **params)["dilution_since_period_end"]["status"] == "UNAVAILABLE"


def test_basis_decomposition_and_private_rights_preserve_the_independent_official_method():
    from stocklookup_core.research.ai_handoff_publication import owner_private_research_allowed
    from stocklookup_core.valuation.provider_research_valuation import load_rights, project_surface

    owner = {"method": {"value": 5, "tier": "PROVIDER_RESEARCH"},
             "profit": _ttm(100, earnings_line="PARENT_ATTRIBUTABLE", provider="VietstockOwner",
                            rights_grant_ids=[integrity.OWNER_GRANT])}
    other = {"method": {"value": 10, "evidence_tier": "DUAL_READER_REVIEWED_TRANSCRIPTION"},
             "profit": _ttm(50, earnings_line="TOTAL_PROFIT_AFTER_TAX",
                            statement_scope="separate", period_end="2026-06-30")}
    params = {"ticker": "ABC", "session": "2026-11-30",
              "share": {"value": 100, "share_concept": "ISSUED_SHARES", "observation_date": "2026-08-14",
                        "retained_evidence": {"unit": "shares"}},
              "price": {"session": "2026-11-30"}, "market_cap": {}}
    first = integrity.build_pe_ttm_context({"D3_V_OWNER": owner, "D4_VALUATION_B": other}, **params)
    second = integrity.build_pe_ttm_context({"D4_VALUATION_B": other, "D3_V_OWNER": owner}, **params)
    assert json.dumps(first, allow_nan=False) == json.dumps(second, allow_nan=False)
    pair, = first["comparisons"]
    assert pair["basis_differences"] == ["earnings_window", "earnings_line", "statement_scope"]
    assert pair["earnings_gap_pct"]["value"] == pytest.approx(200 / 3)
    assert pair["share_gap_pct"]["value"] == 0
    assert first["methods"]["D3_V_OWNER"]["share_basis"]["observation_date"] == "2026-08-14"
    private = project_surface(first, "PRIVATE_AI_HANDOFF")
    assert private["methods"]["D3_V_OWNER"]["value"] == 5
    assert owner_private_research_allowed(private)
    assert project_surface(first) == {"status": "AVAILABLE", "distribution_status": "STATUS_ONLY"}
    rights = load_rights()
    for grant in rights["grants"]:
        grant["surfaces"]["PRIVATE_AI_HANDOFF"] = "DENY"
    withheld = project_surface(first, "PRIVATE_AI_HANDOFF", rights=rights)
    assert withheld["methods"]["D3_V_OWNER"]["status"] == "UNAVAILABLE"
    assert withheld["methods"]["D4_VALUATION_B"]["value"] == 10
    assert withheld["comparisons"] == []
    raw = {"artifact_identity": "K2", "valuation_session": params["session"]}
    evaluated = {"contract_version": "current_research_valuation_context/v1", "artifact_identity": "K6",
                 "source_valuation_identity": "K2", "records": {"ABC": {integrity.PE_TTM_CONTEXT_MEMBER: first}}}
    handoff = integrity.pe_ttm_handoff_context(evaluated, raw_valuation=raw, session=params["session"])
    assert handoff == {"source_evaluated_valuation_identity": "K6", "records": {"ABC": first}}
    assert integrity.pe_ttm_handoff_context(evaluated, raw_valuation=raw, session="2026-11-27") is None
    assert integrity.pe_ttm_handoff_context(evaluated, raw_valuation={**raw, "artifact_identity": "other"},
                                            session=params["session"]) is None


@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-valuation-v1-20261130-session20261130/market_wide_current_valuation_artifact.json",
    "operations-review/financial-analysis-product-v2-20261130/current_research_valuation_context_artifact.json",
    "operations-review/integrated-investment-decision-product-v1-20261130/current_research_entity_applicability_artifact.json",
    "operations-review/market-wide-structured-financial-period-semantics-v1-20260905",
    "operations-review/market-wide-fundamental-feature-store-v1-20260831",
    "operations-review/market-wide-financial-entity-classification-scaleout-v1-20260901",
    "operations-review/vietstock-owner-research-v1",
    "data-landing/official-financial-filings-v1",
)
def test_retained_20261130_k6_pow_nvl_hah_golden_is_byte_identical():
    from _test_tiers import retained_evidence_root
    from stocklookup_core.research.canonical_daily_financial_v2_materialization import build_engine_artifact, build_evaluated_valuation_artifact
    from stocklookup_core.evidence.entity_classification_contract import entity_applicability_content_identity
    from stocklookup_core.evidence.bounded_json import canonical_bytes
    from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths
    from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import content_identity

    retained = retained_evidence_root()
    session, tickers = "2026-11-30", ("POW", "NVL", "HAH")
    paths = fixed_session_artifact_paths(retained, session)
    raw = json.loads(paths["valuation"].read_bytes())
    baseline = json.loads(paths["current_valuation_evaluated"].read_bytes())
    entities = json.loads(paths["current_research_entity_applicability"].read_bytes())
    assert content_identity(raw)["artifact_identity"] == raw["artifact_identity"] == baseline["source_valuation_identity"]
    assert entity_applicability_content_identity(entities) == entities["artifact_identity"] == baseline["source_entity_applicability_identity"]

    semantic = []
    engine = build_engine_artifact(root=retained, requested_at=baseline["requested_at"], semantic_rows_out=semantic)
    assert engine["artifact_identity"] == baseline["source_financial_v2_identity"]
    raw["records"] = {ticker: raw["records"][ticker] for ticker in tickers}
    engine["records"] = {ticker: engine["records"][ticker] for ticker in tickers}
    readiness = {"decision_session": session, "artifact_identity": baseline["source_calculation_readiness_identity"],
                 "records": {ticker: baseline["records"][ticker]["calculation_readiness_context"] for ticker in tickers}}

    def replay():
        return build_evaluated_valuation_artifact(
            engine_artifact=engine, raw_valuation_artifact=raw, product_tickers=tickers,
            requested_at=baseline["requested_at"], calculation_readiness_context=readiness,
            entity_applicability_artifact=entities, semantic_rows=[r for r in semantic if r["ticker"] in tickers],
            decision_session=session, vietstock_owner_retained_root=retained,
            official_evidence_root=retained / "data-landing/official-financial-filings-v1",
        )

    first = replay()
    assert first["dual_reader_ttm_research"]["state"] == "ON"
    assert canonical_bytes(first) == canonical_bytes(replay())
    expected = {"POW": (5.8253, 6.8528, 0.20258248, 16.209), "NVL": (3.7516, 5.6326, -0.38324787, 40.089),
                "HAH": (None, 6.6499, None, None)}
    for ticker, (owner_pe, official_pe, cash_conversion, earnings_gap) in expected.items():
        context = first["records"][ticker][integrity.PE_TTM_CONTEXT_MEMBER]
        official = context["methods"]["D4_VALUATION_B"]
        assert official["value"] == pytest.approx(official_pe, abs=0.0001)
        assert official["value"] == first["records"][ticker]["methods"]["P/E_TTM"]["value"]
        assert official["earnings_window"]["end"] == "2026-06-30"
        assert [(p["reporting_period"], p["coefficient"]) for p in official["earnings_window"]["operands"]] == [
            ("2025", 1), ("2026-H1", 1), ("2025-H1", -1)]
        assert official["earnings_line"] == "PARENT_ATTRIBUTABLE"
        assert official["share_basis"]["type"] == "ISSUED_SHARES_PROXY"
        assert official["price_session"] == session
        assert set(metric["status"] for metric in official["quality_metrics"].values()) == {"UNAVAILABLE"}
        assert set(metric["status"] for metric in official["share_flags"].values()) == {"UNAVAILABLE"}
        if owner_pe is None:
            assert list(context["methods"]) == ["D4_VALUATION_B"]
            assert context["comparisons"] == []
            continue
        owner = context["methods"]["D3_V_OWNER"]
        assert owner["value"] == baseline["records"][ticker]["methods"]["P/E_TTM"]["value"]
        assert owner["value"] == pytest.approx(owner_pe, abs=0.0001)
        assert owner["earnings_window"]["end"] == "2026-09-30"
        assert owner["knowledge_clock"] == "VENDOR_DATES_ONLY_NOT_PIT"
        assert owner["quality_metrics"]["cfo_to_net_profit_ttm"]["value"] == pytest.approx(cash_conversion)
        assert owner["quality_metrics"]["cfo_to_net_profit_ttm"]["net_profit_line"] == "PARENT_ATTRIBUTABLE"
        assert owner["quality_metrics"]["accruals_ratio_ttm"]["status"] == "UNAVAILABLE"
        assert owner["quality_metrics"]["non_recurring_candidate"]["status"] == "UNAVAILABLE"
        pair, = context["comparisons"]
        assert pair["earnings_gap_pct"]["value"] == pytest.approx(earnings_gap, abs=0.003)
        assert pair["share_gap_pct"]["value"] == 0


@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-valuation-v1-20261130-session20261130/market_wide_current_valuation_artifact.json",
    "operations-review/financial-analysis-product-v2-20261130/current_research_valuation_context_artifact.json",
    "operations-review/integrated-investment-decision-product-v1-20261130/current_research_entity_applicability_artifact.json",
    "operations-review/vietstock-owner-research-v1", "data-landing/official-financial-filings-v1",
)
def test_retained_quality_replay_with_explicitly_absent_legacy_engine(tmp_path):
    """D3/D4 quality is independently usable when the ordinary engine is absent.

    The full golden test above proves the retained engine identity. This bounded
    case verifies the final valuation code without synthesizing an engine or its
    identity, and retains its actual three-ticker output for inspection.
    """
    from _test_tiers import retained_evidence_root
    from stocklookup_core.research.canonical_daily_financial_v2_materialization import build_evaluated_valuation_artifact
    from stocklookup_core.evidence.bounded_json import canonical_bytes
    from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths
    from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import content_identity

    retained = retained_evidence_root()
    session, tickers = "2026-11-30", ("POW", "NVL", "HAH")
    paths = fixed_session_artifact_paths(retained, session)
    raw = json.loads(paths["valuation"].read_bytes())
    baseline = json.loads(paths["current_valuation_evaluated"].read_bytes())
    entities = json.loads(paths["current_research_entity_applicability"].read_bytes())
    assert content_identity(raw)["artifact_identity"] == baseline["source_valuation_identity"]
    raw["records"] = {ticker: raw["records"][ticker] for ticker in tickers}
    def replay():
        return build_evaluated_valuation_artifact(
            engine_artifact={"records": {}}, raw_valuation_artifact=raw, product_tickers=tickers,
            requested_at=baseline["requested_at"], decision_session=session,
            entity_applicability_artifact=entities, semantic_rows=[],
            vietstock_owner_retained_root=retained,
            official_evidence_root=retained / "data-landing/official-financial-filings-v1")
    first = replay()
    assert first["dual_reader_ttm_research"]["state"] == "ON"
    assert canonical_bytes(first) == canonical_bytes(replay())
    expected = {"POW": (5.8253, 6.8528, 0.20258248), "NVL": (3.7516, 5.6326, -0.38324787),
                "HAH": (None, 6.6499, None)}
    for ticker, (owner_pe, official_pe, cash) in expected.items():
        block = first["records"][ticker][integrity.PE_TTM_CONTEXT_MEMBER]
        assert block["methods"]["D4_VALUATION_B"]["value"] == pytest.approx(official_pe, abs=0.0001)
        assert block["assessment_limits"]["restatement_consistency"] == "UNKNOWN"
        if owner_pe is not None:
            owner = block["methods"]["D3_V_OWNER"]
            assert owner["value"] == pytest.approx(owner_pe, abs=0.0001)
            assert owner["quality_metrics"]["cfo_to_net_profit_ttm"]["value"] == pytest.approx(cash)
        else:
            assert list(block["methods"]) == ["D4_VALUATION_B"]
    (tmp_path / "quality_replay.json").write_bytes(canonical_bytes(first))


@pytest.mark.parametrize("pe_end,eps_value,expected", [
    ("2026-06-30", 2283.1468079945357, "INCONSISTENT"),
    ("2026-09-30", 13250 / 6.827, "COHERENT"),
])
def test_pow_cross_metric_windows_and_session_price(pe_end, eps_value, expected):
    pe = {"value": 6.827, "period_end": pe_end, "share_authority": "provider_reported_lagged",
          "basis_alternatives": [{"period_end": "2026-09-30", "tier": "PROVIDER_RESEARCH"}]}
    eps = {"value": eps_value, "period_end": "2026-09-30", "share_basis": "provider_reported_lagged"}
    methods = {"P/E_TTM": pe, "EPS_TTM_PROXY_CURRENT_SHARES": eps}
    integrity.bind_valuation_consistency(methods, share={"value": 3067845688,
        "authority": "provider_reported_lagged", "retained_evidence": {"unit": "shares"}},
        price={"value": 13250, "session": "2026-12-01", "currency": "VND", "price_unit": "vnd_per_share"},
        market_cap={"value": 40648955366000, "monetary_basis": {"currency": "VND", "multiplier_to_vnd": 1}}, session="2026-12-01", ticker="POW")
    check = pe["valuation_consistency"]
    assert check["status"] == expected
    assert pe["value"] == 6.827
    assert pe_end in pe["display_label"]
    if expected == "INCONSISTENT":
        assert {"PE_EPS_TTM_WINDOW_MISMATCH", "PE_TIMES_EPS_PRICE_MISMATCH",
                "HEADLINE_TTM_WINDOW_OLDER_THAN_PROVIDER_CANDIDATE"} <= set(check["reason_codes"])
        assert check["coherent_pair"] is False
    assert pe["normalized_pe"]["value"] is None


def test_valuation_consistency_missing_window_and_wrong_cap_fail_closed():
    methods = {"P/E_TTM": {"value": 10, "period_basis": "TTM_SUM"},
               "EPS_TTM_PROXY_CURRENT_SHARES": {"value": 10, "period_end": "2026-09-30"}}
    integrity.bind_valuation_consistency(methods, share={"value": 2},
        price={"value": 100, "session": "2026-11-30"}, market_cap={"value": 300}, session="2026-12-01")
    check = methods["P/E_TTM"]["valuation_consistency"]
    assert check["coherent_pair"] is False
    assert {"EXPLICIT_TTM_WINDOW_UNAVAILABLE", "MARKET_CAP_PRICE_SHARE_MISMATCH",
            "SAME_SESSION_PRICE_UNAVAILABLE", "SHARE_UNIT_UNAVAILABLE"} <= set(check["reason_codes"])


@pytest.mark.parametrize("ticker", ["HPG", "PAN", "POW"])
def test_nonrecurring_research_leads_never_normalize_reported_pe(ticker):
    methods = {"P/E_TTM": {"value": 10}}
    integrity.bind_valuation_consistency(methods, share={}, price={}, market_cap={}, session="2026-12-02", ticker=ticker)
    pe = methods["P/E_TTM"]
    assert pe["value"] == 10
    assert pe["normalized_pe"] == {"status": "UNAVAILABLE", "value": None,
                                     "reason": "NO_ADMITTED_TAX_AND_NCI_NORMALIZATION_BRIDGE"}
    assert all(w["code"] == "non_recurring_research_candidate" and w["source_pointer"] and
               w["evidence_status"] == "RESEARCH_CANDIDATE_NOT_ADMITTED" for w in pe["warnings"])
    assert "NON_RECURRING_CANDIDATE" not in str(pe["warnings"])


def test_research_leads_are_data_driven_and_not_backdated(monkeypatch):
    # No ticker is hard-coded in product code; absent lead data yields no warnings.
    assert not hasattr(integrity, "NON_RECURRING_RESEARCH_LEADS")
    monkeypatch.setattr(integrity, "_research_leads", lambda: [])
    assert integrity.non_recurring_research_warnings("HPG", session="2026-12-02") == []
    leads = [{"ticker": "ANY", "available_from_session": "2026-12-02", "source_pointer": "task: note"}]
    monkeypatch.setattr(integrity, "_research_leads", lambda: leads)
    assert integrity.non_recurring_research_warnings("ANY", session="2026-12-01") == []
    assert integrity.non_recurring_research_warnings("OTHER", session="2026-12-02") == []
    [warning] = integrity.non_recurring_research_warnings("ANY", session="2026-12-02")
    assert warning["evidence_status"] == "RESEARCH_CANDIDATE_NOT_ADMITTED" and warning["never_adjust_multiples"]
