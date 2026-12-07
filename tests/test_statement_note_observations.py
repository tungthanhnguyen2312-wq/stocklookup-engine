"""Unit tests for the generic note-field observer (synthetic page texts only)."""
from __future__ import annotations

from datetime import date

from stocklookup_core.financial import statement_note_observations as notes
from stocklookup_core.financial.statement_line_observations import PRINTED, PRINTED_DASH


def observe(pages, field, period="FY2030", family=None):
    return notes.observe_note_field(pages, field_name=field, period=period, family=family)


SHARE_NOTE = """BẢN THUYẾT MINH BÁO CÁO TÀI CHÍNH (tiếp theo)
21.3 Cổ phiếu
Chi tiết cổ phiếu của Công ty như sau:
31/12/2030 31/12/2029
(cổ phiếu) (cổ phiếu)
Số lượng cổ phiếu đăng ký phát hành 123.456.789 111.111.111
Số lượng cổ phiếu đã bán ra công chúng 120.000.000 110.000.000
- Cổ phiếu phổ thông 120.000.000 110.000.000
- Cổ phiếu ưu đãi - -
Số lượng cổ phiếu được mua lại (cổ phiếu quỹ) 2.500.000 1.000.000
Số lượng cổ phiếu đang lưu hành 117.500.000 109.000.000
Mệnh giá cổ phiếu đang lưu hành (VND/cổ phiếu) 10.000 10.000
"""


def test_period_windows():
    assert notes.period_window("FY2030") == notes.PeriodWindow(date(2030, 1, 1), date(2030, 12, 31))
    assert notes.period_window("FY2030_RESTATED_X").end == date(2030, 12, 31)
    assert notes.period_window("Q3/2031") == notes.PeriodWindow(date(2031, 7, 1), date(2031, 9, 30))
    assert notes.period_window("9M/2031") == notes.PeriodWindow(date(2031, 1, 1), date(2031, 9, 30))
    assert notes.period_window("bogus") is None


def test_share_counts_period_end_column():
    pages = {1: "MỤC LỤC", 30: SHARE_NOTE}
    issued = observe(pages, "issued_shares")
    assert (issued.value, issued.provenance, issued.page) == ("120000000", PRINTED, 30)
    assert observe(pages, "treasury_shares").value == "2500000"
    assert observe(pages, "outstanding_shares").value == "117500000"


def test_share_counts_ocr_accent_loss_and_glyph_digits():
    text = SHARE_NOTE.replace("Số lượng cổ phiếu đang lưu hành 117.500.000", "| So luong cd phieu dang luu hanh 117.500.00²")
    assert observe({5: text}, "outstanding_shares").value == "117500002"


def test_share_counts_opening_column_first_is_respected():
    text = SHARE_NOTE.replace("31/12/2030 31/12/2029", "01/01/2030 31/12/2030")
    assert observe({5: text}, "issued_shares").value == "110000000"
    words = SHARE_NOTE.replace("31/12/2030 31/12/2029", "Số đầu năm Số cuối năm")
    assert observe({5: words}, "outstanding_shares").value == "109000000"


def test_share_counts_interim_header_matches_period_end():
    text = SHARE_NOTE.replace("31/12/2030 31/12/2029", "30/09/2031 01/01/2031")
    assert observe({5: text}, "outstanding_shares", period="Q3/2031").value == "117500000"


def test_treasury_dash_is_printed_dash_not_zero():
    text = SHARE_NOTE.replace("Số lượng cổ phiếu được mua lại (cổ phiếu quỹ) 2.500.000 1.000.000",
                              "Số lượng cổ phiếu được mua lại (cổ phiếu quỹ) - -")
    obs = observe({5: text}, "treasury_shares")
    assert obs.provenance == PRINTED_DASH and obs.value is None


def test_absent_rows_are_not_observed():
    text = "\n".join(l for l in SHARE_NOTE.splitlines() if "mua lại" not in l)
    assert observe({5: text}, "treasury_shares") is None
    assert observe({5: "Cổ phiếu quỹ (415) (1.234.567)"}, "treasury_shares") is None  # VND line, no share count


def test_malformed_period_end_amount_fails_closed():
    text = SHARE_NOTE.replace("Số lượng cổ phiếu đang lưu hành 117.500.000", "Số lượng cổ phiếu đang lưu hành 117.5000.00")
    assert observe({5: text}, "outstanding_shares") is None


def test_weighted_average_and_par_rows_are_not_outstanding_shares():
    text = """Lãi cơ bản trên cổ phiếu
Bình quân gia quyền của số cổ phiếu phổ thông đang lưu hành trong năm 99.000.000 98.000.000
Mệnh giá cổ phiếu đang lưu hành (VND/cổ phiếu) 10.000 10.000
"""
    assert observe({9: text}, "outstanding_shares") is None


