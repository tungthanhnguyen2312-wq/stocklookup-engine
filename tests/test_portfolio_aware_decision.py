"""Synthetic-fixture tests for PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1.

No real private portfolio values appear anywhere in this file -- every account, position, and
policy figure below is fabricated for test purposes only.
"""
from __future__ import annotations

import pytest

import stocklookup_core.portfolio.portfolio_aware_decision as pad


DEFAULT_POLICY = {
    "risk_budget_per_investment_decision_to_nav": "0.01",
    "max_single_position_weight": "0.30",
    "max_sector_weight": "0.45",
    "max_gross_exposure_to_nav": "1.15",
    "max_margin_debt_to_nav": "0.15",
    "minimum_cash_reserve_to_nav": "0.05",
    "max_margin_rate_percent_for_new_leveraged_exposure": "15.0",
    "probe_risk_budget_multiplier": "0.50",
    "tactical_margin_holding_days": "30",
    "min_net_reward_risk_for_margin": "2.0",
    "strong_net_reward_risk_for_max_margin": "3.0",
    "max_financing_cost_fraction_of_gross_upside": "0.20",
}


def make_position(ticker, quantity, cost_basis=None, breakeven=None):
    return {
        "ticker": ticker,
        "current_quantity": str(quantity),
        "current_position_cost_basis_per_share": None if cost_basis is None else str(cost_basis),
        "current_position_cost_basis_method": "WEIGHTED_AVERAGE_CARRYING_COST" if cost_basis is not None else None,
        "lifetime_cash_recovery_breakeven": None if breakeven is None else str(breakeven),
        "lifetime_cash_recovery_breakeven_method": "LIFETIME_NET_CASH_OUTFLOW_PER_CURRENT_SHARE" if breakeven is not None else None,
        "position_episode_holding_days": 42,
    }


def make_snapshot(*, positions=None, account=None, policy=None, as_of_date="2026-09-08", investment_accounts_aggregate=None):
    account_fields = {
        "as_of_date": as_of_date, "currency": "VND",
        "cash_available": None, "cash_reserved": None, "margin_debt": None,
        "margin_available_minimum": None, "margin_available_maximum": None,
        "annual_margin_rate_percent": None, "accrued_margin_interest": None,
        "net_asset_value": None, "gross_market_value": None,
    }
    account_fields.update(account or {})
    effective_fields = dict(DEFAULT_POLICY)
    effective_fields.update(policy or {})
    return {
        "schema_version": "portfolio_snapshot_v1",
        "contract_version": "portfolio_snapshot/v1",
        "artifact_identity": "portfolio_snapshot:synthetic-test",
        "snapshot_as_of_date": as_of_date,
        "positions": positions or [],
        "account_snapshot": {"fields": account_fields},
        "portfolio_policy": {"effective_fields": effective_fields},
        "investment_accounts_portfolio_context": investment_accounts_aggregate or {"status": "NOT_PROVIDED", "totals": {}},
    }


def make_security_decision(ticker, posture, *, trigger_level=None, invalidation_level=None,
                            counter_thesis=None, material_uncertainties=None, as_of_session="2026-09-08", price_unit="VND"):
    # Synthetic boundaries explicitly declare the account unit (portfolio_monetary_unit_integrity/v1);
    # undeclared/research-unit cases are covered by tests/test_portfolio_aware_decision.py's unit section.
    unit_basis = {"price_unit": price_unit}
    return {
        "ticker": ticker, "as_of_session": as_of_session, "research_action_posture": posture,
        "trigger": {"trigger_level": trigger_level, "trigger_type": "STRUCTURAL" if trigger_level else "NO_TRIGGER",
                    "price_basis": dict(unit_basis)},
        "invalidation": {"invalidation_level": invalidation_level, "price_basis": dict(unit_basis)},
        "counter_thesis": counter_thesis or [], "material_uncertainties": material_uncertainties or [],
        "decision_identity": f"decision:{ticker}:test-{posture}",
    }


def decide(ticker, snapshot, decision, *, prices=None, sector_by_ticker=None, position_lanes=None,
           excluded_tickers=None, position_lane=None, reward_boundary=None, execution_capacity_envelope=None,
           price_units="VND"):
    state = pad.derive_portfolio_state(
        portfolio_snapshot=snapshot, prices=prices, sector_by_ticker=sector_by_ticker,
        position_lanes=position_lanes, excluded_tickers=excluded_tickers, price_units=price_units,
    )
    return pad.build_ticker_portfolio_aware_decision(
        ticker=ticker, portfolio_state=state, security_decision=decision, position_lane=position_lane,
        reward_boundary=reward_boundary, execution_capacity_envelope=execution_capacity_envelope,
    )


# ── 1. New position ─────────────────────────────────────────────────────────────

def test_01_new_position_sizes_a_fresh_add():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["position_state"] == "NOT_HELD"
    assert record["sizing_mode"] == "FULL_RISK_BUDGET"
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"
    assert record["portfolio_constraint_completeness"] == "FULL"
    assert record["portfolio_risk_quantity_ceiling"] == 200000  # 100e6*0.01/5
    assert record["binding_constraint"] == "NONE"
    assert record["execution_qualified_quantity_status"] == "NOT_QUALIFIED"
    assert record["execution_qualified_quantity"] is None
    assert record["portfolio_risk_sizing"]["portfolio_risk_quantity_ceiling"] == 200000


def test_01b_bound_capacity_is_combined_inside_existing_private_sizing_engine():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    capacity = {"state": "AVAILABLE", "capacity_shares_lot_rounded": 1200, "policy_identity": "policy:test",
                "artifact_identity": "execution_capacity_research_envelope:test", "reason_codes": []}
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"},
                    execution_capacity_envelope=capacity)
    envelope = record["research_size_envelope"]
    assert envelope["liquidity_cap_shares"] == 1200
    assert envelope["research_size_envelope_shares"] == 1200
    assert envelope["binding_constraint"] == "LIQUIDITY_CAP"
    assert envelope["completeness"] == "FULL"
    assert envelope["execution_qualified_quantity_status"] == "NOT_QUALIFIED"


# ── 2. Existing position with add room ──────────────────────────────────────────

