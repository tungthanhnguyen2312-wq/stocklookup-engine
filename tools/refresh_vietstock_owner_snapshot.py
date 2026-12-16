"""Owner-operated V-OWNER snapshot refresh, validation, activation, and rollback."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.acquisition.feedback_publication_lock import publication_lock
from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
from tools.capture_writer_lease import writer_lease


def resolve_retained_root(explicit: Path | None, repo_root: Path = ROOT) -> Path:
    """Resolve the target retained-evidence root safely; fail closed in dev worktrees."""
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    env_root = os.environ.get("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT", "").strip()
    if env_root:
        return Path(env_root).expanduser().resolve()
    if os.environ.get("STOCK_LOOKUP_WORKSPACE_PROFILE", "").strip():
        from stocklookup_core.evidence.runtime_paths import workspace_profile
        profile = workspace_profile()
        if profile and profile.get("paths", {}).get("retained"):
            return Path(profile["paths"]["retained"]).resolve()
    active_binding = Path.home() / ".stocklookup" / "active_workspace.json"
    if active_binding.is_file():
        try:
            binding = json.loads(active_binding.read_text(encoding="utf-8"))
            profile_path = Path(str(binding.get("profile_path") or ""))
            if binding.get("schema") == "stocklookup_active_workspace/v1" and profile_path.is_file():
                profile = json.loads(profile_path.read_text(encoding="utf-8"))
                roles = profile.get("roles") or {}
                producer = roles.get("producer")
                retained = roles.get("retained")
                if producer and retained and Path(producer).resolve() == Path(repo_root).resolve():
                    return Path(retained).resolve()
        except (OSError, ValueError, TypeError):
            pass
    sibling = (Path(repo_root).resolve().parent / "retained-evidence").resolve()
    if Path(repo_root).resolve().name == "stock-core-private" and sibling.is_dir():
        return sibling
    raise ValueError("RETAINED_EVIDENCE_ROOT_REQUIRED")


def _acquire_refresh_locks(stack: ExitStack, retained_root: Path, repo_root: Path = ROOT) -> None:
    lock_target = owner_store.store_root(retained_root, owner_store.load_policy(repo_root)) / ".vowner-refresh.lock"
    stack.enter_context(publication_lock(lock_target, blocking=False))
    resolved_retained = retained_root.resolve()
    sibling_retained = (Path(repo_root).resolve().parent / "retained-evidence").resolve()
    sibling_repo = (resolved_retained.parent / "stock-core-private").resolve()
    if resolved_retained == sibling_retained:
        stack.enter_context(writer_lease(Path(repo_root).resolve()))
    elif resolved_retained.name == "retained-evidence" and sibling_repo.is_dir():
        stack.enter_context(writer_lease(sibling_repo))


def run_cli(argv: list[str] | None = None, *, repo_root: Path = ROOT) -> dict:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="*", type=Path, help="Vietstock XLSX files or landing directory")
    parser.add_argument("--retained-root", type=Path, default=None, help="Target retained-evidence root")
    parser.add_argument("--status", action="store_true", help="Inspect current active V-OWNER snapshot status")
    parser.add_argument("--dry-run", action="store_true", help="Import and validate inputs without retaining or activating")
    parser.add_argument("--rollback", action="store_true", help="Atomically roll back ACTIVE_SNAPSHOT.json to previous_snapshot")
    parser.add_argument("--activate", metavar="ROWS_SHA256", default=None, help="Activate an already-retained snapshot by rows_sha256")
    parser.add_argument("--require-manifest", action="store_true", help="Require a verified MANIFEST.jsonl in the input directory")
    parser.add_argument(
        "--replace-all",
        action="store_true",
        help="Explicitly allow full replacement even when active tickers would be dropped",
    )
    args = parser.parse_args(argv)

    modes = int(bool(args.status)) + int(bool(args.rollback)) + int(bool(args.activate)) + int(bool(args.inputs))
    if modes != 1:
        raise ValueError("SPECIFY_EXACTLY_ONE_OF_INPUTS_STATUS_ROLLBACK_OR_ACTIVATE")
    if args.dry_run and not args.inputs:
        raise ValueError("DRY_RUN_REQUIRES_XLSX_INPUTS")
    if args.replace_all and not (args.inputs or args.activate):
        raise ValueError("REPLACE_ALL_REQUIRES_INPUTS_OR_ACTIVATE")

    retained_root = resolve_retained_root(args.retained_root, repo_root=repo_root)

    if args.status:
        return owner_store.inspect_active_snapshot(retained_root, repo_root=repo_root)

    if args.dry_run:
        return owner_store.refresh_from_exports(
            args.inputs,
            retained_root,
            repo_root=repo_root,
            require_manifest=args.require_manifest,
            dry_run=True,
            allow_coverage_drop=args.replace_all,
        )

    with ExitStack() as stack:
        _acquire_refresh_locks(stack, retained_root, repo_root=repo_root)
        if args.rollback:
            return owner_store.rollback_snapshot(retained_root, repo_root=repo_root)
        if args.activate:
            return owner_store.activate_snapshot(
                retained_root,
                args.activate,
                repo_root=repo_root,
                allow_coverage_drop=args.replace_all,
            )
        return owner_store.refresh_from_exports(
            args.inputs,
            retained_root,
            repo_root=repo_root,
            require_manifest=args.require_manifest,
            dry_run=False,
            allow_coverage_drop=args.replace_all,
        )


def main(argv: list[str] | None = None) -> int:
    try:
        result = run_cli(argv)
    except (BlockingIOError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result.get("status") != "INVALID" else 1


if __name__ == "__main__":
    raise SystemExit(main())
