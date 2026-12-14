"""Synthetic contracts plus opt-in-by-presence private workstation parity."""
import csv
import json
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


class Reconciliation(unittest.TestCase):
    def decision(self, **changes):
        base = dict(ticker="ABC", year="2025", field="cfo", source="V_OWNER_AUDITED_FY",
                    ref="12345678901", algolab="8000000000", category="AUDIT_ADJUSTMENT",
                    verification_status="VERIFIED", source_at_fault="ALGOLAB_UNAUDITED")
        return dict(base, **changes)

    def setUp(self):
        self.rows = {2024: row(), 2025: row(eps=123)}

    def build(self, *decisions):
        return c.build_card("ABC", "NON_FINANCE", self.rows, reconciliation=decisions)

    def test_units_recompute_provenance_and_order(self):
        decisions = [self.decision(), self.decision(field="eps", algolab="123", ref="456")]
        out = self.build(*decisions)
        self.assertEqual(out, self.build(*reversed(decisions)))
        core = out["years"][2025]["core"]
        self.assertEqual(core[c.p2.AFTER]["value"], D("4.345678901"))
        self.assertEqual(core["eps"]["value"], 456)
        self.assertEqual(core["cfo"]["provenance"]["original"], 8)
        self.assertEqual(core["cfo"]["provenance"]["source"], "RECONCILED_VOWNER_AUDITED")
        self.assertEqual(out["summary"]["cfo_to_pat"]["value"], D("20.345678901")/20)
        self.assertEqual(out["reconciliation"]["counts"]["replaced"], 2)
        self.assertIn("Đối chiếu số liệu", runner.markdown(out))
        self.assertEqual(self.rows[2025]["cfo"], 8)
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.build(self.decision(algolab="8"))

    def test_calendar_is_data_driven(self):
        out = self.build(self.decision(source_at_fault="ALGOLAB_CALENDAR_ANNUAL"))
        self.assertEqual(out["reconciliation"]["fiscal_year_flag"], "FISCAL_YEAR_NOT_CALENDAR")
        year = out["years"][2025]
        self.assertEqual(year["core"]["cfo"]["value"], 8)
        for value in (out["summary"]["cfo_to_pat"], out["start_years"][2024]["sales"],
                      year["metrics"]["delta_gross_margin"], year["core"]["average_parent_roe"],
                      out["valuation"]["windows"]["5y"]["measures"]["pe_eps"]):
            self.assertEqual(value["status"], "NON_COMPARABLE")
            self.assertIsNone(value["value"])
            self.assertIn("calendar", value["reason"])
        self.assertTrue(all(d["status"] == "NON_COMPARABLE" for d in year["discovery"].values()))

    def test_note_only_and_default(self):
        baseline = card(self.rows)
        self.assertNotIn("reconciliation", baseline)
        self.assertNotIn("Đối chiếu số liệu", runner.markdown(baseline))
        for change in (dict(source_at_fault="V_OWNER"), dict(verification_status="UNVERIFIED"),
                       dict(category="VERIFIED_RESTATEMENT"), dict(category="UNRESOLVED"),
                       dict(source_at_fault="VINTAGE_DIFF_TT99"), dict(category="RECLASSIFICATION")):
            d = self.decision(**change)
            out = self.build(d)
            self.assertEqual(out["summary"], baseline["summary"])
            self.assertEqual(out["reconciliation"]["counts"]["noted"], 1)
            value = out["years"][2025]["core"]["cfo"]
            self.assertEqual(value["value"], 8)
            self.assertEqual(value["provenance"]["category"], d["category"])

    def test_verified_parent_survives_legacy_mapping_hold(self):
        decision = self.decision(ticker="ACV", field="pat", source_at_fault="ALGOLAB",
                                 category="MAPPING_ERROR", algolab="9000000000", ref="9500000000")
        out = c.build_card("ACV", "NON_FINANCE", self.rows, reconciliation=[decision])
        self.assertEqual(out["years"][2025]["core"]["parent_pat"]["value"], D("9.5"))
        self.assertIsNone(out["years"][2024]["core"]["parent_pat"]["value"])

    def test_runner_overlay_and_csv_linkage(self):
        runner.SCRATCH.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=runner.SCRATCH) as tmp:
            root = Path(tmp)
            account = root / "account"
            account.mkdir()
            for kind, lines in (("income", [(21001, 100), (23003, 10)]), ("cash", [(32000, 8)])):
                data = dict(symbol="ABC", statement=kind, period="annual", form="NON_FINANCE",
                            lines=dict(columns=[None]*4+["2025"],
                                       rows=[[code, "", None, None, value] for code, value in lines]))
                (account / f"ABC_{kind}_annual.json").write_text(json.dumps(dict(status="ok", data=data)))
            for name, record in (("diff_classification.csv", self.decision()),
                                 ("algolab_vs_verified_all.csv", self.decision(cls="DIFF"))):
                with (root / name).open("w", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(record))
                    writer.writeheader()
                    writer.writerow(record)
            for name in ("first", "second"):
                runner.run(account, root / name, reconciliation_dir=root)
            for path in (root / "first").rglob("*"):
                if path.is_file():
                    self.assertEqual(path.read_bytes(), (root / "second" / path.relative_to(root / "first")).read_bytes())
            with (root / "first/profile.csv").open() as stream:
                self.assertEqual(next(csv.DictReader(stream))["reconciled_cells"], "1")
            runner.run(account, root / "plain")
            self.assertNotIn("reconciled_cells", (root / "plain/profile.csv").read_text())
            comparison = root / "algolab_vs_verified_all.csv"
            comparison.write_text(comparison.read_text().replace("8000000000", "9000000000"))
            with self.assertRaisesRegex(ValueError, "Unmatched"):
                runner.read_reconciliation(root)