def test_02_existing_position_with_room_still_sizes_the_add():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000, cost_basis=40)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("AAA", "ACCUMULATE_ON_RETEST", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, prices={"AAA": 48}, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["position_state"] == "HELD"
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"
    assert record["cost_basis_context"]["cost_basis_per_share"] == 40.0


# ── 3. Existing position above max weight -> signal valid, no add ──────────────

def test_03_existing_position_above_cap_is_review_not_sell():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000000, cost_basis=40)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("AAA", "ACCUMULATE_ON_RETEST", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, prices={"AAA": 40}, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["position_state"] == "HELD_ABOVE_POLICY_CAP"
    assert record["portfolio_action_research"] == "OVER_LIMIT_REVIEW"
    assert record["security_research_action_posture"] == "ACCUMULATE_ON_RETEST"  # thesis untouched
    assert "no_forced_liquidation" in record["authority_boundary"]
    assert record["authority_boundary"]["existing_exposure_above_cap_is_no_new_addition_not_an_automatic_sell"] is True


# ── 4. Sector cap ────────────────────────────────────────────────────────────────

def test_04_sector_cap_blocks_the_add():
    snapshot = make_snapshot(
        positions=[make_position("BBB", 1000000)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide(
        "AAA", snapshot, decision, prices={"BBB": 50, "AAA": 50},
        sector_by_ticker={"AAA": "TECHNOLOGY", "BBB": "TECHNOLOGY"},
    )
    assert record["sector_constraint"]["status"] == "LIMIT_BREACH"
    assert record["portfolio_action_research"] == "NO_ADD"
    assert record["binding_constraint"] == "SECTOR"


# ── 5. Insufficient cash ─────────────────────────────────────────────────────────

def test_05_insufficient_cash_reserve_blocks_the_add():
    snapshot = make_snapshot(account={"cash_available": "1000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["cash_reserve_constraint"]["status"] == "LIMIT_BREACH"
    assert record["portfolio_action_research"] == "NO_ADD"
    assert record["binding_constraint"] == "CASH_RESERVE"


# ── 6. Probe with half risk budget ──────────────────────────────────────────────

def test_06_probe_uses_half_the_normal_risk_budget():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    full_decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    probe_decision = make_security_decision("BBB", "EARLY_WATCH", trigger_level=100, invalidation_level=90)
    full_record = decide("AAA", snapshot, full_decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    probe_record = decide("BBB", snapshot, probe_decision, sector_by_ticker={"BBB": "TECHNOLOGY"})
    assert full_record["sizing_mode"] == "FULL_RISK_BUDGET"
    assert probe_record["sizing_mode"] == "PROBE_RISK_BUDGET"
    assert probe_record["portfolio_action_research"] == "PROBE_WITHIN_RISK_CEILING"
    assert probe_record["portfolio_risk_quantity_ceiling"] == full_record["portfolio_risk_quantity_ceiling"] // 2
    assert probe_record["portfolio_risk_sizing"]["probe_risk_budget_multiplier_applied"] == 0.5


def test_06b_probe_is_never_manufactured_from_a_non_early_watch_posture():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "WAIT_FOR_CONFIRMATION", trigger_level=100, invalidation_level=90)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["sizing_mode"] == "NOT_APPLICABLE"
    assert record["portfolio_action_research"] == "NO_ADD"


def test_06c_probe_requires_a_deterministic_invalidation_not_just_the_posture():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "EARLY_WATCH", trigger_level=100, invalidation_level=None)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["sizing_mode"] == "NOT_APPLICABLE"


# ── 7. Invalidation missing ─────────────────────────────────────────────────────

def test_07_missing_invalidation_blocks_sizing_not_the_whole_decision():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=None)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["risk_sizing_status"] == "UNAVAILABLE_MISSING_INVALIDATION"
    assert record["portfolio_action_research"] == "ADD_ELIGIBLE_SIZING_UNAVAILABLE"
    assert record["portfolio_risk_quantity_ceiling"] is None


# ── 8. Cash-only tactical trade ──────────────────────────────────────────────────

def test_08_cash_only_tactical_trade_has_no_margin_capacity_needed():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["cash_funding_capacity"]["status"] == "AVAILABLE"
    assert record["cash_funding_capacity"]["max_cash_fundable_quantity"] >= record["portfolio_risk_quantity_ceiling"]
    assert record["margin_economics"]["status"] == "NOT_EVALUATED"
    assert record["margin_economics"]["reason_code"] == "NO_QUALIFIED_UPSIDE_OR_REWARD_BASIS_UPSTREAM"


# ── 9. Margin below economic hurdle -> NO_MARGIN ────────────────────────────────

def test_09_margin_below_economic_hurdle_is_no_margin():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "100000000",
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "13.5",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    # gross upside 3/share vs downside 5/share -> net R/R well under 2.0 even before financing cost.
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"}, reward_boundary=53.0)
    me = record["margin_economics"]
    assert me["status"] == "EVALUATED"
    assert me["margin_research_band"] == "NO_MARGIN"
    assert me["reason_code"] == "BELOW_MIN_NET_REWARD_RISK_ECONOMICS"
    assert me["research_capacity"]["final_margin_research_capacity_quantity"] == 0


# ── 10. MIN margin band ──────────────────────────────────────────────────────────

def test_10_min_margin_band_at_exactly_the_qualifying_threshold():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "1000000000",
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "0",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    # No financing cost (rate 0): net R/R = gross_upside/downside = 20/10 = 2.0 exactly.
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"}, reward_boundary=120.0)
    me = record["margin_economics"]
    assert me["status"] == "EVALUATED"
    assert abs(me["calculation"]["net_reward_risk"] - 2.0) < 1e-6
    assert me["margin_research_band"] == "INTERPOLATED_MIN_TO_MAX"
    assert me["research_capacity"]["capacity_before_portfolio_caps_notional"] == 10000000.0


# ── 11. Interpolation MIN -> MAX ─────────────────────────────────────────────────

def test_11_interpolated_margin_band_between_min_and_max():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "1000000000",
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "0",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    # net R/R = 25/10 = 2.5 -> halfway between 2.0 and 3.0.
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"}, reward_boundary=125.0)
    me = record["margin_economics"]
    assert me["margin_research_band"] == "INTERPOLATED_MIN_TO_MAX"
    assert abs(me["research_capacity"]["capacity_before_portfolio_caps_notional"] - 30000000.0) < 1.0


# ── 12. MAX band ──────────────────────────────────────────────────────────────────

def test_12_max_band_for_strong_economics():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "1000000000",
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "0",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    # net R/R = 40/10 = 4.0 -> strong, clamps to MAX.
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"}, reward_boundary=140.0)
    me = record["margin_economics"]
    assert me["margin_research_band"] == "MAX_BAND"
    assert me["research_capacity"]["capacity_before_portfolio_caps_notional"] == 50000000.0


# ── 13. Financing cost makes a formerly attractive trade ineligible ────────────

def test_13_financing_cost_disqualifies_a_high_rate_trade():
    low_rate_snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "1000000000",
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "0",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    # gross upside 25/share vs downside 10/share -> net R/R 2.5 at zero financing cost: qualifies.
    low_rate_record = decide("AAA", low_rate_snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"}, reward_boundary=125.0)
    assert low_rate_record["margin_economics"]["margin_research_band"] in ("INTERPOLATED_MIN_TO_MAX", "MAX_BAND")

    high_rate_snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "1000000000",
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "180",  # extreme rate: financing cost swallows the gross upside.
    })
    high_rate_record = decide("AAA", high_rate_snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"}, reward_boundary=125.0)
    me = high_rate_record["margin_economics"]
    assert me["margin_research_band"] == "NO_MARGIN"
    assert me["reason_code"] in ("FINANCING_COST_EXCEEDS_POLICY_MAX_FRACTION_OF_GROSS_UPSIDE", "BELOW_MIN_NET_REWARD_RISK_ECONOMICS")
    assert me["research_capacity"]["final_margin_research_capacity_quantity"] == 0


# ── 14. Max-margin-debt cap ───────────────────────────────────────────────────────

def test_14_margin_debt_cap_zeroes_out_margin_research_capacity():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "1000000000",
        "margin_debt": "150000000",  # already at the 15% NAV cap.
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "0",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"}, reward_boundary=140.0)
    assert record["margin_debt_constraint"]["status"] in ("AT_LIMIT", "LIMIT_BREACH")
    me = record["margin_economics"]
    assert me["research_capacity"]["final_margin_research_capacity_quantity"] == 0
    assert "MARGIN_DEBT" in me["research_capacity"]["capped_by"]


# ── 15. Gross exposure cap ────────────────────────────────────────────────────────

def test_15_gross_exposure_cap_blocks_the_add():
    snapshot = make_snapshot(
        positions=[make_position("BBB", 2400000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide(
        "AAA", snapshot, decision, prices={"BBB": 50, "AAA": 50},
        sector_by_ticker={"AAA": "TECHNOLOGY", "BBB": "INDUSTRIALS"},
    )
    assert record["gross_exposure_constraint"]["status"] == "LIMIT_BREACH"
    assert record["portfolio_action_research"] == "NO_ADD"
    assert record["binding_constraint"] == "GROSS_EXPOSURE"


# ── 16. Excluded position does not affect active workflow ──────────────────────

def test_16_excluded_position_is_inactive_and_does_not_count_toward_exposure():
    snapshot = make_snapshot(
        positions=[make_position("BBB", 9000)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    decision_bbb = make_security_decision("BBB", "HOLD")
    decision_aaa = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    excluded_record = decide(
        "BBB", snapshot, decision_bbb, prices={"BBB": 50}, sector_by_ticker={"BBB": "TECHNOLOGY"},
        excluded_tickers=["BBB"],
    )
    assert excluded_record["position_state"] == "EXCLUDED_INACTIVE"
    assert excluded_record["portfolio_action_research"] == "EXCLUDED_FROM_ACTIVE_PORTFOLIO"

    unrelated_record = decide(
        "AAA", snapshot, decision_aaa, prices={"BBB": 50, "AAA": 50},
        sector_by_ticker={"AAA": "TECHNOLOGY", "BBB": "TECHNOLOGY"}, excluded_tickers=["BBB"],
    )
    # With BBB excluded, its 4.5B VND sector exposure no longer counts against AAA's sector cap.
    assert unrelated_record["sector_constraint"]["status"] == "WITHIN_LIMIT"
    assert unrelated_record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"


# ── 16b. Reconciliation-blocked current position is neither HELD nor NOT_HELD ──

def test_16b_current_position_unresolved_never_reads_as_held_or_sizes_new_exposure():
    unresolved_position = make_position("BBB", 0)
    unresolved_position["current_quantity"] = None
    unresolved_position["current_position_status"] = "CURRENT_POSITION_UNRESOLVED"
    snapshot = make_snapshot(
        positions=[unresolved_position],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("BBB", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("BBB", snapshot, decision, prices={"BBB": 50}, sector_by_ticker={"BBB": "TECHNOLOGY"})

    assert record["position_state"] == "CURRENT_POSITION_UNRESOLVED"
    assert record["current_quantity"] == 0.0
    assert record["current_position_status"] == "CURRENT_POSITION_UNRESOLVED"
    assert record["current_weight"] is None
    assert record["current_weight_status"] == "UNAVAILABLE_CURRENT_POSITION_UNRESOLVED"
    # Never sized as a new add or a probe despite an otherwise add-eligible posture -- an unknown
    # current holding must not be compounded by a fresh sizing decision either.
    assert record["sizing_mode"] == "NOT_APPLICABLE"
    assert record["portfolio_action_research"] == "CURRENT_POSITION_UNRESOLVED_REVIEW_NEEDED"
    assert record["binding_constraint"] == "NONE"


def test_16c_unresolved_position_excluded_from_active_position_count_and_gross_exposure():
    unresolved_position = make_position("BBB", 0)
    unresolved_position["current_quantity"] = None
    unresolved_position["current_position_status"] = "CURRENT_POSITION_UNRESOLVED"
    confirmed_position = make_position("AAA", 1000, cost_basis=40)
    snapshot = make_snapshot(
        positions=[unresolved_position, confirmed_position],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    integrated_decision_artifact = {
        "session": "2026-09-08",
        "records": {
            "AAA": make_security_decision("AAA", "HOLD"),
            "BBB": make_security_decision("BBB", "HOLD"),
        },
    }
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"AAA": 40, "BBB": 50}, price_units="VND", sector_by_ticker={"AAA": "TECHNOLOGY", "BBB": "TECHNOLOGY"})
    # A reconciliation-unresolved position never contributes a market value to gross exposure.
    assert state["positions"]["BBB"]["current_market_value"] is None
    artifact = pad.build_artifact(session="2026-09-08", requested_at="2026-09-08T00:00:00", portfolio_state=state, integrated_decision_artifact=integrated_decision_artifact)
    assert artifact["coverage"]["active_position_count"] == 1


# ── 17. No execution qualification when liquidity authority is absent ──────────

def test_17_execution_qualified_quantity_is_always_not_qualified():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    for posture in ("INITIATE_ON_BREAKOUT", "EARLY_WATCH", "HOLD", "AVOID"):
        decision = make_security_decision("AAA", posture, trigger_level=50, invalidation_level=45)
        record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
        assert record["execution_qualified_quantity"] is None
        assert record["execution_qualified_quantity_status"] == "NOT_QUALIFIED"
        assert record["authority_boundary"]["is_actionable"] is False


# ── 18. Deterministic / idempotent private artifacts ────────────────────────────

def test_18_artifact_is_deterministic_and_idempotent():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000, cost_basis=40)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"AAA": 48}, price_units="VND", sector_by_ticker={"AAA": "TECHNOLOGY"})
    integrated = {
        "artifact_identity": "integrated_investment_decision_product:test",
        "records": {"AAA": make_security_decision("AAA", "ACCUMULATE_ON_RETEST", trigger_level=50, invalidation_level=45)},
    }
    first = pad.build_artifact(session="2026-09-08", requested_at="2026-09-08T00:00:00", portfolio_state=state, integrated_decision_artifact=integrated)
    second = pad.build_artifact(session="2026-09-08", requested_at="2026-09-08T00:00:00", portfolio_state=state, integrated_decision_artifact=integrated)
    assert first["artifact_identity"] == second["artifact_identity"]
    assert first["records"]["AAA"]["portfolio_decision_identity"] == second["records"]["AAA"]["portfolio_decision_identity"]


def test_18b_public_console_summary_has_no_private_values():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000, cost_basis=40)],
        account={"cash_available": "50000000", "net_asset_value": "100000000", "margin_debt": "1000000"},
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"AAA": 48}, price_units="VND", sector_by_ticker={"AAA": "TECHNOLOGY"})
    integrated = {
        "artifact_identity": "integrated_investment_decision_product:test",
        "records": {"AAA": make_security_decision("AAA", "ACCUMULATE_ON_RETEST", trigger_level=50, invalidation_level=45)},
    }
    artifact = pad.build_artifact(session="2026-09-08", requested_at="2026-09-08T00:00:00", portfolio_state=state, integrated_decision_artifact=integrated)
    summary = pad.public_console_summary(artifact)
    forbidden_keys = {
        "current_quantity", "current_weight", "cost_basis_per_share", "cash_available",
        "margin_debt", "net_asset_value", "entry_reference_price", "portfolio_risk_quantity_ceiling",
    }
    assert forbidden_keys.isdisjoint(summary.keys())
    blob = str(summary)
    # Distinctive private magnitudes (unlikely to coincidentally appear inside an unrelated
    # sha256 hex digest) must never leak into the console-safe summary.
    for forbidden in ("50000000", "1000000"):
        assert forbidden not in blob


# ── Portfolio-fit adapter (unwired demonstration) ───────────────────────────────

def test_19_portfolio_fit_adapter_reflects_concentration_and_sector_overlap():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"AAA": 40}, price_units="VND", sector_by_ticker={"AAA": "TECHNOLOGY"})
    fit = pad.project_portfolio_fit_for_integrated_decision(state, "AAA")
    assert fit["status"] == "AVAILABLE"
    assert fit["is_held"] is True
    assert fit["concentration_flag"] is True


