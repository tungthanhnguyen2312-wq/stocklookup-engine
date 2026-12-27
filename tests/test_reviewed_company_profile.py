"""Tests for private card 'Công ty làm gì' and its pipe-separated CSV builder."""
from __future__ import annotations

import ast
import copy
import json
import re
from pathlib import Path

import pytest

from stocklookup_core.decision import private_owner_surface as pos
from stocklookup_core.decision import reviewed_company_profile as profile
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from tools import build_reviewed_company_profile as builder

REPO_ROOT = Path(__file__).resolve().parents[1]
SHIPPED_CONFIG = REPO_ROOT / "config" / profile.CONFIG
SESSION = "2026-12-26"

GOOD_ITEM = {
    "ticker": "ZZ1",
    "name": "Công ty Cổ phần Mẫu Một",
    "what_it_does": "Sản xuất và phân phối vật liệu xây dựng phục vụ thị trường trong nước.",
    "main_assets": "Hai nhà máy ở tỉnh mẫu và nhãn hiệu MẫuVậtLiệu.",
    "source_url": "https://example.test/zz1-annual-2025.pdf",
    "source_kind": "FILING",
    "page": 12,
    "checked_on": "2026-11-01",
}


def _write_config(root: Path, items: list[dict]) -> Path:
    path = root / "config" / profile.CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"contract_version": profile.CONTRACT_VERSION, "policy": profile.POLICY, "items": items}),
        encoding="utf-8",
    )
    return path