class AuditEvidence(unittest.TestCase):
    clean = "Chấp nhận toàn phần"
    emphasis = "Chấp nhận toàn phần - Có đoạn ghi thêm ý kiến"
    qualified = "Chấp nhận từng phần - Ngoại trừ"

    def observation(self, label, opinion):
        return dict(ticker="ABC", period_label=label, audit_opinion=opinion,
                    audit_status="Kiểm toán" if label.startswith("Năm/") else "Soát xét",
                    auditor="A", vendor_audit_sign_date="01-01-2026", source_sha256="a"*64)

    def test_classification(self):
        for opinion, expected in [
            (self.clean, "UNMODIFIED"), (self.emphasis, "UNMODIFIED_WITH_EMPHASIS"),
            (self.qualified, "QUALIFIED_EXCEPT_FOR"),
            ("Có kiểm toán nhưng thiếu ý kiến kiểm toán", "AUDITED_OPINION_MISSING"),
            (None, "AUDITED_OPINION_MISSING"), ("other", "UNKNOWN"),
        ]:
            self.assertEqual(c.opinion_class("Kiểm toán", opinion), expected)
        self.assertEqual(c.opinion_class("Chưa kiểm toán", None), "NOT_AUDITED")

    def test_conflict_and_order(self):
        first = self.observation("Năm/2025", self.clean)
        second = dict(first, audit_opinion=self.qualified, auditor="B", source_sha256="b"*64)
        result = c.audit_block("ABC", [second, first, second])
        self.assertEqual(result, c.audit_block("ABC", [first, second]))
        entry, = result["audit_evidence"]["entries"]
        self.assertEqual(entry["opinion_class"], "CONFLICT")
        self.assertEqual({(v["audit_opinion"], v["auditor"]) for v in entry["observations"]},
                         {(self.clean, "A"), (self.qualified, "B")})
        self.assertEqual(result["audit_flags"], [])

    def test_missing(self):
        self.assertEqual(card({2025: row()})["audit_flags"], ["NO_VOWNER_COVERAGE"])
        other = dict(self.observation("Năm/2025", self.clean), ticker="XYZ")
        result = c.audit_block("ABC", [other, self.observation("Quý 1/2026", self.qualified)])
        self.assertEqual(result["audit_flags"], ["NO_VOWNER_COVERAGE"])
        self.assertIsNone(result["audit_evidence"]["latest_annual_opinion_class"])

    def test_independent_windows(self):
        rows = [self.observation("6 tháng/2026", self.qualified),
                self.observation("Năm/2024", self.emphasis),
                self.observation("Năm/2025", self.qualified)]
        result = c.build_card("ABC", "NON_FINANCE", {2025: row()}, audit_rows=rows)
        self.assertEqual(result["audit_flags"], ["LATEST_ANNUAL_QUALIFIED", "LATEST_REVIEW_QUALIFIED",
                                                 "EMPHASIS_OF_MATTER_RECENT"])
        self.assertIn("Ý kiến kiểm toán (V-OWNER)", runner.markdown(result))
        rows.extend([self.observation("Năm/2026", self.clean),
                     self.observation("6 tháng/2027", self.emphasis)])
        self.assertEqual(c.audit_block("ABC", rows)["audit_flags"], ["EMPHASIS_OF_MATTER_RECENT"])
        rows.append(self.observation("6 tháng/2028", self.clean))
        self.assertEqual(c.audit_block("ABC", rows)["audit_flags"], [])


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


