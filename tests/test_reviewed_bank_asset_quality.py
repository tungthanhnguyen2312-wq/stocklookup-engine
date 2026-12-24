import json
from pathlib import Path

import pytest

from stocklookup_core.decision import reviewed_bank_asset_quality as bank
from stocklookup_core.decision import reviewed_one_off_earnings as one_off
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.decision.private_owner_surface import _mount_reviewed_one_off_block

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / bank.CONFIG
SESSION = "2026-12-23"


def write_config(root, items):
    path = root / "config" / bank.CONFIG
    path.parent.mkdir(exist_ok=True)
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    data["items"] = items
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def reviewed_items():
    return [dict(row, review="TWO_INDEPENDENT_READINGS")
            for row in bank.load(CONFIG) if row["ticker"] in ("VCB", "STB")]


def test_real_config_reconciles_and_single_readings_hidden():
    items = bank.load(CONFIG)
    assert len(items) == 42
    for row in items:
        assert abs(row["customer_loans_vnd"] - sum(row[k] for k in bank.GROUPS)
                   - row["outside_groups_vnd"]) <= 2_000_000
        if row["review"] == "SINGLE_READING_RECONCILED":
            assert bank.summary([row], row["ticker"], SESSION) is None


@pytest.mark.parametrize("ticker,npl,group2,loans,allowance", [
    ("VCB", 12817585000000, 4994510000000, 1816093286000000, 31168107000000),
    ("STB", 51366515000000, 17710496000000, 700346512000000, 17890003000000),
])
def test_ratios(ticker, npl, group2, loans, allowance):
    result = bank.summary(reviewed_items(), ticker, SESSION)
    current = result["current"]
    assert current["npl_ratio"] == pytest.approx(npl / loans)
    assert current["group_2_ratio"] == pytest.approx(group2 / loans)
    assert current["coverage"] == pytest.approx(allowance / npl)
    assert result["previous"]["as_of_date"] == "2025-12-31"


def test_cutoff_and_rank():
    items = reviewed_items()
    assert bank.summary(items, "VCB", "2025-12-30") is None
    before = bank.summary(items, "VCB", "2026-11-04")
    assert before["current"]["as_of_date"] == "2025-12-31"
    assert before["previous"] is None
    on = bank.summary(items, "VCB", "2026-11-05")
    assert on["current"]["as_of_date"] == "2026-09-30"
    assert (on["rank"], on["count"]) == (1, 2)
    assert bank.summary(items, "STB", SESSION)["rank"] == 2
    items += [row for row in bank.load(CONFIG) if row["ticker"] == "BID"
              and row["review"] == "SINGLE_READING_RECONCILED"]
    assert bank.summary(items, "VCB", SESSION)["count"] == 2


def test_zero_npl(tmp_path):
    row = reviewed_items()[0]
    row.update(group_1_vnd=row["customer_loans_vnd"], group_2_vnd=0,
               group_3_vnd=0, group_4_vnd=0, group_5_vnd=0, outside_groups_vnd=0)
    result = bank.summary(bank.load(write_config(tmp_path, [row])), row["ticker"], SESSION)
    assert result["current"]["npl_ratio"] == 0
    assert result["current"]["coverage"] is None
    assert "dự phòng chưa đủ" not in bank.render_block(result)


@pytest.mark.parametrize("key,value", [
    ("extra", 1), ("source_url", "http://example.com"), ("source_sha256", "x" * 64),
    ("outside_groups_vnd", 3_000_000), ("group_1_vnd", True), ("page", 0),
    ("as_of_date", "2026-9-30"), ("review", "OTHER"),
])
def test_bad_input(tmp_path, key, value):
    item = dict(reviewed_items()[0], **{key: value})
    with pytest.raises(ValueError):
        bank.load(write_config(tmp_path, [item]))


def test_duplicate_and_missing_keys(tmp_path):
    row = reviewed_items()[0]
    with pytest.raises(ValueError):
        bank.load(write_config(tmp_path, [row, row]))
    path = write_config(tmp_path, [row])
    path.write_text(path.read_text(encoding="utf-8").replace('"page":', '"page": 1, "page":'), encoding="utf-8")
    with pytest.raises(ValueError):
        bank.load(path)
    del row["page"]
    with pytest.raises(ValueError):
        bank.load(write_config(tmp_path, [row]))


def test_html():
    result = bank.summary(reviewed_items(), "STB", SESSION)
    result["current"]["source_url"] = "https://example.com/?a=1&b=2"
    result["current"]["page"] = "<script>"
    html = bank.render_block(result)
    assert "a=1&amp;b=2" in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "30/09/2026" in html and "31/12/2025" in html
    assert "7,33%" in html and "700,3 nghìn tỷ đồng" in html
    assert "dự phòng chưa đủ bù nợ xấu" in html
    assert "Xếp thứ 2 trên 2 ngân hàng" in html
    assert "dự phòng chưa đủ" not in bank.render_block(bank.summary(reviewed_items(), "VCB", SESSION))


