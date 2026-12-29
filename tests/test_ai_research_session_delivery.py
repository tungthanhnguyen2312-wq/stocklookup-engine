import hashlib
import json
from copy import deepcopy

import pytest

from stocklookup_core.decision.ai_research_session_delivery import AI_CONTRACT, FULL_UNIVERSE_COMPANION_ROLE, PRIMARY_HUMAN_REVIEW_FILENAME, build_delivery
from stocklookup_core.decision.current_daily_decision_research_product import OWNER_FOCUS_TICKERS, WATCHLIST, ABSENT_OWNER_FOCUS_STATUS
from stocklookup_core.research.owner_research_focus import broader_watchlist, owner_focus_tickers


def _integrated_delivery_fixture(*, session="2026-08-21", identity="integrated_investment_decision_product/v1:integrated-1"):
    return {
        "contract_version": "integrated_investment_decision_product/v1",
        "session": session,
        "artifact_identity": identity,
        "coverage": {"universe_denominator": 1, "residual": 0},
        "records": {
            "AAA": {
                "ticker": "AAA",
                "as_of_session": session,
                "decision_identity": "decision:AAA:0001",
                "research_action_posture": "INITIATE_ON_BREAKOUT",
                "evidence_currency": "CURRENT_SESSION",
                "evidence_currency_gate": {"applied": False, "rule": "NO_CURRENT_EVIDENCE_NEVER_WAIT_FOR_CONFIRMATION"},
                "evidence_currency_lineage": {"disposition": "SAME_SESSION_TECHNICAL_COVERED", "feature_as_of_session": session},
                "position_context": {"position_state": "UNKNOWN_POSITION_NOT_SUPPLIED", "status": "NOT_SUPPLIED"},
                "opportunity_priority": {"status": "AVAILABLE", "research_priority_tier": "MONITOR", "authority": "INSPECTION_ORDER_ONLY_NOT_AN_ACTION_POSTURE"},
                "tactical_phase": "BREAKOUT_CONFIRMED",
                "trigger": {"trigger_type": "BREAKOUT", "trigger_level": 42.5, "trigger_state": "TRIGGERED", "distance_to_trigger_pct": 0.0},
                "invalidation": {"invalidation_level": 40.0, "invalidation_method": "CLOSE_BELOW_SUPPORT", "distance_to_invalidation_pct": 0.06},
                "evidence_axis_coherence": {"state": "COHERENT", "reason_codes": ["CONFIRMED"]},
                "evidence_axes": {"TACTICAL_STRUCTURE": {"state": "AVAILABLE"}},
                "financial_composite_context": {"financial_composite_state": "FUNDAMENTALS_IMPROVING"},
                "corporate_intelligence_context": {"state": "INFORMATIONAL_ONLY"},
                "material_uncertainties": ["EVIDENCE_LIMITED"],
                "counter_thesis": ["BREAKOUT_FAILURE"],
                "missing_evidence_decision_effect": "DOES_NOT_BLOCK_CURRENT_RESEARCH",
                "why_now": "Existing technical confirmation.",
                "participation": {"status": "AVAILABLE"},
                "valuation_context_summary": {"pe_multiple": 11.25, "status": "AVAILABLE"},
                "valuation_methods": {
                    "P/E": {"method_id": "P/E", "status": "RESEARCH_USABLE", "applicability": "APPLICABLE", "value": 11.25},
                    "P/B": {"method_id": "P/B", "status": "INPUT_BLOCKED", "applicability": "INPUT_BLOCKED", "blocker_reason_codes": ["ENTITY_CLASS_UNRESOLVED"], "value": None, "target_price": 99.0},
                },
                "valuation_method_reconciliation": {"P/E": {"comparison_status": "AVAILABLE"}},
                "source_identities": {"technical": "technical:1"},
            },
        },
    }


def _daily_brief_fixture(integrated, *, session="2026-08-21"):
    return {
        "contract_version": "daily_integrated_decision_brief/v1",
        "session": session,
        "artifact_identity": "daily_integrated_decision_brief/v1:brief-1",
        "coverage": {"watchlist_coverage": 1},
        "what_changed_today": {"availability": "AVAILABLE", "new_actionable_now": ["AAA"]},
        "source_artifact_identities": {"integrated_investment_decision_product": integrated["artifact_identity"]},
    }


def _operation():
    product = {"artifact_identity": "product:1", "authority_boundary": {"is_actionable": False, "probability": "UNKNOWN_UNCALIBRATED"}, "market_brief": {"coverage": {"technical": 0}}, "macro_context": {"status": "UNAVAILABLE"}, "research_cohorts": {"EARLY_REVERSAL": {"count": 1, "tickers": ["AAA"]}}, "high_priority_full_universe_review_set": {"count": 1, "tickers": ["AAA"]}, "watchlist": {"cards_available": 1, "tickers": ["AAA"]}, "aggregate_validation": {"entry_relevant_90_count": 1}, "detailed_research_cards": {"AAA": {"ticker": "AAA", "current_decision_state": {"entry_action": "WAIT", "is_actionable": False}, "market_flow_positioning": {"status": "UNAVAILABLE", "traded_value": 0.0}, "valuation_context": {"strict_valuation_status": "UNAVAILABLE"}}}, "risk_data_gap_panel": {"technical_unavailable": 0}, "what_to_verify_next": ["verify"] , "source_artifact_identities": {"descriptive": "descriptive:1"}}
    manifest = {"market_session": "2026-08-21", "operation_identity": "operation:1", "producer_head": "producer", "consumer_head": "consumer", "input_artifacts": {"descriptive": {"artifact_identity": "descriptive:1", "session": "2026-08-21"}}, "outputs": {"daily_product": "product:1"}, "warnings": ["warning"], "session_coherence": {"session": "2026-08-21"}, "coverage_summary": {}}
    return {"product": product, "manifest": manifest, "peer": {"records": {"AAA": {"status": "AVAILABLE"}}}, "scenario": {"records": {"AAA": {"probability_status": "UNKNOWN_UNCALIBRATED"}}}, "strategy": {"records": {"AAA": {"strategies": []}}}, "portfolio_risk": None}


def test_suspended_share_events_are_display_only():
    from stocklookup_core.decision.private_owner_surface import _build_ticker_delta_record

    session = "2026-12-30"
    operation = _operation()
    operation["manifest"]["market_session"] = session
    inputs = {
        "descriptive": {"records": {"AAA": {"status": "SUSPENDED"}}},
        "corporate_intelligence": {"session": session, "records": {"AAA": {"events": [
            {"event_id": "a", "event_type": "AGM", "ex_date": "2026-12-23"},
            {"event_id": "b", "event_type": "RIGHTS", "ex_date": "2027-01-04"},
            {"event_id": "c", "event_type": "OTHER"},
        ]}}},
        "event_calendar_evidence": {"segments": [{
            "start": "2026-12-23", "end": "2026-12-30",
            "sessions": ["2026-12-23", "2026-12-24", "2026-12-25", "2026-12-28", "2026-12-29", "2026-12-30"],
        }]},
    }
    before = deepcopy((operation, inputs))
    baseline = build_delivery(operation, {"descriptive": inputs["descriptive"]})
    result = build_delivery(operation, inputs)
    card = json.loads(result["primary"])["ticker_research_contexts"]["AAA"]
    details = card["event_details"]
    assert [item["age_in_sessions"] for item in details] == [5, None, None]
    assert [item["status"] for item in details] == ["Gần đây", "Sắp tới", "Chưa xác minh ngày"]
    assert json.loads(result["full_universe"])["event_details"] == details
    private = _build_ticker_delta_record(
        "AAA", session=session, bundle_ctx=card, screener_card=None,
        brief_watchlist_row=None, transition_row=None, pe_eq_record=None, position_info=None, rights={})
    assert private["corporate_events"]["event_details"] == details
    assert result["projection"] == baseline["projection"]
    assert (operation, inputs) == before
    assert {key: value for key, value in card.items() if key != "event_details"} == (
        json.loads(baseline["primary"])["ticker_research_contexts"]["AAA"])


def test_public_cockpit_preserves_daily_input_identity_parity():
    operation = _operation()
    operation["manifest"]["input_artifacts"]["valuation"] = {
        "artifact_identity": "valuation:fixture", "contract_version": "valuation/v1",
        "session": "2026-08-21", "freshness_state": "CURRENT_SESSION_COHERENT"}
    before = deepcopy(operation)
    result = build_delivery(operation, {"descriptive": {"records": {"AAA": {}}}})
    private, public = json.loads(result["primary"]), json.loads(result["projection"])
    assert public["source"]["input_artifacts"] == private["lineage"]["input_artifacts"] == operation["manifest"]["input_artifacts"]
    assert public["source"]["output_artifacts"] == operation["manifest"]["outputs"]
    assert operation == before


def test_lazy_delivery_keeps_all_five_eager_output_bytes_and_source_ownership(monkeypatch):
    import stocklookup_core.decision.ai_research_session_delivery as delivery
    integrated = _integrated_delivery_fixture()
    brief = _daily_brief_fixture(integrated)
    inputs = {"descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {}}},
              "fundamental": {"records": {}}, "valuation": {"records": {}},
              "integrated_investment_decision_product": integrated, "daily_integrated_decision_brief": brief}
    before = deepcopy(integrated)
    actual = delivery.build_delivery(_operation(), inputs)
    projected = delivery._DeliveryRecordProjections(integrated, integrated['session'])
    projected['AAA']['counter_thesis'].append('caller mutation')
    assert integrated == before
    monkeypatch.setattr(delivery, '_DeliveryRecordProjections', lambda value, session:
        delivery.project_integrated_decision_delivery_overlay(session, value, brief)['records'])
    assert delivery.build_delivery(_operation(), inputs) == actual
    assert integrated == before


@pytest.mark.parametrize('integrated', [False, True])
def test_spooled_companion_preserves_all_five_native_payloads(tmp_path, monkeypatch, integrated):
    import stocklookup_core.decision.ai_research_session_delivery as delivery
    operation = _operation()
    inputs = {'descriptive': {'records': {'ZZZ': {}, 'AAA': {}, 'BBB': {}}},
              'tactical': {'records': {}}, 'fundamental': {'records': {}}, 'valuation': {'records': {}}}
    if integrated:
        iid = _integrated_delivery_fixture()
        inputs.update(integrated_investment_decision_product=iid,
                      daily_integrated_decision_brief=_daily_brief_fixture(iid))
    saved = deepcopy((operation, inputs))
    expected = delivery.build_delivery(operation, inputs)
    monkeypatch.setattr(delivery.io, 'BytesIO', lambda *a, **k: pytest.fail('universe-sized companion buffer'))
    path = tmp_path/'companion.ndjson'
    with path.open('wb') as stream:
        actual = delivery.build_delivery(operation, inputs, full_universe_stream=stream)
    assert actual['full_universe'] is None
    actual['full_universe'] = path.read_bytes()
    assert actual == expected
    assert (operation, inputs) == saved
    assert len(path.read_bytes().splitlines()) == 3


