"""Text-layer semantics, exact arithmetic, provenance, and fail-closed regressions."""
from __future__ import annotations

import hashlib
import json
import os
import unicodedata
from pathlib import Path

import pytest

from stocklookup_core.evidence.official_income_bridge_extraction import (
    annual_profit, bridge_profit, cross_check, extract_document, extract_page_text,
    parse_integer, parse_unit, read_fetch_log, run_batch,
)


def page(rows: str, *, family="CORPORATE", period="Q3", year=2026, unit="VND"):
    form = {"CORPORATE": "B02a-DN", "BANK": "B03/TCTD-HN", "SECURITIES": "B02-CTCK/HN"}[family]
    title = f"{form}\nBÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH HỢP NHẤT\n"
    if period == "Q3":
        header = f"Quý III năm {year}\nQuý III       Lũy kế từ đầu năm đến cuối quý này\nNăm {year}  Năm {year-1}  Năm {year}  Năm {year-1}\n"
        first = "01  Doanh thu  1.000  900  3.000  2.700\n"
    else:
        name = "Năm tài chính kết thúc ngày 31/12/" if period == "FY" else "06 tháng đầu năm "
        header = f"{name}{year}\nNăm {year}  Năm {year-1}\n"
        first = "01  Doanh thu  3.000  2.700\n"
    return title + header + f"Đơn vị: {unit}\n" + first + rows


def parse(text, **kwargs):
    return extract_page_text(text, year=kwargs.pop("year", 2026), period=kwargs.pop("period", "Q3"),
                             document_sha256="a" * 64, page=8, **kwargs)


CORP_ROWS = (
    "60  Lợi nhuận sau thuế thu nhập doanh nghiệp  110  90  400  300\n"
    "61  Lợi nhuận sau thuế của cổ đông của công ty mẹ  100  80  350  280\n"
    "62  Lợi nhuận sau thuế của cổ đông không kiểm soát  10  10  50  20\n"
)


def test_corporate_four_columns_cells_and_provenance():
    result = parse(page(CORP_ROWS, unit="triệu đồng"))
    assert result["status"] == "EXTRACTED"
    assert result["family"] == "CORPORATE"
    assert result["parent_pat"] == {"quarter_current": 100000000, "quarter_prior": 80000000,
                                    "ytd_current": 350000000, "ytd_prior": 280000000}
    cell = next(c for c in result["cells"] if c["metric"] == "parent_pat")
    assert (cell["document_sha256"], cell["page"], cell["printed_line_code"], cell["raw_text"]) == ("a" * 64, 8, "61", "100")
    assert cell["scope"] == "Hợp nhất" and cell["extraction_method"] == "TEXT_LAYER"
    assert "Năm 2026" in cell["column_header"] and "công ty mẹ" in cell["label_text"]


@pytest.mark.parametrize("unit,scale", [("VND", 1), ("đồng", 1), ("nghìn đồng", 1000), ("triệu VND", 1000000)])
def test_printed_unit(unit, scale):
    assert parse_unit("Đơn vị: " + unit)["scale"] == scale


@pytest.mark.parametrize("unit", ["", "USD", "VND / triệu đồng"])
def test_no_unit_guess(unit):
    assert parse(page(CORP_ROWS, unit=unit))["status"] == "NEEDS_SECOND_READER"


@pytest.mark.parametrize("raw,value", [("1.234.567", 1234567), ("1,234,567", 1234567), ("(123.456)", -123456), ("-", 0), ("-120", -120)])
def test_integer(raw, value):
    assert parse_integer(raw) == value


@pytest.mark.parametrize("raw", ["1 .234", "1.23", "1,234.567", "12s.456", "", "?", "1 234"])
def test_garbled_numbers(raw):
    with pytest.raises(ValueError):
        parse_integer(raw)


def test_bank_printed_parent_and_fallback_T7():
    # T7 parent earnings excludes NCI. EPS/share arithmetic is outside this module.
    rows = ("XIII  Lợi nhuận sau thuế  105  105  10.500.000  105\n"
            "XIV  Lợi ích cổ đông không kiểm soát  5  5  500.000  5\n")
    result = parse(page(rows, family="BANK", unit="triệu đồng"))
    assert result["parent_pat"]["ytd_current"] == 10000000000000
    assert result["parent_method"] == "TOTAL_PAT_MINUS_NCI"
    direct = parse(page(rows + "XV  Lợi nhuận sau thuế của cổ đông Ngân hàng mẹ  100  100  10.000.000  100\n", family="BANK", unit="triệu đồng"))
    assert direct["parent_pat"] == result["parent_pat"]
    assert direct["parent_method"] == "DIRECT_PRINTED_PARENT"


