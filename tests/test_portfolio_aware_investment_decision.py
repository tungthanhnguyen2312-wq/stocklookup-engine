"""Synthetic-fixture tests for PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1.

No real private portfolio values appear anywhere in this file -- every account,
position, and policy figure below is fabricated for test purposes only. The real
owner workbook is OWNER_INPUT_NOT_PRESENT (see docs/DECISIONS.md, 2026-09-08).
"""
from __future__ import annotations

import portfolio_aware_investment_decision as pad


DEFAULT_POLICY = {
    "risk_budget_per_investment_decision_to_nav": "0.01",
    "max_single_position_weight": "0.30",
    "max_sector_weight": "0.45",
    "max_gross_exposure_to_nav": "1.15",
    "max_margin_debt_to_nav": "0.15",
    "minimum_cash_reserve_to_nav": "0.05",
    "max_margin_rate_percent_for_new_leveraged_exposure": "15.0",
}


def make_position(ticker, quantity, cost_basis=None):
    return {
        "ticker": ticker,
        "current_quantity": str(quantity),
        "current_position_cost_basis_per_share": None if cost_basis is None else str(cost_basis),
    }


def make_snapshot(*, positions=None, account=None, policy=None, as_of_date="2026-09-08"):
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
    }


def make_security_decision(ticker, posture, *, trigger_level=None, invalidation_level=None,
                            counter_thesis=None, material_uncertainties=None, as_of_session="2026-09-08"):
    return {
        "ticker": ticker, "as_of_session": as_of_session, "research_action_posture": posture,
        "trigger": {"trigger_level": trigger_level, "trigger_type": "STRUCTURAL" if trigger_level else "NO_TRIGGER"},
        "invalidation": {"invalidation_level": invalidation_level},
        "counter_thesis": counter_thesis or [], "material_uncertainties": material_uncertainties or [],
        "decision_identity": f"decision:{ticker}:test-{posture}",
    }


def decide(ticker, snapshot, decision, *, prices=None, sector_by_ticker=None, position_lanes=None,
           excluded_tickers=None, position_lane=None):
    state = pad.derive_portfolio_state(
        portfolio_snapshot=snapshot, prices=prices, sector_by_ticker=sector_by_ticker,
        position_lanes=position_lanes, excluded_tickers=excluded_tickers,
    )
    return pad.build_ticker_portfolio_aware_decision(
        ticker=ticker, portfolio_state=state, security_decision=decision, position_lane=position_lane,
    )


# ── 1. Empty portfolio + cash ──────────────────────────────────────────────────

def test_01_empty_portfolio_plus_cash_sizes_a_fresh_add():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["position_state"] == "NOT_HELD"
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"
    assert record["portfolio_constraint_completeness"] == "FULL"
    assert record["portfolio_risk_quantity_ceiling"] == 200000  # 100e6*0.01/5
    assert record["binding_constraint"] == "NONE"
    assert record["execution_qualified_quantity_status"] == "NOT_EVALUATED"
    assert record["execution_qualified_quantity"] is None


# ── 2. Existing small position ─────────────────────────────────────────────────

