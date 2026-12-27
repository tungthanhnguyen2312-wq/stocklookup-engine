"""Dedicated, session-addressed record of post-handoff presentation-projection binding state.

``canonical_daily_operation.py``'s own persisted ``daily_operation_record.json`` deliberately
excludes ``post_handoff_*`` fields (signal velocity, flow-price divergence, the presentation
projection itself, the runtime restage outcome): their status can genuinely vary run-to-run
(a transient network hiccup, a cohort maturing later) without meaning the sealed Daily Producer
result changed -- see that module's own ``persistable`` exclusion set. That is correct for the
immutable analytical record, but it means nothing governed can answer "was a presentation
projection actually collected and lineage-verified for this exact session" without re-deriving
it. This module is that dedicated, additive answer: written once by ``canonical_daily_
operation.py`` right after it computes the post-handoff block, and read by the owner journal
(to decide whether ``PRESENTATION_BOUND`` may be recorded), the release-ready runtime
materializer (to know what to restage on a completed-session replay), and the AI handoff
publisher (to expose the same identities additively). See
CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1.

Never a decision input, never analytical authority -- presentation/research-observer state only.
Read/write here never raises: a missing or corrupted attestation is simply "not attested yet",
exactly like ``owner_daily_journal.read_journal``.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Mapping

CONTRACT_VERSION = "post_handoff_presentation_attestation/v1"

BOUND = "BOUND"
LEGITIMATE_UNAVAILABLE = "LEGITIMATE_UNAVAILABLE"
UNKNOWN = "UNKNOWN"
DEFERRED = "DEFERRED_TO_WEEKLY"
POST_FEEDBACK = Path("prospective-decision-outcome-feedback-post-handoff-v1")
FEEDBACK_FILE = "prospective_decision_feedback_artifact.json"


def should_run_feedback(session, last_publication, calendar, *, daily=False):
    """Require continuous, undisputed calendar coverage through the next ISO week."""
    if daily or not last_publication or not calendar or not calendar.get("segments"):
        return True
    today = date.fromisoformat(session)
    monday = today - timedelta(days=today.weekday())
    previous = (monday - timedelta(days=7)).isoformat()
    following = (monday + timedelta(days=7)).isoformat()
    start = monday.isoformat()
    segment = next((part for part in calendar["segments"]
                    if part["start"] <= session <= part["end"]), None)
    if not segment or segment["end"] < following:
        return True
    sessions = segment["sessions"]
    if session not in sessions or last_publication not in sessions or last_publication >= session:
        return True
    if any(last_publication <= day < following
           for conflict in calendar.get("overlap_disagreements", ()) for day in conflict["sessions"]):
        return True
    prior_close = max((day for day in sessions if previous <= day < start), default=None)
    return (not prior_close or last_publication < prior_close
            or not any(session < day < following for day in sessions))


def latest_feedback(evidence_root, session):
    """Find the newest sealed publication at or before the requested session."""
    from stocklookup_core.evidence.feedback_publication import PublishedFeedback, open_feedback

    family = Path(evidence_root) / POST_FEEDBACK
    for path in sorted(family.glob("*/" + FEEDBACK_FILE), reverse=True):
        day = path.parent.name
        if day > session or not path.with_name(path.name + ".complete.json").is_file():
            continue
        try:
            valid_day = date.fromisoformat(day).isoformat() == day
        except ValueError:
            continue
        if not valid_day:
            continue
        reader = open_feedback(path)
        if (not isinstance(reader, PublishedFeedback) or reader.manifest["session"] != day
                or reader.manifest["stage"] != "POST_HANDOFF"):
            return None
        return path
    return None


def feedback_summary(feedback):
    result = {"status": feedback.get("status"), "identity": feedback.get("artifact_identity")}
    for field in ("reason_code", "last_publication_session"):
        if feedback.get(field):
            result[field] = feedback[field]
    return result


def deferred_feedback_path(evidence_root, session):
    """Bind a skipped session to the publication recorded at deferral time."""
    from stocklookup_core.acquisition.feedback_resource_guard import _read_small_json

    family = Path(evidence_root) / POST_FEEDBACK
    status = _read_small_json(family / session / (FEEDBACK_FILE + ".status.json")) or {}
    last = status.get("last_publication_session")
    if (status.get("status") != DEFERRED or status.get("session") != session
            or not isinstance(last, str) or last >= session or status.get("artifact_identity")):
        return None
    path = latest_feedback(evidence_root, last)
    return path if path and path.parent.name == last else None


def attestation_path(output_root: Path, session: str) -> Path:
    return Path(output_root) / "operations-review" / "post-handoff-presentation-attestation-v1" / session / "attestation.json"


def write_attestation(
    output_root: Path,
    session: str,
    *,
    presentation_projection: Mapping[str, Any],
    signal_velocity: Mapping[str, Any] | None = None,
    current_foreign_flow_enrichment: Mapping[str, Any] | None = None,
    flow_price_divergence: Mapping[str, Any] | None = None,
    post_handoff_prospective_decision_feedback: Mapping[str, Any] | None = None,
    runtime_restage: Mapping[str, Any] | None = None,
    daily_producer_run_identity: str | None = None,
    canonical_daily_operation_identity: str | None = None,
    thesis_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Best-effort: called by ``canonical_daily_operation.py`` only after the already-completed
    Daily Producer result and AI handoff sealing -- a write failure here (disk full, permissions)
    must never revise or block the already-sealed Daily result. The caller is expected to wrap
    this in its own non-blocking try/except, exactly like every other post-handoff observer in
    ``canonical_post_close_pipeline.py``."""
    record = {
        "contract_version": CONTRACT_VERSION,
        "session": session,
        "presentation_projection": dict(presentation_projection),
        "signal_velocity": dict(signal_velocity) if signal_velocity else None,
        "current_foreign_flow_enrichment": (
            dict(current_foreign_flow_enrichment) if current_foreign_flow_enrichment else None
        ),
        "flow_price_divergence_shadow": dict(flow_price_divergence) if flow_price_divergence else None,
        "post_handoff_prospective_decision_feedback": (
            dict(post_handoff_prospective_decision_feedback) if post_handoff_prospective_decision_feedback else None
        ),
        "runtime_restage": dict(runtime_restage) if runtime_restage else None,
        "sealed_producer_workspace_artifact_identity": presentation_projection.get(
            "sealed_producer_workspace_artifact_identity"
        ),
        "daily_producer_run_identity": daily_producer_run_identity,
        "canonical_daily_operation_identity": canonical_daily_operation_identity,
    }
    path = attestation_path(output_root, session)
    if thesis_evidence is not None:record["thesis_evidence"]=dict(thesis_evidence)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return record


