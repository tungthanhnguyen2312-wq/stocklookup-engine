"""Regression tests for generic statement-line observations (Phase 2-B).

Every case is a synthetic page text written for the test; each pins a defect found while running
the engine over retained filings (OCR glyph/label noise, column order, sub-total confusion,
owners'-share semantics).  No benchmark value is used.
"""
from __future__ import annotations

from stocklookup_core.financial import statement_line_observations as S


def test_amount_parsing_accepts_ocr_superscript_two_and_trailing_dot_only_when_grouped():
    assert S.parse_amount("10.²10.7²3") == 10_210_723
    assert S.parse_amount("835.339.") == 835_339
    assert S.parse_amount("(5.002.589)") == -5_002_589
    assert S.parse_amount("1,507,624") == 1_507_624
    assert S.parse_amount("V.13") is None
    assert S.parse_amount("12.34.5") is None


def test_fold_removes_ocr_horn_apostrophe_and_accents():
    assert S.fold("BÁO CÁO LU'U CHUYỂN TIỀN TỆ") == "bao cao luu chuyen tien te"


def test_unit_declaration_ocr_variants():
    assert S.unit_scale_of_line("æì Bon vj: Triệu VND") == 1_000_000
    assert S.unit_scale_of_line("ea] Den vi: Trigu VND") == 1_000_000
    assert S.unit_scale_of_line("Đơn vị tính: VND") == 1
    assert S.unit_scale_of_line("Đơn vị: Triệu đồng") == 1_000_000
    assert S.unit_scale_of_line("Lợi nhuận sau thuế 1.000") is None


def test_fuzzy_anchor_tolerates_ocr_noise_but_not_a_different_word():
    assert S.anchor_in(S.fold("XII — Loi nhuận sau thud"), "loi nhuan sau thue")
    assert not S.anchor_in(S.fold("Loi nhuan truoc thue"), "loi nhuan sau thue")
    assert not S.anchor_in(S.fold("Thu nhap tir hoat dong dich vu"), "tong thu nhap hoat dong")


_BANK_IS = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG
Đơn vị: Triệu VND
CHỈ TIÊU Năm 2025 Năm 2024
1 Thu nhập lãi và các khoản thu nhập tương tự 5.501.970 4.276.780
I Thu nhập lãi thuần 1.891.741 1.444.335
TỔNG THU NHẬP HOẠT ĐỘNG 2.213.574 1.502.085
VIII TỔNG CHI PHÍ HOẠT ĐỘNG (280.526) (153.005)
XI Tổng lợi nhuận trước thuế 1.104.225 703.774
XIII — Lợi nhuận sau thuế 894.337 560.822
XIV Lãi cơ bản trên cổ phiếu (VND) 1.123 704
"""

_BANK_CF = """BÁO CÁO LU'U CHUYỂN TIỀN TỆ
Đơn vị: Triệu VND
LƯU CHUYỂN TIỀN TỪ HOẠT ĐỘNG KINH DOANH
01 Thu nhập lãi và các khoản thu nhập tương tự nhận được 4.816.463 4.534.953
Lưu chuyển tiền thuần từ hoạt động kinh doanh trước những thay
đổi về tài sản và vốn lưu động 1.403.135 1.357.478
Lưu chuyển tiền thuần từ hoạt động kinh doanh 1.546.431 (5.002.589)
"""

_BANK_BS = """BÁO CÁO TÌNH HÌNH TÀI CHÍNH
Đơn vị: Triệu VND
TỔNG VỐN CHỦ SỞ HỮU 9.876.289 9.007.188
"""


def _bank_pages():
    return {1: _BANK_BS, 2: _BANK_IS, 3: _BANK_CF}


def _value(pages, field, kind, family=S.FORM_CREDIT_INSTITUTION):
    obs = S.observe_statement_field(pages, field_name=field, period_kind=kind, family=family)
    return None if obs is None else obs.value


def test_label_only_credit_institution_rows_scale_and_per_share_unit():
    pages = _bank_pages()
    assert _value(pages, "npat", S.PERIOD_ANNUAL) == "894337000000"
    assert _value(pages, "net_interest_income", S.PERIOD_ANNUAL) == "1891741000000"
    assert _value(pages, "total_operating_income", S.PERIOD_ANNUAL) == "2213574000000"
    assert _value(pages, "basic_eps", S.PERIOD_ANNUAL) == "1123"  # per share: never scaled


def test_operating_cash_flow_skips_the_pre_working_capital_subtotal_and_the_header():
    assert _value(_bank_pages(), "cfo", S.PERIOD_ANNUAL) == "1546431000000"


def test_single_owner_class_owner_share_is_the_printed_total():
    pages = _bank_pages()
    obs = S.observe_statement_field(pages, field_name="npat_parent", period_kind=S.PERIOD_ANNUAL,
                                    family=S.FORM_CREDIT_INSTITUTION)
    assert obs.value == "894337000000"
    assert obs.notes == ["SINGLE_OWNER_CLASS_NO_NON_CONTROLLING_INTEREST_PRINTED"]
    assert _value(pages, "equity_parent", S.PERIOD_INSTANT) == "9876289000000"


def test_owner_share_is_never_the_total_when_a_non_controlling_split_is_printed():
    pages = _bank_pages()
    pages[1] = _BANK_BS + "6 Lợi ích của cổ đông không kiểm soát 71.521 60.000\n"
    assert _value(pages, "equity_parent", S.PERIOD_INSTANT) is None


_INTERIM_YTD_FIRST = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG
Đơn vị: Triệu VND
Lũy kế từ đầu năm đến cuối quý này Quý III
CHỈ TIÊU Năm nay Năm trước Năm nay Năm trước
1. Thu nhập lãi và các khoản thu nhập tương tự 5.839.452 4.026.565 2.194.200 1.515.885
XI. Lợi nhuận sau thuế 835,339 736.213 279,115 253.789
"""