def test_spooled_companion_refuses_short_writes():
    class Short:
        def write(self, data):
            return len(data)-1
    with pytest.raises(OSError, match='DELIVERY_COMPANION_SHORT_WRITE'):
        build_delivery(_operation(), {'descriptive': {'records': {'AAA': {}}}}, full_universe_stream=Short())


def test_valuation_handoff_preserves_research_proxy_versus_authoritative_unavailable():
    from stocklookup_core.decision.ai_research_session_delivery import _valuation_handoff
    row = {
        "price_input": {"status": "PRICE_READY", "session": "2026-08-26"},
        "share_basis_input": {"status": "PROVIDER_REPORTED_LAGGED"},
        "financial_input": {"authority": "PROVIDER_RESEARCH"},
        "metrics": {
            "market_cap": {"status": "RESEARCH_USABLE", "labels": ["CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE"], "blocked_reasons": [], "first_blocker": None},
            "P/E": {"status": "BLOCKED", "labels": [], "blocked_reasons": ["PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS"], "first_blocker": "FINANCIAL_FACT_MISSING"},
        },
        "shadow_proxy_valuation": {
            "authority_tier": "SHADOW_RESEARCH_ONLY",
            "share_basis_type": "PROVIDER_ISSUED_SHARE_PROXY",
            "metrics": {"proxy_market_cap": {"status": "SHADOW_PROXY_READY", "labels": ["SHADOW", "NOT_COMMON_OUTSTANDING_SHARE_BASIS"]}},
        },
        "value_strategy": {"status": "BLOCKED"},
    }
    handoff = _valuation_handoff(row)
    assert handoff["metrics"]["market_cap"]["authority_note"] == "RESEARCH_PROXY_VALUATION_AVAILABLE_NOT_AUTHORITATIVE"
    assert handoff["metrics"]["P/E"]["authority_note"] == "AUTHORITATIVE_VALUATION_UNAVAILABLE"
    assert handoff["research_proxy_is_not_a_value_judgment"] is True
    assert handoff["is_actionable"] is False
    blob = json.dumps(handoff)
    assert '"BUY"' not in blob and '"SELL"' not in blob
    assert "target_price" not in blob
    operation = _operation()
    inputs = {
        "descriptive": {"records": {"AAA": {}}},
        "tactical": {"records": {"AAA": {"entry_state": "WAIT"}}},
        "fundamental": {"records": {"AAA": None}},
        "valuation": {"records": {"AAA": row}},
        "market_flow_positioning": {"records": {"AAA": {"traded_value": 0.0}}},
        "corporate_intelligence": {"records": {"AAA": {"status": "NO_RETAINED_INTELLIGENCE"}}},
    }
    universe = json.loads(build_delivery(operation, inputs)["full_universe"])
    assert universe["valuation_context"]["metrics"]["market_cap"]["status"] == "RESEARCH_USABLE"
    assert universe["valuation_context"]["metrics"]["P/E"]["first_blocker"] == "FINANCIAL_FACT_MISSING"


def test_delivery_is_deterministic_and_preserves_boundaries():
    operation = _operation()
    inputs = {"descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {"entry_state": "WAIT"}}}, "fundamental": {"records": {"AAA": None}}, "valuation": {"records": {"AAA": {"status": "UNAVAILABLE"}}}, "market_flow_positioning": {"records": {"AAA": {"traded_value": 0.0}}}, "corporate_intelligence": {"records": {"AAA": {"status": "NO_RETAINED_INTELLIGENCE"}}}}
    one, two = build_delivery(operation, inputs), build_delivery(operation, inputs)
    assert one == two
    primary = json.loads(one["primary"])
    assert primary["schema_version"] == AI_CONTRACT
    assert primary["authority_boundary"]["is_actionable"] is False
    assert primary["ticker_research_contexts"]["AAA"]["market_flow_positioning"]["traded_value"] == 0.0
    assert json.loads(one["manifest"])["files"]["ai_research_full_universe.ndjson"]["record_count"] == 1
    assert len(one["full_universe"].splitlines()) == 1
    primary_only = build_delivery(operation, inputs, retain_delivery_companions=False)
    assert primary_only == {"primary": one["primary"]}


def test_integrated_delivery_overlay_preserves_native_values_and_cockpit_card():
    operation = _operation()
    integrated = _integrated_delivery_fixture()
    brief = _daily_brief_fixture(integrated)
    inputs = {
        "descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {}}},
        "fundamental": {"records": {}}, "valuation": {"records": {}},
        "market_flow_positioning": {"records": {}}, "corporate_intelligence": {"records": {}},
        "integrated_investment_decision_product": integrated,
        "daily_integrated_decision_brief": brief,
    }
    one, two = build_delivery(operation, inputs), build_delivery(operation, inputs)
    assert one == two
    primary = json.loads(one["primary"])
    row = primary["ticker_research_contexts"]["AAA"]["integrated_decision_v1"]
    assert row["research_action_posture"] == "INITIATE_ON_BREAKOUT"
    assert row["trigger"]["trigger_level"] == 42.5
    assert row["invalidation"]["invalidation_level"] == 40.0
    assert row["evidence_axis_coherence"]["state"] == "COHERENT"
    assert row["valuation_methods"]["P/E"]["value"] == 11.25
    assert row["valuation_methods"]["P/B"]["status"] == "INPUT_BLOCKED"
    assert "target_price" not in json.dumps(row["valuation_methods"])
    companion = json.loads(one["full_universe"])
    assert companion["integrated_decision_v1"]["trigger"]["distance_to_trigger_pct"] == 0.0
    projection = json.loads(one["projection"])
    overlay = primary["integrated_decision_overlay_v1"]
    assert overlay["daily_integrated_decision_brief_identity"] == brief["artifact_identity"]
    assert overlay["integrated_investment_decision_product_identity"] == integrated["artifact_identity"]
    assert overlay["session"] == integrated["session"] == brief["session"]
    assert json.loads(one["manifest"])["daily_integrated_decision_brief_identity"] == brief["artifact_identity"]
    card = projection["decision_card_v1"]["AAA"]
    assert card["verdict"] == "INITIATE_ON_BREAKOUT"
    assert card["entry_trigger"]["trigger_level"] == 42.5
    assert card["authority_boundary"]["research_support_not_execution_instruction"] is True
    assert card["authority_boundary"]["no_target_price"] is True


def test_integrated_delivery_rejects_cross_session_or_mismatched_brief_identity():
    operation = _operation()
    integrated = _integrated_delivery_fixture(session="2026-08-20")
    inputs = {"descriptive": {"records": {"AAA": {}}}, "integrated_investment_decision_product": integrated}
    with pytest.raises(ValueError, match="INTEGRATED_DELIVERY_SESSION_MISMATCH"):
        build_delivery(operation, inputs)
    integrated = _integrated_delivery_fixture()
    brief = _daily_brief_fixture(integrated)
    brief["source_artifact_identities"]["integrated_investment_decision_product"] = "integrated_investment_decision_product/v1:other"
    inputs["integrated_investment_decision_product"] = integrated
    inputs["daily_integrated_decision_brief"] = brief
    with pytest.raises(ValueError, match="DAILY_INTEGRATED_BRIEF_SOURCE_IDENTITY_MISMATCH"):
        build_delivery(operation, inputs)
    brief = _daily_brief_fixture(integrated, session="2026-08-20")
    inputs["daily_integrated_decision_brief"] = brief
    with pytest.raises(ValueError, match="DAILY_INTEGRATED_BRIEF_SESSION_MISMATCH"):
        build_delivery(operation, inputs)


# Exact shipped projection snapshot from 9d567d056e8c79494572e288e88dbf00af637ce6.
# Embedded so clean, shallow CI needs no historical Git object.
LEGACY_ACCOUNTING_PROJECTION_SOURCE = r'''
def _selected_fields(value: Any, fields: tuple[str, ...]) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    return {field: copy.deepcopy(value.get(field)) for field in fields if field in value}

def _valuation_methods_for_delivery(record: Mapping[str, Any]) -> dict[str, Any]:
    """Pass through qualified valuation values and blocked states without a calculation."""
    result: dict[str, Any] = {}
    for name, method in sorted((record.get("valuation_methods") or {}).items()):
        if not isinstance(method, Mapping):
            continue
        row = _selected_fields(method, (
            "method_id", "status", "applicability", "blocker_reason_codes",
            "period_basis", "value", "source_status", "p3f_method_status",
        )) or {}
        # Targets, fair values, and probabilities are deliberately not a delivery
        # field, even when an upstream blocked row represents them as null.
        result[str(name)] = row
    return result

def project_integrated_decision_for_ai_delivery(record: Any, *, integrated_identity: str | None = None) -> dict[str, Any] | None:
    """Project one Integrated Decision record for AI delivery.

    M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: the decision-surface fields (ticker binding,
    ``evidence_currency`` and its gate/lineage, ``position_context``, priority) are
    copied verbatim from the canonical record, never recomputed here.  A field the
    record does not carry is delivered as ``None``; it is never inferred. ``is_actionable`` and
    the other boundary flags are fixed by this contract, not taken from the record, so the whole
    returned object (boundary flags included) is what AI handoff verification requires exactly.
    """
    if not isinstance(record, Mapping):
        return None
    trigger = _selected_fields(record.get("trigger"), (
        "trigger_type", "trigger_level", "trigger_state", "distance_to_trigger_pct",
        "condition", "watchlist_condition",
    ))
    invalidation = _selected_fields(record.get("invalidation"), (
        "invalidation_level", "invalidation_method", "distance_to_invalidation_pct",
        "condition", "watchlist_condition",
    ))
    return {
        "ticker": record.get("ticker"),
        "decision_identity": record.get("decision_identity"),
        "integrated_investment_decision_product_identity": integrated_identity,
        "as_of_session": record.get("as_of_session"),
        "research_action_posture": record.get("research_action_posture"),
        "posture_condition_class": record.get("posture_condition_class"),
        "research_action_policy_version": record.get("research_action_policy_version", "v1"),
        "evidence_currency": record.get("evidence_currency"),
        "evidence_currency_gate": copy.deepcopy(record.get("evidence_currency_gate")),
        "evidence_currency_lineage": copy.deepcopy(record.get("evidence_currency_lineage")),
        "position_context": copy.deepcopy(record.get("position_context")),
        "opportunity_priority": copy.deepcopy(record.get("opportunity_priority")),
        "tactical_phase": record.get("tactical_phase"),
        "trigger": trigger,
        "invalidation": invalidation,
        "evidence_axis_coherence": copy.deepcopy(record.get("evidence_axis_coherence")),
        "evidence_axes": copy.deepcopy(record.get("evidence_axes")),
        **({"financial_peer_context": copy.deepcopy(record["financial_peer_context"])} if "financial_peer_context" in record else {}),
        "financial_composite_context": copy.deepcopy(record.get("financial_composite_context")),
        "corporate_intelligence_context": copy.deepcopy(record.get("corporate_intelligence_context")),
        "material_uncertainties": copy.deepcopy(record.get("material_uncertainties")),
        "counter_thesis": copy.deepcopy(record.get("counter_thesis")),
        "missing_evidence_decision_effect": copy.deepcopy(record.get("missing_evidence_decision_effect")),
        "why_now": copy.deepcopy(record.get("why_now")),
        "participation": copy.deepcopy(record.get("participation")),
        "valuation_context_summary": copy.deepcopy(record.get("valuation_context_summary")),
        "valuation_methods": _valuation_methods_for_delivery(record),
        "valuation_method_reconciliation": copy.deepcopy(record.get("valuation_method_reconciliation")),
        "source_identities": copy.deepcopy(record.get("source_identities")),
        # CURRENT_RESEARCH_DECISION_CONVERGENCE_V1: the Producer's per-dimension explanation of
        # what is available, proxy, qualified, blocked or non-applicable and why -- passed
        # through so AI never reverse-engineers a disappeared metric.
        "current_research_decision_input": copy.deepcopy(record.get("current_research_decision_input")),
        "is_actionable": False,
        "research_support_not_execution_instruction": True,
        "no_target_price": True,
        "no_calibrated_probability": True,
        "no_position_size": True,
    }
'''
LEGACY_ACCOUNTING_PROJECTION_SHA256 = 'fb5f7fbd876a5216fd7d980a71eabe46e71ad72437400bf05a09f8438ee9b4f9'


@pytest.fixture(scope="module")
def legacy_accounting_delivery_projection():
    """Execute only the three shipped projection functions, without importing historical code."""
    import ast
    import copy
    from typing import Any, Mapping

    source = LEGACY_ACCOUNTING_PROJECTION_SOURCE
    assert hashlib.sha256(source.encode()).hexdigest() == LEGACY_ACCOUNTING_PROJECTION_SHA256
    names = {"_selected_fields", "_valuation_methods_for_delivery", "project_integrated_decision_for_ai_delivery"}
    functions = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in functions} == names
    namespace = {"copy": copy, "Any": Any, "Mapping": Mapping}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "<shipped-delivery-projection>", "exec"), namespace)
    return namespace["project_integrated_decision_for_ai_delivery"]


