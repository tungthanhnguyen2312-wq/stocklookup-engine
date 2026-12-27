"""Tests for private card 'Doanh thu đến từ đâu' and its CSV-to-config builder."""
from __future__ import annotations

import ast
import copy
import csv
import json
import re
from pathlib import Path

import pytest

from stocklookup_core.decision import private_owner_surface as pos
from stocklookup_core.decision import reviewed_revenue_breakdown as breakdown
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from tools import build_reviewed_revenue_breakdown as builder

REPO_ROOT = Path(__file__).resolve().parents[1]
SHIPPED_CONFIG = REPO_ROOT / "config" / breakdown.CONFIG
SESSION = "2026-12-23"
SHA_A = "a" * 64
SHA_B = "b" * 64

GOOD_ITEM = {
    "ticker": "ZZ1",
    "period_end": "2026-09-30",
    "months": 9,
    "quarter_only": False,
    "available_from": "2026-10-30",
    "source_url": "https://example.test/zz1-q3-2026.pdf",
    "source_sha256": SHA_A,
    "page": 30,
    "basis": "PRODUCT",
    "total_vnd": 100_000_000_000_000,
    "prior_total_vnd": 80_000_000_000_000,
    "lines": [
        {"name": "Khác", "vnd": 20_000_000_000_000, "prior_vnd": 20_000_000_000_000},
        {"name": "Mảng chính", "vnd": 56_000_000_000_000, "prior_vnd": 50_000_000_000_000},
        {"name": "Mảng tăng nhanh", "vnd": 16_000_000_000_000, "prior_vnd": 5_000_000_000_000},
        {"name": "Mảng nhỏ", "vnd": 8_000_000_000_000, "prior_vnd": 5_000_000_000_000},
    ],
}


def _write_breakdown(root: Path, items: list[dict]) -> Path:
    path = root / "config" / breakdown.CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"contract_version": breakdown.CONTRACT_VERSION, "policy": breakdown.POLICY, "items": items}),
        encoding="utf-8",
    )
    return path


