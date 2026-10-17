"""Synthetic-fixture tests for PERSONAL_INVESTMENT_DECISION_ACTION_CENTER_V1.

No real private portfolio values appear anywhere in this file -- every account/position figure
below is fabricated for test purposes only.
"""
from __future__ import annotations

import personal_investment_decision_action_center as ac

SESSION = "2026-09-16"


def _integrated_record(ticker: str, posture: str, **overrides) -> dict:
    record = {
        "ticker": ticker,
        "research_action_posture": posture,
        "why_now": f"{ticker}: synthetic why_now for {posture}.",
        "tactical_phase": "RETEST_AFTER_BREAKOUT",
        "market_structure_state": "UPTREND",
        "fundamental_state": "MIXED",
        "valuation_context_summary": {"own_history_state": "LOW_VS_OWN_HISTORY"},
        "market_sector_context": {"market_regime": "MIXED_BREADTH", "sector_leadership": "LEADING"},
        "corporate_intelligence_context": {"fitness": "NO_QUALIFIED_CORPORATE_EVENT", "active_catalyst_count": 0, "active_risk_count": 0},
        "trigger": {"trigger_type": "PIVOT_BREAKOUT_TRIGGER", "trigger_level": 10.0, "distance_to_trigger_pct": -0.01, "trigger_state": "APPROACHING", "warning": "TRIGGER_IS_RESEARCH_MEASUREMENT_NOT_EXECUTION_AUTHORITY"},
        "invalidation": {"invalidation_level": 9.0, "distance_to_invalidation_pct": 0.02, "invalidation_method": "CONFIRMED_SWING_LEVEL", "warning": "NOT_A_STOP_LOSS"},
        "counter_thesis": [f"{ticker}_COUNTER"],
        "material_uncertainties": [],
        "evidence_axes": {
            "TACTICAL_STRUCTURE": {"fitness": "AVAILABLE", "is_actionable": True, "contradicting_reason_codes": [], "blocker_reason_codes": []},
            "FUNDAMENTAL": {"fitness": "AVAILABLE", "is_actionable": False, "contradicting_reason_codes": [], "blocker_reason_codes": []},
        },
        "decision_identity": f"decision:{ticker}",
    }
    record.update(overrides)
    return record


def _integrated_artifact(records: dict[str, dict]) -> dict:
    return {"contract_version": "integrated_investment_decision_product/v1", "session": SESSION, "artifact_identity": "iid:test", "records": records}


def _asymmetric_artifact(states: dict[str, str]) -> dict:
    return {
        "contract_version": "asymmetric_dislocation_research/v1", "session": SESSION, "artifact_identity": "adr:test",
        "records": {ticker: {"primary_research_state": state, "source_decision_identity": f"decision:{ticker}"} for ticker, state in states.items()},
    }


def _portfolio_row(ticker: str, position_state: str, *, portfolio_action_research: str = "HOLD_EXISTING_NO_ACTION", posture: str = "HOLD", research_size_envelope: dict | None = None) -> dict:
    return {
        "ticker": ticker, "position_state": position_state, "portfolio_action_research": portfolio_action_research,
        "security_research_action_posture": posture, "current_weight": 0.1, "current_weight_status": "AVAILABLE",
        "binding_constraint": "NONE", "research_size_envelope": research_size_envelope,
    }


def _portfolio_artifact(rows: dict[str, dict]) -> dict:
    return {"contract_version": "portfolio_aware_decision/v1", "session": SESSION, "artifact_identity": "pad:test", "records": rows}


def _coverage_artifact(dispositions: dict[str, str]) -> dict:
    return {"session": SESSION, "records": {ticker: {"disposition": disposition} for ticker, disposition in dispositions.items()}}


_OWNER_FOCUS = {"owner_focus_tickers": ("AAA",), "broader_watchlist": ("AAA", "BBB")}


def _build(*, integrated, portfolio=None, asymmetric=None, coverage=None, owner_focus=None, sector_by_ticker=None, excluded_tickers=frozenset(), portfolio_snapshot=None, quant_risk_artifact=None):
    return ac.build_artifact(
        session=SESSION, requested_at="2026-09-16T17:00:00", integrated_decision_artifact=integrated,
        asymmetric_dislocation_artifact=asymmetric, coverage_disposition_artifact=coverage,
        owner_focus=owner_focus, portfolio_aware_decision_artifact=portfolio,
        sector_by_ticker=sector_by_ticker or {}, excluded_tickers=excluded_tickers,
        portfolio_snapshot=portfolio_snapshot, quant_risk_artifact=quant_risk_artifact,
    )


# ── Portfolio truth propagation ─────────────────────────────────────────────────────────────────

def test_confirmed_holding_reaches_a_valid_action_surface():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="HOLD")})
    artifact = _build(integrated=integrated, portfolio=portfolio)
    holdings = artifact["portfolio"]["holdings"]
    assert len(holdings) == 1
    assert holdings[0]["ticker"] == "AAA"
    assert holdings[0]["action"] in ac.HOLDING_ACTIONS
    assert holdings[0]["action"] == "HOLD"
    assert "evidence" in holdings[0] and holdings[0]["evidence"]["why_now"]


def test_private_research_size_envelope_is_additive_on_private_holding_only():
    private_envelope = {"contract_version": "research_size_envelope/v1", "research_size_envelope_shares": 1200,
                        "binding_constraint": "LIQUIDITY_CAP", "completeness": "FULL",
                        "execution_qualified_quantity_status": "NOT_QUALIFIED"}
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", research_size_envelope=private_envelope)})
    artifact = _build(integrated=integrated, portfolio=portfolio)
    assert artifact["portfolio"]["holdings"][0]["research_size_envelope"] == private_envelope
    assert "research_size_envelope" not in artifact["decision_surface_index"]["rows"][0]


def test_avoid_posture_on_a_held_position_surfaces_as_exit_review_not_bare_hold():
    """portfolio_aware_decision.py's own action vocabulary collapses HELD+AVOID and HELD+HOLD to
    the same HOLD_EXISTING_NO_ACTION -- the Action Center's remap is what actually distinguishes
    them, using only the already-computed posture, never a new threshold."""
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "AVOID")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="AVOID")})
    artifact = _build(integrated=integrated, portfolio=portfolio)
    assert artifact["portfolio"]["holdings"][0]["action"] == "EXIT_REVIEW"


def test_closed_position_never_appears_in_active_portfolio_decisions():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "CLOSED")})
    artifact = _build(integrated=integrated, portfolio=portfolio)
    assert artifact["portfolio"]["holdings"] == []
    assert artifact["unresolved_portfolio"]["items"] == []
    assert artifact["coverage"]["confirmed_holding_count"] == 0