def test_20_not_provided_portfolio_state_is_honest_not_a_forced_wait():
    state = pad.derive_portfolio_state(portfolio_snapshot=None)
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = pad.build_ticker_portfolio_aware_decision(ticker="AAA", portfolio_state=state, security_decision=decision)
    assert record["portfolio_action_research"] == "NOT_EVALUATED"
    # The security's own posture is preserved untouched even with no private state.
    assert record["security_research_action_posture"] == "INITIATE_ON_BREAKOUT"
    assert record["margin_economics"]["status"] == "NOT_APPLICABLE"


# ── 21. Bounded, optional EMPIRICAL_SETUP_OUTCOME_CALIBRATION_V1 research hook ──────────────

def test_21_empirical_reward_context_defaults_to_not_applicable():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["empirical_reward_context"]["status"] == "NOT_APPLICABLE"


def test_21b_empirical_reward_context_attaches_without_changing_execution_or_margin_authority():
    import stocklookup_core.decision.empirical_setup_outcome_calibration as calib

    observations = [
        {
            "ticker": f"T{ticker}", "t0_session": f"2026-01-{session + 1:02d}",
            "research_action_posture_at_t0": "INITIATE_ON_BREAKOUT", "tactical_structure_state_at_t0": "INSUFFICIENT_HISTORY",
            "invalidation_method_at_t0": "CONFIRMED_SWING_LEVEL_OR_SUPPORT_FALLBACK", "market_regime_at_t0": "NEUTRAL_MIXED",
            "r_multiple_denominator_status": "AVAILABLE",
            "horizons": {name: {
                "required_completed_future_sessions": sessions, "status": "MATURE", "maturation_state": "MATURED",
                "forward_return": 0.05, "mfe_close_proxy": 0.05, "mae_close_proxy": -0.02,
                "close_path_semantics": "CLOSE_ONLY_NOT_INTRADAY_MFE_MAE", "r_multiple": 0.5, "r_multiple_status": "AVAILABLE",
            } for name, sessions in calib.HORIZONS.items()},
            "invalidation": {"status": "NOT_SATISFIED_YET", "hit": False, "event_session": None, "sessions_to_invalidation": None, "condition_identity": None},
            "target": {"status": calib.NOT_EVALUATED, "hit": None, "event_session": None, "sessions_to_target": None, "reason": "TEST"},
            "target_invalidation_ordering": calib.NOT_EVALUATED,
            "observation_identity": f"empirical_setup_observation:test:{ticker}:{session}",
            "authority_boundary": {"no_retroactive_t0_reconstruction": True},
            "t0_decision_identity": f"decision:{ticker}:{session}",
            "source_type": "QUALIFIED_LEGACY_INTEGRATED_T0", "t0_source_artifact_identity": f"source:{session}",
            "t0_contract_versions": {"integrated_decision_contract": "integrated_investment_decision_product/v1", "research_action_policy_version": "v1", "fundamental_policy_version": "test/v1"},
            "feature_versions_at_t0": {"TACTICAL": "test_tactical/v1"},
        }
        for session in range(10) for ticker in range(5)
    ]
    calibration_artifact = {"artifact_identity": "test-calibration", "cohorts": calib.aggregate_cohorts(observations)}

    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    decision["market_structure_state"] = "INSUFFICIENT_HISTORY"
    decision["invalidation"]["invalidation_method"] = "CONFIRMED_SWING_LEVEL_OR_SUPPORT_FALLBACK"
    without_hook = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, sector_by_ticker={"AAA": "TECHNOLOGY"})
    with_hook = pad.build_ticker_portfolio_aware_decision(
        ticker="AAA", portfolio_state=state, security_decision=decision, calibration_artifact=calibration_artifact,
    )

    assert with_hook["empirical_reward_context"]["status"] == "AVAILABLE"
    assert with_hook["empirical_reward_context"]["authority_boundary"]["is_not_execution_authority"] is True
    # Execution/margin authority and sizing are byte-identical whether or not the hook fires.
    assert with_hook["execution_qualified_quantity"] == without_hook["execution_qualified_quantity"]
    assert with_hook["execution_qualified_quantity_status"] == without_hook["execution_qualified_quantity_status"]
    assert with_hook["margin_economics"]["status"] == without_hook["margin_economics"]["status"]
    assert with_hook["portfolio_risk_quantity_ceiling"] == without_hook["portfolio_risk_quantity_ceiling"]
    assert with_hook["portfolio_action_research"] == without_hook["portfolio_action_research"]