def test_securities_200_minus_203_never_201():
    rows = ("200  Lợi nhuận sau thuế  110  90  400  300\n"
            "201  Lợi nhuận đã thực hiện  1  2  3  4\n"
            "203  Lợi nhuận phân bổ cho cổ đông không kiểm soát  10  10  50  20\n")
    result = parse(page(rows, family="SECURITIES"))
    assert result["status"] == "EXTRACTED"
    assert result["parent_pat"]["ytd_current"] == 350
    assert {c["printed_line_code"] for c in result["cells"]} == {"200", "203"}
    missing_nci = parse(page(rows.replace("203", "202"), family="SECURITIES"))
    assert missing_nci["parent_pat"] == {}


def test_bank_allocation_identity_is_not_ignored_when_parent_is_printed():
    # A direct line can be read without total/NCI, but when both are printed
    # the independent allocation identity must also be checked.
    rows = ("XIII  Lợi nhuận sau thuế  110  90  400  300\n"
            "XIV  Lợi ích cổ đông không kiểm soát  10  10  50  20\n"
            "XV  Lợi nhuận sau thuế của cổ đông Ngân hàng mẹ  100  80  349  280\n")
    assert parse(page(rows, family="BANK"))["status"] == "BLOCKED"


def test_pat_allocation_failure_blocked():
    result = parse(page(CORP_ROWS.replace("350", "349")))
    assert result["status"] == "BLOCKED" and "PAT_ALLOCATION_IDENTITY:ytd_current" in result["reasons"]


@pytest.mark.parametrize("transform", [
    lambda s: s.replace("công ty mẹ", "c6ng ty mg"),
    lambda s: s.replace("350", "3s0"),
    lambda s: s.replace("Năm 2026  Năm 2025", "Năm 2025  Năm 2026"),
    lambda s: s + CORP_ROWS,
    lambda s: s.replace("HỢP NHẤT", "RIÊNG"),
    lambda s: s.replace("Lũy kế từ đầu năm đến cuối quý này", "Quý III"),
])
def test_ambiguity_never_emits_cells_or_value(transform):
    result = parse(transform(page(CORP_ROWS)))
    assert result["status"] == "NEEDS_SECOND_READER"
    assert result["parent_pat"] == {} and result["cells"] == []


def report(current, prior=0, quarter=None):
    values = {"ytd_current": current, "ytd_prior": prior}
    if quarter is not None:
        values.update(quarter_current=quarter, quarter_prior=quarter)
    return {"status": "EXTRACTED", "parent_pat": values, "unit": {"scale": 1}, "family": "CORPORATE"}


def complete_reports():
    return {"2025": report(1000), "2025-Q3": report(700, quarter=300),
            "2026-Q3": report(900, 700, 400), "2025-H1": report(400), "2026-H1": report(500, 300)}


def test_cross_checks_restatement_latest_vintage_wins_T3():
    reports = complete_reports()
    reports["2026-Q3"]["parent_pat"]["ytd_prior"] = 680
    reports["2026-H1"]["parent_pat"]["ytd_prior"] = 280
    result = cross_check("SYNTH", reports, year=2026)
    assert result["restated"] is True and result["ttm_parent_profit_vnd"] == 1220
    assert result["checks"][0]["selected_column"] == "ytd_prior"
    # T3 arithmetic: restated Q1 selected, audited remainder fixed. No EPS logic.
    assert bridge_profit(135 + 180 + 200 + 220, 190, 135)["ttm_parent_profit_vnd"] == 790


def test_h1_identity_failure_blocks_ticker():
    reports = complete_reports()
    reports["2026-H1"] = report(501)
    result = cross_check("SYNTH", reports, year=2026)
    assert result["status"] == "BLOCKED" and result["ttm_parent_profit_vnd"] is None
    assert any("IDENTITY_FAILED" in r for r in result["reasons"])


def test_latest_comparative_identity_is_checked_even_when_originals_match():
    reports = complete_reports()
    reports["2026-Q3"]["parent_pat"]["quarter_prior"] = 399
    result = cross_check("SYNTH", reports, year=2026)
    assert result["status"] == "BLOCKED"
    assert any("LATEST_COMPARATIVE" in reason for reason in result["reasons"])


@pytest.mark.parametrize("period,year", [("FY", 2025), ("H1", 2026)])
def test_two_column_statement(period, year):
    rows = ("60  Lợi nhuận sau thuế thu nhập doanh nghiệp  400  300\n"
            "61  Lợi nhuận sau thuế của cổ đông của công ty mẹ  350  280\n"
            "62  Lợi nhuận sau thuế của cổ đông không kiểm soát  50  20\n")
    result = parse(page(rows, period=period, year=year, unit="nghìn đồng"), period=period, year=year)
    assert result["status"] == "EXTRACTED" and result["parent_pat"]["ytd_current"] == 350000