def test_unresolved_position_is_review_only_never_a_buy_sell_or_rotation_source():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "AVOID")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "CURRENT_POSITION_UNRESOLVED", portfolio_action_research="CURRENT_POSITION_UNRESOLVED_REVIEW_NEEDED")})
    artifact = _build(integrated=integrated, portfolio=portfolio)
    assert artifact["portfolio"]["holdings"] == []
    assert len(artifact["unresolved_portfolio"]["items"]) == 1
    item = artifact["unresolved_portfolio"]["items"][0]
    assert item["ticker"] == "AAA"
    assert item["status"] == "CURRENT_POSITION_UNRESOLVED"
    assert "reconciliation" in item["note"].lower()
    # Never a rotation source: no holdings means no possible rotation pairs.
    assert artifact["capital_rotation"]["pairs"] == []
    # And never counted in the attention queue as anything but a data-review item.
    rows = [row for row in artifact["attention_queue"]["rows"] if row["ticker"] == "AAA"]
    assert len(rows) == 1 and rows[0]["bucket"] == "PORTFOLIO_DATA_REVIEW"


def test_owner_excluded_ticker_is_absent_from_every_active_surface():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "HOLD"),
        "KSH": _integrated_record("KSH", "INITIATE_ON_BREAKOUT"),
    })
    portfolio = _portfolio_artifact({
        "AAA": _portfolio_row("AAA", "HELD", posture="HOLD"),
        "KSH": _portfolio_row("KSH", "EXCLUDED_INACTIVE", portfolio_action_research="EXCLUDED_FROM_ACTIVE_PORTFOLIO"),
    })
    owner_focus = {"owner_focus_tickers": (), "broader_watchlist": ("KSH",)}
    artifact = _build(integrated=integrated, portfolio=portfolio, owner_focus=owner_focus, excluded_tickers=frozenset({"KSH"}))
    assert all(row["ticker"] != "KSH" for row in artifact["portfolio"]["holdings"])
    assert all(row["ticker"] != "KSH" for row in artifact["unresolved_portfolio"]["items"])
    assert all(entry["ticker"] != "KSH" for entry in artifact["watchlist"]["entries"])
    for rows in artifact["discovery"]["lanes"].values():
        assert all(row["ticker"] != "KSH" for row in rows)
    assert all(row["ticker"] != "KSH" for row in artifact["attention_queue"]["rows"])


def test_no_private_portfolio_still_produces_market_watchlist_and_discovery():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "INITIATE_ON_BREAKOUT"),
        "BBB": _integrated_record("BBB", "HOLD"),
    })
    artifact = _build(integrated=integrated, portfolio=None, owner_focus=_OWNER_FOCUS)
    assert artifact["portfolio"]["status"] == "PRIVATE_PORTFOLIO_NOT_SUPPLIED"
    assert artifact["unresolved_portfolio"]["status"] == "PRIVATE_PORTFOLIO_NOT_SUPPLIED"
    assert artifact["capital_rotation"]["status"] == "PRIVATE_PORTFOLIO_NOT_SUPPLIED"
    assert artifact["watchlist"]["status"] == "AVAILABLE"
    assert len(artifact["watchlist"]["entries"]) == 2
    assert artifact["discovery"]["lane_counts"]["TACTICAL_SETUP"] == 1
    assert artifact["coverage"]["portfolio_supplied"] is False


# ── Exact-session price semantics ───────────────────────────────────────────────────────────────

def test_stale_price_is_visible_and_never_backs_a_numeric_trigger():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "INITIATE_ON_BREAKOUT")})
    coverage = _coverage_artifact({"AAA": "RAW_SAME_SESSION_PRESENT_TECHNICAL_MATERIALIZATION_MISSING"})
    artifact = _build(integrated=integrated, coverage=coverage, owner_focus={"owner_focus_tickers": (), "broader_watchlist": ("AAA",)})
    evidence = artifact["watchlist"]["entries"][0]["evidence"]
    assert evidence["freshness"]["price_freshness"] == "STALE_OR_UNAVAILABLE"
    assert evidence["trigger"]["trigger_level"] is None
    assert evidence["trigger"]["distance_to_trigger_pct"] is None
    assert evidence["trigger"]["numeric_fields_withheld_stale_price"] is True
    assert evidence["invalidation"]["invalidation_level"] is None
    # Qualitative posture/why_now/structure are NOT blocked by a stale price mark.
    assert evidence["why_now"]
    assert evidence["research_action_posture"] == "INITIATE_ON_BREAKOUT"
    assert evidence["tactical_phase"] == "RETEST_AFTER_BREAKOUT"


def test_current_price_freshness_keeps_numeric_trigger_fields():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "INITIATE_ON_BREAKOUT")})
    coverage = _coverage_artifact({"AAA": "SAME_SESSION_TECHNICAL_COVERED"})
    artifact = _build(integrated=integrated, coverage=coverage, owner_focus={"owner_focus_tickers": (), "broader_watchlist": ("AAA",)})
    evidence = artifact["watchlist"]["entries"][0]["evidence"]
    assert evidence["freshness"]["price_freshness"] == "CURRENT"
    assert evidence["trigger"]["trigger_level"] == 10.0
    assert evidence["trigger"]["numeric_fields_withheld_stale_price"] is False


def test_technical_research_not_blocked_merely_by_missing_coverage_artifact():
    """No same_session_technical_coverage_disposition artifact supplied at all (a real PIT/
    coverage-authority gap) must not block current technical/fundamental research posture --
    it only degrades price_freshness to NOT_EVALUATED, which fails closed on numeric triggers only."""
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "INITIATE_ON_BREAKOUT")})
    artifact = _build(integrated=integrated, coverage=None, owner_focus={"owner_focus_tickers": (), "broader_watchlist": ("AAA",)})
    evidence = artifact["watchlist"]["entries"][0]["evidence"]
    assert evidence["freshness"]["price_freshness"] == "NOT_EVALUATED"
    assert evidence["trigger"]["trigger_level"] is None  # numeric trigger fails closed
    assert evidence["research_action_posture"] == "INITIATE_ON_BREAKOUT"  # posture research unaffected
    assert evidence["why_now"]
    assert evidence["fundamental_state"] == "MIXED"


# ── Watchlist / discovery ───────────────────────────────────────────────────────────────────────

def test_watchlist_actions_are_a_bounded_deterministic_remap():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "INITIATE_ON_BREAKOUT"),
        "BBB": _integrated_record("BBB", "WAIT_FOR_CONFIRMATION"),
    })
    owner_focus = {"owner_focus_tickers": ("AAA",), "broader_watchlist": ("AAA", "BBB")}
    artifact = _build(integrated=integrated, owner_focus=owner_focus)
    by_ticker = {e["ticker"]: e for e in artifact["watchlist"]["entries"]}
    assert by_ticker["AAA"]["action"] == "BUY_PROBE_CANDIDATE"
    assert by_ticker["AAA"]["owner_focus"] is True
    assert by_ticker["BBB"]["action"] == "WAIT_FOR_CONFIRMATION"
    assert by_ticker["BBB"]["owner_focus"] is False
    assert set(by_ticker["AAA"]["action"] for _ in [0]).issubset(ac.WATCHLIST_ACTIONS)


