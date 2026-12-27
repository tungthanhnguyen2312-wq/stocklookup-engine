import json
from pathlib import Path

import pytest

from stocklookup_core.decision import reviewed_auditor_conclusion as auditor
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.decision.private_owner_surface import _mount_reviewed_one_off_block

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / auditor.CONFIG
SESSION = "2026-12-23"


def rows():
    return {row["ticker"]: row for row in auditor.load(CONFIG)}


def write_config(root, items, name=auditor.CONFIG):
    path = root / "config" / name
    path.parent.mkdir(exist_ok=True)
    data = json.loads((ROOT / "config" / name).read_text(encoding="utf-8"))
    data["items"] = items
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_reviewed_conclusions():
    items = rows()
    assert {t: (r["conclusion"], r["going_concern_doubt"]) for t, r in items.items()} == {
        "TTF": ("DISCLAIMER", False), "POM": ("QUALIFIED", True), "HBC": ("QUALIFIED", False),
        "LDG": ("EMPHASIS", True), "NVL": ("EMPHASIS", True), "DLG": ("EMPHASIS", False),
        "DRH": ("EMPHASIS", True), "VCG": ("EMPHASIS", False),
        "L35": ("QUALIFIED", False), "BMF": ("QUALIFIED", False), "VCX": ("EMPHASIS", True), "SD6": ("QUALIFIED", True),
        "PXS": ("DISCLAIMER", True), "PVE": ("QUALIFIED", True), "HID": ("QUALIFIED", False), "PVX": ("DISCLAIMER", True),
        "DGC": ("QUALIFIED", False), "KLB": ("QUALIFIED", False), "VJC": ("EMPHASIS", False),
        "PC1": ("EMPHASIS", False), "HDG": ("EMPHASIS", False), "POW": ("EMPHASIS", False),
        "AAT": ("QUALIFIED", False), "VTB": ("QUALIFIED", False), "ABS": ("QUALIFIED", False),
        "APG": ("QUALIFIED", False), "OGC": ("EMPHASIS", False), "GIL": ("QUALIFIED", False), "YBM": ("QUALIFIED", False), "VPG": ("QUALIFIED", False),
        "HNG": ("EMPHASIS", True), "SMC": ("EMPHASIS", True), "VEA": ("QUALIFIED", False), "VGI": ("QUALIFIED", False),
        "OIL": ("QUALIFIED", False), "KSF": ("EMPHASIS", False), "NBB": ("EMPHASIS", False), "PHP": ("EMPHASIS", False),
        "C4G": ("EMPHASIS", False), "LHG": ("EMPHASIS", False), "KHG": ("EMPHASIS", False), "SHN": ("QUALIFIED", False),
        "NRC": ("EMPHASIS", True), "DHB": ("QUALIFIED", False), "EMS": ("QUALIFIED", False), "TLP": ("QUALIFIED", False),
        "MVN": ("QUALIFIED", False), "ACV": ("QUALIFIED", False), "AMS": ("QUALIFIED", False), "PAT": ("QUALIFIED", False),
        "VNE": ("QUALIFIED", True), "LDP": ("QUALIFIED", False), "GMC": ("QUALIFIED", False), "VCA": ("QUALIFIED", True),
        "DTL": ("EMPHASIS", True), "PXL": ("QUALIFIED", False), "CHS": ("QUALIFIED", False), "TAR": ("QUALIFIED", False),
        "HTT": ("DISCLAIMER", True), "HTE": ("QUALIFIED", False),
        "SGP": ("EMPHASIS", False), "VC7": ("EMPHASIS", False), "DRG": ("QUALIFIED", False), "SVG": ("QUALIFIED", False),
        "VST": ("QUALIFIED", True), "LEC": ("QUALIFIED", False), "CVN": ("QUALIFIED", False), "SZG": ("QUALIFIED", False),
        "HJC": ("QUALIFIED", False), "DFF": ("DISCLAIMER", True), "HVA": ("DISCLAIMER", True), "FTM": ("DISCLAIMER", False),
        "DWC": ("QUALIFIED", False), "DID": ("QUALIFIED", False),
        "AGF": ("QUALIFIED", True), "AGM": ("QUALIFIED", True), "BMI": ("QUALIFIED", False), "CMI": ("DISCLAIMER", True),
        "CPI": ("EMPHASIS", True), "DCT": ("DISCLAIMER", True), "DTA": ("QUALIFIED", False), "FIR": ("EMPHASIS", True),
        "GKM": ("QUALIFIED", False), "HAF": ("QUALIFIED", False), "HBS": ("QUALIFIED", False), "HEV": ("QUALIFIED", False),
        "HSL": ("EMPHASIS", False), "JOS": ("EMPHASIS", True), "LO5": ("QUALIFIED", True), "MCG": ("QUALIFIED", True),
        "MED": ("QUALIFIED", False), "MIE": ("QUALIFIED", False), "NBP": ("QUALIFIED", False), "PGN": ("QUALIFIED", False),
        "PRT": ("QUALIFIED", False), "PTL": ("QUALIFIED", False), "PVY": ("DISCLAIMER", True), "QNC": ("EMPHASIS", True),
        "SD3": ("EMPHASIS", True), "SD4": ("QUALIFIED", True), "TIX": ("QUALIFIED", False), "TTC": ("EMPHASIS", True),
        "TTE": ("EMPHASIS", True), "VMD": ("QUALIFIED", False), "CET": ("QUALIFIED", True),
        "BCA": ("EMPHASIS", True), "BDT": ("EMPHASIS", True), "CFV": ("QUALIFIED", False), "DQC": ("QUALIFIED", False),
        "DTI": ("EMPHASIS", True), "HAN": ("QUALIFIED", False), "HHG": ("EMPHASIS", True), "HKB": ("DISCLAIMER", True),
        "HTM": ("QUALIFIED", False), "HVX": ("EMPHASIS", True), "HWS": ("QUALIFIED", False), "ITS": ("QUALIFIED", False),
        "KSQ": ("DISCLAIMER", True), "KTL": ("QUALIFIED", False), "LCM": ("DISCLAIMER", True), "LIC": ("QUALIFIED", True),
        "MPT": ("DISCLAIMER", True), "MTA": ("EMPHASIS", True), "NQN": ("QUALIFIED", False), "PEG": ("QUALIFIED", False),
        "PFL": ("QUALIFIED", False), "PHH": ("DISCLAIMER", False), "PIV": ("EMPHASIS", True), "POV": ("QUALIFIED", False),
        "PTV": ("QUALIFIED", False), "PXI": ("DISCLAIMER", True), "PXT": ("DISCLAIMER", True), "QCG": ("EMPHASIS", True),
        "S72": ("EMPHASIS", True), "SCJ": ("EMPHASIS", True), "SD2": ("QUALIFIED", False), "SDA": ("QUALIFIED", False),
        "SJF": ("DISCLAIMER", True), "SJG": ("QUALIFIED", True), "SP2": ("EMPHASIS", True), "TCK": ("QUALIFIED", True),
        "TDS": ("EMPHASIS", True), "TGG": ("QUALIFIED", False), "TIS": ("QUALIFIED", True), "TL4": ("QUALIFIED", False),
        "TMG": ("QUALIFIED", False), "TNS": ("QUALIFIED", True), "TNW": ("QUALIFIED", True), "TVN": ("QUALIFIED", False),
        "UDC": ("QUALIFIED", True), "VGV": ("QUALIFIED", False), "VHD": ("QUALIFIED", False), "VHG": ("QUALIFIED", True),
        "VIN": ("QUALIFIED", False), "VIW": ("QUALIFIED", False), "VVN": ("QUALIFIED", False), "BOT": ("DISCLAIMER", True),
        "TCD": ("DISCLAIMER", True)}


