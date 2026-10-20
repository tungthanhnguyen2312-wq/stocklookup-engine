"""Advisory Git growth budget: tree metadata only, no artifact reads or writes.

Reports new endpoint blobs, not compressed pack growth or intermediate commits.
Never blocks Daily/CI; a missing base or oversized inventory is an explicit warning.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess

MAX_ENTRIES = 10000
FILE_BUDGET = 50 * 1024 * 1024
GROWTH_BUDGET = 200 * 1024 * 1024
EVIDENCE_BUDGET = 1024 * 1024


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.PIPE, timeout=30)


def tree(repo: Path, ref: str) -> dict[str, tuple[str, int]]:
    # Resolve before passing the revision to ls-tree; refs are never shell code.
    sha = _git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    entries = _git(repo, "ls-tree", "-rlz", sha).split(b"\0")
    if len(entries) > MAX_ENTRIES + 1:
        raise ValueError("ARTIFACT_INVENTORY_LIMIT_EXCEEDED")
    result = {}
    for entry in entries:
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        _, kind, oid, size = meta.split()
        if kind == b"blob":
            result[path.decode("utf-8", errors="replace")] = (oid.decode(), int(size))
    return result


def assess(before: dict, after: dict) -> dict:
    known = {oid for oid, _ in before.values()}
    new = {}
    warnings = []
    changed = []
    for path, (oid, size) in after.items():
        if before.get(path) == (oid, size):
            continue
        changed.append((size, path))
        if oid not in known:
            new[oid] = size
        if size > FILE_BUDGET:
            warnings.append({"reason": "LARGE_TRACKED_ARTIFACT", "path": path, "bytes": size})
        if path.startswith(("docs/", "operations-review/")) and size > EVIDENCE_BUDGET:
            warnings.append({"reason": "REVIEW_GENERATED_EVIDENCE_RETENTION", "path": path, "bytes": size})
    growth = sum(new.values())
    if growth > GROWTH_BUDGET:
        warnings.append({"reason": "NEW_ENDPOINT_BLOB_BUDGET_EXCEEDED", "bytes": growth})
    return {"status": "WARN" if warnings else "PASS", "mode": "ADVISORY_ONLY",
            "new_endpoint_blob_bytes": growth,
            "net_tree_growth_bytes": sum(v[1] for v in after.values()) - sum(v[1] for v in before.values()),
            "changed_paths": len(changed), "largest_changed": sorted(changed, reverse=True)[:10],
            "warnings": warnings,
            "measurement_scope": "Endpoint unique blobs; not packed bytes or intermediate history"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--base-ref", default=os.environ.get("BUDGET_BASE") or "HEAD^")
    args = parser.parse_args()
    base = args.base_ref
    if not base.strip("0"):
        base = "HEAD^"
    try:
        report = assess(tree(args.repo, base), tree(args.repo, "HEAD"))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report = {"status": "WARN", "mode": "ADVISORY_ONLY", "reason": type(exc).__name__,
                  "measurement_available": False}
    print(json.dumps(report, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