def test_discovery_works_outside_the_watchlist_and_requires_no_private_portfolio():
    integrated = _integrated_artifact({
        "ZZZ": _integrated_record("ZZZ", "INITIATE_ON_BREAKOUT"),  # not on any watchlist
        "AAA": _integrated_record("AAA", "HOLD"),
    })
    artifact = _build(integrated=integrated, owner_focus={"owner_focus_tickers": (), "broader_watchlist": ("AAA",)})
    assert artifact["discovery"]["requires_private_portfolio"] is False
    tactical = artifact["discovery"]["lanes"]["TACTICAL_SETUP"]
    assert any(row["ticker"] == "ZZZ" for row in tactical)


def test_discovery_excludes_already_held_tickers():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "INITIATE_ON_BREAKOUT")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="HOLD")})
    artifact = _build(integrated=integrated, portfolio=portfolio)
    assert all(row["ticker"] != "AAA" for rows in artifact["discovery"]["lanes"].values() for row in rows)


def test_asymmetric_states_map_to_named_discovery_lanes_not_risk_states():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "HOLD_DO_NOT_ADD"),
        "BBB": _integrated_record("BBB", "HOLD_DO_NOT_ADD"),
    })
    asymmetric = _asymmetric_artifact({"AAA": "QUALITY_DISLOCATION", "BBB": "VALUE_TRAP_RISK"})
    artifact = _build(integrated=integrated, asymmetric=asymmetric)
    assert any(row["ticker"] == "AAA" for row in artifact["discovery"]["lanes"]["VALUATION_DISLOCATION"])
    for rows in artifact["discovery"]["lanes"].values():
        assert all(row["ticker"] != "BBB" for row in rows)  # VALUE_TRAP_RISK is never an opportunity lane


# ── No fabricated authority ─────────────────────────────────────────────────────────────────────

def test_no_universal_score_no_probability_no_target_price_anywhere():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "INITIATE_ON_BREAKOUT"),
        "BBB": _integrated_record("BBB", "HOLD"),
    })
    portfolio = _portfolio_artifact({"BBB": _portfolio_row("BBB", "HELD", posture="HOLD")})
    artifact = _build(integrated=integrated, portfolio=portfolio, owner_focus=_OWNER_FOCUS)
    dumped = str(artifact)
    for forbidden in ("'target_price':", "'probability_of_success':", "'score':", "global_score", "'rank':"):
        assert forbidden not in dumped
    assert artifact["authority_boundary"]["no_universal_score"] is True
    assert artifact["authority_boundary"]["no_fabricated_probability_or_target_price"] is True
    assert artifact["authority_boundary"]["no_execution_order"] is True


def test_capital_rotation_only_sourced_from_confirmed_holdings_never_unresolved():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "AVOID"),
        "CCC": _integrated_record("CCC", "INITIATE_ON_BREAKOUT"),
    })
    portfolio = _portfolio_artifact({
        "AAA": _portfolio_row("AAA", "HELD", posture="AVOID"),
    })
    artifact = _build(integrated=integrated, portfolio=portfolio, sector_by_ticker={"AAA": "STEEL", "CCC": "STEEL"})
    assert len(artifact["capital_rotation"]["pairs"]) == 1
    pair = artifact["capital_rotation"]["pairs"][0]
    assert pair["source_ticker"] == "AAA"
    assert pair["consider_candidates"][0]["ticker"] == "CCC"
    assert "cost_basis" not in str(pair).lower().replace("cost_basis_not_used_in_this_argument", "")


def test_capital_rotation_skips_source_with_no_same_sector_destination():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "AVOID"),
        "CCC": _integrated_record("CCC", "INITIATE_ON_BREAKOUT"),
    })
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="AVOID")})
    artifact = _build(integrated=integrated, portfolio=portfolio, sector_by_ticker={"AAA": "STEEL", "CCC": "BANKING"})
    assert artifact["capital_rotation"]["pairs"] == []


# ── Determinism / no private leak ───────────────────────────────────────────────────────────────

def test_artifact_is_deterministic_and_idempotent():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="HOLD")})
    first = _build(integrated=integrated, portfolio=portfolio)
    second = _build(integrated=integrated, portfolio=portfolio)
    assert first["artifact_identity"] == second["artifact_identity"]


def test_local_write_paths_never_target_the_repository_or_git():
    root = ac.default_action_center_root()
    assert ".stocklookup" in str(root)
    assert "operations-review" not in str(root)


def test_markdown_renders_without_crashing_for_every_section_state():
    integrated = _integrated_artifact({
        "AAA": _integrated_record("AAA", "AVOID"),
        "BBB": _integrated_record("BBB", "INITIATE_ON_BREAKOUT"),
    })
    portfolio = _portfolio_artifact({
        "AAA": _portfolio_row("AAA", "HELD", posture="AVOID"),
        "CCC": _portfolio_row("CCC", "CURRENT_POSITION_UNRESOLVED", portfolio_action_research="CURRENT_POSITION_UNRESOLVED_REVIEW_NEEDED"),
    })
    artifact = _build(integrated=integrated, portfolio=portfolio, owner_focus=_OWNER_FOCUS, sector_by_ticker={"AAA": "STEEL", "BBB": "STEEL"})
    text = ac.markdown(artifact)
    for header in ("## TODAY", "## PORTFOLIO ACTIONS", "## UNRESOLVED PORTFOLIO ITEMS", "## WATCHLIST", "## NEW OPPORTUNITIES", "## CAPITAL ROTATION", "## WHAT NEEDS CONFIRMATION"):
        assert header in text


def test_console_summary_has_no_ticker_or_evidence_values():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="HOLD")})
    artifact = _build(integrated=integrated, portfolio=portfolio)
    summary = ac.public_console_summary(artifact)
    assert "holdings" not in summary
    assert "AAA" not in str(summary)


# ── PRIVATE_MULTI_BROKER_INVESTMENT_ACCOUNT_CONTEXT_V1: INVESTMENT ACCOUNTS section ──────────────

def test_investment_accounts_section_absent_without_a_private_portfolio():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    artifact = _build(integrated=integrated)
    assert artifact["investment_accounts"]["status"] == "PRIVATE_PORTFOLIO_NOT_SUPPLIED"
    text = ac.markdown(artifact)
    assert "## INVESTMENT ACCOUNTS" in text
    assert "PRIVATE_PORTFOLIO_NOT_SUPPLIED" in text


