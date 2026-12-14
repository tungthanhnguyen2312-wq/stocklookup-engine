"""Investment-pattern diagnostics: capex above CFO is a watch pattern, never proof of productive investment."""
import pytest

from stocklookup_core.valuation import long_term_earnings_productivity as lt


def history(profit_equity, cfo=300, capex=800):
    rows = [{"fy": 2020 + i, "parent_pat": p, "parent_equity": e, "debt": 500, "cash": 100} for i, (p, e) in enumerate(profit_equity)]
    rows[-1].update(cfo=cfo, capex=capex)
    return rows


GROWING = [(100, 1000), (110, 1100), (125, 1200), (140, 1300), (170, 1400)]


def test_capex_above_cfo_with_nondeclining_profit_is_watch_not_productive():
    r = lt.investment_deficit_diagnosis(history(GROWING))
    assert r["investment_pattern"] == "INVESTMENT_EXPANSION_WATCH"
    assert r["evidence_status"] == "RETURN_ON_INCREMENTAL_CAPITAL_NOT_ASSESSED_NO_CALLER_HURDLE"
    assert "classification" not in r and r["diagnostic_only"] is True
    assert "CAPEX_ABOVE_CFO_WITH_NON_FALLING_PROFIT_IS_NOT_EVIDENCE_OF_PRODUCTIVE_INVESTMENT" in r["limitations"]
    assert "evidence_requirement" in r["evidence"] and r["use_restriction"].startswith("PRIVATE_RESEARCH_ONLY")
    assert not any("PRODUCTIVE" in str(v) for v in (r["investment_pattern"], r["reasons"]))


def test_returns_supported_only_with_window_evidence_above_caller_hurdle():
    ok = lt.investment_deficit_diagnosis(history(GROWING), incremental_return_hurdle=0.10)
    inc = ok["evidence"]["incremental_equity_productivity"]
    assert inc["value"] == pytest.approx((170 - 110) / (1300 - 1000)) and inc["window"] == {"start_fy": 2021, "end_fy": 2024}
    assert ok["investment_pattern"] == "INVESTMENT_EXPANSION_RETURNS_SUPPORTED" and ok["evidence_status"] == "INCREMENTAL_RETURN_ABOVE_CALLER_HURDLE"
    below = lt.investment_deficit_diagnosis(history(GROWING), incremental_return_hurdle=0.5)
    assert below["investment_pattern"] == "INVESTMENT_EXPANSION_WATCH" and below["evidence_status"] == "INCREMENTAL_RETURN_NOT_ABOVE_CALLER_HURDLE"
    short = lt.investment_deficit_diagnosis(history(GROWING[-2:]), incremental_return_hurdle=0.01)
    assert short["investment_pattern"] == "INVESTMENT_EXPANSION_WATCH" and short["evidence_status"].startswith("RETURN_ON_INCREMENTAL_CAPITAL_UNAVAILABLE")


def test_mixed_units_refused_by_every_cross_year_measure():
    rows = history(GROWING)
    rows[0]["unit"], rows[1]["unit"] = "VND", "BILLION_VND"
    assert lt.investment_deficit_diagnosis(rows)["investment_pattern"] == "UNAVAILABLE"
    assert lt.incremental_equity_productivity(rows, start_fy=2021, end_fy=2024)["incremental_roe"]["status"] == "INPUT_MISMATCH"
    assert lt.sustainable_roe(rows)["sustainable_roe"]["status"] == "INPUT_MISMATCH"
    assert "PANEL_MIXED_UNIT" in lt.panel_identity(rows)["mismatch_problems"]
    scoped = history(GROWING)
    scoped[0]["fiscal_scope"], scoped[1]["fiscal_scope"] = "CONSOLIDATED", "SEPARATE"
    assert "PANEL_MIXED_FISCAL_SCOPE" in lt.panel_identity(scoped)["mismatch_problems"]
