"""P/B-ROE and residual-income valuation for financials: hand-checked synthetic cases only."""
import math
from copy import deepcopy

import pytest

from stocklookup_core.valuation import financial_institution_valuation as fiv
from stocklookup_core.valuation import long_term_earnings_productivity as lt


def panel(equities=(800, 900, 1000, 1100, 1200, 1300), pats=(160, 180, 200, 220, 240, 260), start=2020):
    return [{"fy": start + i, "parent_pat": p, "parent_equity": e} for i, (e, p) in enumerate(zip(equities, pats))]


FULL = {"cost_of_equity": 0.14, "long_term_growth": 0.06, "payout_ratio": 0.3, "fade_years": 2}


def test_gordon_residual_income_and_reverse_hand_calculations():
    assert fiv.gordon_justified_pb(0.20, 0.14, 0.06)[0] == pytest.approx(1.75)
    ri = fiv.residual_income_pb(0.20, 0.14, 0.3, 2)
    assert ri["schedule"][0]["roe"] == pytest.approx(0.17)
    assert ri["value_over_book"] == pytest.approx(1 + 0.03 / 1.14)
    assert ri["schedule"][1]["residual_income"] == pytest.approx(0)  # fades to COE: no terminal excess return


def test_full_assumption_set_yields_all_methods_grids_and_never_a_target_price():
    result = fiv.evaluate_financial_institution(entity="bank", panel=panel(), assumptions={**FULL, "sustainable_roe_override": 0.20},
                                                market={"market_cap": 1950, "price_date": "2026-12-14", "equity_balance_date": "2025-12-31"})
    assert result["status"] == "AVAILABLE" and result["target_price"] is None
    assert result["use_restriction"] == "PRIVATE_RESEARCH_ONLY_NOT_FOR_PUBLIC_SURFACE"
    assert result["methods"]["justified_pb_gordon"]["value"] == pytest.approx(1.75)
    assert result["observations"]["market_pb"] == pytest.approx(1950 / 1300)
    assert "PRICE_DATE_DIFFERS_FROM_EQUITY_BALANCE_DATE" in result["observations"]["timing_flags"]
    implied = result["methods"]["market_implied"]
    assert implied["implied_cost_of_equity_given_g"] == pytest.approx(0.06 + 0.14 / (1950 / 1300))
    grid = result["sensitivity"]["justified_pb_gordon_coe_by_growth"]
    assert len(grid["rows"]) == len(grid["cols"]) == 5 and grid["cells"][2][2]["value"] == pytest.approx(1.75)
    assert result["assumptions"]["supplied"]["cost_of_equity"]["source"] == "USER_CONTROLLED"
    assert "residual_income_coe_by_roe" in result["sensitivity"]


def test_missing_assumptions_never_defaulted_and_do_not_block_assumption_free_observations():
    result = fiv.evaluate_financial_institution(entity="securities", panel=panel(), market={"market_cap": 2600})
    assert result["status"] == "ASSUMPTIONS_REQUIRED"
    assert result["methods"]["justified_pb_gordon"]["missing"] == ["cost_of_equity", "long_term_growth"]
    assert result["methods"]["residual_income"]["missing"] == ["cost_of_equity", "fade_years", "payout_ratio"]
    assert result["observations"]["market_pb"] == pytest.approx(2.0)
    assert result["observations"]["sustainable_roe"] is not None and result["sensitivity"] == {}
    assert set(result["assumptions"]["not_supplied"]) >= {"cost_of_equity", "long_term_growth"}


def test_partial_assumptions_make_only_the_supported_method_available():
    result = fiv.evaluate_financial_institution(entity="finance_company", panel=panel(),
                                                assumptions={"cost_of_equity": 0.15, "long_term_growth": 0.05})
    assert result["status"] == "PARTIAL"
    # the unseparated-abnormal panel is a PROXY input: the method cannot report a cleaner status
    assert result["methods"]["justified_pb_gordon"]["status"] == "AVAILABLE_PROXY"
    assert result["methods"]["residual_income"]["status"] == "ASSUMPTIONS_REQUIRED"


