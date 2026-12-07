"""Post-Daily transparent NTFS compression of sealed prior-session evidence directories.

PHASE0_STORAGE_SURVIVAL_20261205. Retained evidence grew ~17-20 GiB of unique physical
bytes per Daily session (measured 2026-12-01..04). Most of it is JSON that compresses
~2.2x with NTFS LZNT1. LZNT1 is applied in place by ``compact.exe``: file bytes,
size, mtime, file id and NTFS ChangeTime (the ``source_file_fingerprint`` fields used by
T0 seals and feedback receipts) are unchanged (benchmarked 2026-11-10 with zero SHA
mismatches; re-verified on the 2026-11-18 Production session). Readers see identical bytes.
It is reversible (``compact /u``) and never deletes, moves or rewrites evidence.

Only dated session directories strictly older than the newest ``keep_recent`` sessions are
touched; mutable family stores (``_partitions``, ``_settled_store``, caches) are never matched.
Each directory's files are fingerprinted before and after. A change of volume, file id, size or
mtime is a defect. ``compact`` briefly clears READONLY on protected delivery files, which moves
only their ChangeTime; that is counted separately. Source-file fingerprint consumers treat the
fingerprint as a cache key and re-hash on mismatch. Catalog location proofs (`vault_snapshot.fingerprint`)
also pin allocation; `storage_portability.location_identity_matches` accepts an allocation-only change on a
compressed file and still proves content by SHA-256 (PIT_CAPTURE_COMPACTION_LOCATION_FINGERPRINT_20261207). The step is bounded by a wall-clock budget, is idempotent (a directory already
carrying the NTFS compressed attribute is skipped) and is fail-soft: it never changes a Daily
result. It is a no-op on non-Windows hosts.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Iterable

from stocklookup_core.evidence.source_file_fingerprint import source_file_fingerprint

CONTRACT_VERSION = "retained_session_compaction/v1"
FILE_ATTRIBUTE_COMPRESSED = 0x800
FILE_ATTRIBUTE_READONLY = 0x1
_IDENTITY_FIELDS = ("volume", "file_id", "size", "mtime_ns")
_DATED = re.compile(r"^(?:.*-)?(\d{4})-?(\d{2})-?(\d{2})$")


def _session_of(name: str) -> str | None:
    match = _DATED.match(name)
    if not match:
        return None
    year, month, day = match.groups()
    if not ("2000" <= year <= "2099" and "01" <= month <= "12" and "01" <= day <= "31"):
        return None
    return f"{year}-{month}-{day}"


def _is_readonly(path: Path) -> bool:
    try:
        return bool(getattr(os.stat(path), "st_file_attributes", 0) & FILE_ATTRIBUTE_READONLY)
    except OSError:
        return False


def _is_compressed(path: Path) -> bool:
    try:
        return bool(getattr(os.stat(path), "st_file_attributes", 0) & FILE_ATTRIBUTE_COMPRESSED)
    except OSError:
        return False


def discover_session_dirs(evidence_root: Path) -> list[tuple[str, Path]]:
    """Dated session directories under ``evidence_root``; a match is taken as a whole subtree."""
    found: list[tuple[str, Path]] = []
    for dirpath, dirnames, _files in os.walk(evidence_root):
        keep = []
        for name in dirnames:
            session = _session_of(name)
            if session is not None:
                found.append((session, Path(dirpath) / name))
            elif not name.startswith(("_", ".")):
                keep.append(name)
        dirnames[:] = keep
    return sorted(found)


def _files(directory: Path) -> Iterable[Path]:
    for dirpath, _dirs, files in os.walk(directory):
        for name in files:
            yield Path(dirpath) / name


def _allocated(path: Path) -> int | None:
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCompressedFileSizeW.restype = wintypes.DWORD
    kernel.GetCompressedFileSizeW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    high = wintypes.DWORD(0)
    low = kernel.GetCompressedFileSizeW(str(path), ctypes.byref(high))
    return (high.value << 32) + low


def _report(progress: Any, done: int, total: int) -> None:
    """Observability only (DAILY_FINALIZATION_VISIBILITY_20261207); a failing callback never matters."""
    if progress is None:
        return
    try:
        progress(done, total)
    except Exception:  # noqa: BLE001
        pass


def compact_sealed_sessions(
    evidence_root: Path, current_session: str, *, keep_recent: int = 2, budget_seconds: float = 900.0,
    runner: Any = None, progress: Any = None,
) -> dict[str, Any]:
    """Compress dated directories of sessions older than the newest ``keep_recent`` sessions."""
    started = time.monotonic()
    result: dict[str, Any] = {"contract_version": CONTRACT_VERSION, "current_session": current_session,
                              "keep_recent": keep_recent, "status": "COMPLETED", "compacted": [],
                              "skipped_already_compressed": 0, "defects": [], "readonly_change_time_moved": 0, "logical_bytes": 0,
                              "allocated_before": 0, "allocated_after": 0}
    if os.name != "nt" and runner is None:
        return {**result, "status": "NOT_APPLICABLE", "reason_code": "NON_NTFS_HOST"}
    evidence_root = Path(evidence_root)
    try:
        dirs = discover_session_dirs(evidence_root)
    except OSError as exc:
        return {**result, "status": "UNAVAILABLE", "reason_code": "DISCOVERY_FAILED:" + type(exc).__name__}
    sessions = sorted({s for s, _ in dirs if s <= current_session})
    protected = set(sessions[-keep_recent:]) if keep_recent > 0 else set()
    run = runner or (lambda directory: subprocess.run(
        ["compact", "/c", "/s:" + str(directory), "/i", "/q"], capture_output=True, text=True, timeout=1800))
    pending = [(s, d) for s, d in dirs if s <= current_session and s not in protected]
    todo = sum(1 for _s, d in pending if not _is_compressed(d)) if progress is not None else 0
    done = 0
    for session, directory in pending:
        if time.monotonic() - started > budget_seconds:
            result["status"] = "PARTIAL_BUDGET_EXHAUSTED"
            break
        if _is_compressed(directory):
            result["skipped_already_compressed"] += 1
            continue
        _report(progress, done, todo)
        done += 1
        files = list(_files(directory))
        before = {p: source_file_fingerprint(p) for p in files}
        readonly = {p: _is_readonly(p) for p in files}
        alloc_before = sum((_allocated(p) or 0) for p in files)
        try:
            completed = run(directory)
        except Exception as exc:  # noqa: BLE001 -- never break Daily
            result["defects"].append({"dir": str(directory), "reason_code": "COMPACT_FAILED:" + type(exc).__name__})
            continue
        if getattr(completed, "returncode", 0) != 0:
            result["defects"].append({"dir": str(directory), "reason_code": "COMPACT_NONZERO_EXIT",
                                      "detail": (getattr(completed, "stdout", "") or "")[-300:]})
        changed = []
        for p in files:
            after = source_file_fingerprint(p)
            if before[p] is None or after == before[p]:
                continue
            if (after is not None and all(after[k] == before[p][k] for k in _IDENTITY_FIELDS)
                    and readonly.get(p)):
                result["readonly_change_time_moved"] += 1
            else:
                changed.append(str(p))
        if changed:
            result["defects"].append({"dir": str(directory), "reason_code": "FINGERPRINT_CHANGED", "files": changed[:20]})
        alloc_after = sum((_allocated(p) or 0) for p in files)
        logical = sum(before[p]["size"] for p in files if before[p] is not None)
        result["logical_bytes"] += logical
        result["allocated_before"] += alloc_before
        result["allocated_after"] += alloc_after
        result["compacted"].append({"session": session, "dir": str(directory.relative_to(evidence_root)),
                                    "files": len(files), "allocated_before": alloc_before, "allocated_after": alloc_after})
    _report(progress, done, todo)
    if result["defects"] and result["status"] == "COMPLETED":
        result["status"] = "COMPLETED_WITH_DEFECTS"
    result["reclaimed_bytes"] = result["allocated_before"] - result["allocated_after"]
    result["wall_seconds"] = round(time.monotonic() - started, 3)
    result["authority_effect"] = "NONE"
    return result