class Valuation(unittest.TestCase):
    def setUp(self):
        self.rows = {y: row(eps=100, pbt=20, tax=10, shares=10000000) for y in range(2020, 2026)}
        self.pb = dict(status="RESEARCH_USABLE", value=2, reporting_period="2026-Q1",
                       calculation_basis="current_market_cap / reported_equity",
                       reported_equity_vnd=100*c.BILLION, provider="A", share_basis_date="2026-03-31")
        self.index = dict(current_share_count=10000000, metrics=dict(pb=self.pb))

    def test_proxy_and_normalisation(self):
        lens = c.valuation_lens(c.build_card("HPG", "NON_FINANCE", self.rows), self.index)
        self.assertEqual(lens["hierarchy"], "MARGIN_PRIMARY")
        books = lens["books"]
        self.assertEqual(books["consolidated_pb"]["class"], "OBSERVED")
        self.assertEqual(books["parent_pb"]["value"], D(200)/75)
        self.assertIn("PERIODS_DIFFER", books["parent_pb"]["reason"])
        self.assertEqual(books["nci_equity_share"]["value"], D(5)/80)
        m = lens["windows"]["5y"]["measures"]
        self.assertEqual(m["pe_eps"]["value"], 200)
        self.assertEqual(m["pe_roe"]["value"], D(200)/9)
        self.assertEqual(m["normalised_ebit"]["value"], 25)
        self.assertEqual(m["ni_margin"]["value"], 9)
        self.assertEqual(m["pe_margin"]["value"], D(200)/9)
        self.assertEqual(lens["reverse_dcf"]["status"], "NOT_CONFIGURED")

    def test_missing_and_nonpositive(self):
        self.assertEqual(c.valuation_lens(card(self.rows))["books"]["parent_pb"]["reason"], "MISSING_INDEX_ROW")
        self.rows[2025].update(total_equity=4)
        lens = c.valuation_lens(card(self.rows), self.index)
        self.assertEqual(lens["books"]["parent_pb"]["status"], "UNQUALIFIED")
        self.assertIsNone(lens["windows"]["full"]["measures"]["ni_roe"]["value"])
        self.pb["reported_equity_vnd"] = -1
        self.assertIsNone(c.valuation_lens(card(self.rows), self.index)["books"]["implied_market_cap"]["value"])

    def test_bvps_requires_matched_shares_and_period(self):
        del self.pb["reported_equity_vnd"]
        bv = dict(self.pb, value=10000, reporting_period="2026-Q3",
                  calculation_basis="reported_equity / current_share_count_NOT_COMMON_EQUITY_ADJUSTED")
        self.index["metrics"]["bvps"] = bv
        def books():
            return c.valuation_lens(card(self.rows), self.index)["books"]
        def cap():
            return books()["implied_market_cap"]["value"]
        # Unmatched BVPS period: fall back to the labelled FY equity-mix proxy, never BVPS.
        self.assertEqual(cap(), 160)
        self.assertIn("PERIOD_MISMATCH", books()["implied_market_cap"]["reason"])
        bv["reporting_period"] = "2026-Q1"
        self.assertEqual(cap(), 200)
        del self.index["current_share_count"]
        self.assertEqual(cap(), 160)

    def test_parent_pb_fy_mix_fallback(self):
        del self.pb["reported_equity_vnd"]
        b = c.valuation_lens(card(self.rows), self.index)["books"]
        frac = b["nci_equity_share"]["value"]
        self.assertAlmostEqual(float(b["parent_pb"]["value"]), float(self.pb["value"]) / (1 - float(frac)), places=9)
        self.assertEqual(b["parent_pb"]["status"], "PROXY")

    def test_financial_short(self):
        lens = c.valuation_lens(c.build_card("ABC", "BANK", {2025: row()}))
        self.assertEqual(lens["positions"]["parent_pat"]["status"], "INSUFFICIENT_HISTORY")
        self.assertEqual(lens["reverse_dcf"]["class"], "NOT_APPLICABLE")
        self.assertEqual(lens["windows"]["full"]["measures"]["ni_margin"]["status"], "NOT_APPLICABLE")
        self.assertEqual(lens["hierarchy"], "ROE_PRIMARY")

    def test_eps_override_losses_and_rank(self):
        self.rows[2024].update(eps=80)
        self.rows[2025].update(eps=-200, parent_pat=-9, total_pat=-10, minority=-1, shares=12000000)
        def measures(ticker):
            return c.valuation_lens(c.build_card(ticker, "NON_FINANCE", self.rows))["windows"]["5y"]["measures"]
        self.assertIsNone(measures("KDH")["mean_parent_eps"]["value"])
        self.assertEqual(measures("FPT")["mean_parent_eps"]["value"], 36)
        self.assertEqual(measures("FPT")["share_count_change"]["reason"], "SHARE_COUNT_INCREASE")
        self.assertEqual(c._position([1, 2, 4, 5, 4], 4)["reason"], "REPORTED_EARNINGS_HIGH_IN_OWN_HISTORY")
        self.assertEqual(c._position([1, 2, 4, 5, 3], 3)["value"], 3)

    def test_reverse_dcf(self):
        grid = {"r": [0.1], "N": [5], "g_T": [0]}
        self.assertEqual(c.solve_growth(10, -1, .1, 5, 0)["status"], "NO_ROOT")
        self.assertEqual(c.solve_growth(10, 100, .1, 5, .1)["status"], "NO_ROOT")
        self.assertAlmostEqual(float(c.solve_growth(10, 100, .1, 5, 0)["value"]), 0)
        for n in (9, 10):
            scenario = c.reverse_grid(grid, False, ev=100, latest=n,
                                      fcff={y: 10 for y in range(1, n+1)})["scenarios"][0]
            self.assertEqual(scenario["windows"], n-5)
            self.assertEqual(scenario["headroom"]["status"], "INSUFFICIENT_SAMPLE" if n == 9 else "VALID")
        self.assertEqual(c.reverse_grid(grid, False)["scenarios"][0]["growth"]["class"], "UNQUALIFIED")
        with self.assertRaises(ValueError):
            c.reverse_grid({}, False)

    def test_peer_order(self):
        cards = [c.build_card(t, "NON_FINANCE", self.rows) for t in ("NKG", "HPG")]
        for item in cards:
            item["valuation"] = c.valuation_lens(item)
        peers = c.peer_tables(cards)["Basic resources"]
        self.assertEqual([r["ticker"] for r in peers], ["HPG", "NKG"])
        self.assertEqual(set(peers[0]), {"ticker", "parent_pb", "mean_parent_roe", "pe_eps", "pe_roe", "pe_margin"})