# ── PRIVATE_MULTI_BROKER_INVESTMENT_ACCOUNT_CONTEXT_V1 ───────────────────────────────────────

def test_qualified_multi_account_aggregate_sources_nav_cash_and_margin_debt():
    """A fully qualified (AGGREGATED) multi-account aggregate sources cash/NAV/margin-debt in
    preference to the single legacy account_snapshot fields -- with no change to policy bands."""
    snapshot = make_snapshot(
        account={"cash_available": "1", "net_asset_value": "1", "margin_debt": "1"},  # legacy figures a qualified aggregate must override
        investment_accounts_aggregate={
            "status": "AGGREGATED",
            "artifact_identity": "investment_accounts_portfolio_context:test",
            "totals": {"total_broker_cash": "300000000", "total_reserved_cash": None, "total_margin_debt": "10000000", "total_broker_reported_nav": "500000000"},
        },
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot)

    assert state["cash_available"] == 300000000.0
    assert state["margin_debt"] == 10000000.0
    assert state["effective_nav"] == 500000000.0
    assert state["nav_basis"] == "NAV_BROKER_REPORTED"
    assert state["investment_accounts_aggregate_status"] == "AGGREGATED"
    assert state["source_identities"]["investment_accounts_portfolio_context_identity"] == "investment_accounts_portfolio_context:test"


