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


_CORP_INTERIM_P1 = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT
Kỳ kế toán kết thúc ngày
Mã Thuyết Quý 3/2026 Quý 3/2025 30/09/2026 30/09/2025
số minh VND VND VND VND
01 Doanh thu bán hàng và cung cấp dịch vụ 5.209.188.121.622 1.683.601.162.966 10.306.740.617.317 5.386.610.283.074
02 Các khoản giảm trừ doanh thu (89.075.291.040) (470.738.091) (90.825.216.694) (598.010.950)
10 Doanh thu thuần về bán hàng và
cung cấp dịch vụ 31 5.120.112.830.582 1.683.130.424.875 10.215.915.400.623 5.386.012.272.124
"""
_CORP_INTERIM_P2 = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT
(tiếp theo)
Mã Thuyết Quý 3/2026 Quý 3/2025 30/09/2026 30/09/2025
số minh VND VND VND VND
61 Lợi nhuận sau thuế của Công ty mẹ 1.118.731.451.578 (878.216.892.727) 2.988.780.736.353 (1.482.134.560.848)
70 Lãi cơ bản trên cổ phiếu 29(a) 466 (405) 1.245 (684)
"""


def test_column_currency_header_wrapped_code_row_and_continuation_page_order():
    pages = {1: _CORP_INTERIM_P1, 2: _CORP_INTERIM_P2}
    assert S.page_unit_scale(_CORP_INTERIM_P1) == 1
    # Code 10 opens a label that wraps onto the value line; row 02 above it is another row.
    assert _value(pages, "net_revenue", S.PERIOD_QUARTER, S.FORM_CORPORATE) == "5120112830582"
    assert _value(pages, "net_revenue", S.PERIOD_YEAR_TO_DATE, S.FORM_CORPORATE) == "10215915400623"
    # The continuation page has no all-positive row: it keeps the first page's column order.
    assert _value(pages, "npat_parent", S.PERIOD_YEAR_TO_DATE, S.FORM_CORPORATE) == "2988780736353"
    assert _value(pages, "basic_eps", S.PERIOD_QUARTER, S.FORM_CORPORATE) == "466"


def test_item_number_is_not_a_line_code_and_glued_ocr_marks_are_dropped():
    page = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT
Đơn vị tính: VND
15. Lợi nhuận sau thuế thu nhập doanh nghiệp — çç 1.400.895.156.847 800.²²6.²11.464~
"""
    assert S.parse_amount("1.167.068.107.309~") == 1_167_068_107_309
    assert _value({1: page}, "npat", S.PERIOD_ANNUAL, S.FORM_CORPORATE) == "1400895156847"


def test_fail_closed_when_a_value_column_is_unreadable():
    bs = """BẢNG CÂN ĐỐI KẾ TOÁN HỢP NHẤT
Đơn vị tính: VND
429 Lợi ích cổ đông không kiểm soát 28 m.7 3.553.829.162.892
"""
    assert _value({1: bs}, "non_controlling_interest", S.PERIOD_INSTANT, S.FORM_CORPORATE) is None
    eps = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT
Đơn vị tính: VND
19. Lãi cơ bản trên cổ phiếu 70 38 ~º 3,66 2.509
"""
    assert _value({1: eps}, "basic_eps", S.PERIOD_ANNUAL, S.FORM_CORPORATE) is None


def test_operating_cash_flow_subtotal_excluded_when_amounts_split_its_label():
    cf = """BÁO CÁO LƯU CHUYỂN TIỀN TỆ HỢP NHẤT
Đơn vị tính: VND
LƯU CHUYỂN TIỀN TỪ HOẠT ĐỘNG KINH DOANH
gờ Lợi nhuận từ hoạt động kinh doanh trước 2.834.617.830.522 116.798.858.485
những thay đổi vốn lưu động
"""
    assert _value({1: cf}, "cfo", S.PERIOD_YEAR_TO_DATE, S.FORM_CORPORATE) is None


