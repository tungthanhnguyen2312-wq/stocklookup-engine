"""Owner CLI uses retained synthetic recovery evidence without entering Daily or publication."""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

import canonical_daily_operation as daily
import recovery_replay as recovery
import stocklookup
from tools import run_recovery_replay
from tools.owner_historical_workflow import (
    INCOMPLETE_ANALYSIS, INTEGRITY_FAILURE, INVALID_SESSION, MISSING_EVIDENCE,
    SUCCESS, run_backfill, run_preparation,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_recovery_replay as harness  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "2026-09-18"
NEXT = "2026-09-21"


def _tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _result(capsys):
    return json.loads(capsys.readouterr().out.splitlines()[0])


@pytest.fixture()
def synthetic(tmp_path, monkeypatch):
    env = harness.Env(tmp_path, ["FPT", "HPG"])
    sessions = harness._sessions_ending(BASELINE, 25)
    fake = harness.FakeDnse({
        "FPT": [harness.ok(harness._ohlc_body(sessions))],
        "HPG": [harness.ok(harness._ohlc_body(sessions, last_close=5.0))],
    }, {
        "FPT": [harness._ff_page("FPT", [(f"{BASELINE} 14:45:00", 900, 400)], None)],
        "HPG": [harness._ff_page("HPG", [(f"{BASELINE} 14:45:00", 100, 700)], None)],
    })
    monkeypatch.setattr(run_recovery_replay, "_foreign_flow_cohort", lambda enabled: ["FPT", "HPG"] if enabled else [])
    clock_time = [0.0]
    def sleep(seconds):
        clock_time[0] += seconds
    code = run_recovery_replay.main([
        "--target-session", BASELINE, "--output-root", str(env.output),
        "--runtime-root", str(env.runtime), "--state-root", str(env.state),
        "--candidate-runtime-root", str(env.candidate_root),
        "--acknowledge-live-provider-calls",
    ], fetcher=fake, credentials=("synthetic-key", "synthetic-secret"),
        sleep=sleep, clock=lambda: clock_time[0], now_iso=lambda: "2026-09-26T21:00:00+07:00",
        production_roots=[env.producer])
    assert code == 0
    assert len(fake.calls) == 4
    return env, tmp_path / "historical-backfill" / BASELINE


def test_owner_cli_dispatch_generic_session_deterministic_and_local(synthetic, capsys, monkeypatch, tmp_path):
    env, out = synthetic
    capsys.readouterr()
    def no_provider(*_args, **_kwargs):
        raise AssertionError("OWNER_WORKFLOW_CALLED_PROVIDER")
    monkeypatch.setattr(recovery, "governed_recovery_fetcher", no_provider)
    import dnse_bulk_market_data
    monkeypatch.setattr(dnse_bulk_market_data, "fetch_capability_raw", no_provider)
    before_recovery = _tree(env.output.parent)
    pointer = tmp_path / "LATEST.json"
    pointer.write_text("unchanged", encoding="utf-8")
    assert stocklookup.main(["backfill", "--session", BASELINE,
                             "--recovery-root", str(env.output.parent), "--backfill-root", str(out)]) == SUCCESS
    first = _result(capsys)
    assert first["execution_mode"] == "HISTORICAL_BACKFILL"
    assert first["coverage"]["exact_session"] == 2
    assert first["pit_status"] == "NOT_PIT_QUALIFIED"
    assert first["provider_calls"] == 0 and first["m1_live_acceptance_eligible"] is False
    assert first["publication"] == "LOCAL_SESSION_ARTIFACTS_ONLY"
    assert first["observation_session"] == BASELINE
    assert first["knowledge_available_at"] > first["observation_session"]
    retained = _tree(out)
    assert stocklookup.main(["backfill", "--session", BASELINE,
                             "--recovery-root", str(env.output.parent), "--backfill-root", str(out)]) == SUCCESS
    rerun = _result(capsys)
    assert rerun["reason_code"] == "REUSED_VERIFIED_BACKFILL"
    assert _tree(out) == retained
    assert stocklookup.main(["prepare-next-session", "--baseline", BASELINE, "--next-session", NEXT,
                             "--recovery-root", str(env.output.parent), "--backfill-root", str(out)]) == SUCCESS
    prep = _result(capsys)
    assert prep["execution_mode"] == "NEXT_SESSION_PREPARATION"
    assert prep["pit_status"] == "NOT_PIT_QUALIFIED" and prep["publication"] == "LOCAL_ONLY"
    assert prep["knowledge_available_at"] > prep["observation_session"]
    assert prep["coverage"]["total_attempted"] == 2
    product = json.loads(Path(prep["preparation_artifact_path"]).read_text(encoding="utf-8"))
    assert (product["baseline_session"], product["intended_next_session"]) == (BASELINE, NEXT)
    assert "21/09" in product["market_playbook"]["recovery_confirmation"][0]
    assert "18/09" in product["market_playbook"]["recovery_confirmation"][1]
    assert "28/09" not in json.dumps(product["market_playbook"])
    prepared_tree = _tree(out)
    assert stocklookup.main(["prepare-next-session", "--baseline", BASELINE, "--next-session", NEXT,
                             "--recovery-root", str(env.output.parent), "--backfill-root", str(out)]) == SUCCESS
    _result(capsys)
    assert _tree(out) == prepared_tree
    assert _tree(env.output.parent) == before_recovery
    assert pointer.read_text(encoding="utf-8") == "unchanged"
    assert daily.m1_live_acceptance_eligible({"operating_mode": "HISTORICAL_BACKFILL"}) is False
    assert daily.m1_live_acceptance_eligible({"operating_mode": "RECOVERY_REPLAY"}) is False


@pytest.mark.parametrize("session,expected", [
    ("2026-09-19", "TARGET_SESSION_IS_A_WEEKEND"),
    ("2026-09-02", "TARGET_SESSION_NOT_IN_GOVERNED_CALENDAR"),
    ("2026-09-28", "TARGET_SESSION_NOT_A_PAST_SESSION"),
    ("not-a-date", "TARGET_SESSION_INVALID_FORMAT"),
])
def test_invalid_or_nontrading_target_rejected_before_evidence(tmp_path, capsys, session, expected):
    assert run_backfill(session, recovery_root=tmp_path / "recovery", backfill_root=tmp_path / "out",
                        code_root=ROOT, now=datetime.fromisoformat("2026-09-27T12:00:00+07:00")) == INVALID_SESSION
    assert _result(capsys)["reason_code"] == expected


def test_missing_recovery_evidence_requires_explicit_recovery(tmp_path, capsys):
    assert run_backfill(BASELINE, recovery_root=tmp_path / "missing", backfill_root=tmp_path / "out",
                        code_root=ROOT) == MISSING_EVIDENCE
    result = _result(capsys)
    assert result["reason_code"] == "MISSING_RETAINED_RECOVERY_EVIDENCE"
    assert "explicit RECOVERY_REPLAY" in result["required_action"]
    assert not (tmp_path / "out").exists()


def test_owner_cli_requires_explicit_dates_with_machine_exit(capsys):
    assert stocklookup.main(["backfill"]) == INVALID_SESSION
    assert _result(capsys)["reason_code"] == "TARGET_SESSION_INVALID_FORMAT"
    assert stocklookup.main(["prepare-next-session", "--baseline", BASELINE]) == INVALID_SESSION
    assert _result(capsys)["reason_code"] == "NEXT_SESSION_INVALID_FORMAT"


def test_integrity_failure_and_incomplete_backfill_have_separate_exits(synthetic, capsys):
    env, out = synthetic
    capsys.readouterr()
    assert run_backfill(BASELINE, recovery_root=env.output.parent, backfill_root=out,
                        code_root=ROOT, production_roots=[env.producer]) == SUCCESS
    _result(capsys)
    (out / "session" / "session_research_summary.md").unlink()
    assert run_backfill(BASELINE, recovery_root=env.output.parent, backfill_root=out,
                        code_root=ROOT, production_roots=[env.producer]) == INCOMPLETE_ANALYSIS
    assert _result(capsys)["reason_code"] == "INCOMPLETE_RETAINED_BACKFILL"
    assert run_preparation(BASELINE, NEXT, recovery_root=env.output.parent, backfill_root=out,
                           code_root=ROOT, production_roots=[env.producer]) == INCOMPLETE_ANALYSIS
    _result(capsys)
    (out / "session" / "session_research_summary.md").write_text("corrupt", encoding="utf-8")
    assert run_preparation(BASELINE, NEXT, recovery_root=env.output.parent, backfill_root=out,
                           code_root=ROOT, production_roots=[env.producer]) == INTEGRITY_FAILURE
    assert _result(capsys)["reason_code"] == "PREPARATION_INTEGRITY_FAILURE"
    stem = harness._stem(env, "FPT")
    body = recovery.body_path(stem)
    body.write_bytes(body.read_bytes() + b"tamper")
    assert run_backfill(BASELINE, recovery_root=env.output.parent, backfill_root=out,
                        code_root=ROOT, production_roots=[env.producer]) == INTEGRITY_FAILURE
    assert _result(capsys)["reason_code"] == "HISTORICAL_BACKFILL_INTEGRITY_FAILURE"


def test_preparation_requires_completed_baseline_and_valid_next_session(tmp_path, capsys):
    recovery_root, out = tmp_path / "recovery", tmp_path / "out"
    assert run_preparation(BASELINE, NEXT, recovery_root=recovery_root, backfill_root=out,
                           code_root=ROOT) == MISSING_EVIDENCE
    assert _result(capsys)["reason_code"] == "COMPLETED_HISTORICAL_BACKFILL_MISSING"
    assert run_preparation(BASELINE, "2026-09-20", recovery_root=recovery_root, backfill_root=out,
                           code_root=ROOT) == INVALID_SESSION
    assert _result(capsys)["reason_code"] == "NEXT_SESSION_IS_A_WEEKEND"