def test_02_existing_small_position_still_adds_within_ceiling():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000, cost_basis=45)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("AAA", "ACCUMULATE_ON_RETEST", trigger_level=52, invalidation_level=48)
    record = decide("AAA", snapshot, decision, prices={"AAA": 50}, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["position_state"] == "HELD"
    assert record["current_quantity"] == 1000
    assert record["current_weight"] == 1000 * 50 / 100000000
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"
    assert record["portfolio_risk_quantity_ceiling"] > 0


# ── 3. Existing position near single-name cap ──────────────────────────────────

def test_03_existing_position_near_single_name_cap_narrows_ceiling():
    snapshot = make_snapshot(
        positions=[make_position("BBB", 290000)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("BBB", "ACCUMULATE_ON_RETEST", trigger_level=105, invalidation_level=95)
    record = decide("BBB", snapshot, decision, prices={"BBB": 100}, sector_by_ticker={"BBB": "STEEL"})
    assert record["position_state"] == "HELD"
    assert abs(record["current_weight"] - 0.29) < 1e-9
    assert record["single_position_constraint"]["status"] == "WITHIN_LIMIT"
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"
    # single-position remaining capacity (0.01 * NAV / entry_price) is the binding ceiling,
    # tighter than the risk-budget-implied quantity.
    assert record["portfolio_risk_quantity_ceiling"] == 9523
    assert record["single_position_constraint"]["remaining_quantity"] == 9523


# ── 4. Existing position above cap: no forced sell, either posture ────────────

def test_04a_existing_position_above_cap_non_add_posture_is_over_limit_review():
    snapshot = make_snapshot(
        positions=[make_position("CCC", 350000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("CCC", "HOLD_DO_NOT_ADD", invalidation_level=95)
    record = decide("CCC", snapshot, decision, prices={"CCC": 100})
    assert record["position_state"] == "HELD_ABOVE_POLICY_CAP"
    assert record["portfolio_action_research"] == "OVER_LIMIT_REVIEW"
    assert record["portfolio_action_research"] not in {"SELL", "REDUCE", "FORCED_LIQUIDATION"}
    assert record["current_quantity"] == 350000  # unchanged -- no sell/reduce quantity was computed or applied
    assert record["authority_boundary"]["no_forced_liquidation"] is True


def test_04b_existing_position_above_cap_add_eligible_posture_still_over_limit_review():
    snapshot = make_snapshot(
        positions=[make_position("CCC", 350000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("CCC", "ACCUMULATE_ON_RETEST", trigger_level=105, invalidation_level=95)
    record = decide("CCC", snapshot, decision, prices={"CCC": 100})
    assert record["position_state"] == "HELD_ABOVE_POLICY_CAP"
    assert record["portfolio_action_research"] == "OVER_LIMIT_REVIEW"
    assert record["binding_constraint"] == "SINGLE_POSITION"


# ── 5. Sector concentration binding ────────────────────────────────────────────

def test_05_sector_concentration_binds_a_fresh_add():
    snapshot = make_snapshot(
        positions=[make_position("STL1", 200000), make_position("STL2", 200000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("STL3", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    record = decide(
        "STL3", snapshot, decision, prices={"STL1": 100, "STL2": 100, "STL3": 100},
        sector_by_ticker={"STL1": "STEEL", "STL2": "STEEL", "STL3": "STEEL"},
    )
    # STL1 + STL2 already occupy 0.40 of NAV; sector cap is 0.45 -> ~0.05 remaining (~50,000 shares at price 100).
    assert record["sector_constraint"]["status"] == "WITHIN_LIMIT"
    assert 49900 <= record["sector_constraint"]["remaining_quantity"] <= 50000
    ceiling = record["portfolio_risk_quantity_ceiling"]
    assert ceiling is not None and ceiling <= record["sector_constraint"]["remaining_quantity"]


def test_05b_sector_already_breached_blocks_the_add():
    snapshot = make_snapshot(
        positions=[make_position("STL1", 460000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("STL2", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    record = decide(
        "STL2", snapshot, decision, prices={"STL1": 100, "STL2": 100},
        sector_by_ticker={"STL1": "STEEL", "STL2": "STEEL"},
    )
    assert record["sector_constraint"]["status"] == "LIMIT_BREACH"
    assert record["portfolio_action_research"] == "NO_ADD"
    assert record["binding_constraint"] == "SECTOR"


# ── 6. Gross exposure binding ──────────────────────────────────────────────────

def test_06_gross_exposure_already_breached_blocks_the_add():
    snapshot = make_snapshot(
        positions=[make_position("G1", 600000), make_position("G2", 600000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("G3", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    record = decide("G3", snapshot, decision, prices={"G1": 100, "G2": 100, "G3": 100})
    assert record["gross_exposure_constraint"]["status"] == "LIMIT_BREACH"
    assert record["portfolio_action_research"] == "NO_ADD"
    assert record["binding_constraint"] == "GROSS_EXPOSURE"


# ── 7. Cash reserve binding ─────────────────────────────────────────────────────

def test_07_cash_reserve_already_below_floor_blocks_the_add():
    snapshot = make_snapshot(account={"cash_available": "1000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision)
    assert record["cash_reserve_constraint"]["status"] == "LIMIT_BREACH"
    assert record["portfolio_action_research"] == "NO_ADD"
    assert record["binding_constraint"] == "CASH_RESERVE"


# ── 8. No-margin account ───────────────────────────────────────────────────────

def test_08_no_margin_account_is_not_applicable():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision)
    assert record["margin_capacity_status"] == "UNAVAILABLE"
    assert record["margin_capacity_minimum"] is None
    assert record["margin_capacity_maximum"] is None
    assert record["new_margin_economic_status"] == "NOT_APPLICABLE_NO_MARGIN_CAPACITY"


# ── 9. Margin available but rate above policy ──────────────────────────────────

def test_09_margin_rate_above_policy_is_not_justified():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "100000000",
        "margin_available_minimum": "20000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "18.0",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["new_margin_economic_status"] == "RATE_EXCEEDS_POLICY_NOT_JUSTIFIED"
    # Cash-funded action is not blocked merely because leverage economics are unqualified.
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"


# ── 10. Margin available within policy ─────────────────────────────────────────

def test_10_margin_within_policy_is_never_declared_justified():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "100000000",
        "margin_available_minimum": "20000000", "margin_available_maximum": "50000000",
        "annual_margin_rate_percent": "12.0",
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision)
    assert record["new_margin_economic_status"] == "UNQUALIFIED_NO_REWARD_BASIS"
    assert record["new_margin_economic_status"] not in {"MARGIN_JUSTIFIED", "MARGIN_ECONOMICALLY_JUSTIFIED"}
    assert record["margin_capacity_minimum"] == 20000000
    assert record["margin_capacity_maximum"] == 50000000


# ── 11. Margin debt already near cap: descriptive only, does not block ────────

def test_11_margin_debt_breach_is_descriptive_and_does_not_block_a_cash_funded_add():
    snapshot = make_snapshot(account={
        "cash_available": "100000000", "net_asset_value": "100000000",
        "margin_debt": "16000000",  # cap is 15% of 100,000,000 = 15,000,000
    })
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["margin_debt_constraint"]["status"] == "LIMIT_BREACH"
    assert record["binding_constraint"] != "MARGIN_DEBT"
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"


# ── 12. Core holding plus tactical add on the same ticker ─────────────────────

def test_12_core_holding_plus_tactical_add_are_not_collapsed():
    snapshot = make_snapshot(
        positions=[make_position("EEE", 100000)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("EEE", "ACCUMULATE_ON_RETEST", trigger_level=105, invalidation_level=95)
    record = decide(
        "EEE", snapshot, decision, prices={"EEE": 100},
        position_lanes={"EEE": {"CORE": 100000}},
    )
    assert record["existing_position_lane_context"] == {"CORE": 100000.0}
    assert record["position_lane"] == "TACTICAL"
    assert record["current_quantity"] == 100000  # full existing exposure still counted
    assert record["single_position_constraint"]["observed_weight"] == 0.10


# ── 13. Missing invalidation: sizing explicitly unavailable, never a fabricated stop ──

def test_13_missing_invalidation_leaves_sizing_explicitly_unavailable():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=None)
    record = decide("AAA", snapshot, decision)
    assert record["risk_sizing_status"] == "UNAVAILABLE_MISSING_INVALIDATION"
    assert record["portfolio_risk_quantity_ceiling"] is None
    assert record["portfolio_action_research"] == "ADD_ELIGIBLE_SIZING_UNAVAILABLE"
    assert "INVALIDATION_LEVEL_MISSING" in record["portfolio_counter_thesis"]


# ── 14. Contradicted / weak security decision ──────────────────────────────────

def test_14_weak_security_decision_not_yet_add_eligible():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision(
        "AAA", "WAIT_FOR_CONFIRMATION", invalidation_level=45,
        counter_thesis=["TACTICAL_CONFIRMATION_CONTRADICTED"],
    )
    record = decide("AAA", snapshot, decision)
    assert record["portfolio_action_research"] == "NO_ADD"
    assert "SECURITY_LEVEL:TACTICAL_CONFIRMATION_CONTRADICTED" in record["portfolio_counter_thesis"]
    assert "TACTICAL_CONFIRMATION_CONTRADICTED" in record["security_counter_thesis"]


# ── 15/16. INITIATE_ON_BREAKOUT / ACCUMULATE_ON_RETEST are both add-eligible ───

def test_15_initiate_on_breakout_is_add_eligible():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"


def test_16_accumulate_on_retest_is_add_eligible():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "ACCUMULATE_ON_RETEST", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"


# ── 17/18. HOLD / HOLD_DO_NOT_ADD ───────────────────────────────────────────────

def test_17_hold_while_held_is_no_action_not_add_not_sell():
    snapshot = make_snapshot(
        positions=[make_position("FFF", 1000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("FFF", "HOLD", invalidation_level=45)
    record = decide("FFF", snapshot, decision, prices={"FFF": 50})
    assert record["portfolio_action_research"] == "HOLD_EXISTING_NO_ACTION"


def test_18_hold_do_not_add_while_not_held_is_no_add():
    snapshot = make_snapshot(account={"cash_available": "10000000", "net_asset_value": "100000000"})
    decision = make_security_decision("GGG", "HOLD_DO_NOT_ADD", invalidation_level=45)
    record = decide("GGG", snapshot, decision)
    assert record["portfolio_action_research"] == "NO_ADD"


# ── 19. AVOID: never forces a sell of an existing holding ─────────────────────

def test_19a_avoid_while_not_held_is_avoid_no_portfolio_action():
    snapshot = make_snapshot(account={"cash_available": "10000000", "net_asset_value": "100000000"})
    decision = make_security_decision("HHH", "AVOID", invalidation_level=45)
    record = decide("HHH", snapshot, decision)
    assert record["portfolio_action_research"] == "AVOID_NO_PORTFOLIO_ACTION"


def test_19b_avoid_while_held_never_forces_liquidation():
    snapshot = make_snapshot(
        positions=[make_position("HHH", 1000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("HHH", "AVOID", invalidation_level=45)
    record = decide("HHH", snapshot, decision, prices={"HHH": 50})
    assert record["portfolio_action_research"] == "HOLD_EXISTING_NO_ACTION"
    assert record["authority_boundary"]["no_forced_liquidation"] is True


# ── 20. Excluded inactive position ─────────────────────────────────────────────

def test_20_excluded_inactive_position_does_not_participate():
    snapshot = make_snapshot(
        positions=[make_position("III", 1000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("III", "ACCUMULATE_ON_RETEST", trigger_level=52, invalidation_level=48)
    record = decide("III", snapshot, decision, prices={"III": 50}, excluded_tickers=["III"])
    assert record["position_state"] == "EXCLUDED_INACTIVE"
    assert record["portfolio_action_research"] == "EXCLUDED_FROM_ACTIVE_PORTFOLIO"


# ── Additional required-behavior tests ─────────────────────────────────────────

def test_insufficient_current_research_posture_blocks_portfolio_decision():
    snapshot = make_snapshot(account={"cash_available": "10000000", "net_asset_value": "100000000"})
    decision = make_security_decision("JJJ", "INSUFFICIENT_CURRENT_RESEARCH")
    record = decide("JJJ", snapshot, decision)
    assert record["portfolio_action_research"] == "INSUFFICIENT_FOR_PORTFOLIO_DECISION"


def test_owner_input_not_present_is_explicit_not_evaluated_and_does_not_crash():
    state = pad.derive_portfolio_state(portfolio_snapshot=None)
    assert state["status"] == "NOT_PROVIDED"
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = pad.build_ticker_portfolio_aware_decision(ticker="AAA", portfolio_state=state, security_decision=decision)
    assert record["portfolio_action_research"] == "NOT_EVALUATED"
    assert record["portfolio_risk_quantity_ceiling"] is None
    assert record["execution_qualified_quantity_status"] == "NOT_EVALUATED"
    # The security-level trigger is still surfaced even though the portfolio layer is blind.
    assert record["trigger"]["trigger_level"] == 50


def test_owner_input_not_present_status_not_imported_is_also_not_provided():
    state = pad.derive_portfolio_state(portfolio_snapshot={"status": "NOT_IMPORTED", "portfolio_root": "x"})
    assert state["status"] == "NOT_PROVIDED"


def test_execution_qualified_quantity_is_always_fail_closed():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision)
    assert record["execution_qualified_quantity"] is None
    assert record["execution_qualified_quantity_status"] == "NOT_EVALUATED"
    assert record["portfolio_risk_quantity_ceiling"] != record["execution_qualified_quantity"]


def test_missing_sector_map_does_not_block_other_constraints():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision)  # no sector_by_ticker supplied
    # Missing evidence is NOT evidence of zero sector exposure -- an explicit not-evaluated
    # state, never the old UNCONSTRAINED value.
    assert record["sector_constraint"]["status"] == "NOT_EVALUATED_MISSING_SECTOR"
    assert record["sector_constraint"]["sector_source"] == "NOT_EVALUATED_MISSING_SECTOR"
    # Independently evaluable constraints are unaffected by the missing sector.
    assert record["single_position_constraint"]["status"] == "WITHIN_LIMIT"
    assert record["cash_reserve_constraint"]["status"] == "WITHIN_LIMIT"
    assert record["portfolio_risk_quantity_ceiling"] == 200000  # sector never narrows the ceiling merely because it is unevaluated
    # The result is explicit partial constraint qualification -- never described as fully qualified.
    assert record["portfolio_action_research"] == "ADD_WITHIN_EVALUATED_CONSTRAINTS"
    assert record["portfolio_action_research"] != "ADD_WITHIN_RISK_CEILING"
    assert record["portfolio_constraint_completeness"] == "PARTIAL"
    assert record["constraints_not_evaluated"] == ["SECTOR"]
    assert "SECTOR" not in record["constraints_evaluated"]
    assert "SECTOR_NOT_EVALUATED_MISSING_GOVERNED_CLASSIFICATION" in record["material_uncertainties"]


def test_known_governed_sector_via_explicit_map_yields_full_completeness():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["sector_constraint"]["status"] == "WITHIN_LIMIT"
    assert record["sector_constraint"]["sector_source"] == "CALLER_SUPPLIED_GOVERNED_SECTOR"
    assert record["portfolio_constraint_completeness"] == "FULL"
    assert record["constraints_not_evaluated"] == []
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"


def test_known_governed_sector_via_reused_exchange_industry_classification_authority():
    """Reuses exchange_industry_classification.py -- the same market-wide ICB sector sync
    Financial V2 already consumes via canonical_daily_financial_v2_materialization.
    load_industry_by_ticker() -- rather than a second sector-classification engine."""
    import exchange_industry_classification as industry_classification

    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    governed_snapshot = {
        "schema_version": industry_classification.SCHEMA_VERSION,
        "records": [{"ticker": "AAA", "icb_level_2_label": "Công nghệ Thông tin", "classification_hint": "CORPORATE", "reason": "test"}],
        "records_fingerprint": "test-fingerprint",
    }
    state = pad.derive_portfolio_state(
        portfolio_snapshot=snapshot, governed_sector_snapshot=governed_snapshot,
    )
    record = pad.build_ticker_portfolio_aware_decision(ticker="AAA", portfolio_state=state, security_decision=decision)
    assert record["sector_constraint"]["status"] == "WITHIN_LIMIT"
    assert record["sector_constraint"]["sector_source"] == "EXCHANGE_INDUSTRY_CLASSIFICATION_SNAPSHOT"
    assert record["portfolio_constraint_completeness"] == "FULL"
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"
    assert record["evidence_lineage"]["governed_sector_snapshot_identity"] == "test-fingerprint"


def test_explicit_sector_takes_precedence_over_governed_snapshot():
    import exchange_industry_classification as industry_classification

    snapshot = make_snapshot(
        positions=[make_position("STL1", 200000), make_position("STL2", 200000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    decision = make_security_decision("STL2", "INITIATE_ON_BREAKOUT", trigger_level=100, invalidation_level=90)
    governed_snapshot = {
        "schema_version": industry_classification.SCHEMA_VERSION,
        "records": [
            {"ticker": "STL1", "icb_level_2_label": "Ngân hàng", "classification_hint": "BANK", "reason": "test"},
            {"ticker": "STL2", "icb_level_2_label": "Ngân hàng", "classification_hint": "BANK", "reason": "test"},
        ],
        "records_fingerprint": "test-fingerprint-2",
    }
    state = pad.derive_portfolio_state(
        portfolio_snapshot=snapshot, prices={"STL1": 100, "STL2": 100},
        sector_by_ticker={"STL1": "STEEL", "STL2": "STEEL"},  # explicit -- must win over the governed snapshot's "Ngân hàng"
        governed_sector_snapshot=governed_snapshot,
    )
    record = pad.build_ticker_portfolio_aware_decision(ticker="STL2", portfolio_state=state, security_decision=decision)
    assert record["sector_constraint"]["sector_source"] == "CALLER_SUPPLIED_GOVERNED_SECTOR"
    assert state["sector_by_ticker"]["STL1"] == "STEEL"


def test_missing_margin_data_does_not_invalidate_cash_funded_analysis():
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    decision = make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)
    record = decide("AAA", snapshot, decision, sector_by_ticker={"AAA": "TECHNOLOGY"})
    assert record["margin_capacity_status"] == "UNAVAILABLE"
    assert record["portfolio_action_research"] == "ADD_WITHIN_RISK_CEILING"
    assert record["cash_funding_capacity"]["status"] == "AVAILABLE"


def test_broker_and_computed_nav_coexist_with_reconciliation():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000)],
        account={"cash_available": "50000000", "net_asset_value": "100000000"},
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"AAA": 50})
    assert state["nav_basis"] == "NAV_BROKER_REPORTED"
    assert state["effective_nav"] == 100000000
    assert state["nav_reconciliation"] is not None
    assert state["nav_reconciliation"]["computed_nav"] == 50000000 + 1000 * 50


def test_computed_nav_used_when_no_broker_nav_reported():
    snapshot = make_snapshot(
        positions=[make_position("AAA", 1000)],
        account={"cash_available": "50000000"},
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"AAA": 50})
    assert state["nav_basis"] == "NAV_COMPUTED_FROM_CASH_AND_MARKED_POSITIONS"
    assert state["effective_nav"] == 50000000 + 1000 * 50
    assert state["nav_reconciliation"] is None


# ── Determinism ──────────────────────────────────────────────────────────────

def _sample_artifact(record_order):
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot)
    records = {
        "AAA": make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45),
        "BBB": make_security_decision("BBB", "AVOID", invalidation_level=10),
        "CCC": make_security_decision("CCC", "HOLD", invalidation_level=20),
    }
    ordered = {key: records[key] for key in record_order}
    integrated_artifact = {"artifact_identity": "integrated_investment_decision_product:test", "records": ordered}
    return pad.build_artifact(session="2026-09-08", requested_at="2026-09-08T10:00:00Z", portfolio_state=state, integrated_decision_artifact=integrated_artifact)


def test_determinism_same_inputs_same_identity():
    first = _sample_artifact(["AAA", "BBB", "CCC"])
    second = _sample_artifact(["AAA", "BBB", "CCC"])
    assert first["artifact_sha256"] == second["artifact_sha256"]
    assert first["records"]["AAA"]["portfolio_decision_identity"] == second["records"]["AAA"]["portfolio_decision_identity"]


def test_determinism_ignores_input_record_ordering():
    forward = _sample_artifact(["AAA", "BBB", "CCC"])
    reversed_order = _sample_artifact(["CCC", "BBB", "AAA"])
    assert forward["artifact_sha256"] == reversed_order["artifact_sha256"]


def test_determinism_changed_portfolio_state_changes_identity():
    baseline = _sample_artifact(["AAA", "BBB", "CCC"])
    snapshot = make_snapshot(account={"cash_available": "999", "net_asset_value": "100000000"})
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot)
    records = {"AAA": make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45),
               "BBB": make_security_decision("BBB", "AVOID", invalidation_level=10),
               "CCC": make_security_decision("CCC", "HOLD", invalidation_level=20)}
    integrated_artifact = {"artifact_identity": "integrated_investment_decision_product:test", "records": records}
    changed = pad.build_artifact(session="2026-09-08", requested_at="2026-09-08T10:00:00Z", portfolio_state=state, integrated_decision_artifact=integrated_artifact)
    assert baseline["artifact_sha256"] != changed["artifact_sha256"]
    assert baseline["records"]["AAA"]["portfolio_decision_identity"] != changed["records"]["AAA"]["portfolio_decision_identity"]
    # Unrelated ticker BBB is untouched by AAA's cash change... but portfolio-wide cash affects every
    # ticker's cash_reserve_constraint, so its identity legitimately changes too; assert it is at least
    # still well-formed rather than asserting stability here.
    assert changed["records"]["BBB"]["portfolio_decision_identity"]


def test_determinism_changed_security_decision_changes_only_that_ticker():
    baseline = _sample_artifact(["AAA", "BBB", "CCC"])
    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot)
    records = {
        "AAA": make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=60, invalidation_level=45),  # changed trigger
        "BBB": make_security_decision("BBB", "AVOID", invalidation_level=10),
        "CCC": make_security_decision("CCC", "HOLD", invalidation_level=20),
    }
    integrated_artifact = {"artifact_identity": "integrated_investment_decision_product:test", "records": records}
    changed = pad.build_artifact(session="2026-09-08", requested_at="2026-09-08T10:00:00Z", portfolio_state=state, integrated_decision_artifact=integrated_artifact)
    assert baseline["artifact_sha256"] != changed["artifact_sha256"]
    assert baseline["records"]["AAA"]["portfolio_decision_identity"] != changed["records"]["AAA"]["portfolio_decision_identity"]
    assert baseline["records"]["BBB"]["portfolio_decision_identity"] == changed["records"]["BBB"]["portfolio_decision_identity"]
    assert baseline["records"]["CCC"]["portfolio_decision_identity"] == changed["records"]["CCC"]["portfolio_decision_identity"]


# ── Isolated Daily-path adapter demonstration (not wired into canonical_post_close_pipeline.py) ──

def test_isolated_adapter_projects_portfolio_fit_without_touching_the_pipeline_file():
    import integrated_investment_decision_product as idp

    snapshot = make_snapshot(
        positions=[make_position("KKK", 350000)],
        account={"cash_available": "10000000", "net_asset_value": "100000000"},
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"KKK": 100})
    portfolio_record = pad.project_portfolio_fit_for_integrated_decision(state, "KKK")
    assert portfolio_record["status"] == "AVAILABLE"
    assert portfolio_record["is_held"] is True
    assert portfolio_record["concentration_flag"] is True  # 350,000*100/100,000,000 = 0.35 > 0.30 cap

    record = idp.build_ticker_integrated_decision(
        ticker="KKK", as_of_session="2026-09-08",
        tactical_record={}, financial_record={}, valuation_record={},
        relative_volume_record={}, market_sector_record=None,
        portfolio_record=portfolio_record,
    )
    assert record["evidence_axes"]["PORTFOLIO_FIT"]["state"] == "AVAILABLE"
    assert record["evidence_axes"]["PORTFOLIO_FIT"]["context"]["is_held"] is True
    assert record["evidence_axes"]["PORTFOLIO_FIT"]["context"]["concentration_flag"] is True
    # Security attractiveness (research_action_posture) is untouched by portfolio context.
    assert record["authority_boundary"]["security_attractiveness_separate_from_portfolio_fit"] is True


def test_isolated_adapter_reports_not_provided_when_portfolio_state_absent():
    state = pad.derive_portfolio_state(portfolio_snapshot=None)
    portfolio_record = pad.project_portfolio_fit_for_integrated_decision(state, "KKK")
    assert portfolio_record["status"] == "NOT_PROVIDED"
    assert portfolio_record["is_held"] is False


# ── Private/public architecture boundary ──────────────────────────────────────

def test_default_private_output_root_is_under_the_approved_private_boundary():
    import private_portfolio_context as ppc

    root = pad.default_private_output_root()
    approved = ppc.default_portfolio_root()
    assert approved in root.parents or root == approved
    # Never operations-review/, never the repository source tree.
    assert "operations-review" not in root.parts
    assert ".stocklookup" in root.parts


def test_private_values_never_appear_in_the_public_portfolio_fit_projection():
    snapshot = make_snapshot(
        positions=[make_position("KKK", 350000, cost_basis=77)],
        account={
            "cash_available": "123456789", "net_asset_value": "987654321",
            "margin_debt": "5555555", "margin_available_maximum": "4444444",
        },
    )
    state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, prices={"KKK": 100})
    portfolio_record = pad.project_portfolio_fit_for_integrated_decision(state, "KKK")
    # Only booleans/strings from a fixed, small vocabulary -- no raw owner numbers.
    assert set(portfolio_record) == {"status", "is_held", "concentration_flag", "sector_overlap"}
    for key in ("is_held", "concentration_flag", "sector_overlap"):
        assert isinstance(portfolio_record[key], bool)
    serialized = pad._canonical(portfolio_record)
    for private_value in ("123456789", "987654321", "5555555", "4444444", "350000", "77"):
        assert private_value not in serialized


def test_owner_portfolio_change_does_not_alter_public_integrated_decision_identity():
    """A real owner cash/holdings change must change the private overlay's own identity
    but must NEVER change integrated_investment_decision_product/v1's identity -- the
    public security decision is computed independently of any portfolio_record supplied."""
    import integrated_investment_decision_product as idp

    decision_kwargs = dict(
        ticker="KKK", as_of_session="2026-09-08",
        tactical_record={}, financial_record={}, valuation_record={},
        relative_volume_record={}, market_sector_record=None,
    )
    poor_state = pad.derive_portfolio_state(
        portfolio_snapshot=make_snapshot(account={"cash_available": "1000", "net_asset_value": "1000"}),
    )
    rich_state = pad.derive_portfolio_state(
        portfolio_snapshot=make_snapshot(
            positions=[make_position("KKK", 500000)],
            account={"cash_available": "999000000", "net_asset_value": "1000000000"},
        ),
        prices={"KKK": 100},
    )
    poor_record = idp.build_ticker_integrated_decision(
        **decision_kwargs, portfolio_record=pad.project_portfolio_fit_for_integrated_decision(poor_state, "KKK"),
    )
    rich_record = idp.build_ticker_integrated_decision(
        **decision_kwargs, portfolio_record=pad.project_portfolio_fit_for_integrated_decision(rich_state, "KKK"),
    )
    # Security-level identity (research_action_posture and its evidence) is untouched.
    assert poor_record["research_action_posture"] == rich_record["research_action_posture"]
    assert poor_record.get("decision_identity") == rich_record.get("decision_identity")


def test_private_overlay_boundary_skips_cleanly_when_owner_input_absent():
    integrated_artifact = {
        "artifact_identity": "integrated_investment_decision_product:test",
        "records": {"AAA": make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)},
    }
    overlay = pad.build_private_overlay_or_skip(
        session="2026-09-08", requested_at="2026-09-08T10:00:00Z",
        portfolio_snapshot=None, integrated_decision_artifact=integrated_artifact,
    )
    assert overlay is None  # OWNER_INPUT_NOT_PRESENT -- skip cleanly, never fail Daily.


def test_private_overlay_boundary_never_mutates_the_public_artifact_either_way():
    integrated_artifact = {
        "artifact_identity": "integrated_investment_decision_product:test",
        "records": {"AAA": make_security_decision("AAA", "INITIATE_ON_BREAKOUT", trigger_level=50, invalidation_level=45)},
    }
    before = pad._canonical(integrated_artifact)

    no_overlay = pad.build_private_overlay_or_skip(
        session="2026-09-08", requested_at="2026-09-08T10:00:00Z",
        portfolio_snapshot=None, integrated_decision_artifact=integrated_artifact,
    )
    assert no_overlay is None
    assert pad._canonical(integrated_artifact) == before

    snapshot = make_snapshot(account={"cash_available": "100000000", "net_asset_value": "100000000"})
    overlay = pad.build_private_overlay_or_skip(
        session="2026-09-08", requested_at="2026-09-08T10:00:00Z",
        portfolio_snapshot=snapshot, integrated_decision_artifact=integrated_artifact,
    )
    assert overlay is not None
    assert overlay["records"]["AAA"]["portfolio_action_research"] in pad.PORTFOLIO_ACTION_RESEARCH_STATES
    # The public artifact object itself is still byte-identical -- only read, never mutated.
    assert pad._canonical(integrated_artifact) == before


# ── No fabricated JUSTIFIED margin state anywhere in the taxonomy ─────────────

def test_margin_justified_state_does_not_exist_in_the_taxonomy():
    assert "MARGIN_JUSTIFIED" not in pad.NEW_MARGIN_ECONOMIC_STATES
    assert "MARGIN_ECONOMICALLY_JUSTIFIED" not in pad.NEW_MARGIN_ECONOMIC_STATES
    assert all("JUSTIFIED" not in state or "NOT_JUSTIFIED" in state for state in pad.NEW_MARGIN_ECONOMIC_STATES)