def test_owner_share_withheld_when_non_controlling_label_words_run_together():
    bs = """BẢNG CÂN ĐỐI KẾ TOÁN HỢP NHẤT
Đơn vị tính: VND
D. VỐN CHỦ SỞ HỮU 400 9.077.319.930.386 8.859.450.516.042
7. Loiichctacé déngkhéngkiém soat 429 3.735.122.493.283 3.789.463.547.777
"""
    assert _value({1: bs}, "equity_parent", S.PERIOD_INSTANT, S.FORM_CORPORATE) is None


def test_garbled_note_reference_before_the_values_is_not_a_lost_column():
    page = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT
Đơn vị tính: VND
21, Lãi cơ bản trên cổ phiếu 70 — vũ.ī3 867 (3.229)
"""
    assert _value({1: page}, "basic_eps", S.PERIOD_ANNUAL, S.FORM_CORPORATE) == "867"


_PAN_STYLE_IS = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT GIỮA NIÊN ĐỘ Mẫu số B 02 — DN/HN
Đơn vị tính: VND
STT CHỈ TIÊU Mã Thuyết Kỳ báo cáo Lũy kế từ đầu năm đến cuối kỳ báo cáo
số Quý 3/2026 Quý 3/2025 Năm 2026 Năm 2025
1 Doanh thu bán hàng và 1 23 4,111,272,326,123 5,212,102,498,828 11,694,900,115,257 13,598,363,874,816
17 Loinhuansauthué thu — 60 335,736,615,861 266,378,896,981 1,363,519,879,034 724,316,240,835
nhập doanh nghiệp
18 : Lãi cơ bản trên cổ phiếu 70 781 6 3,793 1,584
"""


def test_em_dash_form_code_run_together_label_and_garbled_comparative_eps():
    pages = {1: _PAN_STYLE_IS}
    assert S.recognize_form_family(pages.values()) == S.FORM_CORPORATE
    assert _value(pages, "npat", S.PERIOD_QUARTER, S.FORM_CORPORATE) == "335736615861"
    assert _value(pages, "npat", S.PERIOD_YEAR_TO_DATE, S.FORM_CORPORATE) == "1363519879034"
    assert _value(pages, "basic_eps", S.PERIOD_QUARTER, S.FORM_CORPORATE) == "781"
    assert _value(pages, "basic_eps", S.PERIOD_YEAR_TO_DATE, S.FORM_CORPORATE) == "3793"


def test_space_inside_a_digit_group_is_rejoined_only_when_the_row_does_not_fit():
    bs = """BẢNG CÂN ĐỐI KẾ TOÁN HỢP NHẤT
Đơn vị tính: VND
7 Lợi ích cổ đông không kiểm soát 429 3,855,460, 149,352 3,735,122,493,283
"""
    assert _value({1: bs}, "non_controlling_interest", S.PERIOD_INSTANT, S.FORM_CORPORATE) == "3855460149352"
    # Two well-formed columns (a trailing period on the first) are never joined.
    assert S._row_values("835.339. 736.213") == [835339, 736213]


def test_securities_interim_row_with_printed_cell_separators():
    page = """Mẫu B02-CTCK/HN
BÁO CÁO KẾT QUẢ HOẠT ĐỘNG HỢP NHẤT QUÝ 3 NĂM 2026
Mã số CHỈ TIÊU Thuyết minh VND VND VND VND
71 | Thu nhập khác 14.415.129.876 347.981.023 15.338.891.274 3.525.138.949 |
²00 | X. LỢI NHUẬN KE TOAN SAU THUE TNDN 1.124.990.953.724 | — 1.475.598.669.616 | — 3.634.470.6²5.951 | — 3.²87.191.543.805
²01 | 1. Lợi nhuận sau thuế phan bd cho chi sé how 1.124.923.539.033 | — 1.475.127.883.911 | 3.633.959.467.672 | _3.288.629.106.949
"""
    pages = {1: page}
    assert _value(pages, "npat", S.PERIOD_QUARTER, S.FORM_SECURITIES) == "1124990953724"
    assert _value(pages, "npat", S.PERIOD_YEAR_TO_DATE, S.FORM_SECURITIES) == "3634470625951"
    assert _value(pages, "npat_parent", S.PERIOD_YEAR_TO_DATE, S.FORM_SECURITIES) == "3633959467672"