class AuditAdjustmentOverlay(unittest.TestCase):
    def test_omission_preserves_original_card_and_profile(self):
        no_overlay = c.build_card("HPG", "NON_FINANCE", {2025: row()})
        self.assertNotIn("audit_adjustment_evidence", no_overlay)

    def test_runner_with_audit_adjustments_dir(self):
        from tests.test_historical_evidence_utilization import PARTIAL_FIELDS, VERIFIED_FIELDS, _base_audit_row, _write_csv
        runner.SCRATCH.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as tmp, TemporaryDirectory(dir=runner.SCRATCH) as out:
            root = Path(tmp)
            acc = root / "account"
            acc.mkdir()
            adj = root / "audit_adj"
            adj.mkdir()
            for kind, lines in (("income", [(21001, 100), (23003, 10), (23000, 9), (23500, 1)]),
                                ("balance", [(14000, 80), (14240, 5)]),
                                ("cash", [(32000, 8), (32100, -4)])):
                data = dict(symbol="HPG", statement=kind, period="annual", form="NON_FINANCE",
                            lines=dict(columns=[None]*4+["2025"],
                                       rows=[[code, "", None, None, value] for code, value in lines]))
                (acc / f"HPG_{kind}_annual.json").write_text(json.dumps(dict(status="ok", data=data)), encoding="utf-8")
            _write_csv(adj / "audit_adjustments_verified.csv", VERIFIED_FIELDS, [_base_audit_row()])
            _write_csv(adj / "audit_adjustments_partial.csv", PARTIAL_FIELDS, [])

            out_dir = Path(out)
            self.assertEqual(runner.run(acc, out_dir, audit_adjustments_dir=adj), 1)
            card_json = json.loads((out_dir / "cards" / "HPG.json").read_text(encoding="utf-8"))
            self.assertEqual(card_json["audit_adjustment_evidence"]["verified_count"], 1)
            self.assertIn("Điều chỉnh kiểm toán (BCTC gốc)", (out_dir / "cards" / "HPG.md").read_text(encoding="utf-8"))
            with (out_dir / "profile.csv").open(encoding="utf-8") as fh:
                prof = list(csv.DictReader(fh))
            self.assertEqual(prof[0]["audit_adj_verified_n"], "1")
            self.assertIn("PARENT_NCI_REALLOCATION_OBSERVED", prof[0]["audit_adj_flags"])


