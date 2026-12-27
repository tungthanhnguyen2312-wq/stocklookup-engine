import json
import shutil
import subprocess

import pytest
from pathlib import Path

from _reviewed_blocks import reviewed_blocks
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


def test_growth_display_only(tmp_path, monkeypatch):
    index = _index(tmp_path, 9)
    history = {}
    for row in index["rows"]:
        history[row["ticker"]] = {"years": [
            dict(fiscal_year=year, period_end=f"{year}-12-31", scope="CONSOLIDATED",
                 restated=False, revenue_vnd=100, parent_profit_vnd=10**10)
            for year in range(2022, 2026)
        ]}
    monkeypatch.setattr(peer_card, "load_for_session", lambda root, session: history)
    years = history["X0"]["years"]
    years[-1].update(revenue_vnd=800, parent_profit_vnd=1250000000)
    comparisons = {}
    profiles = {ticker: {"what_it_does": "widgets"} for ticker in history}
    block = peer_card.build(index, index["session"], tmp_path, profiles, {}, comparisons)["X0"]
    assert "Doanh thu thay đổi bình quân 100,0%" in block
    assert "Lợi nhuận thuộc cổ đông công ty mẹ thay đổi bình quân -50,0%" in block
    assert block.count("0,0% (tính trên 8 công ty khác)") == 2
    assert comparisons["X0"][1] == {"pb": 5.5}
    for profit in (0, -1, 10**10 - 1):
        years[0]["parent_profit_vnd"] = profit
        assert "Lợi nhuận" not in _build(index, tmp_path)["X1"]
    years[1]["restated"] = True
    assert "Doanh thu" not in _build(index, tmp_path)["X1"]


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
    assert order[order.index("valuation") + 1:order.index("peers") + 1] == ("policy", "peers")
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
    _policy(tmp_path, peer_card.FINANCE["bank"])
    public = tmp_path / "public"
    private = tmp_path / "private"
    shell = f"<html><body>{MOUNT_ANCHOR}</div></body></html>"
    for folder in (public, private):
        folder.mkdir()
        (folder / "investment-workspace.html").write_text(shell, encoding="utf8")
    private_owner_surface._mount_reviewed_one_off_block(private, index, repo_root=tmp_path)
    blocks = reviewed_blocks(private)
    block = blocks["X1"]
    assert block.index("data-valuation-card") < block.index("data-policy-card") < block.index("data-peer-card")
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

def test_private_parts_refresh(tmp_path):
    index = _index(tmp_path, 5)
    page = tmp_path / "investment-workspace.html"
    page.write_text(f"<body>{MOUNT_ANCHOR}</div></body>", encoding="utf8")
    private_owner_surface._mount_reviewed_one_off_block(tmp_path, index, repo_root=tmp_path)
    directory = tmp_path / "assets/js"
    loader = directory / "private-reviewed-one-off.js"
    old = set(directory.glob("private-reviewed-block-*.js"))
    assert old and "data-peer-card" not in loader.read_text(encoding="utf8")
    private_owner_surface._mount_reviewed_one_off_block(tmp_path, {"rows": []}, repo_root=tmp_path)
    assert not any(path.exists() for path in old)
    assert page.read_text(encoding="utf8").count(loader.name) == 1


def test_private_loader_switch_and_failure(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node required")
    index = _index(tmp_path, 5)
    page = tmp_path / "investment-workspace.html"
    page.write_text(f"<body>{MOUNT_ANCHOR}</div></body>", encoding="utf8")
    private_owner_surface._mount_reviewed_one_off_block(tmp_path, index, repo_root=tmp_path)
    loader = tmp_path / "assets/js/private-reviewed-one-off.js"
    code = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const target = {dataset: {}}, tags = [];
global.location = {search: "?ticker=X1", href: "file:///workspace.html"};
const link = {href: "?ticker=X1"};
let holder, render, drawer;
const body = {querySelector: q => q === ".ws-drawer-overview" ? {
  after: el => { holder = el; el.isConnected = true; }
} : holder};
global.document = {
  getElementById: id => ({"private-reviewed-one-off": target, "wb-dossier": {querySelector:()=>null},
    "decision-drawer": {}, "decision-drawer-body": body, "drawer-dossier-link": link})[id],
  head: {appendChild: tag => tags.push(tag)},
  createElement: () => ({dataset:{}, style:{}, remove(){this.isConnected=false}, querySelector:()=>null})
};
global.MutationObserver = class {
  constructor(fn){ this.fn = fn }
  observe(_, options){ if(options.attributeFilter[0] === "href") drawer = this.fn; else render = this.fn }
};
const js = fs.readFileSync(process.argv[1], "utf8");
eval(js.slice(0, js.indexOf("})();") + 5));
function select(ticker){
  location.search = link.href = "?ticker=" + ticker;
  render(); drawer();
}
function load(tag){
  document.currentScript = tag;
  eval(fs.readFileSync(tag.src, "utf8"));
  tag.onload();
}
(async () => {
  assert.equal(tags.length, 1);
  select("X2");
  load(tags[1]); load(tags[0]);
  await Promise.resolve();
  assert.equal(target.innerHTML, tags[1].reviewedHtml);
  assert.equal(holder.innerHTML, target.innerHTML);
  select("NONE");
  assert.equal(target.innerHTML, "");
  assert.equal(tags.length, 2);
  select("X3");
  tags[2].onerror();
  await Promise.resolve();
  assert.equal(target.innerHTML, "Không tải được thông tin công ty. Hãy tải lại trang.");
  assert.equal(holder.innerHTML, target.innerHTML);
})();
"""
    subprocess.run([node, "-e", code, str(loader)], cwd=tmp_path, check=True)

def _policy(root, group):
    path = root / "config" / peer_card.POLICY_CONFIG
    item = dict(groups=[group], text="A < B", effective_date="2027-01-01", checked_on="2026-10-01",
                source_url="https://example.org/?a=1&b=2", source_sha256="a" * 64)
    data = dict(contract_version="reviewed_policy_changes/v1", policy="Private display only.",
                items=[item, dict(item, effective_date="2027-03-01", text="Later")])
    path.write_text(json.dumps(data), encoding="utf8")
    return path, data


def test_policy_window_and_validation(tmp_path):
    index = _index(tmp_path, 1)
    path, data = _policy(tmp_path, "A < B")

    def blocks(day):
        return peer_card.policy_blocks(index, day, tmp_path, {"X0": {"what_it_does": "widgets"}}, {})

    assert not blocks("2026-11-01")
    assert "A &lt; B" in blocks("2026-11-02")["X0"]
    assert "Later" not in blocks("2026-12-30")["X0"]
    assert blocks("2026-12-31")["X0"].count("<p>") == 2
    assert blocks("2027-05-01")["X0"].count("<p>") == 2
    assert blocks("2027-05-02")["X0"].count("<p>") == 1
    assert "Later" in blocks("2027-06-29")["X0"]
    assert not blocks("2027-06-30")
    for key, value in [("groups", ["Unknown"]), ("source_url", "javascript:bad"),
                       ("source_sha256", "bad"), ("checked_on", "bad"), ("effective_date", "bad")]:
        invalid = dict(data, items=[dict(data["items"][0], **{key: value})])
        path.write_text(json.dumps(invalid), encoding="utf8")
        assert not blocks("2026-12-25")