@pytest.mark.parametrize("coe,g", [(0.05, 0.05), (0.04, 0.06)])
def test_gordon_invalid_when_cost_of_equity_not_above_growth(coe, g):
    result = fiv.evaluate_financial_institution(entity="bank", panel=panel(), assumptions={"cost_of_equity": coe, "long_term_growth": g})
    assert result["methods"]["justified_pb_gordon"]["status"] == "INVALID_ASSUMPTION_SET"
    assert result["methods"]["justified_pb_gordon"]["value"] is None
    assert result["sensitivity"]["justified_pb_gordon_coe_by_growth"]["cells"][2][2]["value"] is None


@pytest.mark.parametrize("entity", ["insurance", "corporate", "unknown"])
def test_non_target_entities_are_not_applicable(entity):
    result = fiv.evaluate_financial_institution(entity=entity, panel=panel(), assumptions=FULL)
    assert result["status"] == "NOT_APPLICABLE" and result["methods"] == {}


def test_nonpositive_or_absent_equity_blocks_all_methods_fail_closed():
    for eq in (-5, 0, None):
        p = panel(); p[-1]["parent_equity"] = eq
        # latest valid equity year falls back to the prior positive year only when the latest is absent
        result = fiv.evaluate_financial_institution(entity="bank", panel=p, assumptions=FULL)
        if eq is None:
            assert result["observations"]["book_equity_fy"] == 2024
        else:
            assert result["status"] == "INPUT_BLOCKED"


def test_negative_sustainable_roe_is_flagged_not_hidden():
    p = panel(pats=(-50, -40, -30, -20, -10, -5))
    result = fiv.evaluate_financial_institution(entity="securities", panel=p, assumptions={**FULL, "long_term_growth": -0.05})
    assert "NEGATIVE_SUSTAINABLE_ROE" in result["sector_context"]["flags"]
    assert result["methods"]["justified_pb_gordon"]["value"] < 1


def test_sector_context_flags_and_growth_vs_internal_capital_generation():
    result = fiv.evaluate_financial_institution(
        entity="securities", panel=panel(equities=(800, 900, 1000), pats=(160, 180, 200)),
        assumptions={**FULL, "long_term_growth": 0.15, "sustainable_roe_override": 0.18},
        sector_inputs={"proprietary_trading_share_of_earnings": 0.6})
    flags = set(result["sector_context"]["flags"])
    assert {"ROE_HISTORY_TOO_SHORT_FOR_CYCLE_NORMALIZATION", "PROPRIETARY_TRADING_DOMINATES_EARNINGS_ROE_HIGHLY_CYCLICAL",
            "GROWTH_EXCEEDS_INTERNAL_CAPITAL_GENERATION_REQUIRES_EQUITY_RAISING", "MARGIN_LENDING_TO_EQUITY_NOT_ASSESSED"} <= flags
    bank = fiv.evaluate_financial_institution(entity="bank", panel=panel(), assumptions=FULL)
    assert "CAPITAL_ADEQUACY_RATIO_NOT_ASSESSED" in bank["sector_context"]["flags"]
    assert bank["methods"]["justified_pb_gordon"]["status"] == "AVAILABLE_PROXY"  # missing overlay context never blocks


def test_inputs_are_not_mutated_and_output_is_deterministic():
    p, a = panel(), dict(FULL)
    before = deepcopy((p, a))
    first = fiv.evaluate_financial_institution(entity="bank", panel=p, assumptions=a)
    assert (p, a) == before
    assert first == fiv.evaluate_financial_institution(entity="bank", panel=p, assumptions=a)


# ---------------- long-term earnings / capital productivity ----------------

