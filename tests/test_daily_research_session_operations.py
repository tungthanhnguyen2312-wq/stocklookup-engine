import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision.daily_research_session_operations import bind_integrated_decision_brief_before_sealing, build_operation, load_registry, materialize, resolve_inputs, validate_coherence


ROOT = Path(__file__).resolve().parents[1]


def _resolved():
    return resolve_inputs(ROOT, "2026-08-21", load_registry(ROOT))[0]


def test_explicit_registry_selects_recovered_956_artifact_and_not_stale_763_path():
    inputs = _resolved(); coherence = validate_coherence(inputs, "2026-08-21")
    assert inputs["descriptive"]["artifact_identity"].endswith("8660d4ece155e91895557a0f7b70a6a501ab5ebcee8978818199084a88a6c9b6")
    assert coherence["technical_coverage_semantics"]["same_session_technical_feature_available_count"] == 956
    stale = copy.deepcopy(inputs); stale["descriptive"]["market_breadth"]["same_session_technical_feature_available_count"] = 763
    with pytest.raises(ValueError, match="TECHNICAL_COVERAGE_TACTICAL_CLASSIFIED_MISMATCH"):
        validate_coherence(stale, "2026-08-21")


def test_semantic_note_is_session_parametric_and_never_embeds_historical_coverage_literals():
    expected = ("The numeric same-session technical coverage field above is authoritative for this "
                "completed session; superseded pre-recovery coverage is not used.")
    for session, coverage in (("2026-09-14", 17), ("2026-09-15", 855)):
        descriptive_identity, screening_identity = "descriptive:" + session, "screening:" + session
        inputs = {
            "descriptive": {"session": session, "artifact_identity": descriptive_identity, "records": {},
                            "market_breadth": {"same_session_technical_feature_available_count": coverage,
                                              "current_active_equity_denominator": 100,
                                              "observed_session_cohort": coverage},
                            "input_lineage": {"technical_history_recovery_artifact_identity": "recovery:" + session}},
            "screening": {"session": session, "artifact_identity": screening_identity,
                          "input_lineage": {"current_descriptive_artifact_identity": descriptive_identity}},
            "tactical": {"session": session, "source_artifacts": {"descriptive": descriptive_identity,
                         "screening": screening_identity}, "coverage": {"classified_count": coverage}},
            "triage": {"source_market_session": session}, "valuation": {"valuation_session": session},
            "corporate_intelligence": {"contract_version": "market_wide_current_corporate_intelligence/v1",
                                        "session": session, "source_artifact_identities": {"descriptive": descriptive_identity},
                                        "records": {}, "coverage": {}},
        }
        note = validate_coherence(inputs, session)["technical_coverage_semantics"]["semantic_note"]
        assert note == expected
        assert "956" not in note
        assert "763" not in note

    registry = load_registry(ROOT)
    retained = registry["completed_sessions"]["2026-09-15"]["completion_evidence"]["canonical_post_close_pipeline_evidence"]["session_coherence"]["technical_coverage_semantics"]
    assert retained["same_session_technical_feature_available_count"] == 855
    assert retained["semantic_note"] == expected


def test_operation_is_deterministic_and_preserves_current_contracts(tmp_path: Path):
    first = build_operation(_resolved(), "2026-08-21", producer_head="producer", consumer_head="consumer")
    second = build_operation(_resolved(), "2026-08-21", producer_head="producer", consumer_head="consumer")
    assert first["manifest"]["operation_identity"] == second["manifest"]["operation_identity"]
    assert first["product"]["market_brief"]["coverage"]["same_session_technical_feature_available_count"] == 956
    assert first["product"]["watchlist"]["cards_available"] == 11
    assert first["product"]["detailed_research_cards"]["ABB"]["scenario"]["probability_status"] == "UNKNOWN_UNCALIBRATED"
    assert first["snapshot"]["future_outcomes"] == "PENDING_FUTURE_OBSERVATION"
    assert first["corporate_snapshot"]["cohort_count"] == 1683
    assert first["strategy"]["coverage"]["universe_count"] == 1683
    assert first["manifest"]["input_artifacts"]["corporate_intelligence"]["artifact_identity"].startswith("market_wide_current_corporate_intelligence:")
    materialize(tmp_path, first); materialize(tmp_path, second)
    assert (tmp_path / "run_manifest.json").exists()
    assert (tmp_path / "corporate_intelligence_prospective_context.json").exists()
    assert (tmp_path / "strategy_classification_artifact.json").exists()