def _accounting_delivery_inputs(session):
    operation = _operation()
    operation["manifest"]["market_session"] = session
    operation["manifest"]["session_coherence"]["session"] = session
    integrated = _integrated_delivery_fixture(session=session)
    record = integrated["records"]["AAA"]
    record["valuation_methods"]["P/E_REPORTED_PERIOD"] = {
        "method_id": "P/E_REPORTED_PERIOD", "status": "RESEARCH_USABLE", "applicability": "APPLICABLE",
        "value": 20.0, "period_basis": "2026-H1", "blocker_reason_codes": [],
        "earnings_definition": "REPORTED_TOTAL_NET_INCOME_NOT_PARENT_ATTRIBUTABLE",
        "denominator_metric": "net_income", "denominator_period_semantics": "SINGLE_REPORTING_PERIOD_NOT_ANNUALIZED",
        "statement_scope": "consolidated", "share_basis": "CURRENT_SHARE_RESEARCH_PROXY",
        "limitations": ["CURRENT_RESEARCH_ONLY", "NOT_AUTHORITATIVE", "NO_ANNUALIZATION_OR_TTM"],
        "target_price": 999.0, "fair_value": 998.0, "probability": 0.9,
    }
    record["valuation_methods"]["P/B_CURRENT_RESEARCH"] = {
        "method_id": "P/B_CURRENT_RESEARCH", "status": "RESEARCH_USABLE", "applicability": "APPLICABLE",
        "value": 2.0, "period_basis": "POINT_IN_TIME_BALANCE_SHEET", "blocker_reason_codes": [],
        "equity_definition": "TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT",
        "statement_scope": "consolidated", "share_basis": "CURRENT_SHARE_RESEARCH_PROXY",
        "limitations": ["CURRENT_RESEARCH_ONLY", "NCI_NOT_DEDUCTED"],
    }
    brief = _daily_brief_fixture(integrated, session=session)
    return operation, integrated, brief, {
        "descriptive": {"records": {"AAA": {}}},
        "integrated_investment_decision_product": integrated, "daily_integrated_decision_brief": brief,
    }


@pytest.mark.parametrize("session", ["2026-10-12", "2026-10-13"])
def test_possible_sealed_deliveries_keep_all_shipped_bytes(session, monkeypatch, legacy_accounting_delivery_projection):
    import stocklookup_core.decision.ai_research_session_delivery as delivery

    monkeypatch.setattr(delivery, "owner_focus_tickers", lambda: ("AAA",))
    operation, integrated, _brief, inputs = _accounting_delivery_inputs(session)
    # Neither a record date nor a delivery flag can choose the new source-session epoch.
    integrated["records"]["AAA"]["as_of_session"] = "2099-01-01"
    operation["manifest"]["accounting_qualifiers_enabled"] = True
    current = build_delivery(operation, inputs)
    with monkeypatch.context() as old:
        old.setattr(delivery, "project_integrated_decision_for_ai_delivery",
                    lambda record, *, integrated_identity=None, source_session=None:
                    legacy_accounting_delivery_projection(record, integrated_identity=integrated_identity))
        shipped = build_delivery(operation, inputs)
    assert current == shipped  # primary, full universe, cockpit, manifest and brief bytes


@pytest.mark.parametrize("source_session", [None, "", "not-a-date", "2026-02-30", "20261014", "2026-10-14T00:00:00Z"])
def test_absent_invalid_or_noncanonical_source_session_keeps_legacy_projection(source_session, legacy_accounting_delivery_projection):
    from stocklookup_core.decision.ai_research_session_delivery import project_integrated_decision_for_ai_delivery

    _operation, integrated, _brief, _inputs = _accounting_delivery_inputs("2026-10-14")
    record = integrated["records"]["AAA"]
    expected = legacy_accounting_delivery_projection(record, integrated_identity=integrated["artifact_identity"])
    assert project_integrated_decision_for_ai_delivery(record, integrated_identity=integrated["artifact_identity"],
                                                      source_session=source_session) == expected


@pytest.mark.parametrize("session", ["2026-10-13", "2026-10-14", "2026-10-15"])
def test_actual_delivery_verifier_and_cockpit_preserve_prospective_accounting_labels(session, monkeypatch, tmp_path):
    import stocklookup_core.decision.ai_research_session_delivery as delivery
    from pathlib import Path
    # This imports verifier functions, not the production launcher. An operator's
    # active-writer binding on the test host must not authorize/refuse a fixture.
    with monkeypatch.context() as isolated:
        isolated.setattr(Path, "home", lambda: tmp_path)
        from tools import run_owner_daily as workflow

    monkeypatch.setattr(delivery, "owner_focus_tickers", lambda: ("AAA",))
    operation, integrated, brief, inputs = _accounting_delivery_inputs(session)
    snapshot = deepcopy(inputs)
    result = build_delivery(operation, inputs)
    primary = json.loads(result["primary"])
    companion = json.loads(result["full_universe"])
    cockpit = json.loads(result["projection"])
    contexts = [primary["ticker_research_contexts"]["AAA"]["integrated_decision_v1"],
                primary["owner_focus_research_contexts"][0]["integrated_decision_v1"], companion["integrated_decision_v1"]]
    method_views = [context["valuation_methods"] for context in contexts]
    for methods in method_views:
        pe, pb = methods["P/E_REPORTED_PERIOD"], methods["P/B_CURRENT_RESEARCH"]
        assert (pe["value"], pe["status"], pb["value"], pb["status"]) == (20.0, "RESEARCH_USABLE", 2.0, "RESEARCH_USABLE")
        if session >= "2026-10-14":
            assert pe["earnings_definition"] == integrated["records"]["AAA"]["valuation_methods"]["P/E_REPORTED_PERIOD"]["earnings_definition"]
            assert pe["denominator_metric"] == "net_income"
            assert pe["denominator_period_semantics"] == "SINGLE_REPORTING_PERIOD_NOT_ANNUALIZED"
            assert pb["equity_definition"] == integrated["records"]["AAA"]["valuation_methods"]["P/B_CURRENT_RESEARCH"]["equity_definition"]
            assert "NCI_NOT_DEDUCTED" in pb["limitations"]
        else:
            assert "earnings_definition" not in pe and "equity_definition" not in pb
        assert "earnings_definition" not in methods["P/E"]  # absent source labels are not inferred
        assert not {"target_price", "fair_value", "probability"}.intersection(pe)
    # The AI primary/companion are private. The cockpit is public and retains
    # accounting labels and availability while withholding unlicensed numbers.
    public_methods = cockpit["decision_card_v1"]["AAA"]["valuation"]["methods"]
    for method_id in ("P/E_REPORTED_PERIOD", "P/B_CURRENT_RESEARCH"):
        public = public_methods[method_id]
        private = method_views[0][method_id]
        assert public["value"] is None
        assert public["status"] == private["status"] == "RESEARCH_USABLE"
        assert public["distribution_surface"] == "PUBLIC_DASHBOARD"
        assert public["distribution_status"] == "STATUS_ONLY"
        assert public["distribution_reason"] == "PUBLIC_LEGACY_VALUATION_OR_PRICE_INPUT_RIGHTS_UNVERIFIED"
        assert not {"target_price", "fair_value", "probability"}.intersection(public)
        for key in ("earnings_definition", "equity_definition", "limitations"):
            if key in private:
                assert public[key] == private[key]
            else:
                assert key not in public
    assert "earnings_definition" not in public_methods["P/E"]
    assert all(context["research_action_posture"] == "INITIATE_ON_BREAKOUT" for context in contexts)
    assert cockpit["decision_card_v1"]["AAA"]["verdict"] == "INITIATE_ON_BREAKOUT"
    assert inputs == snapshot
    (tmp_path / delivery.PRIMARY_HUMAN_REVIEW_FILENAME).write_bytes(result["primary"])
    (tmp_path / delivery.FULL_UNIVERSE_LOOKUP_FILENAME).write_bytes(result["full_universe"])
    overlay = delivery.project_integrated_decision_delivery_overlay(session, integrated, brief)
    projections = overlay.pop("records")
    authority = {"operation_identity": operation["manifest"]["operation_identity"],
                 "product_identity": operation["product"]["artifact_identity"],
                 "overlay_header": overlay, "projections": projections,
                 "scoped": ["AAA"], "owner_focus": ["AAA"], "full_universe": ["AAA"]}
    assert workflow._verify_m1_ai_delivery(tmp_path, session, authority) == {
        "ticker_research_contexts": 1, "owner_focus_research_contexts": 1, "full_universe_rows": 1}
    if session >= "2026-10-14":
        primary["ticker_research_contexts"]["AAA"]["integrated_decision_v1"]["valuation_methods"]["P/E_REPORTED_PERIOD"]["earnings_definition"] = "PARENT_PROFIT"
        (tmp_path / delivery.PRIMARY_HUMAN_REVIEW_FILENAME).write_text(json.dumps(primary), encoding="utf-8")
        with pytest.raises(workflow.OwnerDailyError, match="M1_AI_DELIVERY_PROJECTION_MISMATCH"):
            workflow._verify_m1_ai_delivery(tmp_path, session, authority)


