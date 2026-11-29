"""Offline import arithmetic, evidence identity and fail-closed regressions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import openpyxl
import pytest

from stocklookup_core.financial.vietstock_owner_export_import import (
    TIER, derive_research_facts, import_exports, parse_export,
)
from stocklookup_core.research.conditional_investment_case import _accept_structured_row

SAMPLE = Path("C:/Projects/StockLookup/data-landing/vietstock-owner-exports/HPG_corporate_2024-2026_consolidated_20261129-164644.xlsx")
PAT = "Lợi nhuận sau thuế của cổ đông của Công ty mẹ"
REVENUE = "3. Doanh thu thuần về bán hàng và cung cấp dịch vụ"


def workbook(path, periods, values, *, tickers=None, scope=None, unit="1 VND", bank=False, extra=()):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "KẾT QUẢ KINH DOANH"
    n = len(periods)
    for row in [
        ["BÁO CÁO TÀI CHÍNH - Thông tư 49/2014" if bank else "BÁO CÁO TÀI CHÍNH"],
        ["Ngày cập nhật: 29/11/2026", "Đơn vị tính: " + unit],
        ["Mã CK", None, *(tickers or ["AAA"] * n)],
        ["Kỳ/năm", None, *periods],
        ["Trạng thái hợp nhất", None, *(scope or ["Hợp nhất"] * n)],
        ["Trạng thái kiểm toán", None, *["Kiểm toán" if p.startswith("Năm") else "Chưa kiểm toán" for p in periods]],
        ["Công ty kiểm toán", None, *["Auditor"] * n],
        ["Ý kiến kiểm toán", None, *["Chấp nhận toàn phần"] * n],
        ["Ngày công bố báo cáo", None, *["01-11-2026"] * n],
        ["Ngày ký kiểm toán", None, *[None] * n],
        ["KẾT QUẢ KINH DOANH", "MS"],
        ["I. Thu nhập lãi thuần (1-2)" if bank else REVENUE, "10", *[v * 10 for v in values]],
        ["XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)" if bank else PAT, None, *values],
        *extra,
    ]:
        sheet.append(row)
    book.save(path)
    book.close()
    return path


def fact(rows, metric, ticker="AAA", scope="Hợp nhất"):
    return next(f for f in derive_research_facts(rows)["facts"] if f["metric"] == metric and f["ticker"] == ticker and f["consolidation"] == scope)


@pytest.mark.skipif(not SAMPLE.exists(), reason="Owner sample is not present")
def test_hpg_golden_and_balances():
    manifest = SAMPLE.parent / "MANIFEST.jsonl"
    entry = next(json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if json.loads(line)["file"] == SAMPLE.name)
    rows = parse_export(SAMPLE, expected_sha256=entry["sha256"])
    parent = fact(rows, "parent_profit_after_tax_ttm", "HPG")
    rec = parent["reconciliation"]
    assert parent["value"] == 15_453_174_006_223 + 23_582_361_859_679 - 11_589_090_380_691 == 27_446_445_485_211
    assert rec["standalone_quarters"]["value"] == 27_443_356_306_335
    assert rec["diff"] == rec["implied_audit_adjustment"] == 3_089_178_876
    assert rec["bridge_fy_audited"]
    assert {r["period_kind"] for r in rows} >= {"Q1", "Q4", "FY", "6M", "9M"}
    assert len(rows) > 4000  # Regression for the false A1:J4 dimensions.
    facts = derive_research_facts(rows)["facts"]
    for metric in ("net_revenue_ttm", "profit_before_tax_ttm", "operating_cash_flow_ttm", "total_equity", "parent_equity", "total_assets", "cash_and_equivalents", "borrowings_and_finance_leases"):
        assert next(f for f in facts if f["metric"] == metric)["status"] == "RESEARCH_USABLE", metric
    assert all(f["tier"] == TIER and f["pit_eligible"] is False for f in facts)
    assert fact(rows, "EPS_TTM_WEIGHTED_AVG", "HPG")["value"] is None
    assert not any(f["metric"] == "EPS_TTM_PROXY_CURRENT_SHARES" for f in facts)


def test_multi_ticker_and_existing_normalized_long_contract(tmp_path):
    path = workbook(tmp_path / "multi.xlsx", ["Năm/2025", "9 tháng/2026", "9 tháng/2025"] * 2,
                    [1000, 620, 480, 3000, 900, 800], tickers=["AAA"] * 3 + ["BBB"] * 3)
    rows = parse_export(path)
    assert fact(rows, "parent_profit_after_tax_ttm")["value"] == 1140
    assert fact(rows, "parent_profit_after_tax_ttm", "BBB")["value"] == 3100
    for n, row in enumerate(rows, 1):
        cell, rejected = _accept_structured_row(n, {k: "" if v is None else str(v) for k, v in row.items()})
        assert rejected is None
        assert cell["ticker"] == row["ticker"]
        assert cell["value"] == row["value"]
        assert row["vendor_disclosure_date"] == "01-11-2026"
        assert row["vendor_data_updated"] == "29/11/2026"


def test_bank_template_and_gap(tmp_path):
    path = workbook(tmp_path / "bank.xlsx", ["Quý 4/2025", "Quý 1/2026", "Quý 3/2026"], [100, 110, 130], bank=True)
    rows = parse_export(path)
    assert {r["statement_family"] for r in rows} == {"bank"}
    f = fact(rows, "parent_profit_after_tax_ttm")
    assert f["status"] == "BLOCKED"
    assert "ERR_GAP_QUARTER" in f["reason_codes"]
    assert fact(rows, "net_revenue_ttm")["value"] is None  # Bank interest is not corporate revenue.


def test_standalone_fallback_and_audited_preference(tmp_path):
    periods = ["Quý 4/2025", "Quý 1/2026", "Quý 2/2026", "Quý 3/2026"]
    rows = parse_export(workbook(tmp_path / "quarters.xlsx", periods, [100, 110, 120, 130]))
    assert fact(rows, "parent_profit_after_tax_ttm")["value"] == 460
    assert fact(rows, "parent_profit_after_tax_ttm")["method"] == "SUM_FOUR_REPORTED_STANDALONE_QUARTERS"
    rows = parse_export(workbook(tmp_path / "both.xlsx", periods + ["Năm/2025", "9 tháng/2026", "9 tháng/2025"], [100, 110, 120, 130, 800, 360, 690]))
    f = fact(rows, "parent_profit_after_tax_ttm")
    assert f["value"] == 470
    assert f["reconciliation"]["diff"] == 10


def test_restatement_kept_and_cross_file_combination(tmp_path):
    first = workbook(tmp_path / "first.xlsx", ["Năm/2025", "9 tháng/2025"], [1000, 480])
    second = workbook(tmp_path / "second.xlsx", ["9 tháng/2026"], [620])
    manifests = import_exports([second, first], tmp_path / "out")
    combined = manifests[-1]
    folder = tmp_path / "out" / combined["snapshot_sha256"]
    facts = [json.loads(line) for line in (folder / "research_facts.jsonl").read_text(encoding="utf-8").splitlines()]
    assert next(f for f in facts if f["metric"] == "parent_profit_after_tax_ttm")["value"] == 1140
    assert manifests == import_exports([first, second, first], tmp_path / "out")
    changed = workbook(tmp_path / "revision.xlsx", ["9 tháng/2026"], [600])
    rows = parse_export(first) + parse_export(second) + parse_export(changed)
    derived = derive_research_facts(rows)
    assert any(c["values"] == [600, 620] for c in derived["conflicts"])
    f = fact(rows, "parent_profit_after_tax_ttm")
    assert f["value"] is None and f["reason_codes"] == ["CONFLICTING_RESTATEMENT"]


@pytest.mark.parametrize("unit,expected", [("1 VNĐ", "1 VND"), ("Nghìn VND", "1.000 VND"), ("Triệu VND", "1.000.000 VND"), ("1,000,000 VND", "1.000.000 VND"), ("1 USD", "USD")])
def test_explicit_units(tmp_path, unit, expected):
    rows = parse_export(workbook(tmp_path / "units.xlsx", ["Năm/2025"], [123], unit=unit))
    assert {r["unit"] for r in rows} == {expected}
    assert fact(rows, "parent_profit_after_tax_ttm")["value"] == 123


@pytest.mark.parametrize("unit,period,scope,reason", [
    ("VND billions?", "Năm/2025", "Hợp nhất", "UNKNOWN_UNIT"),
    ("1 VND", "15 tháng/2025", "Hợp nhất", "ERR_NONSTANDARD_PERIOD_LENGTH"),
    ("1 VND", "Năm/2025", "Unknown", "UNKNOWN_SCOPE"),
])
def test_unknowns_retained_but_blocked(tmp_path, unit, period, scope, reason):
    rows = parse_export(workbook(tmp_path / "unknown.xlsx", [period], [123], unit=unit, scope=[scope]))
    assert next(r for r in rows if r["item"] == PAT)["value"] == 123
    assert reason in fact(rows, "parent_profit_after_tax_ttm", scope=scope)["reason_codes"]


def test_scope_mismatch_does_not_splice(tmp_path):
    rows = parse_export(workbook(tmp_path / "scope.xlsx", ["Năm/2025", "9 tháng/2026", "9 tháng/2025"],
                                 [1000, 620, 480], scope=["Riêng", "Hợp nhất", "Hợp nhất"]))
    f = fact(rows, "parent_profit_after_tax_ttm")
    assert f["value"] is None
    assert "ERR_SCOPE_MISMATCH" in f["reconciliation"]["bridge"]["reason_codes"]


def test_exact_xml_numbers_reject_fraction_and_formula(tmp_path):
    path = workbook(tmp_path / "exact.xlsx", ["Năm/2025"], [1], extra=[
        [PAT, None, 2], [PAT, None, 1.25], [PAT, None, "=1+2"],
    ])
    # Exercise lexical precision beyond IEEE-754: do not route through float.
    with zipfile.ZipFile(path) as source:
        files = {name: source.read(name) for name in source.namelist()}
    files["xl/worksheets/sheet1.xml"] = files["xl/worksheets/sheet1.xml"].replace(b'<v>2</v>', b'<v>90071992547409931234567890.0</v>')
    with zipfile.ZipFile(path, "w") as dest:
        for name, content in files.items():
            dest.writestr(name, content)
    rows = parse_export(path)
    assert any(r["value"] == 90071992547409931234567890 for r in rows)
    assert any("VALUE_NOT_EXACT_INTEGER" in r["reason_codes"] for r in rows)
    assert any("FORMULA_NOT_SOURCE_VALUE" in r["reason_codes"] for r in rows)
    with pytest.raises(ValueError, match="SOURCE_SHA256_MISMATCH"):
        parse_export(path, expected_sha256="0" * 64)


def test_immutable_idempotency_rename_and_cli(tmp_path):
    path = workbook(tmp_path / "source.xlsx", ["Năm/2025"], [1000])
    out = tmp_path / "out"
    first = import_exports([path], out)
    renamed = tmp_path / "renamed.xlsx"
    renamed.write_bytes(path.read_bytes())
    assert first == import_exports([renamed], out)
    folder = out / hashlib.sha256(path.read_bytes()).hexdigest()
    rows_raw = (folder / "observations.jsonl").read_bytes()
    assert hashlib.sha256(rows_raw).hexdigest() == first[0]["rows_sha256"]
    result = subprocess.run([sys.executable, "tools/import_vietstock_owner_export.py", str(path), "--output-root", str(out)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["imports"] == first
    (folder / "research_facts.jsonl").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="IMMUTABLE_OUTPUT_CONFLICT"):
        import_exports([path], out)
    assert (folder / "observations.jsonl").read_bytes() == rows_raw
