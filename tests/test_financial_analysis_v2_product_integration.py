"""Regression guards for the V2 compact product / AI integration boundary."""
from __future__ import annotations

import json

import pytest

import stocklookup_core.financial.financial_analysis_engine_v2 as engine
from stocklookup_core.financial.financial_analysis_product_projection import (
    FinancialAnalysisProductProjectionError, build_product_projection, context_for_ticker,
)
from stocklookup_core.decision.security_decision_context import _financial_analysis_annotation
from stocklookup_core.decision.ai_research_session_delivery import build_delivery
from export_ai_bundle import attach_financial_analysis_v2_product_context


def _row(metric, value, *, provider="KBS", semantic="STANDALONE_QUARTER"):
    return {
        "ticker": "AAA", "canonical_metric": metric, "reported_value": value, "native_period_label": "2026-Q2",
        "period_end": "2026-Q2", "period_semantic_state": semantic, "source_status": "provider_reported",
        "lineage_complete": True, "source_conflicts": [], "statement_scope": "consolidated",
        "normalized_candidate_unit": {"currency": "VND", "scale": "ONE"},
        "source_lineage": {"provider": provider, "source_file": f"{provider}-{metric}", "source_sha256": "x", "fact_id": metric},
    }


def _engine():
    return engine.build_artifact(tickers=["AAA"], rows=[_row("revenue", 100), _row("net_income", 10)],
                                 issuer_types={"AAA": "corporate"}, source_identities={"retained": "x"}, requested_at="t")


def _product():
    return build_product_projection(financial_context=_engine(), product_tickers=["BBB", "AAA"], requested_at="t")


def test_compact_projection_preserves_proxy_and_explicit_absence_without_raw_records():
    product = _product()
    aaa, bbb = product["records"]["AAA"], product["records"]["BBB"]
    assert product["coverage"] == {"ticker_denominator": 2, "compact_coverage": 1, "absent_coverage": 1, "zero_silent_ticker_drops": True}
    assert aaa["contract_version"] == "financial_analysis_compact/v1"
    assert aaa["feature_fitness"]["mixed_provider_roa_proxy"]["fitness"] == "BLOCKED_BY_EVIDENCE"
    assert aaa["earnings_turnaround_state"] == "UNAVAILABLE"
    assert "features" not in aaa and "reported_value" not in json.dumps(aaa)
    assert bbb["status"] == "ABSENT" and bbb["reason"] == "FA_V2_CONTEXT_ABSENT"
    assert all(record["is_actionable"] is False for record in product["records"].values())


def test_product_summary_passes_qualified_flow_coverage_to_ai_delivery_boundary():
    context = _engine()
    context["coverage"]["qualified_flow_before_after"] = {"before": {"revenue": 0}, "after": {"revenue": {"ttm_ticker_count": 1}}}
    context.update(engine.content_identity(context))
    product = build_product_projection(financial_context=context, product_tickers=["AAA"], requested_at="t")
    assert product["financial_analysis_market_summary"]["qualified_flow_before_after"]["after"]["revenue"]["ttm_ticker_count"] == 1


def test_raw_engine_is_rejected_and_proxy_never_becomes_supporting_evidence():
    with pytest.raises(FinancialAnalysisProductProjectionError, match="RAW_FINANCIAL_ENGINE_RECORD_REJECTED"):
        context_for_ticker(_engine(), "AAA")
    compact = _product()["records"]["AAA"]
    compact["cash_conversion_state"] = "HEALTHY"
    annotation = _financial_analysis_annotation(compact)
    assert "FA_V2_CASH_CONVERSION_HEALTHY" not in annotation["supporting"]
    assert "FA_V2_CASH_CONVERSION_PROXY_NOT_READY" in annotation["missing_dimensions"]


def test_export_opt_in_is_off_without_io_and_on_requires_valid_explicit_context(tmp_path):
    entries = {"AAA": {}}
    assert attach_financial_analysis_v2_product_context(entries, False, str(tmp_path / "does-not-exist.json")) is None
    path = tmp_path / "context.json"
    path.write_text(json.dumps(_product()), encoding="utf-8")
    attached = attach_financial_analysis_v2_product_context(entries, True, str(path))
    assert attached and entries["AAA"]["financial_analysis"]["status"] == "AVAILABLE"
    with pytest.raises(ValueError, match="PATH_REQUIRED"):
        attach_financial_analysis_v2_product_context({}, True, None)