def test_roe_uses_average_equity_and_separates_abnormal_items():
    p = panel()
    p[-1]["abnormal_parent_pat"] = 60
    row = lt.roe_series(p)["series"][-1]
    assert row["roe_reported"] == pytest.approx(260 / ((1300 + 1200) / 2))
    assert row["roe_recurring"] == pytest.approx(200 / 1250)
    first = lt.roe_series(p)["series"][0]
    assert first["basis"] == "CLOSING_PARENT_EQUITY_PROXY_NO_PRIOR_YEAR"


def test_normalized_earnings_median_cycle_and_unseparated_honesty():
    p = [{"fy": 2020 + i, "parent_pat": v, "parent_equity": 1000} for i, v in enumerate((100, 300, -50, 200, 150))]
    p[1]["abnormal_parent_pat"] = 200  # one-off gain removed
    r = lt.normalized_earnings(p)
    assert r["normalized_parent_pat"]["value"] == 100 and r["normalized_parent_pat"]["status"] == "PROXY"
    assert r["loss_years"] == [2022] and "LOSS_YEAR_IN_WINDOW" in r["flags"]
    assert any(f.startswith("ABNORMAL_ITEMS_NOT_SEPARATED_FOR_") for f in r["flags"])
    assert lt.normalized_earnings(p[:2])["normalized_parent_pat"]["status"] == "UNAVAILABLE"


def test_abnormal_dominance_flag_and_duplicate_year_refusal():
    p = [{"fy": 2023, "parent_pat": 100, "abnormal_parent_pat": 70}, {"fy": 2024, "parent_pat": 100}, {"fy": 2024, "parent_pat": 101}]
    r = lt.abnormal_earnings_separation(p)
    assert r["years"][0]["flag"] == "ABNORMAL_DOMINATES_REPORTED_PROFIT"
    assert "PANEL_DUPLICATE_FY_2024" in r["problems"] and all(y["fy"] != 2024 for y in r["years"])


def test_incremental_equity_productivity_lagged_and_not_meaningful_without_added_equity():
    p = panel()
    r = lt.incremental_equity_productivity(p, start_fy=2022, end_fy=2025)
    assert r["incremental_roe"]["value"] == pytest.approx((260 - 200) / (1200 - 900))
    flat = [{"fy": 2020 + i, "parent_pat": 100 + 10 * i, "parent_equity": 1000} for i in range(5)]
    assert lt.incremental_equity_productivity(flat, start_fy=2021, end_fy=2024)["incremental_roe"]["status"] == "NOT_MEANINGFUL"
    assert lt.incremental_equity_productivity(p, start_fy=2018, end_fy=2024)["incremental_roe"]["status"] == "UNAVAILABLE"


def corp(cfo, capex, pat, prev_pat, debt, prev_debt, cash=100):
    return [{"fy": 2023, "parent_pat": prev_pat, "debt": prev_debt, "cash": cash},
            {"fy": 2024, "parent_pat": pat, "cfo": cfo, "capex": capex, "debt": debt, "cash": cash}]


@pytest.mark.parametrize("args,expected", [
    ((300, 800, 120, 100, 900, 500), "INVESTMENT_EXPANSION_WATCH"),   # capex > CFO, profit up: watch, NOT productive
    ((-50, 100, 60, 100, 900, 500), "DETERIORATION_SIGNAL"),            # CFO negative, profit down
    ((300, 800, 60, 100, 900, 500), "DETERIORATION_SIGNAL"),            # debt up while profit falls
    ((900, 400, 120, 100, 500, 500), "NO_FREE_CASH_FLOW_DEFICIT"),
])
def test_investment_deficit_vs_deterioration(args, expected):
    assert lt.investment_deficit_diagnosis(corp(*args))["investment_pattern"] == expected


