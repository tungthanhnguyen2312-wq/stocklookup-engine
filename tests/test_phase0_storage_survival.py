"""PHASE0_STORAGE_SURVIVAL_20261205: sealed-session compaction and pre-handoff feedback dedup."""
from __future__ import annotations

import json
import os
import subprocess
import types
from pathlib import Path

import pytest

from stocklookup_core.evidence import retained_session_compaction as rc


def _tree(root: Path) -> None:
    for rel in (
        "daily-producer-runs-v1/2026-11-01/run/a.json",
        "daily-producer-runs-v1/2026-11-02/run/a.json",
        "daily-producer-runs-v1/2026-11-03/run/a.json",
        "thesis-evidence-t0-v1/20261101/t0.json",
        "prospective-decision-outcome-feedback-v1/_partitions/2026-11-01/p.json",
        "prospective-decision-outcome-feedback-v1/2026-11-01/f.json",
        "undated/notes.json",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"rel": rel, "pad": "x" * 4096}))


def _ok_runner(calls):
    def run(directory):
        calls.append(Path(directory))
        return types.SimpleNamespace(returncode=0, stdout="")
    return run


def test_discovery_takes_dated_subtrees_and_skips_mutable_family_stores(tmp_path):
    _tree(tmp_path)
    found = {(s, d.relative_to(tmp_path).as_posix()) for s, d in rc.discover_session_dirs(tmp_path)}
    assert found == {
        ("2026-11-01", "daily-producer-runs-v1/2026-11-01"),
        ("2026-11-02", "daily-producer-runs-v1/2026-11-02"),
        ("2026-11-03", "daily-producer-runs-v1/2026-11-03"),
        ("2026-11-01", "thesis-evidence-t0-v1/20261101"),
        ("2026-11-01", "prospective-decision-outcome-feedback-v1/2026-11-01"),
    }
    assert rc._session_of("2026-13-01") is None and rc._session_of("snapshot") is None


def test_only_sessions_older_than_the_newest_kept_are_compacted(tmp_path):
    _tree(tmp_path)
    calls: list[Path] = []
    result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2, runner=_ok_runner(calls))
    assert result["status"] == "COMPLETED"
    assert result["authority_effect"] == "NONE"
    assert sorted(p.relative_to(tmp_path).as_posix() for p in calls) == [
        "daily-producer-runs-v1/2026-11-01",
        "prospective-decision-outcome-feedback-v1/2026-11-01",
        "thesis-evidence-t0-v1/20261101",
    ]
    assert all("_partitions" not in p.as_posix() for p in calls)
    assert result["defects"] == []


def test_future_sessions_are_never_touched(tmp_path):
    _tree(tmp_path)
    calls: list[Path] = []
    rc.compact_sealed_sessions(tmp_path, "2026-11-01", keep_recent=0, runner=_ok_runner(calls))
    assert {p.name for p in calls} == {"2026-11-01", "20261101"}


def test_identity_change_is_a_defect_never_silent(tmp_path):
    _tree(tmp_path)

    def mutating(directory):
        for path in Path(directory).rglob("*.json"):
            path.write_text(path.read_text() + " ")
        return types.SimpleNamespace(returncode=0, stdout="")

    result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2, runner=mutating)
    assert result["status"] == "COMPLETED_WITH_DEFECTS"
    assert {d["reason_code"] for d in result["defects"]} == {"FINGERPRINT_CHANGED"}


def test_runner_failure_and_nonzero_exit_are_fail_soft(tmp_path):
    _tree(tmp_path)

    def boom(directory):
        raise OSError("no compact")

    result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2, runner=boom)
    assert result["status"] == "COMPLETED_WITH_DEFECTS"
    assert {d["reason_code"] for d in result["defects"]} == {"COMPACT_FAILED:OSError"}
    failing = lambda directory: types.SimpleNamespace(returncode=5, stdout="denied")  # noqa: E731
    result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2, runner=failing)
    assert {d["reason_code"] for d in result["defects"]} == {"COMPACT_NONZERO_EXIT"}


def test_budget_exhaustion_is_partial_not_failure(tmp_path):
    _tree(tmp_path)
    calls: list[Path] = []
    result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2, budget_seconds=-1, runner=_ok_runner(calls))
    assert result["status"] == "PARTIAL_BUDGET_EXHAUSTED" and calls == []


def test_missing_root_is_unavailable_not_an_exception(tmp_path):
    result = rc.compact_sealed_sessions(tmp_path / "absent", "2026-11-03", runner=_ok_runner([]))
    assert result["status"] in {"COMPLETED", "UNAVAILABLE"}
    assert result["compacted"] == []


