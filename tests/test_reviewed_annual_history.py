"""Tests for private card 'Bốn năm gần đây' and its comma-separated CSV builder."""
from __future__ import annotations

import ast
import copy
import csv
import json
import re
from pathlib import Path

import pytest

from stocklookup_core.decision import private_owner_surface as pos
from stocklookup_core.decision import reviewed_annual_history as history
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from tools import build_reviewed_annual_history as builder

REPO_ROOT = Path(__file__).resolve().parents[1]
SHIPPED_CONFIG = REPO_ROOT / "config" / history.CONFIG
SESSION = "2026-12-26"


def _year(fy: int, **overrides) -> dict:
    base = {
        "fiscal_year": fy,
        "period_end": f"{fy}-12-31",
        "scope": "CONSOLIDATED",
        "revenue_vnd": 1_000_000_000_000,
        "gross_profit_vnd": 300_000_000_000,
        "parent_profit_vnd": 100_000_000_000,
        "operating_cash_flow_vnd": 120_000_000_000,
        "equity_vnd": 1_000_000_000_000,
        "minority_vnd": 50_000_000_000,
        "borrowings_vnd": 200_000_000_000,
        "restated": False,
        "source_url": f"https://example.test/zz1-{fy}.pdf",
        "page": fy - 2010,
    }
    base.update(overrides)
    return base


GOOD_ITEM = {
    "ticker": "ZZ1",
    "checked_on": "2026-12-01",
    "years": [
        _year(2022, revenue_vnd=1_000_000_000_000, gross_profit_vnd=250_000_000_000,
              parent_profit_vnd=100_000_000_000, operating_cash_flow_vnd=110_000_000_000,
              equity_vnd=1_000_000_000_000, borrowings_vnd=200_000_000_000),
        _year(2023, revenue_vnd=1_100_000_000_000, gross_profit_vnd=275_000_000_000,
              parent_profit_vnd=120_000_000_000, operating_cash_flow_vnd=90_000_000_000,
              equity_vnd=1_000_000_000_000, borrowings_vnd=250_000_000_000, restated=True),
        _year(2024, revenue_vnd=1_210_000_000_000, gross_profit_vnd=363_000_000_000,
              parent_profit_vnd=130_000_000_000, operating_cash_flow_vnd=-20_000_000_000,
              equity_vnd=1_000_000_000_000, borrowings_vnd=300_000_000_000),
        _year(2025, revenue_vnd=1_331_000_000_000, gross_profit_vnd=400_000_000_000,
              parent_profit_vnd=140_000_000_000, operating_cash_flow_vnd=160_000_000_000,
              equity_vnd=1_000_000_000_000, borrowings_vnd=350_000_000_000),
    ],
}


def _write_config(root: Path, items: list[dict]) -> Path:
    path = root / "config" / history.CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"contract_version": history.CONTRACT_VERSION, "policy": history.POLICY, "items": items}),
        encoding="utf-8",
    )
    return path


