"""EV bridge integrity: NCI, associates, scope/period consistency. Synthetic cases only."""
from copy import deepcopy

import pytest

from stocklookup_core.valuation import provider_research_valuation as d3
from tests.test_provider_research_valuation import case, NCI


def comp(result, name):
    return next(c for c in result["EV"]["ev_bridge"]["components"] if c["component"] == name)


def with_op_flag(args, flag):
    next(r for r in args["rows"] if r["canonical_metric"] == "operating_profit")["associate_income_treatment"] = flag
    return args


def test_nci_is_added_at_book_value_and_labelled_as_approximation():
    result = d3.evaluate(**case(NCI))
    ev = result["EV"]
    assert ev["status"] == "RESEARCH_USABLE"
    assert ev["value"] == 1000 + 200 + 60 - 50
    assert "non_controlling_interests_book" in ev["formula"]
    assert {"EV_BRIDGE_INCLUDES_NON_CONTROLLING_INTERESTS_AT_BOOK_VALUE"} <= set(ev["labels"])
    assert "NCI_AT_BOOK_VALUE_NOT_MARKET_VALUE" in ev["limitations"]
    nci = comp(result, "non_controlling_interests")
    assert (nci["value"], nci["status"], nci["sign"]) == (60, "BOOK_VALUE_APPROXIMATION", "+")
    assert result["EV"]["ev_bridge"]["nci_basis"] == "DERIVED_TOTAL_MINUS_PARENT_EQUITY_BOOK_VALUE"
    assert comp(result, "market_cap")["status"] == "QUALIFIED_INPUT"
    assert comp(result, "cash_and_equivalents")["sign"] == "-"
    # Downstream multiples inherit the corrected numerator.
    assert result["EV/EBITDA"]["value"] == pytest.approx(1210 / 160)
    assert result["EV/Sales"]["value"] == pytest.approx(1210 / 2000)


def test_zero_nci_when_parent_equals_total_is_a_resolved_zero_not_missing():
    result = d3.evaluate(**case({"parent_equity": 500, "total_equity": 500}))
    assert result["EV"]["value"] == 1150
    assert comp(result, "non_controlling_interests")["value"] == 0


def test_printed_nci_row_is_preferred_when_the_grant_covers_it():
    args = case({"parent_equity": 500, "total_equity": 560, "non_controlling_interests": 60})
    result = d3.evaluate(**args)
    assert result["EV"]["value"] == 1210
    assert result["EV"]["ev_bridge"]["nci_basis"] == "PRINTED_NCI_BOOK_VALUE"


def test_ambiguous_single_equity_row_never_guesses_nci_and_blocks_only_ev():
    result = d3.evaluate(**case())
    assert result["EV"]["status"] == "INPUT_BLOCKED" and result["EV"]["value"] is None
    assert "EV_NCI_UNRESOLVED" in result["EV"]["blocker_reason_codes"]
    assert comp(result, "non_controlling_interests")["status"] == "UNAVAILABLE"
    assert comp(result, "interest_bearing_debt_incl_finance_leases")["value"] == 200  # other legs still visible
    assert result["EV/EBITDA"]["value"] is None and result["EV/Sales"]["value"] is None
    # Unrelated valid research is untouched.
    for metric, value in {"P/E": 10, "P/S": .5, "EBITDA": 160, "ROE": .2, "EPS": 10}.items():
        assert result[metric]["value"] == pytest.approx(value)


@pytest.mark.parametrize("parent,total,provider,period", [
    (500, 560, "VCI", "2025-09-30"),   # balance dates differ
    (500, 560, "KBS", "2025-12-31"),   # providers differ
    (600, 560, "VCI", "2025-12-31"),   # parent > total -> negative NCI collision
])
def test_nci_derivation_requires_same_provider_period_and_sane_sign(parent, total, provider, period):
    args = case({"parent_equity": parent, "total_equity": total})
    row = next(r for r in args["rows"] if r["canonical_metric"] == "total_equity")
    row["period_end"] = period
    if provider != "VCI":
        row["source_lineage"]["provider"] = provider
        args["rights"]["grants"].append({**deepcopy(args["rights"]["grants"][0]), "provider": provider})
    assert d3.evaluate(**args)["EV"]["value"] is None