def test_diagnosis_unavailable_without_operands_and_not_applicable_for_financials():
    assert lt.investment_deficit_diagnosis([{"fy": 2024, "parent_pat": 1}])["investment_pattern"] == "UNAVAILABLE"
    assert lt.long_term_profile(panel(), entity_class="bank")["investment_deficit_diagnosis"]["investment_pattern"] == "NOT_APPLICABLE"
    assert lt.long_term_profile(corp(300, 800, 120, 100, 900, 500))["investment_deficit_diagnosis"]["investment_pattern"] == "INVESTMENT_EXPANSION_WATCH"


# ---------------- valuation integrity regressions (draft PR #352 review) ----------------

def _bank(**kw):
    return fiv.evaluate_financial_institution(entity="bank", panel=panel(), **kw)


def test_reverse_gordon_ssi_like_growth_above_cost_of_equity_is_not_available():
    # ROE 10.5%, market P/B 1.41, COE 14% -> algebraic g = 22.5% > COE: economically invalid
    r = _bank(assumptions={"cost_of_equity": 0.14, "sustainable_roe_override": 0.105}, market={"market_cap": 1.41 * 1300})
    implied = r["methods"]["market_implied"]
    assert implied["status"] == "ECONOMICALLY_INVALID" and implied["implied_growth_given_coe"] is None
    d = implied["details"]["implied_growth_given_coe"]
    assert d["status"] == "ECONOMICALLY_INVALID" and d["reason"] == "IMPLIED_GROWTH_NOT_BELOW_COST_OF_EQUITY"
    assert d["algebraic_diagnostic"] == pytest.approx((1.41 * 0.14 - 0.105) / 0.41) and d["algebraic_diagnostic"] > 0.14


def test_reverse_implied_coe_not_above_growth_refused_and_valid_case_still_available():
    bad = _bank(assumptions={"long_term_growth": 0.12, "sustainable_roe_override": 0.10}, market={"market_cap": 1300})
    d = bad["methods"]["market_implied"]["details"]["implied_cost_of_equity_given_g"]
    assert d["status"] == "ECONOMICALLY_INVALID" and bad["methods"]["market_implied"]["implied_cost_of_equity_given_g"] is None
    ok = _bank(assumptions={"cost_of_equity": 0.14, "sustainable_roe_override": 0.20}, market={"market_cap": 1.5 * 1300})
    assert ok["methods"]["market_implied"]["status"] == "AVAILABLE"
    assert ok["methods"]["market_implied"]["implied_growth_given_coe"] == pytest.approx((1.5 * 0.14 - 0.20) / 0.5)
    one = _bank(assumptions={"cost_of_equity": 0.14, "sustainable_roe_override": 0.20}, market={"market_cap": 1300})
    assert one["methods"]["market_implied"]["status"] == "NOT_DEFINED"  # P/B == 1: no division by zero


@pytest.mark.parametrize("coe,g", [(0.0, -0.1), (-0.05, -0.1), (0.1, -1.0)])
def test_justified_pb_refuses_invalid_coe_or_growth(coe, g):
    assert fiv.gordon_justified_pb(0.2, coe, g)[0] is None


def test_zero_and_negative_justified_pb_never_available_and_never_divide_by_zero():
    zero = _bank(assumptions={"cost_of_equity": 0.14, "long_term_growth": 0.06, "sustainable_roe_override": 0.06}, market={"market_cap": 1300})
    m = zero["methods"]["justified_pb_gordon"]
    assert m["status"] == "NOT_MEANINGFUL_NONPOSITIVE_VALUE" and m["value"] is None and m["algebraic_diagnostic"] == pytest.approx(0)
    neg = _bank(assumptions={"cost_of_equity": 0.14, "long_term_growth": 0.06, "sustainable_roe_override": 0.02}, market={"market_cap": 1300})
    assert neg["methods"]["justified_pb_gordon"]["status"] == "NOT_MEANINGFUL_NONPOSITIVE_VALUE"
    assert neg["methods"]["justified_pb_gordon"]["algebraic_diagnostic"] < 0
    assert "premium_of_market_pb_to_justified" not in neg["methods"]["justified_pb_gordon"]


