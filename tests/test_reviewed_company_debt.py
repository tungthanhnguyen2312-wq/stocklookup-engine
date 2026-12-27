import json
from pathlib import Path

import pytest

from stocklookup_core.decision import reviewed_bank_asset_quality as bank
from stocklookup_core.decision import reviewed_company_debt as debt
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.decision.private_owner_surface import _mount_reviewed_one_off_block

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / debt.CONFIG
SESSION = "2026-12-23"


def rows():
    return {row["ticker"]: row for row in debt.load(CONFIG)}


def reviewed(ticker="NVL", **changes):
    return dict(rows()[ticker], review="TWO_INDEPENDENT_READINGS", **changes)


def write_config(root, items):
    path = root / "config" / debt.CONFIG
    path.parent.mkdir(exist_ok=True)
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    data["items"] = items
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("ticker,factor,short,long,cash,htm,cfo,pbt", [
    ("NVL", 1, "29,749,596,297,894", "42,663,232,815,899", "3,751,982,824,164",
     "19,499,849,853,453", "(5,363,848,694,847)", "4,172,744,471,209"),
    ("VIC", 1_000_000, "136,404,514", "253,495,407", "52,603,199", "53,124,911",
     "156,529,357", "64,336,110"),
    ("HAG", 1_000, "5,472,771,838", "3,250,744,432", "87,347,935", "1,572,204,116",
     "353,408,155", "2,777,653,268"),
])
def test_unit_conversion(ticker, factor, short, long, cash, htm, cfo, pbt):
    row = rows()[ticker]
    for key, literal in zip((*debt.STOCKS, "operating_cash_flow_9m_vnd", "pbt_9m_vnd"),
                            (short, long, cash, htm, cfo, pbt)):
        assert row[key] == int(literal.replace(",", "").replace("(", "-").replace(")", "")) * factor
    assert rows()["VIC"]["bonds_due_12m_vnd"] == (17_236_821 + 28_766_704) * 1_000_000


def test_gates_and_null_zero():
    items = rows()
    assert len(items) == 960
    assert all(row["review"] == "TWO_INDEPENDENT_READINGS" for row in items.values())
    assert all(debt.summary([dict(row, review="SINGLE_READING")], ticker, SESSION) is None for ticker, row in items.items())
    assert items["NVL"]["bonds_due_12m_vnd"] is None
    assert items["HAG"]["bonds_due_12m_vnd"] == 0
    assert items["POW"]["bonds_due_12m_vnd"] == 0
    assert items["PDR"]["operating_cash_flow_9m_vnd"] is None
    row = reviewed()
    assert debt.summary([row], "NVL", "2026-10-29") is None
    assert debt.summary([row], "OTHER", SESSION) is None
    result = debt.summary([row], "NVL", row["published_date"])
    total = row["short_term_debt_vnd"] + row["long_term_debt_vnd"]
    assert result["total_debt_vnd"] == total
    assert result["short_share"] == pytest.approx(row["short_term_debt_vnd"] / total)
    assert result["cash_cover"] == pytest.approx(row["cash_vnd"] / row["short_term_debt_vnd"])


def test_render_warning_and_cash_flow():
    row = reviewed()
    assert (row["overdue_principal_vnd"], row["overdue_extended_vnd"], row["overdue_page"]) == (
        14_975_000_000_000, 2_884_000_000_000, 73)
    html = debt.render_block(debt.summary([row], "NVL", SESSION))
    assert "Nợ vay 72,4 nghìn tỷ đồng, trong đó 41%" in html
    assert "bằng 13% nợ ngắn hạn" in html
    assert "15,0 nghìn tỷ đồng nợ gốc đã đáo hạn" in html
    assert "gia hạn 2,9 nghìn tỷ đồng (trang 73)" in html
    assert html.index("đã đáo hạn") < html.index("<table")
    assert "-5,4 nghìn tỷ đồng" in html
    assert "Trái phiếu đến hạn" not in html
    row["overdue_extended_vnd"] = None
    assert "gia hạn" not in debt.render_block(debt.summary([row], "NVL", SESSION))
    for ticker in ("POW", "PDR"):
        html = debt.render_block(debt.summary([reviewed(ticker)], ticker, SESSION))
        assert "đã quá hạn" not in html
        if ticker == "POW":
            assert "Trái phiếu đến hạn trong 12 tháng" in html and "0 tỷ đồng" in html
        else:
            assert "Báo cáo không in số 9 tháng" in html