def test_gates():
    items = list(rows().values())
    assert auditor.summary(items, "TTF", "2026-10-14") is None
    assert auditor.summary(items, "TTF", "2026-10-15")["ticker"] == "TTF"
    assert auditor.summary(items, "VCB", SESSION) is None
    single = dict(rows()["TTF"], review="SINGLE_READING")
    assert auditor.summary([single], "TTF", SESSION) is None
    older = dict(rows()["TTF"], period_end="2025-12-31")
    assert auditor.summary([older, rows()["TTF"]], "TTF", SESSION)["period_end"] == "2026-06-30"


def test_render_states_conclusion_and_escapes():
    html = auditor.render_block(rows()["TTF"])
    assert "Kiểm toán từ chối đưa ra kết luận.</strong>" in html
    assert "hoạt động liên tục" not in html
    assert "ký ngày 15/10/2026" in html and "trang 6" in html
    assert "nghi ngờ đáng kể về khả năng hoạt động liên tục" in auditor.render_block(rows()["NVL"])
    unsafe = auditor.render_block(dict(rows()["TTF"], points=["<script>x</script>"]))
    assert "<script>" not in unsafe
    assert auditor.render_block(None) == ""


@pytest.mark.parametrize("change", [
    {"conclusion": "CLEAN"}, {"points": []}, {"points": [" "]}, {"page": 0}, {"page": True},
    {"going_concern_doubt": 1}, {"source_url": "http://example.com/a.pdf"}, {"source_sha256": "A" * 64},
    {"signed_date": "2026-06-29"}, {"available_from": "2026-10-14"}, {"review": "GUESS"}, {"extra": 1},
])
def test_invalid_items_are_rejected(tmp_path, change):
    with pytest.raises(ValueError):
        auditor.load(write_config(tmp_path, [dict(rows()["TTF"], **change)]))