def test_unqualified_multi_account_aggregate_falls_back_to_legacy_single_account():
    """A mismatched/partial aggregate must never override the legacy single-account fields --
    this is the common case for every pre-existing single-account workbook."""
    snapshot = make_snapshot(
        account={"cash_available": "100000000", "net_asset_value": "100000000", "margin_debt": "5000000"},
        investment_accounts_aggregate={
            "status": "PARTIAL_MULTI_ACCOUNT_MISMATCH",
            "totals": {"total_broker_cash": None, "total_margin_debt": None, "total_broker_reported_nav": None},
        },
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot)

    assert state["cash_available"] == 100000000.0
    assert state["margin_debt"] == 5000000.0
    assert state["effective_nav"] == 100000000.0
    assert state["investment_accounts_aggregate_status"] == "PARTIAL_MULTI_ACCOUNT_MISMATCH"


def test_no_investment_accounts_context_behaves_exactly_as_before():
    """A snapshot produced before this milestone (no `investment_accounts_portfolio_context` key
    at all) must derive portfolio state identically -- pure backward compatibility."""
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    del snapshot["investment_accounts_portfolio_context"]
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot)

    assert state["cash_available"] == 100000000.0
    assert state["effective_nav"] == 100000000.0
    assert state["investment_accounts_aggregate_status"] == "NOT_PROVIDED"


# ── PORTFOLIO_MONETARY_UNIT_INTEGRITY_V1 ─────────────────────────────────────────────────────
# Synthetic research-unit fixtures shaped like the retained 2026-10-16 defect: closes quoted in a
# source-native research unit (~1/1000 of VND) multiplied into a VND NAV. None of these figures is a
# real holding; the shape (not the values) is what the regression guards.

RESEARCH_UNIT = "UNVERIFIED_RESEARCH_PRICE"
SESSION_UNIT = "2026-10-16"


def _research_marks(prices, *, unit=RESEARCH_UNIT, session=SESSION_UNIT, basis="ADJUSTED_RETROSPECTIVE", identity="descriptive:test"):
    return {ticker: {"value": value, "price_unit": unit, "price_basis": basis, "source_artifact_identity": identity,
                     "session": session} for ticker, value in prices.items()}


def _unit_snapshot(*, positions, account=None, aggregate=None, as_of_date=SESSION_UNIT):
    return make_snapshot(positions=positions, account=account, as_of_date=as_of_date, investment_accounts_aggregate=aggregate)


def _held_snapshot(**overrides):
    account = {"cash_available": "260000000", "net_asset_value": "1000000000", "margin_debt": "0"}
    account.update(overrides.pop("account", {}))
    positions = overrides.pop("positions", [make_position("AAA", 13000), make_position("BBB", 9000), make_position("CCC", 8000)])
    return _unit_snapshot(positions=positions, account=account, **overrides)


