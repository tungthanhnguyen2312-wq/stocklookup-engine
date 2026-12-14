"""Existing atomic succession reconciles one proven already-released stale lane."""
import copy
import json
from pathlib import Path

import pytest
import roadmap_execution_state as res
from tools import stocklookup_roadmap as cli
from test_parallel_domain_control_plane import world, git, commit, add_lane, candidate, transition, load


@pytest.fixture
def released_world(world, monkeypatch):
    root, _, state_path, run = world
    stale, code = add_lane(world, "stale", "owned.py", agent="OwnerIntegrator")
    assert code == 0
    remaining, code = add_lane(world, "remaining", "remaining.py", agent="OwnerIntegrator")
    assert code == 0
    done, checkpoint = candidate(world, "durable", "config/durable.json", agent="OwnerIntegrator",
        shared_paths=["config/durable.json"], lease_note="preserve exact durable lease")
    assert transition(world, "durable", "COMPLETE_LOCAL", checkpoint) == 0
    git(root, "add", "docs/ROADMAP_STATE.json")
    git(root, "commit", "-qm", "record existing native admission")
    release_base = git(root, "rev-parse", "HEAD")
    commit(stale, "owned.py", "value = 1\n")
    candidate_sha = commit(stale, "formerly_unrecorded.py", "already released source\n")
    git(root, "merge", "--no-ff", "feature/stale", "-m", "Merge pull request #330 from acme/stale")
    merge_sha = git(root, "rev-parse", "HEAD")
    git(root, "push", "-q", "origin", "main")
    state = load(world)
    inventory = [{"milestone_id": l["milestone_id"], "state": l["state"], "checkpoint": l.get("checkpoint"),
                  "head": git(Path(l["worktree"]), "rev-parse", "HEAD")}
                 for l in state["development_control"]["lanes"] if l["state"] in res.TRANSFERABLE_LANE_STATES]
    spec = {"schema": "stocklookup_integration_owner_transfer/2",
        "expected_revision": state["development_control"]["revision"], "from_agent": "OwnerIntegrator",
        "to_agent": "Successor", "coordinator_head": merge_sha, "successor_lanes": inventory,
        "released_lanes": [{"milestone_id": "stale", "repository": "acme/engine", "pull_request": 330,
            "release_base_sha": release_base, "candidate_sha": candidate_sha, "merge_sha": merge_sha,
            "main_sha": merge_sha, "review_note": "Owner reviewed historical source release and exact live CI",
            "post_merge_ci": {"run_id": 123, "head_sha": merge_sha, "event": "push", "status": "completed",
                "conclusion": "success", "evidence_url": "https://github.com/acme/engine/actions/runs/123"}}]}
    actual_git = res.git_run
    # The only external-service binding mocked is GitHub's canonical origin URL;
    # all commit, worktree, merge and remote-main observations use real local Git.
    def github_origin(repo, *args):
        if args == ("remote", "get-url", "origin"):
            return 0, "https://github.com/acme/engine.git\n", ""
        return actual_git(repo, *args)
    monkeypatch.setattr(res, "git_run", github_origin)
    return world, spec, stale, remaining


def execute(world, spec, *, agent="Successor", owner=True):
    path = world[0].parent / "succession.json"
    path.write_text(json.dumps(spec), encoding="utf8")
    args = ["--transfer-integration-owner", "--transfer-spec", str(path), "--scope-note",
            "Owner explicitly approved bounded native succession corrective only", "--agent", agent]
    if owner:
        args.append("--owner-override")
    return world[3](*args)


