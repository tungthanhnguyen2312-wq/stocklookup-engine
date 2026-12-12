"""Safe, versioned owner workflow for Canonical Daily, AI Git handoff, and Action Center.

The desktop .cmd only calls the paired PowerShell presentation script. This module is
deliberately testable and contains the workflow gates. Its Action Center step may use the
existing optional local portfolio contract, but no private artifact reaches Git publication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RUNTIME = ROOT.parent / "dashboard-runtime"
DEFAULT_HANDOFF_REPO = ROOT.parent / "stocklookup-ai-handoffs"
# The external owner result/log root -- the same workspace-level directory the desktop one-click
# launcher (tools/run_owner_daily.ps1, $logDir) writes to. Never inside the Producer checkout:
# validate_result_path() refuses that (RESULT_PATH_INSIDE_PRODUCER_CHECKOUT).
DEFAULT_RESULT_LOG_ROOT = ROOT.parent / "run-logs"
DAILY_STATE_ALLOWLIST = ("config/daily_research_session_input_registry.json",)
SESSION_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def bind_active_workspace(root: Path, binding_path: Path | None = None) -> None:
    """Enforce the operator's sole writer even in a shell with stale environment.

    No binding preserves the legacy C workflow. Installing/removing the small
    owner-local binding is a separately qualified operational cutover/rollback.
    This runs before journal, log or provider work; it never changes evidence.
    """
    binding_path = binding_path or Path.home() / ".stocklookup" / "active_workspace.json"
    if not binding_path.exists() and not binding_path.is_symlink() and not binding_path.is_junction():
        return
    try:
        if binding_path.stat().st_size > 1024 * 1024:
            raise ValueError("binding too large")
        binding = json.loads(binding_path.read_bytes())
        if (set(binding) != {"schema", "profile_path", "profile_sha256", "python_path"}
                or binding["schema"] != "stocklookup_active_workspace/v1"):
            raise ValueError("binding schema")
        selected = Path(binding["profile_path"])
        if not selected.is_absolute() or any(
                p.is_symlink() or p.is_junction()
                for p in (binding_path, *binding_path.parents, selected, *selected.parents)):
            raise ValueError("binding/profile path redirected or relative")
        if selected.stat().st_size > 1024 * 1024:
            raise ValueError("profile too large")
        raw = selected.read_bytes()
        if hashlib.sha256(raw).hexdigest() != binding["profile_sha256"]:
            raise ValueError("active profile hash mismatch")
        profile = json.loads(raw)
        if profile.get("schema") != "stocklookup_workspace/v1":
            raise ValueError("workspace schema")
        if Path(profile["roles"]["producer"]).resolve() != root.resolve():
            raise ValueError("checkout is not the active production writer")
        python = Path(binding["python_path"])
        if (not python.is_absolute() or not python.is_file()
                or python.resolve() != Path(sys.executable).resolve()):
            raise ValueError("interpreter is not the active production Python")
        configured = os.environ.get("STOCK_LOOKUP_WORKSPACE_PROFILE", "").strip()
        if configured and Path(configured).resolve() != selected.resolve():
            raise ValueError("stale workspace environment")
        configured_python = os.environ.get("STOCK_LOOKUP_PYTHON", "").strip()
        if configured_python and Path(configured_python).resolve() != python.resolve():
            raise ValueError("stale Python environment")
        # The existing volume, capacity, role and release guards still qualify it.
        os.environ["STOCK_LOOKUP_WORKSPACE_PROFILE"] = str(selected)
        os.environ["STOCK_LOOKUP_PYTHON"] = str(python)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("ACTIVE_WORKSPACE_REFUSED:" + str(exc)) from exc


bind_active_workspace(ROOT)

from runtime_paths import workspace_path, workspace_profile, workspace_environment, runtime_root as configured_runtime_root
DEFAULT_RUNTIME = configured_runtime_root(DEFAULT_RUNTIME)
DEFAULT_HANDOFF_REPO = workspace_path("handoff", DEFAULT_HANDOFF_REPO)
DEFAULT_RESULT_LOG_ROOT = workspace_path("logs", DEFAULT_RESULT_LOG_ROOT)
from release_checkout_identity import CANONICAL_WEB_ROOT, origin_matches_checkout, origin_repository  # noqa: E402
# Publication imports pull in pandas/NumPy and the full analytical graph. Admission
# needs none of that graph; resolve it only when its existing consumer runs.
def materialize_release_ready_runtime(*args, **kwargs):
    from canonical_dashboard_runtime_release import materialize_release_ready_runtime as materialize
    return materialize(*args, **kwargs)


def materialize_canonical_trusted_subset(*args, **kwargs):
    from canonical_trusted_subset_release import materialize_canonical_trusted_subset as materialize
    return materialize(*args, **kwargs)


def __getattr__(name):
    # Preserve the existing exception exports for callers without eager imports.
    if name == "CanonicalRuntimeReleaseError":
        from canonical_dashboard_runtime_release import CanonicalRuntimeReleaseError
        return CanonicalRuntimeReleaseError
    if name == "CanonicalTrustedSubsetError":
        from canonical_trusted_subset_release import CanonicalTrustedSubsetError
        return CanonicalTrustedSubsetError
    raise AttributeError(name)
from stocklookup_core.acquisition.checkout_cleanliness_contract import (  # noqa: E402
    CONSUMER_APPROVED_UNTRACKED_PREFIXES, classify_checkout_cleanliness,
)
from pending_session_input_freeze import (  # noqa: E402
    classify_pending_input_freeze, pending_registry_sessions, registry_text_committing_session,
)
from governed_publication_completion import (  # noqa: E402
    resolve_dashboard_origin_main_sha,
    verify_existing_publication_completion,
)
import stocklookup_core.acquisition.owner_daily_journal as journal  # noqa: E402
from stocklookup_core.evidence.record_subtree_codec import RecordSubtreeCodecError, decode_record  # noqa: E402
from owner_daily_progress import OwnerDailyProgress, PHASES, PROGRESS_PATH_ENV, safe_progress_path, recent_phase_estimates  # noqa: E402
from owner_daily_progress import WORKFLOW_CORE_AI, WORKFLOW_FULL_PUBLISH  # noqa: E402
from owner_daily_progress import RUN_ID_ENV, RUN_STARTED_AT_ENV, RUN_STARTED_MONOTONIC_ENV  # noqa: E402

DEFAULT_WEB_DIR = CANONICAL_WEB_ROOT


class OwnerDailyError(RuntimeError):
    def __init__(self, step: str, reason: str, hint: str = "", *, capacity_diagnostics=None,
                 financial_registry_inputs=None) -> None:
        super().__init__(reason)
        self.step, self.reason, self.hint = step, reason, hint
        self.capacity_diagnostics = capacity_diagnostics
        self.financial_registry_inputs = financial_registry_inputs


def _last_capacity_stage(telemetry) -> dict[str, Any] | None:
    """Read a bounded sidecar tail after the child stops; never sample an artifact.

    Parent and child intentionally have separate telemetry instances. Match the
    run ID so stale events cannot describe this capacity failure.
    """
    if telemetry is None or telemetry.progress_path is None:
        return None
    try:
        with telemetry.progress_path.open("rb") as handle:
            handle.seek(0, 2)
            start = max(0, handle.tell() - 256 * 1024)
            handle.seek(start)
            if start:
                handle.readline()
            lines = handle.read().splitlines()
        for line in reversed(lines):
            try:
                event = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if (isinstance(event, dict) and event.get("run_id") == telemetry.run_id
                    and event.get("writer_role") == "DAILY_CHILD" and event.get("subtask")):
                return {key: event.get(key) for key in (
                    "timestamp", "session", "component", "subtask", "status", "writer_pid")}
    except OSError:
        pass
    return None


# OWNER_DAILY_AI_HANDOFF_IMPORT_RECOVERY_20261012: set only on the one relaunch below, to the
# Producer HEAD the relaunched process was started on.
CODE_HEAD_ENV = "STOCK_LOOKUP_OWNER_DAILY_CODE_HEAD"
RELAUNCH_PATH_ENV = "STOCK_LOOKUP_OWNER_DAILY_RELAUNCH_PATH"
RELAUNCH_EXIT = 75


class ProducerCodeAdvanced(Exception):
    """Phase 1 fast-forwarded the Producer checkout this process imported its code from.

    Every module this process already imported is the pre-pull code, while every later lazy
    import (and every Daily subprocess) reads the fast-forwarded tree: on 2026-10-12 the pre-pull
    ``resolve_m1_handoff_authority`` executed ``import daily_integrated_decision_brief`` after the
    pull had relocated that root module into ``stocklookup_core.decision``. No later phase may
    run on that mixed code; ``main`` relaunches this same entrypoint once on the new HEAD.
    """

    def __init__(self, head: str) -> None:
        super().__init__(head)
        self.head = head


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                            text=True, encoding="utf-8", check=False)
    if result.returncode:
        raise OwnerDailyError("Repository preflight", "GIT_" + args[0].upper() + ":" +
                              (result.stderr.strip() or result.stdout.strip()),
                              "Resolve the Git error and run again.")
    return result.stdout.strip()


def _git_unstripped(root: Path, *args: str) -> str:
    """Like `_git`, but returns raw stdout with no whole-string whitespace trim.

    `_git`'s `.strip()` is safe for every scalar HEAD/branch/remote-url caller, but
    `_tracked_changes` depends on each `git status --porcelain` line's exact fixed 3-character
    ``XY `` status prefix (2 status columns + 1 separating space) to recover the path via a
    fixed-offset slice. When the very first record's status code starts with a space (e.g.
    ``" M path"`` for an unstaged-only modification), a whole-string `.strip()` silently eats
    that leading space before the text is even split into lines, shifting every downstream
    fixed-offset slice one character into the path.
    """
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                            text=True, encoding="utf-8", check=False)
    if result.returncode:
        raise OwnerDailyError("Repository preflight", "GIT_" + args[0].upper() + ":" +
                              (result.stderr.strip() or result.stdout.strip()),
                              "Resolve the Git error and run again.")
    return result.stdout


def _tracked_changes(root: Path) -> list[str]:
    return [line for line in _git_unstripped(root, "status", "--porcelain", "--untracked-files=no").splitlines() if line]


# Porcelain XY codes a pending, not-yet-committed Daily registry update may legitimately carry:
# an in-place modification that is unstaged, staged, or both. Deletion/rename/add/conflict never.
_PENDING_DAILY_STATE_STATUS_CODES = frozenset({" M", "M ", "MM"})


def _is_sole_pending_daily_state_diff(root: Path) -> bool:
    lines = _tracked_changes(root)
    return bool(lines) and all(
        line[:2] in _PENDING_DAILY_STATE_STATUS_CODES and line[3:].replace("\\", "/") == DAILY_STATE_ALLOWLIST[0]
        for line in lines
    )


def _is_exact_pending_daily_commit(root: Path, session: str) -> bool:
    """Recognize one unpublished, additive session commit; never general ahead work."""
    if not SESSION_RE.fullmatch(session):
        return False
    if _git(root, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:] != [
            _git(root, "rev-parse", "origin/main")]:
        return False
    if _git(root, "log", "-1", "--format=%B") != f"daily: retain {session} completed session":
        return False
    if _git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").splitlines() != list(DAILY_STATE_ALLOWLIST):
        return False
    try:
        before = json.loads(_git(root, "show", f"HEAD^:{DAILY_STATE_ALLOWLIST[0]}"))
        after = json.loads(_git(root, "show", f"HEAD:{DAILY_STATE_ALLOWLIST[0]}"))
        work = _load(root / DAILY_STATE_ALLOWLIST[0])
        if set(before) != set(after):
            return False
        for ledger in ("sessions", "completed_sessions"):
            if session in before[ledger] or session not in after[ledger]:
                return False
            if after[ledger][session] != work[ledger][session]:
                return False
            remaining = dict(after[ledger])
            del remaining[session]
            if remaining != before[ledger]:
                return False
        return (all(before[k] == after[k] for k in before if k not in ("sessions", "completed_sessions"))
                and after["completed_sessions"][session].get("status") == "COMPLETED_RETAINED_EVIDENCE"
                and after["completed_sessions"][session].get("trading_day_valid") is True)
    except (ValueError, KeyError, TypeError):
        return False


def preflight_repository(root: Path, *, expected_name: str, expected_remote_fragment: str,
                         completed_session: str | None = None,
                         runtime_root: Path | None = None,
                         approved_untracked_prefixes: tuple[str, ...] | None = None) -> dict[str, str]:
    """Synchronize a clean main checkout only by safe fast-forward; never discard work.

    ``completed_session`` (explicit replay / verified auto-resume only) is the ONE narrow
    exception to the clean-checkout rule, for a Daily whose analytical kernel completed but was
    interrupted before ``commit_daily_state``: the governed Daily registry may then be the sole
    tracked diff. It is tolerated only when (a) it is exactly that one path as an in-place
    modification, (b) no unsafe untracked path exists, (c) local HEAD already equals the freshly
    fetched ``origin/main`` -- never a pull/fast-forward across a dirty tracked file -- and (d)
    ``verify_daily_completion`` proves ``completed_session`` already passed every canonical
    LOCAL_COMPLETE / retained-evidence gate. The registry itself is then committed and pushed by
    the existing ``commit_daily_state``. A fresh Daily (``completed_session=None``) still refuses
    every other tracked change. Its one exception is a sole additive pre-Producer input freeze
    classified by ``pending_session_input_freeze``: status ``PENDING_INPUT_FREEZE_AT_ORIGIN_MAIN``.
    That freeze is not Daily completion, is not committed here, and is refused without pulling
    when HEAD is not already ``origin/main``.

    A completed-session replay also admits one exact additive Daily commit whose sole parent
    is freshly fetched origin/main. Its session rows must still match the working registry;
    any remaining diff must independently qualify as unsealed input freezes. Completion is
    verified before admission. Publication retries the existing commit's push without
    creating another commit. All other ahead/diverged histories still fail closed.
    """
    root = root.resolve()
    if root.name != expected_name or not (root / ".git").exists():
        raise OwnerDailyError("Repository preflight", "WRONG_REPOSITORY", f"Expected {expected_name} checkout.")
    remote = _git(root, "remote", "get-url", "origin")
    # A GitHub origin must be exactly one admitted for this checkout folder (canonical name or
    # its pre-rename name); only a non-GitHub origin (local rehearsal/fixture) uses the fragment.
    admitted = (origin_matches_checkout(remote, expected_name) if origin_repository(remote) is not None
                else expected_remote_fragment in remote)
    if not admitted:
        raise OwnerDailyError("Repository preflight", "WRONG_ORIGIN", "Restore the configured origin repository.")
    _git(root, "fetch", "origin")
    if _git(root, "branch", "--show-current") != "main":
        raise OwnerDailyError("Repository preflight", "BRANCH_IS_NOT_MAIN", "Switch to main without discarding work.")
    # None keeps the Producer's governed runtime/evidence prefixes; a sibling checkout passes its
    # own explicit contract (e.g. CONSUMER_APPROVED_UNTRACKED_PREFIXES).
    cleanliness = (classify_checkout_cleanliness(root) if approved_untracked_prefixes is None
                   else classify_checkout_cleanliness(root, approved_untracked_prefixes))
    pending_daily_state = bool(
        cleanliness.tracked_dirty_paths and completed_session is not None
        and _is_sole_pending_daily_state_diff(root)
    )
    pending_input_freeze = bool(
        expected_name == "stock-core-private"
        and cleanliness.tracked_dirty_paths and completed_session is None
        and classify_pending_input_freeze(root).admitted
    )
    if cleanliness.tracked_dirty_paths and not pending_daily_state and not pending_input_freeze:
        raise OwnerDailyError("Repository preflight",
                              "UNEXPECTED_TRACKED_CHANGES:" + ";".join(cleanliness.tracked_dirty_paths),
                              "Commit, stash, or otherwise resolve the tracked work before Daily.")
    if cleanliness.unsafe_untracked_paths:
        raise OwnerDailyError("Repository preflight",
                              "UNSAFE_UNTRACKED_CHECKOUT:" + ";".join(cleanliness.unsafe_untracked_paths),
                              "Remove or govern the unexpected untracked file(s) before Daily; "
                              "only approved runtime/evidence paths may remain untracked.")
    head, remote_head = _git(root, "rev-parse", "HEAD"), _git(root, "rev-parse", "origin/main")
    if (head != remote_head and expected_name == "stock-core-private" and completed_session
            and _is_exact_pending_daily_commit(root, completed_session)):
        # Other sessions' unsealed input locks may remain after this exact session was committed.
        if cleanliness.tracked_dirty_paths and not classify_pending_input_freeze(root).admitted:
            raise OwnerDailyError("Repository preflight", "PENDING_DAILY_COMMIT_UNRELATED_REGISTRY_DIFF")
        if runtime_root is None:
            raise OwnerDailyError("Repository preflight", "PENDING_DAILY_STATE_RUNTIME_ROOT_REQUIRED")
        verify_daily_completion(root, runtime_root, session=completed_session)
        return {"head": head, "status": "PENDING_DAILY_COMMIT"}
    if pending_input_freeze:
        if head != remote_head:
            raise OwnerDailyError("Repository preflight", "PENDING_INPUT_FREEZE_HEAD_NOT_ORIGIN_MAIN",
                                  "The pre-Producer input freeze can continue only on origin/main. "
                                  "No pull, reset, or rebase was attempted.")
        return {"head": head, "status": "PENDING_INPUT_FREEZE_AT_ORIGIN_MAIN"}
    if pending_daily_state:
        if head != remote_head:
            raise OwnerDailyError("Repository preflight", "PENDING_DAILY_STATE_HEAD_NOT_ORIGIN_MAIN",
                                  "The pending Daily registry can only be committed on top of origin/main; "
                                  "integrate main safely first. No pull, reset, or rebase was attempted.")
        if runtime_root is None:
            raise OwnerDailyError("Repository preflight", "PENDING_DAILY_STATE_RUNTIME_ROOT_REQUIRED")
        try:
            verify_daily_completion(root, runtime_root, session=completed_session)
        except OwnerDailyError as exc:
            raise OwnerDailyError("Repository preflight",
                                  "PENDING_DAILY_STATE_SESSION_NOT_VERIFIED:" + exc.reason,
                                  "Only a canonically completed exact session may retain its pending registry.") from exc
        return {"head": head, "status": "PENDING_DAILY_STATE_AT_ORIGIN_MAIN"}
    if head == remote_head:
        return {"head": head, "status": "UP_TO_DATE"}
    # --is-ancestor uses its nonzero exit code as a relationship result, not a Git failure.
    is_behind = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", head, remote_head,
                                ], capture_output=True, check=False).returncode == 0
    is_ahead = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", remote_head, head,
                               ], capture_output=True, check=False).returncode == 0
    if not is_behind or is_ahead:
        raise OwnerDailyError("Repository preflight", "UNSAFE_GIT_DIVERGENCE",
                              "Integrate main safely before running Daily; no reset or rebase was attempted.")
    _git(root, "pull", "--ff-only", "origin", "main")
    return {"head": _git(root, "rev-parse", "HEAD"), "status": "FAST_FORWARDED"}


def preflight_dashboard_repository(dashboard_web_dir: Path) -> dict[str, str]:
    """PRE_DAILY_WORKSPACE_READINESS_CORRECTIVE_V1: bring the canonical Dashboard checkout to
    ``origin/main`` BEFORE any analytical Daily work, with the exact same safe-sync semantics as
    the Producer (the one shared ``preflight_repository`` engine -- no second Git sync path):
    ``market-dashboard`` checkout, ``main`` branch, market-dashboard origin, fetch, strictly
    clean (any tracked change or untracked file blocks), UP_TO_DATE / ``pull --ff-only`` only,
    ahead or diverged fails closed. Never resets, rebases, stashes, or cleans.

    The Dashboard source can be promoted independently of Daily (e.g. from an isolated
    worktree), so the canonical checkout may be a clean strict ancestor of ``origin/main`` when
    Daily starts; the publisher deliberately refuses to pull and would otherwise fail only after
    the whole analytical Daily. The publisher's own final ``HEAD == origin/main`` guard
    (release_checkout_identity) is unchanged and still catches a remote advance after this point.
    """
    return preflight_repository(dashboard_web_dir, expected_name="market-dashboard",
                                expected_remote_fragment="market-dashboard")


def consumer_root_for(producer_root: Path) -> Path:
    """The ONE ai-core-private checkout canonical Daily executes: canonical_daily_operation records
    ``_git_head(root.parent / "ai-core-private")`` as ``consumer_head``,
    daily_research_session_operations imports ``builders.build_ticker_context`` from it, and the
    trusted-subset release verifies bundles with it. Never a worktree or another clone."""
    return workspace_path("consumer", Path(producer_root).resolve().parent / "ai-core-private")


def preflight_consumer_repository(consumer_root: Path, *, producer_root: Path) -> dict[str, str]:
    """PRE_DAILY_WORKSPACE_READINESS_CORRECTIVE_V1 final hardening: normal Daily (and the
    publication path's trusted-subset verification) EXECUTES code from the sibling ai-core-private
    checkout, so that checkout is governed before any analytical work, with the same single shared
    safe-sync engine as the Producer and Dashboard: exact canonical path (the path Daily imports
    from), ai-core-private origin, ``main``, fetch, clean tracked state, the explicit Consumer
    untracked contract (CONSUMER_APPROVED_UNTRACKED_PREFIXES -- never the Producer's data/...
    prefixes), UP_TO_DATE / ``pull --ff-only`` only, ahead or diverged fails closed. Never resets,
    rebases, stashes, or cleans. The returned ``head`` is the Consumer HEAD Daily then records.
    """
    expected = consumer_root_for(producer_root)
    if os.path.normcase(str(Path(consumer_root).resolve())) != os.path.normcase(str(expected)):
        raise OwnerDailyError("Repository preflight", "WRONG_CONSUMER_PATH:" + str(Path(consumer_root).resolve()),
                              f"Daily executes the Consumer at {expected}; govern that checkout.")
    return preflight_repository(expected, expected_name="ai-core-private",
                                expected_remote_fragment="ai-core-private",
                                approved_untracked_prefixes=CONSUMER_APPROVED_UNTRACKED_PREFIXES)


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise OwnerDailyError("Daily completion verification", "INVALID_JSON:" + str(path),
                              "Retain a valid canonical completion artifact.") from exc
    if not isinstance(value, dict):
        raise OwnerDailyError("Daily completion verification", "JSON_OBJECT_REQUIRED:" + str(path))
    return value


def _operation_records(root: Path) -> list[tuple[dict[str, Any], Path]]:
    base = workspace_path("retained", root) / "operations-review" / "canonical-daily-operation-v1"
    return [(_load(path), path) for path in base.glob("*/*/daily_operation_record.json")]


def verify_daily_completion(root: Path, runtime_root: Path, *, session: str | None = None) -> dict[str, Any]:
    registry = _load(root / DAILY_STATE_ALLOWLIST[0])
    records = [(record, path) for record, path in _operation_records(root)
               if session is None or record.get("session") == session]
    if not records:
        raise OwnerDailyError("Daily completion verification", "CANONICAL_COMPLETION_RECORD_NOT_FOUND")
    record, path = max(records, key=lambda row: row[1].stat().st_mtime)
    resolved = str(record.get("session") or "")
    completed = (registry.get("completed_sessions") or {}).get(resolved) or {}
    required = {
        "daily_operation_state": "LOCAL_COMPLETE", "daily_producer_status": "COMPLETED",
        "runtime_release_status": "READY", "trusted_subset_status": "READY",
    }
    bad = [f"{key}={record.get(key)!r}" for key, expected in required.items() if record.get(key) != expected]
    if (not SESSION_RE.fullmatch(resolved) or completed.get("status") != "COMPLETED_RETAINED_EVIDENCE"
            or completed.get("trading_day_valid") is not True
            or str((record.get("acquisition") or {}).get("resolved_completed_session") or "") != resolved
            or not record.get("daily_producer_run_identity") or not record.get("daily_producer_operation_identity")
            or not record.get("operation_identity") or bad):
        raise OwnerDailyError("Daily completion verification", "CANONICAL_GATE_FAILED:" + ";".join(bad),
                              "Do not publish until canonical Daily records all READY/COMPLETED gates.")
    runtime_manifest = runtime_root / "bundle_manifest.json"
    if not runtime_manifest.is_file():
        raise OwnerDailyError("Daily completion verification", "RUNTIME_RELEASE_MANIFEST_MISSING")
    source_candidates = list((workspace_path("retained", root) / "operations-review" / "daily-research-session-operations-v1" / resolved).glob("*/ai_research_bundle_manifest.json"))
    operation_id = record["daily_producer_operation_identity"]
    source_candidates = [p for p in source_candidates if _load(p).get("operation_identity") == operation_id]
    if len(source_candidates) != 1:
        raise OwnerDailyError("Daily completion verification", "AI_HANDOFF_OPERATION_AMBIGUOUS_OR_MISSING")
    return {"session": resolved, "record": record, "record_path": path,
            "source": source_candidates[0].parent, "operation_id": operation_id}


def commit_daily_state(root: Path, session: str) -> dict[str, str]:
    changed = _tracked_changes(root)
    unexpected = sorted({line[3:].replace("\\", "/") for line in changed}.difference(DAILY_STATE_ALLOWLIST))
    if unexpected:
        raise OwnerDailyError("Producer state publication", "UNEXPECTED_POST_DAILY_DIFF:" + ",".join(unexpected))
    if _is_exact_pending_daily_commit(root, session):
        if _tracked_changes(root) and not classify_pending_input_freeze(root).admitted:
            raise OwnerDailyError("Producer state publication", "PENDING_DAILY_COMMIT_UNRELATED_REGISTRY_DIFF")
        _git(root, "push", "origin", "main")
        sha = _git(root, "rev-parse", "HEAD")
        if _git(root, "ls-remote", "origin", "refs/heads/main").split()[0] != sha:
            raise OwnerDailyError("Producer state publication", "PRODUCER_REMOTE_SHA_MISMATCH")
        return {"status": "PUSHED_EXISTING_COMMIT", "sha": sha}
    changed = _tracked_changes(root)
    if not changed:
        return {"status": "NO_CHANGE", "sha": _git(root, "rev-parse", "HEAD")}
    paths = {line[3:].replace("\\", "/") for line in changed}
    unexpected = sorted(paths.difference(DAILY_STATE_ALLOWLIST))
    if unexpected:
        raise OwnerDailyError("Producer state publication", "UNEXPECTED_POST_DAILY_DIFF:" + ",".join(unexpected),
                              "Only the governed Daily registry may change before this commit.")
    registry = _load(root / DAILY_STATE_ALLOWLIST[0])
    row = (registry.get("completed_sessions") or {}).get(session) or {}
    if row.get("status") != "COMPLETED_RETAINED_EVIDENCE":
        raise OwnerDailyError("Producer state publication", "REGISTRY_SESSION_NOT_COMPLETED")
    # Commit only this sealed session's rows. Another failed Daily's input freeze stays an
    # uncommitted lock; committing it would record an unsealed session as completed.
    pending = pending_registry_sessions(root) or ()
    if not set(pending) - {session}:
        _git(root, "add", "--", *DAILY_STATE_ALLOWLIST)
    elif session not in pending:
        if classify_pending_input_freeze(root).admitted:
            return {"status": "NO_CHANGE", "sha": _git(root, "rev-parse", "HEAD")}
        raise OwnerDailyError("Producer state publication", "REGISTRY_DIFF_NOT_PENDING_INPUT_FREEZES")
    else:
        text = registry_text_committing_session(root, session)
        if text is None:
            raise OwnerDailyError("Producer state publication", "REGISTRY_DIFF_NOT_ADDITIVE_SESSIONS")
        blob = subprocess.run(
            ["git", "-C", str(root), "hash-object", "-w", "--stdin", "--path", DAILY_STATE_ALLOWLIST[0]],
            input=text.encode("utf-8"), capture_output=True, check=True,
        ).stdout.decode("ascii").strip()
        _git(root, "update-index", "--cacheinfo", f"100644,{blob},{DAILY_STATE_ALLOWLIST[0]}")
    _git(root, "commit", "-m", f"daily: retain {session} completed session")
    _git(root, "push", "origin", "main")
    return {"status": "COMMITTED", "sha": _git(root, "rev-parse", "HEAD")}


def verify_dashboard_session(web_dir: Path, session: str) -> dict[str, Any]:
    """Prove the published Dashboard bytes actually carry the exact resolved Daily session.

    Reads only what the governed publisher (`publish_dashboard.py`, via `tools/release_
    orchestrator.py all --live`) itself just wrote to `web_dir` -- never a second,
    independent session resolution. Requires `build_info.market_session`, the additive
    `build_info.investment_workspace.source_session` and (M1_LIVE_ACCEPTANCE_CORRECTIVE_V1)
    `build_info.current_decision_cockpit.source_session` to equal the exact Daily session;
    any mismatch or absence (or the file being unreadable) fails closed.
    """
    build_info_path = web_dir / "data" / "build_info.json"
    try:
        build_info = json.loads(build_info_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "FAILED", "expected_session": session, "observed_session": None,
                "reason": f"DASHBOARD_BUILD_INFO_UNREADABLE:{type(exc).__name__}:{exc}"}
    market_session = build_info.get("market_session")
    workspace_session = (build_info.get("investment_workspace") or {}).get("source_session")
    cockpit_session = (build_info.get("current_decision_cockpit") or {}).get("source_session")
    if market_session != session or workspace_session != session or cockpit_session != session:
        return {
            "status": "FAILED", "expected_session": session, "observed_session": market_session,
            "reason": ("DASHBOARD_SESSION_MISMATCH:"
                      f"build_info.market_session={market_session!r}:"
                      f"build_info.investment_workspace.source_session={workspace_session!r}:"
                      f"build_info.current_decision_cockpit.source_session={cockpit_session!r}"),
        }
    return {"status": "READY", "expected_session": session, "observed_session": market_session,
           "build_id": build_info.get("build_id")}


def publish_dashboard_release(root: Path, runtime_root: Path, session: str, *, web_dir: Path = DEFAULT_WEB_DIR,
                              complete_publication: bool = True,
                              producer_run_identity: str | None = None) -> dict[str, Any]:
    """Publish the EXACT resolved Daily session to the Dashboard via the existing governed
    `tools/release_orchestrator.py all --live` entry point -- never a second/new Dashboard
    publisher, and never a second "latest session" resolution: `session` is the only session
    this function ever passes downstream.

    Group ``all`` (not ``whole-market`` alone) is required: the Dashboard's own release-smoke
    gate (tests/release-smoke.test.js, "checked-out source session is coherent for public
    verification") fails closed whenever the trusted-ai bundle's own retained session diverges
    from the whole-market session being published -- a whole-market-only publish would leave a
    stale trusted-ai bundle next to a fresh market session. ``--complete-publication`` (default
    on) additionally requires Dashboard CI and Deploy Pages to pass on the exact pushed SHA and
    proves cache-busted public-byte identity before reporting PUBLISHED, per the governed
    vocabulary in governed_publication_completion.py -- the "prefer remote/public bytes over
    local files" verification this milestone asks for.

    Idempotent: `publish_dashboard.py` itself is a no-op commit/push when the whitelist is
    already byte-identical (see its own `Không có thay đổi; exit 0` path), so a replay of an
    already-published session performs no duplicate Dashboard commit.
    """
    # Completed-session replay skips Canonical Daily. Reuse its exact retained run through
    # `materialize_release_ready_runtime` -- the one governed release-ready runtime boundary
    # (sealed baseline + additive presentation-projection overlay, when one was retained; see
    # CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1 section 2) -- then build
    # the exact trusted subset from that runtime, before the governed publisher validates either
    # release. Normal Daily reaches this same boundary after its canonical completion record is
    # verified, so neither route can send an unproven bundle_manifest downstream, and neither can
    # leave same-session Signal Velocity/Flow-Price erased by a second sealed-baseline copy.
    from canonical_dashboard_runtime_release import CanonicalRuntimeReleaseError
    from canonical_trusted_subset_release import CanonicalTrustedSubsetError
    try:
        materialize_release_ready_runtime(
            root, runtime_root, session, producer_run_identity=producer_run_identity,
        )
    except CanonicalRuntimeReleaseError as exc:
        return {"status": "FAILED", "expected_session": session, "observed_session": None,
                "reason": f"CANONICAL_RUNTIME_MATERIALIZATION_FAILED:{exc}"}
    try:
        materialize_canonical_trusted_subset(root, runtime_root, session)
    except CanonicalTrustedSubsetError as exc:
        return {"status": "FAILED", "expected_session": session, "observed_session": None,
                "reason": f"CANONICAL_TRUSTED_SUBSET_MATERIALIZATION_FAILED:{exc}"}
    argv = [sys.executable, "-u", str(root / "tools" / "release_orchestrator.py"), "all",
           "--live", "--expected-session", session, "--backend-dir", str(runtime_root), "--web-dir", str(web_dir)]
    if complete_publication:
        argv.append("--complete-publication")
    result = subprocess.run(
        argv, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode != 0:
        output = (result.stderr or result.stdout or "")
        tail = output.strip()[-2000:]
        outcome = {"status": "FAILED", "expected_session": session, "observed_session": None,
                   "reason": f"RELEASE_ORCHESTRATOR_EXIT_{result.returncode}:{tail}"}
        recoverable = re.search(r"RECOVERABLE_RELEASE_SOURCE_SHA=([0-9a-fA-F]{40})", output)
        if recoverable:
            # A source push is recoverable evidence, never a successful publication.  Preserve
            # its exact SHA for an owner replay to resume CI/Pages/public-byte completion.
            outcome["publication_state"] = "GITHUB_SOURCE_UPDATED"
            outcome["recoverable_release_source_sha"] = recoverable.group(1)
        return outcome
    outcome = verify_dashboard_session(web_dir, session)
    outcome.update(_publication_facts_from_orchestrator_output(result.stdout or ""))
    attested = _bind_written_publication_attestation(root, session, outcome.get("release_source_sha"))
    if attested:
        outcome.update(attested)
    if complete_publication and outcome.get("publication_state") != "PUBLISHED":
        observed = outcome.get("publication_state") or "MISSING_PUBLICATION_STATE"
        outcome.update({
            "status": "FAILED",
            "reason": f"GOVERNED_PUBLICATION_COMPLETION_UNATTESTED:{observed}",
        })
    elif not complete_publication:
        outcome.setdefault("publication_state", "GITHUB_SOURCE_UPDATED")
    return outcome


_PUBLICATION_HANDOFF_KEYS = {
    "PUBLICATION_STATE": "publication_state",
    "DASHBOARD_RELEASE_SHA": "release_source_sha",
    "PUBLIC_BYTE_IDENTITY": "public_byte_identity",
    "ATTESTATION_IDENTITY": "attestation_identity",
    "CONTENT_IDENTITY": "content_identity",
}


def _publication_facts_from_orchestrator_output(stdout: str) -> dict[str, str]:
    facts: dict[str, str] = {}
    for line in (stdout or "").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        mapped = _PUBLICATION_HANDOFF_KEYS.get(key.strip())
        if mapped:
            facts[mapped] = value.strip()
    return facts


def _bind_written_publication_attestation(
    producer_root: Path, session: str, release_source_sha: str | None,
) -> dict[str, Any] | None:
    if not release_source_sha:
        return None
    try:
        attested = verify_existing_publication_completion(
            producer_root, session=session, release_source_sha=release_source_sha,
        )
    except Exception:
        return None
    if not attested:
        return None
    bound = {
        "publication_state": attested.get("publication_state"),
        "release_source_sha": attested.get("release_source_sha"),
        "public_byte_identity": attested.get("public_byte_identity"),
    }
    if attested.get("attestation_identity"):
        bound["attestation_identity"] = attested["attestation_identity"]
    if attested.get("content_identity"):
        bound["content_identity"] = attested["content_identity"]
    return bound


def _require_financial_registry_inputs(root: Path, *, expected=None) -> dict[str, Any]:
    try:
        from stocklookup_core.evidence.official_ocr_layout_proof import bind_financial_registry_inputs
        return bind_financial_registry_inputs(root, expected=expected)
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise OwnerDailyError("Financial registry preflight", "FINANCIAL_REGISTRY_GATE:" + str(exc),
                              financial_registry_inputs=expected) from exc


def _require_host_ready(root: Path) -> dict[str, Any]:
    """Mandatory host-capacity gate for a fresh acquisition; raises unless READY (no override)."""
    from tools.check_owner_daily_host_preflight import check
    retained = os.environ.get("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT")
    host = check(root, Path(retained) if retained else None)
    print("OWNER_DAILY_HOST_PREFLIGHT=" + json.dumps(host, sort_keys=True))
    if host["classification"] != "READY":
        raise OwnerDailyError("Host preflight", "OWNER_DAILY_HOST_PREFLIGHT_" + host["classification"],
                              " ".join(host["operator_guidance"]))
    return host


def _run_daily(root: Path, runtime_root: Path, *, telemetry: OwnerDailyProgress | None = None,
               host_ready: dict[str, Any] | None = None, include_tactical_shadow: bool = True,
               financial_registry_inputs=None) -> dict[str, Any]:
    """Run the canonical child with explicit sequential sidecar-writer ownership.

    ``run_workflow`` evaluates the host gate inside phase 1, before Canonical Daily BEGIN, and
    passes the accepted READY result here. A direct caller without one is still gated.
    """
    bindings = _require_financial_registry_inputs(root, expected=financial_registry_inputs)
    from stocklookup_core.evidence.official_ocr_layout_proof import (
        REGISTRY_BINDINGS_ENV, REGISTRY_RUN_ENV, _registry_json, validate_financial_registry_bindings,
        _registry_child_directory, registry_child_environment, registry_child_attestations,
    )
    env = os.environ.copy()
    if REGISTRY_RUN_ENV not in env:
        if REGISTRY_BINDINGS_ENV in env:
            raise OwnerDailyError("Financial registry preflight", "REGISTRY_CHILD_BINDING_MISSING",
                                  financial_registry_inputs=bindings)
        env.update(registry_child_environment(root, bindings))
    else:
        try:
            encoded = env.get(REGISTRY_BINDINGS_ENV, "")
            if len(encoded) > 8192:
                raise ValueError("REGISTRY_CHILD_BINDING_INVALID")
            inherited = _registry_json(encoded.encode("utf-8"))
            validate_financial_registry_bindings(inherited)
            if inherited != bindings:
                raise ValueError("REGISTRY_CHILD_BINDING_MISMATCH")
            if not _registry_child_directory(root, env[REGISTRY_RUN_ENV]).is_dir():
                raise ValueError("REGISTRY_CHILD_RUN_MISSING")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise OwnerDailyError("Financial registry preflight", str(exc),
                                  financial_registry_inputs=bindings) from exc
    if host_ready is None or host_ready.get("classification") != "READY":
        host_ready = _require_host_ready(root)
    def child_started(pid):
        if telemetry is not None:
            telemetry.set_child_pid(pid)

    def verify_child():
        try:
            if env.get("STOCKLOOKUP_FINANCIAL_REGISTRY_OWNER_PID") != str(os.getpid()):
                raise ValueError("REGISTRY_CHILD_OWNER_PID_INVALID")
            return registry_child_attestations(root, env[REGISTRY_RUN_ENV], bindings)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise OwnerDailyError("Financial registry preflight", str(exc),
                                  financial_registry_inputs=bindings) from exc
    if telemetry is not None and telemetry.progress_path is not None:
        env[PROGRESS_PATH_ENV] = str(telemetry.progress_path)
        env.update(telemetry.child_environment())
        # This is the final parent append before Popen. While the child runs it is the
        # only intentional sidecar writer; the parent only waits and retains its PID locally.
        telemetry.emit(phase_index=2, progress_kind="PIPELINE", component="Canonical Daily",
                       subtask="child_process", status="CHILD_STARTING")
    command = [sys.executable, "-u", "daily_analysis_pipeline.py", "--runtime-root", str(runtime_root),
               "--canonical-post-close"]
    if not include_tactical_shadow:
        command.append("--defer-tactical-shadow")
    if host_ready.get("runtime_capacity_guard_required"):
        from stocklookup_core.acquisition.feedback_resource_guard import run_capacity_guarded
        from tools.check_owner_daily_host_preflight import windows_memory
        try:
            admission = host_ready.get("capacity_admission") or {}
            ceiling = admission.get("child_tree_commit_ceiling_bytes", 8 * 1024**3)
            if type(ceiling) is not int or ceiling not in {7 * 1024**3, 8 * 1024**3}:
                raise OSError("DAILY_CAPACITY_QUALIFIED_TREE_CEILING_INVALID")
            # The finite recovery profile budgets the full seven-GiB tree.
            # Enforce that smaller kernel maximum; never admit it under eight.
            capacity_kwargs = {"tree_ceiling_bytes": ceiling} if ceiling == 7 * 1024**3 else {}
            returncode = run_capacity_guarded(command, cwd=root, env=env,
                memory_probe=windows_memory,
                on_start=child_started, **capacity_kwargs)
        except OSError as exc:
            diagnostics = dict(getattr(exc, "diagnostics", {}))
            diagnostics["last_child_stage"] = _last_capacity_stage(telemetry)
            raise OwnerDailyError("Canonical Daily", "OWNER_DAILY_CAPACITY_GUARD", str(exc),
                                  capacity_diagnostics=diagnostics) from exc
        finally:
            if telemetry is not None:
                telemetry.set_child_pid(None)
        if returncode:
            raise OwnerDailyError("Canonical Daily", f"CANONICAL_DAILY_EXIT_{returncode}",
                                  "Read the log; no state or AI publication was attempted.")
        return verify_child()
    process = subprocess.Popen(command, cwd=root, env=env)
    child_started(process.pid)
    try:
        returncode = process.wait()
    finally:
        if telemetry is not None:
            telemetry.set_child_pid(None)
    if returncode:
        raise OwnerDailyError("Canonical Daily", f"CANONICAL_DAILY_EXIT_{returncode}",
                              "Read the log; no state or AI publication was attempted.")
    return verify_child()


_DAILY_BRIEF_FILENAME = "daily_integrated_decision_brief_artifact.json"
_FULL_UNIVERSE_FILENAME = "ai_research_full_universe.ndjson"


def _local_evidence_refusal(error: OwnerDailyError) -> OwnerDailyError:
    """Mark a handoff refusal caused by the session's own retained evidence (not by transport)."""
    error.local_evidence_refusal = True
    return error


def _handoff_brief_error(reason: str) -> OwnerDailyError:
    return _local_evidence_refusal(OwnerDailyError("AI handoff build", reason,
                           "The retained Daily Integrated Decision Brief this operation declares is missing or "
                           "invalid; AI handoff was refused before publication. It is never recreated here."))


def _handoff_delivery_error(reason: str) -> OwnerDailyError:
    return _local_evidence_refusal(OwnerDailyError("AI handoff build", reason,
                           "The retained AI delivery does not carry the exact Integrated Decision surface its "
                           "Brief index declares; AI handoff was refused before publication. It is never "
                           "repaired here."))


_DAILY_PRODUCT_FILENAME = "current_daily_decision_research_product_artifact.json"
_BUNDLE_FILENAME = "ai_research_session_bundle.json"
_OPERATION_MANIFEST_FILENAME = "run_manifest.json"


def _canonical_json(value: Any) -> str:
    """Deterministic structural form for exact equality (never conflates True/1 or 1/1.0)."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _handoff_delivery_error(f"M1_AI_DELIVERY_DUPLICATE_KEY:{key}")
        result[key] = value
    return result


def _load_strict_json(text: str) -> Any:
    """Parse M1 delivery JSON; a repeated key anywhere fails instead of silently keeping the last."""
    return json.loads(text, object_pairs_hook=_reject_duplicate_keys)


def _sealed_operation_manifest(source: Path, session: str, expected_operation_identity: str | None) -> Mapping[str, Any]:
    """The retained operation's own sealed manifest: it must recompute to its ``operation_identity``
    and, when the caller knows it, be the completed Daily's operation."""
    from daily_research_session_operations import _identity as operation_identity_of
    try:
        manifest = json.loads((source / _OPERATION_MANIFEST_FILENAME).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise _handoff_brief_error("OPERATION_MANIFEST_UNAVAILABLE") from None
    if not isinstance(manifest, Mapping) or manifest.get("market_session") != session:
        raise _handoff_brief_error("OPERATION_MANIFEST_SESSION_MISMATCH")
    if operation_identity_of(manifest) != manifest.get("operation_identity"):
        raise _handoff_brief_error("OPERATION_MANIFEST_IDENTITY_MISMATCH")
    if expected_operation_identity is not None and manifest.get("operation_identity") != expected_operation_identity:
        raise _handoff_brief_error("OPERATION_MANIFEST_NOT_THE_COMPLETED_DAILY_OPERATION")
    return manifest


def _sealed_m1_applicable(manifest: Mapping[str, Any]) -> bool:
    """M1 applicability, from the sealed manifest's own copy of the Integrated Decision coverage
    (an M1 Integrated Decision declares its evidence-currency distribution). Never the delivery."""
    summary = manifest.get("coverage_summary")
    coverage = summary.get("integrated_investment_decision") if isinstance(summary, Mapping) else None
    return isinstance(coverage, Mapping) and isinstance(coverage.get("evidence_currency_distribution"), Mapping)


def resolve_m1_handoff_authority(source: Path, session: str, *, root: Path | None,
                                 manifest: Mapping[str, Any]) -> dict[str, Any] | None:
    """M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: the authority an M1 AI delivery is verified against,
    resolved only from sealed state -- the delivery under verification never contributes to it.

    ``None`` exactly when the sealed operation genuinely predates M1. Otherwise the identity chain
    sealed operation manifest -> declared Integrated Decision (retained, recomputed) -> declared
    Brief and its decision-surface index (recomputed; its retention wrapper's own identity
    recomputed and bound to the operation and the Integrated Decision) -> declared Daily product
    (recomputed) -> the expected overlay, projected by the
    delivery's own ``project_integrated_decision_delivery_overlay``. Scoped and owner-focus sets
    come only from that declared Daily product; the full-universe set from the Integrated Decision.
    """
    if not _sealed_m1_applicable(manifest):
        return None
    import stocklookup_core.decision.current_daily_decision_research_product as daily_product_contract
    import stocklookup_core.decision.daily_integrated_decision_brief as brief_contract
    import stocklookup_core.decision.integrated_investment_decision_product as integrated_contract
    from ai_research_session_delivery import project_integrated_decision_delivery_overlay, project_integrated_decision_for_ai_delivery
    from daily_research_session_operations import BRIEF_RETENTION_CONTRACT, brief_retention_identity
    from stocklookup_core.evidence.artifact_stream import stream_artifact
    from stocklookup_core.evidence.record_artifact_loading import load_record_artifact
    from stocklookup_core.portfolio.portfolio_aware_decision import operation_bound_integrated_decision_candidates

    outputs = manifest.get("outputs") if isinstance(manifest.get("outputs"), Mapping) else {}
    integrated_identity = outputs.get("integrated_investment_decision_product")
    brief_identity = outputs.get("daily_integrated_decision_brief")
    product_identity = outputs.get("daily_product")
    if not brief_identity:
        raise _handoff_brief_error("M1_DAILY_BRIEF_NOT_DECLARED")
    if not integrated_identity or not product_identity:
        raise _handoff_brief_error("M1_SEALED_DECLARATION_MISSING")
    if root is None:
        raise _handoff_brief_error("M1_CANONICAL_ROOT_NOT_SUPPLIED")

    # Declared Integrated Decision: stream-verify and project one record at a time over the
    # exact session-addressed retained candidates without holding the multi-GiB graph in RAM.
    expected_coverage = _canonical_json(manifest["coverage_summary"]["integrated_investment_decision"])
    outcomes: list[str] = []
    record_index_fields: dict[str, tuple[Any, Any, Any] | None] = {}
    projections: dict[str, Any] = {}
    integrated_meta: dict[str, Any] | None = None

    def _record_summary_and_project(ticker: str, record: Any) -> None:
        if isinstance(record, Mapping):
            record_index_fields[ticker] = (
                record.get("ticker"),
                record.get("research_action_posture"),
                record.get("evidence_currency"),
            )
            projected = project_integrated_decision_for_ai_delivery(
                record, integrated_identity=integrated_identity, source_session=session,
            )
            projections[ticker] = _digest_projection(projected)
            del projected
        else:
            record_index_fields[ticker] = None

    for candidate in operation_bound_integrated_decision_candidates(Path(root), session):
        if not candidate.is_file():
            outcomes.append("MISSING")
            continue
        try:
            if candidate.stat().st_size == 0:
                outcomes.append("EMPTY")
                continue
        except OSError:
            outcomes.append("UNREADABLE")
            continue

        record_index_fields.clear()
        projections.clear()
        try:
            meta, digest, _count = stream_artifact(
                candidate,
                excluded=integrated_contract._IDENTITY_EXCLUDED,
                on_record=_record_summary_and_project,
            )
        except OSError:
            outcomes.append("UNREADABLE")
            continue
        except ValueError as exc:
            if str(exc) != "ACCEPTANCE_OBJECT_NOT_SORTED_UNIQUE":
                outcomes.append("MALFORMED")
                continue
            # Synthetic test fixtures written without sort_keys=True still verify via
            # bounded ObjectStream decoding without Path.read_text or whole-file text retention.
            record_index_fields.clear()
            projections.clear()
            try:
                artifact = load_record_artifact(candidate)
            except OSError:
                outcomes.append("UNREADABLE")
                continue
            except (ValueError, UnicodeError):
                outcomes.append("MALFORMED")
                continue
            if not isinstance(artifact, Mapping) or not isinstance(artifact.get("records"), Mapping):
                outcomes.append("MALFORMED")
                continue
            if artifact.get("session") != session:
                outcomes.append("SESSION_MISMATCH")
                continue
            if (artifact.get("contract_version") != integrated_contract.CONTRACT_VERSION
                    or artifact.get("artifact_identity") != integrated_identity
                    or integrated_contract.content_identity(artifact)["artifact_identity"] != integrated_identity
                    or _canonical_json(artifact.get("coverage")) != expected_coverage):
                outcomes.append("IDENTITY_MISMATCH")
                continue
            for ticker, record in artifact["records"].items():
                _record_summary_and_project(ticker, record)
            integrated_meta = {k: v for k, v in artifact.items() if k != "records"}
            del artifact
            break
        except UnicodeError:
            outcomes.append("MALFORMED")
            continue
        else:
            # stream_artifact skips the "records" check only if the "records" key itself is absent.
            if not isinstance(meta, Mapping) or "records" in meta:
                outcomes.append("MALFORMED")
                continue
            if meta.get("session") != session:
                outcomes.append("SESSION_MISMATCH")
                continue
            computed_identity = f"{integrated_contract.CONTRACT_VERSION}:{digest}"
            if (meta.get("contract_version") != integrated_contract.CONTRACT_VERSION
                    or meta.get("artifact_identity") != integrated_identity
                    or computed_identity != integrated_identity
                    or _canonical_json(meta.get("coverage")) != expected_coverage):
                outcomes.append("IDENTITY_MISMATCH")
                continue
            integrated_meta = dict(meta)
            break

    if integrated_meta is None:
        if any(o in ("SESSION_MISMATCH", "IDENTITY_MISMATCH") for o in outcomes):
            raise _handoff_brief_error("M1_CANONICAL_INTEGRATED_DECISION_IDENTITY_MISMATCH")
        raise _handoff_brief_error("M1_CANONICAL_INTEGRATED_DECISION_UNAVAILABLE")

    # Declared Brief, retained with this operation and bound to it and to the Integrated Decision.
    path = source / _DAILY_BRIEF_FILENAME
    if not path.is_file():
        raise _handoff_brief_error("M1_DAILY_BRIEF_RETAINED_FILE_MISSING")
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise _handoff_brief_error("DAILY_BRIEF_UNREADABLE") from None
    brief = wrapper.get("daily_integrated_decision_brief") if isinstance(wrapper, Mapping) else None
    if not isinstance(brief, Mapping) or brief.get("contract_version") != brief_contract.CONTRACT_VERSION:
        raise _handoff_brief_error("DAILY_BRIEF_MALFORMED")
    if brief.get("session") != session or wrapper.get("session") != session:
        raise _handoff_brief_error("DAILY_BRIEF_SESSION_MISMATCH")
    if (brief.get("artifact_identity") != brief_identity
            or brief_contract.content_identity(brief)["artifact_identity"] != brief_identity):
        raise _handoff_brief_error("DAILY_BRIEF_IDENTITY_MISMATCH")
    # The retention wrapper is self-identifying under its own contract: ``artifact_sha256`` is the
    # stable id of every other field and ``artifact_identity`` is that digest under the contract
    # prefix (``daily_research_session_operations.brief_retention_identity``, the writer's own rule).
    wrapper_identity = brief_retention_identity(wrapper)
    if (wrapper.get("contract_version") != BRIEF_RETENTION_CONTRACT
            or wrapper.get("artifact_sha256") != wrapper_identity["artifact_sha256"]
            or wrapper.get("artifact_identity") != wrapper_identity["artifact_identity"]):
        raise _handoff_brief_error("M1_DAILY_BRIEF_RETENTION_IDENTITY_MISMATCH")
    if (wrapper.get("daily_operation_identity") != manifest.get("operation_identity")
            or wrapper.get("integrated_investment_decision_product_identity") != integrated_identity):
        raise _handoff_brief_error("M1_DAILY_BRIEF_RETENTION_BINDING_MISMATCH")
    index = brief.get("decision_surface_index")
    if not isinstance(index, Mapping) or not isinstance(index.get("rows"), list):
        raise _handoff_brief_error("M1_DECISION_SURFACE_INDEX_MISSING")
    rows = index["rows"]
    denominator = (integrated_meta.get("coverage") or {}).get("universe_denominator")
    if not isinstance(denominator, int) or isinstance(denominator, bool) or denominator <= 0:
        raise _handoff_brief_error("M1_CANONICAL_DENOMINATOR_UNAVAILABLE")
    if index.get("denominator") != denominator or len(rows) != denominator:
        raise _handoff_brief_error(f"M1_DECISION_SURFACE_INDEX_DENOMINATOR_MISMATCH:index={index.get('denominator')}"
                                   f":rows={len(rows)}:canonical={denominator}")
    if index.get("source_integrated_investment_decision_product_identity") != integrated_identity:
        raise _handoff_brief_error("M1_DECISION_SURFACE_INDEX_SOURCE_IDENTITY_MISMATCH")
    index_rows: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        if not isinstance(row, Mapping) or not all(isinstance(row.get(key), str) and row.get(key)
                                                   for key in ("ticker", "research_action_posture", "evidence_currency")):
            raise _handoff_brief_error("M1_DECISION_SURFACE_INDEX_ROW_MALFORMED")
        if row["ticker"] in index_rows:
            raise _handoff_brief_error("M1_DECISION_SURFACE_INDEX_DUPLICATE_TICKER:" + row["ticker"])
        index_rows[row["ticker"]] = row
        if row["evidence_currency"] == "NO_CURRENT_EVIDENCE" and row["research_action_posture"] == "WAIT_FOR_CONFIRMATION":
            raise _handoff_brief_error("M1_NO_CURRENT_EVIDENCE_WAIT_PRESENT:" + row["ticker"])
    if set(index_rows) != set(record_index_fields):
        raise _handoff_brief_error("M1_DECISION_SURFACE_INDEX_DIVERGES_FROM_CANONICAL_IID:ticker_set")
    for ticker, row in index_rows.items():
        fields = record_index_fields[ticker]
        if fields is None or any(
                fields[i] != row.get(key) for i, key in enumerate(("ticker", "research_action_posture", "evidence_currency"))):
            raise _handoff_brief_error(f"M1_DECISION_SURFACE_INDEX_DIVERGES_FROM_CANONICAL_IID:{ticker}")

    # Declared Daily product: the only source of the scoped and owner-focus sets.
    try:
        product = json.loads((source / _DAILY_PRODUCT_FILENAME).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise _handoff_brief_error("M1_CANONICAL_DAILY_PRODUCT_UNAVAILABLE") from None
    if (not isinstance(product, Mapping) or product.get("session") != session
            or product.get("contract_version") != daily_product_contract.CONTRACT_VERSION
            or product.get("artifact_identity") != product_identity
            or daily_product_contract.content_identity(product)["artifact_identity"] != product_identity):
        raise _handoff_brief_error("M1_CANONICAL_DAILY_PRODUCT_IDENTITY_MISMATCH")
    scoped = product.get("detailed_research_cards")
    owner_focus = product.get("owner_focus")
    owner_focus = owner_focus.get("tickers") if isinstance(owner_focus, Mapping) else None
    if (not isinstance(scoped, Mapping) or not isinstance(owner_focus, list)
            or not all(isinstance(ticker, str) and ticker for ticker in owner_focus)
            or len(set(owner_focus)) != len(owner_focus)):
        raise _handoff_brief_error("M1_CANONICAL_DELIVERY_SCOPE_MALFORMED")

    overlay = project_integrated_decision_delivery_overlay(session, {**integrated_meta, "records": {}}, brief)
    overlay.pop("records")
    return {
        "manifest": manifest, "operation_identity": manifest.get("operation_identity"),
        "integrated_identity": integrated_identity, "brief_identity": brief_identity,
        "product_identity": product_identity, "brief_path": path, "denominator": denominator,
        "overlay_header": overlay, "projections": projections,
        "scoped": sorted(scoped), "owner_focus": list(owner_focus), "full_universe": sorted(record_index_fields),
    }


class _ProjectionDigest:
    """Compact SHA-256 digest of a projected Integrated Decision record for low-RAM verification."""

    __slots__ = ("full_sha256", "field_sha256")

    def __init__(self, full_sha256: str, field_sha256: dict[str, str]) -> None:
        self.full_sha256 = full_sha256
        self.field_sha256 = field_sha256


def _digest_projection(projected: Mapping[str, Any]) -> _ProjectionDigest:
    return _ProjectionDigest(
        full_sha256=hashlib.sha256(_canonical_json(projected).encode("utf-8")).hexdigest(),
        field_sha256={
            key: hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()
            for key, value in projected.items()
        },
    )


def _first_digest_difference(delivered: Mapping[str, Any], expected: _ProjectionDigest) -> str:
    """The first top-level field (sorted) where a delivered projection differs from its digest."""
    for key in sorted(set(delivered) | set(expected.field_sha256)):
        left = hashlib.sha256(_canonical_json(delivered[key]).encode("utf-8")).hexdigest() if key in delivered else None
        right = expected.field_sha256.get(key)
        if left != right:
            return key
    return "<object>"


def _first_difference(delivered: Mapping[str, Any], expected: Mapping[str, Any]) -> str:
    """The first top-level field (sorted) where two projections differ, for the refusal reason."""
    for key in sorted(set(delivered) | set(expected)):
        left = _canonical_json(delivered[key]) if key in delivered else "<absent>"
        right = _canonical_json(expected[key]) if key in expected else "<absent>"
        if left != right:
            return key
    return "<object>"


def _verify_m1_projection(label: str, ticker: Any, delivered: Any, projections: Mapping[str, Any]) -> None:
    """One delivered ``integrated_decision_v1`` must be exactly the canonical projection of its
    Integrated Decision record -- the whole object, every field authority-bound."""
    if not isinstance(ticker, str) or ticker not in projections:
        raise _handoff_delivery_error(f"M1_AI_DELIVERY_TICKER_NOT_IN_DECISION_SURFACE_INDEX:{label}:{ticker}")
    if not isinstance(delivered, Mapping):
        raise _handoff_delivery_error(f"M1_AI_DELIVERY_INTEGRATED_DECISION_MISSING:{label}:{ticker}")
    expected = projections[ticker]
    if isinstance(expected, _ProjectionDigest):
        delivered_sha = hashlib.sha256(_canonical_json(delivered).encode("utf-8")).hexdigest()
        if delivered_sha != expected.full_sha256:
            raise _handoff_delivery_error(f"M1_AI_DELIVERY_PROJECTION_MISMATCH:{label}:{ticker}:"
                                          f"{_first_digest_difference(delivered, expected)}")
        return
    if _canonical_json(delivered) != _canonical_json(expected):
        raise _handoff_delivery_error(f"M1_AI_DELIVERY_PROJECTION_MISMATCH:{label}:{ticker}:"
                                      f"{_first_difference(delivered, expected)}")


def _verify_exact_scope(label: str, delivered: list[Any], expected: list[str]) -> None:
    """A delivered context set must be exactly the canonical one: nothing missing, extra or repeated."""
    duplicates = sorted({str(ticker) for ticker in delivered if delivered.count(ticker) > 1})
    if duplicates:
        raise _handoff_delivery_error(f"M1_AI_DELIVERY_{label}_DUPLICATE:{','.join(duplicates)}")
    missing = sorted(set(expected) - set(delivered))
    extra = sorted(str(ticker) for ticker in set(delivered) - set(expected))
    if missing or extra:
        raise _handoff_delivery_error(f"M1_AI_DELIVERY_{label}_SET_MISMATCH:expected={len(expected)}"
                                      f":actual={len(delivered)}:missing={','.join(missing)}:extra={','.join(extra)}")


def _verify_m1_ai_delivery(source: Path, session: str, authority: Mapping[str, Any]) -> dict[str, int]:
    """The candidate AI delivery against the resolved authority: bound to the same operation,
    Daily product, Integrated Decision and Brief; its overlay header and every scoped, owner-focus
    and full-universe ``integrated_decision_v1`` exactly the canonical projection; each context set
    exactly the canonical one. Read-only; nothing is rebuilt or repaired."""
    try:
        bundle = _load_strict_json((source / _BUNDLE_FILENAME).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise _handoff_delivery_error("M1_AI_DELIVERY_BUNDLE_UNREADABLE") from None
    if not isinstance(bundle, Mapping):
        raise _handoff_delivery_error("M1_AI_DELIVERY_BUNDLE_UNREADABLE")
    for key, expected in (("session", session), ("operation_identity", authority["operation_identity"]),
                          ("product_identity", authority["product_identity"])):
        if bundle.get(key) != expected:
            raise _handoff_delivery_error(f"M1_AI_DELIVERY_BINDING_MISMATCH:{key}")
    header = bundle.get("integrated_decision_overlay_v1")
    if not isinstance(header, Mapping):
        raise _handoff_delivery_error("M1_AI_DELIVERY_OVERLAY_HEADER_MISMATCH:<object>")
    if _canonical_json(header) != _canonical_json(authority["overlay_header"]):
        raise _handoff_delivery_error("M1_AI_DELIVERY_OVERLAY_HEADER_MISMATCH:"
                                      + _first_difference(header, authority["overlay_header"]))
    projections = authority["projections"]
    cards = bundle.get("ticker_research_contexts")
    if not isinstance(cards, Mapping):
        raise _handoff_delivery_error("M1_AI_DELIVERY_TICKER_CONTEXTS_MISSING")
    _verify_exact_scope("SCOPED", list(cards), authority["scoped"])
    for ticker, card in sorted(cards.items()):
        delivered = card.get("integrated_decision_v1") if isinstance(card, Mapping) else None
        _verify_m1_projection("ticker_research_contexts", ticker, delivered, projections)
    owner_focus = bundle.get("owner_focus_research_contexts")
    if not isinstance(owner_focus, list) or not all(isinstance(row, Mapping) for row in owner_focus):
        raise _handoff_delivery_error("M1_AI_DELIVERY_OWNER_FOCUS_CONTEXTS_MALFORMED")
    _verify_exact_scope("OWNER_FOCUS", [row.get("ticker") for row in owner_focus], authority["owner_focus"])
    for row in owner_focus:
        _verify_m1_projection("owner_focus_research_contexts", row.get("ticker"), row.get("integrated_decision_v1"), projections)
    path = source / _FULL_UNIVERSE_FILENAME
    if not path.is_file():
        raise _handoff_delivery_error("M1_AI_FULL_UNIVERSE_COMPANION_MISSING")
    seen: set[str] = set()
    try:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                row = _load_strict_json(line)
                row = decode_record(row) if isinstance(row, Mapping) else {}
                ticker = row.get("ticker")
                if ticker in seen:
                    raise _handoff_delivery_error(f"M1_AI_FULL_UNIVERSE_DUPLICATE_TICKER:{ticker}")
                _verify_m1_projection("full_universe", ticker, row.get("integrated_decision_v1"), projections)
                seen.add(ticker)
    except (OSError, json.JSONDecodeError, RecordSubtreeCodecError):
        raise _handoff_delivery_error("M1_AI_FULL_UNIVERSE_COMPANION_UNREADABLE") from None
    if seen != set(authority["full_universe"]):
        raise _handoff_delivery_error(f"M1_AI_FULL_UNIVERSE_INDEX_SET_MISMATCH:rows={len(seen)}"
                                      f":index={len(authority['full_universe'])}")
    return {"ticker_research_contexts": len(cards), "owner_focus_research_contexts": len(owner_focus),
            "full_universe_rows": len(seen)}


def verify_retained_daily_brief_for_handoff(source: Path, session: str, *, root: Path | None = None,
                                            expected_operation_identity: str | None = None) -> dict[str, Any]:
    """PRE_DAILY_WORKSPACE_READINESS_CORRECTIVE_V1 (Phase C) and M1_LIVE_ACCEPTANCE_CORRECTIVE_V1:
    refuse an AI handoff whose retained operation does not carry what it declares.

    The sealed operation manifest (recomputed; and, when given, the completed Daily's operation)
    decides everything -- never the calendar and never the delivery under verification:
    - M1 operation (its sealed Integrated Decision coverage declares an evidence-currency
      distribution): ``resolve_m1_handoff_authority`` builds the canonical chain and
      ``_verify_m1_ai_delivery`` requires the delivery to be its exact projection. Any failure is
      final; an M1 operation never falls back to the pre-M1 route below.
    - genuine pre-M1 operation: the legacy behavior. A declared Brief (manifest ``outputs`` or the
      overlay) must be retained, bound to the session and that identity; none declared keeps the
      no-Brief route. A delivery that claims M1 contradicts the sealed operation and is refused.
    ``root`` locates the retained Integrated Decision; an M1 operation without it is refused.
    Read-only; never builds or repairs anything. research_stance plays no role.
    """
    source = Path(source)
    manifest = _sealed_operation_manifest(source, session, expected_operation_identity)
    authority = resolve_m1_handoff_authority(source, session, root=root, manifest=manifest)
    if authority is not None:
        ai_delivery = _verify_m1_ai_delivery(source, session, authority)
        return {"status": "M1_BRIEF_AND_INDEX_VERIFIED", "m1": True, "brief_path": authority["brief_path"],
                "brief_identity": authority["brief_identity"], "decision_surface_index_denominator": authority["denominator"],
                "ai_delivery_parity": ai_delivery,
                "authority": {"operation_identity": authority["operation_identity"],
                              "integrated_investment_decision_product_identity": authority["integrated_identity"],
                              "daily_integrated_decision_brief_identity": authority["brief_identity"],
                              "daily_product_identity": authority["product_identity"],
                              "expected_scoped": len(authority["scoped"]),
                              "expected_owner_focus": len(authority["owner_focus"]),
                              "expected_full_universe": len(authority["full_universe"])}}

    bundle = _load(source / _BUNDLE_FILENAME)
    overlay = bundle.get("integrated_decision_overlay_v1")
    overlay = overlay if isinstance(overlay, Mapping) else {}
    coverage = overlay.get("coverage") if isinstance(overlay.get("coverage"), Mapping) else {}
    if isinstance(coverage.get("evidence_currency_distribution"), Mapping):
        raise _handoff_brief_error("M1_APPLICABILITY_CONTRADICTS_SEALED_OPERATION")
    declared = [value for value in (((manifest.get("outputs") or {}).get("daily_integrated_decision_brief")),
                                    overlay.get("daily_integrated_decision_brief_identity")) if value]
    path = source / _DAILY_BRIEF_FILENAME
    if not declared:
        return {"status": "LEGACY_NO_BRIEF_DECLARED", "m1": False,
                "brief_path": path if path.is_file() else None}
    if len(set(declared)) != 1:
        raise _handoff_brief_error("DAILY_BRIEF_DECLARED_IDENTITY_CONFLICT")
    if not path.is_file():
        raise _handoff_brief_error("DAILY_BRIEF_RETAINED_FILE_MISSING")
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise _handoff_brief_error("DAILY_BRIEF_UNREADABLE") from None
    brief = wrapper.get("daily_integrated_decision_brief") if isinstance(wrapper, Mapping) else None
    if not isinstance(brief, Mapping):
        brief = wrapper if isinstance(wrapper, Mapping) else None
    if not isinstance(brief, Mapping):
        raise _handoff_brief_error("DAILY_BRIEF_MALFORMED")
    if brief.get("session") != session or (isinstance(wrapper, Mapping) and wrapper.get("session") not in (None, session)):
        raise _handoff_brief_error("DAILY_BRIEF_SESSION_MISMATCH")
    if brief.get("artifact_identity") != declared[0]:
        raise _handoff_brief_error("DAILY_BRIEF_IDENTITY_MISMATCH")
    return {"status": "DECLARED_BRIEF_VERIFIED", "m1": False, "brief_path": path, "brief_identity": declared[0]}


def publish_ai_handoff(root: Path, handoff_repo: Path, completion: Mapping[str, Any]) -> dict[str, Any]:
    from stocklookup_core.research.ai_handoff_publication import HandoffPublicationError, publish, required_files, verify_remote_publication
    from stocklookup_core.decision.post_handoff_presentation_attestation import read_attestation
    preflight_repository(handoff_repo, expected_name="stocklookup-ai-handoffs", expected_remote_fragment="stocklookup-ai-handoffs")
    source = Path(completion["source"])
    # The sealed operation manifest decides whether the conditional opportunity queue is part of
    # this handoff (see ai_handoff_publication.opportunity_queue_requirement); the core files
    # are always required. The missing file is named so the next failure is never opaque.
    try:
        needed = required_files(source)
    except HandoffPublicationError as exc:
        raise _local_evidence_refusal(OwnerDailyError("AI handoff build", f"AI_HANDOFF_OPERATION_MANIFEST_INVALID:{exc}")) from None
    missing = [name for name in needed if not (source / name).is_file()]
    if missing:
        raise _local_evidence_refusal(OwnerDailyError("AI handoff build", "AI_HANDOFF_REQUIRED_FILE_MISSING:" + ",".join(missing)))
    previous = None
    session = str(completion["session"])
    # A declared (and, for M1, index-bearing) Brief is required and verified before publication;
    # only a genuine pre-M1 operation that never declared one publishes without it.
    # The completed Daily's own operation identity anchors the sealed manifest the guard trusts.
    if not completion.get("operation_id"):
        raise _handoff_brief_error("COMPLETED_DAILY_OPERATION_IDENTITY_MISSING")
    brief_check = verify_retained_daily_brief_for_handoff(
        source, session, root=root, expected_operation_identity=completion["operation_id"])
    daily_brief = brief_check["brief_path"]
    # Additive only -- see CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1
    # section 3. The dedicated attestation artifact (never the sealed Producer operation
    # directory `source` itself) is the sole input; a missing attestation (older session,
    # presentation never ran) simply publishes without this extra file, exactly as before.
    presentation_attestation = read_attestation(root, session)
    published = publish(handoff_repo, source, session,
                        producer_checkpoint=_git(root, "rev-parse", "HEAD"), push=True,
                        daily_integrated_decision_brief=daily_brief,
                        previous=previous,
                        post_handoff_presentation=presentation_attestation)
    return {"publication": published, "remote": verify_remote_publication(handoff_repo, published),
            "daily_brief_check": {key: (str(value) if isinstance(value, Path) else value)
                                  for key, value in brief_check.items()}}


def materialize_action_center(root: Path, session: str) -> dict[str, Any]:
    """Use the released local-only Action Center; it never enters either Git publication path."""
    import personal_investment_decision_action_center as action_center
    try:
        artifact = action_center.evaluate_from_retained_artifacts(
            repo_root=root, session=session, requested_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        )
        json_path = action_center.write_private_artifact(artifact)
        markdown_path = action_center.write_markdown(artifact)
    except Exception as exc:  # The core Daily and AI handoff have already passed at this point.
        return {"status": "PARTIAL", "reason": f"ACTION_CENTER_MATERIALIZATION_FAILED:{type(exc).__name__}:{exc}"}
    return {
        "status": "READY", "session": artifact.get("session"),
        "portfolio_status": (artifact.get("portfolio") or {}).get("status"),
        "json_path": str(json_path), "view_path": str(markdown_path),
        "identity": artifact.get("artifact_identity"),
    }


# ShellExecute runs from a helper with no console and no inherited launcher pipes.
# Keep the user's default file association; no editor executable is selected here.
OWNER_VIEW_HELPER = "import os,sys; os.startfile(sys.argv[1])"


def open_action_center_view(path: str) -> dict[str, str]:
    """Opening the local Markdown is convenience only, never a Daily data gate."""
    try:
        subprocess.run(
            [sys.executable, "-c", OWNER_VIEW_HELPER, path],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True, check=True, timeout=15,
        )
    except Exception as exc:
        return {"status": "READY_VIEW_OPEN_FAILED", "reason": f"VIEW_OPEN_FAILED:{type(exc).__name__}:{exc}"}
    return {"status": "READY"}


def _journal_start(root: Path, *, intended_session: str | None, financial_registry_inputs=None) -> str:
    """Fail-closed on the production owner path: a durable crash-resume journal MUST be
    initialized before any material work begins (git preflight, acquisition, ...) -- see
    CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1 section 6. Raises
    ``OwnerDailyError`` (never silently returns) if the journal cannot be durably written, so
    the caller never runs an unjournaled owner workflow. Every LATER mid-run stage transition
    remains best-effort via ``_journal_advance`` below -- only this initial write, made before
    any material work, is a hard gate; a hard OS kill still cannot write a final terminal
    marker regardless, which is expected and unrelated to this gate.
    """
    try:
        return journal.start_run(root, intended_session=intended_session,
                                 financial_registry_inputs=financial_registry_inputs)["run_id"]
    except Exception as exc:
        raise OwnerDailyError(
            "Repository preflight", f"OWNER_JOURNAL_INITIALIZATION_FAILED:{type(exc).__name__}:{exc}",
            "A durable crash-resume journal could not be written before material work began. "
            "Resolve the underlying filesystem/permissions issue for "
            "operations-review/owner-daily-journal-v1/ and rerun.",
            financial_registry_inputs=financial_registry_inputs,
        ) from exc


def _journal_advance(root: Path, run_id: str | None, stage: str, **kwargs: Any) -> None:
    if run_id is None:
        return
    try:
        journal.advance(root, run_id, stage, **kwargs)
    except Exception:
        pass


def _journal_advance_strict(root: Path, run_id: str, stage: str, **kwargs: Any) -> None:
    """Fail-closed counterpart to `_journal_advance`, for stage transitions that GATE a
    subsequent external side effect (a Git push, a publication, materializing an artifact the
    owner will act on) -- see CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1
    section 3. For this production owner workflow, durable stage transitions are the crash/resume
    authority: if the durable write itself cannot be trusted, blindly continuing to the next side
    effect would leave the owner unable to tell, after a later crash, whether that side effect
    ever ran. Raises `OwnerDailyError` (never silently swallows, unlike `_journal_advance`) so the
    caller stops -- via `run_workflow`'s own outer exception handler, which still records FAILED
    best-effort -- before that next side effect is attempted.
    """
    try:
        journal.advance(root, run_id, stage, **kwargs)
    except Exception as exc:
        raise OwnerDailyError(
            "Owner journal", f"OWNER_JOURNAL_ADVANCE_FAILED:{stage}:{type(exc).__name__}:{exc}",
            "A durable owner-journal stage transition could not be recorded, so the next "
            "external side effect was never attempted. Resolve the underlying issue for "
            "operations-review/owner-daily-journal-v1/ and rerun; already-completed upstream "
            "work is independently reverified and reused, not redone.",
        ) from exc


def _resolve_intended_session(now: datetime | None = None) -> str | None:
    """Best-effort resolution of "what session would an ORDINARY fresh Daily invocation intend
    right now", using the same governed calendar contract already used elsewhere
    (``daily_session_level2_package.resolve_level2_session`` -> ``mva_exact_session_snapshot.
    resolved_completed_session``: pure weekday-calendar arithmetic, no network). This is used
    ONLY to decide whether a durable journal from a PRIOR invocation is safe to auto-resume as
    though it were THIS run -- never to select the session Canonical Daily itself acquires
    (that remains ``canonical_daily_operation``'s own session gate). A resolution failure here
    must never block Daily: ``_auto_resumable_session`` below treats ``None`` as "auto-resume
    cannot safely happen", not as license to fall back to the pre-fix unsafe behavior.
    """
    try:
        # Follow the very same calendar leaf used by resolve_level2_session /
        # resolved_completed_session, without importing their producer graph.
        from stocklookup_core.evidence.freshness_history import latest_completed_market_day
        from vn_time import VN_TZ, vn_now
        observed = now or vn_now()
        local = observed.astimezone(VN_TZ) if observed.tzinfo else observed.replace(tzinfo=VN_TZ)
        return latest_completed_market_day(local).isoformat()
    except Exception:
        return None


def _auto_resumable_session(root: Path, runtime_root: Path, *, intended_session: str | None) -> str | None:
    """Read-only: if the durable owner journal shows an interrupted/partial run whose RESOLVED
    session already reached full canonical-Daily completion (LOCAL_COMPLETE/READY/READY -- the
    same gate an explicit ``--replay-completed-session`` already checks) AND that resolved
    session matches ``intended_session`` (today's session, per ``_resolve_intended_session``),
    return that session so the caller can resume publication from it instead of re-running
    acquisition and Daily Producer. Returns None (never raises) when there is nothing safely
    resumable -- the caller then runs a normal fresh Daily, exactly as it always has.

    ``intended_session=None`` (resolution itself failed) unconditionally disables auto-resume --
    it must never fall back to accepting ANY resolved session as resumable. See
    CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1 section 1: a COMPLETE (or
    merely incomplete) journal for an OLDER session must never be silently replayed as today's
    Daily just because nothing else was asked -- ``journal.resumable_state`` already refuses to
    call a session resumable when its resolved session differs from ``intended_session``; this
    function's own pre-fix defect was calling it with ``intended_session=None``, which defeated
    that check entirely. Section 13: a session whose own analytical kernel never finished must
    never be treated as resumable by re-entering Daily Producer -- this only ever resumes from
    PUBLICATION onward, using the exact same completion gate a manual replay already uses.
    """
    if intended_session is None:
        return None
    try:
        state = journal.resumable_state(root, intended_session=intended_session)
    except Exception:
        return None
    if state.get("action") not in ("RESUME", "ALREADY_COMPLETE"):
        return None
    session = state.get("resolved_session")
    if not session:
        return None
    try:
        verify_daily_completion(root, runtime_root, session=session)
    except OwnerDailyError:
        return None
    return session


POST_HANDOFF_FINALIZATION_COMPONENT = "Post-handoff finalization"


def _finalization_event(telemetry: Any, status: str, label: str, *, phase_index: int = 6, **extra: Any) -> None:
    """DAILY_FINALIZATION_VISIBILITY_20261207: after [5/5] reads XONG the parent still refreshes
    the private surface and compacts sealed sessions (measured 2026-12-07: ~9.5 min) before the
    terminal banner. Without an event the console looked finished while the writer was live.
    Events ride the workflow's last owner phase (6 for CORE + AI, 9 for full publish) as a subtask."""
    if telemetry is None:
        return
    telemetry.emit(phase_index=phase_index, component=POST_HANDOFF_FINALIZATION_COMPONENT, subtask="finalization",
                   progress_kind="OTHER", status=status, extra={"task_label": label, **extra})


def _compact_sealed_retained_sessions(session: str, telemetry: Any = None, phase_index: int = 6) -> dict[str, Any]:
    """PHASE0_STORAGE_SURVIVAL_20261205: post-publication, fail-soft NTFS compression of sealed
    prior sessions. Runs only after the AI handoff is remotely verified; never changes PASS."""
    evidence = os.environ.get("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT", "").strip()
    if os.environ.get("STOCKLOOKUP_RETAINED_COMPACTION", "1") == "0" or not evidence:
        return {"status": _NOT_REQUESTED, "reason_code": "NO_RETAINED_EVIDENCE_ROOT" if not evidence else "DISABLED"}
    label = "Nén lưu trữ các phiên cũ — vui lòng chưa đóng cửa sổ"
    _finalization_event(telemetry, "BEGIN", label, phase_index=phase_index)

    def progress(done: int, total: int) -> None:
        _finalization_event(telemetry, "RUNNING", f"{label} ({done}/{total} thư mục)", phase_index=phase_index)

    try:
        from stocklookup_core.evidence.retained_session_compaction import compact_sealed_sessions
        result = compact_sealed_sessions(Path(evidence) / "operations-review", str(session), progress=progress)
    except Exception as exc:  # noqa: BLE001 -- storage hygiene never revises the Daily result
        result = {"status": "UNAVAILABLE", "reason_code": "COMPACTION_ERROR:" + type(exc).__name__}
    _finalization_event(telemetry, "END", "Nén lưu trữ các phiên cũ: " + str(result.get("status")),
                        phase_index=phase_index, compaction_status=result.get("status"), reclaimed_bytes=result.get("reclaimed_bytes"))
    return result


def _compaction_summary(result: Mapping[str, Any]) -> dict[str, Any]:
    return {key: result.get(key) for key in ("status", "reason_code", "reclaimed_bytes", "logical_bytes",
                                             "allocated_before", "allocated_after", "wall_seconds",
                                             "skipped_already_compressed") if key in result} | {
        "directories": len(result.get("compacted") or []), "defects": (result.get("defects") or [])[:5]}


def _refresh_private_owner_surface(
    root: Path,
    runtime_root: Path,
    session: str,
    *,
    web_dir: Path,
    completion: Mapping[str, Any],
) -> dict[str, Any]:
    """PHASE1B_PRIVATE_DASHBOARD_20261205: post-handoff, fail-soft refresh of the local/private
    Dashboard surface for the exact completed session. Runs in the parent process after the
    Daily child has exited and the AI handoff is remotely verified; never fails or blocks Daily,
    never mutates AI Handoff bytes, and never pushes or publishes to GitHub Pages."""
    if os.environ.get("STOCKLOOKUP_PRIVATE_OWNER_SURFACE", "1") == "0":
        return {"status": _NOT_REQUESTED, "session": session, "publication_surface": "LOCAL", "reason_code": "DISABLED"}
    try:
        import release_session_contract
        from stocklookup_core.decision.private_owner_surface import materialize_private_owner_surface
        record = completion.get("record") if isinstance(completion.get("record"), Mapping) else {}
        source = completion.get("source")
        retained_root = workspace_path("retained", root)
        return materialize_private_owner_surface(
            session=str(session),
            runtime_root=runtime_root,
            web_dir=web_dir,
            repo_root=root,
            retained_evidence_root=retained_root,
            operation_dir=Path(source) if source else None,
            producer_run_identity=record.get("daily_producer_run_identity"),
            expected_operation_identity=completion.get("operation_id"),
            resolve_release_session=release_session_contract.resolve_release_session,
            materialize_runtime=materialize_release_ready_runtime,
            workspace_profile=workspace_profile(),
        )
    except Exception as exc:  # noqa: BLE001 -- private surface refresh never revises the Daily result
        return {
            "status": "UNAVAILABLE",
            "session": session,
            "publication_surface": "LOCAL",
            "reason_code": f"PRIVATE_OWNER_SURFACE_ERROR:{type(exc).__name__}:{exc}",
        }


def _private_owner_surface_summary(result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: result.get(key)
        for key in (
            "status",
            "session",
            "publication_surface",
            "reason_code",
            "output_dir",
            "entry_page",
            "brief_path",
            "build_id",
            "brief_identity",
            "runtime_action",
            "portfolio_status",
            "confirmed_holdings_count",
            "owner_focus_count",
            "wall_seconds",
            "peak_rss_bytes",
        )
        if key in result
    }



# PRIVATE_DASHBOARD_INDEPENDENCE_20261212: LOCAL readiness is reported separately from remote
# delivery. It never changes what PASS/FAILED/PARTIAL mean; it only states, per part, whether the
# Owner can read the exact session locally and what happened to the remote AI handoff.
def _local_readiness(session: str, private_owner_surface: Mapping[str, Any] | None, *,
                     remote_handoff: str, remote_reason: str | None = None) -> dict[str, Any]:
    surface = private_owner_surface or {}
    ready = surface.get("status") == "READY" and surface.get("session") == session
    return {
        "session": session,
        "producer_local": "LOCAL_COMPLETE",
        "presentation_bound": "VERIFIED",
        "private_owner_surface": str(surface.get("status") or "NOT_ATTEMPTED"),
        "owner_can_read_session_locally": bool(ready),
        "remote_ai_handoff": remote_handoff,
        **({"remote_ai_handoff_reason": remote_reason} if remote_reason else {}),
        "ai_required_for_local_surface": False,
    }


def _refresh_local_surface_after_remote_failure(
    root: Path, runtime_root: Path, session: str, *, web_dir: Path, completion: Mapping[str, Any],
    telemetry: Any, phase_index: int, failure: BaseException,
) -> None:
    """Remote handoff failed after the Producer's mandatory local gates (LOCAL_COMPLETE, retained
    state, presentation BOUND) all passed: refresh the exact-session LOCAL surface, then let the
    original failure propagate unchanged. The remote failure is never hidden or re-labelled.
    A refusal caused by this session's own retained evidence is not a remote failure: the LOCAL
    surface is then not refreshed, so unvalidated evidence never becomes a READY Dashboard."""
    reason = getattr(failure, "reason", None) or f"{type(failure).__name__}:{failure}"
    if getattr(failure, "local_evidence_refusal", False):
        failure.private_owner_surface = {"status": "NOT_ATTEMPTED", "session": session, "publication_surface": "LOCAL",
                                         "reason_code": "LOCAL_EVIDENCE_REFUSED_BY_HANDOFF_GATE"}
        failure.local_readiness = _local_readiness(session, failure.private_owner_surface,
                                                   remote_handoff="REFUSED_LOCAL_EVIDENCE", remote_reason=str(reason))
        return
    _finalization_event(telemetry, "BEGIN", "Làm mới màn hình riêng tư (AI handoff lỗi) — vui lòng chưa đóng cửa sổ",
                        phase_index=phase_index)
    surface = _refresh_private_owner_surface(root, runtime_root, session, web_dir=web_dir, completion=completion)
    _finalization_event(telemetry, "END", "Làm mới màn hình riêng tư: " + str(surface.get("status")),
                        phase_index=phase_index)
    summary = _private_owner_surface_summary(surface)
    failure.private_owner_surface = summary
    failure.local_readiness = _local_readiness(session, summary, remote_handoff="FAILED", remote_reason=str(reason))

def _t0_snapshot_attestation(root: Path, completion: Mapping[str, Any]) -> dict[str, Any]:
    """Resolve the already-retained T0 snapshot identity. Never recomputes it."""
    record = completion.get("record") if isinstance(completion.get("record"), Mapping) else {}
    snapshot = record.get("prospective_decision_snapshot") if isinstance(record.get("prospective_decision_snapshot"), Mapping) else {}
    identity = snapshot.get("identity")
    status = snapshot.get("status")
    source_id = snapshot.get("source_integrated_decision_identity")
    if not identity:
        lineage = record.get("lineage") if isinstance(record.get("lineage"), Mapping) else {}
        identity = lineage.get("prospective_decision_snapshot")
    if not identity:
        bundle = _load_session_handoff_bundle(root, completion)
        declared = bundle.get("prospective_decision_snapshot") if isinstance(bundle, Mapping) else {}
        if isinstance(declared, Mapping):
            identity = declared.get("identity")
            status = status or declared.get("status")
            source_id = source_id or declared.get("source_integrated_decision_artifact_identity")
    if isinstance(identity, str) and identity:
        attested = {"status": status or "RETAINED", "identity": identity}
        if source_id:
            attested["source_integrated_decision_identity"] = source_id
        return attested
    return {"status": "UNAVAILABLE", "identity": None, "reason": "T0_SNAPSHOT_IDENTITY_NOT_RETAINED"}


def _load_session_handoff_bundle(root: Path, completion: Mapping[str, Any]) -> dict[str, Any] | None:
    candidates: list[Path] = []
    record = completion.get("record") if isinstance(completion.get("record"), Mapping) else {}
    relative = ((record.get("tiers") or {}) if isinstance(record.get("tiers"), Mapping) else {}).get("session_handoff_bundle")
    if relative:
        candidates.append(Path(root) / str(relative))
    source = completion.get("source")
    if source:
        candidates.append(Path(source) / "session_handoff_bundle.json")
    for path in candidates:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, TypeError):
            continue
        if isinstance(payload, dict):
            return payload
    return None


def _dashboard_complete_attestation(dashboard: Mapping[str, Any], session: str) -> dict[str, Any]:
    return {
        "session": session,
        "status": dashboard.get("status"),
        "publication_state": dashboard.get("publication_state"),
        "release_source_sha": dashboard.get("release_source_sha"),
        "public_byte_identity": dashboard.get("public_byte_identity"),
        "attestation_identity": dashboard.get("attestation_identity"),
        "content_identity": dashboard.get("content_identity"),
        "build_id": dashboard.get("build_id"),
        "resume_status": dashboard.get("resume_status"),
    }


_NOT_REQUESTED = "NOT_REQUESTED"


def _dashboard_not_requested(web_dir: Path, session: str) -> dict[str, Any]:
    """CORE + AI never publishes the Dashboard, so it never reports this session as PUBLISHED.

    The last published session is read from the local Dashboard checkout only: no fetch, no
    Pages request. That basis is named so it is never mistaken for remote verification.
    """
    last: dict[str, Any] = {"session": None, "build_id": None, "basis": "LOCAL_DASHBOARD_BUILD_INFO_UNREADABLE"}
    try:
        info = json.loads((web_dir / "data" / "build_info.json").read_text(encoding="utf-8"))
        market_session = info.get("market_session") if isinstance(info, dict) else None
        if isinstance(market_session, str) and SESSION_RE.match(market_session):
            last = {"session": market_session, "build_id": info.get("build_id"),
                    "basis": "LOCAL_DASHBOARD_BUILD_INFO_NOT_REMOTE_VERIFIED"}
    except (OSError, ValueError):
        pass
    return {"status": _NOT_REQUESTED, "publication_state": _NOT_REQUESTED, "expected_session": session,
            "observed_session": None, "reason": "CORE_AI_WORKFLOW_DASHBOARD_NOT_REQUESTED",
            "last_published": last, "stale": last["session"] != session}


def _require_remote_handoff_attestation(handoff: Mapping[str, Any], session: str, *, exact: bool) -> None:
    """Phase 6 owns remote verification: a handoff without exact-session remote proof is not done.

    ``verify_remote_publication`` already binds session, build and origin/main. This guards its
    result at the Owner boundary: a contradicting session always fails; CORE + AI, which has no
    separate remote-verification phase, additionally requires the session to be stated.
    """
    remote = handoff.get("remote")
    stated = remote.get("latest_session") if isinstance(remote, Mapping) else None
    if (not isinstance(remote, Mapping) or (stated != session if exact or stated is not None else False)
            or not isinstance(remote.get("remote_sha"), str) or not remote["remote_sha"]):
        raise OwnerDailyError("AI handoff build", "AI_HANDOFF_REMOTE_ATTESTATION_INVALID",
                              "The AI handoff repository did not prove this exact session on origin/main. "
                              "Nothing was reported as delivered; start Daily again to republish.")


def _workflow_completion(dashboard: Mapping[str, Any], action_center: Mapping[str, Any]) -> dict[str, str]:
    """What a PASS covers, stated per part: PASS alone never implies an optional publication."""
    return {"core": "COMPLETE", "ai_handoff": "PUBLISHED_REMOTE_VERIFIED",
            "dashboard_publication": str(dashboard.get("publication_state") or dashboard.get("status")),
            "action_center": str(action_center.get("status")),
            "owner_view": str((action_center.get("view_open") or {}).get("status") or _NOT_REQUESTED)}


def _presentation_bound_state(root: Path, session: str) -> str:
    """UNKNOWN on any failure -- the caller must never record ``journal.PRESENTATION_BOUND`` on
    an unknown basis. See CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1
    section 4."""
    try:
        from stocklookup_core.decision.post_handoff_presentation_attestation import presentation_bound_state, read_attestation
        return presentation_bound_state(read_attestation(root, session))
    except Exception:
        return "UNKNOWN"


# --- CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1 section 4: genuine
# stage-aware resume. Each helper below is a READ-ONLY, independent re-derivation of "did this
# exact session's side effect already durably happen" from the real external system itself --
# never from the journal's own stage text, which is only ever used to decide whether Daily
# Producer acquisition itself may be skipped (see `_auto_resumable_session` above). A caller
# invokes the corresponding publish/materialize step only when the matching helper here returns
# None; this makes "journal stale/incomplete + external state already advanced" (section 5) and
# "verification fails -> resume from the earliest safe stage" (section 4) automatic side effects
# of always reconciling against truth, regardless of what the journal itself claims.
def _verify_dashboard_published(
    web_dir: Path,
    session: str,
    *,
    producer_root: Path | None = None,
    git_runner=None,
) -> dict[str, Any] | None:
    """Skip Dashboard publication only when independent governed publication proof
    already shows this exact session PUBLISHED on the current Dashboard origin/main
    SHA with public-byte identity PASS.

    Local ``build_info.json`` session equality is necessary and never sufficient.
    Journal text is never consulted. This helper never dispatches CI or Pages; a
    None result lets the existing idempotent publisher run again.
    """
    local = verify_dashboard_session(web_dir, session)
    if local.get("status") != "READY" or producer_root is None:
        return None
    try:
        release_sha = resolve_dashboard_origin_main_sha(web_dir, git_runner=git_runner)
        attested = verify_existing_publication_completion(
            producer_root, session=session, release_source_sha=release_sha,
        )
    except Exception:
        return None
    if not attested:
        return None
    return {
        "status": "READY",
        "expected_session": session,
        "observed_session": local.get("observed_session"),
        "build_id": local.get("build_id"),
        "publication_state": attested.get("publication_state"),
        "release_source_sha": attested.get("release_source_sha"),
        "public_byte_identity": attested.get("public_byte_identity"),
        "attestation_identity": attested.get("attestation_identity"),
        "content_identity": attested.get("content_identity"),
        "resume_status": "REUSED_EXISTING_PUBLICATION",
    }


def _verify_ai_handoff_published(handoff_repo: Path, session: str) -> dict[str, Any] | None:
    """Reuses the existing `preflight_repository` sync (the same one `publish_ai_handoff` itself
    calls first) to bring the local handoff checkout to a verified `origin/main`, then reads its
    `LATEST.json` pointer directly -- proof from the remote repository itself, never from journal
    text. Any failure (repo missing/dirty/unreachable, pointer unreadable) is "not verified",
    never an error: the caller simply republishes via the existing idempotent `publish_ai_handoff`
    contract, exactly as it already would with no prior journal at all."""
    try:
        preflight = preflight_repository(handoff_repo, expected_name="stocklookup-ai-handoffs",
                                         expected_remote_fragment="stocklookup-ai-handoffs")
        latest = json.loads((handoff_repo / "LATEST.json").read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(latest, dict) or latest.get("status") != "READY_FOR_AI" or latest.get("latest_session") != session:
        return None
    return {"remote_sha": preflight["head"], "latest_session": session, "handoff_build_id": latest.get("handoff_build_id")}


def _verify_action_center_ready(session: str, *, root: Path | None = None) -> dict[str, Any] | None:
    """Reads the exact-session Action Center artifact the way `materialize_action_center` itself
    writes it (`personal_investment_decision_action_center.write_private_artifact`/
    `write_markdown`) and confirms both files exist and the JSON payload is genuinely addressed
    to `session` with a real identity -- never merely that a file of that name is present."""
    import personal_investment_decision_action_center as action_center
    base = root or action_center.default_action_center_root()
    json_path = base / session / "personal_investment_decision_action_center_v1.json"
    markdown_path = base / session / "personal_investment_decision_action_center.md"
    try:
        payload = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if (not isinstance(payload, dict) or payload.get("session") != session
            or not payload.get("artifact_identity") or not markdown_path.is_file()):
        return None
    return {"status": "READY", "session": session, "portfolio_status": (payload.get("portfolio") or {}).get("status"),
           "json_path": str(json_path), "view_path": str(markdown_path), "identity": payload.get("artifact_identity")}


from tools.capture_writer_lease import exclusive_writer


@exclusive_writer
def run_workflow(*, root: Path = ROOT, runtime_root: Path = DEFAULT_RUNTIME,
                 handoff_repo: Path = DEFAULT_HANDOFF_REPO, dashboard_web_dir: Path = DEFAULT_WEB_DIR,
                 publish_dashboard: bool = True, dashboard_complete_publication: bool = True,
                 replay_completed_session: str | None = None,
                 telemetry: OwnerDailyProgress | None = None,
                 workflow_mode: str = WORKFLOW_FULL_PUBLISH) -> dict[str, Any]:
    # The launcher default is CORE + AI (see main); FULL_PUBLISH is the Owner's explicit request.
    if workflow_mode not in (WORKFLOW_CORE_AI, WORKFLOW_FULL_PUBLISH):
        raise ValueError("WORKFLOW_MODE_UNKNOWN")
    full_publish = workflow_mode == WORKFLOW_FULL_PUBLISH
    bind_active_workspace(root)
    root, runtime_root, handoff_repo = root.resolve(), runtime_root.resolve(), handoff_repo.resolve()
    dashboard_web_dir = dashboard_web_dir.resolve()
    profile = workspace_profile()
    if profile:
        paths = profile["paths"]
        if (root != paths["producer"] or runtime_root != paths["runtime"]
                or handoff_repo != paths["handoff"] or dashboard_web_dir != paths["dashboard"]):
            raise ValueError("WORKFLOW_WORKSPACE_PROFILE_CONFLICT")
        os.environ.update(workspace_environment())

    # Integrity is mandatory for fresh Daily and replay alike, before journal/analytical work.
    financial_registry_inputs = _require_financial_registry_inputs(root)
    from stocklookup_core.evidence.official_ocr_layout_proof import (
        registry_child_environment, registry_child_attestations,
    )
    run_id = None
    dashboard: dict[str, Any] | None = None
    previous_registry_environment = {}
    financial_registry_child_attestations = {"pids": [], "status": "REGISTRY_NOT_LOADED_BY_CHILD"}
    try:
        # Read the PRE-EXISTING journal (if any) before superseding it below -- this is the only
        # source of "was a session interrupted mid-publication last time" this invocation has.
        auto_resumed = False
        intended_session = replay_completed_session
        if not replay_completed_session:
            intended_session = _resolve_intended_session()
            prior_journal = journal.read_journal(root)
            auto_session = _auto_resumable_session(root, runtime_root, intended_session=intended_session)
            if auto_session:
                replay_completed_session = auto_session
                intended_session = auto_session
                auto_resumed = True
            elif (prior_journal is not None and prior_journal.get("stage") != journal.COMPLETE
                  and prior_journal.get("resolved_session") not in (None, intended_session)):
                # An earlier invocation left an INCOMPLETE journal for a DIFFERENT (older) session --
                # this run must never silently replay it as today's Daily (section 1). Superseding it
                # with a fresh run is the existing, already-governed behavior (`start_run` always
                # supersedes); this only makes the abandoned state visible on the console/log instead
                # of silent, per section 1's "surface explicitly" requirement.
                print("STATUS: SUPERSEDING_INCOMPLETE_PRIOR_OWNER_RUN")
                print(f"PRIOR_RUN_SESSION: {prior_journal.get('resolved_session')}")
                print(f"PRIOR_RUN_STAGE: {prior_journal.get('stage')}")
                print(f"PRIOR_RUN_ID: {prior_journal.get('run_id')}")
                print(f"NEW_INTENDED_SESSION: {intended_session}")

        run_id = _journal_start(root, intended_session=intended_session,
                                financial_registry_inputs=financial_registry_inputs)
        registry_environment = registry_child_environment(root, financial_registry_inputs, run_id=run_id)
        previous_registry_environment = {key: os.environ.get(key) for key in registry_environment}
        os.environ.update(registry_environment)
        # SESSION_RESOLVED must be durable BEFORE any material work begins (repository preflight,
        # acquisition, ...) -- see section 2. When the exact session is already definitively known
        # (an explicit replay, or a verified auto-resume) it is recorded immediately, with its
        # resolved_session set. A genuinely fresh acquisition only has a calendar-arithmetic
        # INTENDED value at this point -- never authoritative until Daily Producer's own gate
        # confirms it below -- so the stage is marked reached now, but resolved_session is filled
        # in once that confirmation exists (right after `_run_daily`), so this can never record a
        # resolved_session a later confirmation might contradict.
        if replay_completed_session:
            _journal_advance_strict(root, run_id, journal.SESSION_RESOLVED, resolved_session=replay_completed_session)
        else:
            # `intended_session` (when resolved at all) is only a calendar-arithmetic ESTIMATE of
            # what a fresh acquisition intends -- it may legitimately differ from what Daily
            # Producer's own gate eventually confirms below (see `_resolve_intended_session`'s own
            # docstring). Pre-setting `resolved_session` here to that estimate would make the
            # confirmation call below raise JOURNAL_SESSION_IDENTITY_MISMATCH on any such benign
            # divergence -- so only the STAGE is marked reached now; resolved_session is filled in
            # exactly once, from the one authoritative source, right after `_run_daily` confirms it.
            _journal_advance_strict(root, run_id, journal.SESSION_RESOLVED)

        # A replay/verified auto-resume may carry the governed Daily registry as its sole pending
        # diff (kernel completed, then interrupted before `commit_daily_state`). A fresh Daily
        # passes completed_session=None. The only fresh-path registry admission is the additive
        # pre-Producer input freeze decided inside preflight_repository; it is not completion.
        if telemetry is not None:
            telemetry.emit(phase_index=1, progress_kind="PIPELINE", status="BEGIN")
        producer = preflight_repository(root, expected_name="stock-core-private", expected_remote_fragment="stock-core-private",
                                        completed_session=replay_completed_session, runtime_root=runtime_root)
        # This process imported its code before the pull: nothing past phase 1 may run on it.
        # A process that was itself relaunched for this reason fails closed instead of looping.
        if producer["status"] == "FAST_FORWARDED":
            if os.environ.get(CODE_HEAD_ENV):
                raise OwnerDailyError("Repository preflight", "PRODUCER_CODE_ADVANCED_AFTER_RELAUNCH:" + producer["head"],
                                      "origin/main advanced again while Daily was restarting on new code. "
                                      "Nothing analytical ran; start Daily again.")
            raise ProducerCodeAdvanced(producer["head"])
        # The Consumer checkout whose code Daily and the release path execute is governed before
        # any analytical work too (fresh Daily and replay/resume alike).
        consumer_preflight = preflight_consumer_repository(consumer_root_for(root), producer_root=root)
        # The canonical Dashboard checkout must be publishable before analytical work starts:
        # a stale-but-clean checkout is fast-forwarded here, a dirty/ahead/diverged one stops
        # Daily now instead of failing Dashboard publication after the whole Daily.
        if not full_publish:
            # The Dashboard checkout is neither read for publication nor fast-forwarded.
            dashboard_preflight = {"status": _NOT_REQUESTED, "reason": "CORE_AI_WORKFLOW_DASHBOARD_NOT_REQUESTED"}
        else:
            dashboard_preflight = (preflight_dashboard_repository(dashboard_web_dir) if publish_dashboard
                                   else {"status": "SKIPPED", "reason": "DASHBOARD_PUBLICATION_DISABLED"})
        # The mandatory host gate belongs to phase 1: Canonical Daily is never shown as started
        # until a fresh acquisition's host preflight has returned READY. Replay acquires nothing.
        host_ready = None if replay_completed_session else _require_host_ready(root)
        if telemetry is not None:
            telemetry.emit(phase_index=1, progress_kind="PIPELINE", status="END")

        if telemetry is not None:
            telemetry.emit(phase_index=2, progress_kind="PIPELINE", status="BEGIN")
        if replay_completed_session:
            daily_status = "ALREADY_COMPLETED / RESUMED" if auto_resumed else "ALREADY_COMPLETED / REUSED"
        else:
            _run_daily(root, runtime_root, telemetry=telemetry, host_ready=host_ready,
                       include_tactical_shadow=full_publish, financial_registry_inputs=financial_registry_inputs)
            daily_status = "COMPLETED"
        if telemetry is not None:
            telemetry.emit(phase_index=2, progress_kind="PIPELINE", status="END")

        if telemetry is not None:
            telemetry.emit(phase_index=3, progress_kind="PIPELINE", status="BEGIN")
        completion = verify_daily_completion(root, runtime_root, session=replay_completed_session) if replay_completed_session else verify_daily_completion(root, runtime_root)
        if not replay_completed_session:
            _journal_advance_strict(root, run_id, journal.SESSION_RESOLVED, resolved_session=str(completion["session"]))
        if telemetry is not None:
            telemetry.set_session(str(completion["session"]))
            operation_directory = (completion.get("record") or {}).get("operation_directory")
            if operation_directory:
                candidate = Path(operation_directory)
                telemetry.set_run_output_paths([candidate if candidate.is_absolute() else root / candidate])
            telemetry.emit(phase_index=3, progress_kind="PIPELINE", status="END")
        _journal_advance_strict(root, run_id, journal.LOCAL_COMPLETE, resolved_session=str(completion["session"]))

        # Section 4.B: `commit_daily_state` is already its own independent verification -- it
        # reads real tracked Git state and only commits/pushes a genuine diff, returning NO_CHANGE
        # (never a duplicate commit) when the registry already reflects this session as retained.
        # Calling it unconditionally on resume both re-verifies and skips redundant Git mutation
        # in one already-governed step; see PRODUCER_STATE_RETAINED's existing tests.
        if telemetry is not None:
            telemetry.emit(phase_index=4, progress_kind="PIPELINE", status="BEGIN")
        producer_state = commit_daily_state(root, str(completion["session"]))
        _journal_advance_strict(root, run_id, journal.PRODUCER_STATE_RETAINED)
        if telemetry is not None:
            telemetry.emit(phase_index=4, progress_kind="PIPELINE", status="END")

        # Presentation binding (Signal Velocity / Flow-Price additively joined into the
        # Workspace/Screener presentation) happens inside canonical_daily_operation.py itself,
        # before this workflow ever sees a completed session. This stage may only be recorded
        # when the dedicated attestation artifact proves a real, verifiable outcome (BOUND or a
        # legitimate UNAVAILABLE) -- never merely because the kernel was expected to have
        # attempted it (section 4). An UNKNOWN outcome (older session, attestation never written,
        # or corrupt) must never reach owner COMPLETE (section 1): publication is refused before
        # it starts -- core analytical Daily and the governed registry commit above are already
        # durable (LOCAL_COMPLETE / PRODUCER_STATE_RETAINED), only the owner's own terminal result
        # is withheld.
        session = str(completion["session"])
        presentation_state = _presentation_bound_state(root, session)
        financial_registry_child_attestations = registry_child_attestations(root, run_id, financial_registry_inputs)
        if presentation_state == "UNKNOWN":
            _journal_advance(root, run_id, journal.BLOCKED, detail={
                "reason": "PRESENTATION_UNKNOWN_CANNOT_COMPLETE", "presentation_state": presentation_state,
                "financial_registry_child_attestations": financial_registry_child_attestations,
                "financial_registry_inputs": financial_registry_inputs,
            })
            return {"status": "BLOCKED", "session": completion["session"], "daily_status": daily_status,
                    "producer_preflight": producer, "dashboard_preflight": dashboard_preflight, "consumer_preflight": consumer_preflight, "producer_state": producer_state,
                    "presentation_state": presentation_state, "reason": "PRESENTATION_UNKNOWN_CANNOT_COMPLETE",
                    "hint": "The dedicated post-handoff presentation attestation for this session is missing or "
                            "does not yet prove BOUND/LEGITIMATE_UNAVAILABLE. Publication was refused before it "
                            "started; rerun once the attestation is written.",
                    "journal_run_id": run_id, "financial_registry_child_attestations": financial_registry_child_attestations,
                "financial_registry_inputs": financial_registry_inputs}
        _journal_advance_strict(root, run_id, journal.PRESENTATION_BOUND, detail={"presentation_state": presentation_state})

        # WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_DAILY_DASHBOARD_BINDING_V1: publish the exact
        # resolved Daily session to the Dashboard via the existing governed release path before
        # AI handoff / Action Center -- a successful Daily must never leave the owner-facing
        # Dashboard on a stale session. A Dashboard failure does not block the independent
        # downstream steps below; it degrades the final status to PARTIAL instead (see main()).
        # Section 4.D: before re-running the (expensive, side-effecting) release pipeline, an
        # independent verification first checks whether governed publication completion already
        # proves this exact session PUBLISHED on the current Dashboard origin/main SHA with
        # public-byte identity PASS. Local build_info session equality is never enough, and
        # journal DASHBOARD_PUBLISHED is never consulted.
        if telemetry is not None and full_publish:
            telemetry.emit(phase_index=5, progress_kind="PUBLICATION", status="BEGIN")
        if not full_publish:
            dashboard = _dashboard_not_requested(dashboard_web_dir, session)
        elif not publish_dashboard:
            dashboard = {"status": "SKIPPED", "expected_session": session, "observed_session": None,
                        "reason": "DASHBOARD_PUBLICATION_DISABLED"}
        else:
            verified_dashboard = _verify_dashboard_published(
                dashboard_web_dir, session, producer_root=root,
            )
            dashboard = verified_dashboard if verified_dashboard is not None else publish_dashboard_release(
                root, runtime_root, session, web_dir=dashboard_web_dir,
                producer_run_identity=completion["record"]["daily_producer_run_identity"],
                complete_publication=dashboard_complete_publication,
            )
        if telemetry is not None and full_publish:
            if not publish_dashboard:
                dashboard_end_status = "END"
                dashboard_end_reason = "DASHBOARD_PUBLICATION_DISABLED"
            elif dashboard.get("status") in {"READY", "SKIPPED"}:
                dashboard_end_status = "END"
                dashboard_end_reason = None
            else:
                # A push, a queued run, or a failed remote gate is not a completed phase.
                dashboard_end_status = "FAILED"
                dashboard_end_reason = str(dashboard.get("reason") or dashboard.get("status") or "DASHBOARD_NOT_READY")
            telemetry.emit(
                phase_index=5, progress_kind="PUBLICATION",
                status=dashboard_end_status, reason=dashboard_end_reason,
            )
        if dashboard["status"] in {"READY", "SKIPPED"}:
            _journal_advance_strict(root, run_id, journal.DASHBOARD_PUBLISHED, detail={"status": dashboard["status"]})

        # Section 4.E: same pattern -- verify the AI handoff repo's own `origin/main` LATEST.json
        # pointer before republishing; `publish_ai_handoff` is itself already idempotent
        # (NO_OP_ALREADY_PUBLISHED), but this additionally skips its `git fetch`/remote-verify
        # network round trip entirely once independently proven.
        if telemetry is not None:
            telemetry.emit(phase_index=6, progress_kind="PUBLICATION", status="BEGIN")
        try:
            verified_handoff = _verify_ai_handoff_published(handoff_repo, session)
            handoff = ({"publication": {"status": "ALREADY_PUBLISHED_VERIFIED"}, "remote": verified_handoff}
                      if verified_handoff is not None else publish_ai_handoff(root, handoff_repo, completion))
            _require_remote_handoff_attestation(handoff, session, exact=not full_publish)
        except Exception as handoff_failure:
            _refresh_local_surface_after_remote_failure(
                root, runtime_root, session, web_dir=dashboard_web_dir, completion=completion,
                telemetry=telemetry, phase_index=6, failure=handoff_failure,
            )
            raise
        _journal_advance_strict(root, run_id, journal.AI_HANDOFF_PUBLISHED,
                         detail={"remote_sha": (handoff.get("remote") or {}).get("remote_sha")})
        if telemetry is not None and not full_publish:
            telemetry.emit(phase_index=6, progress_kind="PUBLICATION", status="END",
                           reason="REMOTE_VERIFICATION_INCLUDED_IN_HANDOFF_PHASE")
        elif telemetry is not None:
            telemetry.emit(phase_index=6, progress_kind="PUBLICATION", status="END")
            telemetry.emit(phase_index=7, progress_kind="PUBLICATION", status="BEGIN")
            telemetry.emit(phase_index=7, progress_kind="PUBLICATION", status="END",
                           reason="REMOTE_VERIFICATION_RETAINED_IN_GOVERNED_HANDOFF_RESULT")

        # Section 4.F: same pattern for the local-only Action Center artifact.
        if not full_publish:
            # Not requested is not a failure: nothing is built, read or opened.
            action_center = {"status": _NOT_REQUESTED, "session": session,
                             "reason": "CORE_AI_WORKFLOW_ACTION_CENTER_NOT_REQUESTED",
                             "view_open": {"status": _NOT_REQUESTED}}
        else:
            if telemetry is not None:
                telemetry.emit(phase_index=8, progress_kind="PIPELINE", status="BEGIN")
            verified_action_center = _verify_action_center_ready(session)
            action_center = verified_action_center if verified_action_center is not None else materialize_action_center(root, session)
            if action_center["status"] != "PARTIAL":
                _journal_advance_strict(root, run_id, journal.ACTION_CENTER_READY, detail={"status": action_center["status"]})
            if telemetry is not None:
                telemetry.emit(phase_index=8, progress_kind="PIPELINE", status="END")

        financial_registry_child_attestations = registry_child_attestations(root, run_id, financial_registry_inputs)
        dashboard_failed = dashboard["status"] not in {"READY", "SKIPPED", _NOT_REQUESTED}
        if action_center["status"] == "PARTIAL" or dashboard_failed:
            partial_surface = _private_owner_surface_summary(_refresh_private_owner_surface(
                root, runtime_root, session, web_dir=dashboard_web_dir, completion=completion,
            ))
            _journal_advance(root, run_id, journal.BLOCKED, detail={
                "private_owner_surface": partial_surface,
                "dashboard_failed": dashboard_failed, "action_center_status": action_center["status"],
                "financial_registry_child_attestations": financial_registry_child_attestations,
                "financial_registry_inputs": financial_registry_inputs,
            })
            return {"status": "PARTIAL", "session": completion["session"], "daily_status": daily_status,
                    "producer_preflight": producer, "dashboard_preflight": dashboard_preflight, "consumer_preflight": consumer_preflight, "producer_state": producer_state,
                    "dashboard": dashboard, "ai_handoff": handoff, "action_center": action_center,
                    "private_owner_surface": partial_surface,
                    "local_readiness": _local_readiness(session, partial_surface, remote_handoff="PUBLISHED_REMOTE_VERIFIED"),
                    "workflow_mode": workflow_mode, "journal_run_id": run_id,
                    "financial_registry_child_attestations": financial_registry_child_attestations,
                "financial_registry_inputs": financial_registry_inputs}
        if full_publish:
            if telemetry is not None:
                telemetry.emit(phase_index=9, progress_kind="PIPELINE", status="BEGIN")
            action_center["view_open"] = open_action_center_view(str(action_center["view_path"]))
            if telemetry is not None:
                telemetry.emit(phase_index=9, progress_kind="PIPELINE", status="END")
        final_phase = 9 if full_publish else 6
        _finalization_event(telemetry, "BEGIN", "Làm mới màn hình riêng tư — vui lòng chưa đóng cửa sổ",
                            phase_index=final_phase)
        private_owner_surface = _refresh_private_owner_surface(
            root, runtime_root, session, web_dir=dashboard_web_dir, completion=completion,
        )
        _finalization_event(telemetry, "END", "Làm mới màn hình riêng tư: " + str(private_owner_surface.get("status")),
                            phase_index=final_phase)
        retained_compaction = _compact_sealed_retained_sessions(session, telemetry, final_phase)
        completion_scope = _workflow_completion(dashboard, action_center)
        # OWNER_COMPLETE_ATTESTATION: the durable, single terminal record of every identity a
        # PASS is supposed to attest -- see CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_
        # PRESENTATION_JOIN_V1 section 11. Observer/presentation availability itself never needs
        # to be COLLECTED to PASS (a legitimate UNAVAILABLE is fine); this only records whatever
        # each step actually reported. Presentation identities are read from the dedicated
        # attestation artifact (never `record` -- the immutable `daily_operation_record.json`
        # deliberately excludes these volatile post-handoff fields; reading them from there was
        # exactly the pre-fix section-4 defect, which silently made this key always None/absent).
        record = completion.get("record") or {}
        presentation_attestation = None
        try:
            from stocklookup_core.decision.post_handoff_presentation_attestation import read_attestation as _read_attestation
            presentation_attestation = _read_attestation(root, str(completion["session"]))
        except Exception:
            presentation_attestation = None
        presentation_projection = (presentation_attestation or {}).get("presentation_projection") or {}
        signal_velocity = (presentation_attestation or {}).get("signal_velocity") or {}
        flow_price = (presentation_attestation or {}).get("flow_price_divergence_shadow") or {}
        post_handoff_feedback = (presentation_attestation or {}).get("post_handoff_prospective_decision_feedback") or {}
        runtime_restage = (presentation_attestation or {}).get("runtime_restage") or {}
        financial_registry_child_attestations = registry_child_attestations(root, run_id, financial_registry_inputs)
        _journal_advance_strict(root, run_id, journal.COMPLETE, detail={
            "financial_registry_child_attestations": financial_registry_child_attestations,
                "financial_registry_inputs": financial_registry_inputs,
            "session": str(completion["session"]),
            "workflow_mode": workflow_mode, "completion": completion_scope,
            "canonical_daily_operation_identity": record.get("operation_identity"),
            "daily_producer_run_identity": record.get("daily_producer_run_identity"),
            "daily_producer_operation_identity": record.get("daily_producer_operation_identity"),
            "t0_snapshot": _t0_snapshot_attestation(root, completion),
            "producer_state_retained": producer_state.get("status"),
            "consumer_preflight": {"head": consumer_preflight.get("head"), "status": consumer_preflight.get("status")},
            "presentation_bound_state": presentation_state,
            "post_handoff_presentation_projection": {
                "status": presentation_projection.get("status"),
                "lineage_status": presentation_projection.get("lineage_status"),
                "workspace_artifact_identity": presentation_projection.get("workspace_artifact_identity"),
                "sealed_producer_workspace_artifact_identity": (presentation_attestation or {}).get("sealed_producer_workspace_artifact_identity"),
            },
            "signal_velocity": {"status": signal_velocity.get("status"), "identity": signal_velocity.get("artifact_identity")},
            "flow_price_divergence_shadow": {"status": flow_price.get("status"), "identity": flow_price.get("artifact_identity")},
            "post_handoff_prospective_decision_feedback": {"status": post_handoff_feedback.get("status"), "identity": post_handoff_feedback.get("artifact_identity"),
                                                       **({"reason_code": post_handoff_feedback["reason_code"]} if post_handoff_feedback.get("reason_code") else {})},
            "final_runtime_presentation": {"status": runtime_restage.get("status"), "identity": runtime_restage.get("artifact_identity")},
            "dashboard": _dashboard_complete_attestation(dashboard, session),
            "ai_handoff": {"session": session, "remote_sha": (handoff.get("remote") or {}).get("remote_sha"),
                           "handoff_build_id": (handoff.get("remote") or {}).get("handoff_build_id")},
            "action_center": {"session": session, "status": action_center.get("status"), "identity": action_center.get("identity")},
            "private_owner_surface": _private_owner_surface_summary(private_owner_surface),
            "retained_session_compaction": _compaction_summary(retained_compaction),
        })
        return {"status": "PASS", "session": completion["session"], "daily_status": daily_status,
                "producer_preflight": producer, "dashboard_preflight": dashboard_preflight, "consumer_preflight": consumer_preflight, "producer_state": producer_state,
                "dashboard": dashboard, "ai_handoff": handoff, "action_center": action_center,
                "private_owner_surface": _private_owner_surface_summary(private_owner_surface),
                "local_readiness": _local_readiness(session, _private_owner_surface_summary(private_owner_surface),
                                                    remote_handoff="PUBLISHED_REMOTE_VERIFIED"),
                "retained_session_compaction": _compaction_summary(retained_compaction),
                "workflow_mode": workflow_mode, "completion": completion_scope,
                "journal_run_id": run_id, "financial_registry_child_attestations": financial_registry_child_attestations,
                "financial_registry_inputs": financial_registry_inputs}
    except ProducerCodeAdvanced as exc:
        # Not a failure: the relaunched process starts its own journal run, superseding this one.
        exc.financial_registry_inputs = financial_registry_inputs
        raise
    except BaseException as exc:
        if run_id is not None:
            try:
                financial_registry_child_attestations = registry_child_attestations(
                    root, run_id, financial_registry_inputs)
            except (OSError, ValueError, TypeError, KeyError):
                pass  # Preserve the failure and last verified set; never accept malformed rows.
        exc.financial_registry_child_attestations = financial_registry_child_attestations
        # A later phase that raises used to discard a Dashboard result that had already
        # failed closed. The journal keeps that reason beside the exception.
        exc.financial_registry_inputs = financial_registry_inputs
        detail: dict[str, Any] = {"reason": f"{type(exc).__name__}:{exc}",
                                  "financial_registry_child_attestations": financial_registry_child_attestations,
                "financial_registry_inputs": financial_registry_inputs}
        if getattr(exc, "local_readiness", None) is not None:
            detail["local_readiness"] = exc.local_readiness
            detail["private_owner_surface"] = getattr(exc, "private_owner_surface", None)
        if isinstance(dashboard, Mapping) and dashboard.get("status") not in (None, "READY", "SKIPPED", _NOT_REQUESTED):
            detail["dashboard_status"] = dashboard.get("status")
            if dashboard.get("reason"):
                detail["dashboard_reason"] = dashboard.get("reason")
        _journal_advance(root, run_id, journal.INTERRUPTED if isinstance(exc, KeyboardInterrupt) else journal.FAILED,
                         detail=detail)
        raise
    finally:
        for key, value in previous_registry_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def validate_result_path(result_path: Path, *, root: Path) -> Path:
    """Refuse a ``--result-path`` inside the Producer checkout before any workflow work runs.

    A result file written inside the checkout is an untracked, non-governed path, so the NEXT
    Daily/replay's own repository preflight refuses it as UNSAFE_UNTRACKED_CHECKOUT -- the CLI
    would poison its own next run. Normalizes ``..``/symlinks and compares case-insensitively on
    Windows. Pure check: never creates the file or any parent directory.
    """
    resolved = Path(os.path.abspath(Path(result_path).expanduser())).resolve(strict=False)
    checkout = Path(root).resolve(strict=False)
    candidate, base = os.path.normcase(str(resolved)), os.path.normcase(str(checkout))
    if candidate == base or candidate.startswith(base.rstrip(os.sep) + os.sep):
        raise OwnerDailyError("Result path preflight", "RESULT_PATH_INSIDE_PRODUCER_CHECKOUT:" + str(resolved),
                              "Write the owner result outside the Producer checkout, e.g. "
                              r"C:\Projects\StockLookup\owner-daily-run-logs\<run>.result.json.")
    return resolved


def default_result_path(*, root: Path = ROOT, log_root: Path | None = None, now: datetime | None = None) -> Path:
    """The one Python-owned owner result-path resolver (PRE_DAILY_WORKSPACE_READINESS_CORRECTIVE_V1).

    Every Python entrypoint that starts the production Owner Daily (``stocklookup.py daily``)
    takes its ``--result-path`` from here, so it can never drift from ``validate_result_path``
    again. Defaults to the external workspace-level ``run-logs`` directory the desktop launcher
    (tools/run_owner_daily.ps1) already uses, with the same file name pattern. The returned path
    is validated against ``root`` before it is handed out; nothing is created on disk.
    """
    base = Path(log_root) if log_root is not None else Path(root).resolve().parent / "run-logs"
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    return validate_result_path(base / f"stock_lookup_daily_{stamp}.result.json", root=root)


def relaunch_on_advanced_code(head: str, argv: list[str], telemetry: OwnerDailyProgress) -> int:
    """Exit to the existing supervisor; it starts the successor only after wait().

    The request contains run metadata, never an executable or replacement argv.
    Only a successful exit 75 plus a valid request permits the one handoff.
    """
    sys.stdout.flush()
    sys.stderr.flush()
    if os.environ.get(CODE_HEAD_ENV):
        raise OSError("PRODUCER_CODE_ADVANCED_AFTER_RELAUNCH")
    path = os.environ.get(RELAUNCH_PATH_ENV)
    if not path or not re.fullmatch(r"[0-9a-f]{40}", head):
        raise OSError("PRODUCER_CODE_RELAUNCH_SUPERVISOR_REQUIRED")
    request = {"head": head, "environment": telemetry.child_environment()}
    target = Path(path)
    temporary = target.with_suffix(".tmp")
    try:
        temporary.write_text(json.dumps(request), encoding="utf-8")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    print("STATUS: PRODUCER_CODE_ADVANCED_RELAUNCH")
    print(f"PRODUCER_CODE_HEAD: {head}", flush=True)
    return RELAUNCH_EXIT


def supervised_main(argv: list[str] | None = None) -> int:
    """Direct Python callers share the sequential protocol used by PowerShell.

    The canonical one-click route already has a native supervisor and calls main
    directly. This small fallback imports no publication/analytical dependencies.
    """
    if os.environ.get(RELAUNCH_PATH_ENV):
        return main(argv)
    arguments = list(sys.argv[1:] if argv is None else argv)
    if os.environ.get(CODE_HEAD_ENV):
        # An already running pre-corrective launcher cannot acquire the new
        # supervisor by pulling source. Never admit under its synchronous parent.
        return write_relaunch_failure(arguments, "LEGACY_SYNCHRONOUS_SUPERVISOR")
    import tempfile
    command = [sys.executable, "-u", str(ROOT / "tools/run_owner_daily.py"), *arguments]
    with tempfile.TemporaryDirectory(prefix="owner-daily-relaunch-") as directory:
        request_path = Path(directory) / "request.json"
        environment = {**os.environ, RELAUNCH_PATH_ENV: str(request_path)}
        for attempt in range(2):
            try:
                code = subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode
                if code != RELAUNCH_EXIT:
                    return code
                if attempt:
                    raise ValueError("SECOND_RELAUNCH_REQUEST")
                if request_path.stat().st_size > 16384:
                    raise ValueError("INVALID_RELAUNCH_REQUEST")
                request = json.loads(request_path.read_text(encoding="utf-8"))
                updates = validate_relaunch_request(request)
                environment.update(updates)
                request_path.unlink()
            except (OSError, ValueError, KeyError, TypeError) as exc:
                return write_relaunch_failure(arguments, type(exc).__name__)
    return 1


def validate_relaunch_request(request: dict) -> dict[str, str]:
    keys = {RUN_ID_ENV, RUN_STARTED_AT_ENV, RUN_STARTED_MONOTONIC_ENV, PROGRESS_PATH_ENV}
    if (set(request) != {"head", "environment"}
            or not isinstance(request["head"], str)
            or not re.fullmatch(r"[0-9a-f]{40}", request["head"])
            or not isinstance(request["environment"], dict)
            or not set(request["environment"]).issubset(keys)
            or not {RUN_ID_ENV, RUN_STARTED_AT_ENV, RUN_STARTED_MONOTONIC_ENV}.issubset(request["environment"])
            or any(not isinstance(v, str) for v in request["environment"].values())):
        raise ValueError("INVALID_RELAUNCH_REQUEST")
    return {**request["environment"], CODE_HEAD_ENV: request["head"]}


def write_relaunch_failure(argv: list[str], detail: str) -> int:
    """External operational failure only; an incomplete journal remains resumable."""
    result = {"status": "FAILED", "failed_step": "Repository preflight",
              "reason": "PRODUCER_CODE_RELAUNCH_FAILED:" + detail,
              "hint": "Nothing analytical ran; start the existing Daily launcher again.",
              "resume_completed_session": False}
    registry_journal = journal.read_journal(ROOT) or {}
    result["financial_registry_inputs"] = registry_journal.get("financial_registry_inputs")
    result["financial_registry_child_attestations"] = (
        (registry_journal.get("failure") or {}).get("detail") or registry_journal.get("attestation") or {}
    ).get("financial_registry_child_attestations", {"pids": [], "status": "REGISTRY_NOT_LOADED_BY_CHILD"})
    try:
        target = validate_result_path(Path(argv[argv.index("--result-path") + 1]), root=ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print("OWNER_DAILY_RESULT=" + str(target), flush=True)
    except (OSError, ValueError, IndexError, OwnerDailyError):
        print(result["reason"], file=sys.stderr, flush=True)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--handoff-repo", type=Path, default=DEFAULT_HANDOFF_REPO)
    parser.add_argument("--dashboard-web-dir", type=Path, default=DEFAULT_WEB_DIR,
                        help="Dashboard checkout to publish the exact resolved Daily session into.")
    parser.add_argument("--no-publish-dashboard", action="store_true",
                        help="Skip the Dashboard publication step entirely (diagnostic/offline use only).")
    parser.add_argument("--no-complete-publication", action="store_true",
                        help="Skip Dashboard CI/Deploy Pages/public-byte-identity verification after push "
                             "(faster, but only proves the source push, not PUBLISHED).")
    parser.add_argument("--full-publish", action="store_true",
                        help="Owner-requested FULL PUBLISH: also publish the Dashboard, build the Personal "
                             "Action Center and open the Owner view. Default is CORE + PRIVATE AI.")
    parser.add_argument("--replay-completed-session", default=None, help="Validate/publish an already completed session without acquisition.")
    parser.add_argument("--result-path", type=Path, required=True)
    parser.add_argument("--progress-path", type=Path, default=None,
                        help="External operational JSONL sidecar; failures are non-fatal telemetry degradation.")
    args = parser.parse_args(argv)
    try:
        validate_result_path(args.result_path, root=ROOT)
    except OwnerDailyError as exc:
        # No result file is written: the only requested location is the one being refused.
        print(f"OWNER_DAILY_RESULT_PATH_REJECTED={exc.reason}", file=sys.stderr)
        print(f"HINT: {exc.hint}", file=sys.stderr)
        return 1
    safe_sidecar = safe_progress_path(args.progress_path, root=ROOT)
    workflow_mode = WORKFLOW_FULL_PUBLISH if args.full_publish else WORKFLOW_CORE_AI
    relaunched = bool(os.environ.get(CODE_HEAD_ENV))
    if relaunched:
        # Same run as the process that relaunched this one: same run origin, and the owner view
        # it already presented is reused rather than presented twice.
        origin = os.environ.get(RUN_STARTED_MONOTONIC_ENV)
        try:
            origin_monotonic = float(origin) if origin is not None else None
        except ValueError:
            origin_monotonic = None
        telemetry = OwnerDailyProgress(safe_sidecar, session=args.replay_completed_session,
                                       run_id=os.environ.get(RUN_ID_ENV) or None,
                                       run_started_monotonic=origin_monotonic,
                                       run_started_at=os.environ.get(RUN_STARTED_AT_ENV) or None)
        telemetry.set_workflow(workflow_mode)
        telemetry.phase_estimates = dict(recent_phase_estimates(args.result_path.parent))
    else:
        telemetry = OwnerDailyProgress(safe_sidecar, session=args.replay_completed_session)
        telemetry.set_workflow(workflow_mode)
        telemetry.start_view(recent_phase_estimates(args.result_path.parent))
    if args.progress_path is not None and safe_sidecar is None:
        telemetry.report_degraded("UNSAFE_PROGRESS_PATH")
    result: dict[str, Any]
    code = 0
    reraise: BaseException | None = None
    failure_registry_inputs = None
    failure_registry_child_attestations = {"pids": [], "status": "REGISTRY_NOT_LOADED_BY_CHILD"}
    try:
        result = run_workflow(runtime_root=args.runtime_root, handoff_repo=args.handoff_repo,
                              dashboard_web_dir=args.dashboard_web_dir,
                              publish_dashboard=not args.no_publish_dashboard,
                              dashboard_complete_publication=not args.no_complete_publication,
                              replay_completed_session=args.replay_completed_session,
                              telemetry=telemetry, workflow_mode=workflow_mode)
        if result["status"] in ("PARTIAL", "BLOCKED"):
            code = 3
            result["resume_completed_session"] = bool(_auto_resumable_session(
                ROOT, args.runtime_root, intended_session=result.get("session") or telemetry.session))
    except ProducerCodeAdvanced as advanced:
        failure_registry_inputs = getattr(advanced, "financial_registry_inputs", None)
        failure_registry_child_attestations = getattr(advanced, "financial_registry_child_attestations", failure_registry_child_attestations)
        # The relaunched process owns the rest of this run, including the result file.
        try:
            return relaunch_on_advanced_code(advanced.head, list(sys.argv[1:] if argv is None else argv), telemetry)
        except OSError as exc:
            code = 1
            result = {"status": "FAILED", "failed_step": "Repository preflight",
                      "reason": f"PRODUCER_CODE_RELAUNCH_FAILED:{type(exc).__name__}",
                      "hint": "The Producer checkout was updated but Daily could not restart on it. "
                              "Nothing analytical ran; start Daily again."}
            telemetry.emit(phase_index=1, status="FAILED", reason=result["reason"])
            result["resume_completed_session"] = bool(_auto_resumable_session(ROOT, args.runtime_root, intended_session=telemetry.session))
    except OwnerDailyError as exc:
        failure_registry_inputs = exc.financial_registry_inputs
        failure_registry_child_attestations = getattr(exc, "financial_registry_child_attestations", failure_registry_child_attestations)
        code = 1
        result = {"status": "FAILED", "failed_step": exc.step, "reason": exc.reason, "hint": exc.hint}
        if getattr(exc, "local_readiness", None) is not None:
            result["local_readiness"] = exc.local_readiness
            result["private_owner_surface"] = getattr(exc, "private_owner_surface", None)
        if exc.capacity_diagnostics is not None:
            result["capacity_diagnostics"] = exc.capacity_diagnostics
        phase = next((i for i, name in PHASES.items() if name == exc.step), 1)
        telemetry.emit(phase_index=phase, status="FAILED", reason=exc.reason)
        result["resume_completed_session"] = (False if exc.step == "Financial registry preflight" else
            bool(_auto_resumable_session(ROOT, args.runtime_root, intended_session=telemetry.session)))
    except KeyboardInterrupt as exc:
        failure_registry_inputs = getattr(exc, "financial_registry_inputs", None)
        failure_registry_child_attestations = getattr(exc, "financial_registry_child_attestations", failure_registry_child_attestations)
        # The owner (or the console itself) cut the run short. Record what we can before the
        # interrupt propagates, so this is never a bare log with no matching result.json.
        code = 130
        result = {"status": "INTERRUPTED", "failed_step": "UNKNOWN", "reason": "KEYBOARD_INTERRUPT",
                  "hint": "The run was stopped (Ctrl+C or console close) before reaching a known gate. "
                          "Read the log for the last completed step, then rerun; already-completed "
                          "work upstream of the interrupted step is reused, not redone."}
        telemetry.emit(phase_index=telemetry.active_phase, status="FAILED", reason=result["reason"])
        result["resume_completed_session"] = bool(_auto_resumable_session(ROOT, args.runtime_root, intended_session=telemetry.session))
        reraise = exc
    except Exception as exc:  # noqa: BLE001 -- last resort so a bug here still leaves a result.
        failure_registry_inputs = getattr(exc, "financial_registry_inputs", None)
        failure_registry_child_attestations = getattr(exc, "financial_registry_child_attestations", failure_registry_child_attestations)
        # Keep the traceback visible in the tee'd log exactly as an uncaught exception normally
        # would, but no longer let it also swallow the result file the owner depends on.
        traceback.print_exc()
        code = 2
        result = {"status": "INTERRUPTED", "failed_step": "UNKNOWN",
                  "reason": f"UNCAUGHT_EXCEPTION:{type(exc).__name__}:{exc}",
                  "hint": "An unexpected error interrupted Daily outside any known gate. Read the "
                          "log for the traceback; already-completed work upstream of the "
                          "interrupted step is reused, not redone, on rerun."}
        if getattr(exc, "local_readiness", None) is not None:
            result["local_readiness"] = exc.local_readiness
            result["private_owner_surface"] = getattr(exc, "private_owner_surface", None)
        telemetry.emit(phase_index=telemetry.active_phase, status="FAILED", reason=result["reason"])
        result["resume_completed_session"] = bool(_auto_resumable_session(ROOT, args.runtime_root, intended_session=telemetry.session))
    # This owner result is external operational metadata.  It is deliberately never supplied to
    # analytical builders or any content identity, and a broken telemetry sidecar never prevents it.
    result["telemetry"] = telemetry.summary()
    result.setdefault("financial_registry_inputs", failure_registry_inputs)
    result.setdefault("financial_registry_child_attestations", failure_registry_child_attestations)
    result.setdefault("workflow_mode", workflow_mode)
    args.result_path.parent.mkdir(parents=True, exist_ok=True)
    args.result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("OWNER_DAILY_RESULT=" + str(args.result_path))
    if reraise is not None:
        raise reraise
    return code


if __name__ == "__main__":
    raise SystemExit(supervised_main())
