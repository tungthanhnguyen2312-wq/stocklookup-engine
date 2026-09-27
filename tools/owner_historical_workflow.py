"""Owner-facing, local-only dispatch over the existing historical research contracts.

Recovery acquisition is deliberately absent. A missing session must be recovered through the
separate, explicit RECOVERY_REPLAY command before it can be backfilled here.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Sequence

import historical_backfill_delivery as delivery
import historical_backfill_market_analysis as analysis
import next_session_preparation as preparation
import recovery_replay as recovery
from governed_trading_session_calendar import load_governed_trading_session_calendar


SUCCESS = 0
UNEXPECTED_FAILURE = 1
MISSING_EVIDENCE = 2
INTEGRITY_FAILURE = 3
INVALID_SESSION = 4
INCOMPLETE_ANALYSIS = 5


def _workspace(code_root: Path) -> Path:
    """Both a main checkout and its `worktrees/<name>` checkout share one local replay area."""
    root = code_root.resolve()
    return root.parent.parent if root.parent.name.lower() == "worktrees" else root.parent


def _roots(code_root: Path, session: str, recovery_root: Path | None,
           backfill_root: Path | None) -> tuple[Path, Path]:
    replay = _workspace(code_root) / "recovery-replay"
    if recovery_root is not None and not recovery_root.is_absolute():
        raise ValueError("RECOVERY_ROOT_NOT_ABSOLUTE")
    if backfill_root is not None and not backfill_root.is_absolute():
        raise ValueError("BACKFILL_ROOT_NOT_ABSOLUTE")
    return ((recovery_root or replay / session).resolve(),
            (backfill_root or replay / "historical-backfill" / session).resolve())


def _emit(payload: dict) -> int:
    """The first line is stable machine JSON; following lines summarize it for an operator."""
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    print(f"STOCK LOOKUP {payload['command'].upper()}: {payload['status']} ({payload['reason_code']})")
    print(f"Session: {payload['requested_target_session']} | Mode: {payload['execution_mode']} | Exit: {payload['exit_code']}")
    coverage = payload["coverage"] or {}
    counts = (f"attempted={coverage.get('total_attempted', coverage.get('attempted', 'unknown'))}, "
              f"exact={coverage.get('exact_session', 'unknown')}, "
              f"prep_eligible={coverage.get('next_session_prep_eligible', 'n/a')}")
    print(f"Evidence: {payload['evidence_root']} | Coverage: {counts}")
    print(f"Analysis: {payload['analysis_artifact_path']} | Research: {payload['research_summary_path']}")
    if payload["preparation_artifact_path"]:
        print(f"Preparation: {payload['preparation_artifact_path']}")
    print(f"Temporal: {payload['temporal_status']} | PIT: {payload['pit_status']} | Publication: {payload['publication']}")
    if payload.get("required_action"):
        print(f"Required action: {payload['required_action']}")
    return payload["exit_code"]


def _base(command: str, session: str, evidence_root: Path, backfill_root: Path) -> dict:
    return {
        "command": command, "status": "BLOCKED", "reason_code": "NOT_STARTED",
        "requested_target_session": session,
        "execution_mode": "HISTORICAL_BACKFILL" if command == "backfill" else "NEXT_SESSION_PREPARATION",
        "evidence_root": str(evidence_root), "coverage": None,
        "analysis_artifact_path": str(backfill_root / "analysis" / "deterministic_market_analysis.json"),
        "research_summary_path": str(backfill_root / "session" / "session_research_summary.md"),
        "preparation_artifact_path": None, "temporal_status": "NOT_ESTABLISHED",
        "pit_status": "NOT_ESTABLISHED", "publication": "NONE", "provider_calls": 0,
        "m1_live_acceptance_eligible": False, "exit_code": UNEXPECTED_FAILURE,
    }


def _fail(out: dict, code: int, reason: str, *, detail: str | None = None,
          required_action: str | None = None) -> int:
    out.update(status="BLOCKED", reason_code=reason, exit_code=code)
    if detail:
        out["detail"] = detail
    if required_action:
        out["required_action"] = required_action
    return _emit(out)


def _validate_closed_session(session: str, code_root: Path, now: datetime | None = None) -> str:
    try:
        if not isinstance(session, str) or session != date.fromisoformat(session).isoformat():
            raise ValueError("TARGET_SESSION_INVALID_FORMAT")
    except (TypeError, ValueError) as exc:
        raise ValueError("TARGET_SESSION_INVALID_FORMAT") from exc
    closed = recovery.validate_target_session(session, now=now)
    calendar_path = code_root / "config" / "governed_trading_session_calendar_v1.json"
    if calendar_path.is_file():
        calendar = load_governed_trading_session_calendar(calendar_path)
        # This retained calendar is explicitly bounded. Its silence after its final date
        # cannot be used to reject a later real session.
        if calendar.sessions[0] <= closed <= calendar.sessions[-1] and not calendar.is_valid_target(closed):
            raise ValueError("TARGET_SESSION_NOT_IN_GOVERNED_CALENDAR")
    return closed


def _validate_intended_session(baseline: str, intended: str) -> str:
    try:
        parsed = date.fromisoformat(intended)
    except (TypeError, ValueError) as exc:
        raise ValueError("NEXT_SESSION_INVALID_FORMAT") from exc
    if parsed.isoformat() != intended or parsed <= date.fromisoformat(baseline):
        raise ValueError("NEXT_SESSION_MUST_FOLLOW_BASELINE")
    if parsed.weekday() >= 5:
        raise ValueError("NEXT_SESSION_IS_A_WEEKEND")
    return intended


def _isolate(recovery_root: Path, backfill_root: Path,
             production_roots: Sequence[Path] | None = None) -> None:
    recovery.assert_isolated_roots({"recovery_root": recovery_root}, production_roots=production_roots)
    recovery.assert_isolated_roots({"historical_backfill_out": backfill_root},
                                   production_roots=production_roots, read_only_roots=[recovery_root])


def _required_recovery_files(root: Path) -> list[Path]:
    layout = recovery.RecoveryLayout(root / "output", root / "runtime", root / "state")
    return [layout.plan_path, layout.run_state_path, layout.quality_path,
            layout.reconstruction_path, layout.foreign_flow_path]


def _existing_backfill_files(root: Path) -> list[Path]:
    return [root / "analysis" / "deterministic_market_analysis.json",
            root / "analysis" / "analysis_input_manifest.json",
            root / "analysis" / "deterministic_market_analysis.md",
            *(root / "session" / name for name in (
                "evidence_packet.json", "research_posture.json", "ai_research_handoff.json",
                "dashboard_session.json", "session_research_summary.md"))]


def run_backfill(session: str, *, recovery_root: Path | None = None,
                 backfill_root: Path | None = None, code_root: Path,
                 now: datetime | None = None,
                 production_roots: Sequence[Path] | None = None) -> int:
    try:
        evidence, output = _roots(code_root, session, recovery_root, backfill_root)
    except ValueError as exc:
        return _fail(_base("backfill", session, recovery_root or Path("."), backfill_root or Path(".")),
                     INVALID_SESSION, str(exc))
    out = _base("backfill", session, evidence, output)
    try:
        _validate_closed_session(session, code_root, now)
    except (ValueError, recovery.RecoveryPlanError) as exc:
        return _fail(out, INVALID_SESSION, str(exc).split(":", 1)[0], detail=str(exc))
    try:
        _isolate(evidence, output, production_roots)
    except recovery.RecoveryIsolationError as exc:
        return _fail(out, INVALID_SESSION, "UNSAFE_LOCAL_ROOT", detail=str(exc))
    missing = [str(path) for path in _required_recovery_files(evidence) if not path.is_file()]
    if missing:
        return _fail(out, MISSING_EVIDENCE, "MISSING_RETAINED_RECOVERY_EVIDENCE",
                     detail=", ".join(missing),
                     required_action="Run the separate explicit RECOVERY_REPLAY for this target; provider acquisition requires its own acknowledgement.")
    existing = _existing_backfill_files(output)
    present = [path.is_file() for path in existing]
    if any(present) and not all(present):
        return _fail(out, INCOMPLETE_ANALYSIS, "INCOMPLETE_RETAINED_BACKFILL",
                     detail=", ".join(str(p) for p, found in zip(existing, present) if not found))
    try:
        if all(present):
            # The full forensic qualification still runs; previously retained analysis is reused
            # only after its identities, source hashes, lineage and session files are verified.
            verified = analysis.verify_evidence(code_root, evidence, session)
            if not verified["recon"]["per_ticker"]:
                return _fail(out, INVALID_SESSION, "TARGET_SESSION_NOT_PROVEN_BY_EXACT_BARS")
            baseline = preparation.load_baseline(output, evidence)
            if (output / "analysis" / "deterministic_market_analysis.md").read_text(encoding="utf-8") != analysis.render_md(baseline["analysis"]):
                raise ValueError("RETAINED_ANALYSIS_MARKDOWN_MISMATCH")
            delivered = delivery.deliver(output / "analysis", evidence, output / "session")
            result = baseline["analysis"]
            analysis_status = "REUSED_VERIFIED_BACKFILL"
        else:
            built = analysis.build_analysis(code_root=code_root, recovery_root=evidence, target_session=session)
            if not built["result"]["content"]["per_ticker"]:
                return _fail(out, INVALID_SESSION, "TARGET_SESSION_NOT_PROVEN_BY_EXACT_BARS")
            written = analysis.write_outputs(output / "analysis", built)
            delivered = delivery.deliver(output / "analysis", evidence, output / "session")
            result = written["result"]
            analysis_status = written["status"]
    except FileNotFoundError as exc:
        return _fail(out, INTEGRITY_FAILURE, "RETAINED_SOURCE_FILE_MISSING", detail=str(exc))
    except (analysis.EvidenceIntegrityError, analysis.ImmutableBackfillConflict, ValueError,
            KeyError, TypeError, OSError) as exc:
        reason = str(exc)
        code = INCOMPLETE_ANALYSIS if "NOT_COMPLETE" in reason or "INCOMPLETE" in reason else INTEGRITY_FAILURE
        return _fail(out, code, "HISTORICAL_BACKFILL_" + ("INCOMPLETE" if code == INCOMPLETE_ANALYSIS else "INTEGRITY_FAILURE"), detail=reason)
    except Exception as exc:  # noqa: BLE001 - owner CLI must return its operational exit code
        return _fail(out, UNEXPECTED_FAILURE, "UNEXPECTED_OPERATIONAL_FAILURE", detail=f"{type(exc).__name__}:{exc}")
    out.update(status="OK", reason_code=analysis_status, exit_code=SUCCESS,
               coverage={"attempted": result["content"]["cohorts"]["ACQUISITION_ATTEMPT_COHORT"]["count"],
                         "exact_session": len(result["content"]["per_ticker"])},
               temporal_status="SESSION_RECONSTRUCTED_NOT_PIT_QUALIFIED",
               pit_status="NOT_PIT_QUALIFIED", publication="LOCAL_SESSION_ARTIFACTS_ONLY",
               observation_session=result["temporal"]["observation_time"],
               executed_at=result["temporal"]["executed_at"],
               acquired_at_min=result["temporal"]["acquired_at_min"],
               acquired_at_max=result["temporal"]["acquired_at_max"],
               knowledge_available_at=result["temporal"]["knowledge_available_at"],
               source_provenance=result["temporal"]["source_provenance"],
               canonical_content_sha256=result["canonical_content_sha256"],
               session_artifact_identities=delivered["artifacts"])
    return _emit(out)


def run_preparation(baseline_session: str, next_session: str, *, recovery_root: Path | None = None,
                    backfill_root: Path | None = None, code_root: Path,
                    now: datetime | None = None,
                    production_roots: Sequence[Path] | None = None) -> int:
    try:
        evidence, output = _roots(code_root, baseline_session, recovery_root, backfill_root)
    except ValueError as exc:
        return _fail(_base("prepare-next-session", baseline_session,
                           recovery_root or Path("."), backfill_root or Path(".")), INVALID_SESSION, str(exc))
    out = _base("prepare-next-session", baseline_session, evidence, output)
    out["intended_next_session"] = next_session
    try:
        _validate_closed_session(baseline_session, code_root, now)
        _validate_intended_session(baseline_session, next_session)
    except (ValueError, recovery.RecoveryPlanError) as exc:
        return _fail(out, INVALID_SESSION, str(exc).split(":", 1)[0], detail=str(exc))
    try:
        _isolate(evidence, output, production_roots)
    except recovery.RecoveryIsolationError as exc:
        return _fail(out, INVALID_SESSION, "UNSAFE_LOCAL_ROOT", detail=str(exc))
    expected = _existing_backfill_files(output)
    missing = [str(path) for path in expected if not path.is_file()]
    if missing:
        partial = len(missing) != len(expected)
        return _fail(out, INCOMPLETE_ANALYSIS if partial else MISSING_EVIDENCE,
                     "INCOMPLETE_RETAINED_BACKFILL" if partial else "COMPLETED_HISTORICAL_BACKFILL_MISSING",
                     detail=", ".join(missing),
                     required_action=f"Run stocklookup.ps1 backfill --session {baseline_session} after explicit recovery evidence is retained.")
    try:
        baseline = preparation.load_baseline(output, evidence)
        if baseline["analysis"]["target_session"] != baseline_session:
            return _fail(out, INTEGRITY_FAILURE, "BASELINE_SESSION_MISMATCH")
        if (output / "analysis" / "deterministic_market_analysis.md").read_text(encoding="utf-8") != analysis.render_md(baseline["analysis"]):
            return _fail(out, INTEGRITY_FAILURE, "RETAINED_ANALYSIS_MARKDOWN_MISMATCH")
        delivery.deliver(output / "analysis", evidence, output / "session")
        product = preparation.build(baseline, next_session)
        watch = preparation.shortlist(product)
        destination = output / f"next-session-{next_session}"
        if destination.exists() and (destination.is_symlink() or destination.resolve().parent != output):
            return _fail(out, INTEGRITY_FAILURE, "PREPARATION_OUTPUT_ROOT_REDIRECTED")
        paths = [destination / "next_session_preparation.json", destination / "next_session_watchlist.json",
                 destination / "next_session_market_playbook.md"]
        present = [path.is_file() for path in paths]
        if any(present) and not all(present):
            return _fail(out, INCOMPLETE_ANALYSIS, "INCOMPLETE_RETAINED_PREPARATION",
                         detail=", ".join(str(path) for path, found in zip(paths, present) if not found))
        preparation.write_stable(paths[0], product)
        preparation.write_stable(paths[1], watch)
        preparation.write_stable(paths[2], preparation.render_markdown(product, watch))
    except FileNotFoundError as exc:
        return _fail(out, INTEGRITY_FAILURE, "RETAINED_SOURCE_FILE_MISSING", detail=str(exc))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return _fail(out, INTEGRITY_FAILURE, "PREPARATION_INTEGRITY_FAILURE", detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        return _fail(out, UNEXPECTED_FAILURE, "UNEXPECTED_OPERATIONAL_FAILURE", detail=f"{type(exc).__name__}:{exc}")
    out.update(status="OK", reason_code="PREPARATION_WRITTEN_OR_UNCHANGED", exit_code=SUCCESS,
               coverage=product["coverage"], temporal_status="SESSION_RECONSTRUCTED_NOT_PIT_QUALIFIED",
               pit_status="NOT_PIT_QUALIFIED", publication="LOCAL_ONLY",
               observation_session=baseline["analysis"]["temporal"]["observation_time"],
               executed_at=baseline["analysis"]["temporal"]["executed_at"],
               acquired_at_min=baseline["analysis"]["temporal"]["acquired_at_min"],
               acquired_at_max=baseline["analysis"]["temporal"]["acquired_at_max"],
               knowledge_available_at=baseline["analysis"]["temporal"]["knowledge_available_at"],
               source_provenance=baseline["analysis"]["temporal"]["source_provenance"],
               preparation_artifact_path=str(destination / "next_session_preparation.json"),
               watchlist_artifact_path=str(destination / "next_session_watchlist.json"),
               market_playbook_path=str(destination / "next_session_market_playbook.md"),
               preparation_identity=product["artifact_identity"])
    return _emit(out)
