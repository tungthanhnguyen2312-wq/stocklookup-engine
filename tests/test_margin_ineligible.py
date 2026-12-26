import json
from pathlib import Path

import pytest

from stocklookup_core.decision import margin_ineligible as margin

CONFIG = Path(__file__).resolve().parents[1] / "config" / margin.CONFIG


def test_committed_list_is_shown_with_its_date_and_expires():
    data = margin.load(CONFIG)
    shown = margin.blocks(data, "2026-12-25")
    assert set(shown) == set(data["items"]) and len(shown) == 65
    assert "Không được mua ký quỹ" in shown["AMV"] and "08/10/2026" in shown["AMV"]
    assert "PGN" not in shown and "VC2" not in shown  # their warnings were lifted after the list
    assert margin.blocks(data, "2026-10-07") == {} == margin.blocks(data, "2027-01-11")


def test_reason_is_escaped():
    data = {**margin.load(CONFIG), "items": {"AAA": "<b>x</b>."}}
    assert "&lt;b&gt;x&lt;/b&gt;." in margin.blocks(data, "2026-12-25")["AAA"]


@pytest.mark.parametrize("change", [{"items": {}}, {"items": {"AAA": " "}}, {"items": {"aa": "x"}},
                                    {"source_url": "http://a"}, {"show_until": "2026-10-08"}])
def test_invalid_lists_are_refused(tmp_path, change):
    path = tmp_path / "x.json"
    path.write_text(json.dumps({**margin.load(CONFIG), **change}), encoding="utf-8")
    with pytest.raises(ValueError):
        margin.load(path)