def test_period_label_follows_the_fiscal_year():
    html = debt.render_block(debt.summary([reviewed("CMG")], "CMG", SESSION))
    assert "Lợi nhuận trước thuế 6 tháng từ đầu năm tài chính" in html and "9 tháng" not in html
    assert "từ đầu năm tài chính" not in debt.render_block(debt.summary([reviewed("VPI")], "VPI", SESSION))
    assert "987 tỷ đồng trái phiếu chuyển đổi" in debt.render_block(debt.summary([reviewed("SBT")], "SBT", SESSION))


@pytest.mark.parametrize("months", [0, 4, "6", True, None])
def test_flow_months_fails_closed(tmp_path, months):
    path = tmp_path / "debt.json"
    path.write_text(json.dumps({"contract_version": "reviewed_company_debt/v1", "policy": "p",
                                "items": [reviewed(flow_months=months)]}), encoding="utf-8")
    with pytest.raises(ValueError):
        debt.load(path)


def test_zero_debt_and_escaping():
    row = reviewed(short_term_debt_vnd=0, long_term_debt_vnd=0, pbt_9m_vnd=-1_000_000_000)
    result = debt.summary([row], "NVL", SESSION)
    assert result["short_share"] is None and result["cash_cover"] is None
    result.update(source_url="https://example.com/?a=1&b=2", overdue_page="<script>")
    html = debt.render_block(result)
    assert "a=1&amp;b=2" in html and "&lt;script&gt;" in html
    assert "<script>" not in html and "-1,0 tỷ đồng" in html
    assert "None%" not in html
    result["source_url"] = "javascript:alert(1)"
    assert "href=" not in debt.render_block(result)


@pytest.mark.parametrize("key,value", [
    ("extra", 1), ("cash_vnd", True), ("short_term_debt_vnd", -1), ("long_term_debt_vnd", None),
    ("bonds_due_12m_vnd", -1), ("operating_cash_flow_9m_vnd", "0"), ("pbt_9m_vnd", None),
    ("overdue_page", 0), ("overdue_extended_vnd", -1), ("source_url", "http://example.com"),
    ("source_sha256", "x" * 64), ("pages", ""), ("as_of_date", "2026-9-30"),
    ("published_date", "2026-02-30"), ("review", "OTHER"), ("ticker", "nvl"),
])
def test_bad_input(tmp_path, key, value):
    with pytest.raises(ValueError):
        debt.load(write_config(tmp_path, [dict(reviewed(), **{key: value})]))


def test_duplicates_and_missing_key(tmp_path):
    row = reviewed()
    with pytest.raises(ValueError):
        debt.load(write_config(tmp_path, [row, row]))
    path = write_config(tmp_path, [row])
    path.write_text(path.read_text(encoding="utf-8").replace('"pages":', '"pages": "1", "pages":'),
                    encoding="utf-8")
    with pytest.raises(ValueError):
        debt.load(path)
    del row["pages"]
    with pytest.raises(ValueError):
        debt.load(write_config(tmp_path, [row]))


def test_mount_isolation(tmp_path):
    local = tmp_path / "local"
    (local / "assets/js").mkdir(parents=True)
    (local / "investment-workspace.html").write_text(f'<html><body>{MOUNT_ANCHOR}</div></body></html>',
                                                     encoding="utf-8")
    bank_path = tmp_path / "config" / bank.CONFIG
    bank_path.parent.mkdir()
    data = json.loads((ROOT / "config" / bank.CONFIG).read_text(encoding="utf-8"))
    data["items"] = [dict(row, review="TWO_INDEPENDENT_READINGS") for row in data["items"]]
    bank_path.write_text(json.dumps(data), encoding="utf-8")

    def mounted():
        _mount_reviewed_one_off_block(local, {"session": SESSION, "rows": []}, repo_root=tmp_path)
        js = (local / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
        return json.loads(js.split("\n", 1)[0].removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))

    before = mounted()
    assert before and "Chất lượng nợ vay" in before["VCB"]
    path = write_config(tmp_path, [dict(row, review="SINGLE_READING") for row in rows().values()])
    assert mounted() == before
    path.write_text("{broken", encoding="utf-8")
    assert mounted() == before
    write_config(tmp_path, [reviewed()])
    after = mounted()
    assert "Nợ vay và tiền mặt" in after.pop("NVL")
    assert after == before
    path.unlink()
    assert mounted() == before