def test_integrated_delivery_without_brief_preserves_standalone_semantics():
    operation = _operation()
    integrated = _integrated_delivery_fixture()
    inputs = {
        "descriptive": {"records": {"AAA": {}}},
        "integrated_investment_decision_product": integrated,
    }
    delivery = build_delivery(operation, inputs)
    primary = json.loads(delivery["primary"])
    assert primary["integrated_decision_overlay_v1"]["daily_integrated_decision_brief_identity"] is None
    assert primary["integrated_decision_overlay_v1"]["integrated_investment_decision_product_identity"] == integrated["artifact_identity"]
    assert len(delivery["full_universe"].splitlines()) == 1


def test_conditions_survive_primary_companion_and_cockpit_without_reinterpretation():
    integrated = _integrated_delivery_fixture()
    record = integrated["records"]["AAA"]
    for role, operator in [("trigger", "<"), ("invalidation", ">")]:
        record[role]["condition"] = {
            "status": "MACHINE_EVALUABLE", "operator": operator,
            "reference_level": 100.0, "reason_codes": ["EXISTING_READY_FIXED_T0_CLOSE_BOUNDARY"],
            "source_strategy_identity": "verified:projection",
        }
        record[role]["watchlist_condition"] = {
            "status": "NOT_MACHINE_EVALUABLE", "reason_codes": ["FUTURE_STRATEGY_MEASUREMENT_REQUIRED"],
        }
    operation = _operation()
    inputs = {"descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {}}},
              "fundamental": {"records": {}}, "valuation": {"records": {}},
              "integrated_investment_decision_product": integrated}
    delivery = build_delivery(operation, inputs)
    primary = json.loads(delivery["primary"])["ticker_research_contexts"]["AAA"]["integrated_decision_v1"]
    companion = json.loads(delivery["full_universe"])["integrated_decision_v1"]
    projection = json.loads(delivery["projection"])
    # All surfaces use the same standing projection, including the cockpit card.
    for view in [primary, companion]:
        for role in ["trigger", "invalidation"]:
            assert view[role]["condition"] == record[role]["condition"]
            assert view[role]["watchlist_condition"] == record[role]["watchlist_condition"]
        assert view["is_actionable"] is False
    card = projection["decision_card_v1"]["AAA"]
    assert card["entry_trigger"]["condition"] == record["trigger"]["condition"]
    assert card["invalidation"]["condition"] == record["invalidation"]["condition"]
    assert card["entry_trigger"]["watchlist_condition"] == record["trigger"]["watchlist_condition"]
    assert card["authority_boundary"]["is_actionable"] is False


def _card(ticker, action="WAIT"):
    return {
        "ticker": ticker,
        "status": "AVAILABLE",
        "current_decision_state": {
            "entry_action": action,
            "is_actionable": False,
            "entry_action_is_research_label_not_execution_instruction": True,
        },
        "market_flow_positioning": {"status": "UNAVAILABLE", "traded_value": 0.0},
        "valuation_context": {"strict_valuation_status": "UNAVAILABLE"},
    }


def _scoped_operation(missing_owner_focus=()):
    missing = set(missing_owner_focus)
    cards = {ticker: _card(ticker, "BUY_ON_CONFIRMATION") for ticker in OWNER_FOCUS_TICKERS if ticker not in missing}
    cards["QNS"] = _card("QNS", "ACCUMULATE_IN_BASE")
    cards["AAA"] = _card("AAA", "EARLY_ENTRY")
    product = {
        "artifact_identity": "product:1",
        "authority_boundary": {"is_actionable": False, "probability": "UNKNOWN_UNCALIBRATED", "recommendation": "NOT_EMITTED"},
        "market_brief": {"coverage": {"technical": 0}},
        "macro_context": {"status": "UNAVAILABLE"},
        "research_cohorts": {"EARLY_REVERSAL": {"count": 1, "tickers": ["AAA"], "ordering": "TICKER_ASCENDING_NOT_RANKING"}},
        "high_priority_full_universe_review_set": {"count": 1, "tickers": ["AAA"], "meaning": "Candidates for human research, not portfolio/watchlist inclusion."},
        "watchlist": {"cards_available": 11, "tickers": list(WATCHLIST), "role": "BROADER_WATCHLIST_NOT_PORTFOLIO_HOLDINGS", "is_portfolio_holdings": False},
        "owner_focus": {"tickers": list(OWNER_FOCUS_TICKERS), "cards_available": 10 - len(missing), "missing": list(missing), "role": "OWNER_FOCUS_REVIEW_SCOPE", "is_portfolio_holdings": False, "is_actionable": False},
        "aggregate_validation": {"entry_relevant_90_count": 1},
        "detailed_research_cards": cards,
        "risk_data_gap_panel": {"technical_unavailable": 0},
        "what_to_verify_next": ["verify"],
        "source_artifact_identities": {"descriptive": "descriptive:1"},
    }
    if missing:
        for ticker in missing:
            product["detailed_research_cards"][ticker] = {
                "ticker": ticker,
                "status": ABSENT_OWNER_FOCUS_STATUS,
                "current_decision_state": {"entry_action": None, "is_actionable": False, "entry_action_is_research_label_not_execution_instruction": True},
                "is_actionable": False,
            }
    manifest = {
        "market_session": "2026-08-26",
        "operation_identity": "operation:1",
        "producer_head": "producer",
        "consumer_head": "consumer",
        "input_artifacts": {"descriptive": {"artifact_identity": "descriptive:1", "session": "2026-08-26"}},
        "outputs": {"daily_product": "product:1"},
        "warnings": ["warning"],
        "session_coherence": {"session": "2026-08-26"},
        "coverage_summary": {},
    }
    return {"product": product, "manifest": manifest, "peer": {"records": {}}, "scenario": {"records": {}}, "strategy": {"records": {}}, "portfolio_risk": None}


def _scoped_inputs():
    universe = ["AAA", "AAM", "HPG", "PAN", "QNS", "SSI", "ZZZ"]
    return {
        "descriptive": {"records": {ticker: {} for ticker in universe}},
        "tactical": {"records": {ticker: {"entry_state": "WAIT", "entry_action": "WAIT"} for ticker in universe}},
        "fundamental": {"records": {}},
        "valuation": {"records": {}},
        "market_flow_positioning": {"records": {}},
        "corporate_intelligence": {"records": {}},
    }


def test_full_universe_ndjson_is_alphabetical_lookup_only_not_primary():
    delivery = build_delivery(_scoped_operation(), _scoped_inputs())
    rows = [json.loads(line) for line in delivery["full_universe"].splitlines() if line]
    assert [row["ticker"] for row in rows] == ["AAA", "AAM", "HPG", "PAN", "QNS", "SSI", "ZZZ"]
    assert all(row["companion_role"] == FULL_UNIVERSE_COMPANION_ROLE for row in rows)
    assert all(row["not_primary_human_review_input"] is True for row in rows)
    assert all(row["no_alphabetical_sampling"] is True for row in rows)
    manifest = json.loads(delivery["manifest"])
    ndjson = manifest["files"]["ai_research_full_universe.ndjson"]
    assert ndjson["role"] == FULL_UNIVERSE_COMPANION_ROLE
    assert ndjson["not_primary_human_review_input"] is True
    assert ndjson["ordering"] == "TICKER_ASCENDING_DETERMINISTIC_LOOKUP_NOT_SAMPLING"
    assert manifest["recommended_ai_inputs"]["arbitrary_ticker_lookup"] == "ai_research_full_universe.ndjson"
    assert hashlib.sha256(delivery["full_universe"]).hexdigest() == ndjson["sha256"]


def test_primary_human_review_artifact_is_session_bundle():
    delivery = build_delivery(_scoped_operation(), _scoped_inputs())
    primary = json.loads(delivery["primary"])
    manifest = json.loads(delivery["manifest"])
    brief = delivery["brief"].decode("utf-8")
    assert primary["artifact_role"] == "PRIMARY_NORMAL_HUMAN_REVIEW_INPUT"
    assert manifest["primary_bundle_filename"] == PRIMARY_HUMAN_REVIEW_FILENAME
    assert manifest["recommended_ai_inputs"]["normal_human_review"] == PRIMARY_HUMAN_REVIEW_FILENAME
    assert "UPLOAD THIS" in brief and PRIMARY_HUMAN_REVIEW_FILENAME in brief
    assert "DO NOT USE AS PRIMARY" in brief and "ai_research_full_universe.ndjson" in brief


def test_analysis_scope_lists_all_owner_focus_tickers_and_preserves_watchlist():
    primary = json.loads(build_delivery(_scoped_operation(), _scoped_inputs())["primary"])
    scope = primary["analysis_scope"]
    assert scope["owner_focus_tickers"] == list(owner_focus_tickers())
    assert scope["owner_focus_tickers"] == ["SSI", "HPG", "PAN", "EVF", "VNM", "FPT", "PVD", "NVL", "POW", "PNJ"]
    assert scope["mandatory_owner_focus_coverage_count"] == 10
    assert scope["broader_watchlist"] == list(broader_watchlist())
    assert "QNS" in scope["broader_watchlist"]
    assert "QNS" not in scope["owner_focus_tickers"]
    assert scope["is_portfolio_holdings"] is False
    assert scope["grants_investment_authority"] is False
    assert scope["review_order"] == "OWNER_FOCUS_REVIEW_REQUIRED_BEFORE_MARKET_DISCOVERY"
    assert scope["no_alphabetical_sampling"] is True
    assert scope["full_universe_companion_role"] == FULL_UNIVERSE_COMPANION_ROLE
    assert "AAA" in primary["ticker_research_contexts"]
    assert all(ticker in primary["ticker_research_contexts"] for ticker in OWNER_FOCUS_TICKERS)


def test_owner_focus_is_not_portfolio_holdings():
    primary = json.loads(build_delivery(_scoped_operation(), _scoped_inputs())["primary"])
    assert primary["authority_boundary"]["owner_focus_is_not_portfolio_holdings"] is True
    assert primary["research_cohorts"]["watchlist"]["is_portfolio_holdings"] is False
    assert primary["research_cohorts"]["owner_focus"]["is_portfolio_holdings"] is False
    assert primary["portfolio_risk"]["status"] == "NO_EXPLICIT_PORTFOLIO_SUPPLIED"