def test_investment_accounts_section_surfaces_qualified_aggregate_only():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="HOLD")})
    snapshot = {
        "investment_accounts_portfolio_context": {
            "status": "AGGREGATED", "account_count": 2, "as_of_consistency": "CONSISTENT",
            "artifact_identity": "investment_accounts_portfolio_context:test",
            "totals": {
                "total_broker_cash": "300000000", "total_reserved_cash": None, "total_receivables": None,
                "total_margin_debt": "10000000", "total_broker_reported_nav": "500000000",
                "total_broker_reported_securities_market_value": "190000000",
            },
        },
    }
    artifact = _build(integrated=integrated, portfolio=portfolio, portfolio_snapshot=snapshot)
    section = artifact["investment_accounts"]

    assert section["status"] == "AGGREGATED"
    assert section["broker_account_count"] == 2
    assert section["broker_cash"] == "300000000"
    assert section["margin_debt"] == "10000000"
    assert section["broker_reported_nav"] == "500000000"
    # Never a per-account raw identity/alias in this local-owner-facing surface.
    assert "account_id" not in str(section)
    text = ac.markdown(artifact)
    assert "Broker accounts: 2" in text
    assert "capital context only" in text


def test_investment_account_values_never_alter_holding_actions():
    """Cash existing must never change a holding's derived action -- this section is purely
    informational and structurally cannot feed `_holding_action`."""
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="HOLD")})
    snapshot = {"investment_accounts_portfolio_context": {"status": "AGGREGATED", "account_count": 1, "totals": {"total_broker_cash": "999999999999"}}}

    without_cash = _build(integrated=integrated, portfolio=portfolio)
    with_cash = _build(integrated=integrated, portfolio=portfolio, portfolio_snapshot=snapshot)

    assert without_cash["portfolio"]["holdings"][0]["action"] == with_cash["portfolio"]["holdings"][0]["action"]
    assert without_cash["attention_queue"]["bucket_counts"] == with_cash["attention_queue"]["bucket_counts"]


# ── PERSONAL_PORTFOLIO_QUANT_RISK_DECOMPOSITION_V1: PORTFOLIO QUANT RISK section ─────────────────

_QUANT_ARTIFACT_FIXTURE = {
    "status": "AVAILABLE",
    "source_coverage": {"status": "PORTFOLIO_INPUT_COVERAGE_PARTIAL"},
    "unresolved_positions": {"count": 1},
    "exposure_and_concentration": {
        "equity_exposure_to_nav": 0.4, "broker_cash_to_nav": 0.6, "margin_debt_to_nav": None,
        "single_name_weights": {"AAA": 0.25, "BBB": 0.15},
        "concentration": {"hhi": 0.0725, "effective_n": 13.79},
    },
    "coverage_by_horizon": {"L20": {"status": "FULL_PORTFOLIO_RISK_READY"}, "L60": {"status": "INSUFFICIENT_RISK_COVERAGE"}, "L120": {"status": "INSUFFICIENT_RISK_COVERAGE"}, "L250": {"status": "INSUFFICIENT_RISK_COVERAGE"}},
    "risk_contribution": {"NAV_SCALED_EQUITY_RISK": {"L20": {
        "status": "AVAILABLE",
        "per_ticker": {
            "AAA": {"capital_weight": 0.25, "component_contribution_pct": 0.6, "capital_weight_minus_risk_contribution_pct": -0.35},
            "BBB": {"capital_weight": 0.15, "component_contribution_pct": 0.4, "capital_weight_minus_risk_contribution_pct": -0.25},
        },
    }}},
    "diversification": {"NAV_SCALED_EQUITY_RISK": {"L20": {"diversification_ratio": 1.4, "correlation_concentration_group_count": 1}}},
    "sensitivity_leave_one_to_cash": {"L20": {"status": "AVAILABLE", "per_ticker": {
        "AAA": {"status": "AVAILABLE", "absolute_delta": -0.02},
        "BBB": {"status": "AVAILABLE", "absolute_delta": -0.01},
    }}},
    "warnings": ["DESCRIPTIVE_RESEARCH_ONLY_NOT_EXECUTION_OR_SIZING_AUTHORITY"],
    "authority_boundary": {"descriptive_research_only": True},
    "artifact_identity": "personal_portfolio_quant_risk_decomposition/v1:test",
}


def test_portfolio_quant_risk_absent_without_a_private_portfolio():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    artifact = _build(integrated=integrated)
    assert artifact["portfolio_quant_risk"]["status"] == "PRIVATE_PORTFOLIO_NOT_SUPPLIED"
    text = ac.markdown(artifact)
    assert "## PORTFOLIO QUANT RISK" in text


def test_portfolio_quant_risk_section_surfaces_measurement_summary():
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "HOLD")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="HOLD")})
    artifact = _build(integrated=integrated, portfolio=portfolio, quant_risk_artifact=_QUANT_ARTIFACT_FIXTURE)
    section = artifact["portfolio_quant_risk"]

    assert section["status"] == "AVAILABLE"
    assert section["measured_horizon"] == "L20"
    assert section["risk"]["top_risk_contributors"][0] == ("AAA", 0.6)
    assert section["sensitivities"]["largest_volatility_reduction_if_moved_to_cash"]["ticker"] == "AAA"
    text = ac.markdown(artifact)
    assert "PORTFOLIO QUANT RISK" in text
    assert "Top risk contributors" in text


def test_portfolio_quant_risk_never_alters_holding_actions_or_attention_queue():
    """Section 14: the quant artifact is measurement-only and must never change any BUY/SELL/HOLD
    label, capital-rotation pairing, or attention-queue bucket."""
    integrated = _integrated_artifact({"AAA": _integrated_record("AAA", "AVOID")})
    portfolio = _portfolio_artifact({"AAA": _portfolio_row("AAA", "HELD", posture="AVOID")})
    without_quant = _build(integrated=integrated, portfolio=portfolio, sector_by_ticker={"AAA": "STEEL"})
    with_quant = _build(integrated=integrated, portfolio=portfolio, sector_by_ticker={"AAA": "STEEL"}, quant_risk_artifact=_QUANT_ARTIFACT_FIXTURE)

    assert without_quant["portfolio"]["holdings"] == with_quant["portfolio"]["holdings"]
    assert without_quant["attention_queue"] == with_quant["attention_queue"]
    assert without_quant["capital_rotation"] == with_quant["capital_rotation"]


# ── QUALIFIED_DECISION_SURFACE_V1 ────────────────────────────────────────────────────────────────
# Synthetic sealed-Brief fixtures. The Brief's own content identity is recomputed by its owner.

import copy as _copy
import json as _json

import pytest as _pytest

from stocklookup_core.decision import daily_integrated_decision_brief as _brief_owner
from stocklookup_core.decision import integrated_investment_decision_product as _iid_owner

_Q_SESSION = SESSION
_Q_PREVIOUS = "2026-09-15"


def _q_record(ticker, posture, condition_class, **overrides):
    fields = {"posture_condition_class": condition_class, "as_of_session": _Q_SESSION,
              "research_action_policy_version": "v2", "evidence_currency": "CURRENT_SESSION"}
    fields.update(overrides)
    record = _integrated_record(ticker, posture, **fields)
    record["decision_identity"] = _iid_owner.decision_identity(record)
    return record