_DEFECT_PRICES = {"AAA": 20.9, "BBB": 19.45, "CCC": 21.0}


def _research_decision(ticker, posture, **kwargs):
    return make_security_decision(ticker, posture, price_unit=RESEARCH_UNIT, **kwargs)


def test_unit_01_undeclared_or_research_unit_price_never_becomes_a_nav_weight():
    snapshot = _held_snapshot()
    for state in (pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices=_DEFECT_PRICES),
                  pad.derive_portfolio_state(portfolio_snapshot=snapshot, price_marks=_research_marks(_DEFECT_PRICES))):
        integrity = state["monetary_unit_integrity"]
        assert integrity["status"] == pad.UNIT_STATUS_NOT_COMPARABLE
        assert integrity["account_monetary_unit"] == "VND"
        for ticker in ("AAA", "BBB", "CCC"):
            position = state["positions"][ticker]
            assert position["current_market_value"] is None
            assert position["current_weight"] is None
            assert position["current_weight_status"] == pad.WEIGHT_STATUS_UNIT_NOT_COMPARABLE
            # The unit-free equity-sleeve mix survives.
            assert position["equity_sleeve_weight"] is not None
        assert abs(sum(state["positions"][t]["equity_sleeve_weight"] for t in ("AAA", "BBB", "CCC")) - 1.0) < 1e-12
        assert state["sector_weights"] == {} and state["gross_exposure_weight"] is None
        assert state["exposure_status"] == pad.WEIGHT_STATUS_UNIT_NOT_COMPARABLE
        assert state["nav_reconciliation"] is None  # no computed NAV from research-unit values


def test_unit_02_explicit_account_unit_prices_keep_existing_nav_math():
    snapshot = _held_snapshot()
    vnd_prices = {ticker: value * 1000 for ticker, value in _DEFECT_PRICES.items()}  # a source that itself declares VND
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, price_marks=_research_marks(vnd_prices, unit="VND"))
    assert state["monetary_unit_integrity"]["status"] == pad.UNIT_STATUS_VERIFIED
    assert state["positions"]["AAA"]["current_weight"] == pytest.approx(13000 * 20900 / 1e9)
    assert state["positions"]["AAA"]["current_market_value_method"] == pad.MARKET_VALUE_METHOD_VERIFIED
    assert state["exposure_status"] == "AVAILABLE"


def test_unit_03_explicit_incompatible_unit_is_not_comparable():
    snapshot = _held_snapshot()
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, price_marks=_research_marks(_DEFECT_PRICES, unit="USD"))
    assert state["monetary_unit_integrity"]["status"] == pad.UNIT_STATUS_NOT_COMPARABLE
    assert "PRICE_UNIT_NOT_ACCOUNT_UNIT:USD" in state["monetary_unit_integrity"]["reason_codes"]
    mixed = dict(_research_marks({"AAA": 20900.0}, unit="VND"), **_research_marks({"BBB": 19.45, "CCC": 21.0}))
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, price_marks=mixed)
    assert state["monetary_unit_integrity"]["status"] == pad.UNIT_STATUS_NOT_COMPARABLE
    assert all(state["positions"][t]["current_weight"] is None for t in ("BBB", "CCC"))
    # Mixed sources cannot form one relative sleeve either.
    assert state["monetary_unit_integrity"]["equity_sleeve"]["status"] == "UNAVAILABLE"


def _anchored_snapshot(*, anchor="740000000", anchor_as_of=SESSION_UNIT, nav="1000000000", receivables="0", positions=None):
    aggregate = {
        "status": "AGGREGATED", "artifact_identity": "investment_accounts_portfolio_context:test",
        "as_of_dates": {"ACCOUNT_1": anchor_as_of, "ACCOUNT_2": anchor_as_of},
        "totals": {"total_broker_cash": "260000000", "total_reserved_cash": None, "total_margin_debt": "0",
                   "total_broker_reported_nav": nav, "total_broker_reported_securities_market_value": anchor,
                   "total_receivables": receivables},
    }
    return _held_snapshot(aggregate=aggregate, positions=positions or [make_position("AAA", 13000), make_position("BBB", 9000), make_position("CCC", 8000)])


def test_unit_04_stale_or_mismatched_owner_anchor_is_refused():
    stale = pad.derive_portfolio_state(portfolio_snapshot=_anchored_snapshot(anchor_as_of="2026-10-15"),
                                       price_marks=_research_marks(_DEFECT_PRICES))
    assert stale["monetary_unit_integrity"]["status"] == pad.UNIT_STATUS_NOT_COMPARABLE
    assert "OWNER_ANCHOR_NOT_SAME_SESSION" in stale["monetary_unit_integrity"]["reason_codes"]
    mismatch = pad.derive_portfolio_state(portfolio_snapshot=_anchored_snapshot(anchor="300000000"),
                                          price_marks=_research_marks(_DEFECT_PRICES))
    assert "OWNER_ANCHOR_NAV_IDENTITY_MISMATCH" in mismatch["monetary_unit_integrity"]["reason_codes"]
    assert all(mismatch["positions"][t]["current_weight"] is None for t in ("AAA", "BBB", "CCC"))
    absent = pad.derive_portfolio_state(portfolio_snapshot=_anchored_snapshot(anchor=None), price_marks=_research_marks(_DEFECT_PRICES))
    assert "OWNER_ANCHOR_ABSENT" in absent["monetary_unit_integrity"]["reason_codes"]


