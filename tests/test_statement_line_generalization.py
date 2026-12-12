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
    def test_printed_codes(self):
        for code in ("B 01-DN", "B01-DN/HN", "B 01a-DN", "B 01b-DN",
                     "B O 1 b ‑ D N / HN", "B\n02 a − DN", "B03–DN"):
            with self.subTest(code=code):
                self.assertEqual(gen.recognize_form_family([code]), "DN")

    def test_unprinted_interim(self):
        head = "Báo cáo kết quả hoạt động kinh doanh riêng giữa niên độ"
        rows = "\n10 Doanh thu thuần bán hàng và cung cấp\ndịch vụ\n20 Lãi gộp\n30 Lợi nhuận\n50\n60"
        self.assertIsNone(gen.base.recognize_form_family([head + rows]))
        self.assertEqual(gen.recognize_form_family([head + rows]), "DN")
        for text in (head, rows, head + rows.split("30")[0], head + rows.replace("10 ", "10.000 ").split("50")[0]):
            self.assertIsNone(gen.recognize_form_family([text]))

    def test_corroborating_statement_pair(self):
        bs = "BẢNG CÂN ĐỐI KẾ TOÁN HỢP NHẤT (tiếp theo)\n300\n400\n440"
        cf = "BÁO CÁO LƯU CHUYỂN TIỀN TỆ HỢP NHẤT\n20\n30\n40\n50"
        self.assertEqual(gen.recognize_form_family([bs, cf]), "DN")
        note = "Thuyết minh kết quả hoạt động\nTiền gửi tại Ngân hàng thương mại"
        self.assertEqual(gen.recognize_form_family([bs, cf, note]), "DN")
        for pages in ([bs], [cf], [bs, cf.replace("40", "60")],
                      ["Ngân hàng TMCP\n" + bs, cf], ["Công ty chứng khoán\n" + bs, cf]):
            self.assertIsNone(gen.recognize_form_family(pages))

    def test_contents_page_listing_each_statement_with_its_code_is_skipped(self):
        contents = ("B\xe1o c\xe1o t\xecnh h\xecnh t\xe0i ch\xednh B01a-DN "
                    "B\xe1o c\xe1o k\u1ebft qu\u1ea3 ho\u1ea1t \u0111\u1ed9ng kinh doanh B02a-DN "
                    "B\xe1o c\xe1o l\u01b0u chuy\u1ec3n ti\u1ec1n t\u1ec7 B03a-DN")
        self.assertEqual(gen.recognize_form_family([contents, "B01a-DN"]), "DN")

    def test_family_conflicts(self):
        for code, family in (("B 02 / T C T D", "TCTD"), ("B01a–CTCK", "CTCK")):
            self.assertEqual(gen.recognize_form_family([code]), family)
            self.assertIsNone(gen.recognize_form_family([TITLE, TITLE, code]))
        for conflict in ("B01-DN Báo cáo kết quả kinh doanh",
                         "B02-DN B03-DN", "Thu nhập lãi thuần Tổng thu nhập hoạt động",
                         "Cộng doanh thu hoạt động Lợi nhuận kế toán sau thuế"):
            self.assertIsNone(gen.recognize_form_family([TITLE, conflict]))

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