def test_lone_currency_column_header_and_coded_non_controlling_row_with_run_together_words():
    cf = """BÁO CÁO LƯU CHUYỂN TIỀN TỆ HỢP NHẤT GIỮA NIÊN ĐỘ
Cho kỳ kế toán chín tháng kết thúc ngày 30 tháng 9 năm 2026
VND
Lưu chuyển tiền thuần từ (sử dụng 20 (619,520,988,619) 5,576,732,880,830
vào) hoạt động kinh doanh
"""
    assert _value({1: cf}, "cfo", S.PERIOD_YEAR_TO_DATE, S.FORM_CORPORATE) == "-619520988619"
    bs = """BẢNG CÂN ĐỐI KẾ TOÁN HỢP NHẤT
Đơn vị tính: VND
7. Loiichctacé déngkhéngkiém soat 429 3.735.122.493.283 3.789.463.547.777
"""
    assert _value({1: bs}, "non_controlling_interest", S.PERIOD_INSTANT, S.FORM_CORPORATE) == "3735122493283"


def test_scaled_currency_column_header_declares_the_unit():
    page = """Báo cáo kết quả hoạt động hợp nhất Mẫu B03/TCTD-HN
STT Chỉ tiêu Thuyết 2025 2024
minh Triệu VND Triệu VND
XIIH — LOINHUAN SAU THUE 35.197.940 33.853.117
"""
    assert S.page_unit_scale(page) == 1_000_000
    assert _value({1: page}, "npat", S.PERIOD_ANNUAL) == "35197940000000"
    assert S.page_unit_scale("minh Triệu VND Nghìn VND\n") is None


_RESTATEMENT_TABLE = """PHỤ LỤC I: TRÌNH BÀY LẠI SỐ LIỆU NĂM 2025
BÁO CÁO KẾT QUẢ HOẠT ĐỘNG HỢP NHẤT Mẫu B03/TCTD-HN
Đơn vị: Triệu VND
Năm 2025 (Trình bày lại) Năm 2025 (Đã công bố) Chênh lệch
I Thu nhập lãi thuần 58.777.199 58.771.410 5.789
XIII LỢI NHUẬN SAU THUẾ 35.231.688 35.197.940 33.748
XIV Lợi ích của cổ đông thiểu số (20.277) (20.277) —
"""


def test_restated_prior_year_is_read_only_where_the_difference_reconciles():
    pages = {1: _RESTATEMENT_TABLE}
    assert _value(pages, "npat", S.PERIOD_RESTATED_ANNUAL) == "35231688000000"
    assert _value(pages, "net_interest_income", S.PERIOD_RESTATED_ANNUAL) == "58777199000000"
    assert _value({1: _RESTATEMENT_TABLE.replace("33.748", "33.000")}, "npat", S.PERIOD_RESTATED_ANNUAL) is None
    assert _value({1: _RESTATEMENT_TABLE.replace("TRÌNH BÀY LẠI", "").replace("Trình bày lại", "")},
                  "npat", S.PERIOD_RESTATED_ANNUAL) is None


def test_literal_label_outranks_an_ocr_tolerant_detail_line():
    cf = """BÁO CÁO LƯU CHUYỂN TIỀN TỆ HỢP NHẤT Mẫu B04/TCTD-HN
Đơn vị: Triệu VND
08 Tiền thuế thu nhập doanh nghiệp thực nộp trong năm (9.241.965) (8.854.401)
I Lưu chuyển tiền thuần từ hoạt động kinh doanh 116.230.551 59.122.831
"""
    assert _value({1: cf}, "cfo", S.PERIOD_ANNUAL) == "116230551000000"


