"""Synthetic contracts plus opt-in-by-presence private workstation parity."""
import csv
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from stocklookup_core.decision import company_research_cards as c
from tools import run_company_research_cards as runner


def row(**changes):
    values = dict(sales=100, total_pat=10, parent_pat=9, minority=1, total_equity=80,
                  nci=5, short=10, long=20, convertible=2, cash=5, investments=4,
                  associates=3, assets=200, gross_profit=40, selling=5, admin=10,
                  interest=5, cfo=8, cfo_before_wc=20, reported_capex=-8, depreciation=4,
                  issuance=4, cip=20, fixed=40, receivables_change=-5, inventory_change=2,
                  payables_change=3, prepayments_change=-2, trading_securities_change=-4,
                  interest_paid=-3, cit_paid=-3)
    return dict(values, **changes)


def card(rows):
    return c.build_card("ABC", "NON_FINANCE", rows)


class Cards(unittest.TestCase):
    def setUp(self):
        self.card = card({1: row(), 2: row(), 3: row(sales=125, gross_profit=60)})
        self.metrics = self.card["years"][3]["metrics"]

    def test_wc(self):
        self.assertEqual([self.metrics[k]["value"] for k in (
            "pure_wc_cash_impact", "trading_securities_change", "interest_paid", "cit_paid",
            "reconciliation_cfo_minus_l08")], [-2, -4, -3, -3, -12])

    def test_direct_and_missing(self):
        for r in (row(_direct=True), row(receivables_change=None)):
            m = card({1: r})["years"][1]["metrics"]
            self.assertEqual(m["pure_wc_cash_impact"]["status"], "UNAVAILABLE")
        with self.assertRaises(ValueError):
            c.cash_basis({"lines": {"rows": [[31130, "wrong"]]}}, {})

    def test_accruals_and_issuance(self):
        self.assertEqual(self.metrics["cash_flow_accruals"]["value"], D(".01"))
        self.assertEqual(self.card["summary"]["cash_flow_accruals"]["value"], D(".01"))
        self.assertEqual(self.card["summary"]["issuance_dependence"]["value"], D(".1"))

    def test_profitability(self):
        for key, expected in dict(gross_profitability=".3", delta_gross_margin=".08",
                                  delta_asset_turnover=".125", ebit_to_interest="9",
                                  operating_ebit="45", nopat="36", capital="100", roic=".36").items():
            self.assertEqual(self.metrics[key]["value"], D(expected))
        self.assertEqual(self.metrics["roic"]["status"], "PROXY")

    def test_incremental(self):
        for k in (3, 5):
            for growth in (-1, 0, 4, 5):
                m = c.incremental({7: 20, 7-k: 10}, {6: 100+growth, 6-k: 100}, 7, k)
                if growth == 5:
                    self.assertEqual(m["value"], 2)
                else:
                    self.assertEqual(m["reason"], "UNQUALIFIED")
        self.assertEqual(self.metrics["incremental_roic_3y"]["status"], "UNAVAILABLE")

    def test_cycle(self):
        rows = {1: row(), 2: row(), 3: row(cip=30, reported_capex=-12),
                4: row(fixed=50), 5: row(fixed=50, sales=110, cfo=9),
                6: row(fixed=50, sales=120, cfo=10), 7: row(long=30)}
        states = [r["metrics"]["investment_cycle"]["value"] for r in card(rows)["years"].values()]
        self.assertEqual(states, ["UNKNOWN", "UNKNOWN", "INVESTING", "AWAITING_RAMP_UP",
                                  "AWAITING_RAMP_UP", "RECOVERY_CONFIRMED", "DETERIORATION_RISK"])
        rows[4] = row(cip=30)
        self.assertEqual(card(rows)["years"][4]["metrics"]["investment_cycle"]["value"], "MIXED_EVIDENCE")

    def test_cagr_and_short(self):
        rows = {1: row(parent_pat=1, total_pat=2), 2: row(_months=6), 3: row()}
        result = card(rows)
        self.assertNotIn(2, result["years"])
        self.assertEqual(result["start_years"][1]["flags"], ["BASE_TROUGH_UNDETERMINED"])
        grow = {y: row(parent_pat=y, total_pat=y + 1) for y in (1, 2, 3, 4)}
        self.assertEqual([card(grow)["start_years"][y]["flags"] for y in (2, 3)], [[], []])
        dip = {y: row(parent_pat=p, total_pat=p + 1) for y, p in ((1, 5), (2, 2), (3, 6), (4, 7))}
        self.assertEqual(card(dip)["start_years"][2]["flags"], ["DEPRESSED_BASE"])
        self.assertEqual(result["start_years"][1]["parent_pat"]["value"], 2)
        rows[1]["parent_pat"] = -1
        self.assertEqual(c.cagr(rows, "parent_pat", 1, 3)["status"], "NON_COMPARABLE")
        self.assertEqual(c.periods(2025, 2), ["2024-Q3", "2024-Q4", "2025-Q1", "2025-Q2"])

    def test_no_summing_eps_ytd_balances(self):
        q = {i: dict(eps=3, cash=i, cfo=i, sales=3) for i in range(4)}
        r, _ = c.roll(q, list(q), ["eps", "cfo", "sales"], ["cash"], {"cfo"})
        self.assertEqual(r, dict(eps=None, cash=3, cfo=3, sales=12))
        self.assertFalse(c.roll(q, [1, 2, 3], [], [])[0])

    def test_suspect(self):
        rows = {1: row(), 2: row(cfo=0), 3: row()}
        self.assertEqual(card(rows)["years"][2]["core"]["cfo"]["reason"], "SUSPECT_ZERO")
        self.assertEqual(rows[2]["cfo"], 0)

    def test_overrides(self):
        for y, eps in ((2016, 159), (2024, 80)):
            r = c.build_card("KDH", "NON_FINANCE", {y: row(eps=eps)})
            self.assertEqual(r["years"][y]["core"]["eps"]["reason"], "WITHHELD_SOURCE_CONTRADICTED")
            with self.assertRaises(ValueError):
                c.build_card("KDH", "NON_FINANCE", {y: row(eps=eps+1)})


