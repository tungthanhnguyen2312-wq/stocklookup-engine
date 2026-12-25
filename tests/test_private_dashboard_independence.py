"""PRIVATE_DASHBOARD_INDEPENDENCE_20261212 -- Work A offline failure matrix.

LOCAL exact-session readiness is decided by the Producer's mandatory local gates, never by the
remote AI handoff. Remote failures stay FAILED and visible; a refusal caused by the session's own
retained evidence never becomes a READY Dashboard; an interrupted refresh never removes the
previous valid private surface. No test here uses AI, a network or Production paths.
"""
from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest

import stocklookup_core.acquisition.owner_daily_journal as journal
from stocklookup_core.decision import private_owner_surface as pos
from tools import run_owner_daily as workflow
from tests.test_owner_daily_workflow import (  # noqa: F401 -- autouse fixture is reused on purpose
    SESSION,
    _no_resume_verification_by_default,
    _write_completion,
)
from tests.test_private_owner_surface import _make_runtime_fixture, _materialize

# Captured before any fixture patches it: this matrix exercises the real local-evidence gate.
_REAL_VALIDATE_HANDOFF_EVIDENCE = workflow._validate_handoff_evidence

PREV_SESSION = "2026-12-03"
NEW_SESSION = "2026-12-04"


def _ready_surface(order: list[str]):
    def materialize(**kwargs):
        order.append("private_surface")
        return {"status": "READY", "session": kwargs["session"], "publication_surface": "LOCAL",
                "output_dir": "private-dashboard", "build_id": kwargs["session"] + "-local-x"}
    return materialize


def _base(monkeypatch, tmp_path, order: list[str]) -> Path:
    _write_completion(tmp_path)
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "bundle_manifest.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(workflow, "preflight_repository", lambda *a, **k: {"head": "p", "status": "UP_TO_DATE"})
    monkeypatch.setattr(workflow, "preflight_consumer_repository", lambda *a, **k: {"head": "c", "status": "UP_TO_DATE"})
    monkeypatch.setattr(workflow, "commit_daily_state", lambda *a, **k: order.append("state") or {"sha": "p", "status": "NO_CHANGE"})
    monkeypatch.setattr(workflow, "_compact_sealed_retained_sessions", lambda *a, **k: {"status": "SKIPPED"})
    monkeypatch.setattr(pos, "materialize_private_owner_surface", _ready_surface(order))
    monkeypatch.setattr(workflow, "_validate_handoff_evidence", _REAL_VALIDATE_HANDOFF_EVIDENCE)
    monkeypatch.setattr(workflow, "verify_retained_daily_brief_for_handoff",
                        lambda *a, **k: order.append("validated") or {"brief_path": None})
    monkeypatch.setattr(workflow, "_verify_ai_handoff_published", lambda *a: order.append("probe"))
    return runtime


def _run(tmp_path, runtime, **kwargs):
    return workflow.run_workflow(root=tmp_path, runtime_root=runtime, handoff_repo=tmp_path / "handoff",
                                 dashboard_web_dir=tmp_path / "web", replay_completed_session=SESSION,
                                 workflow_mode=workflow.WORKFLOW_CORE_AI, **kwargs)


def test_producer_ok_and_remote_ok_pass_reports_local_readiness(monkeypatch, tmp_path):
    order: list[str] = []
    runtime = _base(monkeypatch, tmp_path, order)
    monkeypatch.setattr(workflow, "publish_ai_handoff", lambda *a, **k: order.append("handoff") or {
        "remote": {"remote_sha": "ai", "latest_session": SESSION, "handoff_build_id": "hb"}})
    result = _run(tmp_path, runtime)
    assert result["status"] == "PASS"
    assert order == ["state", "validated", "private_surface", "probe", "handoff"]
    readiness = result["local_readiness"]
    assert readiness["owner_can_read_session_locally"] is True
    assert readiness["remote_ai_handoff"] == "PUBLISHED_REMOTE_VERIFIED"
    assert readiness["ai_required_for_local_surface"] is False
    assert result["completion"]["ai_handoff"] == "PUBLISHED_REMOTE_VERIFIED"  # PASS meaning unchanged
    assert journal.read_journal(tmp_path)["stage"] == journal.COMPLETE