def test_growth_above_roe_times_retention_is_inconsistent_not_silently_computed():
    r = _bank(assumptions={"cost_of_equity": 0.20, "long_term_growth": 0.12, "payout_ratio": 0.5, "sustainable_roe_override": 0.18})
    m = r["methods"]["justified_pb_gordon"]
    assert m["status"] == "INCONSISTENT_ASSUMPTION" and m["value"] is None
    assert m["algebraic_diagnostic"] == pytest.approx((0.18 - 0.12) / 0.08) and m["sustainable_growth_ceiling"] == pytest.approx(0.09)


def test_invalid_payout_flagged_and_invalid_sensitivity_cells_carry_status_not_numbers():
    r = _bank(assumptions={**FULL, "payout_ratio": 1.5, "sustainable_roe_override": 0.2})
    assert "PAYOUT_RATIO_OUTSIDE_0_1_INVALID_ASSUMPTION" in r["sector_context"]["flags"]
    assert r["methods"]["residual_income"]["status"] == "INVALID_ASSUMPTION_SET"
    g = _bank(assumptions={"cost_of_equity": 0.06, "long_term_growth": 0.05, "sustainable_roe_override": 0.2})
    cells = [c for row in g["sensitivity"]["justified_pb_gordon_coe_by_growth"]["cells"] for c in row]
    bad = [c for c in cells if c["status"] == "INVALID_CELL"]
    assert bad and all(c["value"] is None and c["reason"] for c in bad)
    assert all(isinstance(c["value"], float) and math.isfinite(c["value"]) for c in cells if c["value"] is not None)
    assert any(c["status"] != "INVALID_CELL" for c in cells)
    # a coe axis that crosses zero must not raise either
    low = _bank(assumptions={"cost_of_equity": 0.01, "long_term_growth": -0.02, "payout_ratio": 0.3, "fade_years": 2, "sustainable_roe_override": 0.2})
    assert any(c["status"] == "INVALID_CELL" for row in low["sensitivity"]["residual_income_coe_by_roe"]["cells"] for c in row)


def test_residual_income_stops_when_book_becomes_nonpositive():
    ri = fiv.residual_income_pb(-3.0, 0.1, 0.0, 3)  # ROE -300%: book goes negative in year 1
    assert ri["status"] == "BOOK_VALUE_NONPOSITIVE_PATH_STOPPED" and ri["value_over_book"] is None and len(ri["schedule"]) == 1
    r = _bank(assumptions={"cost_of_equity": 0.1, "payout_ratio": 0.0, "fade_years": 3, "sustainable_roe_override": -3.0})
    assert r["methods"]["residual_income"]["status"] == "BOOK_VALUE_NONPOSITIVE_PATH_STOPPED"
    assert r["methods"]["residual_income"]["value"] is None
    assert fiv.residual_income_pb(0.2, 0.1, 0.3, 0)["status"] == "INVALID_ASSUMPTION_SET"
    assert fiv.residual_income_pb(0.2, 0.1, 0.3, 10**9)["status"] == "INVALID_ASSUMPTION_SET"