def test_interim_column_order_is_read_from_the_page():
    pages = {1: _INTERIM_YTD_FIRST}
    assert _value(pages, "npat", S.PERIOD_YEAR_TO_DATE) == "835339000000"
    assert _value(pages, "npat", S.PERIOD_QUARTER) == "279115000000"


def test_two_column_year_to_date_page_and_leader_dash():
    page = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG GIỮA NIÊN ĐỘ
Đơn vị: Triệu VND
9 tháng 9 tháng
CHỈ TIÊU năm 2026 năm 2025
XI Lợi nhuận sau thuế — 835.339. 736.²13
"""
    assert _value({1: page}, "npat", S.PERIOD_YEAR_TO_DATE) == "835339000000"
    assert _value({1: page}, "npat", S.PERIOD_QUARTER) is None


def test_corporate_line_code_row_and_printed_dash():
    page = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT
Đơn vị tính: VND
17. Lợi nhuận sau thuế thu nhập doanh nghiệp (60=50-51-52) 60 15.514.931.571.606 12.020.000.000.000
18. Lãi cơ bản trên cổ phiếu 70 33 1.973 1.540
19. Lãi suy giảm trên cổ phiếu 71 - -
"""
    pages = {1: page}
    assert _value(pages, "npat", S.PERIOD_ANNUAL, S.FORM_CORPORATE) == "15514931571606"
    assert _value(pages, "basic_eps", S.PERIOD_ANNUAL, S.FORM_CORPORATE) == "1973"
    dash = S.observe_statement_field(pages, field_name="diluted_eps", period_kind=S.PERIOD_ANNUAL,
                                     family=S.FORM_CORPORATE)
    assert dash.value is None and dash.provenance == S.PRINTED_DASH


def test_form_family_from_printed_code_or_unique_statement_labels():
    assert S.recognize_form_family(["Mẫu số B 02a/TCTD"]) == S.FORM_CREDIT_INSTITUTION
    assert S.recognize_form_family(["B01-CTCK/HN"]) == S.FORM_SECURITIES
    assert S.recognize_form_family(iter([_BANK_IS])) == S.FORM_CREDIT_INSTITUTION
