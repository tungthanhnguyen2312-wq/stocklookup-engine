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
    assert result["methods"]["justified_pb_gordon"]["status"] == "AVAILABLE"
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
    result = fiv.evaluate_financial_institution(entity="securities", panel=p, assumptions=FULL)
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
    assert bank["methods"]["justified_pb_gordon"]["status"] == "AVAILABLE"  # missing overlay context never blocks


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
    ((300, 800, 120, 100, 900, 500), "PRODUCTIVE_INVESTMENT_PHASE"),   # capex > CFO, profit up, debt up
    ((-50, 100, 60, 100, 900, 500), "FINANCIAL_DETERIORATION"),         # CFO negative, profit down
    ((300, 800, 60, 100, 900, 500), "FINANCIAL_DETERIORATION"),         # debt up while profit falls
    ((900, 400, 120, 100, 500, 500), "NO_FREE_CASH_FLOW_DEFICIT"),
])
def test_investment_deficit_vs_deterioration(args, expected):
    assert lt.investment_deficit_diagnosis(corp(*args))["classification"] == expected


def test_diagnosis_unavailable_without_operands_and_not_applicable_for_financials():
    assert lt.investment_deficit_diagnosis([{"fy": 2024, "parent_pat": 1}])["classification"] == "UNAVAILABLE"
    assert lt.long_term_profile(panel(), entity_class="bank")["investment_deficit_diagnosis"]["classification"] == "NOT_APPLICABLE"
    assert lt.long_term_profile(corp(300, 800, 120, 100, 900, 500))["investment_deficit_diagnosis"]["classification"] == "PRODUCTIVE_INVESTMENT_PHASE"