def test_primary_bundle_carries_owner_focus_cards_and_explicit_absence():
    present = json.loads(build_delivery(_scoped_operation(), _scoped_inputs())["primary"])
    assert [row["ticker"] for row in present["owner_focus_research_contexts"]] == list(OWNER_FOCUS_TICKERS)
    assert all(row["status"] == "AVAILABLE" for row in present["owner_focus_research_contexts"])
    assert present["analysis_scope"]["coverage"]["owner_focus_missing"] == []
    assert present["analysis_scope"]["coverage"]["owner_focus_context_count"] == 10
    absent = json.loads(build_delivery(_scoped_operation(missing_owner_focus=("HPG",)), _scoped_inputs())["primary"])
    missing = [row for row in absent["owner_focus_research_contexts"] if row["ticker"] == "HPG"]
    assert missing and missing[0]["status"] == ABSENT_OWNER_FOCUS_STATUS
    assert "HPG" in absent["analysis_scope"]["coverage"]["owner_focus_missing"]
    assert "HPG" in absent["ticker_research_contexts"]
    assert absent["ticker_research_contexts"]["HPG"]["status"] == ABSENT_OWNER_FOCUS_STATUS


def test_no_alphabetical_sampling_and_entry_action_are_tactical_labels_not_recommendations():
    delivery = build_delivery(_scoped_operation(), _scoped_inputs())
    primary = json.loads(delivery["primary"])
    brief = delivery["brief"].decode("utf-8")
    manifest = json.loads(delivery["manifest"])
    assert primary["no_alphabetical_sampling"] is True
    assert primary["analysis_scope"]["no_alphabetical_sampling"] is True
    assert primary["entry_action_is_research_label_not_execution_instruction"] is True
    assert primary["is_actionable"] is False
    assert primary["authority_boundary"]["entry_action_is_research_label_not_execution_instruction"] is True
    assert primary["authority_boundary"]["recommendation"] == "NOT_EMITTED"
    assert manifest["entry_action_is_research_label_not_execution_instruction"] is True
    assert "tactical research-state labels, not recommendations" in brief
    assert "No alphabetical sampling" in brief
    assert "BUY_ON_CONFIRMATION" in brief
    blob = json.dumps(primary)
    assert "target_price" not in blob
    assert primary["authority_boundary"].get("recommendation") != "BUY"


# ---------------------------------------------------------------- M1_LIVE_ACCEPTANCE_CORRECTIVE_V1
# The retained 2026-09-24 delivery projected research_action_posture but dropped evidence_currency
# and position_context from every Integrated Decision overlay (103 scoped + 1,683 full-universe
# rows), and never attached the overlay to the owner-focus contexts.

M1_IID_ID = "integrated_investment_decision_product/v1:m1"
_CURRENCIES = ("CURRENT_SESSION", "LAST_TRADE_AS_OF:2026-08-25", "NO_CURRENT_EVIDENCE")
_POSTURES = ("WAIT_FOR_CONFIRMATION", "AVOID", "INSUFFICIENT_CURRENT_RESEARCH")


def _m1_iid(tickers, *, session="2026-08-26"):
    records = {}
    for index, ticker in enumerate(sorted(tickers)):
        records[ticker] = {
            "ticker": ticker, "as_of_session": session, "decision_identity": f"decision:{ticker}:{index:04d}",
            "research_action_posture": _POSTURES[index % 3], "evidence_currency": _CURRENCIES[index % 3],
            "evidence_currency_gate": {"applied": index % 3 == 2, "rule": "NO_CURRENT_EVIDENCE_NEVER_WAIT_FOR_CONFIRMATION"},
            "evidence_currency_lineage": {"method": "same_session_technical_coverage_disposition/v1"},
            "position_context": {"position_state": "UNKNOWN_POSITION_NOT_SUPPLIED", "status": "NOT_SUPPLIED"},
            "opportunity_priority": {"status": "AVAILABLE", "research_priority_tier": "MONITOR"},
            "tactical_phase": "BASE", "trigger": None, "invalidation": None,
        }
    return {"contract_version": "integrated_investment_decision_product/v1", "session": session,
            "artifact_identity": M1_IID_ID, "coverage": {"universe_denominator": len(records)}, "records": records}


def _m1_delivery(*, missing_owner_focus=()):
    inputs = _scoped_inputs()
    universe = set(inputs["descriptive"]["records"])
    iid = _m1_iid(universe | set(OWNER_FOCUS_TICKERS))
    inputs["integrated_investment_decision_product"] = iid
    return iid, build_delivery(_scoped_operation(missing_owner_focus=missing_owner_focus), inputs)


def _assert_exact_projection(delivered, record):
    assert delivered["ticker"] == record["ticker"]
    assert delivered["research_action_posture"] == record["research_action_posture"]
    assert delivered["evidence_currency"] == record["evidence_currency"]
    assert delivered["position_context"] == record["position_context"]
    assert delivered["evidence_currency_gate"] == record["evidence_currency_gate"]
    assert delivered["evidence_currency_lineage"] == record["evidence_currency_lineage"]
    assert delivered["opportunity_priority"] == record["opportunity_priority"]
    assert delivered["decision_identity"] == record["decision_identity"]
    assert delivered["as_of_session"] == record["as_of_session"]
    assert delivered["integrated_investment_decision_product_identity"] == M1_IID_ID


def test_full_universe_companion_is_a_one_to_one_projection_of_the_integrated_decision():
    iid, delivery = _m1_delivery()
    rows = [json.loads(line) for line in delivery["full_universe"].splitlines() if line]
    assert [row["ticker"] for row in rows] == sorted(_scoped_inputs()["descriptive"]["records"])
    for row in rows:
        _assert_exact_projection(row["integrated_decision_v1"], iid["records"][row["ticker"]])
    assert sum(1 for row in rows if "evidence_currency" not in row["integrated_decision_v1"]) == 0
    assert sum(1 for row in rows if "position_context" not in row["integrated_decision_v1"]) == 0
    assert {(row["ticker"], row["integrated_decision_v1"]["research_action_posture"], row["integrated_decision_v1"]["evidence_currency"])
            for row in rows} == {(t, iid["records"][t]["research_action_posture"], iid["records"][t]["evidence_currency"])
                                 for t in _scoped_inputs()["descriptive"]["records"]}


def test_scoped_and_owner_focus_overlays_carry_the_exact_integrated_decision_row():
    iid, delivery = _m1_delivery(missing_owner_focus=("HPG",))
    primary = json.loads(delivery["primary"])
    for ticker, context in primary["ticker_research_contexts"].items():
        _assert_exact_projection(context["integrated_decision_v1"], iid["records"][ticker])
    owner_rows = primary["owner_focus_research_contexts"]
    assert [row["ticker"] for row in owner_rows] == list(OWNER_FOCUS_TICKERS)
    for row in owner_rows:
        _assert_exact_projection(row["integrated_decision_v1"], iid["records"][row["ticker"]])
    # An owner-focus name without a Product V2 card still gets its canonical posture; the card's own
    # explicit absence is preserved alongside it.
    hpg = next(row for row in owner_rows if row["ticker"] == "HPG")
    assert hpg["status"] == ABSENT_OWNER_FOCUS_STATUS
    assert hpg["integrated_decision_v1"]["research_action_posture"] == iid["records"]["HPG"]["research_action_posture"]


def test_integrated_projection_never_recomputes_or_fabricates_decision_fields():
    operation = _operation()
    for card in operation["product"]["detailed_research_cards"].values():
        card["research_stance"] = "ACCUMULATE"  # a contradicting legacy stance must play no role
    integrated = _integrated_delivery_fixture()
    record = integrated["records"]["AAA"]
    del record["position_context"], record["evidence_currency_lineage"]
    inputs = {"descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {"entry_action": "BUY_ON_CONFIRMATION"}}},
              "integrated_investment_decision_product": integrated}
    delivery = build_delivery(operation, inputs)
    for row in (json.loads(delivery["primary"])["ticker_research_contexts"]["AAA"]["integrated_decision_v1"],
                json.loads(delivery["full_universe"])["integrated_decision_v1"]):
        assert row["research_action_posture"] == "INITIATE_ON_BREAKOUT"
        assert row["evidence_currency"] == "CURRENT_SESSION"
        # Unknown stays unknown: an absent source field is delivered as null, never inferred.
        assert row["position_context"] is None
        assert row["evidence_currency_lineage"] is None
    source = open(__import__("importlib").import_module("stocklookup_core.decision.ai_research_session_delivery").__file__, encoding="utf-8").read()
    assert "research_stance" not in source


def test_delivery_and_cockpit_never_pair_a_peer_verdict_with_a_peer_valuation_gap():
    operation = _operation()
    operation["product"]["detailed_research_cards"]["AAA"].update({
        "valuation_context": {"strict_valuation_status": "UNAVAILABLE", "peer_valuation_status": "VALUATION_PEER_CONTEXT_UNAVAILABLE"},
        "peer_context": {"limitations": ["VALUATION_PEER_CONTEXT_UNAVAILABLE"], "expectations_context": {"counter_evidence": ["VALUATION_PEER_CONTEXT_UNAVAILABLE"]}},
        "thesis_counter_thesis": {"thesis": [], "questions_to_verify": [], "counter_thesis": [
            {"type": "DATA_GAP", "claim": "VALUATION_PEER_CONTEXT_UNAVAILABLE", "evidence_field": "peer_relative.data_gaps", "authority": "BLOCKED_OR_UNAVAILABLE"}]},
    })
    operation["product"]["risk_data_gap_panel"]["valuation_peer_context_unavailable"] = 1
    integrated = _integrated_delivery_fixture()
    integrated["records"]["AAA"]["valuation_context_summary"]["peer_relative_state"] = "CHEAP_VS_PEERS"
    inputs = {
        "descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {}}},
        "fundamental": {"records": {}}, "valuation": {"records": {}},
        "market_flow_positioning": {"records": {}}, "corporate_intelligence": {"records": {}},
        "integrated_investment_decision_product": integrated,
        "daily_integrated_decision_brief": _daily_brief_fixture(integrated),
    }
    delivered = build_delivery(operation, inputs)
    primary, projection = json.loads(delivered["primary"]), json.loads(delivered["projection"])
    for card in (primary["ticker_research_contexts"]["AAA"], projection["ticker_cards"]["AAA"]):
        assert card["valuation_context"]["peer_valuation_status"] == "PEER_RELATIVE_RESEARCH_IN_INTEGRATED_DECISION"
        assert card["valuation_context"]["peer_valuation_reconciliation"]["integrated_peer_relative_state"] == "CHEAP_VS_PEERS"
        assert "VALUATION_PEER_CONTEXT_UNAVAILABLE" not in json.dumps({key: card[key] for key in ("peer_context", "thesis_counter_thesis")})
        assert card["valuation_context"]["strict_valuation_status"] == "UNAVAILABLE"
    assert projection["risk_data_gaps"]["valuation_peer_context_unavailable"] == 0
    assert projection["decision_card_v1"]["AAA"]["valuation"]["context"]["peer_relative_state"] == "CHEAP_VS_PEERS"
    # The Product V2 artifact itself is never rewritten by delivery.
    assert operation["product"]["detailed_research_cards"]["AAA"]["valuation_context"]["peer_valuation_status"] == "VALUATION_PEER_CONTEXT_UNAVAILABLE"