def test_capitalised_next_row_label_is_not_a_continuation_and_separate_statements_rank_last():
    cf = """BÁO CÁO LƯU CHUYỂN TIỀN TỆ HỢP NHẤT Mẫu B04/TCTD-HN
Đơn vị: Triệu VND
08 Tiền thuế thu nhập doanh nghiệp thực nộp trong năm (9.241.965) (8.854.401)
Lưu chuyển tiền thuần từ hoạt động kinh doanh
trước những thay đổi về tài sản và nợ hoạt động 38.419.635 30.183.878
I Lưu chuyển tiền thuần từ hoạt động kinh doanh 116.230.551 59.122.831
"""
    assert _value({1: cf}, "cfo", S.PERIOD_ANNUAL) == "116230551000000"
    separate = _RESTATEMENT_TABLE.replace("HỢP NHẤT", "RIÊNG").replace("35.231.688 35.197.940 33.748",
                                                                         "34.540.468 34.506.669 33.799")
    pages = {1: separate, 2: _RESTATEMENT_TABLE}
    assert _value(pages, "npat", S.PERIOD_RESTATED_ANNUAL) == "35231688000000"


def test_unreadable_code_needs_the_primary_label_on_the_row_and_split_rows_are_not_the_total():
    is_page = """BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT GIỮA NIÊN ĐỘ Mẫu số B 02a-DN/HN
Đơn vị tính: VND
20. Lợi nhuận sau thuế của công ty mẹ | o | | 1.859.571.515.433 809.300.749.571 6.434.493.112.525 1.856.808.001.611
"""
    assert _value({1: is_page}, "npat", S.PERIOD_QUARTER, S.FORM_CORPORATE) is None
    cf = """BÁO CÁO LƯU CHUYỂN TIỀN TỆ HỢP NHẤT GIỮA NIÊN ĐỘ
Đơn vị tính: VND
I. Lưu chuyển tiền từ hoạt động kinh doanh
1. Lợi nhuận trước thuế | 7 |. 743.502.646.042 2.332.117.178.740
— Tiền chi khác cho hoạt động kinh doanh | 7 | (224.122.149.460) (180.544.591.090)
Luu chuyén tién thudn tic hoat dong kink dºanh | 2 =| | 2.738.981.106.106 | 3.414.230.602.443
"""
    assert _value({1: cf}, "cfo", S.PERIOD_YEAR_TO_DATE, S.FORM_CORPORATE) == "2738981106106"


# --- Generalization risks (review 2026-12-06): small per-share values and interim column order ---

_ANNUAL = dict(statement="IS", period_kind=S.PERIOD_ANNUAL, unit="VND/share")
_QTR = dict(statement="IS", period_kind=S.PERIOD_QUARTER, unit="VND/share", layout="QUARTER_AND_YTD")
_YTD = dict(statement="IS", period_kind=S.PERIOD_YEAR_TO_DATE, unit="VND/share", layout="QUARTER_AND_YTD")


def test_small_zero_and_negative_eps_are_values_when_the_columns_are_exact():
    # Exactly [current, comparative] on a page without a note column: no position is ambiguous.
    assert S.select_column([0, 1_200], note_column=False, **_ANNUAL) == 0
    assert S.select_column([5, 1_200], note_column=False, **_ANNUAL) == 5
    assert S.select_column([-3, 150], note_column=False, **_ANNUAL) == -3
    assert S.select_column([1_200, 7], note_column=False, **_ANNUAL) == 1_200
    assert S.select_column([4, -2, 9, 1], note_column=False, ytd_first=False, **_QTR) == 4
    assert S.select_column([4, -2, 9, 1], note_column=False, ytd_first=False, **_YTD) == 9