def _plain_text(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


def test_shipped_config_is_commit_ready_and_every_company_renders():
    raw = SHIPPED_CONFIG.read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")
    items = history.load(SHIPPED_CONFIG)
    assert [item["ticker"] for item in items] == sorted({item["ticker"] for item in items})
    for item in items:
        assert "data-annual-history-card" in history.render_block(item)


def test_render_four_years_table_sentences_restated_and_sources():
    html = history.render_block(GOOD_ITEM)
    text = _plain_text(html)

    assert "data-annual-history-card" in html
    assert "Bốn năm gần đây" in text
    for label in (
        "Doanh thu",
        "Biên lãi gộp",
        "Lợi nhuận của cổ đông công ty mẹ",
        "Dòng tiền kinh doanh",
        "Nợ vay / vốn chủ sở hữu",
    ):
        assert label in text
    # Amounts in tỷ đồng
    assert "1.000" in text and "1.331" in text and "-20" in text
    # Ratios
    assert "25,0%" in text and "30,0%" in text and "20,0%" in text and "35,0%" in text
    # Restated year marked
    assert "điều chỉnh lại" in text
    # Responsive 360px scroll wrapper & sticky first column
    assert "overflow-x:auto" in html
    assert "position:sticky;left:0" in html
    # Every year links to its own source with page
    for y in GOOD_ITEM["years"]:
        assert f'href="{y["source_url"]}#page={y["page"]}"' in html
    # Exact 3 sentences: CAGR 10.0%, 2/4 weak OCF years (2023 below profit, 2024 negative), D/E +15pp (20.0% -> 35.0%)
    assert "Từ năm 2022 đến 2025, doanh thu tăng bình quân 10,0%/năm." in text
    assert "Có 2/4 năm dòng tiền kinh doanh thấp hơn lợi nhuận của cổ đông công ty mẹ hoặc âm, trong đó 1 năm âm." in text
    assert "Nợ vay / vốn chủ sở hữu tăng từ 20,0% năm 2022 lên 35,0% năm 2025." in text
    # No judging colors or buy/sell wording
    lower = html.lower()
    for word in ("red", "green", "orange", "amber", "yellow", "mua ngay", "nên mua", "nên bán", "khuyến nghị"):
        assert word not in lower
    assert history.render_block(None) == ""


@pytest.mark.parametrize("gross,sentence", [
    (332_750_000_000, None),                              # 25,0% -> 25,0%
    (399_299_999_999, None),                              # just under five points
    (399_300_000_000, "Biên lãi gộp tăng từ 25,0% năm 2022 lên 30,0% năm 2025."),
    (266_200_000_000, "Biên lãi gộp giảm từ 25,0% năm 2022 xuống 20,0% năm 2025."),
    (-66_550_000_000, "Biên lãi gộp giảm từ 25,0% năm 2022 xuống -5,0% năm 2025."),
    (None, None),
])
def test_gross_margin_change_is_said_from_five_points(gross, sentence):
    years = [*GOOD_ITEM["years"][:-1], {**GOOD_ITEM["years"][-1], "gross_profit_vnd": gross}]
    html = history.render_block({**GOOD_ITEM, "years": years})
    assert (sentence in html) if sentence else ("Biên lãi gộp tăng" not in html and "Biên lãi gộp giảm" not in html)


def test_cash_and_profit_are_added_up_and_the_industry_note_needs_a_weak_year():
    total = "Cộng cả 4 năm: dòng tiền kinh doanh"
    note = "Công ty bất động sản thường chi tiền"
    plain = history.render_block(GOOD_ITEM)
    assert total in plain and note not in plain
    assert note in history.render_block(GOOD_ITEM, "Bất động sản")
    assert "nhà thầu xây dựng" in history.render_block(GOOD_ITEM, "Xây dựng và Vật liệu")
    assert history.render_block(GOOD_ITEM, "Bán lẻ") == plain
    strong = {**GOOD_ITEM, "years": [
        {**y, "operating_cash_flow_vnd": abs(y["parent_profit_vnd"]) + 1} for y in GOOD_ITEM["years"]]}
    assert note not in history.render_block(strong, "Bất động sản")
    missing = {**GOOD_ITEM, "years": [{**GOOD_ITEM["years"][0], "operating_cash_flow_vnd": None}, *GOOD_ITEM["years"][1:]]}
    assert "Cộng cả" not in history.render_block(missing)


def test_negative_cash_years_are_counted_and_a_large_minority_share_is_named():
    def text(**last):
        return history.render_block({**GOOD_ITEM, "years": [*GOOD_ITEM["years"][:-1], {**GOOD_ITEM["years"][-1], **last}]})

    assert "hoặc âm, trong đó" in text(operating_cash_flow_vnd=-1_000_000_000)
    equity = GOOD_ITEM["years"][-1]["equity_vnd"]
    assert "25,0% vốn chủ sở hữu thuộc về cổ đông khác" in text(minority_vnd=equity // 4)
    assert "thuộc về cổ đông khác" not in text(minority_vnd=equity // 4 - 1)
    assert "thuộc về cổ đông khác" not in text(minority_vnd=None)


@pytest.mark.parametrize("n_years,expected_title", [(3, "Ba năm gần đây"), (5, "Năm năm gần đây"), (6, "Sáu năm gần đây")])
def test_title_follows_year_count(n_years, expected_title):
    item = {
        "ticker": "ZZT",
        "checked_on": "2026-12-01",
        "years": [_year(2020 + i) for i in range(n_years)],
    }
    history.validate_item(item)
    assert expected_title in _plain_text(history.render_block(item))


def test_null_dash_and_omitted_sentences_and_exact_10pp_threshold():
    item = {
        "ticker": "ZZN",
        "checked_on": "2026-12-01",
        "years": [
            _year(2022, revenue_vnd=0, gross_profit_vnd=None, parent_profit_vnd=None,
                  operating_cash_flow_vnd=None, borrowings_vnd=200_000_000_000, equity_vnd=1_000_000_000_000),
            _year(2023, revenue_vnd=None, gross_profit_vnd=None, parent_profit_vnd=50_000_000_000,
                  operating_cash_flow_vnd=60_000_000_000, borrowings_vnd=250_000_000_000, equity_vnd=1_000_000_000_000),
            _year(2024, revenue_vnd=500_000_000_000, gross_profit_vnd=100_000_000_000,
                  parent_profit_vnd=None, operating_cash_flow_vnd=None,
                  borrowings_vnd=299_000_000_000, equity_vnd=1_000_000_000_000),  # +9.9pp -> NO debt sentence
        ],
    }
    text = _plain_text(history.render_block(history.validate_item(item)))
    assert "–" in text
    assert "doanh thu tăng bình quân" not in text
    assert "Nợ vay / vốn chủ sở hữu tăng" not in text
    assert "Nợ vay / vốn chủ sở hữu giảm" not in text
    assert "Trong cả 1 năm có số liệu, dòng tiền kinh doanh đều không âm và không thấp hơn lợi nhuận của cổ đông công ty mẹ." in text

    # Exact -10.0pp drop MUST trigger sentence.
    drop = copy.deepcopy(item)
    drop["years"][2]["borrowings_vnd"] = 100_000_000_000
    text_drop = _plain_text(history.render_block(history.validate_item(drop)))
    assert "Nợ vay / vốn chủ sở hữu giảm từ 20,0% năm 2022 xuống 10,0% năm 2024." in text_drop


def test_leap_year_feb_month_ends_allowed_and_changed_fye_refused():
    leap = {
        "ticker": "ZZL",
        "checked_on": "2026-12-01",
        "years": [
            _year(2023, period_end="2023-02-28"),
            _year(2024, period_end="2024-02-29"),
            _year(2025, period_end="2025-02-28"),
        ],
    }
    assert history.validate_item(leap)["ticker"] == "ZZL"

    changed_fye = copy.deepcopy(GOOD_ITEM)
    changed_fye["years"][2]["period_end"] = "2024-09-30"
    with pytest.raises(ValueError, match="twelve months apart"):
        history.validate_item(changed_fye)


@pytest.mark.parametrize(
    "mutator",
    [
        lambda d: d["years"].pop(),  #Wait - 3 years still ok; pop twice tested below
    ],
)
def test_three_years_valid(mutator):
    item = copy.deepcopy(GOOD_ITEM)
    mutator(item)
    assert len(history.validate_item(item)["years"]) == 3


@pytest.mark.parametrize(
    "description,mutate",
    [
        ("2 years", lambda d: d.__setitem__("years", d["years"][:2])),
        ("7 years", lambda d: d.__setitem__("years", [_year(2019 + i) for i in range(7)])),
        ("non-consecutive", lambda d: d["years"][3].__setitem__("fiscal_year", 2026)),
        ("descending", lambda d: d.__setitem__("years", list(reversed(d["years"])))),
        ("mixed scope", lambda d: d["years"][1].__setitem__("scope", "SEPARATE")),
        ("period of another year", lambda d: d["years"][0].__setitem__("period_end", "2019-12-31")),
        ("gross_profit > revenue", lambda d: d["years"][0].__setitem__("gross_profit_vnd", 1_000_000_000_001)),
        ("negative borrowings", lambda d: d["years"][0].__setitem__("borrowings_vnd", -1)),
        ("negative revenue", lambda d: d["years"][0].__setitem__("revenue_vnd", -1)),
        ("only 2 non-null amounts", lambda d: d["years"][0].update(
            gross_profit_vnd=None, parent_profit_vnd=None, operating_cash_flow_vnd=None,
            equity_vnd=None, minority_vnd=None
        )),
        ("float amount", lambda d: d["years"][0].__setitem__("revenue_vnd", 100.0)),
        ("bool amount", lambda d: d["years"][0].__setitem__("borrowings_vnd", True)),
        ("restated not bool", lambda d: d["years"][0].__setitem__("restated", 1)),
        ("bad url", lambda d: d["years"][0].__setitem__("source_url", "http://example.test/a.pdf")),
        ("page 0", lambda d: d["years"][0].__setitem__("page", 0)),
        ("page bool", lambda d: d["years"][0].__setitem__("page", True)),
        ("period_end after checked_on", lambda d: d.__setitem__("checked_on", "2024-12-31")),
        ("extra key", lambda d: d.__setitem__("extra", 1)),
        ("bad year key", lambda d: d["years"][0].__setitem__("extra", 1)),
    ],
)
def test_validate_rejects_invalid_history(tmp_path, description, mutate):
    bad = copy.deepcopy(GOOD_ITEM)
    mutate(bad)
    with pytest.raises(ValueError):
        history.load(_write_config(tmp_path, [bad]))


def test_future_session_hidden_and_broken_file_fail_soft(tmp_path):
    assert history.by_ticker([GOOD_ITEM], "2026-11-27") == {}
    assert list(history.by_ticker([GOOD_ITEM], "2026-11-28")) == ["ZZ1"]  # read over the weekend
    assert history.load_for_session(tmp_path / "missing", SESSION) == {}
    broken = tmp_path / "config" / history.CONFIG
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("{broken", encoding="utf-8")
    assert history.load_for_session(tmp_path, SESSION) == {}


def test_html_escaping_and_unsafe_url():
    item = copy.deepcopy(GOOD_ITEM)
    item["years"][0]["source_url"] = "https://example.test/r.pdf?a=1&b=2"
    item["years"][1]["source_url"] = "javascript:alert(1)"
    html = history.render_block(item)
    assert "https://example.test/r.pdf?a=1&amp;b=2#page=" in html
    assert "javascript:" not in html


def _csv_row(ticker: str, checked_on: str, y: dict) -> list[str]:
    return [
        ticker,
        checked_on,
        str(y["fiscal_year"]),
        y["period_end"],
        y["scope"],
        "" if y["revenue_vnd"] is None else str(y["revenue_vnd"]),
        "" if y["gross_profit_vnd"] is None else str(y["gross_profit_vnd"]),
        "" if y["parent_profit_vnd"] is None else str(y["parent_profit_vnd"]),
        "" if y["operating_cash_flow_vnd"] is None else str(y["operating_cash_flow_vnd"]),
        "" if y["equity_vnd"] is None else str(y["equity_vnd"]),
        "" if y["minority_vnd"] is None else str(y["minority_vnd"]),
        "" if y["borrowings_vnd"] is None else str(y["borrowings_vnd"]),
        "true" if y["restated"] else "false",
        y["source_url"],
        str(y["page"]),
    ]


def test_builder_comma_csv_all_or_nothing_lf_and_sorted(tmp_path, capsys):
    rows = []
    # ZZB (valid, 3 years, out of order in CSV)
    for fy in (2025, 2023, 2024):
        rows.append(_csv_row("ZZB", "2026-12-01", _year(fy, scope="SEPARATE", minority_vnd=None)))
    # ZZA (valid, 4 years, listed after ZZB)
    for y in GOOD_ITEM["years"]:
        rows.append(_csv_row("ZZA", "2026-12-01", y))
    # ZZC (changed fiscal year end in one row -> whole ticker refused)
    for fy in (2022, 2023, 2024):
        end = "2024-09-30" if fy == 2024 else f"{fy}-12-31"
        rows.append(_csv_row("ZZC", "2026-12-01", _year(fy, period_end=end)))
    # ZZD (mixed scope -> whole ticker refused)
    for fy in (2022, 2023, 2024):
        sc = "SEPARATE" if fy == 2023 else "CONSOLIDATED"
        rows.append(_csv_row("ZZD", "2026-12-01", _year(fy, scope=sc)))

    csv_path = tmp_path / "history.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(list(builder.REQUIRED_COLUMNS))
        writer.writerows(rows)

    out_path = tmp_path / "out" / history.CONFIG
    rc = builder.main([str(csv_path), "--output", str(out_path)])
    assert rc == 0

    stdout = capsys.readouterr().out
    assert "REFUSED ZZC:" in stdout and "twelve months apart" in stdout
    assert "REFUSED ZZD:" in stdout and "Mixed scope" in stdout

    raw_bytes = out_path.read_bytes()
    assert b"\r\n" not in raw_bytes
    text = raw_bytes.decode("utf-8")
    item_lines = [line for line in text.splitlines() if line.startswith('    {"ticker":')]
    assert len(item_lines) == 2
    assert '"ticker": "ZZA"' in item_lines[0]
    assert '"ticker": "ZZB"' in item_lines[1]

    loaded = history.load(out_path)
    assert [item["ticker"] for item in loaded] == ["ZZA", "ZZB"]
    assert [y["fiscal_year"] for y in loaded[1]["years"]] == [2023, 2024, 2025]
    assert loaded[1]["years"][0]["minority_vnd"] is None


def test_mount_directly_after_revenue_breakdown_and_public_isolation(tmp_path):
    from test_private_owner_surface import _make_runtime_fixture, _materialize

    # 1. AST isolation: only private_owner_surface.py and its builder may import reviewed_annual_history.
    importers: set[str] = set()
    for folder in ("stocklookup_core", "tools"):
        for path in (REPO_ROOT / folder).rglob("*.py"):
            if path.name == "reviewed_annual_history.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any("reviewed_annual_history" in a.name for a in node.names):
                    importers.add(path.relative_to(REPO_ROOT).as_posix())
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    names = [a.name for a in node.names]
                    if "reviewed_annual_history" in mod or "reviewed_annual_history" in names:
                        importers.add(path.relative_to(REPO_ROOT).as_posix())
    assert importers == {
        "stocklookup_core/decision/private_owner_surface.py",
        "tools/build_reviewed_annual_history.py",
    }

    # 2. Direct placement after "Doanh thu đến từ đâu".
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
    assert html.index("data-revenue-breakdown-card") < html.index("data-annual-history-card")
    years = GOOD_ITEM["years"]
    span = f"{years[0]['fiscal_year']}–{years[-1]['fiscal_year']}"
    summary = html.split("<summary")[-1].split("</summary>")[0]
    assert span in summary
    assert "Lợi nhuận của cổ đông công ty mẹ" in summary
    assert "tỷ đồng" in summary

    # 3. Full private materialization writes card only locally; public web_dir untouched.
    runtime, web, output, operation = _make_runtime_fixture(tmp_path, session=SESSION)
    (web / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _write_config(repo, [GOOD_ITEM])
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
    assert "Bốn năm gần đây" in (output / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    assert {p.relative_to(web): p.read_bytes() for p in web.rglob("*") if p.is_file()} == before_web


def test_summary_every_field_rounding_integer_comparisons_and_pure():
    item_copy = copy.deepcopy(GOOD_ITEM)
    got = history.summary(item_copy)
    assert item_copy == GOOD_ITEM
    assert set(got) == {
        "first_year",
        "last_year",
        "years",
        "revenue_cagr",
        "revenue_up_years",
        "revenue_compared_years",
        "profit_years",
        "profit_known_years",
        "cash_flow_positive_years",
        "cash_flow_known_years",
        "debt_to_equity_first",
        "debt_to_equity_last",
    }
    assert got == {
        "first_year": 2022,
        "last_year": 2025,
        "years": 4,
        "revenue_cagr": 0.1,
        "revenue_up_years": 3,
        "revenue_compared_years": 3,
        "profit_years": 4,
        "profit_known_years": 4,
        "cash_flow_positive_years": 3,
        "cash_flow_known_years": 4,
        "debt_to_equity_first": 0.2,
        "debt_to_equity_last": 0.35,
    }

    # Rounding to 6 decimals, exact integer comparisons (equal revenue, zero profit/OCF/borrowings,
    # and +1 VND difference beyond float64 53-bit precision).
    big = 10**18
    precise = {
        "ticker": "ZZP",
        "checked_on": "2026-12-01",
        "years": [
            _year(2023, revenue_vnd=100, gross_profit_vnd=20, parent_profit_vnd=0,
                  operating_cash_flow_vnd=0, equity_vnd=300, minority_vnd=0, borrowings_vnd=100),
            _year(2024, revenue_vnd=big, gross_profit_vnd=None, parent_profit_vnd=-1,
                  operating_cash_flow_vnd=1, equity_vnd=300, minority_vnd=0, borrowings_vnd=0),
            _year(2025, revenue_vnd=big + 1, gross_profit_vnd=None, parent_profit_vnd=1,
                  operating_cash_flow_vnd=-1, equity_vnd=300, minority_vnd=0, borrowings_vnd=200),
        ],
    }
    assert history.summary(precise) == {
        "first_year": 2023,
        "last_year": 2025,
        "years": 3,
        "revenue_cagr": round(((big + 1) / 100) ** 0.5 - 1, 6),
        "revenue_up_years": 2,
        "revenue_compared_years": 2,
        "profit_years": 1,
        "profit_known_years": 3,
        "cash_flow_positive_years": 1,
        "cash_flow_known_years": 3,
        "debt_to_equity_first": 0.333333,
        "debt_to_equity_last": 0.666667,
    }

    # Equal revenue is NOT counted as rising; zero borrowings gives 0.0.
    flat = {
        "ticker": "ZZF",
        "checked_on": "2026-12-01",
        "years": [
            _year(2023, revenue_vnd=500, gross_profit_vnd=None, borrowings_vnd=0, equity_vnd=100, minority_vnd=0),
            _year(2024, revenue_vnd=500, gross_profit_vnd=None, borrowings_vnd=0, equity_vnd=100, minority_vnd=0),
            _year(2025, revenue_vnd=500, gross_profit_vnd=None, borrowings_vnd=0, equity_vnd=100, minority_vnd=0),
        ],
    }
    flat_summary = history.summary(flat)
    assert flat_summary["revenue_cagr"] == 0.0
    assert flat_summary["revenue_up_years"] == 0
    assert flat_summary["revenue_compared_years"] == 2
    assert flat_summary["debt_to_equity_first"] == 0.0
    assert flat_summary["debt_to_equity_last"] == 0.0


def test_summary_missing_values_zero_revenue_and_negative_equity():
    missing_and_neg = {
        "ticker": "ZZM",
        "checked_on": "2026-12-01",
        "years": [
            _year(2022, revenue_vnd=100, gross_profit_vnd=None, parent_profit_vnd=None,
                  operating_cash_flow_vnd=None, equity_vnd=-50, minority_vnd=-60, borrowings_vnd=80),
            _year(2023, revenue_vnd=None, gross_profit_vnd=None, parent_profit_vnd=10,
                  operating_cash_flow_vnd=-5, equity_vnd=100, minority_vnd=0, borrowings_vnd=20),
            _year(2024, revenue_vnd=200, gross_profit_vnd=None, parent_profit_vnd=None,
                  operating_cash_flow_vnd=50, equity_vnd=0, minority_vnd=0, borrowings_vnd=40),
        ],
    }
    assert history.summary(missing_and_neg) == {
        "first_year": 2022,
        "last_year": 2024,
        "years": 3,
        "revenue_cagr": round((200 / 100) ** 0.5 - 1, 6),
        "revenue_up_years": 0,
        "revenue_compared_years": 0,
        "profit_years": 1,
        "profit_known_years": 1,
        "cash_flow_positive_years": 1,
        "cash_flow_known_years": 2,
        "debt_to_equity_first": None,
        "debt_to_equity_last": None,
    }

    # Missing borrowings / missing equity also yield null debt_to_equity.
    missing_debt = copy.deepcopy(missing_and_neg)
    missing_debt["years"][0]["equity_vnd"] = 100
    missing_debt["years"][0]["minority_vnd"] = 0
    missing_debt["years"][0]["borrowings_vnd"] = None
    missing_debt["years"][2]["equity_vnd"] = None
    missing_debt["years"][2]["borrowings_vnd"] = 40
    md_summary = history.summary(missing_debt)
    assert md_summary["debt_to_equity_first"] is None
    assert md_summary["debt_to_equity_last"] is None

    # First year zero revenue -> revenue_cagr is null, consecutive pairs still compared.
    zero_first = {
        "ticker": "ZZ0",
        "checked_on": "2026-12-01",
        "years": [
            _year(2023, revenue_vnd=0, gross_profit_vnd=0),
            _year(2024, revenue_vnd=100, gross_profit_vnd=10),
            _year(2025, revenue_vnd=200, gross_profit_vnd=20),
        ],
    }
    zf_summary = history.summary(zero_first)
    assert zf_summary["revenue_cagr"] is None
    assert zf_summary["revenue_up_years"] == 2
    assert zf_summary["revenue_compared_years"] == 2

    # Last year zero revenue -> revenue_cagr is null.
    zero_last = {
        "ticker": "ZZZ",
        "checked_on": "2026-12-01",
        "years": [
            _year(2023, revenue_vnd=200, gross_profit_vnd=20),
            _year(2024, revenue_vnd=100, gross_profit_vnd=10),
            _year(2025, revenue_vnd=0, gross_profit_vnd=0),
        ],
    }
    zl_summary = history.summary(zero_last)
    assert zl_summary["revenue_cagr"] is None
    assert zl_summary["revenue_up_years"] == 0
    assert zl_summary["revenue_compared_years"] == 2


def test_attach_summaries_session_malformed_and_preserves_other_keys(tmp_path):
    _write_config(tmp_path, [GOOD_ITEM])

    def _make_payload() -> dict:
        return {
            "contract_version": "private_local_valuation_index/v1",
            "rows": [
                {"ticker": "ZZ1", "company_name": "Mẫu Một", "metrics": {"pb": {"value": 1.2}}, "row_warnings": ["W1"]},
                {"ticker": "ZZ2", "metrics": {"pb": {"value": 2.3}}, "row_warnings": []},
                {"ticker": "ZZ9", "metrics": {}, "row_warnings": []},
            ],
        }

    # Session more than a weekend before checked_on (2026-12-01) -> nothing attached.
    before_payload = _make_payload()
    before_snapshot = copy.deepcopy(before_payload)
    assert history.attach_summaries(before_payload, history.load_for_session(tmp_path, "2026-11-27")) == 0
    assert before_payload == before_snapshot

    # Session on checked_on -> attaches only to ZZ1; no other key or row modified.
    payload = _make_payload()
    original_rows = copy.deepcopy(payload["rows"])
    assert history.attach_summaries(payload, history.load_for_session(tmp_path, "2026-12-01")) == 1
    assert payload["rows"][0]["annual_history"] == history.summary(GOOD_ITEM)
    row0_without_history = {k: v for k, v in payload["rows"][0].items() if k != "annual_history"}
    assert row0_without_history == original_rows[0]
    assert payload["rows"][1] == original_rows[1]
    assert payload["rows"][2] == original_rows[2]

    # Malformed items raise in summary() and leave rows untouched in attach_summaries().
    malformed = copy.deepcopy(GOOD_ITEM)
    malformed["ticker"] = "ZZ2"
    malformed["years"][1]["scope"] = "SEPARATE"
    with pytest.raises(ValueError):
        history.summary(malformed)

    mixed_payload = _make_payload()
    mixed_original = copy.deepcopy(mixed_payload["rows"])
    mixed_map = {
        "ZZ1": GOOD_ITEM,
        "ZZ2": malformed,
        "ZZ9": {"bad": True},
    }
    assert history.attach_summaries(mixed_payload, mixed_map) == 1
    assert mixed_payload["rows"][0]["annual_history"] == history.summary(GOOD_ITEM)
    assert mixed_payload["rows"][1] == mixed_original[1]
    assert mixed_payload["rows"][2] == mixed_original[2]

    # Malformed container inputs are harmless no-ops.
    assert history.attach_summaries(None, {"ZZ1": GOOD_ITEM}) == 0
    assert history.attach_summaries({"rows": "bad"}, {"ZZ1": GOOD_ITEM}) == 0
    assert history.attach_summaries({"rows": [None, {"ticker": 123}]}, {"ZZ1": GOOD_ITEM}) == 0
    assert history.attach_summaries(_make_payload(), None) == 0


def test_summary_only_in_private_build_not_public_or_ai_handoff(tmp_path, monkeypatch):
    from stocklookup_core.decision import private_local_valuation_index as lvi
    from test_private_owner_surface import _make_runtime_fixture, _materialize

    runtime, web, output, operation = _make_runtime_fixture(tmp_path, session=SESSION)
    (web / "investment-workspace.html").write_text(
        f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _write_config(repo, [GOOD_ITEM])

    def _fake_lvi(*_args, **_kwargs):
        return {
            "contract_version": "private_local_valuation_index/v1",
            "status": "AVAILABLE",
            "publication_surface": "LOCAL",
            "session": SESSION,
            "source": {},
            "ticker_count": 2,
            "coverage": {},
            "rows": [
                {"ticker": "ZZ1", "metrics": {"pb": {"value": 1.2}}, "row_warnings": []},
                {"ticker": "ZZ9", "metrics": {}, "row_warnings": []},
            ],
        }

    monkeypatch.setattr(lvi, "build_local_valuation_index", _fake_lvi)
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

    # Private local valuation index carries the exact summary on ZZ1 only.
    lvi_data = json.loads((output / "data/local_valuation_index.json").read_text(encoding="utf-8"))
    by_t = {r["ticker"]: r for r in lvi_data["rows"]}
    assert by_t["ZZ1"]["annual_history"] == history.summary(GOOD_ITEM)
    assert "annual_history" not in by_t["ZZ9"]
    assert '"annual_history"' in (output / "data/local_valuation_index.js").read_text(encoding="utf-8")

    # Public outputs (web, runtime) and AI handoff (operation bundle + brief) do not contain "annual_history".
    assert {p.relative_to(web): p.read_bytes() for p in web.rglob("*") if p.is_file()} == before_web
    for folder in (web, runtime, operation):
        for path in folder.rglob("*"):
            if path.is_file():
                assert "annual_history" not in path.read_text(encoding="utf-8", errors="ignore"), str(path)

    for rel in (
        "data/private_owner_brief.json",
        "data/current_decision_cockpit.json",
        "data/vowner_research_screen.json",
        "data/vowner_fundamental_trends.json",
    ):
        target = output / rel
        assert target.is_file(), rel
        assert "annual_history" not in target.read_text(encoding="utf-8"), rel

    for path in (output / "data/workspace_detail").rglob("*.json"):
        assert "annual_history" not in path.read_text(encoding="utf-8"), str(path)

    # Public output and AI handoff source modules do not reference "annual_history".
    for rel in (
        "stocklookup_core/decision/dashboard_release_publisher.py",
        "stocklookup_core/decision/workspace_public_read_model.py",
        "stocklookup_core/decision/investment_decision_workspace_projection.py",
        "stocklookup_core/decision/screener_master_projection.py",
        "stocklookup_core/decision/dashboard_home_summary.py",
        "stocklookup_core/decision/ai_research_session_delivery.py",
        "stocklookup_core/decision/current_research_ai_handoff_packet.py",
        "stocklookup_core/decision/human_ai_decision_evidence_packet.py",
        "stocklookup_core/decision/daily_research_session_operations.py",
    ):
        assert "annual_history" not in (REPO_ROOT / rel).read_text(encoding="utf-8"), rel


def test_small_losses_other_year_ends_and_negative_parent_equity():
    assert history._billions(-41_000_000) == "-0,04"
    assert history._billions(-1_000_000) == "0,00"
    assert history._ratio_pct(-1, 10_000) == "0,0%"
    assert history._billions(-141_000_000) == "-0,1"
    item = copy.deepcopy(GOOD_ITEM)
    for year in item["years"]:
        year["period_end"] = f"{year['fiscal_year']}-06-30"
    item["years"][0].update(equity_vnd=-300, minority_vnd=200)
    html = history.render_block(history.validate_item(item))
    assert "đến 30/06/" in html
    assert "đến 31/12" not in history.render_block(GOOD_ITEM)