def test_proven_release_reconciles_atomically_without_widening_scope_or_taking_durable_lease(released_world):
    world, spec, stale, remaining = released_world
    before = load(world)
    prefix = world[2].read_bytes().split(b'  "development_control": ')[0]
    assert res.evaluate(before, repo=world[0]).overall == "DRIFT_DETECTED"
    assert execute(world, spec) == 0
    after = load(world)
    assert world[2].read_bytes().startswith(prefix)
    old, new = before["development_control"], after["development_control"]
    assert new["revision"] == old["revision"] + 1
    assert new["integration_agent"] == "Successor" and new["history"][:-1] == old["history"]
    a, b = res.lane_by_id(before, "stale"), res.lane_by_id(after, "stale")
    assert b["state"] == "MERGED_RELEASED" and b["checkpoint"] == spec["released_lanes"][0]["candidate_sha"]
    assert b["release_sha"] == spec["released_lanes"][0]["merge_sha"]
    for key in a.keys() - {"state", "checkpoint", "history"}:
        assert b[key] == a[key]
    assert b["history"][:-1] == a["history"]
    assert b["history"][-1]["operation"] == "RECONCILE_ALREADY_RELEASED"
    assert b["history"][-1]["attested_by"] == "Successor"
    assert res.lane_by_id(after, "durable") == res.lane_by_id(before, "durable")
    assert res.lane_by_id(after, "remaining")["responsible_agent"] == "Successor"
    assert res.validate_development_control(after) == []
    assert res.evaluate(after, repo=world[0]).overall == "ON_TRACK"
    assert git(stale, "rev-parse", "HEAD") == b["checkpoint"]
    assert new["history"][-1]["reconciled_lanes"][0]["release_base_sha"] != b["base_sha"]
    stable = world[2].read_bytes()
    assert execute(world, spec) == 2  # exact prior revision cannot be reused
    assert world[2].read_bytes() == stable


BAD_RELEASE_PROOFS = ["revision", "coordinator_head", "candidate", "merge", "release_base", "main",
    "pr", "repository", "ci_head", "ci_event", "ci_status", "ci_failure", "ci_url", "ci_id", "ci_incomplete",
    "missing_inventory", "extra_inventory", "wrong_state", "wrong_checkpoint", "missing_release", "extra_proof",
    "review", "v1_drift", "wrong_actor", "no_owner"]


def _assert_invalid_release_proof_never_writes_native_state(released_world, bad):
    world, spec, _, _ = released_world
    proof = spec["released_lanes"][0]
    if bad == "revision": spec["expected_revision"] -= 1
    elif bad == "coordinator_head": spec["coordinator_head"] = world[1]
    elif bad == "candidate": proof["candidate_sha"] = world[1]
    elif bad == "merge": proof["merge_sha"] = proof["candidate_sha"]
    elif bad == "release_base": proof["release_base_sha"] = world[1]
    elif bad == "main": proof["main_sha"] = proof["candidate_sha"]
    elif bad == "pr": proof["pull_request"] = 331
    elif bad == "repository": proof["repository"] = "fake/engine"
    elif bad == "ci_head": proof["post_merge_ci"]["head_sha"] = proof["candidate_sha"]
    elif bad == "ci_event": proof["post_merge_ci"]["event"] = "pull_request"
    elif bad == "ci_status": proof["post_merge_ci"]["status"] = "in_progress"
    elif bad == "ci_failure": proof["post_merge_ci"]["conclusion"] = "failure"
    elif bad == "ci_url": proof["post_merge_ci"]["evidence_url"] = "https://example.invalid/fake"
    elif bad == "ci_id": proof["post_merge_ci"]["run_id"] = True
    elif bad == "ci_incomplete": proof["post_merge_ci"].pop("status")
    elif bad == "missing_inventory": spec["successor_lanes"] = spec["successor_lanes"][:1]
    elif bad == "extra_inventory": spec["successor_lanes"].append(dict(spec["successor_lanes"][0], milestone_id="durable"))
    elif bad == "wrong_state": spec["successor_lanes"][0]["state"] = "ACTIVE"
    elif bad == "wrong_checkpoint": spec["successor_lanes"][0]["checkpoint"] = world[1]
    elif bad == "missing_release": spec["released_lanes"] = []
    elif bad == "extra_proof": proof["ignore_errors"] = True
    elif bad == "review": proof["review_note"] = ""
    elif bad == "v1_drift":
        spec["schema"] = "stocklookup_integration_owner_transfer/1"
        spec.pop("released_lanes")
    stable = world[2].read_bytes()
    assert execute(world, spec, agent="OwnerIntegrator" if bad == "wrong_actor" else "Successor", owner=bad != "no_owner") == 2
    assert world[2].read_bytes() == stable


