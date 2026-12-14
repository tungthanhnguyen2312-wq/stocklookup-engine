"""Legacy ownership is historical; active leases still require the bound owner."""
import copy
from pathlib import Path

import pytest
import roadmap_execution_state as roadmap


def state_for(lifecycle, owner="Predecessor"):
    return {"milestones": [], "development_control": {
        "schema": roadmap.LANE_SCHEMA, "revision": 1, "history": [{}],
        "integration_agent": "Antigravity", "integration_branch": "ops/coordinator",
        "integration_worktree": str(Path.cwd()),
        "integration_owner_succession": [{"from_agent": "Predecessor", "to_agent": "Antigravity",
                                         "revision": 1, "owner_note": "Explicit Owner succession"}],
        "lanes": [{"milestone_id": "LEGACY", "mode": "IMPLEMENTATION", "state": lifecycle,
                   "responsible_agent": owner, "branch": "feature/legacy", "worktree": str(Path.cwd()),
                   "base_sha": "a" * 40, "checkpoint": "b" * 40, "domain": "legacy",
                   "authority_effect": "NONE", "admission_authority": {
                       "kind": "EXPLICIT_OWNER_DIRECTIVE", "note": "Preserve legacy lease"},
                   "allowed_paths": ["config/legacy.json"], "shared_paths": ["config/legacy.json"],
                   "lease_note": "Exact original lease", "dependencies": [], "provides": {},
                   "consumes": {}, "required_checks": ["legacy"], "history": []}]}}


@pytest.mark.parametrize("lifecycle", sorted(roadmap.LANE_STATES))
def test_recorded_predecessor_lease_is_valid_only_when_durable_or_terminal(lifecycle):
    state = state_for(lifecycle)
    before = copy.deepcopy(state)
    errors = roadmap.validate_development_control(state)
    allowed = lifecycle in {"COMPLETE_LOCAL", "MERGED_RELEASED", "ABANDONED"}
    assert ("LANE_SHARED_LEASE_NOT_INTEGRATION_OWNER:LEGACY" not in errors) is allowed
    assert state == before


@pytest.mark.parametrize("lifecycle", sorted(roadmap.LANE_STATES))
def test_unrecorded_owner_is_never_a_legacy_exception(lifecycle):
    assert "LANE_SHARED_LEASE_NOT_INTEGRATION_OWNER:LEGACY" in roadmap.validate_development_control(
        state_for(lifecycle, owner="Unrecorded"))


def test_bound_owner_keeps_active_lease_and_invalid_succession_is_refused():
    state = state_for("ACTIVE", owner="Antigravity")
    assert roadmap.validate_development_control(state) == []
    state["development_control"]["integration_owner_succession"][0]["to_agent"] = "Other"
    assert roadmap.validate_development_control(state) == ["LANE_INTEGRATION_OWNER_SUCCESSION_INVALID"]