def test_unit_05_qualified_same_session_anchor_scales_the_sleeve_as_a_derived_proxy_only():
    state = pad.derive_portfolio_state(portfolio_snapshot=_anchored_snapshot(), price_marks=_research_marks(_DEFECT_PRICES))
    integrity = state["monetary_unit_integrity"]
    assert integrity["status"] == pad.UNIT_STATUS_OWNER_ANCHORED
    assert integrity["owner_market_value_anchor"]["nav_identity"]["status"] == "RECONCILED"
    weights = {t: state["positions"][t]["current_weight"] for t in ("AAA", "BBB", "CCC")}
    assert sum(weights.values()) == pytest.approx(0.74)
    for t in weights:
        assert weights[t] == pytest.approx(state["positions"][t]["equity_sleeve_weight"] * 0.74)
        assert state["positions"][t]["current_weight_status"] == pad.WEIGHT_STATUS_OWNER_ANCHORED
    assert state["exposure_status"] == pad.WEIGHT_STATUS_OWNER_ANCHORED
    # The anchor scales weights only: research-unit entry prices still cannot become share counts.
    decision = _research_decision("AAA", "ACCUMULATE_ON_RETEST", trigger_level=21.5, invalidation_level=19.8)
    record = pad.build_ticker_portfolio_aware_decision(ticker="AAA", portfolio_state=state, security_decision=decision)
    assert record["single_position_constraint"]["status"] == "LIMIT_BREACH"  # ~0.336 > 0.30 policy cap
    assert record["single_position_constraint"]["weight_basis"] == "OWNER_ANCHORED_DERIVED_PROXY"
    assert record["position_state"] == "HELD_ABOVE_POLICY_CAP"
    assert record["portfolio_action_research"] == "OVER_LIMIT_REVIEW"
    assert record["single_position_constraint"]["remaining_quantity"] is None
    assert record["research_size_envelope"]["research_size_envelope_shares"] is None
    assert record["monetary_unit_context"]["share_quantity_status"] == "BLOCKED_MONETARY_UNITS_NOT_EXPLICITLY_COMPARABLE"


def test_unit_06_missing_unresolved_or_excluded_positions_never_hide_exposure():
    unresolved = make_position("DDD", 0)
    unresolved["current_quantity"] = None
    unresolved["current_position_status"] = "CURRENT_POSITION_UNRESOLVED"
    with_unresolved = _anchored_snapshot(positions=[make_position("AAA", 13000), make_position("BBB", 9000), unresolved])
    state = pad.derive_portfolio_state(portfolio_snapshot=with_unresolved, price_marks=_research_marks(_DEFECT_PRICES))
    assert "UNRESOLVED_POSITION_BLOCKS_OWNER_ANCHOR" in state["monetary_unit_integrity"]["reason_codes"]
    assert state["exposure_status"] == "UNAVAILABLE_CURRENT_POSITION_UNRESOLVED"
    unpriced = pad.derive_portfolio_state(portfolio_snapshot=_anchored_snapshot(), price_marks=_research_marks({"AAA": 20.9, "BBB": 19.45}))
    assert "UNPRICED_CONFIRMED_HOLDING_BLOCKS_OWNER_ANCHOR" in unpriced["monetary_unit_integrity"]["reason_codes"]
    assert unpriced["positions"]["CCC"]["current_weight_status"] == "UNAVAILABLE_NO_PRICE_OR_NAV"
    # An owner-excluded holding is apportioned inside the broker total but never counted as active exposure.
    excluded = pad.derive_portfolio_state(portfolio_snapshot=_anchored_snapshot(), price_marks=_research_marks(_DEFECT_PRICES),
                                          excluded_tickers=["CCC"])
    assert excluded["monetary_unit_integrity"]["status"] == pad.UNIT_STATUS_OWNER_ANCHORED
    assert excluded["positions"]["CCC"]["current_weight"] is None
    assert excluded["positions"]["CCC"]["current_market_value"] is not None
    assert excluded["gross_exposure_weight"] == pytest.approx(0.74 - excluded["positions"]["CCC"]["current_market_value"] / 1e9)


def test_unit_07_08_sector_and_gross_constraints_are_not_evaluable_without_weights():
    state = pad.derive_portfolio_state(portfolio_snapshot=_held_snapshot(), price_marks=_research_marks(_DEFECT_PRICES),
                                       sector_by_ticker={"AAA": "STEEL", "BBB": "STEEL", "CCC": "STEEL", "EEE": "STEEL"})
    decision = _research_decision("EEE", "INITIATE_ON_BREAKOUT", trigger_level=30.0, invalidation_level=27.0)
    record = pad.build_ticker_portfolio_aware_decision(ticker="EEE", portfolio_state=state, security_decision=decision)
    # Missing holding weights are never zero sector/gross exposure for a new name.
    assert record["sector_constraint"]["status"] == "UNAVAILABLE"
    assert record["sector_constraint"]["evaluation"] == pad.BINDING_STATE_NOT_EVALUABLE
    assert record["gross_exposure_constraint"]["status"] == "UNAVAILABLE"
    assert record["gross_exposure_constraint"]["reason"] == pad.WEIGHT_STATUS_UNIT_NOT_COMPARABLE
    assert "SECTOR" in record["constraints_not_evaluated"] and "GROSS_EXPOSURE" in record["constraints_not_evaluated"]
    assert record["binding_constraint"] == pad.BINDING_CONSTRAINT_NOT_EVALUABLE


def test_unit_09_10_risk_margin_and_envelope_quantities_are_blocked_not_numeric():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "1000000000",
        "margin_available_minimum": "10000000", "margin_available_maximum": "50000000", "annual_margin_rate_percent": "0",
    })
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, sector_by_ticker={"AAA": "TECHNOLOGY"})
    decision = _research_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    record = pad.build_ticker_portfolio_aware_decision(ticker="AAA", portfolio_state=state, security_decision=decision,
                                                       reward_boundary=140.0)
    assert record["risk_sizing_status"] == "UNAVAILABLE_MONETARY_UNIT_NOT_COMPARABLE"
    assert record["portfolio_risk_quantity_ceiling"] is None and record["portfolio_risk_notional_ceiling"] is None
    assert record["portfolio_action_research"] == "ADD_ELIGIBLE_SIZING_UNAVAILABLE"
    assert record["cash_funding_capacity"]["max_cash_fundable_quantity"] is None
    assert record["cash_funding_capacity"]["deployable_cash"] is not None  # an account-unit amount stays valid
    capacity = record["margin_economics"]["research_capacity"]
    assert record["margin_economics"]["margin_research_band"] == "MAX_BAND"  # unit-free reward/risk ratio
    assert capacity["capacity_before_portfolio_caps_quantity"] is None
    assert capacity["final_margin_research_capacity_quantity"] is None
    envelope = record["research_size_envelope"]
    assert envelope["research_size_envelope_shares"] is None and envelope["concentration_cap_shares"] is None
    assert envelope["reason_codes"][0] == "MONETARY_UNITS_NOT_EXPLICITLY_COMPARABLE"
    assert record["execution_qualified_quantity"] is None
    assert "MONETARY_UNIT_NOT_COMPARABLE_ACCOUNT_AMOUNTS_AND_SHARE_QUANTITIES_BLOCKED" in record["material_uncertainties"]


