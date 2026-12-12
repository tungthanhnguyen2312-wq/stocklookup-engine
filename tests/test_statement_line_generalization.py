import json
import re
import unittest
from pathlib import Path

from stocklookup_core.financial import statement_line_generalization as gen

TITLE = "B02-DN Bao cao ket qua hoat dong kinh doanh"
IS = TITLE + "\nDon vi: VND\nNam 2024 Nam 2025\n10 Doanh thu thuan 100.000 200.000"


def page(current):
    tokens = []
    for y, row in enumerate([["2024", "2025"], ["10", "Doanh", "thu", "thuan", "100.000", current]]):
        for x, text in zip([400, 600] if not y else [20, 80, 140, 200, 400, 600], row):
            tokens.append(dict(text=text, x0=x-20, x1=x, top=y*50, bottom=y*50+20))
    return {"ocr_derived_text_evidence": {"tokens": tokens[::-1]}}


def observe(text, positioned=None, field="net_revenue", period="FY2025", kind="ANNUAL"):
    return gen.observe_statement_field({1: text}, field_name=field, family="DN", period_kind=kind,
                                       positioned={1: positioned} if positioned else None, period=period)


class GeneralizationTests(unittest.TestCase):
    def test_no_ticker_literals(self):
        fixtures = Path(__file__).parent / "fixtures"
        source = Path(gen.__file__).read_text("utf8")
        for name in ["golden_benchmark/golden_benchmark_v1", "financial_mapping_holdout/labels_TEMPLATE"]:
            for issuer in json.loads((fixtures / (name + ".json")).read_text("utf8"))["issuers"]:
                self.assertNotRegex(source, rf"\b{re.escape(issuer)}\b")

    def test_reversed_pair(self):
        self.assertIsNone(observe(IS))
        self.assertEqual(observe(IS, page("200.000")).value, "200000")
        self.assertEqual(observe(IS, page("(200.000)")).value, "-200000")
        self.assertEqual(observe(IS, page("-")).provenance, "PRINTED_DASH")
        self.assertIsNone(observe(IS, page("200.?00")))
        relative = page("200.000")
        for token in relative["ocr_derived_text_evidence"]["tokens"]:
            if token["top"] == 0:
                token["text"] = "truoc" if token["text"] == "2024" else "nay"
        text = IS.replace("Nam 2024 Nam 2025", "Cho nam 2025\nNam truoc Nam nay")
        self.assertEqual(observe(text, relative).value, "200000")
        self.assertIsNone(observe(text))

    def test_required_evidence(self):
        for text in (IS.replace(TITLE, "Notes"), IS.replace("VND", "USD"),
                     IS.replace("2025", "2023"), IS.replace("DN", "CTCK"),
                     IS.replace("Don vi: VND", "Don vi: VND\nDon vi: trieu VND")):
            self.assertIsNone(observe(text, page("200.000")))
        self.assertIsNone(observe(IS, page("200.000"), kind="QUARTER"))
        self.assertIsNone(observe(IS.replace("10 Doanh thu thuan", "60 Loi nhuan sau thue")
                                  .replace("DN", "CTCK"), field="npat"))

    def test_methods(self):
        cf = "B03-DN Bao cao luu chuyen tien te\nDon vi: VND\nNam 2025 Nam 2024\n"
        row = "\n20 Luu chuyen tien thuan tu hoat dong kinh doanh 200.000 100.000"
        for marker, method in [("truc tiep", "DIRECT"), ("gian tiep", "INDIRECT")]:
            self.assertEqual(gen.cash_flow_method(cf + marker), method)
            self.assertEqual(observe(cf + marker + row, field="cfo").value, "200000")
        for marker in ["", "truc tiep va gian tiep"]:
            self.assertIsNone(observe(cf + marker + row, field="cfo"))

    def test_half_year_and_equity(self):
        text = IS.replace("Nam 2024 Nam 2025", "Sau thang 2025 2024")
        self.assertIsNone(observe(text))
        self.assertEqual(observe(text, period="H1/2025", kind="YEAR_TO_DATE").value, "100000")
        bs = text.replace(TITLE, "B01-DN Bang can doi ke toan").replace("10 Doanh thu thuan", "400 Von chu so huu")
        self.assertEqual(observe(bs, field="total_equity", period="H1/2025", kind="INSTANT").value, "100000")
        self.assertIsNone(observe(bs.replace("Sau thang 2025", "31/12/2025"), field="total_equity",
                                  period="H1/2025", kind="INSTANT"))
