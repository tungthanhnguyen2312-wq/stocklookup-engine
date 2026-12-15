"""Synthetic private FY tests, also runnable with the standard library."""
import hashlib
import json
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from stocklookup_core.decision import vowner_fy_cash_quality as fy, vowner_fundamental_trends as l4
from tools.run_vowner_fy_cash_quality import summary


def annual(year, unit="1 VND", **changes):
    values = dict(parent_pat=10, total_pat=12, cfo=15, reported_capex=-9, ms36=-8,
                  short=3, long=7, total_equity=110, nci=10)
    values.update(changes)
    return [dict(metric=fy.LINES[k][0], printed_ms_code=fy.LINES[k][1], period_year=year,
                 unit=unit, period_kind="FY", period_basis="cumulative_ytd", audit_status="Kiểm toán", value=v,
                 is_blank=v is None, observation_id=f"{year}-{k}") for k, v in values.items()]


def evaluate(rows, entity="corporate"):
    config = l4.load_trends_config()
    return fy._ticker("ABC", entity, config["entity_classes_not_applicable_corporate_working_capital"], rows)


class CashQualityTests(unittest.TestCase):
    def test_flags_and_lineage(self):
        result = evaluate(annual(2024) + annual(2025, parent_pat=12, cfo=7, short=5, total_equity=145, nci=5))
        y = result["years"][-1]
        self.assertEqual(y["metrics"]["average_parent_roe"]["value"], .1)
        self.assertEqual(y["metrics"][fy.AFTER]["value"], -2)
        self.assertEqual(y["metrics"][fy.PAID]["value"], 8)
        self.assertEqual(y["flags"]["CFO_TO_TOTAL_PAT"]["value"], 7 / 12)
        for k, flag in y["flags"].items():
            if k != "CFO_TO_TOTAL_PAT":
                self.assertIs(flag["value"], True)
            self.assertTrue(flag["inputs"] and flag["rule"] and flag["observation_ids"])
        self.assertEqual(y["flags"]["DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX"]["observation_ids"],
                         ["2025-cfo", "2025-ms36", "2025-reported_capex"])
        self.assertEqual(y["evidence_window_years"], 2)
        self.assertEqual(y["cycle_sufficiency"], "INSUFFICIENT_FOR_THROUGH_CYCLE")
        self.assertEqual(result["flag_years_count"]["DEBT_UP_CFO_WEAK"], 1)

    def test_parent_roe_matches_independent_average_equity_definition(self):
        # FinanceToolkit get_return_on_equity (MIT, 33ec2d0b): net income / ((beginning + ending parent equity) / 2).
        # Arithmetic parity only; Stock Lookup uses parent-attributable PAT and MS400 minus NCI.
        result = evaluate(annual(2024) + annual(2025, parent_pat=12, total_pat=13, total_equity=150))
        roe = result["years"][-1]["metrics"]["average_parent_roe"]
        pat, equity, prior = (roe["inputs"][k] for k in ("pat", "equity", "prior_equity"))
        self.assertAlmostEqual(roe["value"], pat / ((prior + equity) / 2))
        self.assertIn("cannot establish an ROE trend", fy.METRIC_LIMITS["AVERAGE_PARENT_ROE"])

    def test_suspect_parent_pat_withholds_both_comparisons(self):
        for nci in (5, -6):
            with self.subTest(nci=nci):
                rows = annual(2024) + annual(2025, parent_pat=12, total_equity=100, nci=nci, cfo=7)
                _, y, following = evaluate(rows + annual(2026))["years"]
                note = "PARENT_PAT_IDENTICAL_TO_TOTAL_WITH_MATERIAL_NCI"
                self.assertIn(note, y["diagnostics"])
                self.assertNotIn(note, following["diagnostics"])
                self.assertEqual(y["metrics"]["parent_pat"]["value"], 12)
                self.assertEqual(y["flags"]["CFO_TO_TOTAL_PAT"]["value"], 7 / 12)
                self.assertEqual(following["metrics"]["average_parent_roe"]["status"], "AVAILABLE")
                for cell, key in ((y["metrics"]["average_parent_roe"], "pat"),
                                  (y["flags"]["PAT_UP_CFO_DOWN"], "pat"),
                                  (following["flags"]["PAT_UP_CFO_DOWN"], "prior_pat")):
                    self.assertEqual(cell["status"], "UNAVAILABLE")
                    self.assertEqual(cell["reason"], "SUSPECT_PARENT_PAT")
                    self.assertIsNone(cell["value"])
                    self.assertEqual(cell["inputs"][key], 12)
                    self.assertIn("2025-parent_pat", cell["observation_ids"])

    def test_dxg_audited_contradiction_preserves_vendor_lineage(self):
        rows = annual(2024) + annual(2025, parent_pat=363_941_990_827,
                                     total_pat=594_823_003_482, ms36=0) + annual(2026)
        _, y, following = fy._ticker("DXG", "corporate", (), rows)["years"]
        self.assertEqual(y["diagnostics"], ["PARENT_PAT_CONTRADICTED_BY_AUDITED_STATEMENT"])
        pat = y["metrics"]["parent_pat"]
        self.assertEqual(pat["value"], 363_941_990_827)
        self.assertEqual(pat["observation_ids"], ["2025-parent_pat"])
        self.assertEqual(pat["official_evidence"], dict(
            document_sha256="b4383cff611c43a7d26f6d9b6a3a72c3d0273975b8781b41f1fd43daf58d8e30",
            pdf_page=10, line_code="61", official_value=230_881_012_655))
        for cell in (pat, y["metrics"]["average_parent_roe"], y["flags"]["PAT_UP_CFO_DOWN"],
                     following["flags"]["PAT_UP_CFO_DOWN"]):
            self.assertEqual(cell["status"], "UNAVAILABLE")
            self.assertEqual(cell["reason"], "SUSPECT_PARENT_PAT")

    def test_audited_contradiction_requires_exact_match(self):
        for ticker, year, value in (("DXG", 2025, 363_941_990_828),
                                    ("ABC", 2025, 363_941_990_827),
                                    ("DXG", 2024, 363_941_990_827)):
            with self.subTest(ticker=ticker, year=year, value=value):
                rows = annual(year, parent_pat=value, ms36=0)
                y = fy._ticker(ticker, "corporate", (), rows)["years"][0]
                self.assertEqual(y["diagnostics"], [])
                self.assertEqual(y["metrics"]["parent_pat"], fy._cell(value, [f"{year}-parent_pat"]))

    def test_nvl_identity_precedes_audited_contradiction(self):
        value = 1_861_407_508_211
        rows = annual(2025, parent_pat=value, total_pat=value, ms36=0)
        y = fy._ticker("NVL", "corporate", (), rows)["years"][0]
        self.assertEqual(y["diagnostics"], ["PARENT_PAT_IDENTICAL_TO_TOTAL_WITH_MATERIAL_NCI",
                                            "PARENT_PAT_CONTRADICTED_BY_AUDITED_STATEMENT"])
        self.assertEqual(y["metrics"]["parent_pat"]["official_evidence"], dict(
            document_sha256="8a1cb94cbe9ef5d98550ef6ab734f54f99ecb9376f43c8aa4a3662cd6d5d0353",
            pdf_page=12, line_code="61", official_value=1_743_741_158_759))

    def test_parent_pat_requires_equality_and_material_nci(self):
        for total, nci in ((12, 4.99), (13, 10)):
            with self.subTest(total=total, nci=nci):
                y = evaluate(annual(2024) + annual(2025, parent_pat=12, total_pat=total,
                                                   total_equity=100, nci=nci, cfo=7))["years"][-1]
                self.assertNotIn("PARENT_PAT_IDENTICAL_TO_TOTAL_WITH_MATERIAL_NCI", y["diagnostics"])
                self.assertAlmostEqual(y["metrics"]["average_parent_roe"]["value"], 24 / (200 - nci))
                self.assertIs(y["flags"]["PAT_UP_CFO_DOWN"]["value"], True)

    def test_missing_is_not_zero(self):
        for pat in (0, -1):
            rows = annual(2024) + annual(2025, nci=None, long=None, total_pat=pat)
            y = evaluate([r for r in rows if r["observation_id"] != "2025-ms36"])["years"][-1]
            for key in ("parent_equity", "average_parent_roe", "total_debt", fy.PAID):
                self.assertEqual(y["metrics"][key]["status"], "UNAVAILABLE")
            for key in ("CFO_TO_TOTAL_PAT", "DISTRIBUTION_EXCEEDS_CFO",
                        "DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX", "DEBT_UP_CFO_WEAK"):
                self.assertIsNone(y["flags"][key]["value"])
            self.assertIs(y["flags"]["SELF_FUNDING_GAP"]["value"], False)

    def test_currency_and_gap(self):
        rows = annual(2022, "1 USD") + annual(2024) + annual(2025, "1 USD")
        y = evaluate(rows)["years"][-1]
        self.assertEqual(y["currency"], "USD")
        self.assertEqual(y["evidence_window_years"], 1)
        self.assertIsNone(y["metrics"]["average_parent_roe"]["value"])
        self.assertIsNone(y["flags"]["PAT_UP_CFO_DOWN"]["value"])
        self.assertEqual(y["metrics"][fy.AFTER]["value"], 6)

    def test_gating(self):
        for entity in ("bank", "insurance", "finance_company", "securities"):
            self.assertEqual(evaluate(annual(2025), entity)["status"], l4.NOT_APPLICABLE_ENTITY_CLASS)

    def test_positive_growth_comparison_and_missing_base(self):
        self.assertIs(fy._weak(12, 10, 11, 10), True)
        self.assertIs(fy._weak(12, 10, 12, 10), False)
        self.assertIs(fy._weak(12, 10, -3, -1), True)
        self.assertIsNone(fy._weak(12, 10, 3, -1))

    def test_unknown_scale(self):
        result = evaluate(annual(2025, "USD/VND"))
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["years"][0]["status"], "UNKNOWN_UNIT")

    def test_fy_only(self):
        q4 = [dict(r, period_kind="Q4", observation_id="q-" + r["observation_id"])
              for r in annual(2025, total_equity=130, cfo=100)]
        unaudited = [dict(r, audit_status="Chưa kiểm toán") for r in annual(2026)]
        result = evaluate(annual(2025) + q4 + unaudited)
        self.assertEqual(result["years_count"], 1)
        y = result["years"][0]
        self.assertEqual(y["q4_conflicts"], ["total_equity"])
        self.assertEqual(y["metrics"]["parent_equity"]["value"], 100)
        self.assertEqual(y["metrics"]["cfo"]["value"], 15)
        self.assertIn("ABC|2025", summary(dict(rows=[result], attribution="test", basis="FY",
                                               q4_conflict_count=1)))

    def test_disagreeing_fy(self):
        y = evaluate(annual(2025) + annual(2025, cfo=20))["years"][0]
        self.assertEqual(y["metrics"]["cfo"]["reason"], "CONFLICT")
        self.assertIsNone(y["flags"]["SELF_FUNDING_GAP"]["value"])

    def test_review_notes_preserve_values_and_scope(self):
        rows = annual(2025, cfo=60, trading_securities_change=61)
        q4 = [dict(r, period_kind="Q4", observation_id="q-" + r["observation_id"])
              for r in annual(2025, short=33)]
        y = evaluate(rows + q4)["years"][0]
        self.assertEqual(y["diagnostics"], ["EXTREME_CFO_TO_TOTAL_PAT",
                                            "SMALL_GROUP_DISTRIBUTION_VND",
                                            "TRADING_SECURITIES_RELEASE_EXCEEDS_CFO"])
        self.assertEqual(y["metrics"]["short"]["warning"], "Q4_BALANCE_DIFFERS")
        self.assertNotIn("warning", y["metrics"]["cfo"])
        self.assertEqual(y["metrics"]["total_debt"]["value"], 10)
        self.assertEqual(y["flags"]["CFO_TO_TOTAL_PAT"]["value"], 5)
        self.assertEqual(evaluate(annual(2025, "1 USD"))["years"][0]["diagnostics"], [])

    def test_ambiguous_sign_only_blocks_dependents(self):
        y = evaluate(annual(2025, ms36=8, reported_capex=9))["years"][0]
        for k in ("ms36", "reported_capex"):
            self.assertEqual(y["metrics"][k]["reason"], "UNEXPECTED_OUTFLOW_SIGN")
        self.assertIsNone(y["metrics"][fy.PAID]["value"])
        self.assertIsNone(y["metrics"][fy.AFTER]["value"])
        self.assertEqual(y["flags"]["CFO_TO_TOTAL_PAT"]["value"], 1.25)

    def test_local_section(self):
        report = dict(rows=[evaluate(annual(2025))], snapshot_identity="test",
                      does_not_prove=dict(fy.LIMITS, **fy.METRIC_LIMITS), schema="vowner_fy_cash_quality/1", surface="LOCAL")
        pin = {"snapshot_identity": "test"}
        with patch.object(fy, "build_vowner_fy_cash_quality", return_value=report) as build:
            result = fy.build_local_fy_cash_quality_section(
                None, session="2026-01-01", rights={}, session_pin=pin)
            self.assertEqual(build.call_args.kwargs["session_pin"], pin)
            self.assertEqual(str(build.call_args.kwargs["session_date"]), "2026-01-01")
        self.assertEqual(result["schema"], "local_fy_cash_quality/1")
        self.assertEqual(result["status"], "AVAILABLE")
        self.assertEqual(result["snapshot_identity"], "test")
        self.assertEqual(result["does_not_prove"], dict(fy.LIMITS, **fy.METRIC_LIMITS))
        y = result["rows"][0]["years"][0]
        self.assertEqual(y["metrics"]["average_parent_roe"]["reason"], "MISSING_INPUT")
        self.assertEqual(y["metrics"]["cfo"]["observation_ids"], ["2025-cfo"])
        json.dumps(result, allow_nan=False)

    def test_local_section_fails_closed(self):
        with patch.object(fy, "build_vowner_fy_cash_quality", side_effect=ValueError("private")) as build:
            for pin in (None, {"enabled": False}, {"snapshot_identity": "test"}):
                result = fy.build_local_fy_cash_quality_section(
                    None, session="2026-01-01", rights={}, session_pin=pin)
                self.assertEqual(result["status"], "UNAVAILABLE")
                self.assertEqual(result["rows"], [])
                self.assertNotIn("private", json.dumps(result))
            build.assert_called_once()

    def test_printed_pass_scope_and_digest(self):
        row = dict(annual(2025)[3], statement_family="corporate", statement="CF",
                   consolidation="Hợp nhất", ticker="ABC")
        data = b"".join(json.dumps(r).encode() + b"\n" for r in
                        (row, dict(row, consolidation="Riêng"), dict(row, statement="IS")))
        path = Mock()
        path.open.side_effect = lambda mode: BytesIO(data)
        self.assertEqual(len(list(fy._printed_rows(path, hashlib.sha256(data).hexdigest(), {}))), 1)
        with self.assertRaises(ValueError):
            list(fy._printed_rows(path, "wrong", {}))

    def test_denied_before_read(self):
        with patch.object(l4, "_check_surface_rights", return_value=(False, "DENIED")):
            with self.assertRaises(PermissionError):
                fy.build_vowner_fy_cash_quality(None)
