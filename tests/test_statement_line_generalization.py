import json
import re
import unittest
from datetime import date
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
    def test_dn_basis_and_literal_rows(self):
        for year, title, basis in ((2025, "Bảng cân đối kế toán", "TT200"),
                                   (2026, "Báo cáo tình hình tài chính", "TT99")):
            bs = f"B01-DN {title}\n{year}\nDon vi: VND\n400 Von chu so huu 200.000 100.000"
            self.assertEqual(gen.accounting_basis([bs], family="DN"), basis)
            self.assertEqual(observe(bs, field="total_equity", kind="INSTANT",
                                     period=f"FY{year}").value, "200000")
            self.assertIsNone(observe(bs.replace("400", "440"), field="total_equity",
                                      kind="INSTANT", period=f"FY{year}"))
        for circular, year, basis in (("200/2014", 2025, "TT200"), ("202/2014", 2025, "TT200"),
                                      ("99/2025", 2026, "TT99"), ("43/2026", 2026, "TT99")):
            text = (f"{TITLE}\nThông tư số {circular}/TT—BTC\nDon vi: VND\nNam {year}\n"
                    "10 Doanh thu thuan 300.000 200.000")
            diag = {}
            result = gen.observe_statement_field({1: text}, family="DN", period=f"FY{year}",
                                                 field_name="net_revenue", period_kind="ANNUAL",
                                                 diagnostics=diag)
            self.assertEqual(result.value, "300000")
            self.assertEqual(diag["accounting_basis"], basis)

    def test_dn_basis_requires_consistent_evidence(self):
        text = TITLE + "\nDon vi: VND\nNam 2026\n61 Loi nhuan cua cong ty me 200.000 100.000"
        for marker, basis in (("", "UNKNOWN"), ("99/2025 202/2014", "CONFLICT"),
                              ("Bảng cân đối kế toán\n43/2026", "CONFLICT")):
            diag = {}
            self.assertIsNone(gen.observe_statement_field(
                {1: text + "\n" + marker}, family="DN", field_name="npat_parent",
                period_kind="ANNUAL", period="FY2026", diagnostics=diag))
            self.assertEqual(diag["accounting_basis"], basis)
        self.assertEqual(gen.accounting_basis([text], family="DN", fiscal_start=date(2025, 7, 1),
                                              period="FY2026"), "TT200")
        self.assertEqual(gen.accounting_basis([text], family="DN", fiscal_start="2026-01-01"), "TT99")
        self.assertEqual(gen.accounting_basis([text], family="DN", fiscal_start="2026-02-30"), "UNKNOWN")
        self.assertEqual(gen.accounting_basis([text + "\nNăm tài chính bắt đầu từ ngày 01/01/2026"],
                                              family="DN"), "TT99")
        self.assertEqual(gen.accounting_basis(["B01-DN 99/2025"], family="DN",
                                              fiscal_start=date(2025, 12, 31)), "CONFLICT")
        pages = ["B01-DN Báo cáo tình hình tài chính", "Mẫu số B 09a — DN/HN\n200/2014/TT-BTC"]
        self.assertEqual(gen.accounting_basis(pages, family="DN"), "TT99")
        for family in ("TCTD", "CTCK", gen.UNSUPPORTED_INSURANCE):
            self.assertEqual(gen.accounting_basis(pages, family=family), "NOT_APPLICABLE")

    def test_equity_totals_and_ocr(self):
        def read(row, family="DN", unit="Don vi: VND"):
            text = f"Bang can doi ke toan 2025\n{unit}\n{row} 200.000 100.000"
            return gen.observe_statement_field({1: text}, field_name="total_equity", family=family,
                                               period_kind="INSTANT", period="FY2025",
                                               statement_pages={"BS": [1]})

        for family in ("DN", "CTCK", "TCTD"):
            for bad in ("TONG CONG NO PHAI TRA VA\nTONG VON CHU SO HUU",
                        "440 Tong cong nguon von Tong von chu so huu",
                        "Tong no phai tra va tong von chu so huu"):
                self.assertIsNone(read(bad, family))
        for family in ("DN", "CTCK"):
            for good in ("400 | D. VONCHU SO HOU", "400 V ON CH O S O HUU",
                         "NGUON VON Ma so Minh\nD. Von chu so huu 400"):
                self.assertEqual(read(good, family).value, "200000")
            for bad in ("| 410 Von chu so huu", "440 Von chu so huu", "400 No phai tra",
                        "400 Tong cong no phai tra va von chu so huu", "VONCHU SO HOU"):
                self.assertIsNone(read(bad, family))
        self.assertIsNone(read("400 Von chu so huu", unit=""))

    def test_equity_anchor_with_ocr_margins_and_note_references(self):
        header = "Bang can doi ke toan 2025\nDon vi: VND\n"
        for row in ("ị | D. VON CHU SO HUU 400 200.000 | 100.000",
                    "LI 400 D. VON CHU SO HUU 200.000 100.000 VA",
                    "r1 ?R ~ D. VON CHU SO HOU 400 200.000 100.000 AS",
                    "VON CHU SO HUU (400 = 410) 400 VI.17 200.000 100.000"):
            with self.subTest(row=row):
                result = observe(header + row, field="total_equity", kind="INSTANT")
                self.assertEqual(result.value, "200000")

    def test_positioned_equity_rejects_combined_total(self):
        spec = gen.base.LINE_SPECS["DN"]["total_equity"]
        tokens = gen.base.ocr_page_tokens(page("200.000"))
        for token in tokens:
            token["text"] = {"10": "400", "Doanh": "Vonchu", "thu": "so",
                             "thuan": "hou"}.get(token["text"], token["text"])
        self.assertEqual(gen._positioned(tokens, spec, 2025)[1][0], 200000)
        next(t for t in tokens if t["text"] == "Vonchu")["text"] = "No phai tra va von chu"
        self.assertIsNone(gen._positioned(tokens, spec, 2025)[1])

    def test_wrapped_income_totals(self):
        header = TITLE + "\nDon vi: VND\nThuyet minh Nam 2025 Nam 2024\n"
        for label, field in (("| 10 Doanh thu thuan ve ban hang va\ncung cap dich vu 23", "net_revenue"),
                             ("— 3. Doanh thu thuan ve ban hang va\ncung cp dich vu 10 28", "net_revenue"),
                             ("— 18. Loi nhuan sau thue thu nhap 60\n—} doanh nghiep (60=50-51-52)", "npat")):
            self.assertEqual(observe(header + label + " 200.000 100.000", field=field).value, "200000")
        self.assertIsNone(observe(header + "— 3. Doanh thu thuan\nGia von 11 200.000 100.000"))

    def test_bank_cash_flow_printed_sign(self):
        def read(label, amount, units):
            text = f"Bao cao luu chuyen tien te\n2025 2024\n{units}\n{label} {amount} 100.000"
            return gen.observe_statement_field({1: text}, field_name="cfo", family="TCTD",
                                               period_kind="ANNUAL", statement_pages={"CF": [1]})
        label = "Luu chuyen tien thuan su dung vao hoat dong kinh doanh"
        noisy = "Luu chuyen tien thuan str dung vao hoat deng\nkinh doanh"
        units = "minh triệu déng triéu déng"
        self.assertEqual(read(noisy, "200.000", units).value, "200000000000")
        self.assertEqual(read(label, "(200.000)", "Don vi: VND").value, "-200000")
        self.assertIsNone(read(label, "200.000", "trieu deng"))
        self.assertIsNone(read(label, "200.000", units + "\nDon vi: VND"))
        self.assertIsNone(read(label + " truoc thay doi", "200.000", units))

    def test_unusable_text_and_insurance_abstain(self):
        damaged = "BANG CAN 801 K~ TOAN HO'P NHAT\nCong ty C6 ph~n Di~n L~nh Thuy~t minh"
        self.assertEqual(gen.native_text_status(damaged), gen.OCR_REQUIRED)
        self.assertIsNone(gen.native_text_status("Bang can doi ke toan\nChi phi ~ 20"))
        insurance = "Doanh thu phi bao hiem\nPhi nhuong tai bao hiem\nChi boi thuong bao hiem goc"
        self.assertEqual(gen.recognize_form_family([TITLE, "Chi phi bao hiem"]), "DN")
        for text, status in ((damaged, gen.OCR_REQUIRED), (insurance, gen.UNSUPPORTED_INSURANCE)):
            family = gen.recognize_form_family([TITLE, text])
            self.assertEqual(family, status)
            self.assertIsNone(gen.observe_statement_field({1: IS}, family=family,
                              field_name="net_revenue", period_kind="ANNUAL"))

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

    def test_printed_units_only(self):
        def read(unit):
            return observe(IS.replace("Don vi: VND", unit), page("200.000"))

        for declaration in ("Đom vị tính: VND", "Đon v ị tính: VND", "Đ ơ n v ị t í n h: V N Đ"):
            self.assertEqual(read(declaration), read("Đơn vị tính: VND"))
        self.assertEqual(read("Đom vị tính: t r i ệ u V N D").scale, 1_000_000)
        for bad in ("Đom vị tính:", "Đom vị tính: triệu", "Đom vị tính: USD",
                    "Đom vị tính: ? VND", "Đom vị tính: VND\nĐơn vị tính: nghìn VND"):
            self.assertIsNone(read(bad))
        self.assertEqual(read("| minh ~~ _VND — VND —").scale, 1)
        self.assertIsNone(read("_VND —"))

    def test_full_currency_name_with_margin_noise(self):
        for suffix in ("", " *", " ‘IN", " k"):
            text = IS.replace("Don vi: VND", "Đơn vị tính: Đồng Việt Nam" + suffix)
            self.assertEqual(observe(text, page("200.000")), observe(IS, page("200.000")))
            self.assertIsNone(observe(text + "\nĐơn vị tính: nghìn VND", page("200.000")))

    def test_short_table_rule_does_not_split_overlapping_amounts(self):
        data = page("200.000")
        tokens = data["ocr_derived_text_evidence"]["tokens"]
        for t in tokens:
            if t["text"] == "100.000":
                t.update(top=30, bottom=69)
        tokens.append(dict(text="|", top=33, bottom=39, x0=1, x1=3))
        self.assertEqual(observe(IS, data).value, "200000")

    def test_displaced_native_columns(self):
        def words(line):
            result = []
            for token in line.split():
                x = {"30/6/2025": 400, "30/6/2024": 600, "200.000": 400, "(100.000)": 600}.get(token, 80)
                y = 10 if "/" in token else 90 if x > 80 else 55
                result.append((x-40, y, x, y+10, token))
            return result

        def read(line, field="net_revenue"):
            spec = gen.base.LINE_SPECS["DN"][field]
            return gen._native_half_year(words("30/6/2025 30/6/2024 " + line), spec, 2025)

        line = "Doanh thu thuan (10 = 01 - 02) 10 IX.3 200.000 (100.000)"
        self.assertEqual(read(line)[0], 200000)
        self.assertEqual(read("Loi nhuan sau thue (60 = 50 - 51 - 52) 60 200.000 (100.000)", "npat")[0], 200000)
        self.assertEqual(read("Tien thuan tu hoat dong kinh doanh II. Hoat dong dau tu "
                              "17 30.000 40.000 20 200.000 (100.000) 21", "cfo")[0], 200000)
        for bad in (line + " " + line, line.replace("thuan", "khac"), line.replace("01", "03"),
                    line.replace(")", "", 2), line.replace("200.000", "(100.000)")):
            self.assertIsNone(read(bad))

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