def test_ready_before_stalled_publisher_and_no_retry_on_timeout(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    order = []
    runtime = _base(monkeypatch, tmp_path, order)
    entered, release = Event(), Event()
    failure = TimeoutError("remote stalled")

    def stalled(*args, **kwargs):
        entered.set()
        assert release.wait(15)
        raise failure

    monkeypatch.setattr(workflow, "publish_ai_handoff", stalled)
    monkeypatch.setattr(workflow, "_finalization_event",
                        lambda _, status, label, **kw: order.append(f"{kw['phase_index']}:{status}"))
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(_run, tmp_path, runtime)
        try:
            assert entered.wait(10)
            assert not pending.done()
            assert order == ["state", "validated", "4:BEGIN", "private_surface", "4:END", "probe"]
        finally:
            release.set()
        with pytest.raises(TimeoutError) as caught:
            pending.result(timeout=10)
    assert caught.value is failure
    assert failure.private_owner_surface["build_id"] == SESSION + "-local-x"
    assert order.count("private_surface") == 1


def test_invalid_manifest_prevents_refresh_and_remote_probe(monkeypatch, tmp_path):
    order = []
    runtime = _base(monkeypatch, tmp_path, order)
    source = workflow.verify_daily_completion(tmp_path, runtime, session=SESSION)["source"]
    (source / "run_manifest.json").write_text("{", encoding="utf-8")
    with pytest.raises(workflow.OwnerDailyError) as caught:
        _run(tmp_path, runtime)
    assert order == ["state"]
    assert caught.value.local_readiness["remote_ai_handoff"] == "REFUSED_LOCAL_EVIDENCE"
    assert caught.value.private_owner_surface["status"] == "NOT_ATTEMPTED"


@pytest.mark.parametrize("failure", [
    workflow.OwnerDailyError("AI handoff build", "AI_HANDOFF_REMOTE_ATTESTATION_INVALID"),
    workflow.OwnerDailyError("Repository preflight", "FETCH_FAILED"),
    RuntimeError("git push: Could not resolve host: github.com"),
])
def test_remote_failure_reuses_ready_surface_and_stays_failed(monkeypatch, tmp_path, failure):
    order: list[str] = []
    runtime = _base(monkeypatch, tmp_path, order)

    def remote_fails(*_a, **_k):
        order.append("handoff")
        raise failure

    monkeypatch.setattr(workflow, "publish_ai_handoff", remote_fails)
    with pytest.raises(type(failure)) as caught:
        _run(tmp_path, runtime)
    assert caught.value is failure  # never re-labelled or swallowed
    assert order == ["state", "validated", "private_surface", "probe", "handoff"]
    readiness = caught.value.local_readiness
    assert readiness["session"] == SESSION
    assert readiness["owner_can_read_session_locally"] is True
    assert readiness["remote_ai_handoff"] == "FAILED"
    assert readiness["remote_ai_handoff_reason"]
    state = journal.read_journal(tmp_path)
    stages = [row["stage"] for row in state["stage_history"]]
    assert journal.AI_HANDOFF_PUBLISHED not in stages and journal.COMPLETE not in stages
    assert state["failure"]["stage"] == journal.FAILED
    assert state["failure"]["detail"]["local_readiness"]["remote_ai_handoff"] == "FAILED"
    assert state["failure"]["detail"]["private_owner_surface"]["status"] == "READY"


def test_remote_failure_with_private_surface_failure_reports_both_truthfully(monkeypatch, tmp_path):
    order: list[str] = []
    runtime = _base(monkeypatch, tmp_path, order)

    def surface_fails(**_kwargs):
        raise pos.PrivateOwnerSurfaceError("RUNTIME_NOT_SESSION_EXACT")

    monkeypatch.setattr(pos, "materialize_private_owner_surface", surface_fails)
    monkeypatch.setattr(workflow, "publish_ai_handoff", lambda *a, **k: (_ for _ in ()).throw(
        workflow.OwnerDailyError("AI handoff build", "AI_HANDOFF_REMOTE_ATTESTATION_INVALID")))
    with pytest.raises(workflow.OwnerDailyError) as caught:
        _run(tmp_path, runtime)
    assert caught.value.local_readiness["owner_can_read_session_locally"] is False
    assert caught.value.local_readiness["private_owner_surface"] == "UNAVAILABLE"
    assert "RUNTIME_NOT_SESSION_EXACT" in caught.value.private_owner_surface["reason_code"]


@pytest.mark.parametrize("make_refusal", [
    lambda: workflow._handoff_brief_error("DAILY_BRIEF_IDENTITY_MISMATCH"),
    lambda: workflow._handoff_delivery_error("M1_AI_DELIVERY_BUNDLE_UNREADABLE"),
])
def test_local_evidence_refusal_never_becomes_ready_local_surface(monkeypatch, tmp_path, make_refusal):
    order: list[str] = []
    runtime = _base(monkeypatch, tmp_path, order)
    refusal = make_refusal()
    monkeypatch.setattr(workflow, "verify_retained_daily_brief_for_handoff",
                        lambda *a, **k: (_ for _ in ()).throw(refusal))
    with pytest.raises(workflow.OwnerDailyError):
        _run(tmp_path, runtime)
    assert order == ["state"]
    assert refusal.local_readiness["owner_can_read_session_locally"] is False
    assert refusal.local_readiness["remote_ai_handoff"] == "REFUSED_LOCAL_EVIDENCE"
    assert refusal.private_owner_surface["reason_code"] == "LOCAL_EVIDENCE_REFUSED_BY_HANDOFF_GATE"


def test_real_publish_required_file_missing_is_a_local_evidence_refusal(monkeypatch, tmp_path):
    source = _write_completion(tmp_path)
    (source / "ai_research_session_bundle.json").unlink()
    monkeypatch.setattr(workflow, "preflight_repository", lambda *a, **k: {"head": "h", "status": "UP_TO_DATE"})
    monkeypatch.setattr(workflow, "_validate_handoff_evidence", _REAL_VALIDATE_HANDOFF_EVIDENCE)
    with pytest.raises(workflow.OwnerDailyError, match="AI_HANDOFF") as caught:
        workflow.publish_ai_handoff(tmp_path, tmp_path / "handoff", {"source": str(source), "session": SESSION})
    assert getattr(caught.value, "local_evidence_refusal", False) is True


def test_producer_failure_never_refreshes_local_surface(monkeypatch, tmp_path):
    order: list[str] = []
    _write_completion(tmp_path, state="FAILED")
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "bundle_manifest.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(workflow, "preflight_repository", lambda *a, **k: {"head": "p", "status": "UP_TO_DATE"})
    monkeypatch.setattr(workflow, "preflight_consumer_repository", lambda *a, **k: {"head": "c", "status": "UP_TO_DATE"})
    monkeypatch.setattr(pos, "materialize_private_owner_surface", _ready_surface(order))
    monkeypatch.setattr(workflow, "publish_ai_handoff", lambda *a, **k: pytest.fail("no handoff without Producer completion"))
    with pytest.raises(workflow.OwnerDailyError, match="CANONICAL_GATE_FAILED") as caught:
        _run(tmp_path, runtime)
    assert order == []
    assert getattr(caught.value, "local_readiness", None) is None


def test_unknown_presentation_blocks_without_local_refresh(monkeypatch, tmp_path):
    order: list[str] = []
    runtime = _base(monkeypatch, tmp_path, order)
    monkeypatch.setattr(workflow, "_presentation_bound_state", lambda *a, **k: "UNKNOWN")
    monkeypatch.setattr(workflow, "publish_ai_handoff", lambda *a, **k: pytest.fail("must not publish"))
    result = _run(tmp_path, runtime)
    assert result["status"] == "BLOCKED"
    assert "private_surface" not in order


def test_partial_publication_still_refreshes_local_surface(monkeypatch, tmp_path):
    order: list[str] = []
    runtime = _base(monkeypatch, tmp_path, order)
    monkeypatch.setattr(workflow, "preflight_dashboard_repository", lambda *_a: {"head": "d", "status": "UP_TO_DATE"})
    monkeypatch.setattr(workflow, "publish_dashboard_release", lambda *a, **k: {
        "status": "FAILED", "expected_session": SESSION, "observed_session": None, "reason": "PAGES_DEPLOY_FAILED"})
    monkeypatch.setattr(workflow, "publish_ai_handoff", lambda *a, **k: order.append("handoff") or {
        "remote": {"remote_sha": "ai", "latest_session": SESSION}})
    monkeypatch.setattr(workflow, "materialize_action_center", lambda *_a: {"status": "READY", "session": SESSION,
                                                                           "json_path": "p.json", "view_path": "p.md"})
    result = workflow.run_workflow(root=tmp_path, runtime_root=runtime, handoff_repo=tmp_path / "handoff",
                                   dashboard_web_dir=tmp_path / "web", replay_completed_session=SESSION,
                                   workflow_mode=workflow.WORKFLOW_FULL_PUBLISH)
    assert result["status"] == "PARTIAL"
    assert order == ["state", "validated", "private_surface", "probe", "handoff", "private_surface"]
    assert result["local_readiness"]["owner_can_read_session_locally"] is True
    assert result["dashboard"]["status"] == "FAILED"


def test_main_result_carries_local_readiness_beside_the_failure(monkeypatch, tmp_path):
    failure = workflow.OwnerDailyError("AI handoff build", "AI_HANDOFF_REMOTE_ATTESTATION_INVALID", "hint")
    failure.local_readiness = workflow._local_readiness(SESSION, {"status": "READY", "session": SESSION},
                                                        remote_handoff="FAILED", remote_reason=failure.reason)
    failure.private_owner_surface = {"status": "READY", "session": SESSION}

    def raises(**_kwargs):
        raise failure

    result_path = tmp_path / "result.json"
    monkeypatch.setattr(workflow, "run_workflow", raises)
    monkeypatch.setattr(workflow, "validate_result_path", lambda path, root: path)
    monkeypatch.setattr(workflow, "_auto_resumable_session", lambda *a, **k: SESSION)
    assert workflow.main(["--result-path", str(result_path)]) == 1
    result = json.loads(result_path.read_text(encoding="utf-8"))
    assert result["status"] == "FAILED" and result["failed_step"] == "AI handoff build"
    assert result["reason"] == "AI_HANDOFF_REMOTE_ATTESTATION_INVALID"
    assert result["local_readiness"]["owner_can_read_session_locally"] is True
    assert result["local_readiness"]["remote_ai_handoff"] == "FAILED"


# --- staged refresh: real materializer, no network ------------------------------------------

@pytest.fixture()
def no_network(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("LOCAL private surface must not use the network")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def _surface_bytes(directory: Path) -> dict[str, bytes]:
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def _build(root: Path, session: str, output: Path) -> dict:
    runtime, web, _, op_dir = _make_runtime_fixture(root, session=session)
    return _materialize(session=session, runtime_root=runtime, web_dir=web, output_dir=output,
                        operation_dir=op_dir, explicit_held_tickers=["HPG"], ensure_runtime=False,
                        run_dashboard_tools=False)


def test_interrupted_refresh_keeps_previous_session_surface_intact(monkeypatch, tmp_path, no_network):
    output = tmp_path / "private-dashboard"
    assert _build(tmp_path / "a", PREV_SESSION, output)["status"] == "READY"
    before = _surface_bytes(output)

    def interrupted(*_a, **_k):  # after build_info: the old in-place mixed-session window
        raise KeyboardInterrupt()

    monkeypatch.setattr(pos, "_version_html_assets", interrupted)
    with pytest.raises(KeyboardInterrupt):
        _build(tmp_path / "b", NEW_SESSION, output)
    assert _surface_bytes(output) == before
    assert pos.verify_private_surface_session(output, PREV_SESSION)["status"] == "READY"
    assert pos.verify_private_surface_session(output, NEW_SESSION)["status"] != "READY"  # stale is visible
    assert not (tmp_path / "private-dashboard.staging").exists()


def test_failed_refresh_keeps_previous_and_successful_refresh_swaps(monkeypatch, tmp_path, no_network):
    output = tmp_path / "private-dashboard"
    _build(tmp_path / "a", PREV_SESSION, output)
    before = _surface_bytes(output)
    with pytest.raises(pos.PrivateOwnerSurfaceError):
        runtime, web, _, op_dir = _make_runtime_fixture(tmp_path / "c", session=NEW_SESSION, cockpit_session=PREV_SESSION)
        _materialize(session=NEW_SESSION, runtime_root=runtime, web_dir=web, output_dir=output, operation_dir=op_dir,
                     ensure_runtime=False, run_dashboard_tools=False)
    assert _surface_bytes(output) == before

    result = _build(tmp_path / "d", NEW_SESSION, output)
    assert result["status"] == "READY"
    assert result["output_dir"] == str(output.resolve())
    assert pos.verify_private_surface_session(output, NEW_SESSION)["status"] == "READY"
    assert not (tmp_path / "private-dashboard.staging").exists()
    assert not (tmp_path / "private-dashboard.previous").exists()


def test_staged_refresh_is_byte_identical_to_a_fresh_build(tmp_path, no_network, monkeypatch):
    class _FrozenClock(pos.datetime):  # both builds must share one wall-clock second
        @classmethod
        def now(cls, tz=None):
            return pos.datetime(2026, 12, 12, 17, 0, 0, tzinfo=tz)

    monkeypatch.setattr(pos, "datetime", _FrozenClock)
    fresh = tmp_path / "fresh"
    staged = tmp_path / "staged"
    _build(tmp_path / "a", PREV_SESSION, staged)
    runtime, web, _, op_dir = _make_runtime_fixture(tmp_path / "b", session=NEW_SESSION)
    for target in (staged, fresh):  # same exact-session inputs, staged-over-previous vs fresh
        _materialize(session=NEW_SESSION, runtime_root=runtime, web_dir=web, output_dir=target, operation_dir=op_dir,
                     explicit_held_tickers=["HPG"], ensure_runtime=False, run_dashboard_tools=False)
    staged_bytes, fresh_bytes = _surface_bytes(staged), _surface_bytes(fresh)
    assert set(fresh_bytes) <= set(staged_bytes)  # prior in-place behaviour also kept unrelated old files
    for rel, raw in fresh_bytes.items():
        if "logs/" in rel:
            continue  # observability logs carry wall-clock timestamps by design
        assert staged_bytes[rel] == raw, rel
    assert json.loads(staged_bytes["data/build_info.json"])["market_session"] == NEW_SESSION


def test_interrupted_swap_window_is_recovered_on_next_refresh(tmp_path, no_network):
    output = tmp_path / "private-dashboard"
    _build(tmp_path / "a", PREV_SESSION, output)
    previous = tmp_path / "private-dashboard.previous"
    output.rename(previous)  # crash between the two renames
    (tmp_path / "private-dashboard.staging").mkdir()  # and a stale partial staging tree
    assert pos.recover_interrupted_surface_swap(output) == "RESTORED_PREVIOUS+REMOVED_STALE_STAGING"
    assert pos.verify_private_surface_session(output, PREV_SESSION)["status"] == "READY"
    result = _build(tmp_path / "b", NEW_SESSION, output)
    assert result["staged_refresh"]["recovery"] == "NONE"
    assert pos.verify_private_surface_session(output, NEW_SESSION)["status"] == "READY"


def test_local_surface_imports_no_ai_client():
    source = Path(pos.__file__).read_text(encoding="utf-8")
    for module in ("openai", "anthropic", "google.generativeai", "genai", "ai_handoff_publication"):
        assert f"import {module}" not in source and f"from {module}" not in source


# --- Work B: warning coverage, ROE method, OCF/dividend limitations (display only) -----------------

from stocklookup_core.decision import vowner_fundamental_trends as vft  # noqa: E402

_REPO = Path(__file__).resolve().parents[1]


def _checks(**statuses: str) -> dict:
    base = {code: {"status": "CLEAR"} for code in vft.WARNING_CODES}
    base.update({code: {"status": status} for code, status in statuses.items()})
    return base


def test_row_warning_coverage_never_turns_missing_data_into_clear_or_warning():
    full = vft.row_warning_coverage(_checks())
    assert full["state"] == "NO_TRIGGER_FULL_COVERAGE" and full["evaluated_count"] == len(vft.WARNING_CODES)

    partial = vft.row_warning_coverage(_checks(DILUTION="INSUFFICIENT_HISTORY"))
    assert partial["state"] == "NO_TRIGGER_PARTIAL_COVERAGE"
    assert partial["inconclusive"] == ["DILUTION"] and partial["triggered"] == []

    bank = vft.row_warning_coverage(_checks(EARNINGS_NOT_BACKED_BY_CASH="NOT_APPLICABLE_ENTITY_CLASS"))
    assert bank["not_applicable"] == ["EARNINGS_NOT_BACKED_BY_CASH"]
    assert bank["applicable_count"] == len(vft.WARNING_CODES) - 1

    nothing = vft.row_warning_coverage({})
    assert nothing["state"] == "NOT_EVALUABLE" and nothing["evaluated_count"] == 0 and nothing["triggered"] == []

    trig = vft.row_warning_coverage(_checks(PROFIT_DECLINE_TTM="TRIGGERED", DILUTION="INSUFFICIENT_HISTORY"))
    assert trig["state"] == "TRIGGERED" and trig["triggered"] == ["PROFIT_DECLINE_TTM"]


def test_summary_keeps_denominators_and_zero_warning_disclaimer():
    rows = [
        {"warning_checks": _checks(DILUTION="INSUFFICIENT_HISTORY")},
        {"warning_checks": _checks(DILUTION="INSUFFICIENT_HISTORY", PROFIT_DECLINE_TTM="TRIGGERED")},
        {"warning_checks": _checks(DILUTION="INSUFFICIENT_HISTORY",
                                   EARNINGS_NOT_BACKED_BY_CASH="NOT_APPLICABLE_ENTITY_CLASS")},
    ]
    summary = vft.summarize_warning_coverage(rows)
    assert summary["note"] == vft.ZERO_WARNINGS_NOTE
    assert summary["ticker_count"] == 3
    dil = summary["per_check"]["DILUTION"]
    assert dil["evaluated"] == 0 and dil["inconclusive"] == 3 and dil["clear"] == 0 and dil["triggered"] == 0
    cash = summary["per_check"]["EARNINGS_NOT_BACKED_BY_CASH"]
    assert cash["not_applicable"] == 1 and cash["applicable"] == 2 and cash["clear"] == 2
    profit = summary["per_check"]["PROFIT_DECLINE_TTM"]
    assert profit["triggered"] == 1 and profit["clear"] == 2 and profit["evaluated"] == 3
    for check in summary["per_check"].values():
        assert check["applicable"] + check["not_applicable"] == check["ticker_count"] == 3
        assert check["evaluated"] + check["inconclusive"] == check["applicable"]


def test_builder_labels_roe_method_and_dividend_limits_without_changing_statuses(tmp_path):
    from tests import test_vowner_fundamental_trends as l4t

    pin = l4t._write_snapshot(tmp_path, l4t._corp_fixture_rows("HPG"))
    payload = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=_REPO, session_pin=pin, entity_profiles={"HPG": "corporate"})
    row = payload["rows"][0]
    assert row["metrics"]["roe_ttm"]["equity_definition"] == "PARENT_EQUITY_EXCLUDES_NCI"
    assert row["metrics"]["roe_ttm"]["method"] == vft.ROE_TTM_METHOD  # method follows the equity definition
    assert "total_owners_equity" in vft.ROE_TTM_METHOD_TOTAL_EQUITY and "NCI" in vft.ROE_TTM_METHOD_TOTAL_EQUITY
    assert 'label: "ROE TTM % (vốn CSH BQ)"' in vft.VOWNER_TRENDS_JS
    assert row["metrics"]["roe_ttm"]["value"] == pytest.approx(100 / 530, abs=1e-5)  # unchanged numerics
    assert row["warning_checks"]["DILUTION"]["status"] == "INSUFFICIENT_HISTORY"
    assert row["warning_coverage"]["state"] == "TRIGGERED"
    assert "DILUTION" in row["warning_coverage"]["inconclusive"]
    dividend = row["warning_checks"]["DIVIDEND_NOT_COVERED_BY_OCF"]
    assert dividend["status"] == "TRIGGERED"
    assert set(vft.DIVIDEND_COVERAGE_LIMITATIONS) <= set(dividend["limitations"])
    assert payload["warning_coverage"]["ticker_count"] == 1


# --- Work E: loopback port and source-transition staging ------------------------------------------

def test_private_dashboard_default_port_is_not_the_phonebox_port():
    from tools import open_private_dashboard as opd

    assert opd.DEFAULT_PORT == 8770 and opd.DEFAULT_PORT != 8765
    server, url = opd.start_loopback_server(_REPO, port=0)
    try:
        assert server.server_address[0] == "127.0.0.1" and url.startswith("http://127.0.0.1:")
    finally:
        server.server_close()


def test_pending_capacity_corrective_pins_archive_and_live_sources():
    import hashlib

    archive = _REPO / "tests/fixtures/private_dashboard_independence_v1_sources"
    block = json.loads((archive / "PENDING_CAPACITY_CORRECTIVE.json").read_text(encoding="utf-8"))
    assert block["status"] == "PENDING_INTEGRATION_NOT_APPLIED"
    assert block["release_authority"] == "NOT_GRANTED"
    assert block["new_capacity_measurement"] is block["whole_daily_requalification"] is False

    def sha(data: bytes) -> str:
        return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()

    from _capacity_receipt_chain import archived_source_bytes

    receipt = json.loads((_REPO / "config/owner_daily_capacity_qualification.json").read_bytes())
    for name in block["changed_source_paths"]:
        prior = block["prior_source_sha256_lf"][name]
        assert sha(archived_source_bytes(_REPO, "private_dashboard_independence_corrective", name, receipt=receipt)) == prior
        assert sha((_REPO / name).read_bytes()) == block["active_source_sha256_lf"][name]
        # Until the corrective is applied the receipt still pins the base sources (prior == receipt).
        if receipt["source_sha256"].get(name) != block["active_source_sha256_lf"][name]:
            assert receipt["source_sha256"][name] == prior