def test_cockpit_carries_brief_market_context_verbatim_only_when_the_brief_has_it():
    import stocklookup_core.decision.ai_research_session_delivery as delivery
    integrated = _integrated_delivery_fixture()
    inputs = {"descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {}}},
              "fundamental": {"records": {}}, "valuation": {"records": {}},
              "integrated_investment_decision_product": integrated}
    plain = _daily_brief_fixture(integrated)
    without = json.loads(delivery.build_delivery(_operation(), {**inputs, "daily_integrated_decision_brief": plain})["projection"])
    assert "brief_market_context_v1" not in without                     # older Brief -> unchanged projection
    change = {"status": "AVAILABLE", "participation_character": "NARROWING", "changes": {"advance_ratio_pp": -12.67}}
    gated = [{"ticker": "MCP", "security_setup": "FIRED_BREAKOUT_TRIGGER_QUALIFIED_AT_SECURITY_LEVEL",
              "market_environment": "ADVERSE_MARKET_REGIME_HOLDS_FRESH_ENTRY", "market_regime": "DETERIORATING_BREADTH"}]
    rich = {**plain, "what_changed_today": {**plain["what_changed_today"], "market_participation_change": change},
            "opportunity_sets": {"market_gated_entries": gated, "set_counts": {"MARKET_GATED_ENTRY": 1}}}
    projection = json.loads(delivery.build_delivery(_operation(), {**inputs, "daily_integrated_decision_brief": rich})["projection"])
    block = projection["brief_market_context_v1"]
    assert block["contract_version"] == "brief_market_context/v1"
    assert block["daily_integrated_decision_brief_identity"] == rich["artifact_identity"]
    assert block["market_participation_change"] == change and block["market_gated_entries"] == gated
    assert block["market_gated_count"] == 1 and block["authority_boundary"]["is_actionable"] is False
    assert projection["projection_identity"] != without["projection_identity"]
    only_change = {**plain, "what_changed_today": {"market_participation_change": change}}
    assert "market_gated_entries" not in delivery.brief_market_context(only_change)
    assert delivery.brief_market_context(None) is None


def test_discovery_projection_flags_ssi_structural_veto_without_mutating_membership():
    from stocklookup_core.decision.ai_research_session_delivery import _discovery_cohorts_with_veto, _analysis_scope
    cohorts = {"EARLY_REVERSAL": {"count": 1, "tickers": ["SSI"]}}
    integrated = {"records": {"SSI": {"tactical_phase": "BREAKDOWN", "decision_identity": "decision:ssi",
                                      "counter_thesis": ["BEARISH_BOS_TRIGGER_FIRED"]}}}
    projected = _discovery_cohorts_with_veto(cohorts, integrated)
    scope = _analysis_scope({"research_cohorts": projected}, full_universe_record_count=1)
    row = scope["deterministic_discovery_cohorts"]["EARLY_REVERSAL"]
    assert row["tickers"] == ["SSI"]
    assert row["structural_contradictions"]["SSI"]["coherent_constructive_setup"] is False
    assert row["structural_contradictions"]["SSI"]["reason"] == "INTEGRATED_STRUCTURAL_VETO"
    assert "structural_contradictions" not in cohorts["EARLY_REVERSAL"]
    assert _discovery_cohorts_with_veto(cohorts, None)["EARLY_REVERSAL"]["contradiction_check_status"] == "INTEGRATED_LAYER_UNAVAILABLE"


def test_composite_balance_sheet_direction_carries_lag_beside_state():
    from stocklookup_core.decision.ai_research_session_delivery import financial_research_composite
    record = {"financial_composite_context": {"financial_composite_state": "FUNDAMENTALS_IMPROVING",
        "evidence_basis": {"scope": "BALANCE_SHEET_ONLY", "observations": [{"completed_quarter_lag": 3}],
                           "missing_income_components": ["QUALIFIED_COMPARABLE_REVENUE_AND_EARNINGS"]}}}
    projected = financial_research_composite(record, truthfulness_labels=True)
    assert projected["financial_composite_state"] == "FUNDAMENTALS_IMPROVING"
    assert projected["evidence_basis_label"] == "BALANCE_SHEET_DIRECTION_ONLY"
    assert projected["completed_quarter_lags"] == [3]
    assert projected["missing_income_components"] == ["QUALIFIED_COMPARABLE_REVENUE_AND_EARNINGS"]


def test_delivery_preserves_pe_window_and_inconsistency():
    from stocklookup_core.decision.ai_research_session_delivery import _valuation_methods_for_delivery
    record = {"valuation_methods": {"P/E_TTM": {"method_id": "P/E_TTM", "value": 6.827,
        "period_end": "2026-06-30", "earnings_window": {"end": "2026-06-30"},
        "valuation_consistency": {"status": "INCONSISTENT", "coherent_pair": False},
        "basis_alternatives": [{"period_end": "2026-09-30", "tier": "PROVIDER_RESEARCH"}]}}}
    pe = _valuation_methods_for_delivery(record, source_session="2026-12-02")["P/E_TTM"]
    assert pe["period_end"] == "2026-06-30"
    assert pe["valuation_consistency"]["coherent_pair"] is False
    assert pe["basis_alternatives"][0]["period_end"] == "2026-09-30"


def test_algolab_only_pe_is_absent_from_primary_and_companion():
    from stocklookup_core.financial.algolab_owner_snapshot import GRANT
    from stocklookup_core.valuation.current_valuation_denominator_integrity import PE_TTM_CONTEXT_MEMBER, PE_TTM_CONTEXT_CONTRACT
    operation = _operation()
    integrated = _integrated_delivery_fixture()
    value = 987654.321
    method = {"method_id": "P/E_TTM", "status": "RESEARCH_USABLE", "tier": "PROVIDER_RESEARCH",
              "provider": "AlgolabOwner", "rights_grant_ids": [GRANT], "value": value}
    record = integrated["records"]["AAA"]
    record["valuation_methods"] = {"P/E_TTM": method}
    record["valuation_context_summary"] = {"pe_multiple": value, "status": "AVAILABLE",
                                           "pe_basis": method}
    operation[PE_TTM_CONTEXT_MEMBER] = {"source_evaluated_valuation_identity": "fixture", "records": {"AAA": {
        "contract_version": PE_TTM_CONTEXT_CONTRACT, "status": "AVAILABLE",
        "methods": {"D3_ALGOLAB_OWNER": method}, "comparisons": []}}}
    inputs = {"descriptive": {"records": {"AAA": {}}},
              "integrated_investment_decision_product": integrated,
              "daily_integrated_decision_brief": _daily_brief_fixture(integrated)}
    result = build_delivery(operation, inputs)
    for key in ("primary", "full_universe"):
        assert str(value).encode() not in result[key]
        assert b"AlgolabOwner" not in result[key]
    assert b"D3_ALGOLAB_OWNER" not in result["primary"]


def test_algolab_comparison_outside_primary_cards_is_withheld(monkeypatch):
    from stocklookup_core.decision import ai_research_session_delivery as delivery
    from stocklookup_core.research import evidence_aware_candidate_comparison as comparison
    operation = _operation()
    integrated = _integrated_delivery_fixture()
    value = 987654.321
    other = deepcopy(integrated["records"]["AAA"])
    other.update(ticker="BBB", valuation_methods={"P/E_TTM": {
        "provider": "AlgolabOwner", "value": value}})
    integrated["records"]["BBB"] = other
    # The compact comparison intentionally has no provider marker.
    monkeypatch.setattr(comparison, "build_integrated_comparison", lambda *args, **kwargs: {"left": value})
    monkeypatch.setattr(delivery, "project_opportunity_comparison_for_ai_delivery", lambda result: result)
    primary = json.loads(build_delivery(operation, {"descriptive": {"records": {"AAA": {}, "BBB": {}}},
        "integrated_investment_decision_product": integrated},
        opportunity_comparison_request={"tickers": ["AAA", "BBB"], "research_session": integrated["session"]})["primary"])
    assert primary["selected_opportunity_comparison"] == {"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"}
    assert str(value) not in json.dumps(primary)


def test_companion_readonly_projection_is_byte_identical_and_preserves_inputs():
    import random
    from stocklookup_core.decision import ai_research_session_delivery as delivery
    from stocklookup_core.valuation import provider_research_valuation as prv

    rng = random.Random(20261228)
    markers = list(prv._ALGOLAB_MARKERS)
    for idx in range(30):
        operation = _operation()
        session = rng.choice(["2026-10-12", "2026-10-15", "2026-12-25"])
        operation["manifest"]["market_session"] = session
        integrated = _integrated_delivery_fixture(session=session)
        rec = integrated["records"]["AAA"]
        if idx % 3 == 0:
            rec["valuation_methods"]["P/E"]["provider"] = rng.choice(markers)
        if idx % 5 == 0:
            rec["financial_composite_context"]["evidence_basis"] = {
                "scope": "BALANCE_SHEET_ONLY", "observations": [{"completed_quarter_lag": rng.randint(0, 4)}],
                "missing_income_components": ["REV"],
            }
        inputs = {"descriptive": {"records": {"AAA": {}}}, "tactical": {"records": {"AAA": {"entry_state": "WAIT"}}},
                  "fundamental": {"records": {"AAA": {"official_field_context": [{"canonical_metric": "other", "idx": idx}]}}},
                  "valuation": {"records": {"AAA": {"status": "UNAVAILABLE"}}},
                  "integrated_investment_decision_product": integrated,
                  "daily_integrated_decision_brief": _daily_brief_fixture(integrated, session=session)}
        snapshot = deepcopy((operation, inputs))
        overlay = {"records": delivery._DeliveryRecordProjections(integrated, session)}
        copied = delivery._compact_context("AAA", operation, inputs, None, overlay, _copy=True)
        readonly = delivery._compact_context("AAA", operation, inputs, None, overlay, _copy=False)
        assert delivery._canon(readonly) == delivery._canon(copied)
        assert (operation, inputs) == snapshot
        plain = delivery.build_delivery(operation, inputs, full_universe_subtree_codec=False)
        assert (operation, inputs) == snapshot
        row_obj = json.loads(plain["full_universe"])
        expected = prv.redact_algolab_handoff(copied) if prv.contains_algolab(copied) else copied
        assert delivery._canon(row_obj) == delivery._canon(expected)


