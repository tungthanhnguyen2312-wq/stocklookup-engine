"""Receipt trust for feedback sources.

The digest covers the fingerprint helper, this module, the receipt reader, the
hash and stream implementation, and the retention validation those receipts store.
An evaluator-only edit of ``prospective_feedback_streaming`` does not invalidate a
receipt. A change to any unit below does. Without a matching digest the caller
hashes the file.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

_DIGEST: str | None = None

# Ordered live sources for the feedback digest. The basename is the historical
# label. Keep the storage verification units separate from evaluator code.
FEEDBACK_MODULES = (
    "stocklookup_core.decision.prospective_decision_outcome_feedback",
    "stocklookup_core.decision.integrated_decision_prospective_feedback",
    "stocklookup_core.evidence.prospective_decision_retention",
    "stocklookup_core.decision.prospective_decision_outcome_measurement",
    "stocklookup_core.decision.prospective_feedback_streaming",
    "stocklookup_core.evidence.bounded_artifact_stream",
    "stocklookup_core.evidence.session_bar_integrity",
    "stocklookup_core.financial.fundamental_signal_consumption_contract",
    "stocklookup_core.evidence.governed_session_chain",
    "stocklookup_core.evidence.prospective_pit_capture_retention",
    "stocklookup_core.decision.daily_session_level2_package",
)

_UNITS = (
    "stocklookup_core.evidence.source_file_fingerprint",
    "stocklookup_core.evidence.source_verifier",
    "stocklookup_core.evidence.source_verifier_receipts",
    "stocklookup_core.evidence.storage_portability",
    "stocklookup_core.evidence.bounded_artifact_stream",
    "stocklookup_core.evidence.prospective_decision_retention",
    "stocklookup_core.evidence.retained_evidence_catalog",
)


def verification_units() -> tuple[str, ...]:
    """Modules whose bytes are the verifier. The streaming evaluator is not one of them."""
    return _UNITS


def reset_verification_code_digest() -> None:
    global _DIGEST
    _DIGEST = None


def unit_path(name: str) -> Path:
    """File for a verifier unit. Reading the path does not import the module."""
    return Path(__file__).resolve().parents[2].joinpath(*name.split(".")).with_suffix(".py")


def verification_code_digest() -> str:
    """SHA-256 of each verifier unit, normalized to LF. The streaming evaluator is not included."""
    global _DIGEST
    if _DIGEST is None:
        digest = hashlib.sha256()
        for name in _UNITS:
            payload = unit_path(name).read_bytes().replace(b"\r\n", b"\n")
            digest.update(hashlib.sha256(payload).digest())
        _DIGEST = digest.hexdigest()
    return _DIGEST