def test_auto_resolves_canonical_session_artifact_without_include_flag(tmp_path):
    """Section 24: a normal daily run passes no explicit financial flag at all; once the
    canonical financial-analysis-product-v2-<session> artifact exists, it must still attach."""
    session = "2026-08-28"
    session_dir = tmp_path / "operations-review" / f"financial-analysis-product-v2-{session.replace('-', '')}"
    session_dir.mkdir(parents=True)
    wrapper = {
        "contract_version": "canonical_daily_financial_v2_materialization/v1",
        "decision_session": session, "financial_analysis_product": _product(),
    }
    (session_dir / "financial_analysis_product_artifact.json").write_text(json.dumps(wrapper), encoding="utf-8")

    entries = {"AAA": {}}
    attached = attach_financial_analysis_v2_product_context(
        entries, include=False, artifact_path=None, root=tmp_path, reference_session_date=session,
    )
    assert attached is not None
    assert entries["AAA"]["financial_analysis"]["status"] == "AVAILABLE"


def test_auto_resolve_silently_returns_none_when_canonical_artifact_absent(tmp_path):
    entries = {"AAA": {}}
    attached = attach_financial_analysis_v2_product_context(
        entries, include=False, artifact_path=None, root=tmp_path, reference_session_date="2026-08-28",
    )
    assert attached is None
    assert "financial_analysis" not in entries["AAA"]


def test_include_flag_off_ignores_explicit_path_exactly_as_before(tmp_path):
    """The pre-existing opt-in contract must survive unmodified: include=False means no I/O
    at all, even when an artifact_path is also supplied."""
    entries = {"AAA": {}}
    assert attach_financial_analysis_v2_product_context(entries, False, str(tmp_path / "does-not-exist.json")) is None
    assert attach_financial_analysis_v2_product_context(entries, False, str(tmp_path / "does-not-exist.json"), root=tmp_path, reference_session_date="2026-08-28") is None


def test_compact_projection_exposes_working_capital_states_not_raw_amounts():
    current_assets = _row("current_assets", 700, provider="VCI", semantic="POINT_IN_TIME_BALANCE_SHEET")
    current_liabilities = _row("current_liabilities", 350, provider="VCI", semantic="POINT_IN_TIME_BALANCE_SHEET")
    # Both balance-sheet lines come from the same retained payload/source file in production;
    # `_row()` defaults each metric to a distinct file, so align them for a same-representation pair.
    current_liabilities["source_lineage"]["source_file"] = current_assets["source_lineage"]["source_file"]
    rows = [_row("revenue", 100), _row("net_income", 10), current_assets, current_liabilities]
    context = engine.build_artifact(tickers=["AAA"], rows=rows, issuer_types={"AAA": "corporate"},
                                    source_identities={"retained": "x"}, requested_at="t")
    product = build_product_projection(financial_context=context, product_tickers=["AAA"], requested_at="t")
    compact = product["records"]["AAA"]
    assert compact["working_capital_state"] == "POSITIVE_NET_WORKING_CAPITAL"
    assert compact["feature_fitness"]["current_ratio"]["fitness"] == "READY"
    # Flat display fields stay qualitative. Released feature evidence retains the
    # derived value and source facts explicitly, without exposing raw statement rows.
    assert 'current_assets' not in compact and 'current_liabilities' not in compact
    evidence = compact['feature_fitness']['net_working_capital']['source_feature_context']
    assert evidence['value'] == context['records']['AAA']['features']['net_working_capital']['value'] == 350
    assert evidence['source_context_identity'] == context['artifact_identity']
    assert {r['fact_id'] for r in evidence['source_fact_refs']} == {'current_assets', 'current_liabilities'}
    assert 'features' not in compact and 'reported_value' not in json.dumps(compact)