def test_focus_milestones_and_reuse(monkeypatch):
    from stocklookup_core.decision import ai_research_session_delivery as delivery

    monkeypatch.setattr(delivery, "owner_focus_tickers", lambda: ["AAA", "BBB"])
    session = "2026-12-30"
    operation = _operation()
    operation["manifest"]["market_session"] = session
    records = {ticker: {"events": [
        {"ex_date": "2026-02-30", "record_date": "2026-12-29"},
        {"record_date": "2026-12-21", "payment_date": "2027-01-06"},
    ]} for ticker in ("AAA", "BBB")}
    inputs = {"descriptive": {"records": {"AAA": {"status": "SUSPENDED"}}},
              "corporate_intelligence": {"session": session, "records": records},
              "event_calendar_evidence": {"artifact_identity": "calendar:1", "segments": []}}
    with delivery.delivery_reuse_scope() as scope:
        build_delivery(operation, inputs, retain_delivery_companions=False)
        final = build_delivery(operation, inputs)
        assert (scope.stores, scope.hits) == (1, 1)
    assert final["primary"] == build_delivery(operation, inputs)["primary"]
    bundle = json.loads(final["primary"])
    details = bundle["ticker_research_contexts"]["AAA"]["event_details"]
    assert all(card["event_details"] == details for card in bundle["owner_focus_research_contexts"])
    assert [event["date_kind"] for event in details] == ["record_date", "payment_date"]


def test_preseal_and_final_share_one_calendar(monkeypatch, tmp_path):
    from stocklookup_core.decision import company_events, daily_research_session_operations as ops

    session = "2026-12-30"
    operation = _operation()
    operation["manifest"]["market_session"] = session
    operation["inputs"] = {"descriptive": {"records": {"AAA": {"status": "SUSPENDED"}}}}
    monkeypatch.setattr(ops, "load_registry", lambda *args: {})
    monkeypatch.setattr(ops, "resolve_inputs", lambda *args: ({}, None))
    monkeypatch.setattr(ops, "build_operation", lambda *args, **kwargs: operation)
    calls = []
    def calendar(root, session, static_path=None):
        calls.append(session)
        return {"artifact_identity": "calendar:1", "segments": []}

    monkeypatch.setattr(company_events, "calendar_for_session", calendar)
    def draft(op):
        assert op["inputs"]["event_calendar_evidence"]["artifact_identity"] == "calendar:1"
        assert "event_calendar_evidence" not in op["manifest"]["input_artifacts"]     # would break the next session's lineage check
        assert calls == [session]
        raise StopIteration

    with pytest.raises(StopIteration):
        ops.run_session_operation(tmp_path, session=session, producer_head="p", consumer_head="c",
                                  output_root=tmp_path, daily_integrated_decision_brief_builder=draft)


def test_split_root_session_operation_and_materialize_read_retained_calendar_and_checkout_static(monkeypatch, tmp_path):
    import hashlib
    from pathlib import Path
    from stocklookup_core.decision import daily_research_session_operations as ops
    from stocklookup_core.evidence import prospective_market_snapshot_contract as market
    from stocklookup_core.evidence.evidence_roots import OPERATION_OUTPUT_ROOT_ENV, RETAINED_EVIDENCE_ROOT_ENV
    from tools.register_working_dates_receipt import register

    static_src = Path(__file__).resolve().parents[1] / "config" / "governed_trading_session_calendar_v1.json"
    producer = tmp_path / "producer"
    retained = tmp_path / "retained"
    (producer / "config").mkdir(parents=True)
    (producer / "config" / static_src.name).write_bytes(static_src.read_bytes())
    retained.mkdir()
    raw = market.canonical({"workingDates": ["2026-12-29", "2026-12-30"]})
    src = tmp_path / "working-dates.json"
    src.write_bytes(raw)
    register(
        src, source_sha256=hashlib.sha256(raw).hexdigest(),
        retrieved_at="2026-12-29T09:00:00+07:00",
        documentation_sha256="a" * 64, documentation_known_at="2026-10-02T03:40:02+00:00",
        destination_root=retained,
    )
    monkeypatch.setenv(RETAINED_EVIDENCE_ROOT_ENV, str(retained))
    monkeypatch.setenv(OPERATION_OUTPUT_ROOT_ENV, str(retained))

    # 1. run_session_operation called with checkout `producer` and split `output_root` under `retained`
    op = _operation()
    op["manifest"]["market_session"] = "2026-12-30"
    op["inputs"] = {"descriptive": {"records": {"AAA": {"status": "ACTIVE"}}}}
    monkeypatch.setattr(ops, "load_registry", lambda *args: {})
    monkeypatch.setattr(ops, "resolve_inputs", lambda *args: ({}, None))
    monkeypatch.setattr(ops, "build_operation", lambda *args, **kwargs: op)
    captured = {}

    def capture_draft(built):
        captured["calendar"] = built["inputs"]["event_calendar_evidence"]
        raise StopIteration

    with pytest.raises(StopIteration):
        ops.run_session_operation(
            producer, session="2026-12-30", producer_head="p", consumer_head="c",
            output_root=retained / "operations-review" / "daily-research-session-operations-v1",
            daily_integrated_decision_brief_builder=capture_draft,
        )
    assert "2026-12-30" in captured["calendar"]["sessions"]
    assert "2026-09-03" in captured["calendar"]["sessions"]

    # 2. materialize called with split `evidence_root=retained` still gets checkout's static calendar
    seen_materialize = {}
    def fake_build_delivery(operation, delivery_inputs, **kwargs):
        seen_materialize["calendar"] = delivery_inputs["event_calendar_evidence"]
        raise StopIteration

    monkeypatch.setattr(ops, "build_delivery", fake_build_delivery)
    monkeypatch.setattr(ops, "markdown", lambda *args, **kwargs: "# brief\n")
    op2 = {
        **op,
        "manifest": {**op["manifest"], "market_session": "2026-12-30"},
        "inputs": {"descriptive": {"records": {"AAA": {"status": "ACTIVE"}}}},
        "snapshot": {"session": "2026-12-30"},
        "corporate_snapshot": {"session": "2026-12-30"},
        "strategy_snapshot": {"session": "2026-12-30"},
    }
    with pytest.raises(StopIteration):
        ops.materialize(tmp_path / "out", op2, evidence_root=retained)
    assert "2026-09-03" in seen_materialize["calendar"]["sessions"]
    assert "2026-12-30" in seen_materialize["calendar"]["sessions"]


@pytest.fixture
def calendar_session_operation(monkeypatch, tmp_path):
    import hashlib
    from pathlib import Path
    from stocklookup_core.decision import daily_research_session_operations as ops
    from stocklookup_core.evidence import prospective_market_snapshot_contract as market
    from tools.register_working_dates_receipt import register

    session = "2026-12-30"
    static_src = Path(__file__).resolve().parents[1] / "config" / "governed_trading_session_calendar_v1.json"
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "config" / static_src.name).write_bytes(static_src.read_bytes())

    def add_receipt(days, retrieved_at):
        raw = market.canonical({"workingDates": days})
        src = tmp_path / f"wd-{hashlib.sha256(raw).hexdigest()[:8]}.json"
        src.write_bytes(raw)
        register(
            src, source_sha256=hashlib.sha256(raw).hexdigest(),
            retrieved_at=retrieved_at,
            documentation_sha256="a" * 64, documentation_known_at="2026-10-02T03:40:02+00:00",
            destination_root=tmp_path,
        )

    add_receipt(["2026-12-29", "2026-12-30"], "2026-12-29T09:00:00+07:00")

    def make_operation():
        op = _operation()
        op["product"].update({
            "session": session,
            "market_brief": {
                "breadth_state": "NEUTRAL",
                "momentum_state": "NEUTRAL",
                "coverage": {"same_session_technical_feature_available_count": 1, "current_active_equity_denominator": 1},
                "data_quality_limitations": ["none"],
            },
            "high_priority_full_universe_review_set": {"count": 0, "tickers": [], "outside_watchlist": []},
            "watchlist": {"cards_available": 0, "tickers": []},
            "risk_data_gap_panel": {"technical_unavailable": 0, "peer_context_unavailable": 0},
        })
        op["manifest"].update({
            "market_session": session,
            "input_artifacts": {"descriptive": {"artifact_identity": "descriptive:1", "session": session}},
            "outputs": {"daily_product": op["product"]["artifact_identity"]},
            "session_coherence": {"session": session},
        })
        op["inputs"] = {
            "descriptive": {"records": {"AAA": {"status": "ACTIVE"}}},
            "corporate_intelligence": {
                "session": session,
                "records": {"AAA": {"events": [{"event_id": "e1", "event_type": "AGM", "ex_date": "2026-12-29"}]}},
            },
        }
        op["snapshot"] = {"session": session}
        op["corporate_snapshot"] = {"session": session}
        op["strategy_snapshot"] = {"session": session}
        return op

    monkeypatch.setattr(ops, "load_registry", lambda *args: {})
    monkeypatch.setattr(ops, "resolve_inputs", lambda *args: ({}, None))
    monkeypatch.setattr(ops, "build_operation", lambda *args, **kwargs: make_operation())
    import types
    fake_builders = types.ModuleType("builders.build_ticker_context")
    fake_builders.current_daily_decision_research_contract = lambda payload, ticker: {"status": "ok"}
    fake_pkg = types.ModuleType("builders")
    fake_pkg.build_ticker_context = fake_builders
    monkeypatch.setitem(__import__("sys").modules, "builders", fake_pkg)
    monkeypatch.setitem(__import__("sys").modules, "builders.build_ticker_context", fake_builders)

    op_root = tmp_path / "operations-review" / "daily-research-session-operations-v1"

    def run(**kwargs):
        return ops.run_session_operation(
            tmp_path, session=session, producer_head="p", consumer_head="c", output_root=op_root, **kwargs)

    return run, add_receipt, op_root / session