def test_mount_adds_bank_without_one_off_and_preserves_public(tmp_path):
    public = tmp_path / "public"
    local = tmp_path / "local"
    source = f'<html><body>{MOUNT_ANCHOR}</div></body></html>'
    for destination in (public, local):
        (destination / "assets/js").mkdir(parents=True)
        (destination / "investment-workspace.html").write_text(source, encoding="utf-8")
    item = one_off.load_reviewed_one_off_items(ROOT / "config" / one_off.CONFIG)[0]
    ticker = item["ticker"]
    groups = one_off.one_off_summary([item], ticker, SESSION)
    valuation = {"session": SESSION, "rows": [{"ticker": ticker, "earnings_quality": {
        "reviewed_one_off_items": groups}}, {"ticker": "OTHER"}]}

    def blocks():
        js = (local / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
        return json.loads(js.split("\n", 1)[0].removeprefix("const reviewedOneOffBlocks = ").removesuffix(";"))

    write_config(tmp_path, bank.load(CONFIG))
    _mount_reviewed_one_off_block(local, valuation, repo_root=tmp_path)
    before = blocks()
    write_config(tmp_path, reviewed_items())
    _mount_reviewed_one_off_block(local, valuation, repo_root=tmp_path)
    after = blocks()
    assert after[ticker] == before[ticker]
    assert "OTHER" not in after
    for symbol in ("VCB", "STB"):
        assert "Chất lượng nợ vay" in after[symbol]
    assert (public / "investment-workspace.html").read_text(encoding="utf-8") == source
    assert not (public / "assets/js/private-reviewed-one-off.js").exists()


def test_private_materialization_keeps_public_shell_unchanged(tmp_path):
    from test_private_owner_surface import _make_runtime_fixture, _materialize

    runtime, web, output, operation = _make_runtime_fixture(tmp_path, session=SESSION)
    page = web / "investment-workspace.html"
    page.write_text(f'<html><body>{MOUNT_ANCHOR}</div></body></html>', encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    write_config(repo, reviewed_items())
    before = {p.relative_to(web): p.read_bytes() for p in web.rglob("*") if p.is_file()}
    result = _materialize(session=SESSION, runtime_root=runtime, web_dir=web,
                          output_dir=output, operation_dir=operation, repo_root=repo,
                          explicit_held_tickers=["HPG"], ensure_runtime=False,
                          run_dashboard_tools=False)
    assert result["publication_surface"] == "LOCAL"
    assert "Chất lượng nợ vay" in (output / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    assert {p.relative_to(web): p.read_bytes() for p in web.rglob("*") if p.is_file()} == before


def credit_items():
    return [dict(row, review="TWO_INDEPENDENT_READINGS")
            for row in bank.load_credit_cost(ROOT / "config" / bank.CREDIT_CONFIG)
            if row["ticker"] in ("STB", "VCB")]


def write_credit_config(root, items):
    path = root / "config" / bank.CREDIT_CONFIG
    path.parent.mkdir(exist_ok=True)
    data = json.loads((ROOT / "config" / bank.CREDIT_CONFIG).read_text(encoding="utf-8"))
    data["items"] = items
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_credit_config_and_formation():
    rows = bank.load_credit_cost(ROOT / "config" / bank.CREDIT_CONFIG)
    assert len(rows) == 21
    assert all(row["review"] == "TWO_INDEPENDENT_READINGS" for row in rows)
    by_ticker = {row["ticker"]: row for row in rows}
    assert by_ticker["VCB"]["write_off_vnd"] == 0
    assert by_ticker["OCB"]["write_off_vnd"] is None
    assert by_ticker["EIB"]["write_off_vnd"] is None
    result = bank.summary(reviewed_items(), "STB", SESSION, credit_items())
    credit = result["credit_cost"]
    assert credit["new_npl"] == (51_366_515 - 40_136_758 + 15_574_777) * 1_000_000
    assert credit["new_npl_ratio"] == pytest.approx(26_804_534 / 626_392_336)
    assert credit["provision_burden"] == pytest.approx(12_847_652 / (12_847_652 + 5_893_421))
    assert credit["provision_burden_prior"] == pytest.approx(2_151_623 / (2_151_623 + 10_988_170))
    assert credit["casa"] == pytest.approx(credit["demand_deposits_vnd"] / credit["customer_deposits_vnd"])
    assert credit["casa_opening"] == pytest.approx(credit["demand_deposits_opening_vnd"] / credit["customer_deposits_opening_vnd"])
    assert credit["accrued_ratio"] == pytest.approx(credit["accrued_interest_vnd"] / result["current"]["customer_loans_vnd"])
    assert credit["accrued_ratio_opening"] == pytest.approx(credit["accrued_interest_opening_vnd"] / result["previous"]["customer_loans_vnd"])
    assert (credit["rank"], credit["count"]) == (2, 2)
    assert "4,28%" in bank.render_block(result)


@pytest.mark.parametrize("key,value", [
    ("extra", 1), ("write_off_vnd", True), ("write_off_vnd", -1),
    ("provision_expense_vnd", None), ("provision_expense_prior_vnd", -1),
    ("pbt_vnd", "0"), ("period_start", "2025-01-01"), ("period_end", "2026-9-30"),
    ("source_url", "http://example.com"), ("source_sha256", "x" * 64),
    ("pages", ""), ("review", "OTHER"), ("ticker", "stb"),
])
def test_credit_validation(tmp_path, key, value):
    item = dict(credit_items()[0], **{key: value})
    with pytest.raises(ValueError):
        bank.load_credit_cost(write_credit_config(tmp_path, [item]))


def test_credit_duplicate_and_missing_keys(tmp_path):
    item = credit_items()[0]
    with pytest.raises(ValueError):
        bank.load_credit_cost(write_credit_config(tmp_path, [item, item]))
    path = write_credit_config(tmp_path, [item])
    path.write_text(path.read_text(encoding="utf-8").replace('"pages":', '"pages": "1", "pages":'), encoding="utf-8")
    with pytest.raises(ValueError):
        bank.load_credit_cost(path)
    del item["pages"]
    with pytest.raises(ValueError):
        bank.load_credit_cost(write_credit_config(tmp_path, [item]))


def test_credit_null_zero_and_negative():
    items = reviewed_items()
    row = next(row for row in credit_items() if row["ticker"] == "STB")
    row["write_off_vnd"] = None
    result = bank.summary(items, "STB", SESSION, [row])
    assert result["credit_cost"]["new_npl"] is None
    assert result["credit_cost"]["rank"] is None
    assert "Báo cáo quý 3 không in số nợ đã xóa" in bank.render_block(result)
    row["write_off_vnd"] = 0
    assert bank.summary(items, "STB", SESSION, [row])["credit_cost"]["new_npl"] == 11_229_757_000_000
    for item in items:
        if item["ticker"] == "STB" and item["as_of_date"] == "2026-09-30":
            for key in bank.GROUPS[2:]:
                item[key] = 0
    credit = bank.summary(items, "STB", SESSION, [row])["credit_cost"]
    assert credit["new_npl"] == -40_136_758_000_000
    assert credit["new_npl_ratio"] < 0


def test_credit_denominators():
    items = reviewed_items()
    row = next(row for row in credit_items() if row["ticker"] == "STB")
    row.update(pbt_vnd=-row["provision_expense_vnd"], pbt_prior_vnd=-row["provision_expense_prior_vnd"]-1,
               customer_deposits_vnd=0, customer_deposits_opening_vnd=0)
    for item in items:
        if item["ticker"] == "STB":
            item["customer_loans_vnd"] = 0
    credit = bank.summary(items, "STB", SESSION, [row])["credit_cost"]
    for key in ("new_npl_ratio", "provision_burden", "provision_burden_prior", "casa", "casa_opening",
                "accrued_ratio", "accrued_ratio_opening"):
        assert credit[key] is None


def test_credit_gates_and_escaping():
    items, credits = reviewed_items(), credit_items()
    assert "credit_cost" not in bank.summary(items, "STB", "2026-11-04", credits)
    assert "credit_cost" in bank.summary(items, "STB", "2026-11-05", credits)
    for date in ("2025-12-31", "2026-09-30"):
        restricted = [dict(row, review="SINGLE_READING_RECONCILED") if row["as_of_date"] == date else row for row in items]
        assert "credit_cost" not in bank.summary(restricted, "STB", SESSION, credits)
    assert "credit_cost" not in bank.summary(items, "STB", SESSION, [dict(row, review="SINGLE_READING") for row in credits])
    result = bank.summary(items, "STB", SESSION, credits)
    result["credit_cost"].update(source_url="https://example.com/?a=1&b=2", pages='\"<script>')
    html = bank.render_block(result)
    assert "a=1&amp;b=2" in html and "&quot;&lt;script&gt;" in html
    assert "<script>" not in html


def test_credit_mount_missing_invalid_and_reviewed(tmp_path):
    local = tmp_path / "local"
    (local / "assets/js").mkdir(parents=True)
    (local / "investment-workspace.html").write_text(f'<html><body>{MOUNT_ANCHOR}</div></body></html>', encoding="utf-8")
    write_config(tmp_path, reviewed_items())
    valuation = {"session": SESSION, "rows": []}

    def mounted():
        _mount_reviewed_one_off_block(local, valuation, repo_root=tmp_path)
        return (local / "assets/js/private-reviewed-one-off.js").read_bytes()

    before = mounted()
    path = write_credit_config(tmp_path, [dict(credit_items()[0], review="OTHER")])
    assert mounted() == before
    write_credit_config(tmp_path, [dict(row, review="SINGLE_READING") for row in credit_items()])
    assert mounted() == before
    write_credit_config(tmp_path, credit_items())
    assert "4,28%" in mounted().decode("utf-8")
    path.unlink()
    assert mounted() == before
