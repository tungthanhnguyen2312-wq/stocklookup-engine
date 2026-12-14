"""Unit tests for historical audit-adjustment, delisting taxonomy, and Value Trap diagnostics."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from stocklookup_core.decision import company_research_cards as cards_mod
from stocklookup_core.decision import historical_evidence_utilization as heu
from tools.build_historical_evidence_utilization import run_build


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


VERIFIED_FIELDS = [
    "ticker", "exchange", "fiscal_year", "fy_end_date", "statement_scope", "currency_unit",
    "pre_audit_npat_total", "audited_npat_total", "diff_npat_total", "diff_pct_npat_total",
    "transition_total", "pre_audit_npat_parent", "audited_npat_parent", "diff_npat_parent",
    "diff_pct_npat_parent", "transition_parent", "pre_audit_npat_nci", "audited_npat_nci",
    "diff_npat_nci", "pct_limitation_note", "accounting_cause_category",
    "accounting_explanation_summary", "explanation_quote_short", "auditor_name",
    "audit_opinion", "emphasis_or_qualification_summary", "audit_report_date",
    "pre_audit_pub_date", "audited_pub_date", "explanation_pub_date", "pre_audit_url",
    "pre_audit_sha256", "pre_audit_page_line_code", "audited_url", "audited_sha256",
    "audited_page_line_code", "audit_opinion_page", "explanation_url", "explanation_sha256",
    "explanation_page", "cohort_tag", "verification_status", "verification_notes",
]

PARTIAL_FIELDS = VERIFIED_FIELDS + ["missing_component", "blocker_reason", "next_action"]


def _base_audit_row(**overrides) -> dict:
    row = {k: "" for k in PARTIAL_FIELDS}
    row.update(
        ticker="HPG",
        exchange="HOSE",
        fiscal_year="2025",
        fy_end_date="2025-12-31",
        statement_scope="CONSOLIDATED",
        currency_unit="VND",
        pre_audit_npat_total="15514930000000",
        audited_npat_total="15514930000000",
        diff_npat_total="0",
        diff_pct_npat_total="0.00",
        transition_total="UNCHANGED",
        pre_audit_npat_parent="15400000000000",
        audited_npat_parent="15403090000000",
        diff_npat_parent="3090000000",
        diff_pct_npat_parent="0.02",
        transition_parent="PROFIT_INCREASED",
        pre_audit_npat_nci="114930000000",
        audited_npat_nci="111840000000",
        diff_npat_nci="-3090000000",
        audit_opinion="UNMODIFIED",
        verification_status="VERIFIED",
    )
    row.update(overrides)
    return row


class TestHistoricalEvidenceUtilization(unittest.TestCase):
    def test_audit_adjustment_parent_nci_reconciliation_and_flags(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit_dir = root / "audit"
            audit_dir.mkdir()
            v_rows = [
                _base_audit_row(),
                _base_audit_row(
                    ticker="TCD",
                    fiscal_year="2024",
                    pre_audit_npat_total="111431983490",
                    audited_npat_total="-1450205786585",
                    diff_npat_total="-1561637770075",
                    diff_pct_npat_total="-1401.43",
                    transition_total="PROFIT_TO_LOSS",
                    pre_audit_npat_parent="71119706142",
                    audited_npat_parent="-1467212349293",
                    diff_npat_parent="-1538332055435",
                    diff_pct_npat_parent="-2163.02",
                    transition_parent="PROFIT_TO_LOSS",
                    pre_audit_npat_nci="40312277348",
                    audited_npat_nci="17006562708",
                    diff_npat_nci="-23305714640",
                    audit_opinion="DISCLAIMER",
                    emphasis_or_qualification_summary="Từ chối ý kiến về hoạt động liên tục.",
                ),
            ]
            p_rows = [
                _base_audit_row(
                    ticker="NKG",
                    fiscal_year="2025",
                    pre_audit_npat_total="",
                    audited_npat_total="197096350389",
                    diff_npat_total="",
                    diff_pct_npat_total="",
                    transition_total="",
                    pre_audit_npat_parent="",
                    audited_npat_parent="197122282688",
                    diff_npat_parent="",
                    diff_pct_npat_parent="",
                    transition_parent="",
                    pre_audit_npat_nci="",
                    audited_npat_nci="-25932299",
                    diff_npat_nci="",
                    accounting_cause_category="REGULATORY_INTRAGROUP_ELIMINATION_FINDING",
                    emphasis_or_qualification_summary="CV 5384/UBCK-GSDC đình chỉ KTV.",
                    verification_status="PARTIAL",
                    missing_component="pre_audit_q4",
                    blocker_reason="HTTP 404",
                    next_action="Fetch from IDS",
                )
            ]
            _write_csv(audit_dir / "audit_adjustments_verified.csv", VERIFIED_FIELDS, v_rows)
            _write_csv(audit_dir / "audit_adjustments_partial.csv", PARTIAL_FIELDS, p_rows)

            idx = heu.load_audit_adjustment_evidence(audit_dir)
            self.assertEqual(idx["counts"]["verified_observations"], 2)
            self.assertEqual(idx["counts"]["partial_observations"], 1)

            hpg = idx["tickers"]["HPG"]["observations"][0]
            self.assertEqual(hpg["parent_nci_reconciliation"]["audited"], "MATCH")
            self.assertEqual(hpg["discrepancy_class"], "PARENT_NCI_REALLOCATION_ONLY")
            self.assertIn("PARENT_NCI_REALLOCATION_OBSERVED", idx["tickers"]["HPG"]["summary_flags"])

            tcd = idx["tickers"]["TCD"]
            self.assertIn("PROFIT_TO_LOSS_VERIFIED", tcd["summary_flags"])
            self.assertIn("AUDIT_OPINION_DISCLAIMER", tcd["summary_flags"])
            self.assertIn("GOING_CONCERN_EOM", tcd["summary_flags"])

            nkg = idx["tickers"]["NKG"]
            self.assertIn("REGULATORY_AUDITOR_SUSPENSION", nkg["summary_flags"])
            self.assertEqual(nkg["observations"][0]["partial_resolution"]["missing_component"], "pre_audit_q4")

    def test_delisting_taxonomy_separates_distress_from_corporate_actions(self):
        with TemporaryDirectory() as tmp:
            delist_dir = Path(tmp)
            rows = [
                {
                    "ticker": "BCI",
                    "company_name": "Binh Chanh",
                    "exchange": "HOSE",
                    "decision_number": "40/QĐ",
                    "decision_date": "2018-02-06",
                    "effective_date": "2018-02-23",
                    "stated_legal_reason": "Hủy niêm yết để thực hiện sáp nhập doanh nghiệp",
                    "moved_to_upcom": "No",
                    "source_url": "https://example.com/1.pdf",
                    "status": "OFFICIAL",
                },
                {
                    "ticker": "KHL",
                    "company_name": "Hung Long",
                    "exchange": "HNX",
                    "decision_number": "257/QĐ",
                    "decision_date": "2018-05-07",
                    "effective_date": "2018-06-01",
                    "stated_legal_reason": "Tổ chức kiểm toán từ chối cho ý kiến BCTC năm 2017",
                    "moved_to_upcom": "Yes",
                    "source_url": "https://example.com/2.pdf",
                    "status": "OFFICIAL",
                },
                {
                    "ticker": "ATG",
                    "company_name": "An Truong An",
                    "exchange": "HOSE",
                    "decision_number": "408",
                    "decision_date": "2021-01-01",
                    "effective_date": "2021-02-01",
                    "stated_legal_reason": "Vi phạm nghiêm trọng nghĩa vụ công bố thông tin",
                    "moved_to_upcom": "Yes",
                    "source_url": "https://example.com/3.pdf",
                    "status": "PARTIAL",
                },
            ]
            _write_csv(
                delist_dir / "delistings_official.csv",
                [
                    "ticker", "company_name", "exchange", "decision_number", "decision_date",
                    "effective_date", "stated_legal_reason", "moved_to_upcom", "source_url", "status",
                ],
                rows,
            )
            tax = heu.load_delisting_taxonomy(delist_dir)
            self.assertEqual(tax["counts"]["by_track"]["STATUTORY_CORPORATE_ACTION"], 1)
            self.assertEqual(tax["counts"]["by_track"]["DISTRESS_OR_COMPLIANCE"], 2)
            self.assertEqual(tax["counts"]["partial_count"], 1)

    def test_value_trap_distinguishes_productive_investment_from_distress_and_apparent_cheapness(self):
        def make_card(ticker, *, template="NON_FINANCE", cycle="INVESTING", cfo_to_pat=1.0,
                      cfo_after_capex=-5000.0, self_funding_gap=True, audit_flags=(),
                      cons_pb=1.2, parent_pb=1.2, nci_share=0.02):
            return {
                "schema": "company_research_cards/v1",
                "ticker": ticker,
                "template": template,
                "cash_context": "INDUSTRIAL",
                "audit_flags": list(audit_flags),
                "reconciliation": {"fiscal_year_flag": None},
                "summary": {
                    "cfo_to_pat": {"value": cfo_to_pat, "status": "VALID"},
                    "median_parent_roe": {"value": 0.16, "status": "VALID"},
                },
                "valuation": {
                    "books": {
                        "consolidated_pb": {"value": cons_pb, "status": "OBSERVED"},
                        "parent_pb": {"value": parent_pb, "status": "PROXY"},
                        "nci_equity_share": {"value": nci_share, "status": "VALID"},
                    }
                },
                "years": {
                    "2025": {
                        "core": {
                            "cfo_after_reported_capex": {"value": cfo_after_capex, "status": "VALID"},
                            "SELF_FUNDING_GAP": {"value": self_funding_gap, "status": "VALID"},
                            "DEBT_UP_CFO_WEAK": {"value": False, "status": "VALID"},
                        },
                        "metrics": {
                            "investment_cycle": {"value": cycle, "status": "PROXY"},
                        },
                        "sector": {},
                    }
                },
            }

        cards = {
            "HPG": make_card("HPG", cycle="AWAITING_RAMP_UP", cfo_after_capex=-8000.0, self_funding_gap=True),
            "POW": make_card("POW", cycle="AWAITING_RAMP_UP", cfo_after_capex=-3000.0, self_funding_gap=True,
                             audit_flags=["EMPHASIS_OF_MATTER_RECENT"]),
            "PAN": make_card("PAN", cycle="MIXED_EVIDENCE", cfo_to_pat=0.79, cfo_after_capex=100.0,
                             self_funding_gap=False, cons_pb=0.42, parent_pb=0.72, nci_share=0.41),
            "DGC": make_card("DGC", cycle="INVESTING", cfo_after_capex=500.0, self_funding_gap=False,
                             audit_flags=["LATEST_ANNUAL_QUALIFIED", "LATEST_REVIEW_QUALIFIED"],
                             cons_pb=0.98, parent_pb=1.00),
            "NVL": make_card("NVL", cycle="DETERIORATION_RISK", cfo_to_pat=-0.95,
                             audit_flags=["EMPHASIS_OF_MATTER_RECENT"]),
        }
        audit_idx = {
            "tickers": {
                "POW": {"summary_flags": ["MATERIAL_AUDIT_CUT_GT_10PCT", "REPEAT_TWO_YEAR_VERIFIED"]},
                "NVL": {"summary_flags": ["GOING_CONCERN_EOM", "PARTIAL_OBSERVATION_PRESENT"]},
            }
        }
        delist_tax = {"records": []}
        vt = heu.build_value_trap_diagnostics(cards, audit_idx, delist_tax)
        self.assertEqual(vt["tickers"]["HPG"]["diagnostic_bucket"], "INVESTMENT_EXPANSION_WATCH")
        self.assertEqual(vt["tickers"]["POW"]["diagnostic_bucket"], "INVESTMENT_EXPANSION_WATCH")
        self.assertIn("not yet evidenced", vt["tickers"]["HPG"]["evidence_requirement"])
        self.assertEqual(vt["tickers"]["HPG"]["incremental_return_evidence"], {})
        self.assertIsNone(vt["tickers"]["PAN"]["evidence_requirement"])
        self.assertNotIn("PRODUCTIVE_INVESTMENT_TEMPORARY_DEFICIT", json.dumps(vt))
        self.assertEqual(vt["tickers"]["PAN"]["diagnostic_bucket"], "ACCOUNTING_OR_BASIS_APPARENT_CHEAPNESS")
        self.assertEqual(vt["tickers"]["DGC"]["diagnostic_bucket"], "STRUCTURAL_OR_DISTRESS_RISK")
        self.assertEqual(vt["tickers"]["NVL"]["diagnostic_bucket"], "STRUCTURAL_OR_DISTRESS_RISK")
        self.assertIn("SHORT_CARD_HISTORY:1_FY", vt["tickers"]["HPG"]["unresolved_gaps"])
        self.assertIn("AUDIT_ADJUSTMENT_PARTIAL_MISSING_Q4_PRE_AUDIT", vt["tickers"]["NVL"]["unresolved_gaps"])

    def test_end_to_end_cli_builder_and_sha256_manifest(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit_dir, delist_dir, cards_dir, out_dir = (
                root / "audit", root / "delist", root / "cards_run", root / "out"
            )
            audit_dir.mkdir()
            delist_dir.mkdir()
            (cards_dir / "cards").mkdir(parents=True)
            _write_csv(audit_dir / "audit_adjustments_verified.csv", VERIFIED_FIELDS, [_base_audit_row()])
            _write_csv(audit_dir / "audit_adjustments_partial.csv", PARTIAL_FIELDS, [])
            _write_csv(
                delist_dir / "delistings_official.csv",
                [
                    "ticker", "company_name", "exchange", "decision_number", "decision_date",
                    "effective_date", "stated_legal_reason", "moved_to_upcom", "source_url", "status",
                ],
                [{
                    "ticker": "KHL", "company_name": "Hung Long", "exchange": "HNX",
                    "decision_number": "257", "decision_date": "2018-05-07",
                    "effective_date": "2018-06-01",
                    "stated_legal_reason": "Tổ chức kiểm toán từ chối cho ý kiến BCTC năm 2017",
                    "moved_to_upcom": "Yes", "source_url": "https://example.com/2.pdf",
                    "status": "OFFICIAL",
                }],
            )
            sample_card = cards_mod.build_card(
                "HPG",
                "NON_FINANCE",
                {
                    2024: {
                        "sales": 100, "total_pat": 10, "parent_pat": 9, "minority": 1,
                        "total_equity": 80, "nci": 5, "short": 10, "long": 20, "convertible": 0,
                        "cash": 5, "investments": 4, "associates": 0, "assets": 200,
                        "gross_profit": 30, "selling": 5, "admin": 5, "interest": 2,
                        "cfo": 12, "cfo_before_wc": 15, "reported_capex": -20, "depreciation": 5,
                        "issuance": 0, "cip": 20, "fixed": 40,
                    },
                    2025: {
                        "sales": 120, "total_pat": 15, "parent_pat": 14, "minority": 1,
                        "total_equity": 95, "nci": 6, "short": 10, "long": 25, "convertible": 0,
                        "cash": 6, "investments": 4, "associates": 0, "assets": 230,
                        "gross_profit": 40, "selling": 5, "admin": 5, "interest": 2,
                        "cfo": 14, "cfo_before_wc": 18, "reported_capex": -25, "depreciation": 6,
                        "issuance": 0, "cip": 25, "fixed": 50,
                    },
                },
            )
            (cards_dir / "cards" / "HPG.json").write_text(json.dumps(sample_card, default=float), encoding="utf-8")
            res = run_build(audit_dir, delist_dir, cards_dir, out_dir)
            self.assertEqual(res["audit_observations"], 1)
            self.assertEqual(res["delisting_records"], 1)
            self.assertEqual(res["value_trap_cards"], 1)
            self.assertTrue((out_dir / "SHA256SUMS.txt").is_file())
            self.assertTrue((out_dir / "RESEARCH_UTILIZATION_REPORT_20261214.md").is_file())
