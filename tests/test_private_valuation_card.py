import re

from stocklookup_core.decision.valuation_card import render_block

SESSION = "2026-12-23"


def cell(value, **extra):
    return {"value": value, "period_end": "2026-09-30", "provider": "BCTC gốc",
            "source_url": "https://example.test/a.pdf?x=1&y=2", "warnings": [], **extra}


def row(**metrics):
    return {"ticker": "AAA", "price_vnd": 9900.0, "market_cap_vnd": 201851100000.0,
            "row_warnings": [], "metrics": metrics}


def text(html):
    return re.sub(r"<[^>]+>", " ", html)


def test_repeats_the_index_values_with_period_source_and_last_trade():
    html = render_block(row(pe_ttm=cell(8.68, last_trade_session="2026-12-22"), pb=cell(0.329),
                            roe_ttm=cell(0.1798), eps_ttm=cell(5402.9)), SESSION)
    for part in ("8,7", "0,33", "18,0%", "5.403 đ", "Giá 9.900 đồng, giao dịch gần nhất ngày 22/12/2026",
                 "Vốn hóa 202 tỷ đồng", "Số liệu đến 30/09/2026"):
        assert part in text(html)
    assert "https://example.test/a.pdf?x=1&amp;y=2" in html


def test_loss_missing_and_empty_rows():
    loss = text(render_block(row(pe_ttm=cell(None), eps_ttm=cell(-120.0), pb=None), SESSION))
    assert "Đang lỗ" in loss and "Chưa có" in loss
    assert "Đang lỗ" not in text(render_block(row(pe_ttm=None, pb=cell(1.0)), SESSION))
    assert render_block(row(pe_ttm=None, pb=cell(None)), SESSION) == ""


def test_mixed_sources_are_named_per_metric_and_old_numbers_are_flagged():
    html = text(render_block(row(pe_ttm=cell(9.0), pb=cell(1.0, provider="VCI", source_url=None,
                                                         period_end="2026-03-31")), SESSION))
    assert "P/E: số liệu đến 30/09/2026" in html
    assert "P/B: số liệu đến 31/03/2026, theo VCI" in html
    assert "cũ hơn hai quý" in html


def test_quality_reasons_become_plain_notes_and_markup_is_escaped():
    html = render_block(row(pe_ttm=cell(2.0, provider="<b>x</b>", source_url="javascript:alert(1)",
                                        screen_ineligible_reasons=["EARNINGS_QUALITY:REVIEWED_ONE_OFF_ITEMS"])), SESSION)
    assert "khoản một lần lớn" in html
    assert "<b>x" not in html and "javascript:" not in html and "EARNINGS_QUALITY" not in html


def test_negative_equity_hides_the_inverted_return_and_does_not_call_a_profit_a_loss():
    loss = text(render_block(row(pe_ttm=None, pb=None, roe_ttm=cell(0.4), eps_ttm=cell(-1200.0),
                                 bvps=cell(-3000.0)), SESSION))
    assert "Đang lỗ" in loss and "Vốn chủ âm" in loss and "40,0%" not in loss
    profit = text(render_block(row(pe_ttm=None, roe_ttm=cell(-0.25), eps_ttm=cell(500.0), bvps=cell(-2000.0)), SESSION))
    assert "Đang lỗ" not in profit and "-25,0%" not in profit


def test_unusable_numbers_are_skipped_and_an_old_trade_is_flagged():
    odd = row(pb=cell(1.0, last_trade_session="2026-05-04"), eps_ttm=cell(float("nan")))
    odd["price_vnd"] = "9900"
    html = text(render_block(odd, SESSION))
    assert "nan" not in html and "Vốn hóa" not in html and "không có giao dịch từ sau ngày 04/05/2026" in html


def test_annual_ratio_shows_its_year_and_is_flagged_old():
    from stocklookup_core.decision import valuation_card as card

    row = {"metrics": {"pe_ttm": {"value": 5.0, "period_end": "2026-09-30", "provider": "VietstockOwner"},
                       "ev_sales": {"value": 1.5, "period_end": None, "reporting_period": "2024"}}}
    html = card.render_block(row, "2026-12-25")
    assert "EV/Doanh thu: số liệu đến 31/12/2024" in html
    assert "cũ hơn hai quý" in html
    assert card._period_end({"reporting_period": "2026-Q3"}) == "2026-09-30"
    assert card._period_end({"reporting_period": "TTM"}) is None


def test_roe_over_near_zero_equity_is_explained_not_printed():
    from stocklookup_core.decision import valuation_card as card

    html = card.render_block({"metrics": {"roe_ttm": {"value": -50.0, "period_end": "2026-09-30"}}}, "2026-12-25")
    assert "Không có ý nghĩa" in html and "gần bằng 0" in html
    assert "5.000,0%" not in html
    assert "Đang lỗ" in html