BASE = Path(__file__).resolve().parents[3]
ACCOUNT = BASE / "data-landing/algolab-eval-20261213/account"
REFERENCE = BASE / "tools/retro_cards/out"


@unittest.skipUnless(ACCOUNT.is_dir() and REFERENCE.is_dir(), "private workstation inputs absent")
class PrivateParity(unittest.TestCase):
    def test_reference(self):
        with (REFERENCE / "profile.csv").open(encoding="utf-8-sig") as stream:
            profiles = {r["ticker"]: r for r in csv.DictReader(stream)}
        checked = set()
        for result in runner.load(ACCOUNT):
            t = result["ticker"]
            if t not in {"HPG", "SSI", "EVF", "KDH", "FPT"}:
                continue
            checked.add(t)
            lines = (REFERENCE / "cards" / (t+".md")).read_text(encoding="utf-8").splitlines()
            for y, data in result["years"].items():
                core = data["core"]
                actual = [line.split(" | ")[1:4] for line in lines if line.startswith(f"| {y} | ")]
                expected = [f"{core[k]['value']:,.1f}" for k in ("sales", "total_pat", "parent_pat")]
                self.assertEqual([s.rstrip(" |") for s in actual[0]], expected)
                if result["template"] == "NON_FINANCE":
                    self.assertEqual(actual[1][0], f"{core['cfo']['value']:,.1f}")
                    self.assertEqual(actual[1][1], f"{core['cfo_before_wc']['value']:,.1f}")
            if result["template"] == "NON_FINANCE":
                for k, field in (("medROE%", "median_parent_roe"), ("ΣCFO/ΣPAT", "cfo_to_pat"),
                                 ("Σ(CFO after capex)/ΣPAT", "after_capex_to_pat")):
                    self.assertAlmostEqual(result["summary"][field]["value"],
                                           D(profiles[t][k])/(100 if k.endswith("%") else 1))
            else:
                for key in ("LOANS_INCL_MARGIN_TO_EQUITY", "NII_TO_AVG_ASSETS", "ALLOWANCE_TO_GROSS_LOANS"):
                    if key in result["years"][2025]["sector"]:
                        line = next(s for s in lines if s.startswith("| "+key+" |"))
                        for y, text in zip(result["years"].values(), line.split(" | ")[1:], strict=True):
                            v = y["sector"][key]
                            fmt = ".2f" if key.startswith("LOANS") else ".1%"
                            self.assertEqual(text.rstrip(" |"), v["status"]+" "+format(v["value"], fmt))
        self.assertEqual(checked, {"HPG", "SSI", "EVF", "KDH", "FPT"})

    def test_determinism(self):
        runner.SCRATCH.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=runner.SCRATCH) as tmp:
            a, b = Path(tmp)/"a", Path(tmp)/"b"
            self.assertEqual(runner.run(ACCOUNT, a), runner.run(ACCOUNT, b))
            def contents(root):
                return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(contents(a), contents(b))