def _plain_text(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


def test_shipped_config_loads_and_renders_every_company():
    items = breakdown.load(SHIPPED_CONFIG)
    assert items
    assert len({item["ticker"] for item in items}) == len(items)
    for item in items:
        assert "data-revenue-breakdown-card" in breakdown.render_block(item)
    raw = json.loads(SHIPPED_CONFIG.read_text(encoding="utf-8"))
    assert raw["contract_version"] == "reviewed_revenue_breakdown/v1"
    assert "private" in raw["policy"].lower()


def test_good_item_renders_bars_order_changes_total_shift_and_source(tmp_path):
    items = breakdown.load(_write_breakdown(tmp_path, [GOOD_ITEM]))
    visible = breakdown.by_ticker(items, SESSION)
    assert list(visible) == ["ZZ1"]

    html = breakdown.render_block(visible["ZZ1"])
    text = _plain_text(html)

    assert "Doanh thu đến từ đâu" in text
    assert "data-revenue-breakdown-card" in html
    # Largest first, "Khác" last even though Khác (20T) > Mảng tăng nhanh (16T) > Mảng nhỏ (8T).
    assert text.index("Mảng chính") < text.index("Mảng tăng nhanh") < text.index("Mảng nhỏ") < text.index("Khác")
    # Shares, amounts in tỷ đồng, and changes (+12%, gấp 3,2 lần above 200%, +60%, 0%).
    assert "56,0%" in text and "56.000 tỷ đồng" in text and "(+12%)" in text
    assert "16,0%" in text and "16.000 tỷ đồng" in text and "(gấp 3,2 lần)" in text
    assert "8,0%" in text and "8.000 tỷ đồng" in text and "(+60%)" in text
    assert "20,0%" in text and "20.000 tỷ đồng" in text and "(0%)" in text
    # Neutral CSS width bar present for each line.
    assert "width:56.0%" in html and "width:16.0%" in html and "width:20.0%" in html
    # Below: total & change, months covered, source link with page.
    assert "Tổng:" in text and "100.000 tỷ đồng" in text and "(+25%)" in text
    assert "9 tháng đầu năm 2026" in text
    assert 'href="https://example.test/zz1-q3-2026.pdf#page=30"' in html
    assert "trang 30" in text
    # Not >= 80% concentrated.
    assert "Gần như toàn bộ doanh thu đến từ" not in text
    # Largest share shift only: Mảng tăng nhanh moved +9.75pp (6.25% -> 16.0%), Mảng chính moved -6.5pp (62.5% -> 56.0%).
    assert "Tỷ trọng của Mảng tăng nhanh tăng từ 6,2% lên 16,0% so với cùng kỳ." in text or (
        "Tỷ trọng của Mảng tăng nhanh tăng từ 6,3% lên 16,0% so với cùng kỳ." in text
    )
    assert "Tỷ trọng của Mảng chính" not in text
    # 375px layout friendliness: min-width:0, overflow-wrap:anywhere, flex-wrap:wrap.
    assert "min-width:0" in html and "overflow-wrap:anywhere" in html and "flex-wrap:wrap" in html
    assert breakdown.render_block(None) == ""


def test_prior_missing_shows_no_change_and_no_shift_sentence(tmp_path):
    item = copy.deepcopy(GOOD_ITEM)
    item["ticker"] = "ZZ2"
    item["prior_total_vnd"] = None
    item["lines"] = [
        {"name": "Bất động sản", "vnd": 85_000_000_000_000, "prior_vnd": None},
        {"name": "Hoạt động khác", "vnd": 15_000_000_000_000, "prior_vnd": None},
    ]
    loaded = breakdown.load(_write_breakdown(tmp_path, [item]))
    html = breakdown.render_block(loaded[0])
    text = _plain_text(html)

    assert "85,0%" in text and "85.000 tỷ đồng" in text
    assert "15,0%" in text and "15.000 tỷ đồng" in text
    assert "Gần như toàn bộ doanh thu đến từ Bất động sản." in text
    assert "mới có" not in text and "gấp " not in text and "(+" not in text and "(-" not in text
    assert "Tỷ trọng của" not in text


def test_prior_zero_renders_moi_co_and_fiscal_months_wording(tmp_path):
    item = copy.deepcopy(GOOD_ITEM)
    item["ticker"] = "ZZ3"
    item["months"] = 6
    item["total_vnd"] = 10_000_000_000_000
    item["prior_total_vnd"] = 9_600_000_000_000
    item["lines"] = [
        {"name": "Sản phẩm cũ", "vnd": 9_600_000_000_000, "prior_vnd": 9_600_000_000_000},
        {"name": "Sản phẩm mới", "vnd": 400_000_000_000, "prior_vnd": 0},
    ]
    loaded = breakdown.load(_write_breakdown(tmp_path, [item]))
    html = breakdown.render_block(loaded[0])
    text = _plain_text(html)

    assert "(mới có)" in text
    assert "Gần như toàn bộ doanh thu đến từ Sản phẩm cũ." in text
    # Share moved by only 4.0pp (< 5pp), so no shift sentence.
    assert "Tỷ trọng của" not in text
    assert "6 tháng đầu năm tài chính (đến 30/09/2026)" in text


def test_quarter_only_card_renders_quarter_label_and_same_quarter_comparison(tmp_path):
    item = copy.deepcopy(GOOD_ITEM)
    item["ticker"] = "ZZQ"
    item["quarter_only"] = True
    loaded = breakdown.load(_write_breakdown(tmp_path, [item]))
    html = breakdown.render_block(loaded[0])
    text = _plain_text(html)

    assert "Quý 3/2026" in text
    assert "9 tháng đầu năm 2026" not in text
    assert "(+25% so với cùng quý năm trước)" in text
    assert "so với cùng quý năm trước." in text
    assert "so với cùng kỳ." not in text

    # Quarter-only without prior comparison omits change wording.
    no_prior = copy.deepcopy(item)
    no_prior["prior_total_vnd"] = None
    no_prior["lines"] = [{**line, "prior_vnd": None} for line in no_prior["lines"]]
    text_no_prior = _plain_text(breakdown.render_block(breakdown.validate_item(no_prior)))
    assert "Quý 3/2026" in text_no_prior
    assert "so với cùng quý năm trước" not in text_no_prior

    # Quarter-only with > 200% total growth uses "gấp ... lần cùng quý năm trước".
    surge = copy.deepcopy(item)
    surge["prior_total_vnd"] = 25_000_000_000_000
    surge["lines"] = [
        {"name": "Mảng chính", "vnd": 70_000_000_000_000, "prior_vnd": 15_000_000_000_000},
        {"name": "Mảng phụ", "vnd": 30_000_000_000_000, "prior_vnd": 10_000_000_000_000},
    ]
    text_surge = _plain_text(breakdown.render_block(breakdown.validate_item(surge)))
    assert "(gấp 4,0 lần cùng quý năm trước)" in text_surge


def test_closed_fiscal_year_months_12_renders_full_fiscal_year_label(tmp_path):
    item = copy.deepcopy(GOOD_ITEM)
    item["ticker"] = "ZZF"
    item["months"] = 12
    item["quarter_only"] = False
    loaded = breakdown.load(_write_breakdown(tmp_path, [item]))
    text = _plain_text(breakdown.render_block(loaded[0]))
    assert "Cả năm tài chính (đến 30/09/2026)" in text
    assert "12 tháng đầu năm" not in text


def test_amounts_under_one_billion_use_trieu_dong_and_never_zero_ty(tmp_path):
    item = copy.deepcopy(GOOD_ITEM)
    item["ticker"] = "ZZS"
    item["total_vnd"] = 2_000_000_000
    item["prior_total_vnd"] = 1_500_000_000
    item["lines"] = [
        {"name": "Mảng chính", "vnd": 1_500_000_000, "prior_vnd": 1_000_000_000},
        {"name": "Mảng vừa", "vnd": 450_000_000, "prior_vnd": 450_000_000},
        {"name": "Mảng nhỏ", "vnd": 45_000_000, "prior_vnd": 40_000_000},
        {"name": "Mảng tí hon", "vnd": 5_000_000, "prior_vnd": 10_000_000},
        {"name": "Mảng dừng bán", "vnd": 0, "prior_vnd": 0},
    ]
    loaded = breakdown.load(_write_breakdown(tmp_path, [item]))
    text = _plain_text(breakdown.render_block(loaded[0]))

    assert "1,5 tỷ đồng" in text
    assert "2,0 tỷ đồng" in text
    assert "450 triệu đồng" in text
    assert "45 triệu đồng" in text
    assert "5,0 triệu đồng" in text
    assert "0 triệu đồng" in text
    assert "0,0 tỷ đồng" not in text


def test_future_date_and_stale_period_are_hidden():
    assert breakdown.by_ticker([GOOD_ITEM], "2026-10-29") == {}
    assert list(breakdown.by_ticker([GOOD_ITEM], "2026-10-30")) == ["ZZ1"]
    assert breakdown.by_ticker([GOOD_ITEM], "2027-03-01") == {}


def test_explained_negative_line_allowed_and_unexplained_rejected(tmp_path):
    explained = copy.deepcopy(GOOD_ITEM)
    explained["ticker"] = "ZZ4"
    explained["total_vnd"] = 95_000_000_000_000
    explained["prior_total_vnd"] = 90_000_000_000_000
    explained["lines"] = [
        {"name": "Bán lẻ", "vnd": 60_000_000_000_000, "prior_vnd": 55_000_000_000_000},
        {"name": "Sản xuất", "vnd": 40_000_000_000_000, "prior_vnd": 40_000_000_000_000},
        {"name": "Loại trừ nội bộ", "vnd": -5_000_000_000_000, "prior_vnd": -5_000_000_000_000},
    ]
    loaded = breakdown.load(_write_breakdown(tmp_path, [explained]))
    html = breakdown.render_block(loaded[0])
    assert "Loại trừ nội bộ" in html and "width:0.0%" in html

    unexplained = copy.deepcopy(explained)
    unexplained["lines"][2]["name"] = "Mảng thương mại"
    with pytest.raises(ValueError):
        breakdown.load(_write_breakdown(tmp_path, [unexplained]))


@pytest.mark.parametrize(
    "change",
    [
        {"total_vnd": 99_999_999_999_999},  # current sum mismatch
        {"prior_total_vnd": 79_999_999_999_999},  # prior sum mismatch
        {"lines": [{"name": "Chỉ một mảng", "vnd": 100_000_000_000_000, "prior_vnd": 80_000_000_000_000}]},  # < 2 lines
        {
            "lines": [
                {"name": f"Mảng {i}", "vnd": 10_000_000_000_000, "prior_vnd": 10_000_000_000_000}
                for i in range(6)
            ]
            + [{"name": "Mảng 7", "vnd": 40_000_000_000_000, "prior_vnd": 20_000_000_000_000}]
        },  # > 6 lines
        {
            "lines": [
                {"name": "Trùng tên", "vnd": 50_000_000_000_000, "prior_vnd": 40_000_000_000_000},
                {"name": "trùng tên", "vnd": 50_000_000_000_000, "prior_vnd": 40_000_000_000_000},
            ]
        },  # duplicate names
        {"source_url": "http://example.test/a.pdf"},
        {"source_sha256": "z" * 64},
        {"source_sha256": "a" * 63},
        {"page": 0},
        {"page": True},
        {"months": 5},
        {"months": True},
        {"quarter_only": 1},
        {"quarter_only": "false"},
        {"basis": "CHANNEL"},
        {"available_from": "2026-09-01"},
        {"extra": 1},
        {"prior_total_vnd": None},  # lines still have non-null prior_vnd
    ],
)
def test_loader_rejects_invalid_items(tmp_path, change):
    bad = copy.deepcopy(GOOD_ITEM)
    bad.update(change)
    with pytest.raises(ValueError):
        breakdown.load(_write_breakdown(tmp_path, [bad]))


def test_loader_rejects_duplicate_ticker_and_broken_file_shows_nothing(tmp_path):
    with pytest.raises(ValueError):
        breakdown.load(_write_breakdown(tmp_path, [GOOD_ITEM, GOOD_ITEM]))

    assert breakdown.load_for_session(tmp_path / "missing_root", SESSION) == {}
    broken = tmp_path / "config" / breakdown.CONFIG
    broken.write_text("{not valid json", encoding="utf-8")
    assert breakdown.load_for_session(tmp_path, SESSION) == {}


def test_loader_rejects_missing_quarter_only(tmp_path):
    bad = copy.deepcopy(GOOD_ITEM)
    del bad["quarter_only"]
    with pytest.raises(ValueError):
        breakdown.load(_write_breakdown(tmp_path, [bad]))


def test_html_escaping_and_unsafe_url():
    item = copy.deepcopy(GOOD_ITEM)
    item["lines"] = [
        {"name": '<script>alert("x")</script>', "vnd": 85_000_000_000_000, "prior_vnd": 70_000_000_000_000},
        {"name": "Khác", "vnd": 15_000_000_000_000, "prior_vnd": 10_000_000_000_000},
    ]
    item["source_url"] = "https://example.test/r.pdf?a=1&b=2"
    html = breakdown.render_block(item)
    assert "<script>" not in html
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in html
    assert "Gần như toàn bộ doanh thu đến từ &lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;." in html
    assert "https://example.test/r.pdf?a=1&amp;b=2#page=30" in html

    unsafe = copy.deepcopy(GOOD_ITEM)
    unsafe["source_url"] = "javascript:alert(1)"
    html_unsafe = breakdown.render_block(unsafe)
    assert "javascript:" not in html_unsafe and "<a " not in html_unsafe


def test_mount_order_folded_below_valuation_and_fail_soft(tmp_path):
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
    before_valuation = copy.deepcopy(valuation)

    def mounted_blocks() -> dict[str, str]:
        pos._mount_reviewed_one_off_block(local, valuation, repo_root=tmp_path, session=SESSION)
        js = (local / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
        return json.loads(js.split("\n", 1)[0].removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))

    # Missing config: valuation card renders, revenue breakdown absent.
    missing_blocks = mounted_blocks()
    assert "data-valuation-card" in missing_blocks["ZZ1"]
    assert "data-revenue-breakdown-card" not in missing_blocks["ZZ1"]

    # Broken config: fail-soft, valuation card still renders.
    broken = tmp_path / "config" / breakdown.CONFIG
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("{broken", encoding="utf-8")
    assert mounted_blocks() == missing_blocks

    # Valid config: the revenue mix is folded, below the valuation card.
    _write_breakdown(tmp_path, [GOOD_ITEM])
    blocks = mounted_blocks()
    html = blocks["ZZ1"]
    assert "data-valuation-card" in html and "data-revenue-breakdown-card" in html
    val_end = html.index("</section>", html.index("data-valuation-card")) + len("</section>")
    assert html[val_end:].startswith("<details ")
    assert "</summary><section data-revenue-breakdown-card" in html[val_end:]
    # local_valuation is never mutated.
    assert valuation == before_valuation


def test_private_only_isolation_and_public_shell_untouched(tmp_path):
    from test_private_owner_surface import _make_runtime_fixture, _materialize

    # 1. AST isolation: only private_owner_surface.py and the build tool may import reviewed_revenue_breakdown.
    importers: set[str] = set()
    for folder in ("stocklookup_core", "tools"):
        for path in (REPO_ROOT / folder).rglob("*.py"):
            if path.name == "reviewed_revenue_breakdown.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any("reviewed_revenue_breakdown" in a.name for a in node.names):
                    importers.add(path.relative_to(REPO_ROOT).as_posix())
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    names = [a.name for a in node.names]
                    if "reviewed_revenue_breakdown" in mod or "reviewed_revenue_breakdown" in names:
                        importers.add(path.relative_to(REPO_ROOT).as_posix())
    assert importers == {
        "stocklookup_core/decision/private_owner_surface.py",
        "stocklookup_core/decision/reviewed_annual_history.py",
        "stocklookup_core/decision/reviewed_company_profile.py",
        "tools/build_reviewed_revenue_breakdown.py",
    }

    # 2. Full private materialization writes card only to local output and never mutates public web_dir.
    runtime, web, output, operation = _make_runtime_fixture(tmp_path, session=SESSION)
    (web / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _write_breakdown(repo, [GOOD_ITEM])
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
    assert "Doanh thu đến từ đâu" in (output / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    assert {p.relative_to(web): p.read_bytes() for p in web.rglob("*") if p.is_file()} == before_web


def _write_csv(path: Path, rows: list[list[str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(list(builder.REQUIRED_COLUMNS))
        writer.writerows(rows)
    return path


def _debt_row(ticker: str, *, published_date: str = "2026-10-29") -> dict:
    return {
        "ticker": ticker,
        "as_of_date": "2026-09-30",
        "short_term_debt_vnd": 1,
        "long_term_debt_vnd": 0,
        "cash_vnd": 1,
        "short_term_htm_vnd": 0,
        "bonds_due_12m_vnd": None,
        "operating_cash_flow_9m_vnd": 1,
        "pbt_9m_vnd": 1,
        "overdue_principal_vnd": None,
        "overdue_extended_vnd": None,
        "overdue_page": None,
        "pages": "p1",
        "source_url": f"https://example.test/{ticker.lower()}.pdf",
        "source_sha256": SHA_A,
        "published_date": published_date,
        "review": "TWO_INDEPENDENT_READINGS",
    }


def _seed_metadata_configs(cfg_dir: Path) -> None:
    cfg_dir.mkdir(parents=True, exist_ok=True)
    debt_items = [
        _debt_row("ZZ1", published_date="2026-10-28"),
        *(_debt_row(t) for t in ("ZZ3", "ZZ5", "ZZ6", "ZZ7", "ZZ8", "ZZ9", "ZZA", "ZZB", "ZZC", "ZZD", "ZZE", "ZZF")),
    ]
    (cfg_dir / "reviewed_company_debt_v1.json").write_text(
        json.dumps({"contract_version": "reviewed_company_debt/v1", "policy": "p", "items": debt_items}),
        encoding="utf-8",
    )
    profit_items = [
        {
            "ticker": "ZZ2",
            "scope": "consolidated",
            "parent_pat_fy_vnd": 100,
            "parent_pat_ytd_vnd": 60,
            "parent_pat_prior_ytd_vnd": 50,
            "parent_equity_vnd": 1000,
            "published_date": "2026-11-15",
            "fy_url": "https://example.test/zz2-fy.pdf",
            "fy_sha256": SHA_A,
            "ytd_url": "https://example.test/zz2-h1.pdf",
            "ytd_sha256": SHA_B,
            "fiscal_year_end": "03-31",  # 6 months cumulative to 2026-09-30
        },
        {
            "ticker": "ZZ8",
            "scope": "consolidated",
            "parent_pat_fy_vnd": 100,
            "parent_pat_ytd_vnd": 0,
            "parent_pat_prior_ytd_vnd": 0,
            "parent_equity_vnd": 1000,
            "published_date": "2026-11-15",
            "fy_url": "https://example.test/zz8-fy.pdf",
            "fy_sha256": SHA_A,
            "ytd_url": "https://example.test/zz8-fy.pdf",
            "ytd_sha256": SHA_B,
            "fiscal_year_end": "09-30",  # 12 months (fiscal year closed -> accepted)
        },
        {
            "ticker": "ZZB",
            "scope": "consolidated",
            "parent_pat_fy_vnd": 100,
            "parent_pat_ytd_vnd": 0,
            "parent_pat_prior_ytd_vnd": 0,
            "parent_equity_vnd": 1000,
            "published_date": "2026-11-15",
            "fy_url": "https://example.test/zzb-fy.pdf",
            "fy_sha256": SHA_A,
            "ytd_url": "https://example.test/zzb-fy.pdf",
            "ytd_sha256": SHA_B,
            "fiscal_year_end": "09-30",  # 12 months, used to test full-year revenue refusal
        },
    ]
    (cfg_dir / "reviewed_ttm_profit_v1.json").write_text(
        json.dumps(
            {
                "contract_version": "reviewed_ttm_profit/v1",
                "policy": "p",
                "period_end": "2026-09-30",
                "reporting_period": "2026-Q3",
                "show_until": "2027-03-31",
                "items": profit_items,
            }
        ),
        encoding="utf-8",
    )
    revenue_items = {
        # ZZ1 net 9M = 1_000B; gross up to 1_120B allowed (100%..112%).
        "ZZ1": [1_500_000_000_000, 1_000_000_000_000, 900_000_000_000, 0, 300_000_000_000, 200_000_000_000, 180_000_000_000],
        # ZZ2 fiscal year ends 03-31 -> YTD (6M) net revenue is item[1] = 500B.
        "ZZ2": [1_000_000_000_000, 500_000_000_000, 450_000_000_000, 0, 200_000_000_000, 100_000_000_000, 90_000_000_000],
        # ZZ3 QUARTER_ONLY: 9M net = 3_000B -> Q3 total 1_000B (33.3% <= 112%) accepted.
        "ZZ3": [4_000_000_000_000, 3_000_000_000_000, 2_700_000_000_000, 0, 800_000_000_000, 600_000_000_000, 540_000_000_000],
        # ZZ6 net 9M = 1_000B -> 113% (1_130B) must be refused.
        "ZZ6": [1_500_000_000_000, 1_000_000_000_000, 900_000_000_000, 0, 300_000_000_000, 200_000_000_000, 180_000_000_000],
        # ZZ7 net 9M = 1_000B -> 99% (990B) must be refused.
        "ZZ7": [1_500_000_000_000, 1_000_000_000_000, 900_000_000_000, 0, 300_000_000_000, 200_000_000_000, 180_000_000_000],
        # ZZ8 fiscal year ended 09-30 -> YTD is 0, compare against full-year item[0] = 1_000B -> 105% accepted.
        "ZZ8": [1_000_000_000_000, 0, 0, 0, 200_000_000_000, 0, 0],
        # ZZA QUARTER_ONLY: 9M net = 1_000B -> 113% (1_130B) must be refused.
        "ZZA": [1_500_000_000_000, 1_000_000_000_000, 900_000_000_000, 0, 300_000_000_000, 200_000_000_000, 180_000_000_000],
        # ZZB fiscal year ended 09-30 -> full-year item[0] = 1_000B -> 99% (990B) must be refused.
        "ZZB": [1_000_000_000_000, 0, 0, 0, 200_000_000_000, 0, 0],
    }
    (cfg_dir / "reviewed_revenue_v1.json").write_text(
        json.dumps(
            {
                "contract_version": "reviewed_revenue/v1",
                "policy": "p",
                "period_end": "2026-09-30",
                "items": revenue_items,
            }
        ),
        encoding="utf-8",
    )


def test_build_tool_accepts_and_refuses_deterministically(tmp_path, capsys):
    cfg_dir = tmp_path / "config"
    _seed_metadata_configs(cfg_dir)

    csv1 = _write_csv(
        tmp_path / "batch1.csv",
        [
            # ZZ2 (fiscal year 03-31 -> 6 months, metadata from profit, 104% of YTD net revenue -> ACCEPT)
            ["ZZ2", "REGION", "Trong nước", "320000000000", "280000000000", "22", "OK", "6M gross"],
            ["ZZ2", "REGION", "Xuất khẩu", "200000000000", "170000000000", "22", "OK", "6M gross"],
            ["ZZ2", "TOTAL", "Tổng", "520000000000", "450000000000", "22", "OK", "6M"],
            # ZZ1 (gross 110% of net -> ACCEPT, listed after ZZ2 in CSV to verify ticker sort)
            ["ZZ1", "PRODUCT", "Bán lẻ", "700000000000", "", "15", "OK", "no prior"],
            ["ZZ1", "PRODUCT", "Khác", "400000000000", "", "15", "OK", "no prior"],
            ["ZZ1", "TOTAL", "Tổng doanh thu gộp", "1100000000000", "", "15", "OK", "110% of net"],
            # ZZ3 (every row QUARTER_ONLY, 33.3% of YTD -> ACCEPT with quarter_only=True)
            ["ZZ3", "SEGMENT", "Mảng A", "600000000000", "500000000000", "18", "QUARTER_ONLY", "Q3 only"],
            ["ZZ3", "SEGMENT", "Mảng B", "400000000000", "400000000000", "18", "QUARTER_ONLY", "Q3 only"],
            ["ZZ3", "TOTAL", "Tổng", "1000000000000", "900000000000", "18", "QUARTER_ONLY", "Q3 only"],
            # ZZ4 (missing metadata -> REFUSE)
            ["ZZ4", "SEGMENT", "Mảng A", "600000000000", "", "12", "OK", ""],
            ["ZZ4", "SEGMENT", "Mảng B", "400000000000", "", "12", "OK", ""],
            ["ZZ4", "TOTAL", "Tổng", "1000000000000", "", "12", "OK", ""],
            # ZZ9 (mixes OK and QUARTER_ONLY -> REFUSE)
            ["ZZ9", "SEGMENT", "Mảng A", "600000000000", "500000000000", "18", "OK", ""],
            ["ZZ9", "SEGMENT", "Mảng B", "400000000000", "400000000000", "18", "QUARTER_ONLY", ""],
            ["ZZ9", "TOTAL", "Tổng", "1000000000000", "900000000000", "18", "OK", ""],
            # ZZA (QUARTER_ONLY above 112% of YTD -> REFUSE)
            ["ZZA", "PRODUCT", "A", "700000000000", "600000000000", "10", "QUARTER_ONLY", ""],
            ["ZZA", "PRODUCT", "B", "430000000000", "300000000000", "10", "QUARTER_ONLY", ""],
            ["ZZA", "TOTAL", "Tổng", "1130000000000", "900000000000", "10", "QUARTER_ONLY", ""],
        ],
    )
    csv2 = _write_csv(
        tmp_path / "batch2.csv",
        [
            # ZZ5 (bad sum -> REFUSE)
            ["ZZ5", "PRODUCT", "A", "600000000000", "500000000000", "10", "OK", ""],
            ["ZZ5", "PRODUCT", "B", "399000000000", "400000000000", "10", "OK", ""],
            ["ZZ5", "TOTAL", "Tổng", "1000000000000", "900000000000", "10", "OK", ""],
            # ZZ6 (113% of net revenue -> REFUSE)
            ["ZZ6", "PRODUCT", "A", "700000000000", "600000000000", "10", "OK", ""],
            ["ZZ6", "PRODUCT", "B", "430000000000", "300000000000", "10", "OK", ""],
            ["ZZ6", "TOTAL", "Tổng", "1130000000000", "900000000000", "10", "OK", ""],
            # ZZ7 (99% of net revenue -> REFUSE)
            ["ZZ7", "PRODUCT", "A", "600000000000", "500000000000", "10", "OK", ""],
            ["ZZ7", "PRODUCT", "B", "390000000000", "400000000000", "10", "OK", ""],
            ["ZZ7", "TOTAL", "Tổng", "990000000000", "900000000000", "10", "OK", ""],
            # ZZ8 (fiscal year ended 09-30 -> 12 months, 105% of full-year revenue -> ACCEPT)
            ["ZZ8", "SEGMENT", "A", "650000000000", "", "10", "OK", ""],
            ["ZZ8", "SEGMENT", "B", "400000000000", "", "10", "OK", ""],
            ["ZZ8", "TOTAL", "Tổng", "1050000000000", "", "10", "OK", ""],
            # ZZB (fiscal year ended 09-30 -> 99% of full-year revenue -> REFUSE)
            ["ZZB", "SEGMENT", "A", "600000000000", "", "10", "OK", ""],
            ["ZZB", "SEGMENT", "B", "390000000000", "", "10", "OK", ""],
            ["ZZB", "TOTAL", "Tổng", "990000000000", "", "10", "OK", ""],
            # ZZC (largest line "Khác" > 50% -> REFUSE)
            ["ZZC", "PRODUCT", "Khác", "510000000000", "", "10", "OK", ""],
            ["ZZC", "PRODUCT", "Bán hàng", "490000000000", "", "10", "OK", ""],
            ["ZZC", "TOTAL", "Tổng", "1000000000000", "", "10", "OK", ""],
            # ZZD (largest line ends with " khác" and > 50% -> REFUSE)
            ["ZZD", "PRODUCT", "Doanh thu khác", "600000000000", "", "10", "OK", ""],
            ["ZZD", "PRODUCT", "Bán hàng", "400000000000", "", "10", "OK", ""],
            ["ZZD", "TOTAL", "Tổng", "1000000000000", "", "10", "OK", ""],
            # ZZE ("Khác" at exactly 50% -> ACCEPT)
            ["ZZE", "PRODUCT", "Khác", "500000000000", "", "10", "OK", ""],
            ["ZZE", "PRODUCT", "Bán hàng", "500000000000", "", "10", "OK", ""],
            ["ZZE", "TOTAL", "Tổng", "1000000000000", "", "10", "OK", ""],
            # ZZF (unsupported status -> REFUSE)
            ["ZZF", "PRODUCT", "A", "600000000000", "", "10", "NO_BREAKDOWN", ""],
            ["ZZF", "PRODUCT", "B", "400000000000", "", "10", "NO_BREAKDOWN", ""],
            ["ZZF", "TOTAL", "Tổng", "1000000000000", "", "10", "NO_BREAKDOWN", ""],
        ],
    )

    out_path = tmp_path / "out" / breakdown.CONFIG
    rc = builder.main([str(csv1), str(csv2), "--config-dir", str(cfg_dir), "--output", str(out_path)])
    assert rc == 0

    stdout = capsys.readouterr().out
    for ticker, snippet in (
        ("ZZ4", "missing filing metadata"),
        ("ZZ5", "line sum"),
        ("ZZ6", "100%..112%"),
        ("ZZ7", "100%..112%"),
        ("ZZ9", "mixed status"),
        ("ZZA", "quarter-only must be <= 112%"),
        ("ZZB", "reviewed full-year net revenue"),
        ("ZZC", "> 50%"),
        ("ZZD", "> 50%"),
        ("ZZF", "unsupported status"),
    ):
        assert f"REFUSED {ticker}:" in stdout and snippet in stdout

    loaded = breakdown.load(out_path)
    by_code = {item["ticker"]: item for item in loaded}
    assert [item["ticker"] for item in loaded] == ["ZZ1", "ZZ2", "ZZ3", "ZZ8", "ZZE"]
    assert by_code["ZZ1"]["months"] == 9 and by_code["ZZ1"]["quarter_only"] is False and by_code["ZZ1"]["prior_total_vnd"] is None
    assert by_code["ZZ1"]["source_url"] == "https://example.test/zz1.pdf"
    assert by_code["ZZ2"]["months"] == 6 and by_code["ZZ2"]["quarter_only"] is False and by_code["ZZ2"]["basis"] == "REGION"
    assert by_code["ZZ2"]["source_url"] == "https://example.test/zz2-h1.pdf"
    assert by_code["ZZ2"]["source_sha256"] == SHA_B
    assert by_code["ZZ3"]["months"] == 9 and by_code["ZZ3"]["quarter_only"] is True
    assert by_code["ZZ8"]["months"] == 12 and by_code["ZZ8"]["quarter_only"] is False
    assert by_code["ZZE"]["months"] == 9 and by_code["ZZE"]["quarter_only"] is False

    # Deterministic output regardless of CSV argument order.
    out_path_2 = tmp_path / "out2" / breakdown.CONFIG
    assert builder.main([str(csv2), str(csv1), "--config-dir", str(cfg_dir), "--output", str(out_path_2)]) == 0
    assert out_path.read_bytes() == out_path_2.read_bytes()


@pytest.mark.parametrize("net_share,shown", [(0.98, True), (0.995, False), (1.0, False), (None, False)])
def test_total_before_deductions_names_the_net_revenue(net_share, shown):
    item = copy.deepcopy(GOOD_ITEM)
    net = None if net_share is None else round(item["total_vnd"] * net_share)
    assert ("Tổng này chưa trừ" in breakdown.render_block(item, net)) is shown
    assert "Tổng này chưa trừ" not in breakdown.render_block({**item, "quarter_only": True}, net)


def test_shipped_net_revenue_matches_the_period_of_the_mix():
    root = Path(__file__).resolve().parents[1]
    net = breakdown.nine_month_net(root)
    items = breakdown.load_for_session(root, "2026-12-25")
    noted = [t for t, i in items.items()
             if "Tổng này chưa trừ" in breakdown.render_block(i, net.get((t, i["period_end"])))]
    assert {"KDH", "DHG"} <= set(noted) and len(noted) < len(items) / 4
    assert breakdown.nine_month_net(root / "nothing") == {}
