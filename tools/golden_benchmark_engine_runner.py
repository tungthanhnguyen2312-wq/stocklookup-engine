"""Offline Phase 2 engine observation runner for the golden financial benchmark.

Reads each retained source filing named by the benchmark (bytes verified against the
benchmark's SHA-256), builds the page text from the document itself (positioned TSV OCR under
the ``official_financial_ocr_table_evidence`` contract where a cache exists, else the native
text layer), runs the generic statement-line/note observers and writes
``golden_benchmark_observations/v1``.  Expected values are never read as engine input: the
benchmark supplies only the query (document, field, period) and the protected comparison.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

from stocklookup_core.financial import statement_line_observations as lines  # noqa: E402

ENGINE_SOURCES = (
    "stocklookup_core/financial/statement_line_observations.py",
    "stocklookup_core/financial/statement_note_observations.py",
    "tools/golden_benchmark_engine_runner.py",
    "stocklookup_core/financial/official_financial_ocr_table_evidence.py",
)


def engine_source_identity() -> str:
    """SHA-256 over the LF-normalized engine sources: committed observations must match them."""
    digest = hashlib.sha256()
    for rel in ENGINE_SOURCES:
        path = REPO / rel
        digest.update(rel.encode() + b"\0")
        digest.update(path.read_bytes().replace(b"\r\n", b"\n") if path.is_file() else b"<absent>")
    return digest.hexdigest()


PERIOD_KIND = {"FY": lines.PERIOD_ANNUAL, "Q": lines.PERIOD_QUARTER, "9M": lines.PERIOD_YEAR_TO_DATE}
INSTANT_FIELDS = {"total_equity", "non_controlling_interest", "equity_parent", "issued_shares",
                  "treasury_shares", "outstanding_shares"}


def period_kind(period: str, field_name: str) -> str:
    if "RESTATED" in period:
        return lines.PERIOD_RESTATED_INSTANT if field_name in INSTANT_FIELDS else lines.PERIOD_RESTATED_ANNUAL
    if field_name in INSTANT_FIELDS:
        return lines.PERIOD_INSTANT
    if period.startswith("FY"):
        return lines.PERIOD_ANNUAL
    if period.startswith("9M"):
        return lines.PERIOD_YEAR_TO_DATE
    return lines.PERIOD_QUARTER


def document_pages(path: Path, ocr_cache: Path | None) -> dict[int, str]:
    import fitz
    with fitz.open(path) as doc:
        pages = {i + 1: doc[i].get_text("text") for i in range(doc.page_count)}
    cache = ocr_cache / f"{path.name}.json" if ocr_cache else None
    if cache and cache.is_file():
        for number, materialization in json.loads(cache.read_text(encoding="utf-8"))["pages"].items():
            for page in materialization["pages"]:
                if page.get("ocr_derived_text_evidence"):
                    pages[int(number)] = "\n".join(lines.ocr_page_lines(page))
    return pages


def run(benchmark: dict, *, sources: Path, ocr_cache: Path | None, benchmark_sha256: str) -> dict:
    by_file: dict[str, list[dict]] = {}
    for r in benchmark["records"]:
        by_file.setdefault(r["source"]["file"], []).append(r)
    observations, diagnostics = {}, {}
    try:
        from stocklookup_core.financial import statement_note_observations as notes
    except ImportError:
        notes = None
    for name, records in sorted(by_file.items()):
        path = sources / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != records[0]["source"]["file_sha256"]:
            raise SystemExit(f"SOURCE_HASH_MISMATCH:{name}")
        pages = document_pages(path, ocr_cache)
        family = lines.recognize_form_family(pages.values())
        statements = lines.classify_statement_pages(pages)
        diagnostics[name] = {"family": family, "statement_pages": statements}
        for r in records:
            kind = period_kind(r["period"], r["field"])
            obs = lines.observe_statement_field(pages, field_name=r["field"], period_kind=kind,
                                                family=family, statement_pages=statements)
            if obs is None and notes is not None:
                obs = notes.observe_note_field(pages, field_name=r["field"], period=r["period"], family=family)
            if obs is None:
                continue
            row = {"value": obs.value, "source_file_sha256": digest, "provenance": obs.provenance,
                   "page": obs.page, "evidence": obs.evidence[:300]}
            observations[r["record_id"]] = row
    return {"schema": "golden_benchmark_observations/v1", "benchmark_sha256": benchmark_sha256,
            "engine": {"name": "statement_line_observations", "contract": lines.CONTRACT_VERSION,
                       "source_identity": engine_source_identity(),
                       "page_text": "positioned TSV OCR (official_financial_ocr_table_evidence contract) else native text"},
            "observations": observations, "diagnostics": diagnostics}


def main() -> int:
    import _golden_benchmark as gb
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", type=Path, required=True)
    ap.add_argument("--ocr-cache", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--pass-baseline", type=Path, help="write the sorted PASS record ids (regression baseline)")
    a = ap.parse_args()
    bench = gb.load()
    sha = gb.file_sha256(gb.BENCHMARK_PATH)
    result = run(bench, sources=a.sources, ocr_cache=a.ocr_cache, benchmark_sha256=sha)
    a.out.write_text(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    cmp = gb.compare(bench, result, benchmark_sha256=sha)
    print(json.dumps(cmp["counts"], sort_keys=True))
    if a.pass_baseline:
        a.pass_baseline.write_text(json.dumps({"benchmark_sha256": sha, "engine_source_identity": engine_source_identity(),
                                               "pass_record_ids": sorted(k for k, v in cmp["verdicts"].items() if v == "PASS")},
                                              indent=1) + "\n", encoding="utf-8")
    by_field = Counter((rid.split("|")[2], v) for rid, v in cmp["verdicts"].items())
    if a.report:
        a.report.write_text(json.dumps({"counts": cmp["counts"], "failures": cmp["failures"],
                                        "by_field": {f"{k[0]}:{k[1]}": n for k, n in sorted(by_field.items())}},
                                       ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