def read_attestation(output_root: Path, session: str) -> dict[str, Any] | None:
    """Read-only. Never raises: a missing or corrupted attestation is simply "not attested yet".

    Split code/evidence roots (2026-10-19 T: cutover): the kernel writes the attestation under
    the operation-output root while the owner workflow asks with the Producer checkout. The
    attestation is looked up in the governed evidence roots only, never an arbitrary path.
    """
    from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
    path = next(
        (candidate for candidate in (attestation_path(base, session) for base in governed_evidence_roots(output_root))
         if candidate.is_file()),
        attestation_path(output_root, session),
    )
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def presentation_bound_state(attestation: Mapping[str, Any] | None) -> str:
    """Classify what the owner journal may durably conclude about presentation binding.

    ``BOUND``: the projection was collected AND lineage-verified against the sealed Producer
    Workspace (``restage_runtime_with_presentation_projection`` would actually apply it).
    ``LEGITIMATE_UNAVAILABLE``: the projection genuinely could not be produced (a declared,
    explicit ``UNAVAILABLE`` -- not silence). ``UNKNOWN``: no attestation exists at all, or its
    shape does not support either conclusion -- the caller must NOT record ``PRESENTATION_BOUND``
    on this basis; "the kernel was expected to have attempted it" is never sufficient.
    """
    if not isinstance(attestation, Mapping):
        return UNKNOWN
    projection = attestation.get("presentation_projection")
    if not isinstance(projection, Mapping):
        return UNKNOWN
    status = projection.get("status")
    if status == "COLLECTED" and projection.get("lineage_status") == "VERIFIED_AGAINST_SEALED_PRODUCER_WORKSPACE":
        return BOUND
    if status == "UNAVAILABLE":
        return LEGITIMATE_UNAVAILABLE
    return UNKNOWN