def test_duplicate_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        auditor.load(write_config(tmp_path, [rows()["TTF"]] * 2))


def test_mount_puts_auditor_first_and_fails_safe(tmp_path):
    from stocklookup_core.decision import reviewed_company_debt as debt

    local = tmp_path / "local"
    (local / "assets/js").mkdir(parents=True)
    (local / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8")
    write_config(tmp_path, debt.load(ROOT / "config" / debt.CONFIG), debt.CONFIG)

    def mounted():
        _mount_reviewed_one_off_block(local, {"session": SESSION, "rows": []}, repo_root=tmp_path)
        js = (local / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
        return json.loads(js.split("\n", 1)[0].removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))

    before = mounted()
    path = write_config(tmp_path, list(rows().values()))
    after = mounted()
    assert after["NVL"].index("Ý kiến kiểm toán") < after["NVL"].index("Nợ vay và tiền mặt")
    assert after["NVL"].endswith(before["NVL"])
    assert set(after) == set(before) | set(rows())
    path.write_text("{broken", encoding="utf-8")
    assert mounted() == before


def margin():
    return auditor.load_margin_list(ROOT / "config" / auditor.MARGIN_CONFIG)


def test_margin_list_render_and_date_gate():
    data = margin()
    assert len(data["reasons"]) == 64 and not {"AAN", "ITD"} & set(data["reasons"]) and data["reasons"]["KLB"] == "AUDIT"
    hnx = auditor.load_margin_list(ROOT / "config" / auditor.HNX_MARGIN_CONFIG)
    assert len(hnx["reasons"]) == 65 and not {"VC2", "PGN"} & set(hnx["reasons"])
    assert not set(data["reasons"]) & set(hnx["reasons"])
    assert set(data["reasons"].values()) | set(hnx["reasons"].values()) == set(auditor.MARGIN_REASONS)
    assert hnx["reasons"]["CET"] == hnx["reasons"]["VE3"] == "RESTRICTED" and hnx["reasons"]["SHN"] == "AUDIT"
    html = auditor.render_margin_block(hnx, "AME", SESSION)
    assert "danh sách HNX công bố ngày 08/10/2026" in html and "1278/QĐ-SGDHN" in html
    assert "Thông báo Danh sách" not in html
    assert auditor.render_margin_block(hnx, "ECI", "2026-10-07") == ""
    html = auditor.render_margin_block(data, "DGC", SESSION)
    assert "01/12/2026" in html and "không còn bị hạn chế giao dịch" in html and "2300/TB-SGDHCM" in html
    assert "không còn" not in auditor.render_margin_block(data, "DGC", "2026-12-01")
    assert "có thể đã thay đổi" in auditor.render_margin_block(data, "STK", SESSION)
    assert "đình chỉ giao dịch" in auditor.render_margin_block(data, "DRH", SESSION)
    assert auditor.render_margin_block(data, "DGC", "2026-11-29") == ""
    assert auditor.render_margin_block(data, "VCB", SESSION) == ""


@pytest.mark.parametrize("change", [{"reasons": {"DGC": "OTHER"}}, {"reasons": {"<b>": "LOSS"}},
                                    {"as_of": "2/10/2026"}, {"source_url": "http://a.vn"}, {"extra": 1},
                                    {"status_notes": {"VCB": {}}}, {"status_notes": {"DGC": {"text": "x"}}}])
def test_invalid_margin_list(tmp_path, change):
    path = tmp_path / "list.json"
    path.write_text(json.dumps(dict(margin(), **change)), encoding="utf-8")
    with pytest.raises(ValueError):
        auditor.load_margin_list(path)


def test_margin_block_sits_under_auditor(tmp_path):
    local = tmp_path / "local"
    (local / "assets/js").mkdir(parents=True)
    (local / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8")
    _mount_reviewed_one_off_block(local, {"session": SESSION, "rows": []}, repo_root=ROOT)
    js = (local / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    blocks = json.loads(js.split("\n", 1)[0].removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))
    assert blocks["LDG"].index("Ý kiến kiểm toán") < blocks["LDG"].index("Không được giao dịch ký quỹ")
    assert "Không được giao dịch ký quỹ" in blocks["STK"]