def _q_records():
    return {
        "AAA": _q_record("AAA", "EARLY_WATCH", "EARLY_MONITOR_NO_TRIGGER"),
        "BBB": _q_record("BBB", "WAIT_FOR_CONFIRMATION", "PENDING_DEFINED_CONFIRMATION"),
        "CCC": _q_record("CCC", "INITIATE_ON_BREAKOUT", "FRESH_ENTRY_TRIGGER"),
        "DDD": _q_record("DDD", "INITIATE_ON_BREAKOUT", "FRESH_ENTRY_TRIGGER"),
        "EEE": _q_record("EEE", "WAIT_FOR_CONFIRMATION", "BEARISH_BREADTH_NARROWS_FRESH_ENTRY", tactical_phase="BREAKOUT_SETUP"),
        "FFF": _q_record("FFF", "AVOID", "BEARISH_STRUCTURE_ADVERSE"),
        "GGG": _q_record("GGG", "INSUFFICIENT_CURRENT_RESEARCH", "MISSING_CURRENT_EVIDENCE", evidence_currency="NO_CURRENT_EVIDENCE"),
        "HHH": _q_record("HHH", "WAIT_FOR_CONFIRMATION", "FUNDAMENTAL_DETERIORATION_VETO_NO_NEW_ENTRY", fundamental_state="DETERIORATING"),
    }


def _q_integrated(records):
    artifact = {"contract_version": "integrated_investment_decision_product/v1", "session": _Q_SESSION, "records": records}
    artifact.update(_iid_owner.content_identity(artifact))
    return artifact


def _q_brief(integrated, *, previous=_Q_PREVIOUS, watch_changes=None, ordering=None):
    records = integrated["records"]
    ordering = ordering or {"ACTIONABLE_NOW": ["DDD", "CCC"], "EARLY_SETUPS": ["EEE", "AAA", "BBB", "HHH"],
                            "RISK_AVOID": ["FFF"], "INSUFFICIENT_RESEARCH": ["GGG"]}
    sets = {name: {"count": len(ordering.get(name, [])), "tickers": list(ordering.get(name, []))}
            for name in ("ACTIONABLE_NOW", "RETEST_CANDIDATES", "EARLY_SETUPS", "CONSTRUCTIVE_NO_NEW_ENTRY",
                         "EXTENDED_DO_NOT_CHASE", "HOLD_MANAGE", "RISK_AVOID", "INSUFFICIENT_RESEARCH")}
    brief = {
        "contract_version": _brief_owner.CONTRACT_VERSION, "schema_version": "1.0.0", "session": _Q_SESSION,
        "previous_qualified_session": previous,
        "source_artifact_identities": {"integrated_investment_decision_product": integrated["artifact_identity"]},
        "market_summary": {"market_regime": "MIXED_BREADTH", "is_defensive_or_weak_regime": False,
                           "research_action_posture_distribution": {"EARLY_WATCH": 1}},
        "opportunity_sets": {"ordering_method": "Ascending tuple sort (synthetic).", "authority_boundary": {"no_universal_score": True},
                             "set_counts": {name: payload["count"] for name, payload in sets.items()}, "sets": sets,
                             "highest_risk_names": [{"ticker": "FFF", "research_action_posture": "AVOID", "posture_condition_class": "BEARISH_STRUCTURE_ADVERSE"}]},
        "what_changed_today": {"availability": "AVAILABLE", "new_actionable_now": ["CCC"], "new_early_setups": ["AAA"],
                               "new_failed_breakouts": ["EEE"], "new_breakdowns": [], "names_becoming_extended": [],
                               "watchlist_posture_changes": watch_changes if watch_changes is not None else [
                                   {"ticker": "AAA", "current_decision_identity": records["AAA"]["decision_identity"],
                                    "previous_posture": "AVOID", "previous_posture_condition_class": "BEARISH_STRUCTURE_ADVERSE",
                                    "previous_research_policy_epoch": "v2", "current_research_policy_epoch": "v2",
                                    "transition": "AVOID_TO_RECOVERY_WATCH"}]},
        "watchlist": {"records": [
            {"ticker": ticker, "decision_identity": records[ticker]["decision_identity"], "posture_transition": label}
            for ticker, label in (("AAA", "AVOID_TO_RECOVERY_WATCH"), ("BBB", "POSTURE_UNCHANGED")) if ticker in records
        ]},
        "decision_transitions": {"transition_counts": {"AVOID_TO_RECOVERY_WATCH": 1}},
        "risk_summary": {"avoid_count": 1}, "comparison_metadata": {"comparison_session": previous},
        "coverage": {"universe_denominator": len(records)},
    }
    brief.update(_brief_owner.content_identity(brief))
    return brief


def _q_source(integrated, **kwargs):
    brief = _q_brief(integrated, **kwargs)
    return {"status": "AVAILABLE", "brief": brief, "binding": {
        "daily_research_session_operation_identity": "daily_research_session_operation:test",
        "daily_integrated_decision_brief_identity": brief["artifact_identity"],
        "integrated_investment_decision_product_identity": integrated["artifact_identity"],
        "previous_qualified_session": brief["previous_qualified_session"]}}


def _q_build(integrated, source, *, portfolio=None, excluded=frozenset(), owner_focus=None):
    return ac.build_artifact(
        session=_Q_SESSION, requested_at="2026-09-16T17:00:00", integrated_decision_artifact=integrated,
        owner_focus=owner_focus or {"owner_focus_tickers": ("AAA",), "broader_watchlist": ("AAA", "BBB", "HHH")},
        portfolio_aware_decision_artifact=portfolio, excluded_tickers=excluded,
        qualified_decision_surface_source=source,
    )


def test_qualified_surface_absent_by_default_keeps_the_existing_identity():
    integrated = _q_integrated(_q_records())
    baseline = ac.build_artifact(session=_Q_SESSION, requested_at="x", integrated_decision_artifact=integrated)
    assert "qualified_decision_surface" not in baseline
    again = ac.build_artifact(session=_Q_SESSION, requested_at="x", integrated_decision_artifact=integrated,
                              qualified_decision_surface_source=None)
    assert again["artifact_identity"] == baseline["artifact_identity"]


def test_qualified_surface_preserves_postures_and_never_relabels_early_watch():
    integrated = _q_integrated(_q_records())
    original = _copy.deepcopy(integrated)
    artifact = _q_build(integrated, _q_source(integrated))
    surface = artifact["qualified_decision_surface"]
    assert surface["status"] == "AVAILABLE"
    watch = {row["ticker"]: row for row in surface["watchlist"]}
    assert watch["AAA"]["research_action_posture"] == "EARLY_WATCH"
    assert watch["AAA"]["posture_condition_class"] == "EARLY_MONITOR_NO_TRIGGER"
    assert watch["AAA"]["action_remap"] == "WAIT_FOR_CONFIRMATION"  # remap vocabulary unchanged, posture kept beside it
    assert watch["BBB"]["research_action_posture"] == "WAIT_FOR_CONFIRMATION"
    text = ac.markdown(artifact)
    assert "**AAA** — EARLY_WATCH / EARLY_MONITOR_NO_TRIGGER" in text
    assert "posture EARLY_WATCH / EARLY_MONITOR_NO_TRIGGER" in text  # also in the legacy watchlist line
    assert integrated == original  # sealed inputs never mutated