def test_mismatched_tactical_lineage_fails_closed():
    inputs = _resolved(); broken = copy.deepcopy(inputs)
    broken["tactical"]["source_artifacts"]["descriptive"] = "stale"
    with pytest.raises(ValueError, match="TACTICAL_UPSTREAM_LINEAGE_MISMATCH"):
        validate_coherence(broken, "2026-08-21")


def test_operation_retains_explicit_same_session_integrated_brief(tmp_path: Path):
    integrated = {
        "contract_version": "integrated_investment_decision_product/v1",
        "session": "2026-08-21",
        "artifact_identity": "integrated_investment_decision_product/v1:retained",
        "records": {"ABB": {"research_action_posture": "HOLD"}},
        "coverage": {"universe_denominator": 1683, "residual": 0},
    }
    brief = {
        "contract_version": "daily_integrated_decision_brief/v1",
        "session": "2026-08-21",
        "artifact_identity": "daily_integrated_decision_brief/v1:retained",
        "source_artifact_identities": {"integrated_investment_decision_product": integrated["artifact_identity"]},
        "coverage": {"watchlist_coverage": 11},
    }
    operation = build_operation(
        _resolved(), "2026-08-21", producer_head="producer", consumer_head="consumer",
        integrated_investment_decision_product=integrated,
        daily_integrated_decision_brief=brief,
    )
    materialize(tmp_path, operation)
    retained = json.loads((tmp_path / "daily_integrated_decision_brief_artifact.json").read_text(encoding="utf-8"))
    assert retained["session"] == "2026-08-21"
    assert retained["daily_operation_identity"] == operation["manifest"]["operation_identity"]
    assert retained["integrated_investment_decision_product_identity"] == integrated["artifact_identity"]
    assert retained["source_frozen_input_identities"]
    primary = json.loads((tmp_path / "ai_research_session_bundle.json").read_text(encoding="utf-8"))
    assert primary["integrated_decision_overlay_v1"]["integrated_investment_decision_product_identity"] == integrated["artifact_identity"]
    assert primary["integrated_decision_overlay_v1"]["daily_integrated_decision_brief_identity"] == brief["artifact_identity"]


def test_preseal_brief_binding_is_deterministic_and_fails_closed_without_changing_research():
    integrated = {
        "contract_version": "integrated_investment_decision_product/v1",
        "session": "2026-08-21",
        "artifact_identity": "integrated_investment_decision_product/v1:preseal",
        "records": {"ABB": {"research_action_posture": "HOLD", "trigger": {"trigger_state": "NOT_AVAILABLE"}}},
        "coverage": {"universe_denominator": 1683, "residual": 0},
    }
    brief = {
        "contract_version": "daily_integrated_decision_brief/v1",
        "session": "2026-08-21",
        "artifact_identity": "daily_integrated_decision_brief/v1:preseal",
        "source_artifact_identities": {"integrated_investment_decision_product": integrated["artifact_identity"]},
        "coverage": {"watchlist_coverage": 11},
    }
    before = build_operation(
        _resolved(), "2026-08-21", producer_head="producer", consumer_head="consumer",
        integrated_investment_decision_product=integrated,
    )
    registry = load_registry(ROOT)
    after_one = bind_integrated_decision_brief_before_sealing(
        before, daily_integrated_decision_brief=brief, registry=registry,
    )
    after_two = bind_integrated_decision_brief_before_sealing(
        before, daily_integrated_decision_brief=brief, registry=registry,
    )
    assert after_one["manifest"]["operation_identity"] == after_two["manifest"]["operation_identity"]
    assert after_one["product"] == before["product"]
    assert after_one["snapshot"] == before["snapshot"]
    assert after_one["integrated_delivery"]["daily_integrated_decision_brief"]["artifact_identity"] == brief["artifact_identity"]
    wrong_session = {**brief, "session": "2026-08-20"}
    with pytest.raises(ValueError, match="DAILY_INTEGRATED_BRIEF_SESSION_MISMATCH"):
        bind_integrated_decision_brief_before_sealing(
            before, daily_integrated_decision_brief=wrong_session, registry=registry,
        )
    wrong_integrated = {**brief, "source_artifact_identities": {"integrated_investment_decision_product": "other"}}
    with pytest.raises(ValueError, match="DAILY_INTEGRATED_BRIEF_SOURCE_IDENTITY_MISMATCH"):
        bind_integrated_decision_brief_before_sealing(
            before, daily_integrated_decision_brief=wrong_integrated, registry=registry,
        )
