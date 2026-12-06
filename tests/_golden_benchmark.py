"""Golden financial benchmark v1: schema validator and engine-observation comparator.

The benchmark (``tests/fixtures/golden_benchmark/golden_benchmark_v1.json``) holds expected values
read from 19 retained official filings by two independent readers and adjudicated by footing. It is a
protected baseline: this module may only check it, never adjust it. Numerics are compared with
``Decimal`` in base units (VND, shares, VND/share, percent of par); floats are refused so binary
rounding can never decide a verdict. Acceptance is every record ``PASS``; there is no aggregate
percentage bar.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

BENCHMARK_PATH = Path(__file__).resolve().parent / "fixtures" / "golden_benchmark" / "golden_benchmark_v1.json"
OBSERVATION_SCHEMA = "golden_benchmark_observations/v1"

VALUE_STATES = {"PRINTED", "PRINTED_DASH", "NOT_PRINTED", "NOT_APPLICABLE"}
VALUE_KINDS = {"NUMERIC", "IDENTIFIER", "TEXT"}
VERIFICATION_STATUSES = {
    "DUAL_READ_AGREE", "DUAL_CONFIRMED_ABSENT", "ADJUDICATED_BY_FOOTING",
    "SCHEMA_CORRECTED_DERIVED_CATEGORY_SEPARATED", "SCHEMA_CORRECTED_CITED_PAGE_EXCERPT_ONLY",
}
DOCUMENT_ROLES = {"primary", "self_prepared", "restatement"}
ABSENT_BEHAVIOURS = {"MUST_BE_NULL_OR_UNAVAILABLE_NEVER_A_NUMBER", "NULL_OR_ZERO_WITH_DASH_PROVENANCE"}
# Fixed before any engine evaluation (program verification rules): never widened to pass.
UNIT_TOLERANCE = {
    "VND": {"kind": "RELATIVE", "max_relative_error": Decimal("0.001")},
    "SHARES": {"kind": "EXACT"},
    "VND_PER_SHARE": {"kind": "ABSOLUTE", "max_absolute_error": Decimal("0.5")},
    "PERCENT_OF_PAR": {"kind": "EXACT"},
}
_INT = re.compile(r"-?\d+")
_SHA = re.compile(r"[0-9a-f]{64}")


def file_sha256(path: Path) -> str:
    """SHA-256 of the LF-normalized bytes (checkout line endings never change identity)."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load(path: Path = BENCHMARK_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _decimal(value, *, label):
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(f"{label}:FLOAT_OR_BOOL_REFUSED")
    if isinstance(value, (int, Decimal)):
        return Decimal(value)
    if isinstance(value, str):
        try:
            return Decimal(value)
        except InvalidOperation as exc:
            raise ValueError(f"{label}:NOT_A_DECIMAL") from exc
    raise TypeError(f"{label}:UNSUPPORTED_TYPE:{type(value).__name__}")


def _collapse(text: str) -> str:
    return " ".join(str(text).split())


