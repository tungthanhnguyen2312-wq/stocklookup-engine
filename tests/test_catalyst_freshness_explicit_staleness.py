"""Synthetic tests verifying explicit catalyst staleness across every presentation surface.

Stale, undated, malformed, or future catalyst evidence must always carry an explicit
as-of date, age in trading sessions, and freshness state -- and must never be presented
as CURRENT.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from stocklookup_core.evidence.freshness_history import (
    catalyst_staleness_summary,
    session_age_in_market_days,
)
from stocklookup_core.research.ai_handoff_source_freshness_matrix import (
    ENRICHMENT_EXTERNAL_MAY_BE_REQUIRED,
    FITNESS_CURRENT,
    FITNESS_STALE,
    FITNESS_UNAVAILABLE,
    build_source_freshness_matrix,
)
import stocklookup_core.decision.daily_session_level2_package as level2
import stocklookup_core.decision.integrated_investment_decision_product as iid
import stocklookup_core.decision.current_research_decision_input as decision_input
import stocklookup_core.decision.daily_integrated_decision_brief as daily_brief
import stocklookup_core.decision.ai_research_session_delivery as delivery
import stocklookup_core.decision.opportunity_context as opportunity_context
import stocklookup_core.decision.investment_decision_workspace_projection as workspace
import stocklookup_core.decision.current_research_ai_handoff_packet as handoff_packet
import stocklookup_core.decision.private_owner_surface as private_owner
import stocklookup_core.decision.personal_investment_decision_action_center as action_center


def _base_matrix_inputs(session: str = "2026-12-21", **overrides):
    base = {
        "descriptive": {"artifact_identity": "market_wide_current_descriptive_research:d1", "session": session, "market_breadth": {}},
        "tactical": {"artifact_identity": "watchlist_tactical_entry_classifier:t1"},
        "screening": {"artifact_identity": "current_market_screening_opportunity_comparison_foundation:s1"},
        "fundamental": {"artifact_identity": "market_wide_current_fundamental_research:f1"},
        "valuation": {"artifact_identity": "market_wide_current_valuation:v1", "valuation_session": session},
        "corporate_intelligence": {"artifact_identity": "market_wide_current_corporate_intelligence:c1", "session": session},
        "catalyst": {"artifact_identity": "catalyst_event_research_context:cat1", "research_session": "2026-08-20"},
    }
    base.update(overrides)
    return base


class TestCatalystStalenessHelper:
    def test_august_2026_to_december_21_2026_age_in_sessions(self):
        assert session_age_in_market_days("2026-08-20", "2026-12-21") == 87
        summary = catalyst_staleness_summary(as_of_date="2026-08-20", reference_session="2026-12-21")
        assert summary == {
            "as_of_date": "2026-08-20",
            "age_in_sessions": 87,
            "freshness_state": "STALE",
            "age_basis": "WEEKDAY_MARKET_DAY_CALENDAR",
        }

    def test_same_session_is_current_with_zero_age(self):
        summary = catalyst_staleness_summary(as_of_date="2026-12-21", reference_session="2026-12-21")
        assert summary["as_of_date"] == "2026-12-21"
        assert summary["age_in_sessions"] == 0
        assert summary["freshness_state"] == "CURRENT"

    def test_friday_to_monday_is_one_market_session_stale(self):
        summary = catalyst_staleness_summary(as_of_date="2026-12-18", reference_session="2026-12-21")
        assert summary["age_in_sessions"] == 1
        assert summary["freshness_state"] == "STALE"

    def test_missing_malformed_and_future_never_report_current(self):
        missing = catalyst_staleness_summary(as_of_date=None, reference_session="2026-12-21")
        assert missing["freshness_state"] == "UNAVAILABLE"
        assert missing["age_in_sessions"] is None
        assert missing["as_of_date"] is None

        malformed = catalyst_staleness_summary(as_of_date="2026/08/20", reference_session="2026-12-21")
        assert malformed["freshness_state"] == "UNKNOWN"
        assert malformed["age_in_sessions"] is None

        future = catalyst_staleness_summary(as_of_date="2026-12-22", reference_session="2026-12-21")
        assert future["freshness_state"] == "FUTURE_PROHIBITED"
        assert future["age_in_sessions"] is None


class TestSourceFreshnessMatrixCatalystStaleness:
    def test_frozen_august_catalyst_carries_as_of_age_and_stale_state(self):
        matrix = build_source_freshness_matrix(
            session="2026-12-21",
            inputs=_base_matrix_inputs("2026-12-21"),
            macro_context=None, macro_presentation_context=None, flow=None,
        )
        cat = matrix["domains"]["catalyst_event"]
        assert cat["as_of_date"] == "2026-08-20"
        assert cat["age_in_sessions"] == 87
        assert cat["freshness_state"] == "STALE"
        assert cat["fitness"] == FITNESS_STALE
        assert cat["online_enrichment"] == ENRICHMENT_EXTERNAL_MAY_BE_REQUIRED

    def test_one_day_old_catalyst_is_never_marked_current(self):
        matrix = build_source_freshness_matrix(
            session="2026-12-21",
            inputs=_base_matrix_inputs(
                "2026-12-21",
                catalyst={"artifact_identity": "catalyst_event_research_context:cat1", "research_session": "2026-12-18"},
            ),
            macro_context=None, macro_presentation_context=None, flow=None,
        )
        cat = matrix["domains"]["catalyst_event"]
        assert cat["as_of_date"] == "2026-12-18"
        assert cat["age_in_sessions"] == 1
        assert cat["freshness_state"] == "STALE"
        assert cat["fitness"] != FITNESS_CURRENT

    def test_undated_catalyst_fails_closed_instead_of_current(self):
        matrix = build_source_freshness_matrix(
            session="2026-12-21",
            inputs=_base_matrix_inputs(
                "2026-12-21",
                catalyst={"artifact_identity": "catalyst_event_research_context:undated"},
            ),
            macro_context=None, macro_presentation_context=None, flow=None,
        )
        cat = matrix["domains"]["catalyst_event"]
        assert cat["as_of_date"] is None
        assert cat["age_in_sessions"] is None
        assert cat["freshness_state"] == "UNAVAILABLE"
        assert cat["fitness"] == FITNESS_UNAVAILABLE
        assert "CATALYST_RESEARCH_SESSION_MISSING_OR_INVALID" in cat["reason_codes"]

    def test_future_catalyst_fails_closed(self):
        matrix = build_source_freshness_matrix(
            session="2026-12-21",
            inputs=_base_matrix_inputs(
                "2026-12-21",
                catalyst={"artifact_identity": "catalyst_event_research_context:future", "research_session": "2026-12-22"},
            ),
            macro_context=None, macro_presentation_context=None, flow=None,
        )
        cat = matrix["domains"]["catalyst_event"]
        assert cat["freshness_state"] == "FUTURE_PROHIBITED"
        assert cat["age_in_sessions"] is None
        assert cat["fitness"] == FITNESS_UNAVAILABLE


class TestLevel2PackageCatalystStaleness:
    def test_classify_and_brief_surface_catalyst_as_of_age_and_freshness_state(self, tmp_path: Path):
        (tmp_path / "config").mkdir(parents=True, exist_ok=True)
        (tmp_path / "config" / "daily_research_session_input_registry.json").write_text(
            json.dumps({"contract_version": "daily_research_session_input_registry/v1", "sessions": {}, "completed_sessions": {}}),
            encoding="utf-8",
        )
        cat_path = tmp_path / "operations-review" / "catalyst-event-research-context-v1-20260820" / "catalyst_event_research_context_artifact.json"
        cat_path.parent.mkdir(parents=True, exist_ok=True)
        cat_path.write_text(
            json.dumps({
                "contract_version": "catalyst_event_research_context/v1",
                "research_session": "2026-08-20",
                "artifact_identity": "catalyst_event_research_context:synthetic",
            }),
            encoding="utf-8",
        )
        classification = level2.classify_level2_components(tmp_path, "2026-12-21")
        comp = next(c for c in classification["components"] if c["component_id"] == "catalyst_context")
        assert comp["as_of_date"] == "2026-08-20"
        assert comp["age_in_sessions"] == 87
        assert comp["freshness_state"] == "STALE"

        manifest = level2.build_level2_manifest(
            tmp_path, "2026-12-21",
            classification=classification,
            canonical={"canonical_daily_producer_status": "BLOCKED", "root_blocker": "REQUIRED_TRIAGE_GENERATOR_UNAVAILABLE"},
            resolution={"session": "2026-12-21", "resolution_mode": "EXPLICIT_SESSION"},
        )
        brief_md = level2.build_level2_brief("2026-12-21", manifest, classification)
        assert "catalyst_context" in brief_md
        assert "as-of `2026-08-20`" in brief_md
        assert "freshness `STALE`" in brief_md
        assert "age_in_sessions `87`" in brief_md


class TestDecisionProductsAndOwnerSurfacesCatalystStaleness:
    def _stale_iid_record(self, *, evidence_session: str | None = "2026-08-20", decision_session: str = "2026-12-21"):
        return iid.build_ticker_integrated_decision(
            ticker="HPG",
            as_of_session=decision_session,
            tactical_record=None,
            financial_record=None,
            valuation_record=None,
            relative_volume_record=None,
            market_sector_record=None,
            corporate_intelligence_record={
                "ticker": "HPG",
                "research_session": evidence_session,
                "state": "CATALYST_PRESENT",
                "fitness": "AVAILABLE",
                "active_catalysts": ["ev:1"],
                "active_risks": [],
                "mixed_or_unresolved_events": [],
                "material_event_count": 1,
                "event_identities": ["ev:1"],
                "blockers": [],
            },
        )

    def test_iid_decision_input_brief_delivery_and_action_center_surface_staleness(self):
        record = self._stale_iid_record(evidence_session="2026-08-20", decision_session="2026-12-21")
        ci = record["corporate_intelligence_context"]
        assert ci["as_of_date"] == "2026-08-20"
        assert ci["age_in_sessions"] == 87
        assert ci["freshness_state"] == "STALE"
        assert ci["evidence_session_stale"] is True
        assert "CORPORATE_INTELLIGENCE_EVIDENCE_SESSION_STALE" in ci["blocker_reason_codes"]

        axis_ctx = record["evidence_axes"]["CORPORATE_INTELLIGENCE"]["context"]
        assert axis_ctx["as_of_date"] == "2026-08-20"
        assert axis_ctx["age_in_sessions"] == 87
        assert axis_ctx["freshness_state"] == "STALE"

        corp_dim = record["current_research_decision_input"]["dimensions"]["CORPORATE"]
        assert corp_dim["as_of_date"] == "2026-08-20"
        assert corp_dim["age_in_sessions"] == 87
        assert corp_dim["freshness_state"] == "STALE"
        temporal = record["current_research_decision_input"]["provenance"]["temporal"]
        assert temporal["corporate_age_in_sessions"] == 87
        assert temporal["corporate_freshness_state"] == "STALE"

        # Daily Integrated Decision Brief watchlist passthrough
        watchlist_row = daily_brief.build_watchlist_record(
            ticker="HPG", current=record, tactical_raw=None, sector_label="Materials", posture_transition_row=None,
        )
        assert watchlist_row["corporate_intelligence_context"]["as_of_date"] == "2026-08-20"
        assert watchlist_row["corporate_intelligence_context"]["age_in_sessions"] == 87
        assert watchlist_row["corporate_intelligence_context"]["freshness_state"] == "STALE"

        # AI research session delivery decision card
        card = delivery._decision_card("HPG", record, None, source_session="2026-12-21")
        assert card["catalyst"]["as_of_date"] == "2026-08-20"
        assert card["catalyst"]["age_in_sessions"] == 87
        assert card["catalyst"]["freshness_state"] == "STALE"

        # Personal Action Center catalyst_state
        ac_summary = action_center._evidence_block(
            "HPG", record, session="2026-12-21", coverage_records={},
        )
        assert ac_summary["catalyst_state"]["as_of_date"] == "2026-08-20"
        assert ac_summary["catalyst_state"]["age_in_sessions"] == 87
        assert ac_summary["catalyst_state"]["freshness_state"] == "STALE"

    def test_iid_missing_evidence_session_is_never_current(self):
        record = self._stale_iid_record(evidence_session=None, decision_session="2026-12-21")
        ci = record["corporate_intelligence_context"]
        assert ci["as_of_date"] is None
        assert ci["age_in_sessions"] is None
        assert ci["freshness_state"] == "UNAVAILABLE"
        assert "CORPORATE_INTELLIGENCE_EVIDENCE_SESSION_MISSING_OR_INVALID" in ci["blocker_reason_codes"]

    def test_opportunity_workspace_and_handoff_packet_surface_catalyst_staleness(self):
        cat_axis = opportunity_context._catalyst_axis(
            events_record={"events": [{"event_id": "e1", "event_type": "CASH_DIVIDEND", "event_state": "UPCOMING",
                                       "materiality_status": "PRICE_SHARE_AFFECTING",
                                       "qualification": "EX_DATE_OFFICIAL_QUALIFIED", "ex_date": "2026-08-25"}]},
            thesis=None,
            decision_session="2026-12-21",
            events_session="2026-08-20",
            events_identity="current_official_event_context:old",
            thesis_session=None,
            thesis_identity=None,
            events_contract_version="current_official_event_context/v1",
        )
        assert cat_axis["as_of_date"] == "2026-08-20"
        assert cat_axis["age_in_sessions"] == 87
        assert cat_axis["freshness_state"] == "STALE"

        ws_view = workspace._catalyst_view({"as_of_session": "2026-12-21", "catalyst": cat_axis})
        assert ws_view["as_of_date"] == "2026-08-20"
        assert ws_view["age_in_sessions"] == 87
        assert ws_view["freshness_state"] == "STALE"

        ai_card = handoff_packet.build_card(
            ticker="HPG",
            session="2026-12-21",
            workspace_card={"as_of_session": "2026-12-21", "catalyst": ws_view},
            screener_card=None,
            workspace_identity="ws:1",
            screener_identity=None,
            current_research_scope=None,
        )
        assert ai_card["catalyst"]["as_of_date"] == "2026-08-20"
        assert ai_card["catalyst"]["age_in_sessions"] == 87
        assert ai_card["catalyst"]["freshness_state"] == "STALE"

    def test_private_owner_surface_json_and_html_include_staleness_fields(self):
        record = self._stale_iid_record(evidence_session="2026-08-20", decision_session="2026-12-21")
        row = private_owner._build_ticker_delta_record(
            "HPG",
            session="2026-12-21",
            screener_card=None,
            brief_watchlist_row=None,
            transition_row=None,
            bundle_ctx={
                "integrated_decision_v1": record,
                "corporate_intelligence_context": {"status": "CURRENT_INTELLIGENCE_AVAILABLE", "confirmed": [{"event_id": "e1"}]},
            },
            pe_eq_record=None,
            position_info=None,
            rights={},
        )
        ce = row["corporate_events"]
        assert ce["as_of_date"] == "2026-08-20"
        assert ce["age_in_sessions"] == 87
        assert ce["freshness_state"] == "STALE"
        # JS renderer explicitly displays freshness_state, as_of_date, and age_in_sessions
        js = private_owner._PRIVATE_OWNER_HOLDINGS_JS
        assert "ce.freshness_state" in js
        assert "ce.as_of_date" in js
        assert "ce.age_in_sessions" in js