def test_compact_projection_exposes_gross_margin_trajectory_state_not_raw_amounts():
    gross_profit = _row("gross_profit", 837)
    revenue = _row("revenue", 100)
    # `_row()` defaults each metric to a distinct source file; align them so the
    # same-representation pairing in `_same_period_pair` can actually form.
    gross_profit["source_lineage"]["source_file"] = revenue["source_lineage"]["source_file"]
    rows = [revenue, _row("net_income", 10), gross_profit]
    context = engine.build_artifact(tickers=["AAA"], rows=rows, issuer_types={"AAA": "corporate"},
                                    source_identities={"retained": "x"}, requested_at="t")
    product = build_product_projection(financial_context=context, product_tickers=["AAA"], requested_at="t")
    compact = product["records"]["AAA"]
    assert compact["feature_fitness"]["gross_margin"]["fitness"] == "READY"
    assert compact["gross_margin_trajectory_state"] == "UNAVAILABLE"  # only one retained period
    # The compact contract exposes qualitative state/fitness only, never the raw amounts.
    assert "837" not in json.dumps(compact)


def test_compact_projection_exposes_fcf_proxy_status_method_and_direction_not_value():
    operating_cash_flow = _row("operating_cash_flow", 100)
    capital_expenditure = _row("capital_expenditure", -37)
    capital_expenditure["source_lineage"]["source_file"] = operating_cash_flow["source_lineage"]["source_file"]
    context = engine.build_artifact(tickers=["AAA"], rows=[_row("revenue", 100), _row("net_income", 10), operating_cash_flow, capital_expenditure],
                                    issuer_types={"AAA": "corporate"}, source_identities={"retained": "x"}, requested_at="t")
    product = build_product_projection(financial_context=context, product_tickers=["AAA"], requested_at="t")
    compact = product["records"]["AAA"]
    proxy = compact["free_cash_flow_proxy"]
    assert proxy["feature_id"] == "free_cash_flow_proxy"
    assert proxy["fitness"] == "READY"
    assert proxy["method"] == "same_provider_same_period_operating_cash_flow_plus_signed_capex/v1"
    assert compact["free_cash_flow_proxy_direction_state"] == "UNAVAILABLE"
    assert "value" not in proxy
    evidence = compact['feature_fitness']['free_cash_flow_proxy']['source_feature_context']
    assert evidence['value'] == context['records']['AAA']['features']['free_cash_flow_proxy']['value'] == 63
    assert evidence['source_context_identity'] == context['artifact_identity']
    assert {r['fact_id'] for r in evidence['source_fact_refs']} == {'operating_cash_flow', 'capital_expenditure'}
    assert 'features' not in compact and 'reported_value' not in json.dumps(compact)


def test_delivery_attaches_compact_after_slim_and_retains_absent_ndjson_context():
    product = _product()
    operation = {"product": {"artifact_identity": "p", "authority_boundary": {}, "market_brief": {}, "macro_context": {},
        "research_cohorts": {}, "high_priority_full_universe_review_set": {}, "watchlist": {}, "aggregate_validation": {"entry_relevant_90_count": 0},
        "detailed_research_cards": {"AAA": {"ticker": "AAA"}}, "risk_data_gap_panel": {}, "what_to_verify_next": [], "source_artifact_identities": {}},
        "manifest": {"market_session": "2026-08-28", "operation_identity": "o", "producer_head": "h", "consumer_head": "c", "input_artifacts": {}, "outputs": {}, "warnings": [], "session_coherence": {}, "coverage_summary": {}},
        "peer": {}, "scenario": {}, "strategy": {}}
    inputs = {"descriptive": {"records": {"AAA": {}, "BBB": {}}}, "tactical": {}, "fundamental": {}, "valuation": {},
              "market_flow_positioning": {}, "corporate_intelligence": {}, "financial_analysis_product_context": product}
    delivery = build_delivery(operation, inputs)
    rows = {row["ticker"]: row for row in map(json.loads, delivery["full_universe"].decode().splitlines())}
    assert rows["AAA"]["financial_analysis"]["status"] == "AVAILABLE"
    assert rows["AAA"]["financial_analysis"]["deterministic_positive_evidence"] == ["AAA: profitable retained net income"]
    assert rows["BBB"]["financial_analysis"]["status"] == "ABSENT"
    assert "lineage" not in rows["AAA"]["financial_analysis"]