@pytest.mark.skipif(os.name != "nt", reason="NTFS LZNT1 only")
def test_real_ntfs_compaction_preserves_bytes_and_identity(tmp_path):
    folder = tmp_path / "family" / "2026-11-01"
    folder.mkdir(parents=True)
    payload = json.dumps([{"ticker": "HPG", "value": i} for i in range(20000)]).encode()
    target = folder / "big.json"
    target.write_bytes(payload)
    (tmp_path / "family" / "2026-11-02").mkdir()
    (tmp_path / "family" / "2026-11-03").mkdir()
    try:
        result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2)
    except FileNotFoundError:
        pytest.skip("compact.exe unavailable")
    if result["defects"] and result["defects"][0]["reason_code"].startswith("COMPACT_FAILED"):
        pytest.skip("compact.exe unavailable")
    assert target.read_bytes() == payload
    assert result["status"] == "COMPLETED", result
    assert result["allocated_after"] <= result["allocated_before"]
    again = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2)
    assert again["skipped_already_compressed"] == 1 and again["compacted"] == []
    subprocess.run(["compact", "/u", "/s:" + str(folder), "/i", "/q"], capture_output=True)


def test_pre_handoff_feedback_is_superseded_by_default(monkeypatch, tmp_path):
    import canonical_post_close_pipeline as pipeline

    calls = []
    monkeypatch.delenv("STOCKLOOKUP_PRE_HANDOFF_FEEDBACK", raising=False)
    monkeypatch.setattr(pipeline, "run_bounded_prospective_feedback", lambda *a, **k: calls.append(k) or {"status": "COLLECTED", "artifact_identity": "x"})
    source = Path(pipeline.__file__).read_text(encoding="utf-8")
    assert 'os.environ.get("STOCKLOOKUP_PRE_HANDOFF_FEEDBACK") == "1"' in source
    assert pipeline.PRE_HANDOFF_FEEDBACK_SUPERSEDED == "PRE_HANDOFF_FEEDBACK_SUPERSEDED_BY_POST_HANDOFF"
    # The post-handoff run is unchanged and still evaluates the full sealed history.
    pipeline.run_post_handoff_prospective_outcome_feedback(tmp_path, "2026-12-04")
    assert calls and calls[0]["stage"] == pipeline.FEEDBACK_STAGE_POST_HANDOFF


def test_calibration_falls_back_to_post_handoff_feedback(tmp_path):
    import stocklookup_core.decision.decision_intelligence_coverage_calibration as calibration

    source = Path(calibration.__file__).read_text(encoding="utf-8")
    assert "prospective-decision-outcome-feedback-post-handoff-v1" in source


# --- DAILY_FINALIZATION_VISIBILITY_20261207 ----------------------------------------------------
# On 2026-12-07 the console showed [5/5] XONG at 17:23 while the parent refreshed the private
# surface and compacted 42 directories for ~9.5 min with no event before the 17:32 banner.

def test_progress_reports_only_directories_actually_compressed(tmp_path, monkeypatch):
    _tree(tmp_path)
    already = tmp_path / "thesis-evidence-t0-v1/20261101"
    monkeypatch.setattr(rc, "_is_compressed", lambda d: Path(d) == already)
    seen: list[tuple[int, int]] = []
    result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2, runner=_ok_runner([]),
                                        progress=lambda done, total: seen.append((done, total)))
    assert result["skipped_already_compressed"] == 1 and len(result["compacted"]) == 2
    assert seen == [(0, 2), (1, 2), (2, 2)]


def test_failing_progress_callback_never_changes_the_result(tmp_path):
    _tree(tmp_path)
    def boom(done, total):
        raise RuntimeError("view gone")
    result = rc.compact_sealed_sessions(tmp_path, "2026-11-03", keep_recent=2, runner=_ok_runner([]), progress=boom)
    assert result["status"] == "COMPLETED" and len(result["compacted"]) == 3


def test_daily_parent_announces_post_handoff_finalization(tmp_path, monkeypatch):
    import importlib
    daily = importlib.import_module("tools.run_owner_daily")
    events: list[dict] = []
    telemetry = types.SimpleNamespace(emit=lambda **kw: events.append(kw))
    _tree(tmp_path / "operations-review")
    monkeypatch.setenv("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT", str(tmp_path))
    monkeypatch.delenv("STOCKLOOKUP_RETAINED_COMPACTION", raising=False)
    monkeypatch.setattr(rc, "_is_compressed", lambda d: False)
    real = rc.compact_sealed_sessions
    monkeypatch.setattr(rc, "compact_sealed_sessions",
                        lambda root, session, **kw: real(root, session, runner=_ok_runner([]), **kw))
    result = daily._compact_sealed_retained_sessions("2026-11-03", telemetry)
    assert result["status"] == "COMPLETED"
    statuses = [e["status"] for e in events]
    assert statuses[0] == "BEGIN" and statuses[-1] == "END" and "RUNNING" in statuses
    assert all(e["phase_index"] == 6 and e["subtask"] == "finalization"
               and e["component"] == daily.POST_HANDOFF_FINALIZATION_COMPONENT for e in events)
    assert "chưa đóng cửa sổ" in events[0]["extra"]["task_label"]
    assert events[-1]["extra"]["compaction_status"] == "COMPLETED"
    # Without telemetry (tests, replays) nothing is emitted and the result is unchanged.
    assert daily._compact_sealed_retained_sessions("2026-11-03")["status"] == "COMPLETED"