class ResearchExtensions(unittest.TestCase):
    def rows(self, **changes):
        return {y: row(eps=100, pbt=20, tax=10, shares=10000000, **changes) for y in range(2020, 2026)}

    def index(self):
        pb = dict(status="RESEARCH_USABLE", value=2, reporting_period="2026-Q1",
                  calculation_basis="current_market_cap / reported_equity",
                  reported_equity_vnd=100*c.BILLION, provider="A", share_basis_date="2026-03-31")
        return dict(current_share_count=10000000, metrics=dict(pb=pb))

    def lens(self, ticker, template, assumptions=None, rows=None):
        return c.valuation_lens(c.build_card(ticker, template, rows or self.rows()), self.index(),
                                assumptions, "2026-12-11")

    def test_financial_not_configured_without_assumptions(self):
        lens = self.lens("SSI", "SECURITIES")
        fi = lens["financial_institution"]
        self.assertEqual(fi["status"], "NOT_CONFIGURED")
        self.assertEqual(fi["required_assumptions"], ["cost_of_equity", "long_term_growth", "payout_ratio", "fade_years"])
        self.assertIsNotNone(fi["observations"]["market_pb"])
        self.assertIsNotNone(fi["observations"]["sustainable_roe"])
        self.assertIsNone(fi["target_price"])
        self.assertIn("financial_institution.cost_of_equity", lens["missing_inputs"])
        self.assertEqual(lens["long_term"]["entity_class"], "financial")
        self.assertEqual(lens["long_term"]["investment_deficit_diagnosis"]["investment_pattern"], "NOT_APPLICABLE")
        self.assertNotIn("cfo", lens["long_term"]["roe"]["series"][0])

    def test_invalid_growth_surfaced_not_a_number(self):
        lens = self.lens("SSI", "SECURITIES", {"financial_institution": dict(coe=0.10, g=0.12)})
        fi = lens["financial_institution"]
        self.assertTrue(fi["configured"])
        statuses = {k: m["status"] for k, m in fi["methods"].items()}
        self.assertIn("ECONOMICALLY_INVALID", json.dumps(fi["methods"]) )
        for m in fi["methods"].values():
            self.assertNotEqual(m["status"], "AVAILABLE")
        self.assertIsNone(fi["methods"]["justified_pb_gordon"]["value"])
        self.assertTrue(statuses)

    def test_industrial_has_no_financial_block_and_expansion_watch(self):
        rows = {y: row(eps=100, pbt=20, tax=10, shares=10000000, cfo=8, reported_capex=-20 - y % 2)
                for y in range(2020, 2026)}
        lens = self.lens("HPG", "NON_FINANCE", {"financial_institution": dict(coe=0.1, g=0.03),
                                                 "r": [D("0.1")], "N": [5], "g_T": [D("0.02")]}, rows)
        self.assertNotIn("financial_institution", lens)
        self.assertEqual(lens["long_term"]["entity_class"], "corporate")
        self.assertEqual(lens["long_term"]["investment_deficit_diagnosis"]["investment_pattern"],
                         "INVESTMENT_EXPANSION_WATCH")
        self.assertEqual(lens["scope"]["statement_scope"], "PROVIDER_PRIMARY_STATEMENT")
        self.assertEqual(lens["data_period"], dict(first=2020, last=2025))
        self.assertEqual(lens["missing_inputs"], sorted(lens["missing_inputs"]))
        self.assertIn("LATEST_RESTATED_NOT_PIT", lens["limitations"])

    def test_assumption_file_without_grid_keeps_industrial_not_configured(self):
        lens = self.lens("HPG", "NON_FINANCE", {"financial_institution": dict(coe=0.1)})
        self.assertEqual(lens["reverse_dcf"]["status"], "NOT_CONFIGURED")

    def test_proxy_propagation_and_determinism(self):
        card = c.build_card("HPG", "NON_FINANCE", self.rows())
        card["years"][2025]["core"]["cfo"]["status"] = "PROXY"
        lens = c.valuation_lens(card, self.index())
        self.assertTrue(lens["proxy"])
        self.assertIn("cfo@FY2025", lens["proxy_sources"])
        fin = self.lens("SSI", "SECURITIES")
        self.assertTrue(fin["proxy"])
        self.assertIn("implied_market_cap", fin["proxy_sources"])
        self.assertEqual(json.dumps(fin, default=float, sort_keys=True),
                         json.dumps(self.lens("SSI", "SECURITIES"), default=float, sort_keys=True))


def statement(kind, rows, form="NON_FINANCE", columns=("2025", "2024")):
    """Synthetic Algolab-shaped statement: rows are (code, name, values...)."""
    return kind, dict(symbol="ABC", statement=kind, period="annual", form=form,
                      lines=dict(columns=["code", "name", "level", "parent", *columns],
                                 rows=[[code, name, 1, None, *values] for code, name, *values in rows]))


def statements(common="Cổ phiếu phổ thông", eps=(900, 800)):
    return [
        statement("income", [(21001, "Doanh thu thuần", 100, 90), (23003, "LNST", 10, 9),
                             (23000, "LNST mẹ", 9, 8), (23500, "NCI", 1, 1), (23001, "Lãi cơ bản trên cổ phiếu", *eps),
                             (23100, "Lợi nhuận gộp", 40, 36), (22110, "Bán hàng", 5, 5), (22200, "QLDN", 10, 9)]),
        statement("balance", [(14000, "Vốn chủ sở hữu", 80, 70), (14240, "NCI", 5, 5),
                              (14110, "Vốn góp", 100, 100), (14148, common, 100, 94.117647),
                              (14145, "Cổ phiếu ưu đãi", 0, 0), (14140, "Cổ phiếu quỹ", 0, -1)]),
        statement("cash", [(31120, c.SUBTOTAL, 20, 18), (32000, "CFO", 8, 7), (32100, "Mua sắm TSCĐ", -8, -6),
                           (22230, "Chi phí khấu hao tài sản cố định", 4, 3),
                           (31111, "Phân bổ lợi thế thương mại", 1, 0), (33100, "Tiền thu phát hành", 2, 1)]),
    ]