def test_small_eps_never_returns_the_comparative_when_a_note_column_makes_it_ambiguous():
    # "5" may be a note reference (comparative lost) or a valid EPS: the row is not read.
    assert S.select_column([5, 1_200], note_column=True, **_ANNUAL) is None
    # A small comparative after a two-digit note reference: never the note reference itself.
    assert S.select_column([37, 6_830, 4], note_column=True, **_ANNUAL) is None
    # Note reference, both columns, then a stray mark at the page edge.
    assert S.select_column([37, 6_830, 3_773, 4], note_column=True, **_ANNUAL) == 6_830
    # A leading single-digit note reference before two large columns reads the same either way.
    assert S.select_column([7, 6_830, 3_773], note_column=True, **_ANNUAL) == 6_830


def _interim_page(header, rows):
    return "\n".join([header] + [f"{label} {' '.join(values)}" for label, values in rows])


def test_interim_order_is_decided_by_revenue_not_by_a_profit_row_after_earlier_losses():
    # Quarter first.  The profit row's quarter exceeds its year-to-date (earlier quarters were
    # losses), which alone would imply year-to-date first; the revenue row decides.
    page = _interim_page("Chỉ tiêu Mã số", [
        ("01. Doanh thu bán hàng và cung cấp dịch vụ", ["5.000.000", "4.000.000", "14.000.000", "12.000.000"]),
        ("16. Lợi nhuận sau thuế", ["900.000", "800.000", "300.000", "200.000"]),
    ])
    assert S.interim_ytd_first(page) is False


def test_interim_order_with_negative_or_mixed_profit_rows_only_uses_monotone_rows():
    page = _interim_page("Chỉ tiêu", [
        ("Doanh thu thuần", ["14.000.000", "12.000.000", "5.000.000", "4.000.000"]),
        ("Lợi nhuận sau thuế", ["(300.000)", "200.000", "900.000", "(100.000)"]),
        ("Lợi nhuận khác", ["400.000", "(50.000)", "(20.000)", "10.000"]),
    ])
    assert S.interim_ytd_first(page) is True


def test_interim_order_fails_closed_when_monotone_rows_or_header_disagree():
    contradicting = _interim_page("Chỉ tiêu", [
        ("Doanh thu bán hàng", ["5.000.000", "4.000.000", "14.000.000", "12.000.000"]),
        ("Doanh thu hoạt động tài chính", ["9.000.000", "8.000.000", "3.000.000", "2.000.000"]),
    ])
    assert S.interim_ytd_first(contradicting) is None
    header_disagrees = _interim_page("Lũy kế từ đầu năm Quý 3", [
        ("Doanh thu bán hàng", ["5.000.000", "4.000.000", "14.000.000", "12.000.000"]),
    ])
    assert S.interim_ytd_first(header_disagrees) is None


def test_interim_order_from_the_printed_header_when_no_row_decides():
    rows = [("Lợi nhuận sau thuế", ["(300.000)", "200.000", "(900.000)", "100.000"])]
    assert S.interim_ytd_first(_interim_page("Chỉ tiêu Quý 3 Lũy kế từ đầu năm", rows)) is False
    assert S.interim_ytd_first(_interim_page("Chỉ tiêu 9 tháng Quý 3", rows)) is True
    # A title or period caption naming both periods is not a column header.
    assert S.interim_ytd_first(_interim_page("Báo cáo kết quả quý 3 và lũy kế 9 tháng", rows)) is None
    # No header and no deciding row: the quarter column is unknown, so nothing is read.
    assert S.interim_ytd_first(_interim_page("Chỉ tiêu", rows)) is None
    assert S.select_column([1, 2, 3, 4], ytd_first=None, note_column=False, **_QTR) is None


# --- Robustness found by re-reading the retained filings at a different OCR resolution ---

