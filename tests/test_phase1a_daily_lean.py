"""Deterministic verification tests for Phase 1-A Lean Daily optimizations."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import stocklookup_core.decision.ai_research_session_delivery as delivery
import stocklookup_core.acquisition.owner_daily_progress as progress
from stocklookup_core.acquisition import immutable_delivery
from stocklookup_core.acquisition.artifact_io import AtomicWriteError


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _delivery_fixture(session: str = "2026-12-04"):
    iid = {
        "schema_version": "1.0.0",
        "contract_version": "integrated_investment_decision_product/v1",
        "session": session,
        "artifact_identity": "integrated_investment_decision_product:fixture_iid_001",
        "coverage": {"records": 2},
        "authority_boundary": {"is_actionable": False},
        "records": {
            "HPG": {
                "ticker": "HPG",
                "decision_identity": "iid_rec:hpg",
                "tactical_phase": "BASE_BUILDING",
                "research_action_posture": "WATCH",
                "valuation_context_summary": {"peer_relative_state": "UNAVAILABLE"},
                "trigger": {"reason_codes": []},
                "counter_thesis": [],
            },
            "SSI": {
                "ticker": "SSI",
                "decision_identity": "iid_rec:ssi",
                "tactical_phase": "UPTREND_CONFIRMED",
                "research_action_posture": "RESEARCH_PRIORITY",
                "valuation_context_summary": {"peer_relative_state": "UNAVAILABLE"},
                "trigger": {"reason_codes": []},
                "counter_thesis": [],
            },
        },
    }
    brief = {
        "schema_version": "1.0.0",
        "contract_version": "daily_integrated_decision_brief/v1",
        "session": session,
        "artifact_identity": "daily_integrated_decision_brief:fixture_brief_001",
        "source_artifact_identities": {
            "integrated_investment_decision_product": iid["artifact_identity"],
        },
        "market_context": {"regime": "NEUTRAL"},
    }
    product = {
        "artifact_identity": "product:fixture_001",
        "authority_boundary": {"is_actionable": False},
        "market_brief": {"coverage": {"same_session_technical_feature_available_count": 2}},
        "macro_context": {"status": "UNAVAILABLE"},
        "research_cohorts": {
            "BASE_BUILDING": {"count": 1, "tickers": ["HPG"], "ordering": "TICKER_ASCENDING_NOT_RANKING"},
        },
        "high_priority_full_universe_review_set": {"count": 1, "tickers": ["SSI"]},
        "watchlist": {"tickers": ["HPG", "SSI"], "cards_available": 2},
        "owner_focus": {"tickers": ["HPG"], "is_portfolio_holdings": False},
        "aggregate_validation": {"entry_relevant_90_count": 1},
        "detailed_research_cards": {
            "HPG": {"ticker": "HPG", "status": "PRESENT", "close": 28000, "is_actionable": False},
            "SSI": {"ticker": "SSI", "status": "PRESENT", "close": 25000, "is_actionable": False},
        },
        "risk_data_gap_panel": {"valuation_peer_context_unavailable": 2},
        "what_to_verify_next": ["verify volume"],
        "source_artifact_identities": {"descriptive": "desc:1"},
    }
    manifest_pre = {
        "market_session": session,
        "operation_identity": "operation:preseal_001",
        "producer_head": "c8890158",
        "consumer_head": "7a2fbd1f",
        "input_artifacts": {"descriptive": {"artifact_identity": "desc:1"}},
        "outputs": {
            "daily_product": product["artifact_identity"],
            "integrated_investment_decision_product": iid["artifact_identity"],
        },
        "warnings": ["Catalyst context is explicitly earlier retained evidence."],
        "session_coherence": {"status": "PASS"},
        "coverage_summary": {"market_flow_positioning": {"available": 2}},
    }
    operation_pre = {
        "product": product,
        "manifest": manifest_pre,
        "peer": {"records": {}},
        "scenario": {"records": {}},
        "strategy": {"records": {}},
        "portfolio_risk": None,
        "source_freshness_matrix": {"descriptive": "EXACT_SESSION"},
    }
    operation_post = dict(operation_pre)
    manifest_post = copy.deepcopy(manifest_pre)
    manifest_post["outputs"]["daily_integrated_decision_brief"] = brief["artifact_identity"]
    manifest_post["consumer_e2e"] = {"status": "PASS", "representative_ticker": "HPG"}
    manifest_post["operation_identity"] = "operation:sealed_002"
    operation_post["manifest"] = manifest_post

    inputs_pre = {
        "descriptive": {"records": {"HPG": {"close": 28000}, "SSI": {"close": 25000}}},
        "fundamental": {"artifact_identity": "fund:1", "session_cutoff": session, "records": {}},
        "integrated_investment_decision_product": iid,
    }
    inputs_post = {**inputs_pre, "daily_integrated_decision_brief": brief}
    return operation_pre, inputs_pre, operation_post, inputs_post


def test_cp5_delivery_reuse_scope_builds_once_and_outputs_byte_identical(monkeypatch):
    op_pre, inputs_pre, op_post, inputs_post = _delivery_fixture()

    # Baseline without reuse scope.
    base_draft = delivery.build_delivery(op_pre, inputs_pre, retain_delivery_companions=False)
    base_stream = io.BytesIO()
    base_final = delivery.build_delivery(op_post, inputs_post, full_universe_stream=base_stream)
    base_ndjson = base_stream.getvalue()

    # Optimized with delivery_reuse_scope: primary is built once (not rebuilt on seal).
    owner_focus_calls = 0
    original_owner_focus = delivery._owner_focus_contexts

    def counted_owner_focus(*args, **kwargs):
        nonlocal owner_focus_calls
        owner_focus_calls += 1
        return original_owner_focus(*args, **kwargs)

    monkeypatch.setattr(delivery, "_owner_focus_contexts", counted_owner_focus)
    with delivery.delivery_reuse_scope() as scope:
        opt_draft = delivery.build_delivery(op_pre, inputs_pre, retain_delivery_companions=False)
        assert owner_focus_calls == 1
        assert scope.stores == 1 and scope.hits == 0
        opt_stream = io.BytesIO()
        opt_final = delivery.build_delivery(op_post, inputs_post, full_universe_stream=opt_stream)
        opt_ndjson = opt_stream.getvalue()
        assert scope.hits == 1
        assert owner_focus_calls == 1
        assert scope.entry is None  # Released immediately after seal consumes it.

    assert opt_draft["primary"] == base_draft["primary"]
    assert opt_final["primary"] == base_final["primary"]
    assert opt_ndjson == base_ndjson
    assert opt_final["manifest"] == base_final["manifest"]
    assert opt_final["brief"] == base_final["brief"]
    assert opt_final["projection"] == base_final["projection"]


def test_cp5_delivery_reuse_scope_fails_closed_when_invariant_input_changes():
    op_pre, inputs_pre, op_post, inputs_post = _delivery_fixture()
    op_changed = dict(op_post)
    op_changed["manifest"] = {**op_post["manifest"], "warnings": ["CHANGED_WARNING"]}

    expected = delivery.build_delivery(op_changed, inputs_post)
    with delivery.delivery_reuse_scope() as scope:
        delivery.build_delivery(op_pre, inputs_pre, retain_delivery_companions=False)
        assert scope.stores == 1
        actual = delivery.build_delivery(op_changed, inputs_post)
        assert scope.hits == 0

    assert actual == expected


def test_cp5_retain_alias_hashes_once_and_preserves_identity_proofs(tmp_path, monkeypatch):
    import stat

    source = tmp_path / "operation" / "ai_research_full_universe.ndjson"
    target = tmp_path / "run" / "ai_research_full_universe.ndjson"
    payload = b'{"ticker":"HPG"}\n{"ticker":"SSI"}\n'
    immutable_delivery.publish_bytes(source, payload, protect=True)
    expected_sha = _sha256_bytes(payload)

    sha_calls: list[Path] = []
    original_sha = immutable_delivery.sha

    def counted_sha(path):
        sha_calls.append(Path(path))
        return original_sha(path)

    monkeypatch.setattr(immutable_delivery, "sha", counted_sha)

    # First link: must hash source exactly once (not twice around os.link).
    status = immutable_delivery.retain_alias(
        source, target, expected_sha=expected_sha, expected_size=len(payload), volume=lambda _p: "SAME_VOL"
    )
    assert status == "SHARED_IMMUTABLE"
    assert len(sha_calls) == 1 and sha_calls[0] == source
    assert source.stat().st_ino == target.stat().st_ino
    assert target.read_bytes() == payload

    # Replay/reuse of already-linked protected inode: also hashes exactly once.
    sha_calls.clear()
    status_reuse = immutable_delivery.retain_alias(
        source, target, expected_sha=expected_sha, expected_size=len(payload), volume=lambda _p: "SAME_VOL"
    )
    assert status_reuse == "REUSED"
    assert len(sha_calls) == 1

    # Before/after (st_dev, st_ino, st_size, st_mtime_ns) drift check must still fail closed.
    target2 = tmp_path / "run2" / "ai_research_full_universe.ndjson"
    real_link = os.link

    def mutating_link(src, dst):
        real_link(src, dst)
        st = Path(src).stat()
        Path(src).chmod(stat.S_IREAD | stat.S_IWRITE)
        os.utime(src, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
        Path(src).chmod(stat.S_IREAD)

    monkeypatch.setattr(os, "link", mutating_link)
    with pytest.raises(AtomicWriteError, match="DELIVERY_PUBLICATION_IDENTITY_MISMATCH"):
        immutable_delivery.retain_alias(
            source, target2, expected_sha=expected_sha, expected_size=len(payload), volume=lambda _p: "SAME_VOL"
        )
    monkeypatch.setattr(os, "link", real_link)

    # Linked-inode mismatch check must still fail closed.
    target3 = tmp_path / "run3" / "ai_research_full_universe.ndjson"

    def independent_copy_link(src, dst):
        Path(dst).write_bytes(Path(src).read_bytes())
        Path(dst).chmod(stat.S_IREAD)

    monkeypatch.setattr(os, "link", independent_copy_link)
    with pytest.raises(AtomicWriteError, match="DELIVERY_PUBLICATION_IDENTITY_MISMATCH"):
        immutable_delivery.retain_alias(
            source, target3, expected_sha=expected_sha, expected_size=len(payload), volume=lambda _p: "SAME_VOL"
        )


# ---------------------------------------------------------------------------
# Item 3: Job Object PeakJobMemoryUsed and PrivateBytes telemetry
# ---------------------------------------------------------------------------

def test_telemetry_daily_child_job_and_private_bytes_flow_to_parent_summary(tmp_path):
    sidecar = tmp_path / "daily.progress.jsonl"

    class _Sampler:
        def __init__(self, rss, job_peak, priv_peak):
            self._values = {
                "rss_bytes": rss,
                "peak_rss_bytes": rss,
                "child_rss_bytes": None,
                "recursive_child_tree_rss_bytes": None,
                "peak_job_committed_bytes": job_peak,
                "peak_process_private_bytes": priv_peak,
                "disk_free_bytes": 100 * 1024**3,
                "run_output_bytes": 1024,
            }

        def set_child_pid(self, _pid):
            pass

        def set_run_output_paths(self, _paths):
            pass

        def sample(self):
            return dict(self._values)

    # Parent has huge unrelated job/private values that must NOT pollute DAILY_CHILD telemetry.
    parent = progress.OwnerDailyProgress(
        sidecar,
        session="2026-12-04",
        sampler=_Sampler(rss=100, job_peak=9_999_999_999, priv_peak=8_888_888_888),
        human_sink=None,
        writer_role="OWNER_PARENT",
    )
    p_ev = parent.emit(phase_index=2, status="BEGIN")
    assert p_ev["peak_job_committed_bytes"] is None
    assert p_ev["peak_process_private_bytes"] is None

    child = progress.OwnerDailyProgress(
        sidecar,
        session="2026-12-04",
        sampler=_Sampler(rss=500_000, job_peak=2_100_000_000, priv_peak=1_400_000_000),
        human_sink=None,
        writer_role="DAILY_CHILD",
        run_id=parent.run_id,
    )
    c_ev = child.emit(phase_index=2, component="Canonical Daily", status="END")
    assert c_ev["peak_job_committed_bytes"] == 2_100_000_000
    assert c_ev["peak_process_private_bytes"] == 1_400_000_000

    parent.emit(phase_index=2, status="END")
    summary = parent.summary()
    assert summary["peak_job_committed_bytes"] == 2_100_000_000
    assert summary["peak_process_private_bytes"] == 1_400_000_000
    assert summary["status"] == "READY"


def test_telemetry_job_and_private_bytes_fail_soft_when_unavailable(tmp_path, monkeypatch):
    # Non-Windows / unavailable API -> null, never raises.
    monkeypatch.setattr(progress, "_windows_apis", lambda: None)
    monkeypatch.setattr(progress, "_windows_job_api", lambda: None)
    sample = progress.ResourceSampler().sample()
    assert sample["peak_job_committed_bytes"] is None
    assert sample["peak_process_private_bytes"] is None

    # No-job process on Windows -> null, never raises.
    class _NoJobKernel:
        def GetCurrentProcess(self):
            return 1

        def IsProcessInJob(self, _proc, _job, out_ptr):
            out_ptr._obj.value = 0
            return 1

        def QueryInformationJobObject(self, *_args):
            raise AssertionError("should not query when IsProcessInJob is False")

    monkeypatch.setattr(progress, "_windows_job_api", lambda: _NoJobKernel())
    assert progress._current_job_peak_committed_bytes() is None

    # Raising API -> null, never raises.
    class _BrokenKernel:
        def GetCurrentProcess(self):
            raise OSError("boom")

    monkeypatch.setattr(progress, "_windows_job_api", lambda: _BrokenKernel())
    assert progress._current_job_peak_committed_bytes() is None

    # Replay (no DAILY_CHILD events) -> summary reports null for both fields.
    sidecar = tmp_path / "replay.progress.jsonl"
    parent = progress.OwnerDailyProgress(sidecar, session="2026-12-04", human_sink=None)
    parent.emit(phase_index=1, status="BEGIN")
    parent.emit(phase_index=1, status="END")
    summary = parent.summary()
    assert summary["peak_job_committed_bytes"] is None
    assert summary["peak_process_private_bytes"] is None
    assert summary["status"] == "READY"


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object PeakJobMemoryUsed")
def test_telemetry_windows_native_job_object_real_measurement(tmp_path):
    from stocklookup_core.acquisition.feedback_resource_guard import _Job, _resume_suspended

    sidecar = tmp_path / "native_job.progress.jsonl"
    parent = progress.OwnerDailyProgress(sidecar, session="2026-12-04", human_sink=None)
    parent.emit(phase_index=2, status="BEGIN")

    env = os.environ.copy()
    env[progress.PROGRESS_PATH_ENV] = str(sidecar)
    env.update(parent.child_environment())
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])

    child_script = (
        "import stocklookup_core.acquisition.owner_daily_progress as p; "
        "buf = bytearray(32 * 1024 * 1024); "
        "buf[0] = 1; buf[-1] = 2; "
        "em = p.progress_from_environment(session='2026-12-04'); "
        "em.emit(phase_index=2, component='Canonical Daily', status='END')"
    )
    job = _Job(512 * 1024 * 1024, job_memory_limit_bytes=768 * 1024 * 1024)
    try:
        proc = subprocess.Popen(
            [sys.executable, "-c", child_script],
            env=env,
            creationflags=0x00000004,
        )
        job.assign(int(proc._handle))
        _resume_suspended(proc)
        assert proc.wait(timeout=20) == 0
        job_diag = job.memory_diagnostics()
    finally:
        job.close()

    parent.emit(phase_index=2, status="END")
    summary = parent.summary()
    assert isinstance(summary["peak_job_committed_bytes"], int)
    assert isinstance(summary["peak_process_private_bytes"], int)
    assert summary["peak_job_committed_bytes"] >= 32 * 1024 * 1024
    assert summary["peak_process_private_bytes"] >= 32 * 1024 * 1024
    assert summary["peak_job_committed_bytes"] <= job_diag["peak_job_committed_bytes"]