def test_calendar_and_group_order_are_not_assumed_from_filename():
    text = page(CORP_ROWS)
    swapped = text.replace("Quý III       Lũy kế từ đầu năm đến cuối quý này",
                           "Lũy kế từ đầu năm đến cuối quý này       Quý III")
    assert parse(swapped)["parent_pat"] == {}
    stub = text.replace("Quý III năm 2026", "Quý III năm 2026 cho kỳ kế toán từ ngày 01/07/2026 đến ngày 30/09/2026")
    assert parse(stub)["reasons"] == ["ERR_NONSTANDARD_PERIOD_LENGTH"]


def test_missing_independent_check_not_silently_passed():
    reports = complete_reports()
    del reports["2025-Q3"]
    result = cross_check("SYNTH", reports, year=2026)
    assert result["status"] == "BLOCKED"
    assert result["checks"][0]["status"] == "UNAVAILABLE"


def test_arithmetic_spec_T1_T2_T6_T8():
    assert bridge_profit(1000, 620, 480)["ttm_parent_profit_vnd"] == 1140  # T1
    assert annual_profit(990)["ttm_parent_profit_vnd"] == 990  # T2 audited FY is TTM
    assert annual_profit(None)["status"] == "BLOCKED"
    reports = complete_reports()
    reports["2025"] = report(990)
    reports["2025-Q3"] = report(750, quarter=350)
    reports["2026-Q3"]["parent_pat"].update(ytd_prior=750, quarter_prior=350)
    reports["2026-H1"]["parent_pat"]["ytd_prior"] = 400
    checked = cross_check("SYNTH", reports, year=2026)
    q4 = next(c for c in checked["checks"] if c["check"] == "FY_MINUS_LATEST_9M_IMPLIED_Q4")["implied_q4_vnd"]
    assert checked["status"] == "READY_RESEARCH" and q4 == 240 and q4 - 280 == -40
    assert bridge_profit(800, 450, 350)["ttm_parent_profit_vnd"] == 900  # T6 identity, fiscal extraction unsupported
    assert bridge_profit(800, 450, 350, standard_period=False)["status"] == "BLOCKED"
    assert bridge_profit(None, 130, None) == {"status": "BLOCKED", "ttm_parent_profit_vnd": None,
                                            "reasons": ["ERR_GAP_QUARTER"]}  # T8


def test_document_second_reader_image_and_no_value(tmp_path):
    fitz = pytest.importorskip("pymupdf")
    path = tmp_path / "scan.pdf"
    with fitz.open() as doc:
        doc.new_page()
        doc.save(path)
    result = extract_document(path, year=2026, period="Q3", scratch=tmp_path / "out")
    assert result["status"] == "NEEDS_SECOND_READER" and not result["parent_pat"]
    assert all((tmp_path / "out" / p).is_file() for p in result["page_image_paths"])


