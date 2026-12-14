import unittest
from decimal import Decimal as D

from stocklookup_core.decision.company_research_cards import build_card, OWNER
from stocklookup_core.decision.company_research_sector_metrics import financial, real_estate


class Sector(unittest.TestCase):
    def test_reserve(self):
        for reserve, expected in ((2, D(".12")), (1, None), (None, None)):
            row = dict(sales=100, total_pat=13, parent_pat=10, minority=1, total_equity=100, nci=0)
            row["700074"] = reserve
            result = build_card("SSI", "SECURITIES", {1: row, 2: row})["years"][2]
            self.assertEqual(result["sector"]["parent_roe"]["value"], expected)
            if expected:
                self.assertEqual(result["core"][OWNER]["value"], 12)
                self.assertEqual(result["core"]["parent_pat"]["value"], 10)
        row["total_pat"] = 11
        r = build_card("SSI", "SECURITIES", {1: row, 2: row})
        self.assertEqual(r["years"][2]["sector"]["parent_roe"]["value"], D(".1"))

    def test_exclusion(self):
        for form in ("BANK", "FINANCE_CO", "SECURITIES"):
            card = build_card("ABC", form, {1: dict(sales=10, total_pat=1)})
            self.assertTrue(all(m["status"] == "NOT_APPLICABLE" and m["reason"]
                                for m in card["years"][1]["metrics"].values()))
            self.assertEqual(card["summary"]["issuance_dependence"]["status"], "NOT_APPLICABLE")

    def test_bank(self):
        r = {"412100": 120, "412200": -6, "421900": 10, "12700": 300,
             "13000": 100, "413200": 10, "413300": 20, "413600": 30}
        for form in ("BANK", "FINANCE_CO"):
            m = financial(form, r, {"412100": 100, "12700": 100})
            self.assertEqual(m["gross_loan_growth"]["value"], D(".2"))
            self.assertEqual(m["funding_other"]["value"], D(".4"))
            self.assertEqual(m["ALLOWANCE_TO_GROSS_LOANS"]["value"], D(".05"))
            self.assertEqual(m["NII_TO_AVG_ASSETS"]["value"], D(".05"))
            self.assertEqual(m["NII_TO_AVG_ASSETS"]["status"], "PROXY")
        r["13000"] = 50
        self.assertEqual(financial("BANK", r, {})["funding_other"]["status"], "NON_COMPARABLE")

    def test_real_estate(self):
        rows = {y: dict(sales=100, inventory=90, wip=10, cogs=20, advances_st=30, advances_lt=10,
                        short=20, long=60, convertible=2, cash=10, htm=2, total_equity=100,
                        unearned_st=y, unearned_lt=5, cfo=-2, total_pat=4) for y in range(5)}
        card = build_card("KBC", "NON_FINANCE", rows)
        self.assertEqual(card["cash_context"], "RE_CYCLE_CONTEXT")
        m = card["years"][4]["sector"]
        for key, expected in dict(presales_coverage=".4", inventory_years="5", net_debt_to_equity=".7",
                                  liquidity_12m=".6", cfo_to_pat_3y="-.5", cfo_to_pat_5y="-.5",
                                  unearned_revenue="9", delta_unearned_revenue="1").items():
            self.assertEqual(m[key]["value"], D(expected))
        self.assertEqual(m["interest_capitalisation"]["reason"], "NOTES_ONLY")
        del rows[3]
        self.assertEqual(real_estate(rows, 4)["inventory_years"]["status"], "UNAVAILABLE")
