import json
from pathlib import Path

from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR

from stocklookup_core.decision import peer_card, private_owner_surface


def _index(tmp_path, count):
    rows = []
    items = []
    for i in range(count):
        ticker = f"X{i}"
        cell = dict(value=i + 1, method="P/B", calculation_basis="current_market_cap / reported_equity",
                    statement_scope="company", equity_basis="parent", period_end="2026-09-30",
                    status="RESEARCH_USABLE", screen_eligible=True)
        rows.append(dict(ticker=ticker, entity_class="corporate", industry="A",
                         market_cap_vnd=100 + abs(i - 1), metrics={"pb": cell}))
        items.append(dict(ticker=ticker, group="A < B", basis="DESCRIPTION", evidence="widgets"))
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / peer_card.CONFIG).write_text(json.dumps(
        dict(contract_version="reviewed_peer_groups/v1", items=items)), encoding="utf8")
    return dict(session="2026-12-25", status="AVAILABLE", rows=rows)


def _build(index, path):
    profiles = {row["ticker"]: {"what_it_does": "making widgets"} for row in index["rows"]}
    return peer_card.build(index, index["session"], path, profiles, {})


def test_thresholds_links_and_ties(tmp_path):
    assert not _build(_index(tmp_path, 4), tmp_path)
    block = _build(_index(tmp_path, 5), tmp_path)["X1"]
    assert "mức giữa" not in block
    assert "A &lt; B" in block and "ticker=X1" not in block
    assert block.index("ticker=X0") < block.index("ticker=X2")
    block = _build(_index(tmp_path, 9), tmp_path)["X1"]
    assert "5,50 (tính trên 8 công ty" in block
    assert block.count("view=dossier") == 5


def test_exclusions(tmp_path):
    index = _index(tmp_path, 10)
    rows = index["rows"]
    rows[0]["metrics"]["pb"]["warnings"] = ["HELD"]
    rows[1]["metrics"]["pb"]["period_end"] = "2026-06-30"
    rows[2]["metrics"]["pb"]["equity_basis"] = "total"
    rows[3]["industry"] = None
    rows[4]["review_hold"] = True
    blocks = _build(index, tmp_path)
    assert set(blocks) == {"X5", "X6", "X7", "X8", "X9"}
    assert "mức giữa" not in blocks["X5"]
    assert not _build(index, tmp_path / "missing")


def test_one_off_on_both_sides(tmp_path):
    index = _index(tmp_path, 9)
    for row in index["rows"]:
        cell = row["metrics"]["pb"]
        row["metrics"]["pe_ttm"] = dict(cell, method="P/E", earnings_attribution="parent",
                                      calculation_basis="current_market_cap / retained_TTM_parent_profit")
    index["rows"][0]["earnings_quality"] = {"reviewed_one_off_items": [{}]}
    blocks = _build(index, tmp_path)
    assert "P/E " not in blocks["X0"] and "P/E " not in blocks["X1"]
    assert "P/B " in blocks["X0"]


def test_reviewed_sources():
    root = Path(__file__).resolve().parents[1] / "config"
    def read(name):
        return json.loads((root / name).read_text(encoding="utf8"))["items"]

    items = read(peer_card.CONFIG)
    profiles = {x["ticker"]: x for x in read("reviewed_company_profile_v1.json")}
    revenue = {x["ticker"]: x for x in read("reviewed_revenue_breakdown_v1.json")}
    entities = {x["ticker"]: x["evidence"] if x["basis"] == "ENTITY_CLASS" else "corporate"
                for x in items}
    groups = peer_card.reviewed_groups(items, profiles, revenue, entities)
    assert len(groups) == len(items)
    assert b"\r" not in (root / peer_card.CONFIG).read_bytes()


def test_private_slot():
    order = private_owner_surface._DOSSIER_ORDER
    assert order[order.index("valuation") + 1] == "peers"
    assert "data-peer-card" not in private_owner_surface._dossier_html({"valuation": "value"})


def test_private_mount_only(tmp_path):
    index = _index(tmp_path, 5)
    for row in index["rows"]:
        row["entity_class"] = "bank"
    config = tmp_path / "config" / peer_card.CONFIG
    payload = json.loads(config.read_text(encoding="utf8"))
    for item in payload["items"]:
        item.update(group=peer_card.FINANCE["bank"], evidence="bank", basis="ENTITY_CLASS")
    config.write_text(json.dumps(payload), encoding="utf8")
    public = tmp_path / "public"
    private = tmp_path / "private"
    shell = f"<html><body>{MOUNT_ANCHOR}</div></body></html>"
    for folder in (public, private):
        folder.mkdir()
        (folder / "investment-workspace.html").write_text(shell, encoding="utf8")
    private_owner_surface._mount_reviewed_one_off_block(private, index, repo_root=tmp_path)
    script = (private / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf8")
    blocks = json.loads(script.splitlines()[0].split(" = ", 1)[1].rstrip(";"))
    block = blocks["X1"]
    assert block.index("data-valuation-card") < block.index("data-peer-card")
    assert "table-layout:fixed" in block and "overflow-wrap:anywhere" in block
    assert (public / "investment-workspace.html").read_text(encoding="utf8") == shell
    assert not (public / "assets").exists()


def test_stale_loss_and_negative_equity(tmp_path):
    index = _index(tmp_path, 8)
    rows = index["rows"]
    rows[0]["metrics"]["pb"]["period_end"] = "2025-12-31"
    rows[1]["metrics"]["eps_ttm"] = {"value": -1}
    rows[2]["metrics"]["bvps"] = {"value": -1}
    assert set(_build(index, tmp_path)) == {"X3", "X4", "X5", "X6", "X7"}