def test_share_and_vnd_pair_table_layout():
    text = """Vốn cổ phần
31/12/2030 31/12/2029
Số cổ phiếu VND Số cổ phiếu VND
Cổ phiếu đã phát hành 5.000.000 50.000.000.000 4.000.000 40.000.000.000
Cổ phiếu đang lưu hành 4.900.000 49.000.000.000 3.900.000 39.000.000.000
"""
    assert observe({3: text}, "issued_shares").value == "5000000"
    assert observe({3: text}, "outstanding_shares").value == "4900000"


ACCOUNTING_POLICY = """III. CHÍNH SÁCH KẾ TOÁN
2. Chuẩn mực và chế độ kế toán áp dụng
Báo cáo tài chính được lập phù hợp với Hệ thống kế toán các tổ chức tín dụng theo Quyết định số
479/2004/QĐ-NHNN ngày 29 tháng 4 năm 2004 và Thông tư số 49/2014/TT-NHNN ngày 31 tháng 12 năm 2014;
Quyết định số 16/2007/QD-NHNN về chế độ báo cáo tài chính; Chuẩn mực kế toán Việt Nam do Bộ Tài chính
ban hành bao gồm:
• Quyết định số 149/2001/QĐ-BTC ngày 31 tháng 12 năm 2001 về việc ban hành bốn Chuẩn mực Kế toán;
3. Các cơ sở đánh giá và ước tính kế toán
Thông tư số 22/2019/TT-NHNN quy định giới hạn an toàn.
"""


def test_accounting_circular_regime_paragraph_ids():
    obs = observe({1: "Mẫu B05/TCTD ban hành theo Thông tư số 49/2014/TT-NHNN", 12: ACCOUNTING_POLICY},
                  "accounting_circular", family="TCTD")
    assert obs.provenance == PRINTED and obs.page == 12
    assert obs.value == ["QĐ 479/2004/QĐ-NHNN", "TT 49/2014/TT-NHNN", "QĐ 16/2007/QĐ-NHNN"]


def test_accounting_circular_ocr_variants_replaced_and_not_effective():
    text = """IIl. CHUAN MUC VA CHE DO KE TOAN AP DUNG
III.1 Co so lap bao cao tai chinh hop nhat
Bao cao duoc lap theo Che do ke toan doanh nghiep ban hanh theo Thong tu s6 200/20 14/TT-BTC ngay
22 thang 12 nam 2014, Thong tu 202/2014/TT-BTC huong dan lap bao cao hop nhat. Thong tu 202 thay the
cho phan XIII Thong tu s6 161/2007 /TT-BTC ngay 31/12/2007.
Huong dan ke toan moi da ban hanh nhung chua co hieu luc
Thong tu 99/2025/TT-BTC co hieu luc tu 01/01/2026.
III.2 Ky ke toan
"""
    obs = observe({7: text}, "accounting_circular")
    assert obs.value == ["TT 200/2014/TT-BTC", "TT 202/2014/TT-BTC"]


def test_accounting_circular_form_header_fallback_and_absent():
    obs = observe({1: "Mẫu B01-DN ban hành theo Thông tư 200/2014/TT-BTC"}, "accounting_circular")
    assert obs is not None and obs.value == ["TT 200/2014/TT-BTC"]
    assert observe({1: "Thuế suất áp dụng theo Thông tư 130/2008/TT-BTC."}, "accounting_circular") is None


def test_normalize_authority():
    assert notes.normalize_authority("0479", "2004", "qb", "nhnn") == "QĐ 479/2004/QĐ-NHNN"
    assert notes.normalize_authority("200", "20 14", "tt", "btc") == "TT 200/2014/TT-BTC"


DIVIDEND_NOTE = """Cổ tức
Theo Nghị quyết Đại hội đồng cổ đông ngày 20/04/2031, Công ty chi trả cổ tức bằng tiền năm 2030
với mức 1.500 đồng/cổ phiếu, ngày thanh toán 15/08/2031.
"""


def test_cash_dividend_per_share_in_period():
    obs = observe({20: DIVIDEND_NOTE}, "cash_dividend_per_share", period="Q3/2031")
    assert (obs.value, obs.provenance) == ("1500", PRINTED)
    assert observe({20: DIVIDEND_NOTE}, "cash_dividend_per_share", period="9M/2031").value == "1500"


def test_cash_dividend_outside_period_is_not_observed():
    assert observe({20: DIVIDEND_NOTE}, "cash_dividend_per_share", period="FY2030") is None


def test_cash_dividend_percent_of_par_only():
    text = """Cổ tức
Ngày 10/07/2031 Hội đồng quản trị quyết định tạm ứng cổ tức bằng tiền mặt
tỷ lệ 12,5% trên mệnh giá.
"""
    obs = observe({4: text}, "cash_dividend_per_share", period="Q3/2031")
    assert obs.value == "12.5" and "UNIT_PERCENT_OF_PAR" in obs.notes