def test_invalid_release_proofs_never_write_native_state(released_world):
    # Reuse the unchanged real-Git world across pure proof mutations, avoiding
    # rebuilding four worktrees for each malformed field on Windows.
    world, spec, stale, remaining = released_world
    for bad in BAD_RELEASE_PROOFS:
        _assert_invalid_release_proof_never_writes_native_state((world, copy.deepcopy(spec), stale, remaining), bad)


@pytest.mark.parametrize("bad", ["dirty_coordinator", "untracked_coordinator", "moved_coordinator", "dirty_candidate",
    "untracked_candidate", "new_unmerged_candidate", "unrelated_lane", "unrelated_state", "moved_tracking", "unavailable_remote"])
def test_live_git_or_unrelated_failures_cannot_be_scoped_away(released_world, monkeypatch, bad):
    world, spec, stale, remaining = released_world
    if bad == "dirty_coordinator": (world[0] / "README.md").write_text("dirty\n")
    elif bad == "untracked_coordinator": (world[0] / "new.py").write_text("dirty\n")
    elif bad == "moved_coordinator": commit(world[0], "README.md", "moved\n")
    elif bad == "dirty_candidate": (stale / "owned.py").write_text("new uncommitted source\n")
    elif bad == "untracked_candidate": (stale / "untracked.py").write_text("untracked source\n")
    elif bad == "new_unmerged_candidate":
        head = commit(stale, "more_unrecorded.py", "not part of proven merge\n")
        spec["successor_lanes"][0]["head"] = head
        spec["released_lanes"][0]["candidate_sha"] = head
    elif bad == "unrelated_lane": commit(remaining, "not_owned.py", "unrelated defect\n")
    elif bad == "unrelated_state":
        state = load(world)
        state["implementation_lineage_head"] = "0" * 40
        world[2].write_text(json.dumps(state, indent=2))
    elif bad == "moved_tracking": git(world[0], "update-ref", "refs/remotes/origin/main", world[1])
    elif bad == "unavailable_remote":
        actual = res.git_run
        def unavailable(repo, *args):
            return (1, "", "offline") if args[:1] == ("ls-remote",) else actual(repo, *args)
        monkeypatch.setattr(res, "git_run", unavailable)
    stable = world[2].read_bytes()
    assert execute(world, spec) == 2
    assert world[2].read_bytes() == stable


def test_candidate_movement_during_native_publish_fails_before_cas(released_world, monkeypatch):
    world, spec, stale, _ = released_world
    stable = world[2].read_bytes()
    actual = cli._write_control
    def move_before_lock(path, original, control, **kwargs):
        commit(stale, "owned.py", "concurrent candidate writer\n")
        return actual(path, original, control, **kwargs)
    monkeypatch.setattr(cli, "_write_control", move_before_lock)
    assert execute(world, spec) == 2
    assert world[2].read_bytes() == stable


@pytest.mark.parametrize("field,value", [("state", "ACTIVE"), ("checkpoint", "non-null-stale-checkpoint")])
def test_reconciled_lane_inventory_binds_exact_state_and_checkpoint(released_world, capsys, field, value):
    world, spec, _, _ = released_world
    spec["successor_lanes"][0][field] = value
    stable = world[2].read_bytes()
    assert execute(world, spec) == 2
    assert "LANE_TRANSFER_LANE_STATE_CHANGED_RELOAD_REQUIRED:stale" in capsys.readouterr().err
    assert world[2].read_bytes() == stable