def test_qualified_opportunities_follow_brief_order_counts_and_exclusions():
    integrated = _q_integrated(_q_records())
    artifact = _q_build(integrated, _q_source(integrated), excluded=frozenset({"BBB"}))
    surface = artifact["qualified_decision_surface"]
    now = surface["opportunities"]["research_now"]["ACTIONABLE_NOW"]
    assert [row["ticker"] for row in now["displayed"]] == ["DDD", "CCC"]  # Brief order, not alphabetical
    assert now["set_count"] == 2 and now["not_displayed_count"] == 0
    early = surface["opportunities"]["awaiting_confirmation"]["EARLY_SETUPS"]
    assert early["ordered_tickers"] == ["EEE", "AAA", "HHH"] and early["owner_excluded_count"] == 1
    assert [row["selection"] for row in early["displayed"]] == ["BRIEF_SET:EARLY_SETUPS#1", "BRIEF_SET:EARLY_SETUPS#2", "BRIEF_SET:EARLY_SETUPS#3"]
    assert surface["opportunities"]["context_set_counts"]["RISK_AVOID"] == 1
    assert surface["opportunities"]["context_set_counts"]["INSUFFICIENT_RESEARCH"] == 1
    assert surface["denominators"]["brief_set_counts"]["EARLY_SETUPS"] == 4


def test_qualified_display_limit_explains_omission():
    records = {f"T{i:02d}": _q_record(f"T{i:02d}", "INITIATE_ON_BREAKOUT", "FRESH_ENTRY_TRIGGER") for i in range(14)}
    integrated = _q_integrated(records)
    order = [f"T{i:02d}" for i in reversed(range(14))]
    surface = _q_build(integrated, _q_source(integrated, ordering={"ACTIONABLE_NOW": order}, watch_changes=[]))["qualified_decision_surface"]
    group = surface["opportunities"]["research_now"]["ACTIONABLE_NOW"]
    assert group["displayed_count"] == ac.QUALIFIED_DISPLAY_LIMIT and group["not_displayed_count"] == 4
    assert [row["ticker"] for row in group["displayed"]] == order[:10]
    assert group["ordered_tickers"] == order
    assert group["selection_rule"]["method"] == "FIRST_N_IN_PRODUCER_BRIEF_ORDER"


def test_qualified_transitions_and_their_unavailable_states():
    integrated = _q_integrated(_q_records())
    surface = _q_build(integrated, _q_source(integrated))["qualified_decision_surface"]
    watch = {row["ticker"]: row for row in surface["watchlist"]}
    assert watch["AAA"]["transition"]["status"] == "AVAILABLE"
    assert watch["AAA"]["transition"]["governed_transition_label"] == "AVOID_TO_RECOVERY_WATCH"
    assert watch["AAA"]["transition"]["previous_posture"] == "AVOID"
    assert watch["HHH"]["transition"]["status"] == "UNAVAILABLE_NOT_IN_PRODUCER_WATCHLIST"
    no_previous = _q_build(integrated, _q_source(integrated, previous=None))["qualified_decision_surface"]
    assert all(row["transition"]["status"] == "UNAVAILABLE" for row in no_previous["watchlist"])
    epoch = [{"ticker": "AAA", "current_decision_identity": integrated["records"]["AAA"]["decision_identity"],
              "previous_posture": "AVOID", "previous_research_policy_epoch": "v1", "current_research_policy_epoch": "v2"}]
    changed = _q_build(integrated, _q_source(integrated, watch_changes=epoch))["qualified_decision_surface"]
    assert {row["ticker"]: row for row in changed["watchlist"]}["AAA"]["transition"]["status"] == "NOT_COMPARABLE_POLICY_CHANGE"


def test_qualified_rows_retain_counter_thesis_uncertainty_and_withhold_unqualified_numbers():
    integrated = _q_integrated(_q_records())
    surface = _q_build(integrated, _q_source(integrated))["qualified_decision_surface"]
    rows = {row["ticker"]: row for group in surface["opportunities"].values() if isinstance(group, dict)
            for payload in group.values() if isinstance(payload, dict) for row in payload.get("displayed", [])}
    for ticker in ("CCC", "EEE", "HHH"):
        row = rows[ticker]
        assert row["counter_thesis"] == [f"{ticker}_COUNTER"]
        # No verified price basis in the fixture: the existing rule withholds levels and distances.
        assert row["trigger"]["trigger_level"] is None and row["trigger"]["distance_to_trigger_pct"] is None
        assert row["trigger"]["numeric_display_status"] == "WITHHELD_UNQUALIFIED_BOUNDARY"
        assert row["invalidation"]["invalidation_level"] is None
    assert rows["EEE"]["posture_condition_class"] == "BEARISH_BREADTH_NARROWS_FRESH_ENTRY"  # strong stock / weak breadth
    assert rows["HHH"]["posture_condition_class"] == "FUNDAMENTAL_DETERIORATION_VETO_NO_NEW_ENTRY"
    assert "EEE" in surface["today"]["what_changed"]["new_failed_breakouts"]
    text = ac.markdown(_q_build(integrated, _q_source(integrated)))
    assert "10.0" not in text.split("## QUALIFIED DECISION SURFACE")[1].split("## PORTFOLIO ACTIONS")[0]


def test_qualified_surface_has_no_score_probability_or_size_fields():
    integrated = _q_integrated(_q_records())
    blob = _json.dumps(_q_build(integrated, _q_source(integrated))["qualified_decision_surface"]).lower()
    for forbidden in ('"score"', '"probability"', '"target_price"', '"position_size"', '"expected_return"'):
        assert forbidden not in blob


def test_qualified_row_with_tampered_decision_identity_is_withheld_not_shown():
    records = _q_records()
    records["CCC"]["decision_identity"] = "decision:CCC:tampered"
    integrated = _q_integrated(records)
    surface = _q_build(integrated, _q_source(integrated))["qualified_decision_surface"]
    shown = [row["ticker"] for row in surface["opportunities"]["research_now"]["ACTIONABLE_NOW"]["displayed"]]
    assert shown == ["DDD"]
    assert {"ticker": "CCC", "selection": "BRIEF_SET:ACTIONABLE_NOW#2", "reason": "DECISION_IDENTITY_MISMATCH"} in surface["omitted_rows"]


def test_qualified_unavailable_source_is_explicit_and_reconstructs_nothing():
    integrated = _q_integrated(_q_records())
    artifact = _q_build(integrated, {"status": "UNAVAILABLE", "reason": "SEALED_BRIEF_IDENTITY_MISMATCH"})
    surface = artifact["qualified_decision_surface"]
    assert surface == {"contract_version": ac.QUALIFIED_DECISION_SURFACE_CONTRACT, "session": _Q_SESSION, "status": "UNAVAILABLE",
                       "reason": "SEALED_BRIEF_IDENTITY_MISMATCH", "fallback": "NO_RECONSTRUCTED_CLASSIFICATION_SUBSTITUTED"}
    assert "UNAVAILABLE — SEALED_BRIEF_IDENTITY_MISMATCH" in ac.markdown(artifact)