def validate(benchmark: dict) -> list[str]:
    """Return every schema/identity problem; an empty list means the benchmark is well-formed."""
    problems: list[str] = []
    if benchmark.get("schema_version") != "golden_benchmark_v1":
        problems.append("SCHEMA_VERSION")
    sources = {}
    for row in benchmark.get("source_files", []):
        if not _SHA.fullmatch(row.get("sha256", "")) or row.get("file") in sources:
            problems.append(f"SOURCE_FILE_ENTRY:{row.get('file')}")
        sources[row.get("file")] = row.get("sha256")
    seen = set()
    records = benchmark.get("records", [])
    for r in records:
        rid = r.get("record_id")
        p = lambda code: problems.append(f"{rid}:{code}")  # noqa: E731
        if rid in seen:
            p("DUPLICATE_RECORD_ID")
        seen.add(rid)
        # Record ids are the stable v0 keys (issuer|period|v0 field); v1 renamed only the field.
        if rid != f"{r.get('issuer')}|{r.get('period')}|{r.get('v0_field')}":
            p("RECORD_ID_NOT_ISSUER_PERIOD_V0_FIELD")
        src = r.get("source") or {}
        if src.get("file") not in sources or src.get("file_sha256") != sources.get(src.get("file")):
            p("SOURCE_FILE_HASH_UNBOUND")
        if src.get("document_role") not in DOCUMENT_ROLES:
            p("DOCUMENT_ROLE")
        if (r.get("verification") or {}).get("status") not in VERIFICATION_STATUSES:
            p("VERIFICATION_STATUS")
        if r.get("derived_form_category_basis") != "DERIVED_ISSUER_CLASSIFICATION_NOT_PRINTED":
            p("DERIVED_CATEGORY_NOT_SEPARATED")
        state, kind = r.get("value_state"), r.get("value_kind")
        if state not in VALUE_STATES or kind not in VALUE_KINDS:
            p("STATE_OR_KIND")
            continue
        if state == "PRINTED":
            if r.get("absence_reason") is not None or r.get("value_as_printed") in (None, ""):
                p("PRINTED_WITHOUT_PRINTED_VALUE")
            if kind == "NUMERIC":
                norm, unit = r.get("value_normalized"), r.get("unit")
                if not isinstance(norm, str) or not _INT.fullmatch(norm):
                    p("NUMERIC_NORMALIZED_NOT_INTEGER_STRING")
                    continue
                if unit not in UNIT_TOLERANCE:
                    p("UNIT")
                    continue
                scale = r.get("scale_factor")
                if isinstance(scale, bool) or not isinstance(scale, int) or scale < 1:
                    p("SCALE_FACTOR")
                    continue
                if r.get("value_base_unit") != str(int(norm) * scale):
                    p("BASE_UNIT_NOT_NORMALIZED_TIMES_SCALE")
                tol = r.get("tolerance") or {}
                expected_tol = UNIT_TOLERANCE[unit]
                if tol.get("kind") != expected_tol["kind"] or any(
                        # JSON stores the fixed tolerance as a number; compare its exact decimal text.
                        _decimal(repr(tol.get(k)) if isinstance(tol.get(k), float) else tol.get(k),
                                 label=f"{rid}:TOLERANCE") != v
                        for k, v in expected_tol.items() if k != "kind"):
                    p("TOLERANCE_NOT_THE_FIXED_UNIT_TOLERANCE")
            elif kind == "IDENTIFIER":
                if not isinstance(r.get("value_normalized"), str) or not r["value_normalized"].strip():
                    p("IDENTIFIER_NORMALIZED")
            elif not isinstance(r.get("value_normalized"), list) or not r["value_normalized"]:
                p("TEXT_NORMALIZED_NOT_A_LIST")
        else:
            if r.get("value_normalized") is not None or r.get("value_base_unit") is not None:
                p("ABSENT_STATE_CARRIES_A_VALUE")
            if r.get("expected_engine_behaviour") not in ABSENT_BEHAVIOURS:
                p("ABSENT_STATE_WITHOUT_ENGINE_BEHAVIOUR")
            if state == "NOT_PRINTED" and not r.get("absence_reason"):
                p("NOT_PRINTED_WITHOUT_REASON")
            if state == "PRINTED_DASH" and r.get("value_as_printed") != "-":
                p("DASH_NOT_PRINTED_AS_DASH")
    summary = benchmark.get("summary") or {}
    if summary.get("total_records") != len(records):
        problems.append("SUMMARY_TOTAL")
    for key, attr in (("by_value_state", "value_state"), ("by_value_kind", "value_kind")):
        if dict(Counter(r.get(attr) for r in records)) != summary.get(key):
            problems.append(f"SUMMARY_{key.upper()}")
    if dict(Counter((r.get("verification") or {}).get("status") for r in records)) != summary.get("by_verification_status"):
        problems.append("SUMMARY_BY_VERIFICATION_STATUS")
    return problems