def test_batch_content_addressed_reproducible_and_provenance_mismatch(tmp_path):
    fitz = pytest.importorskip("pymupdf")
    inputs = tmp_path / "input"
    inputs.mkdir()
    path = inputs / "SYNTH_2026-Q3.pdf"
    with fitz.open() as doc:
        doc.new_page()
        doc.save(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (inputs / "fetch_log.txt").write_text(f"OK SYNTH 2026-Q3 {path.stat().st_size} {digest} https://mirror.example/issuer.pdf\n")
    output = tmp_path / "out"
    a = run_batch(inputs, output, tickers=("SYNTH",))
    b = run_batch(inputs, output, tickers=("SYNTH",))
    assert a == b and hashlib.sha256((output / a["rows_file"]).read_bytes()).hexdigest() == a["rows_sha256"]
    rows = [json.loads(line) for line in (output / a["rows_file"]).read_text(encoding="utf-8").splitlines()]
    source = rows[0]["reports"]["2026-Q3"]["provenance"]
    assert source["retrieval_host"] == "mirror.example" and source["source_class"] == "OFFICIAL_ISSUER_DOCUMENT"
    path.write_bytes(path.read_bytes() + b"tampered")
    c = run_batch(inputs, output, tickers=("SYNTH",))
    row = json.loads((output / c["rows_file"]).read_text(encoding="utf-8"))
    assert row["reports"]["2026-Q3"]["reasons"] == ["FETCH_LOG_PROVENANCE_MISMATCH"]


def test_complete_pdf_batch_and_audited_annual_mode(tmp_path):
    """Exercise actual text-layer extraction through persisted TTM and FY rows."""
    fitz = pytest.importorskip("pymupdf")
    inputs = tmp_path / "input"
    inputs.mkdir()
    specs = {"2025": [1000, 900], "2025-H1": [400, 300], "2026-H1": [500, 400],
             "2025-Q3": [300, 200, 700, 500], "2026-Q3": [400, 300, 900, 700]}
    log = []
    for key, parents in specs.items():
        body = "60  Lợi nhuận sau thuế thu nhập doanh nghiệp  " + "  ".join(str(p + 10) for p in parents) + "\n"
        body += "61  Lợi nhuận sau thuế của cổ đông của công ty mẹ  " + "  ".join(map(str, parents)) + "\n"
        body += "62  Lợi nhuận sau thuế của cổ đông không kiểm soát  " + "  ".join("10" for _ in parents) + "\n"
        text = page(body, period=key[5:] if "-" in key else "FY", year=int(key[:4]))
        text = "".join(c for c in unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D")) if not unicodedata.combining(c))
        path = inputs / f"SYNTH_{key}.pdf"
        with fitz.open() as doc:
            p = doc.new_page()
            p.insert_text((20, 30), text, fontname="cour", fontsize=7)
            doc.save(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        log.append(f"OK SYNTH {key} {path.stat().st_size} {digest} https://mirror.example/SYNTH_{key}_Kiemtoan_Hopnhat.pdf")
    (inputs / "fetch_log.txt").write_text("\n".join(log) + "\n")
    out = tmp_path / "out"
    manifest = run_batch(inputs, out, tickers=("SYNTH",))
    row = json.loads((out / manifest["rows_file"]).read_text(encoding="utf-8"))
    assert row["status"] == "READY_RESEARCH" and row["ttm_parent_profit_vnd"] == 1200
    assert row["restated"] is False
    annual_manifest = run_batch(inputs, out / "annual", tickers=("SYNTH",), annual_year=2025)
    annual = json.loads((out / "annual" / annual_manifest["rows_file"]).read_text(encoding="utf-8"))
    assert annual["ttm_parent_profit_vnd"] == 1000 and annual["method"] == "OFFICIAL_AUDITED_FY"
    assert len(annual["reports"]) == 1 and annual["status"] == "READY_RESEARCH"


RETAINED = Path(os.environ.get("STOCKLOOKUP_BRIDGE_PDF_INPUT", "T:/StockLookup/scratch/vietstock-mirror-20261124"))


def test_retained_hpg_golden_withholds_unreadable_bytes(tmp_path):
    """These exact retained HPG bytes cannot support a numeric golden assertion.

    FY2025 is scanned; Q3 2026 contains OCR-like garbled labels and numbers.
    Pin their hashes and fail-closed outcome instead of making up text-layer facts.
    A reviewed numeric golden requires a readable source or separate reader lane.
    """
    log = RETAINED / "fetch_log.txt"
    if not log.is_file() or not all((RETAINED / f"HPG_{key}.pdf").is_file() for key in ("2025", "2026-Q3")):
        pytest.skip("retained HPG input absent")
    records = read_fetch_log(log)
    expected = {"2025": "f38c5f75becf7d3f145d27183eec81f119fd4f75e378b983a2763ddc3f7e0c07",
                "2026-Q3": "2ad37ccd3812a3bc021b61da1ef50df8d63dc065b08e2a8e0c32cb4bc9a6675e"}
    for key in ("2025", "2026-Q3"):
        path = RETAINED / f"HPG_{key}.pdf"
        result = extract_document(path, year=int(key[:4]), period="Q3" if "Q3" in key else "FY", scratch=tmp_path)
        assert result["document_sha256"] == records[path.name]["retained_sha256"]
        assert result["document_sha256"] == expected[key]
        assert result["status"] == "NEEDS_SECOND_READER"
        assert result["parent_pat"] == {} and result["cells"] == []


def test_retained_gvr_quarter_ytd_values_and_allocation_golden(tmp_path):
    path = RETAINED / "GVR_2026-Q3.pdf"
    if not path.is_file():
        pytest.skip("retained readable GVR PDF absent")
    result = extract_document(path, year=2026, period="Q3", scratch=tmp_path)
    assert result["status"] == "EXTRACTED"
    assert result["document_sha256"] == "6ddd91b52009a674270b7bcedc4385b0db6d1f4e657fcff2e91583f710367ba9"
    assert result["page"] == 10
    assert result["parent_pat"] == {"quarter_current": 3335908976179, "quarter_prior": 1897263225431,
                                    "ytd_current": 7749816750974, "ytd_prior": 4624151129152}
    cells = {(c["metric"], c["key"]): c["parsed_value"] for c in result["cells"]}
    for key in result["parent_pat"]:
        assert cells["total_pat", key] == cells["parent_pat", key] + cells["nci", key]