def test_proxy_status_and_limitations_propagate_to_every_method_and_grid():
    r = fiv.evaluate_financial_institution(entity="bank", panel=panel(equities=(900, 1000, 1100, 1200, 1300), pats=(180, 200, 220, 240, 260), start=2021)[:5],
                                           assumptions={**FULL}, market={"market_cap": 1950})
    assert r["observations"]["sustainable_roe_status"] == "PROXY" and r["data_quality_status"] == "PROXY"
    assert r["status"] == "AVAILABLE_PROXY"
    for name, m in r["methods"].items():
        assert m["status"] == "AVAILABLE_PROXY", name
        assert m["input_quality"]["sustainable_roe_status"] == "PROXY"
        assert any(x.startswith("ABNORMAL_ITEMS_NOT_SEPARATED_FOR_ROE_YEARS_") for x in m["limitations"])
        assert any(x.startswith("CLOSING_EQUITY_USED_INSTEAD_OF_AVERAGE_FOR_ROE_YEARS_") for x in m["limitations"])
        assert "SECTOR_CAPITAL_CONSTRAINT_NOT_MODELLED" in " ".join(m["limitations"])
    assert r["sensitivity"]["justified_pb_gordon_coe_by_growth"]["cells"][2][2]["status"] == "AVAILABLE_PROXY"
    assert "SECTOR_CAPITAL_CONSTRAINT_NOT_MODELLED" in r["sector_context"]["flags"]
    # separated one-offs (zero) and the closing-basis first year outside the window: not PROXY
    p = panel(); [row.update(abnormal_parent_pat=0) for row in p]
    clean = fiv.evaluate_financial_institution(entity="bank", panel=p, assumptions=FULL, market={"market_cap": 1950})
    assert clean["observations"]["sustainable_roe_status"] == "VALID" and clean["status"] == "AVAILABLE"
    assert clean["methods"]["justified_pb_gordon"]["status"] == "AVAILABLE"
    override = _bank(assumptions={**FULL, "sustainable_roe_override": 0.2})
    assert override["methods"]["justified_pb_gordon"]["input_quality"]["sustainable_roe_status"] == "USER_OVERRIDE"


@pytest.mark.parametrize("market,reason", [
    ({"market_cap": 1e12, "unit": "VND"}, "UNIT_MISMATCH"),
    ({"market_cap": 1950, "fiscal_scope": "SEPARATE"}, "FISCAL_SCOPE_MISMATCH"),
    ({"market_cap": 1950, "equity_basis": "TOTAL"}, "EQUITY_BASIS_TOTAL_NOT_PARENT"),
    ({"market_cap": 1950, "use_scope": "PUBLIC"}, "USE_SCOPE_NOT_PRIVATE_PUBLIC"),
])
def test_unit_scope_basis_and_use_mismatch_refused_with_explicit_status(market, reason):
    p = [{**row, "unit": "BILLION_VND", "fiscal_scope": "CONSOLIDATED", "equity_basis": "PARENT"} for row in panel()]
    r = fiv.evaluate_financial_institution(entity="bank", panel=p, assumptions=FULL, market=market)
    assert r["status"] == "INPUT_MISMATCH" and r["methods"] == {} and r["target_price"] is None
    assert any(x.startswith(reason) for x in r["mismatches"])


def test_mixed_panel_units_refused_and_identity_is_propagated():
    p = panel(); p[0]["unit"], p[1]["unit"] = "VND", "BILLION_VND"
    r = fiv.evaluate_financial_institution(entity="bank", panel=p, assumptions=FULL)
    assert r["status"] == "INPUT_MISMATCH" and "PANEL_MIXED_UNIT" in r["mismatches"]
    good = [{**row, "unit": "BILLION_VND", "fiscal_scope": "CONSOLIDATED", "evidence_id": "EV1"} for row in panel()]
    ok = fiv.evaluate_financial_institution(entity="bank", panel=good, assumptions=FULL,
                                            market={"market_cap": 1950, "unit": "billion_vnd", "price_date": "2026-12-14"})
    ident = ok["input_identity"]
    assert ok["status"] != "INPUT_MISMATCH" and ident["unit"] == "BILLION_VND" and ident["evidence_ids"] == ["EV1"]
    assert ident["market_price_date"] == "2026-12-14" and ident["equity_basis"] == "PARENT"
    assert ok["use_restriction"] == "PRIVATE_RESEARCH_ONLY_NOT_FOR_PUBLIC_SURFACE"
    undeclared = _bank(assumptions=FULL, market={"market_cap": 1950})
    assert {"UNIT_NOT_DECLARED", "MARKET_PRICE_DATE_NOT_PROVIDED", "EVIDENCE_IDENTITY_NOT_PROVIDED"} <= set(undeclared["input_identity"]["flags"])