def test_unit_11_genuine_over_limit_with_verified_units_still_binds():
    snapshot = make_snapshot(positions=[make_position("AAA", 1000000)],
                             account={"cash_available": "10000000", "net_asset_value": "100000000"})
    record = decide("AAA", snapshot, make_security_decision("AAA", "HOLD"), prices={"AAA": 40},
                    sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["position_state"] == "HELD_ABOVE_POLICY_CAP"
    assert record["binding_constraint"] == "SINGLE_POSITION"
    assert record["binding_constraint_state"] == pad.BINDING_STATE_EVALUATED_BINDING
    assert record["single_position_constraint"]["evaluation"] == pad.CONSTRAINT_EVALUATED_BREACHED


def test_unit_12_binding_none_only_when_evaluated_or_not_applicable():
    held_state = pad.derive_portfolio_state(portfolio_snapshot=_held_snapshot(), price_marks=_research_marks(_DEFECT_PRICES),
                                            sector_by_ticker={"AAA": "STEEL"})
    held = pad.build_ticker_portfolio_aware_decision(ticker="AAA", portfolio_state=held_state,
                                                     security_decision=_research_decision("AAA", "AVOID"))
    assert held["position_state"] == "HELD"
    assert held["binding_constraint"] == "NOT_EVALUABLE"
    assert held["binding_constraint_state"] == pad.BINDING_STATE_NOT_EVALUABLE
    not_held = pad.build_ticker_portfolio_aware_decision(ticker="ZZZ", portfolio_state=held_state,
                                                         security_decision=_research_decision("ZZZ", "WAIT_FOR_CONFIRMATION"))
    assert (not_held["binding_constraint"], not_held["binding_constraint_state"]) == ("NONE", pad.BINDING_STATE_NOT_APPLICABLE)
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    evaluated = decide("AAA", snapshot, make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45),
                       sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert (evaluated["binding_constraint"], evaluated["binding_constraint_state"]) == ("NONE", pad.BINDING_STATE_EVALUATED_NOT_BINDING)
    missing_sector = decide("AAA", snapshot, make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45))
    assert missing_sector["portfolio_action_research"] == "ADD_WITHIN_EVALUATED_CONSTRAINTS"
    assert missing_sector["binding_constraint"] == "NOT_EVALUABLE"


def test_unit_13_defect_shape_regression_no_implausible_weight_or_share_envelope():
    """The retained 2026-10-16 shape: 1000x-small weights and ~300x-NAV share envelopes must not recur."""
    state = pad.derive_portfolio_state(portfolio_snapshot=_held_snapshot(), price_marks=_research_marks(_DEFECT_PRICES),
                                       sector_by_ticker={t: "STEEL" for t in _DEFECT_PRICES})
    integrated = {"artifact_identity": "integrated:test", "session": SESSION_UNIT, "records": {
        t: _research_decision(t, "AVOID", as_of_session=SESSION_UNIT) for t in _DEFECT_PRICES}}
    artifact = pad.build_artifact(session=SESSION_UNIT, requested_at="2026-10-16T20:00:00", portfolio_state=state,
                                  integrated_decision_artifact=integrated)
    for record in artifact["records"].values():
        assert not (record["current_weight"] is not None and record["current_weight"] < 0.01)
        assert record["research_size_envelope"]["research_size_envelope_shares"] is None
        assert record["binding_constraint"] != "NONE"
    assert artifact["monetary_unit_integrity"]["status"] == pad.UNIT_STATUS_NOT_COMPARABLE
    assert artifact["coverage"]["by_binding_constraint_state"] == {pad.BINDING_STATE_NOT_EVALUABLE: 3}


def test_unit_14_capacity_price_without_account_unit_never_sizes_liquidity_shares():
    from tests.test_execution_capacity_research import SESSION, _official
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"},
                             policy={"max_participation_of_adtv20": "0.125", "max_days_to_liquidate": "3"})
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, price_marks=_research_marks({"AAA": 50.0}, session=SESSION))
    official = {"contract_version": "official_exchange_liquidity_research/v1", "resolved_completed_session": SESSION,
                "artifact_identity": "official_exchange_liquidity_research:synthetic", "records": {"AAA": _official(adtv="100000000")}}
    integrated = {"artifact_identity": "integrated:test", "records": {
        "AAA": _research_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45, as_of_session=SESSION)}}
    artifact = pad.build_artifact(session=SESSION, requested_at="2026-09-28T00:00:00", portfolio_state=state,
                                  integrated_decision_artifact=integrated, official_liquidity_artifact=official,
                                  capacity_price_by_ticker={"AAA": 50.0}, capacity_price_identity="price:synthetic")
    envelope = artifact["records"]["AAA"]["research_size_envelope"]
    assert envelope["liquidity_cap_shares"] is None
    assert "CURRENT_PRICE_NOT_QUALIFIED" in envelope["reason_codes"]


def test_unit_15_descriptive_marks_carry_the_artifact_declared_unit():
    data = {"artifact_identity": "market_wide_current_descriptive_research:test", "session": SESSION_UNIT, "records": {
        "AAA": {"technical_features": {"values": {"close": 20.9}, "price_basis": "ADJUSTED_RETROSPECTIVE",
                                       "feature_as_of_session": SESSION_UNIT,
                                       "price_basis_qualification": {"price_unit": RESEARCH_UNIT}}},
        "BBB": {"technical_features": {"values": {"close": 19.45}}},
    }}
    marks = pad._descriptive_price_marks(data)
    assert marks["AAA"]["price_unit"] == RESEARCH_UNIT and marks["AAA"]["session"] == SESSION_UNIT
    assert marks["BBB"]["price_unit"] == pad.PRICE_UNIT_UNDECLARED
    assert marks["AAA"]["source_artifact_identity"] == "market_wide_current_descriptive_research:test"
