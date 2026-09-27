"""Execution-mode contract shared by Daily, historical backfill, and forensic recovery.

Mode changes eligibility and publication, never the observation's session date. In particular,
backfill data acquired later cannot be labelled as knowledge held on the target session.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

ORDINARY_DAILY = "ORDINARY_DAILY"
HISTORICAL_BACKFILL = "HISTORICAL_BACKFILL"
RECOVERY_REPLAY = "RECOVERY_REPLAY"
DIAGNOSTIC_OVERRIDE = "DIAGNOSTIC_OVERRIDE"


@dataclass(frozen=True)
class ExecutionContext:
    mode: str
    target_session: str
    executed_at: str
    acquired_at: str | None
    knowledge_available_at: str | None
    pit_status: str
    publication_policy: str

    def __post_init__(self) -> None:
        if self.mode not in {ORDINARY_DAILY, HISTORICAL_BACKFILL, RECOVERY_REPLAY, DIAGNOSTIC_OVERRIDE}:
            raise ValueError("UNKNOWN_EXECUTION_MODE")
        target = date.fromisoformat(self.target_session)
        executed = datetime.fromisoformat(self.executed_at)
        if executed.tzinfo is None or target > executed.date():
            raise ValueError("INVALID_EXECUTION_TIME_OR_TARGET_SESSION")
        acquired = datetime.fromisoformat(self.acquired_at) if self.acquired_at else None
        knowledge = datetime.fromisoformat(self.knowledge_available_at) if self.knowledge_available_at else None
        if acquired and (acquired.tzinfo is None or acquired > executed):
            raise ValueError("INVALID_ACQUISITION_TIME")
        if knowledge and (knowledge.tzinfo is None or (acquired and knowledge < acquired)):
            raise ValueError("KNOWLEDGE_BEFORE_ACQUISITION")
        if self.mode == RECOVERY_REPLAY and self.publication_policy != "FORBIDDEN":
            raise ValueError("RECOVERY_PUBLICATION_FORBIDDEN")
        if self.mode == HISTORICAL_BACKFILL:
            if acquired is None or knowledge is None:
                raise ValueError("BACKFILL_REQUIRES_ACQUIRED_AND_KNOWLEDGE_TIMES")
            if self.publication_policy != "LOCAL_SESSION_ARTIFACTS_ONLY":
                raise ValueError("BACKFILL_PUBLICATION_LOCAL_ONLY")
            if self.pit_status != "NOT_PIT_QUALIFIED":
                raise ValueError("BACKFILL_PIT_REQUIRES_SEPARATE_QUALIFICATION")

    @property
    def known_on_target_session(self) -> bool:
        """Only ORDINARY_DAILY acquires on the target session itself; later acquisition never is."""
        return self.mode == ORDINARY_DAILY

    @property
    def m1_live_acceptance_eligible(self) -> bool:
        return self.mode == ORDINARY_DAILY