class PerShareEconomics(unittest.TestCase):
    def test_statement_share_count_and_eps_cross_check(self):
        out = c.from_statements("ABC", statements())
        years = {y["fy"]: y for y in out["valuation"]["per_share"]["years"]}
        latest = years[2025]
        self.assertEqual(latest["issued_common_shares"]["value"], 10000000)
        self.assertEqual(latest["issued_common_shares"]["status"], "AVAILABLE")
        self.assertEqual(latest["issued_common_shares"]["reason"], "COMMON_SHARE_CAPITAL_AT_PAR")
        self.assertEqual(latest["eps_implied_shares"]["value"], 10000000)
        self.assertEqual(latest["eps_implied_shares"]["status"], "PROXY")
        self.assertEqual(latest["basis_gap"]["value"], 0)
        self.assertNotIn("SHARE_BASES_DISAGREE_GT_2PCT", latest["flags"])
        self.assertIn("SHARE_BASES_DISAGREE_GT_2PCT", years[2024]["flags"])
        self.assertIn("TREASURY_SHARES_HELD_AT_COST_COUNT_UNKNOWN", years[2024]["flags"])
        # 2025 adds ~5.88 billion VND of par capital against 2 billion of issuance proceeds.
        self.assertIn("SHARE_INCREASE_EXCEEDS_CASH_PROCEEDS_AT_PAR", latest["flags"])
        self.assertAlmostEqual(float(latest["non_cash_par_increase"]["value"]), 100 - 94.117647 - 2, places=5)
        self.assertEqual(out["years"][2025]["inputs"]["shares"], 10000000)
        self.assertEqual(out["valuation"]["windows"]["full"]["measures"]["share_count_change"]["reason"],
                         "SHARE_COUNT_INCREASE")

    def test_eps_zero_missing_and_name_guard(self):
        out = c.from_statements("ABC", statements(common="Vốn khác", eps=(0, 850)))
        latest = out["valuation"]["per_share"]["years"][-1]
        self.assertEqual(latest["eps_implied_shares"]["reason"], "BASIC_EPS_MISSING_OR_ZERO")
        self.assertIsNone(latest["eps_implied_shares"]["value"])
        # Mislabelled common line is never bound; contributed less preferred becomes a labelled proxy.
        self.assertNotIn("common_capital", out["years"][2025]["inputs"])
        self.assertEqual(latest["issued_common_shares"]["status"], "PROXY")
        self.assertEqual(latest["issued_common_shares"]["reason"], "CONTRIBUTED_LESS_PREFERRED_CAPITAL_AT_PAR")

    def test_dilution_and_per_share_growth(self):
        rows = {2020: row(common_capital=100, parent_pat=9, total_pat=10),
                2025: row(common_capital=121, parent_pat=18, total_pat=19)}
        ps = card(rows)["valuation"]["per_share"]
        dilution = ps["dilution_cagr"]
        self.assertAlmostEqual(float(dilution["value"]), 1.21 ** .2 - 1, places=12)
        self.assertEqual((dilution["start"], dilution["end"], dilution["status"]), (2020, 2025, "AVAILABLE"))
        pat = ps["growth"]["parent_pat"]
        self.assertAlmostEqual(float(pat["aggregate_cagr"]["value"]), 2 ** .2 - 1, places=12)
        self.assertAlmostEqual(float(pat["per_share_cagr"]["value"]), (2 / 1.21) ** .2 - 1, places=12)
        self.assertEqual(pat["value"], pat["aggregate_cagr"]["value"] - pat["per_share_cagr"]["value"])
        self.assertEqual(ps["per_share"]["parent_pat_per_share"][2020]["value"], 900)
        self.assertEqual(ps["per_share"]["parent_book_value_per_share"][2020]["value"], 7500)
        self.assertEqual(ps["growth"]["cfo"]["status"], "AVAILABLE")
        rows[2020]["parent_pat"] = -1
        rows[2020]["total_pat"] = 0
        self.assertEqual(card(rows)["valuation"]["per_share"]["growth"]["parent_pat"]["status"], "NON_COMPARABLE")

    def test_missing_rollup_and_financial(self):
        ps = card({2025: row()})["valuation"]["per_share"]
        self.assertEqual(ps["years"][0]["issued_common_shares"]["reason"], "SHARE_CAPITAL_LINE_ABSENT_OR_NONPOSITIVE")
        self.assertEqual(ps["dilution_cagr"]["status"], "UNAVAILABLE")
        self.assertEqual(ps["growth"]["parent_pat"]["reason"], "FEWER_THAN_TWO_MATCHED_YEARS")
        rolled = c.build_card("ABC", "NON_FINANCE", {2025: row(common_capital=100)},
                              notes={2025: {"QUARTER_ROLLUP_PROVISIONAL"}})["valuation"]["per_share"]["years"][0]
        self.assertEqual(rolled["eps_implied_shares"]["reason"], "QUARTER_ROLLUP_EPS_NOT_SUMMED")
        self.assertIn("QUARTER_ROLLUP_PROVISIONAL", rolled["flags"])
        bank = c.build_card("ABC", "BANK", {y: row(contributed_capital=100, preferred_capital=0) for y in (2024, 2025)})
        ps = bank["valuation"]["per_share"]
        self.assertEqual(ps["years"][0]["issued_common_shares"]["status"], "PROXY")
        self.assertEqual(ps["years"][0]["eps_implied_shares"]["status"], "NOT_APPLICABLE")
        self.assertEqual(ps["growth"]["cfo"]["status"], "NOT_APPLICABLE")
        self.assertEqual(ps["dilution_cagr"]["status"], "PROXY")
        bank = c.build_card("ABC", "BANK", {2024: row(contributed_capital=100, preferred_capital=0),
                                            2025: row(contributed_capital=110, preferred_capital=0,
                                                      share_issuance_proceeds=12)})
        self.assertIn("SHARE_INCREASE_CASH_PROCEEDS_AT_LEAST_PAR", bank["valuation"]["per_share"]["years"][1]["flags"])
        files = [statement(k, rows, form="SECURITIES") for k, rows in (
            ("income", [(21001, "", 100, 90), (23003, "", 10, 9), (23000, "", 9, 8), (23500, "", 1, 1)]),
            ("balance", [(14000, "", 80, 70), (14240, "", 5, 5), (14148, "Cổ phiếu phổ thông", 100, 90)]),
            ("cash", [(33100, "Tiền thu từ phát hành cổ phiếu", 3, 0)]))]
        years = c.from_statements("ABC", files)["valuation"]["per_share"]["years"]
        self.assertEqual(years[1]["share_issuance_proceeds"]["value"], 3)
        self.assertIn("SHARE_INCREASE_EXCEEDS_CASH_PROCEEDS_AT_PAR", years[1]["flags"])

    def test_new_lines_leave_existing_outputs_unchanged(self):
        base = {y: row(eps=100) for y in (2023, 2024, 2025)}
        extra = {y: dict(r, common_capital=100, contributed_capital=100, preferred_capital=0, treasury_capital=0,
                         goodwill_amortisation=0) for y, r in base.items()}
        a, b = card(base), card(extra)
        for key in ("summary", "start_years", "audit_flags"):
            self.assertEqual(a[key], b[key])
        for y in base:
            for group in ("core", "metrics", "sector", "notes", "suspect", "discovery"):
                self.assertEqual(a["years"][y][group], b["years"][y][group])
        for key in ("books", "positions", "long_term", "missing_inputs"):
            self.assertEqual(a["valuation"][key], b["valuation"][key])

    def test_fiscal_flag_withholds_growth(self):
        rows = {2024: row(common_capital=100), 2025: row(common_capital=110)}
        decision = dict(ticker="ABC", year="2025", field="cfo", source="V_OWNER_AUDITED_FY", ref="1", algolab="8000000000",
                        category="AUDIT_ADJUSTMENT", verification_status="VERIFIED",
                        source_at_fault="ALGOLAB_CALENDAR_ANNUAL")
        ps = c.build_card("ABC", "NON_FINANCE", rows, reconciliation=[decision])["valuation"]["per_share"]
        for value in (ps["dilution_cagr"], ps["growth"]["parent_pat"]):
            self.assertEqual(value["status"], "NON_COMPARABLE")
            self.assertIn("calendar", value["reason"])