def _verdict_printed(r: dict, obs: dict) -> str:
    value = obs.get("value")
    if value is None:
        return "FAIL_MISSING"
    kind = r["value_kind"]
    if kind == "IDENTIFIER":
        return "PASS" if isinstance(value, str) and _collapse(value) == _collapse(r["value_normalized"]) else "FAIL_VALUE"
    if kind == "TEXT":
        return "PASS" if isinstance(value, list) and sorted(map(_collapse, value)) == sorted(map(_collapse, r["value_normalized"])) else "FAIL_VALUE"
    actual = _decimal(value, label=r["record_id"])
    expected = Decimal(r["value_base_unit"])
    tol = UNIT_TOLERANCE[r["unit"]]
    if tol["kind"] == "EXACT":
        ok = actual == expected
    elif tol["kind"] == "ABSOLUTE":
        ok = abs(actual - expected) <= tol["max_absolute_error"]
    else:
        ok = abs(actual - expected) <= tol["max_relative_error"] * abs(expected)
    return "PASS" if ok else "FAIL_VALUE"


def _verdict_absent(r: dict, obs: dict | None) -> str:
    value = None if obs is None else obs.get("value")
    if value is None:
        return "PASS"
    if (r.get("expected_engine_behaviour") == "NULL_OR_ZERO_WITH_DASH_PROVENANCE"
            and obs.get("provenance") == "PRINTED_DASH"
            and not isinstance(value, (bool, float)) and _decimal(value, label=r["record_id"]) == 0):
        return "PASS"
    return "FAIL_FABRICATED"


def compare(benchmark: dict, observations: dict, *, benchmark_sha256: str) -> dict:
    """Compare engine observations (base units, record_id keyed) with the benchmark.

    Observation file: ``{"schema": OBSERVATION_SCHEMA, "benchmark_sha256": ..., "engine": {...},
    "observations": {record_id: {"value": ..., "source_file_sha256": ..., "provenance": ...}}}``.
    A value must name the exact source document it was read from.
    """
    if observations.get("schema") != OBSERVATION_SCHEMA:
        raise ValueError("OBSERVATION_SCHEMA")
    if observations.get("benchmark_sha256") != benchmark_sha256:
        raise ValueError("OBSERVATION_BENCHMARK_BINDING")
    rows = observations.get("observations") or {}
    records = {r["record_id"]: r for r in benchmark["records"]}
    unknown = sorted(set(rows) - set(records))
    if unknown:
        raise ValueError(f"OBSERVATION_UNKNOWN_RECORDS:{unknown[:5]}")
    verdicts = {}
    for rid, r in records.items():
        obs = rows.get(rid)
        if obs is not None and obs.get("value") is not None and obs.get("source_file_sha256") != r["source"]["file_sha256"]:
            verdicts[rid] = "FAIL_SOURCE_DOCUMENT"
        elif r["value_state"] == "PRINTED":
            verdicts[rid] = "FAIL_MISSING" if obs is None else _verdict_printed(r, obs)
        else:
            verdicts[rid] = _verdict_absent(r, obs)
    counts = Counter(verdicts.values())
    return {"verdicts": verdicts, "counts": dict(counts), "all_pass": set(counts) == {"PASS"},
            "failures": {k: v for k, v in verdicts.items() if v != "PASS"}}


def reference_observations(benchmark: dict, *, benchmark_sha256: str) -> dict:
    """Observations that reproduce the benchmark exactly (comparator self-check only)."""
    rows = {}
    for r in benchmark["records"]:
        if r["value_state"] != "PRINTED":
            continue
        value = r["value_base_unit"] if r["value_kind"] == "NUMERIC" else r["value_normalized"]
        rows[r["record_id"]] = {"value": value, "source_file_sha256": r["source"]["file_sha256"]}
    return {"schema": OBSERVATION_SCHEMA, "benchmark_sha256": benchmark_sha256,
            "engine": {"name": "REFERENCE_SELF_CHECK"}, "observations": rows}
