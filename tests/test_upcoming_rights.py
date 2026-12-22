import json
from pathlib import Path

import pytest

from stocklookup_core.decision import upcoming_rights as rights

ROOT = Path(__file__).resolve().parents[1]
SESSION = "2026-12-22"


def loaded():
    return rights.load(ROOT / "config" / rights.CONFIG)


def rows(session=SESSION):
    items, closed = loaded()
    return rights.upcoming(items, session, closed)


def state(session, ticker, kind="CASH_DIVIDEND"):
    return [(flag, str(day)) for flag, day, item in rows(session) if (item["ticker"], item["kind"]) == (ticker, kind)]


def test_an_event_moves_from_open_to_paid():
    assert state("2026-12-22", "NTP") == [(True, "2026-12-29")]
    assert state("2026-12-25", "NTP") == [(True, "2026-12-29")]  # 28/12 is the last session with the right
    assert state("2026-12-28", "NTP") == [(False, "2027-01-26")]
    assert state("2027-01-26", "NTP") == []
    assert state("2026-12-10", "NTP") == []  # before the notice


def test_missing_ex_date_uses_the_session_before_the_record_date_and_skips_the_holiday():
    # PPH record date Monday 04/01/2027; 01/01 is closed, so the right goes with purchases up to 30/12.
    assert state("2026-12-29", "PPH") == [(True, "2027-01-04")]
    assert state("2026-12-30", "PPH") == [(False, "2027-01-11")]


def test_text_keeps_printed_terms():
    text = {item["ticker"] + item["kind"]: rights.describe(item) for item in loaded()[0]}
    assert "100 cổ phiếu được mua 90,8657, giá 10.000 đồng" in text["VFSRIGHTS_ISSUE"]
    assert "10.000 cổ phiếu được mua 35, giá 67.000 đồng" in text["VUGRIGHTS_ISSUE"]
    assert "1.713,43 đồng" in text["KSVCASH_DIVIDEND"]
    assert text["NVLRIGHTS_ISSUE"].startswith("Quyền mua cổ phiếu mới. Hạn đăng ký và nộp tiền 28/12/2026")
    assert text["VSCRIGHTS_ISSUE"].startswith("Quyền mua cổ phiếu mới, giá 10.000 đồng")  # no ratio printed
    assert "2 cổ phiếu được mua 1,7857" in text["DSHRIGHTS_ISSUE"]
    assert "nhận thêm 14" in text["BCMSTOCK_DIVIDEND"] and "chốt danh sách 31/12/2026" in text["BCMSTOCK_DIVIDEND"]


def test_render_and_empty_state():
    current = rows()
    html = rights.render_table(current)
    assert "Còn kịp mua để nhận quyền" in html and "sắp hết hạn nộp tiền" in html
    assert f"{len(current)} đợt" in html
    assert rights.render_block(current, "DHC").count("<li>") == 2
    assert rights.render_block(current, "VCB") == "" and rights.render_table([]) == ""
    assert json.loads(rights.script([]).split(" = ", 1)[1].split(";\n", 1)[0]) == ""


@pytest.mark.parametrize("change", [
    {"ticker": "<b>"}, {"kind": "OTHER"}, {"cash_vnd": None}, {"cash_vnd": True}, {"payment_date": None},
    {"record_date": None}, {"record_date": "30/12/2026"}, {"ex_date": "2026-12-30"}, {"ratio": "a:b"},
    {"source_url": "http://a.vn"}, {"source_sha256": "x"}, {"subscription_to": "2027-01-05"}, {"extra": 1}])
def test_invalid_item_is_rejected(tmp_path, change):
    data = json.loads((ROOT / "config" / rights.CONFIG).read_text(encoding="utf8"))
    data["items"] = [dict(next(i for i in data["items"] if i["ticker"] == "NTP"), **change)]
    path = tmp_path / "rights.json"
    path.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        rights.load(path)