def test_associates_deducted_only_when_their_income_is_excluded_from_the_denominator():
    base = {**NCI, "investments_in_associates": 40}
    result = d3.evaluate(**with_op_flag(case(base), "EXCLUDED"))
    assert result["EV"]["value"] == 1210 - 40
    assert "investments_in_associates_book" in result["EV"]["formula"]
    assoc = comp(result, "investments_in_associates")
    assert (assoc["value"], assoc["sign"], assoc["status"]) == (40, "-", "BOOK_VALUE_APPROXIMATION")


def test_associates_stay_in_ev_when_income_is_inside_operating_profit():
    result = d3.evaluate(**with_op_flag(case({**NCI, "investments_in_associates": 40}), "INCLUDED"))
    assert result["EV"]["value"] == 1210
    assert comp(result, "investments_in_associates")["status"] == "NOT_DEDUCTED_INCLUDED"


def test_unresolved_associate_treatment_is_flagged_with_sensitivity_not_guessed():
    result = d3.evaluate(**case({**NCI, "investments_in_associates": 40}))
    assert result["EV"]["value"] == 1210
    assert "ASSOCIATES_TREATMENT_UNRESOLVED" in result["EV"]["labels"]
    assoc = comp(result, "investments_in_associates")
    assert assoc["status"] == "NOT_DEDUCTED_UNRESOLVED" and assoc["sensitivity_if_deducted"] == 1170


def test_excluded_income_without_retained_associate_balance_blocks_ev():
    result = d3.evaluate(**with_op_flag(case(NCI), "EXCLUDED"))
    assert result["EV"]["value"] is None
    assert any(code.startswith("PROVIDER_FIELD_NOT_AVAILABLE:investments_in_associates")
               for code in result["EV"]["blocker_reason_codes"])


@pytest.mark.parametrize("entity", ["bank", "securities", "finance_company", "insurance"])
def test_financial_institutions_never_get_an_industrial_ev(entity):
    args = case({**NCI, "investments_in_associates": 40})
    args["entity"] = entity
    result = d3.evaluate(**args)
    for metric in ("EV", "EV/EBITDA", "EV/Sales"):
        assert result[metric]["status"] == "NOT_APPLICABLE" and result[metric]["value"] is None
    assert result["P/B"]["value"] == pytest.approx(2) and result["ROE"]["value"] == pytest.approx(.2)


def test_public_surface_never_carries_bridge_amounts_and_inputs_are_not_mutated():
    args = case(NCI)
    before = deepcopy(args["rows"])
    result = d3.evaluate(**args)
    assert args["rows"] == before
    public = d3.project_surface(result)
    assert "ev_bridge" not in public["EV"] and public["EV"].get("value") is None
    assert "1210" not in repr(public) and "'value': 60" not in repr(public)


def test_ev_ratios_take_their_period_from_the_flow_denominator():
    result = d3.evaluate(**case(NCI))
    ev, sales, ebitda = result["EV"], result["EV/Sales"], result["EV/EBITDA"]
    assert ev["period_semantics"] == "POINT_IN_TIME_BALANCE_SHEET"
    assert sales["status"] == ebitda["status"] == "RESEARCH_USABLE"
    assert sales["period_semantics"] == sales["denominator_period_semantics"] == "ANNUAL"
    assert ebitda["period_semantics"] == ebitda["denominator_period_semantics"] == "ANNUAL"
    assert sales["formula"] == "research_EV / reported_annual_revenue"
    for name in ("P/S", "P/S_REPORTED_PERIOD"):
        assert result[name]["formula"] == "current_market_cap / reported_annual_revenue"
        assert result[name]["denominator_period_semantics"] == "ANNUAL"
    assert result["P/S_TTM"]["calculation_basis"] == "current_market_cap / TTM_revenue"  # blocked: no TTM row
    assert "NOT_ANNUALIZED" not in sales["calculation_basis"]
