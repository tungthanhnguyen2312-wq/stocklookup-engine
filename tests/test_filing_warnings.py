import json
import shutil
from pathlib import Path

from stocklookup_core.decision import filing_warnings as fw

ROOT = Path(__file__).resolve().parents[1]
SESSION = "2026-12-23"


def texts(found, ticker):
    return " | ".join(row["text"] for row in found.get(ticker, ()))


def test_collects_the_reviewed_warnings():
    found = fw.collect(ROOT, SESSION)
    assert found["DGC"][0]["severe"] and "ngoại trừ" in texts(found, "DGC") and "không còn bị hạn chế" in texts(found, "DGC")
    assert "20,37 tỷ đồng" in texts(found, "TTF") and "ngoại trừ" in texts(found, "APG")
    assert "đình chỉ" in texts(found, "DRH")
    assert "nợ gốc đã đáo hạn" in texts(found, "LDG") and "dưới 1%" in texts(found, "LDG")
    assert [row["severe"] for row in found["VJC"]] == [False]
    assert "AAN" not in found  # listing age only
    assert "ký quỹ" not in texts(found, "DTA")  # waiting period is not a warning; its audit opinion is
    assert "VCB" not in found
    assert found["ECI"][0]["severe"] and texts(found, "ECI").startswith("HNX không cho")
    assert "chưa tính" in texts(found, "SMC") and "đầu tư ngắn hạn" in texts(found, "SMC")


def test_negative_equity_is_severe_and_waits_for_the_report():
    found = fw.collect(ROOT, SESSION)
    assert any(row["severe"] and "Vốn chủ sở hữu âm 3,3 nghìn tỷ đồng" in row["text"] for row in found["VVN"])
    assert "Vốn chủ sở hữu âm" not in texts(fw.collect(ROOT, "2026-11-03"), "VVN")
    assert "Vốn chủ sở hữu âm" not in texts(found, "VCB")


def test_dates_gate_every_source():
    assert fw.collect(ROOT, "2021-06-30") == {}
    assert all("hủy giao dịch" in texts(found, t) or "VSDC hủy đăng ký" in texts(found, t) for found in [fw.collect(ROOT, "2025-06-30")] for t in found)
    early = fw.collect(ROOT, "2026-11-29")
    assert "HOSE" not in texts(early, "HVN") and "HOSE" in texts(fw.collect(ROOT, "2026-12-01"), "HVN")


def test_a_broken_config_only_removes_its_own_warnings(tmp_path):
    (tmp_path / "config").mkdir()
    for name in (fw.auditor.CONFIG, fw.auditor.MARGIN_CONFIG, fw.debt.CONFIG):
        shutil.copy(ROOT / "config" / name, tmp_path / "config" / name)
    (tmp_path / "config" / fw.debt.CONFIG).write_text("{", encoding="utf8")
    found = fw.collect(tmp_path, SESSION)
    assert "ngoại trừ" in texts(found, "DGC") and "đáo hạn" not in texts(found, "LDG")
    assert fw.collect(tmp_path / "none", SESSION) == {} and fw.render_table({}) == ""


def test_holdings_and_page_output():
    found = {"AAA": [{"severe": True, "text": "x <b>"}], "BBB": [{"severe": False, "text": "y"}]}
    assert [a["ticker"] for a in fw.holdings_alerts(found, ["BBB", "CCC"])] == ["BBB"]
    html = fw.render_table(found)
    assert "x &lt;b&gt;" in html and "2 mã" in html and "(1 mã" in html
    marks = fw.script(found).split("const filingWarningMarks = ")[1].split(";\n")[0]
    assert json.loads(marks)["AAA"] == {"severe": True, "text": "x <b>"}