def _plain_text(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


def test_shipped_config_is_commit_ready_and_every_company_renders():
    raw = SHIPPED_CONFIG.read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")
    items = profile.load(SHIPPED_CONFIG)
    assert [item["ticker"] for item in items] == sorted({item["ticker"] for item in items})
    for item in items:
        assert "Công ty làm gì" in profile.render_block(item)


def test_render_full_and_without_main_assets_or_page():
    html = profile.render_block(GOOD_ITEM)
    text = _plain_text(html)
    assert "Công ty làm gì" in text
    assert "<strong>Công ty Cổ phần Mẫu Một</strong>" in html
    assert GOOD_ITEM["what_it_does"] in text
    assert f"Sản phẩm, tài sản, dự án tiêu biểu: {GOOD_ITEM['main_assets']}" in text
    assert 'href="https://example.test/zz1-annual-2025.pdf#page=12"' in html
    assert "trang 12" in text
    assert "01/11/2026" in text
    assert "data-company-profile-card" in html
    assert profile.render_block(None) == ""

    # Neutral styling only: no judging color words or buy/sell wording.
    lower = html.lower()
    for word in ("red", "green", "orange", "amber", "yellow", "mua ngay", "nên mua", "nên bán", "khuyến nghị"):
        assert word not in lower

    minimal = copy.deepcopy(GOOD_ITEM)
    minimal["main_assets"] = ""
    minimal["source_kind"] = "COMPANY_SITE"
    minimal["page"] = None
    minimal["source_url"] = "https://example.test/about"
    html_min = profile.render_block(profile.validate_item(minimal))
    text_min = _plain_text(html_min)
    assert "Sản phẩm, tài sản, dự án tiêu biểu" not in text_min
    assert 'href="https://example.test/about"' in html_min
    assert "#page=" not in html_min
    assert "trang web công ty" in text_min


def test_date_window_future_and_400_day_staleness():
    assert profile.by_ticker([GOOD_ITEM], "2026-10-28") == {}
    assert list(profile.by_ticker([GOOD_ITEM], "2026-10-29")) == ["ZZ1"]  # read over the weekend
    assert list(profile.by_ticker([GOOD_ITEM], "2027-12-06")) == ["ZZ1"]  # exactly 400 days
    assert profile.by_ticker([GOOD_ITEM], "2027-12-07") == {}  # 401 days


def test_số_10_not_falsely_rejected_as_so_1():
    item = copy.deepcopy(GOOD_ITEM)
    item["what_it_does"] = "Vận hành tuyến đường số 10 và nhà máy số 12 tại khu vực miền Trung."
    assert profile.validate_item(item)["ticker"] == "ZZ1"


@pytest.mark.parametrize(
    "change",
    [
        {"ticker": "zz1"},
        {"ticker": "ZZ-1"},
        {"name": "   "},
        {"what_it_does": ""},
        {"what_it_does": "a" * 221},
        {"what_it_does": "Chiếm 40% thị phần cả nước."},
        {"what_it_does": "Doanh nghiệp hàng đầu trong ngành."},
        {"what_it_does": "Nhà cung cấp số 1 tại khu vực."},
        {"what_it_does": "Thương hiệu uy tín lâu năm."},
        {"what_it_does": "Sản phẩm tốt nhất thị trường."},
        {"what_it_does": "Cung cấp dịch vụ TỐT NHẤT."},
        {"main_assets": "a" * 161},
        {"main_assets": None},
        {"source_url": "http://example.test/a.pdf"},
        {"source_kind": "BLOG"},
        {"page": None},  # required for FILING
        {"page": 0},
        {"page": True},
        {"page": "12"},
        {"checked_on": "01/11/2026"},
        {"extra": 1},
    ],
)
def test_validate_rejects_invalid_items(tmp_path, change):
    bad = copy.deepcopy(GOOD_ITEM)
    bad.update(change)
    with pytest.raises(ValueError):
        profile.load(_write_config(tmp_path, [bad]))


def test_duplicate_ticker_and_fail_soft_loader(tmp_path):
    with pytest.raises(ValueError):
        profile.load(_write_config(tmp_path, [GOOD_ITEM, GOOD_ITEM]))

    assert profile.load_for_session(tmp_path / "absent", SESSION) == {}
    broken = tmp_path / "config" / profile.CONFIG
    broken.write_text("{broken json", encoding="utf-8")
    assert profile.load_for_session(tmp_path, SESSION) == {}


def test_html_escaping_and_unsafe_url():
    item = copy.deepcopy(GOOD_ITEM)
    item["name"] = '<script>alert("n")</script>'
    item["what_it_does"] = "Bán hàng & dịch vụ <b>mẫu</b>."
    item["main_assets"] = "Nhà máy <img src=x onerror=alert(1)>"
    item["source_url"] = "https://example.test/p.pdf?a=1&b=2"
    html = profile.render_block(item)
    assert "<script>" not in html and "<b>" not in html and "<img " not in html
    assert "&lt;script&gt;alert(&quot;n&quot;)&lt;/script&gt;" in html
    assert "Bán hàng &amp; dịch vụ &lt;b&gt;mẫu&lt;/b&gt;." in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "https://example.test/p.pdf?a=1&amp;b=2#page=12" in html

    unsafe = copy.deepcopy(GOOD_ITEM)
    unsafe["source_url"] = "javascript:alert(1)"
    html_unsafe = profile.render_block(unsafe)
    assert "javascript:" not in html_unsafe and "<a " not in html_unsafe


def test_builder_pipe_csv_sort_lf_one_line_and_refusals(tmp_path, capsys):
    header = "ticker|name|what_it_does|main_assets|source_url|source_kind|page|checked_on\n"
    csv_path = tmp_path / "profiles.csv"
    csv_path.write_text(
        header
        + "ZZB|Công ty B|Kinh doanh dịch vụ kho vận và bến bãi.|Kho B1|https://example.test/b|COMPANY_SITE||2026-12-01\n"
        + "ZZA|Công ty A|Sản xuất bao bì giấy, carton công nghiệp.|Nhà máy A|https://example.test/a.pdf|FILING|7|2026-12-01\n"
        + "ZZC|Công ty C|Doanh nghiệp hàng đầu ngành giấy.||https://example.test/c|EXCHANGE||2026-12-01\n"
        + "ZZD|Công ty D|Thiếu số trang cho hồ sơ.||https://example.test/d.pdf|FILING||2026-12-01\n"
        + "ZZE|Công ty E|Dòng trùng lặp một.||https://example.test/e1|EXCHANGE||2026-12-01\n"
        + "ZZE|Công ty E|Dòng trùng lặp hai.||https://example.test/e2|EXCHANGE||2026-12-01\n"
        + "|Công ty Rỗng|Không có mã.||https://example.test/x|EXCHANGE||2026-12-01\n",
        encoding="utf-8",
    )
    out_path = tmp_path / "out" / profile.CONFIG
    rc = builder.main([str(csv_path), "--output", str(out_path)])
    assert rc == 0

    stdout = capsys.readouterr().out
    assert "REFUSED ZZC:" in stdout and "hàng đầu" in stdout
    assert "REFUSED ZZD:" in stdout and "page is required" in stdout
    assert "REFUSED ZZE:" in stdout and "duplicate ticker" in stdout
    assert "REFUSED <blank>:" in stdout

    raw_bytes = out_path.read_bytes()
    assert b"\r\n" not in raw_bytes
    text = raw_bytes.decode("utf-8")
    assert text.endswith("\n")

    lines = text.splitlines()
    # Header lines + 2 single-line items + closing lines.
    item_lines = [line for line in lines if line.startswith('    {"ticker":')]
    assert len(item_lines) == 2
    assert '"ticker": "ZZA"' in item_lines[0]
    assert '"ticker": "ZZB"' in item_lines[1]

    loaded = profile.load(out_path)
    assert [item["ticker"] for item in loaded] == ["ZZA", "ZZB"]
    assert loaded[0]["page"] == 7
    assert loaded[1]["page"] is None


def test_dossier_order_and_card_preservation(tmp_path):
    local = tmp_path / "local"
    (local / "assets/js").mkdir(parents=True)
    (local / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8"
    )
    valuation = {
        "session": SESSION,
        "rows": [
            {
                "ticker": "ZZ1",
                "price_vnd": 20_000.0,
                "market_cap_vnd": 10_000_000_000_000.0,
                "row_warnings": [],
                "metrics": {
                    "pb": {"value": 1.2, "period_end": "2026-09-30", "provider": "BCTC gốc", "warnings": []},
                },
            }
        ],
    }
    _write_config(tmp_path, [GOOD_ITEM])
    (tmp_path / "config/reviewed_auditor_conclusions_v1.json").write_text(json.dumps({
        "contract_version": "reviewed_auditor_conclusion/v1", "policy": "p",
        "items": [{"ticker": "ZZ1", "report_name": "Báo cáo soát xét 6 tháng 2026", "period_end": "2026-06-30",
                   "conclusion": "DISCLAIMER", "going_concern_doubt": False, "auditor": "Kiểm toán Mẫu",
                   "signed_date": "2026-08-15", "available_from": "2026-08-15", "points": ["Không đủ bằng chứng."],
                   "page": 6, "source_url": "https://example.test/audit.pdf", "source_sha256": "b" * 64,
                   "review": "TWO_READINGS_ON_ORIGINAL"}]}), encoding="utf-8")
    (tmp_path / "config/reviewed_revenue_breakdown_v1.json").write_text(
        json.dumps(
            {
                "contract_version": "reviewed_revenue_breakdown/v1",
                "policy": "p",
                "items": [
                    {
                        "ticker": "ZZ1",
                        "period_end": "2026-09-30",
                        "months": 9,
                        "quarter_only": False,
                        "available_from": "2026-10-30",
                        "source_url": "https://example.test/rev.pdf",
                        "source_sha256": "a" * 64,
                        "page": 5,
                        "basis": "PRODUCT",
                        "total_vnd": 100,
                        "prior_total_vnd": None,
                        "lines": [
                            {"name": "A", "vnd": 60, "prior_vnd": None},
                            {"name": "B", "vnd": 40, "prior_vnd": None},
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    pos._mount_reviewed_one_off_block(local, valuation, repo_root=tmp_path, session=SESSION)
    js = (local / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    blocks = json.loads(js.split("\n", 1)[0].removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))
    html = blocks["ZZ1"]
    assert "Không đủ bằng chứng." in html
    assert html.index("Không đủ bằng chứng.") < html.index("data-company-profile-card")
    assert html.index("data-valuation-card") < html.index("data-revenue-breakdown-card")
    assert html.index("data-revenue-breakdown-card") < html.index("data-company-profile-card")
    assert html.count("<details ") == 2
    assert "Doanh thu đến từ đâu · A 60,0%" in html
    assert "Công ty làm gì · " in html
    # folding wraps the whole card and changes nothing inside it
    assert profile.render_block(profile.load_for_session(tmp_path, SESSION)["ZZ1"]) + "</details>" in html


def test_activity_preview_stops_at_sentence_and_word_boundaries():
    assert profile.preview({"what_it_does": "Bán hàng. Dịch vụ khác."}) == "Công ty làm gì · Bán hàng."
    activity = "Bán hàng " * 20
    assert profile.preview({"what_it_does": activity}) == "Công ty làm gì · " + activity[:117].strip() + "…"


def test_every_mounted_card_has_one_order_slot():
    import ast
    import inspect
    from stocklookup_core.decision import private_owner_surface as pos

    tree = ast.parse(inspect.getsource(pos._mount_reviewed_one_off_block))
    names = [text.value for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "add"
             for text in ([node.args[1].body, node.args[1].orelse] if isinstance(node.args[1], ast.IfExp)
                          else [node.args[1]])]
    assert set(names) == set(pos._DOSSIER_ORDER)  # valuation and liquidity also have a fallback for moving codes
    order = pos._DOSSIER_ORDER.index
    assert order("auditor") < order("overdue") < order("valuation") < order("rights") < order("findings")
    with pytest.raises(ValueError, match="future"):
        pos._dossier_html({"future": "<section></section>"})



def test_attach_company_names_and_public_isolation(tmp_path, monkeypatch):
    from test_private_owner_surface import _make_runtime_fixture, _materialize

    # 1. AST isolation: only private_owner_surface.py and its builder may import reviewed_company_profile.
    importers: set[str] = set()
    for folder in ("stocklookup_core", "tools"):
        for path in (REPO_ROOT / folder).rglob("*.py"):
            if path.name == "reviewed_company_profile.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any("reviewed_company_profile" in a.name for a in node.names):
                    importers.add(path.relative_to(REPO_ROOT).as_posix())
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    names = [a.name for a in node.names]
                    if "reviewed_company_profile" in mod or "reviewed_company_profile" in names:
                        importers.add(path.relative_to(REPO_ROOT).as_posix())
    assert importers == {
        "stocklookup_core/decision/private_owner_surface.py",
        "tools/build_reviewed_company_profile.py",
    }

    # 2. attach_company_names only sets company_name on matching rows without changing other fields.
    payload = {"contract_version": "private_local_valuation_index/v1", "rows": [{"ticker": "ZZ1"}, {"ticker": "ZZ9"}]}
    assert profile.attach_company_names(payload, {"ZZ1": GOOD_ITEM}) == {"companies": 1}
    assert payload == {
        "contract_version": "private_local_valuation_index/v1",
        "rows": [{"ticker": "ZZ1", "company_name": "Công ty Cổ phần Mẫu Một"}, {"ticker": "ZZ9"}],
    }

    # 3. Full private materialization writes card & company_name only locally; public web_dir untouched.
    runtime, web, output, operation = _make_runtime_fixture(tmp_path, session=SESSION)
    (web / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _write_config(repo, [GOOD_ITEM])
    from stocklookup_core.decision import private_local_valuation_index as lvi
    monkeypatch.setattr(lvi, "build_local_valuation_index", lambda *_a, **_k: {
        "contract_version": "private_local_valuation_index/v1", "status": "AVAILABLE", "publication_surface": "LOCAL",
        "session": SESSION, "source": {}, "ticker_count": 1, "coverage": {},
        "rows": [{"ticker": "ZZ1", "metrics": {"pb": {"value": 1.2}}, "row_warnings": []}]})
    before_web = {p.relative_to(web): p.read_bytes() for p in web.rglob("*") if p.is_file()}
    result = _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=operation,
        repo_root=repo,
        explicit_held_tickers=["ZZ1"],
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    assert result["publication_surface"] == "LOCAL"
    assert "Công ty làm gì" in (output / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    lvi_data = json.loads((output / "data/local_valuation_index.json").read_text(encoding="utf-8"))
    assert lvi_data["contract_version"] == "private_local_valuation_index/v1"
    assert [r["company_name"] for r in lvi_data["rows"] if r["ticker"] == "ZZ1"] == [GOOD_ITEM["name"]]
    allowed = {"local_valuation_index.json", "local_valuation_index.js", "private-reviewed-one-off.js"}
    for folder in (output, runtime, operation):
        for path in folder.rglob("*"):
            if path.is_file() and path.name not in allowed:
                assert b'"company_name"' not in path.read_bytes(), path
    assert {p.relative_to(web): p.read_bytes() for p in web.rglob("*") if p.is_file()} == before_web


def test_investment_banking_is_not_promotional_wording():
    item = copy.deepcopy(GOOD_ITEM)
    item["what_it_does"] = "Cung cấp dịch vụ ngân hàng đầu tư cho doanh nghiệp."
    assert profile.validate_item(item) is item


def test_placeholder_address_and_extra_column_are_refused(tmp_path):
    item = copy.deepcopy(GOOD_ITEM)
    item["source_url"] = "https://NOT_FOUND/"
    with pytest.raises(ValueError):
        profile.validate_item(item)
    path = tmp_path / "p.csv"
    path.write_text("ticker|name|what_it_does|main_assets|source_url|source_kind|page|checked_on\n"
                    "ZZ1|A|Bán hàng.||https://example.test/a|COMPANY_SITE||2026-12-01|thừa\n", encoding="utf-8")
    with pytest.raises(ValueError, match="more values than columns"):
        builder.build_config([path])