def test_damaged_scale_word_in_a_column_header_is_not_a_base_unit_declaration():
    page = "BÁO CÁO KẾT QUẢ HOẠT ĐỘNG\nNăm 2025 Năm 2025 Chênh lệch\nea i VND mL VND Trigu VND\nThu nhập lãi thuần 58.777.199"
    assert S.page_unit_scale(page) == 1_000_000
    assert S.page_unit_scale("BÁO CÁO\nVND VND VND VND\nDoanh thu 1.000.000") == 1
    # Conflicting scale words in one header line: no declaration.
    assert S.page_unit_scale("BÁO CÁO\nTriệu VND Nghìn VND\nDoanh thu 1.000") is None


def test_split_amount_with_a_leading_separator_is_read_only_rejoined():
    page = ("BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT\nĐơn vị: VND\n"
            "17.1 Phần thuộc về các cổ đông của công ty mẹ 61 195,756,189,127 156,192,900,845 963,087 ,575,991 402,892,023,559\n")
    spec = S.LineSpec("IS", ("61",), ("thuoc ve cac co dong",))
    [row] = S.find_rows({1: page}, [1], spec)
    assert row.values == [195_756_189_127, 156_192_900_845, 963_087_575_991, 402_892_023_559]
    assert row.rejoined is None


def _eps_note(rows_text):
    return {41: "Thuyết minh báo cáo tài chính (tiếp theo)\n21.4 Lãi cơ bản trên cổ phiếu\n" + rows_text}


def test_diluted_eps_printed_only_in_the_eps_note_is_read_for_the_year_not_the_quarter():
    pages = _eps_note("Lãi cơ bản trên mỗi cổ phiếu 1.123 704\nLãi suy giảm trên cổ phiếu 1.123 704\n"
                      "21.5 Chi tiết vốn đầu tư\nLãi suy giảm trên cổ phiếu 9.999 8.888\n")
    obs = S.observe_statement_field(pages, field_name="diluted_eps", period_kind=S.PERIOD_ANNUAL,
                                    family=S.FORM_CREDIT_INSTITUTION, statement_pages={})
    assert (obs.value, obs.page, obs.notes) == ("1123", 41, ["EPS_NOTE_SECTION"])
    assert S.observe_statement_field(pages, field_name="diluted_eps", period_kind=S.PERIOD_QUARTER,
                                     family=S.FORM_CREDIT_INSTITUTION, statement_pages={}) is None


def test_eps_note_restatement_subtable_and_lost_columns_are_not_read():
    restated = _eps_note("Lãi cơ bản trên mỗi cổ phiếu — 1076 CD\nTrình bày lại\nTrước điều chỉnh Sau điều chỉnh\n"
                         "Lãi cơ bản trên cổ phiếu (đồng) 924 949\n")
    assert S.observe_statement_field(restated, field_name="basic_eps", period_kind=S.PERIOD_YEAR_TO_DATE,
                                     family=S.FORM_CREDIT_INSTITUTION, statement_pages={}) is None


def test_profit_rows_alone_never_decide_the_interim_column_order():
    page = _interim_page("Chỉ tiêu", [("Lợi nhuận sau thuế", ["900.000", "800.000", "300.000", "200.000"])])
    assert S.interim_ytd_first(page) is None
    # A negative revenue line (e.g. net of returns in a loss quarter) does not vote either.
    page = _interim_page("Chỉ tiêu", [("Doanh thu thuần", ["(5.000)", "4.000.000", "14.000.000", "12.000.000"])])
    assert S.interim_ytd_first(page) is None


def test_restated_three_column_eps_keeps_a_small_printed_difference():
    restated = dict(statement="IS", period_kind=S.PERIOD_RESTATED_ANNUAL, unit="VND_PER_SHARE")
    assert S.select_column([3_858, 3_854, 4], note_column=False, **restated) == 3_858
    assert S.select_column([3_858, 3_854, 5], note_column=False, **restated) is None  # does not reconcile


def test_run_together_label_with_one_misread_letter_matches_only_the_same_label():
    assert S.anchor_in(S.fold("XV _Laico ban trén cé phiếu (VND)"), "lai co ban tren co phieu")
    assert not S.anchor_in(S.fold("Laisuy giảm trén cổ phiếu"), "lai co ban tren co phieu")