def test_qualified_holding_row_carries_portfolio_unit_truth():
    integrated = _q_integrated(_q_records())
    row = _portfolio_row("FFF", "HELD", posture="AVOID")
    row.update(current_weight=None, current_weight_status="UNAVAILABLE_MONETARY_UNIT_NOT_COMPARABLE",
               binding_constraint="NOT_EVALUABLE", binding_constraint_state="NOT_EVALUABLE", equity_sleeve_weight=0.4,
               monetary_unit_context={"portfolio_status": "NOT_COMPARABLE"})
    artifact = _q_build(integrated, _q_source(integrated), portfolio=_portfolio_artifact({"FFF": row}))
    holding = artifact["qualified_decision_surface"]["holdings"][0]
    assert holding["ticker"] == "FFF" and holding["action_remap"] == "EXIT_REVIEW"
    assert holding["portfolio"]["binding_constraint"] == "NOT_EVALUABLE"
    assert holding["portfolio"]["monetary_unit_status"] == "NOT_COMPARABLE"
    text = ac.markdown(artifact)
    assert "binding constraint: NOT_EVALUABLE, NOT_EVALUABLE" in text
    assert "NAV weight UNAVAILABLE_MONETARY_UNIT_NOT_COMPARABLE" in text


def _q_write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json.dumps(payload), encoding="utf-8")


def _q_tree(tmp_path, integrated, *, brief=None, manifest_iid=None, registry_status="COMPLETED_RETAINED_EVIDENCE"):
    brief = brief or _q_brief(integrated)
    operation = "daily_research_session_operation:abc"
    _q_write(tmp_path / "config" / "daily_research_session_input_registry.json",
             {"completed_sessions": {_Q_SESSION: {"status": registry_status, "trading_day_valid": True}}})
    ops = tmp_path / "operations-review"
    _q_write(ops / "canonical-daily-operation-v1" / _Q_SESSION / "op-1" / "daily_operation_record.json",
             {"session": _Q_SESSION, "daily_operation_state": "LOCAL_COMPLETE", "daily_producer_operation_identity": operation})
    directory = ops / "daily-research-session-operations-v1" / _Q_SESSION / "abc"
    _q_write(directory / "run_manifest.json", {"operation_identity": operation, "market_session": _Q_SESSION, "outputs": {
        "integrated_investment_decision_product": manifest_iid or integrated["artifact_identity"],
        "daily_integrated_decision_brief": brief["artifact_identity"]}})
    _q_write(directory / "daily_integrated_decision_brief_artifact.json", {
        "session": _Q_SESSION, "daily_operation_identity": operation,
        "integrated_investment_decision_product_identity": integrated["artifact_identity"],
        "daily_integrated_decision_brief": brief})
    return directory


def test_resolve_sealed_brief_binds_by_identity(tmp_path):
    integrated = _q_integrated(_q_records())
    _q_tree(tmp_path, integrated)
    source = ac.resolve_sealed_daily_brief(repo_root=tmp_path, evidence_root=tmp_path, session=_Q_SESSION,
                                           integrated_decision_artifact=integrated)
    assert source["status"] == "AVAILABLE"
    assert source["binding"]["integrated_investment_decision_product_identity"] == integrated["artifact_identity"]


@_pytest.mark.parametrize("fault, code", [
    ("registry", "SESSION_NOT_COMPLETED_RETAINED_EVIDENCE"),
    ("manifest_iid", "SEALED_OPERATION_INTEGRATED_DECISION_MISMATCH"),
    ("tamper", "SEALED_BRIEF_IDENTITY_MISMATCH"),
    ("duplicate", "SEALED_BRIEF_DUPLICATE_KEY"),
    ("nonfinite", "SEALED_BRIEF_NONFINITE_VALUE"),
    ("missing", "SEALED_BRIEF_MISSING"),
])
def test_resolve_sealed_brief_fails_closed(tmp_path, fault, code):
    integrated = _q_integrated(_q_records())
    directory = _q_tree(tmp_path, integrated, registry_status="PENDING" if fault == "registry" else "COMPLETED_RETAINED_EVIDENCE",
                        manifest_iid="integrated_investment_decision_product/v1:other" if fault == "manifest_iid" else None)
    target = directory / "daily_integrated_decision_brief_artifact.json"
    if fault == "tamper":
        payload = _json.loads(target.read_text(encoding="utf-8"))
        payload["daily_integrated_decision_brief"]["opportunity_sets"]["sets"]["ACTIONABLE_NOW"]["tickers"].reverse()
        target.write_text(_json.dumps(payload), encoding="utf-8")
    elif fault == "duplicate":
        target.write_text('{"session": "x", "session": "y"}', encoding="utf-8")
    elif fault == "nonfinite":
        target.write_text('{"session": NaN}', encoding="utf-8")
    elif fault == "missing":
        target.unlink()
    with _pytest.raises(ac.ActionCenterError, match=code):
        ac.resolve_sealed_daily_brief(repo_root=tmp_path, evidence_root=tmp_path, session=_Q_SESSION,
                                      integrated_decision_artifact=integrated)


def test_retained_resolver_loads_integrated_decision_once_and_degrades_soft(tmp_path, monkeypatch):
    integrated = _q_integrated(_q_records())
    _q_write(tmp_path / "operations-review" / "canonical-post-close-v1" / _Q_SESSION / "enrichment" / "integrated_investment_decision_product.json", integrated)
    calls = []
    original = ac._pad.load_integrated_decision_artifact
    monkeypatch.setattr(ac._pad, "load_integrated_decision_artifact", lambda root, session: calls.append(session) or original(root, session))
    monkeypatch.setattr(ac._private_portfolio_context, "portfolio_status", lambda portfolio_root=None: {"status": "NOT_IMPORTED"})
    monkeypatch.setattr(ac._owner_focus, "load_owner_research_focus", lambda: {"owner_focus_tickers": (), "broader_watchlist": ("AAA",)})
    artifact = ac.evaluate_from_retained_artifacts(repo_root=tmp_path, session=_Q_SESSION, requested_at="x")
    assert calls == [_Q_SESSION]
    assert artifact["qualified_decision_surface"]["status"] == "UNAVAILABLE"  # no sealed operation in this tree
    _q_tree(tmp_path, integrated)
    artifact = ac.evaluate_from_retained_artifacts(repo_root=tmp_path, session=_Q_SESSION, requested_at="x")
    assert artifact["qualified_decision_surface"]["status"] == "AVAILABLE"
    disabled = ac.evaluate_from_retained_artifacts(repo_root=tmp_path, session=_Q_SESSION, requested_at="x", qualified_decision_surface=False)
    assert "qualified_decision_surface" not in disabled


