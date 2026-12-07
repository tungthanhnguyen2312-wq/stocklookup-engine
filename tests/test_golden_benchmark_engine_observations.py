"""Phase 2-B: committed engine observations against the protected golden benchmark.

The observations are produced offline by ``tools/golden_benchmark_engine_runner.py`` from the 19
retained filings (not in CI).  CI checks that they are bound to the protected benchmark and to the
current engine source, that the engine never emits a wrong or fabricated value, and that no record
that once passed regresses.  Phase 2 exit is every record ``PASS``; the open records are listed in
``docs/internal/PHASE2B_ENGINE_OBSERVATIONS_20261206.md``.
"""
from __future__ import annotations

import json
from pathlib import Path

import _golden_benchmark as gb

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "golden_benchmark"
OBSERVATIONS = FIXTURES / "golden_benchmark_observations_v1.json"
PASS_BASELINE = FIXTURES / "golden_benchmark_pass_baseline_v1.json"
REPO = Path(__file__).resolve().parents[1]


def _observations() -> dict:
    return json.loads(OBSERVATIONS.read_text(encoding="utf-8"))


def _compare() -> dict:
    return gb.compare(gb.load(), _observations(), benchmark_sha256=gb.file_sha256(gb.BENCHMARK_PATH))


def test_observations_are_bound_to_the_protected_benchmark_and_current_engine_source():
    obs = _observations()
    assert obs["schema"] == gb.OBSERVATION_SCHEMA
    assert obs["benchmark_sha256"] == gb.file_sha256(gb.BENCHMARK_PATH)
    from tools.golden_benchmark_engine_runner import engine_source_identity
    assert obs["engine"]["source_identity"] == engine_source_identity(), (
        "engine source changed: rerun tools/golden_benchmark_engine_runner.py offline and commit the observations")


def test_engine_never_emits_a_wrong_fabricated_or_unbound_value():
    verdicts = _compare()["verdicts"]
    bad = {rid: v for rid, v in verdicts.items() if v in {"FAIL_VALUE", "FAIL_FABRICATED", "FAIL_SOURCE_DOCUMENT"}}
    assert bad == {}


def test_no_passing_record_regresses():
    verdicts = _compare()["verdicts"]
    baseline = json.loads(PASS_BASELINE.read_text(encoding="utf-8"))["pass_record_ids"]
    regressed = sorted(rid for rid in baseline if verdicts.get(rid) != "PASS")
    assert regressed == []


def test_every_observed_value_cites_a_page_of_the_benchmark_document():
    bench = {r["record_id"]: r for r in gb.load()["records"]}
    for rid, row in _observations()["observations"].items():
        assert row["source_file_sha256"] == bench[rid]["source"]["file_sha256"]
        assert isinstance(row.get("page"), int) and row["page"] >= 1
        assert row.get("provenance") in {"PRINTED", "PRINTED_DASH"}