def test_second_batch_notes_and_overdue():
    items = rows()
    assert "TCH" not in items  # no comparable or second reading
    html = debt.render_block(debt.summary([items["LDG"]], "LDG", SESSION))
    assert "734 tỷ đồng nợ gốc đã đáo hạn" in html and "Lãi vay quá hạn chưa trả 116 tỷ đồng" in html
    assert "1.471 tỷ đồng" in debt.render_block(debt.summary([items["QCG"]], "QCG", SESSION))
    assert "Tiền mặt 0,4 tỷ đồng, dưới 1% nợ ngắn hạn" in html
    assert "3.235 tỷ đồng trái phiếu chuyển đổi" in debt.render_block(debt.summary([items["CII"]], "CII", SESSION))
    unsafe = debt.render_block(debt.summary([reviewed("QCG", notes=["<script>"])], "QCG", SESSION))
    assert "<script>" not in unsafe


@pytest.mark.parametrize("notes", [[], [""], "text", [1], None])
def test_invalid_notes(tmp_path, notes):
    with pytest.raises(ValueError):
        debt.load(write_config(tmp_path, [reviewed("QCG", notes=notes)]))


def test_third_batch_settled_values():
    items = rows()
    assert items["HSG"]["flow_months"] == 12  # fiscal year ends in September: labelled as twelve months
    assert items["PVS"]["operating_cash_flow_9m_vnd"] == 1_119_164_236_032
    assert items["ANV"]["operating_cash_flow_9m_vnd"] is None
    assert items["VJC"]["short_term_debt_vnd"] == 27_948_633_560_866 + 324_383_091_736
    assert "08/10/2027" in debt.render_block(debt.summary([items["SMC"]], "SMC", SESSION))
    for ticker, item in items.items():
        assert debt.render_block(debt.summary([item], ticker, "2026-12-25"))


def test_attach_gives_the_index_net_debt_and_cash_flow():
    base = {"entity_class": "corporate", "market_cap_vnd": 3000, "metrics": {"pb": {"value": 1.5, "period_end": "2026-09-30"}}}
    item = {**reviewed("AAA"), "short_term_debt_vnd": 700, "long_term_debt_vnd": 100, "cash_vnd": 200,
            "short_term_htm_vnd": 1000, "operating_cash_flow_9m_vnd": None, "pbt_9m_vnd": 50}
    payload = {"session": SESSION, "rows": [
        {"ticker": "AAA", **base}, {"ticker": "BBB", **base}, {"ticker": "AAA", **base, "entity_class": "bank"},
        {"ticker": "AAA", **base, "metrics": {"pb": {"value": 1.5, "period_end": "2026-06-30"}}},
        {"ticker": "AAA", **base, "metrics": {}}]}
    assert debt.attach(payload, [item]) == {"companies": 3}
    first, other, bank, older, none = payload["rows"]
    assert first["reviewed_debt"] == {"as_of": "2026-09-30", "flow_months": 9, "total_debt_vnd": 800, "cash_vnd": 1200,
                                      "net_debt_to_equity": -0.2, "operating_cash_flow_vnd": None, "pbt_vnd": 50}
    assert "reviewed_debt" not in other and "reviewed_debt" not in bank
    assert older["reviewed_debt"]["net_debt_to_equity"] is None and none["reviewed_debt"]["net_debt_to_equity"] is None


@pytest.mark.parametrize("changes,shown", [
    ({}, True),
    ({"operating_cash_flow_9m_vnd": 1}, False),
    ({"operating_cash_flow_9m_vnd": None}, False),
    ({"pbt_9m_vnd": -1}, False),
    ({"pbt_9m_vnd": None}, False),
    ({"cash_vnd": 10**15}, False),
])
def test_profit_without_cash_is_said_only_with_net_debt(changes, shown):
    html = debt.render_block(debt.summary([reviewed(**changes)], "NVL", SESSION))
    assert ("9 tháng đầu năm có lãi trước thuế 4,2 nghìn tỷ đồng nhưng dòng tiền kinh doanh âm 5,4 nghìn tỷ đồng" in html) is shown


@pytest.mark.parametrize("bonds,shown", [(None, False), (0, False), (10**13, False), (10**14, True)])
def test_bonds_due_above_cash_are_said(bonds, shown):
    html = debt.render_block(debt.summary([reviewed(bonds_due_12m_vnd=bonds)], "NVL", SESSION))
    assert ("Trái phiếu đến hạn trong 12 tháng (100,0 nghìn tỷ đồng) lớn hơn" in html) is shown


def test_rounding_never_says_all_of_it_or_nothing():
    assert debt._share(0.9983) == "hơn 99%" and debt._share(1) == "100%" and debt._share(0.985) in ("98%", "99%")
    assert debt._amount(41_000_000) == "0,04 tỷ đồng" and debt._amount(0) == "0 tỷ đồng"
    assert debt._amount(141_000_000) == "0,1 tỷ đồng"