class EnterpriseValue(unittest.TestCase):
    index = Valuation.setUp

    def setUp(self):
        Valuation.setUp(self)
        self.rows = {y: row(eps=100, goodwill_amortisation=1) for y in (2024, 2025)}

    def lens(self, rows=None, index=True, assumptions=None, template="NON_FINANCE"):
        return c.valuation_lens(c.build_card("FPT", template, rows or self.rows),
                                self.index if index else None, assumptions)

    def test_ebitda_ev_and_multiple(self):
        ev = self.lens()["enterprise_value"]
        ebitda = ev["ebitda"][2025]
        self.assertEqual((ebitda["value"], ebitda["status"]), (30, "AVAILABLE"))  # (40-5-10) + 4 + 1
        bridge = ev["enterprise_value"]
        self.assertEqual(bridge["value"], 200 + 10 + 20 + 2 + 5 - 5 - 3)
        self.assertEqual(bridge["status"], "PROXY")
        self.assertEqual(bridge["market_cap_period"], "2026-Q1")
        self.assertIn("PRICE_INDEX_PERIOD_DIFFERS_FROM_BALANCE_FY", bridge["flags"])
        parts = {p["component"]: p for p in bridge["ev_bridge"]["components"]}
        self.assertEqual(parts["market_cap"]["status"], "PROXY_INDEX_PB_IMPLIED_MARKET_CAP")
        self.assertEqual(parts["investments_in_associates"]["sign"], "-")
        self.assertEqual(parts["non_controlling_interests"]["status"], "BOOK_VALUE_APPROXIMATION")
        self.assertEqual(ev["ev_ebitda"]["value"], D(229) / 30)
        self.assertEqual(ev["ev_ebitda"]["status"], "PROXY")

    def test_guards(self):
        missing = self.lens(index=False)["enterprise_value"]
        self.assertEqual(missing["enterprise_value"]["status"], "UNAVAILABLE")
        self.assertIn("MARKET_CAP_MISSING_INDEX_ROW", missing["enterprise_value"]["reason"])
        self.assertTrue(missing["ev_ebitda"]["reason"].startswith("EV_UNAVAILABLE:"))
        for change, reason in ((dict(_direct=True), "D_AND_A_REQUIRES_INDIRECT_METHOD_ADD_BACK"),
                               (dict(depreciation=None), "D_AND_A_LINE_ABSENT_OR_SUSPECT"),
                               (dict(depreciation=-4), "D_AND_A_ADD_BACK_SIGN_UNRESOLVED")):
            rows = {**self.rows, 2025: row(**change)}
            ev = self.lens(rows)["enterprise_value"]
            self.assertEqual(ev["ebitda"][2025]["reason"], reason)
            self.assertEqual(ev["ev_ebitda"]["reason"], "EBITDA_UNAVAILABLE:" + reason)
        rows = {**self.rows, 2025: row(gross_profit=10)}
        self.assertEqual(self.lens(rows)["enterprise_value"]["ev_ebitda"]["status"], "NON_COMPARABLE")
        rows = {**self.rows, 2025: row(nci=None)}
        self.assertIn("EV_NCI_UNRESOLVED", self.lens(rows)["enterprise_value"]["enterprise_value"]["reason"])
        fin = self.lens(template="BANK")["enterprise_value"]
        self.assertEqual({fin[k]["status"] for k in ("enterprise_value", "ev_ebitda")}, {"NOT_APPLICABLE"})
        self.assertEqual(fin["ebitda"][2025]["status"], "NOT_APPLICABLE")

    def test_reverse_dcf_wired_to_ev_and_fcff(self):
        grid = self.lens()["reverse_dcf"]
        self.assertEqual((grid["status"], grid["reason"]), ("NOT_CONFIGURED", "OWNER_ASSUMPTIONS_REQUIRED"))
        self.assertEqual(grid["required_inputs"], ["r", "N", "g_T"])
        self.assertEqual(grid["missing_inputs"], ["reverse_dcf.r", "reverse_dcf.N", "reverse_dcf.g_T"])
        fcff = grid["operands"]["fcff_latest"]
        self.assertEqual(fcff["value"], D("6.4"))  # 8 - 8 + 4 (trading securities) + 3 * 0.8
        self.assertEqual(grid["operands"]["ev"]["value"], 229)
        solved = self.lens(assumptions={"r": [D("0.1")], "N": [5], "g_T": [D("0.02")]})["reverse_dcf"]
        self.assertEqual(solved["status"], "VALID")
        self.assertEqual(solved["value"], 1)
        self.assertEqual(solved["scenarios"][0]["growth"]["reason"], "TWO_STAGE_FCFF")
        self.assertEqual(solved["missing_inputs"], [])
        unsolved = self.lens(index=False, assumptions={"r": [D("0.1")], "N": [5], "g_T": [D("0.02")]})["reverse_dcf"]
        self.assertEqual(unsolved["reason"], "NO_SOLVED_SCENARIOS")
        self.assertIn("reverse_dcf.ev:", unsolved["missing_inputs"][0])
        self.assertEqual(self.lens(template="BANK")["reverse_dcf"]["status"], "NOT_APPLICABLE")
        for change, reason in ((dict(interest_paid=None), "INTEREST_PAID_UNAVAILABLE"),
                               (dict(trading_securities_change=None), "TRADING_SECURITIES_CHANGE_UNAVAILABLE")):
            rows = {**self.rows, 2025: row(**change)}
            self.assertEqual(self.lens(rows)["reverse_dcf"]["operands"]["fcff_latest"]["reason"], reason)

    def test_markdown_and_json(self):
        out = c.build_card("FPT", "NON_FINANCE", {y: row(common_capital=100) for y in (2024, 2025)},
                           index_row=self.index)
        text = runner.markdown(out)
        for token in ("Per-share economics and dilution", "EV/EBITDA · FY2025", "Reverse DCF inputs: r, N, g_T"):
            self.assertIn(token, text)
        json.dumps(out, default=float, allow_nan=False, sort_keys=True)
