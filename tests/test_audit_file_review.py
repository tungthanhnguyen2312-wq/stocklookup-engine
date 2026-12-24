import json
from pathlib import Path

import pytest

from stocklookup_core.decision import audit_file_review as review
from stocklookup_core.decision import filing_warnings
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.decision.private_owner_surface import _mount_reviewed_one_off_block

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / review.CONFIG


def write(tmp_path, **changes):
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    data["items"] = [dict(data["items"][0], **changes)]
    path = tmp_path / review.CONFIG
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_reviewed_letters_are_shown_until_the_next_audited_report():
    items = review.load(CONFIG)
    assert {"CMM", "HRC", "HKT", "LPT", "TLP"} <= set(review.visible(items, "2026-12-24"))
    assert "TLP" not in review.visible(items, "2026-11-08") and "TLP" in review.visible(items, "2026-11-09")
    assert "TLP" in review.visible(items, "2027-04-30") and not review.visible(items, "2027-05-01")


def test_block_says_what_it_does_not_mean():
    block = review.render_block(review.visible(review.load(CONFIG), "2026-12-24")["HRC"])
    assert "hồ sơ kiểm toán năm 2025 không đạt yêu cầu" in block
    assert "không có nghĩa số liệu chắc chắn sai" in block and "6932/UBCK-GSĐC ngày 24/07/2026" in block
    assert review.render_block(None) == ""


@pytest.mark.parametrize("change", [
    {"ticker": "hrc"}, {"fiscal_year": "2025"}, {"auditor": " "}, {"page": 0}, {"source_url": "http://x"},
    {"source_sha256": "0"}, {"letter_date": "2025-12-31"}, {"published_date": "2026-07-01"}])
def test_bad_items_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        review.load(write(tmp_path, **change))


def test_block_is_mounted_and_listed_as_a_severe_warning(tmp_path):
    (tmp_path / "assets/js").mkdir(parents=True)
    (tmp_path / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8")
    _mount_reviewed_one_off_block(tmp_path, {"session": "2026-12-24", "rows": []}, repo_root=ROOT)
    js = (tmp_path / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    blocks = json.loads(js.split("\n", 1)[0].removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))
    assert blocks["TLP"].index("Chất lượng kiểm toán") < blocks["TLP"].index("Ý kiến kiểm toán")
    rows = filing_warnings.collect(ROOT, "2026-12-24")["TLP"]
    assert any(row["severe"] and "hồ sơ kiểm toán năm 2025" in row["text"] for row in rows)
    assert any("ngoại trừ" in row["text"] for row in rows)