def test_credit_institution_parent_profit_is_the_net_row_after_the_nci_deduction():
    page = ("BÁO CÁO KẾT QUẢ HOẠT ĐỘNG HỢP NHẤT\nĐơn vị: Triệu VND\n"
            "XIII LỢI NHUẬN SAU THUẾ 35.231.688 35.197.940\n"
            "XIV Lợi ích của cổ đông thiểu số (20.277) (20.277)\n"
            "XVI Lợi nhuận thuần trong năm 35.211.411 35.177.663\n")
    obs = S.observe_statement_field({3: page}, field_name="npat_parent", period_kind=S.PERIOD_ANNUAL,
                                    family=S.FORM_CREDIT_INSTITUTION, statement_pages={"IS": [3]})
    assert (obs.value, obs.notes) == ("35211411000000", ["NET_PROFIT_AFTER_NCI_DEDUCTION_RECONCILED"])
    # Without the deduction row directly above, the net row is not taken as the parent's share.
    moved = page.replace("XIV Lợi ích của cổ đông thiểu số (20.277) (20.277)\n", "") + "Ghi chú thiểu số\n"
    obs = S.observe_statement_field({3: moved}, field_name="npat_parent", period_kind=S.PERIOD_ANNUAL,
                                    family=S.FORM_CREDIT_INSTITUTION, statement_pages={"IS": [3]})
    assert obs is None or "NET_PROFIT_AFTER_NCI_DEDUCTION" not in obs.notes



def test_credit_institution_net_row_must_reconcile_with_total_and_nci():
    base = ("BÁO CÁO KẾT QUẢ HOẠT ĐỘNG HỢP NHẤT\nĐơn vị: Triệu VND\n"
            "XIII LỢI NHUẬN SAU THUẾ 35.231.688 35.197.940\n"
            "XIV Lợi ích của cổ đông thiểu số (20.277) (20.277)\n"
            "XVI Lợi nhuận thuần trong năm 35.111.411 35.177.663\n")
    kw = dict(field_name="npat_parent", period_kind=S.PERIOD_ANNUAL, family=S.FORM_CREDIT_INSTITUTION,
              statement_pages={"IS": [3]})
    obs = S.observe_statement_field({3: base}, **kw)
    assert obs is None or "NET_PROFIT_AFTER_NCI_DEDUCTION_RECONCILED" not in obs.notes  # does not reconcile
    # A template-conforming statement prints XIII, XIV and then EPS (XV): no parent row is inferred.
    template = ("BÁO CÁO KẾT QUẢ HOẠT ĐỘNG HỢP NHẤT\nĐơn vị: Triệu VND\n"
                "XIII LỢI NHUẬN SAU THUẾ 35.231.688 35.197.940\n"
                "XIV Lợi ích của cổ đông thiểu số (20.277) (20.277)\n"
                "XV Lãi cơ bản trên cổ phiếu (VND) 3.858 3.854\n")
    assert S.observe_statement_field({3: template}, **kw) is None
    # The total row unreadable: the net row is not adopted on position and label alone.
    unread = base.replace("35.111.411", "35.211.411").replace("XIII LỢI NHUẬN SAU THUẾ 35.231.688 35.197.940\n", "")
    assert S.observe_statement_field({3: unread}, **kw) is None


def test_value_beside_letterless_digit_fragments_is_a_split_amount():
    line = "429 Lợi ích cổ đông không kiểm soát 28 18.714 887,80? 220.5 13.553.829.162.892"
    assert S._split_by_damage(line, 18714)
    # A damaged note reference with letters ("VỊ.17") leaves the amount beside it intact.
    assert not S._split_by_damage("VON CHU SO HUU 400 VỊ.17 149.568.352.619.326 131.220.010.876.575",
                                  149568352619326)