def test_retained_resolver_reads_evidence_from_the_workspace_retained_role(tmp_path, monkeypatch):
    producer, retained = tmp_path / "producer", tmp_path / "retained"
    integrated = _q_integrated(_q_records())
    _q_write(retained / "operations-review" / "canonical-post-close-v1" / _Q_SESSION / "enrichment" / "integrated_investment_decision_product.json", integrated)
    monkeypatch.setattr(ac, "retained_evidence_root", lambda root: retained)
    monkeypatch.setattr(ac._private_portfolio_context, "portfolio_status", lambda portfolio_root=None: {"status": "NOT_IMPORTED"})
    monkeypatch.setattr(ac._owner_focus, "load_owner_research_focus", lambda: {"owner_focus_tickers": (), "broader_watchlist": ()})
    artifact = ac.evaluate_from_retained_artifacts(repo_root=producer, requested_at="x")
    assert artifact["session"] == _Q_SESSION


# ── ACTION_CENTER_RETAINED_EVIDENCE_ROOT_SAFETY_V1 ────────────────────────────────────────────────

import json as _json_rr

import pytest as _pytest_rr
import runtime_paths as _runtime_paths


def _rr_profile(tmp_path):
    producer, retained = (tmp_path / "stock-core-private").resolve(), (tmp_path / "retained-evidence").resolve()
    return {"paths": {"producer": producer, "retained": retained}}


def _rr_write_iid(root, session=SESSION):
    path = root / "operations-review" / "canonical-post-close-v1" / session / "enrichment" / "integrated_investment_decision_product.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    artifact = _integrated_artifact({"AAA": _integrated_record("AAA", "EARLY_WATCH", as_of_session=session)})
    path.write_text(_json_rr.dumps(artifact), encoding="utf-8")


def _rr_isolate(monkeypatch, profile):
    monkeypatch.delenv(ac.RETAINED_EVIDENCE_ROOT_ENV, raising=False)
    monkeypatch.setattr(_runtime_paths, "workspace_profile", lambda **_: profile)
    monkeypatch.setattr(ac._private_portfolio_context, "portfolio_status", lambda portfolio_root=None: {"status": "NOT_IMPORTED"})
    monkeypatch.setattr(ac._owner_focus, "load_owner_research_focus", lambda: {"owner_focus_tickers": (), "broader_watchlist": ("AAA",)})


def test_retained_root_legacy_without_profile_is_the_checkout(tmp_path, monkeypatch):
    _rr_isolate(monkeypatch, None)
    assert ac.retained_evidence_root(tmp_path) == tmp_path
    _rr_write_iid(tmp_path)
    artifact = ac.evaluate_from_retained_artifacts(repo_root=tmp_path, requested_at="x")
    assert artifact["session"] == SESSION and artifact["watchlist"]["entries"][0]["evidence"]["research_action_posture"] == "EARLY_WATCH"


def test_retained_root_legacy_explicit_configured_root_matches_daily_environment_contract(tmp_path, monkeypatch):
    _rr_isolate(monkeypatch, None)
    other = tmp_path / "configured"
    monkeypatch.setenv(ac.RETAINED_EVIDENCE_ROOT_ENV, str(other))
    assert ac.retained_evidence_root(tmp_path / "checkout") == other.resolve()


def test_retained_root_qualified_profile_reads_the_retained_role_not_the_checkout(tmp_path, monkeypatch):
    profile = _rr_profile(tmp_path)
    _rr_isolate(monkeypatch, profile)
    producer, retained = profile["paths"]["producer"], profile["paths"]["retained"]
    producer.mkdir(parents=True)
    _rr_write_iid(retained)
    assert ac.retained_evidence_root(producer) == retained
    monkeypatch.setenv(ac.RETAINED_EVIDENCE_ROOT_ENV, str(retained))  # what run_workflow binds before phase 8
    artifact = ac.evaluate_from_retained_artifacts(repo_root=producer, requested_at="x")
    assert artifact["session"] == SESSION
    assert not (producer / "operations-review").exists()  # nothing copied into the checkout


@_pytest_rr.mark.parametrize("fault, code", [
    ("foreign_checkout", "ACTION_CENTER_REPO_ROOT_IS_NOT_THE_QUALIFIED_WORKSPACE_PRODUCER"),
    ("conflicting_env", "RETAINED_EVIDENCE_ROOT_CONFLICTS_WITH_QUALIFIED_WORKSPACE"),
])
def test_retained_root_conflicts_refuse(tmp_path, monkeypatch, fault, code):
    profile = _rr_profile(tmp_path)
    _rr_isolate(monkeypatch, profile)
    _rr_write_iid(tmp_path / "C-legacy")  # a stale legacy copy must never be used as a fallback
    root = tmp_path / "C-legacy" if fault == "foreign_checkout" else profile["paths"]["producer"]
    if fault == "conflicting_env":
        monkeypatch.setenv(ac.RETAINED_EVIDENCE_ROOT_ENV, str(tmp_path / "C-legacy"))
    with _pytest_rr.raises(ac.ActionCenterError, match=code):
        ac.evaluate_from_retained_artifacts(repo_root=root, requested_at="x")


def test_retained_root_unqualified_profile_refuses_before_any_read(tmp_path, monkeypatch):
    _rr_isolate(monkeypatch, None)
    def refused(**_):
        raise ValueError("WORKSPACE_PROFILE_UNQUALIFIED:workspace volume wrong/unavailable")
    monkeypatch.setattr(_runtime_paths, "workspace_profile", refused)
    _rr_write_iid(tmp_path)
    with _pytest_rr.raises(ValueError, match="WORKSPACE_PROFILE_UNQUALIFIED"):
        ac.evaluate_from_retained_artifacts(repo_root=tmp_path, requested_at="x")


def test_retained_root_missing_or_corrupt_integrated_decision_refuses(tmp_path, monkeypatch):
    profile = _rr_profile(tmp_path)
    _rr_isolate(monkeypatch, profile)
    with _pytest_rr.raises(FileNotFoundError):
        ac.evaluate_from_retained_artifacts(repo_root=profile["paths"]["producer"], session=SESSION, requested_at="x")
    path = profile["paths"]["retained"] / "operations-review" / "canonical-post-close-v1" / SESSION / "enrichment" / "integrated_investment_decision_product.json"
    path.parent.mkdir(parents=True)
    path.write_text("{truncated", encoding="utf-8")
    with _pytest_rr.raises(ValueError):
        ac.evaluate_from_retained_artifacts(repo_root=profile["paths"]["producer"], session=SESSION, requested_at="x")


def test_phase8_call_shape_reaches_the_resolver_unchanged():
    import ast
    from pathlib import Path as _P
    tree = ast.parse((_P(__file__).resolve().parents[1] / "tools" / "run_owner_daily.py").read_text(encoding="utf-8"))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "evaluate_from_retained_artifacts"]
    assert len(calls) == 1 and {kw.arg for kw in calls[0].keywords} == {"repo_root", "session", "requested_at"}