def test_stock_dividend_and_total_amount_are_not_cash_per_share():
    text = """Cổ tức
Ngày 10/07/2031 Công ty phát hành cổ phiếu trả cổ tức tỷ lệ 10%.
Cổ tức đã trả 12.000 15.000
"""
    assert observe({4: text}, "cash_dividend_per_share", period="Q3/2031") is None


def test_unknown_field_returns_none():
    assert observe({1: SHARE_NOTE}, "npat") is None


def test_share_leading_separator_dash_wrapped_labels_and_negative_treasury():
    text = """Cổ phiếu
30/09/2031 31/12/2030
Cổ phiếu đã phát hành
Cổ phiếu đã phát hành và được góp vốn đầy
đủ
— Cổ phiếu phổ thông 250.000.000 200.000.000
Số lượng cổ phiếu quỹ (5.000.000) (5.000.000)
Số lượng cổ phiếu
đang lưu hành — 245.000.000 195.000.000
"""
    assert observe({2: text}, "issued_shares", period="Q3/2031").value == "250000000"
    assert observe({2: text}, "treasury_shares", period="Q3/2031").value == "-5000000"
    assert observe({2: text}, "outstanding_shares", period="Q3/2031").value == "245000000"


def test_eps_table_is_excluded_from_outstanding_shares():
    text = """38. Lãi suy giảm trên cổ phiếu
Số lượng cổ phiếu phổ thông đang lưu hành 100.000.000 90.000.000
"""
    assert observe({10: text}, "outstanding_shares") is None


def test_dividend_par_value_excluded_alt_phrase_and_equity_pct():
    text = """ESOP năm 2031 với 1.000.000 cổ phiếu, mệnh giá 10.000 đồng/ cổ phiếu.
Trích quỹ (60% LNST) và chia cổ tức năm 2030 bằng tiền mặt tỷ lệ 20% ngày 06/06/2031.
Theo Nghị quyết ngày 15/07/2031 chi trả cé tức bằng tiền (01 cổ phiếu được nhận 2.000 đồng).
"""
    assert observe({3: text}, "cash_dividend_per_share", period="Q3/2031").value == "2000"
    assert observe({3: text}, "cash_dividend_per_share", period="9M/2031").value == "2000"

    cf_and_equity = {
        1: "76. Cổ tức, lợi nhuận đã trả cho chủ sở hữu (500.000.000.000)",
        2: "Chi trả cổ tức năm 2030\n(tỷ lệ 10%) theo Nghị quyết\nngày 23/04/2031 (500.000.000.000)",
    }
    obs = observe(cf_and_equity, "cash_dividend_per_share", period="9M/2031")
    assert obs is not None and obs.value == "10" and "UNIT_PERCENT_OF_PAR" in obs.notes


def test_accounting_circular_vas_list_variants_transition_and_form_consensus():
    vas_text = """2.1 Chuẩn mực và Chế độ kế toán áp dụng
Báo cáo tài chính được lập phù hợp với Thông tư số 210/2014/TT-BTC và Thông tư số 334/2016/TT-BTC
và các Chuẩn mực Kế toán Việt Nam khác do Bộ Tài chính ban hành theo:
> Quyết định số 165/2002/QĐ-BTC ngày 31/12/2002 về Chuan mvc kế toán;
> Quyết định số 12/2005/QĐ-BTC ngày 15/02/2005 về Chuan | mực kế toán;
> Quyết định số 100/2005/QĐ-BTC ngày 28/12/2005 về Chuan mu kế toán.
"""
    assert observe({5: vas_text}, "accounting_circular").value == ["TT 210/2014/TT-BTC", "TT 334/2016/TT-BTC"]

    transition_text = """2.35 Thay đổi trong các chính sách kế toán
Tập đoàn đã chuyển đổi từ Chế độ kế toán ban hành theo Thông tư số 200/2014/TT-BTC sang
Chế độ kế toán ban hành theo Thông tư số 99/2025/TT-BTC.
"""
    # The regime paragraph cites both regimes of a printed transition; only replaced/repealed ids drop.
    assert observe({6: transition_text}, "accounting_circular").value == ["TT 200/2014/TT-BTC", "TT 99/2025/TT-BTC"]

    header_pages = {
        1: "Mẫu số B01-DN/HN (Kèm theo Thông tư số 43/2026/TT-BTC)",
        2: "Mẫu số B02-DN/HN (Kèm theo Thông tư số 43/2026/TT-BTC)",
        3: "Mẫu số B03-DN/HN (Kèm theo Thông tư số 43/2020/TT-BTC)",
    }
    assert observe(header_pages, "accounting_circular").value == ["TT 43/2026/TT-BTC"]