def test_interrupted_seal_reuses_or_repairs_pending_calendar(calendar_session_operation, monkeypatch):
    from stocklookup_core.decision import daily_research_session_operations as ops

    run, add_receipt, session_dir = calendar_session_operation
    original_write = ops.write_immutable
    with monkeypatch.context() as patch:
        def interrupt(path, value):
            if path.name == "run_manifest.json":
                raise InterruptedError("before seal")
            original_write(path, value)

        patch.setattr(ops, "write_immutable", interrupt)
        with pytest.raises(InterruptedError, match="before seal"):
            run()
    [directory] = session_dir.iterdir()
    companion = directory / ops.EVENT_CALENDAR_COMPANION
    pending = companion.read_bytes()
    assert not (directory / "run_manifest.json").exists()

    # With stable receipts, malformed and foreign pending companions can be repaired.
    foreign = json.loads(pending)
    foreign["operation_identity"] = "daily_research_session_operation:foreign"
    companion.write_bytes(b"{")
    replace = ops.os.replace
    with monkeypatch.context() as patch:
        def interrupt_replace(source, target):
            if target == companion:
                from pathlib import Path

                assert Path(source).parent == companion.parent
                assert Path(source).read_bytes() == pending
                raise InterruptedError("before calendar replacement")
            return replace(source, target)

        patch.setattr(ops.os, "replace", interrupt_replace)
        with pytest.raises(InterruptedError, match="before calendar replacement"):
            run()
    assert companion.read_bytes() == b"{"
    assert not list(directory.glob(".event-calendar-*.tmp"))
    for damaged in (b"{", json.dumps(foreign).encode()):
        companion.write_bytes(damaged)
        with monkeypatch.context() as patch:
            patch.setattr(ops, "write_immutable", interrupt)
            with pytest.raises(InterruptedError, match="before seal"):
                run()
        assert companion.read_bytes() == pending

    # With changed receipts, reuse the original evidence and therefore the same delivery.
    add_receipt(["2026-12-28", "2026-12-30"], "2026-12-28T17:00:00+07:00")
    def observe_preseal(operation):
        assert operation["inputs"]["event_calendar_evidence"] == json.loads(pending)["calendar"]
        raise StopIteration

    with pytest.raises(StopIteration):
        run(daily_integrated_decision_brief_builder=observe_preseal)
    _, sealed_dir = run()
    assert sealed_dir == directory
    assert (directory / "run_manifest.json").is_file()
    assert companion.read_bytes() == pending


def test_sealed_calendar_requires_matching_digest_operation_session_and_cutoff(calendar_session_operation, tmp_path):
    import hashlib
    from stocklookup_core.decision import daily_research_session_operations as ops
    from stocklookup_core.decision.company_events import calendar_for_session

    run, _, session_dir = calendar_session_operation
    operation, directory = run()
    session = session_dir.name
    companion = directory / ops.EVENT_CALENDAR_COMPANION
    manifest_path = directory / "run_manifest.json"
    original = companion.read_bytes()
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    digest_key = "event_calendar_evidence_sha256"
    assert manifest.get("sealed_outputs", {}).get(digest_key) == hashlib.sha256(original).hexdigest()
    assert manifest == operation["manifest"]
    assert "event_calendar_evidence" not in manifest["input_artifacts"]
    assert digest_key not in (directory / "current_decision_cockpit_projection.json").read_text(encoding="utf-8")

    companion.write_bytes(original + b" ")
    with pytest.raises(ValueError, match="SEALED_EVENT_CALENDAR_COMPANION_INVALID"):
        run()
    assert companion.read_bytes() == original + b" "
    assert manifest_path.read_bytes() == manifest_bytes

    envelope = json.loads(original)
    foreign_calendar = calendar_for_session(tmp_path, "2026-12-29")
    for damaged in (
        {**envelope, "operation_identity": "daily_research_session_operation:foreign"},
        {**envelope, "market_session": "2026-12-29"},
        {**envelope, "knowledge_cutoff": "2026-12-29T23:59:59+07:00"},
        {**envelope, "calendar": foreign_calendar},
    ):
        raw = json.dumps(damaged).encode()
        companion.write_bytes(raw)
        manifest["sealed_outputs"][digest_key] = hashlib.sha256(raw).hexdigest()
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with pytest.raises(ValueError, match="SEALED_EVENT_CALENDAR_COMPANION_INVALID"):
            ops.read_sealed_event_calendar(directory, session)

    companion.unlink()
    with pytest.raises(ValueError, match="SEALED_EVENT_CALENDAR_COMPANION_INVALID"):
        run()
    assert not companion.exists()


def test_event_details_cutoff_rerun_after_new_calendar_and_next_session_acceptance(calendar_session_operation, tmp_path):
    from pathlib import Path
    import governed_previous_operation as gpo

    run, add_receipt, session_dir = calendar_session_operation
    session = session_dir.name
    op_old = _operation()
    op_old["manifest"]["market_session"] = "2026-12-29"
    inputs_old = {
        "descriptive": {"records": {"AAA": {"status": "ACTIVE"}}},
        "corporate_intelligence": {
            "session": "2026-12-29",
            "records": {"AAA": {"events": [{"event_id": "e1", "event_type": "AGM", "ex_date": "2026-12-28"}]}},
        },
        "event_calendar_evidence": {"segments": [{
            "start": "2026-12-28", "end": "2026-12-29", "sessions": ["2026-12-28", "2026-12-29"],
        }]},
    }
    base_old = build_delivery(op_old, {"descriptive": inputs_old["descriptive"],
                                       "corporate_intelligence": inputs_old["corporate_intelligence"]})
    with_events_old = build_delivery(op_old, inputs_old)
    assert with_events_old == base_old
    assert "event_details" not in json.loads(with_events_old["primary"])["ticker_research_contexts"]["AAA"]

    first_op, first_dir = run()
    first_bundle = (first_dir / "ai_research_session_bundle.json").read_bytes()
    assert json.loads(first_bundle)["ticker_research_contexts"]["AAA"]["event_details"][0]["age_in_sessions"] == 1
    assert "event_calendar_evidence" not in first_op["manifest"]["input_artifacts"]
    sealed_files = {path.name: (path.read_bytes(), path.stat().st_mtime_ns) for path in first_dir.iterdir()}

    # New calendar receipt arrives later (creating a revision disagreement on 2026-12-29)
    add_receipt(["2026-12-28", "2026-12-30"], "2026-12-28T17:00:00+07:00")
    second_op, second_dir = run()
    assert second_dir == first_dir
    assert second_op["manifest"]["operation_identity"] == first_op["manifest"]["operation_identity"]
    assert {path.name: (path.read_bytes(), path.stat().st_mtime_ns) for path in second_dir.iterdir()} == sealed_files

    # 3. Next session (2026-12-31) still accepts this sealed 2026-12-30 operation via governed_previous_operation
    run_dir = tmp_path / "operations-review" / "daily-producer-runs-v1" / session / "run1"
    run_dir.mkdir(parents=True)
    (run_dir / "run_manifest.json").write_text(json.dumps({
        "target_market_session": session,
        "run_identity": "daily_producer_run:run1",
        "daily_session_operation": {
            "identity": first_op["manifest"]["operation_identity"],
            "directory": str(first_dir.relative_to(tmp_path)).replace("\\", "/"),
        },
        "upstream_artifact_identities": first_op["manifest"]["input_artifacts"],
        "self_verification": {"status": "PASS"},
    }), encoding="utf-8")
    registry = {
        "completed_sessions": {
            session: {
                "status": "COMPLETED_RETAINED_EVIDENCE",
                "frozen_input_identities": {"descriptive": "descriptive:1"},
            },
            "2026-12-31": {
                "status": "COMPLETED_RETAINED_EVIDENCE",
                "frozen_input_identities": {"descriptive": "descriptive:2"},
            },
        },
    }
    prev = gpo.resolve_governed_previous_operation("2026-12-31", registry, tmp_path)
    assert prev["status"] == gpo.AVAILABLE
    assert Path(prev["operation_directory"]).resolve() == first_dir.resolve()

    # 4. Immutability check is NOT loosened: tampering with the sealed bundle still fails closed
    (first_dir / "ai_research_session_bundle.json").write_bytes(first_bundle + b" ")
    with pytest.raises(ValueError, match="IMMUTABLE_SESSION_OPERATION_DELIVERY_CONFLICT"):
        run()


def test_delivery_reuse_key_does_not_collide_on_unidentified_calendar():
    from stocklookup_core.decision import ai_research_session_delivery as delivery

    session = "2026-12-30"
    op = _operation()
    op["manifest"]["market_session"] = session
    base = {
        "descriptive": {"records": {"AAA": {"status": "ACTIVE"}}},
        "corporate_intelligence": {
            "session": session,
            "records": {"AAA": {"events": [{"event_id": "e1", "event_type": "AGM", "ex_date": "2026-12-29"}]}},
        },
    }
    first_inputs = {**base, "event_calendar_evidence": {"segments": []}}
    second_inputs = {**base, "event_calendar_evidence": {"segments": [{
        "start": "2026-12-29", "end": "2026-12-30", "sessions": ["2026-12-29", "2026-12-30"],
    }]}}
    with delivery.delivery_reuse_scope() as scope:
        delivery.build_delivery(op, first_inputs, retain_delivery_companions=False)
        second = delivery.build_delivery(op, second_inputs)
    assert scope.hits == 0
    assert json.loads(second["primary"])["ticker_research_contexts"]["AAA"]["event_details"][0]["age_in_sessions"] == 1


def test_interrupted_immutable_write_leaves_nothing_behind(tmp_path, monkeypatch):
    from stocklookup_core.decision import daily_research_session_operations as operations

    target = tmp_path / "op" / "run_manifest.json"

    def interrupted(*_args):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(operations.os, "replace", interrupted)
        with pytest.raises(KeyboardInterrupt):
            operations.write_immutable(target, {"a": 1})
    assert list(target.parent.iterdir()) == []
    operations.write_immutable(target, {"a": 1})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 1}


def test_every_identity_verifier_accepts_the_sealed_calendar_binding(calendar_session_operation):
    from stocklookup_core.decision import daily_research_session_operations as ops
    from stocklookup_core.evidence.prospective_decision_retention import _verified_origination_operation

    run, _, session_dir = calendar_session_operation
    _, directory = run()
    session = session_dir.name
    manifest = json.loads((directory / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["sealed_outputs"]
    decision = "integrated_investment_decision_product/v1:" + "a" * 64
    manifest["contract_version"] = ops.CONTRACT_VERSION
    manifest["generation_context"] = "DAILY_PRODUCER_RETAINED_COMPLETED_SESSION"
    manifest["outputs"]["integrated_investment_decision_product"] = decision
    identity = manifest["operation_identity"] = ops._identity(manifest)
    path = ("operations-review/daily-research-session-operations-v1/" + session + "/"
            + identity.split(":")[-1] + "/run_manifest.json")

    def verified(value):
        return _verified_origination_operation(session_dir, {"manifest": value, "path": path},
                                               identity=identity, session=session, decision=decision)

    assert verified(manifest)
    assert not verified({**manifest, "market_session": "2026-12-29"})
    assert not verified({**manifest, "unbound_field": True})


def test_seal_removes_staging_files_left_by_a_killed_attempt(calendar_session_operation, monkeypatch):
    from stocklookup_core.decision import daily_research_session_operations as ops

    run, _, session_dir = calendar_session_operation
    write = ops.write_immutable

    def interrupt(path, value):
        if path.name == "run_manifest.json":
            raise InterruptedError("before seal")
        write(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(ops, "write_immutable", interrupt)
        with pytest.raises(InterruptedError):
            run()
    [directory] = session_dir.iterdir()
    for name in (".immutable-dead.tmp", ".event-calendar-dead.tmp"):
        (directory / name).write_text("{", encoding="utf-8")
    _, sealed = run()
    assert sealed == directory and (sealed / "run_manifest.json").is_file()
    assert not list(sealed.glob(".*.tmp"))
