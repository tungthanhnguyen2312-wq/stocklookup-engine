"""Read-only Owner Daily host observation; no acquisition, state writes or process control."""
from __future__ import annotations

import argparse
import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
GIB = 1024 ** 3
CONTRACT_VERSION = "owner_daily_host_preflight/v1"
MODEL_MAIN = "2c6c79224ae2a3a57b50dae7b96666bd2ec09715"
QUALIFIED_IID_BYTES = 2394768092
MEASURED_MAX_PRIVATE_BYTES = 7464976384
MEASURED_MAX_RSS_BYTES = 7217766400
OWNER_ALLOWANCE_BYTES = GIB // 4
PHYSICAL_RESERVE_BYTES = GIB
# Physical READY is the measured qualified-stage private peak (graphs held live), not the
# 8-GiB Job commit ceiling: the ceiling is a kernel limit, and stacking its unmeasured slack
# on the reserve double-counted. The 7/8-GiB Job ceilings and the 1-GiB runtime physical
# floor still bound and stop the workload if it ever exceeds this measured envelope.
QUALIFIED_PHYSICAL_BYTES = MEASURED_MAX_PRIVATE_BYTES + OWNER_ALLOWANCE_BYTES + PHYSICAL_RESERVE_BYTES
SUPERSEDED_CEILING_PHYSICAL_BYTES = int(9.25 * GIB)
QUALIFIED_COMMIT_BYTES = 8 * GIB + GIB // 4 + 2 * GIB
# The offline five-stage measurement binds QUALIFIED_IID_BYTES exactly. The IID grows
# about 1 MB per session, so that exact bound alone refuses the next Daily. A live,
# guarded Canonical Daily that itself built a larger IID is a whole-Daily measurement at
# that scale. Receipt entries for such runs extend the bound by the measured RSS margin
# divided by the same 5.05 IID multiplier, never beyond +1 % of the offline artifact.
# Further growth needs a new offline qualification. Thresholds and Job ceilings stay unchanged.
IID_PEAK_MULTIPLIER = 5.05
LIVE_REQUALIFICATION_MAX_IID_BYTES = QUALIFIED_IID_BYTES + QUALIFIED_IID_BYTES // 100
LIVE_REQUALIFICATION_STATUS = "CANONICAL_DAILY_BUILT_IID_UNDER_GUARD"
# Separate conservative envelope for the retained November-30 scale. This does
# not extend the measured-peak qualification or extrapolate to a future IID.
TREE_QUALIFIED_IID_BYTES = 2468596284
TREE_QUALIFIED_PHYSICAL_BYTES = 8 * GIB + OWNER_ALLOWANCE_BYTES + PHYSICAL_RESERVE_BYTES
TREE_QUALIFICATION_STATUS = "RETAINED_GUARDED_DAILY_TREE_CEILING_20261130"
RECOVERY_TREE_CEILING_BYTES = 7 * GIB
RECOVERY_TREE_PHYSICAL_BYTES = RECOVERY_TREE_CEILING_BYTES + OWNER_ALLOWANCE_BYTES + PHYSICAL_RESERVE_BYTES
RECOVERY_TREE_STATUS = "BOUNDED_RESTAGE_CORRECTIVE_UNDER_SEVEN_GIB_TREE_20261201"
P0_RECOVERY_TREE_QUALIFIED_IID_BYTES = 2475560867
P0_RECOVERY_TREE_STATUS = "BOUNDED_RESTAGE_AND_STREAMING_HANDOFF_UNDER_SEVEN_GIB_TREE_20261204"
GUIDANCE = ["Re-run host preflight; launch Daily alone only when READY."]


def live_requalified_iid_bytes(entries: object) -> int:
    """Largest IID bound the receipt's live-Daily entries support; the offline bound otherwise."""
    bound = QUALIFIED_IID_BYTES
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict) or entry.get("status") != LIVE_REQUALIFICATION_STATUS:
            continue
        iid, peak = entry.get("iid_bytes"), entry.get("peak_observed_single_process_rss_bytes")
        if (not isinstance(iid, int) or isinstance(iid, bool) or not isinstance(peak, int) or isinstance(peak, bool)
                or iid <= 0 or peak <= 0 or peak > MEASURED_MAX_RSS_BYTES
                or not isinstance(entry.get("iid_raw_sha256"), str) or len(entry["iid_raw_sha256"]) != 64):
            continue
        supported = iid + int((MEASURED_MAX_RSS_BYTES - peak) / IID_PEAK_MULTIPLIER)
        bound = max(bound, min(supported, LIVE_REQUALIFICATION_MAX_IID_BYTES))
    return bound


# Exact offline entry point and its private research modules. The release test
# checks the Daily import/launch closure and verifies this scope transition.
OFFLINE_CONDITIONAL_RESEARCH_SOURCES = frozenset({
    "stocklookup_core/evidence/investment_evidence_assembly.py",
    "stocklookup_core/research/conditional_investment_case.py",
    "stocklookup_core/valuation/conditional_research_valuation.py",
    "tools/build_conditional_research_cases.py",
})


def capacity_source_paths(root: Path) -> list[str]:
    """Tracked executable/config surface, not retained data, tests or documentation."""
    tracked = _git(root, "ls-files", "--", "*.py", "*.ps1", "*.cmd", "*.bat", "*.json", "*requirements*.txt", "constraints.txt",
        ":(exclude)config/dual_reader_admissions/**")
    if tracked is None:
        return []
    return sorted(p for p in tracked.splitlines() if not p.startswith(
        ("tests/", "docs/", ".github/", "config/dual_reader_admissions/")) and p not in OFFLINE_CONDITIONAL_RESEARCH_SOURCES and p not in {
            "config/owner_daily_capacity_qualification.json",
            "config/daily_research_session_input_registry.json"})


def capacity_qualification(root: Path) -> dict:
    """Fail back to the legacy model unless the qualified source surface is exact.

    This is a finite retained experiment receipt, not an authority or freshness claim.
    Every runtime/config source change requires explicit requalification of this receipt.
    """
    try:
        receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_text(encoding="utf-8"))
        paths = capacity_source_paths(root)
        actual = {p: hashlib.sha256((root / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in paths}
        matched = bool(actual) and actual == receipt["source_sha256"]
        iid_max = live_requalified_iid_bytes(receipt.get("live_daily_requalifications")) if matched else None
    except (OSError, ValueError, KeyError, TypeError):
        matched, iid_max = False, None
    tree = receipt.get("daily_resource_recovery_corrective", {}) if matched else {}
    tree_bound = (TREE_QUALIFIED_IID_BYTES if isinstance(tree, dict) and tree.get("qualification_status") == TREE_QUALIFICATION_STATUS
                  and tree.get("iid_bytes") == TREE_QUALIFIED_IID_BYTES else None)
    recovery = receipt.get("daily_immediate_resource_corrective", {}) if matched else {}
    recovered = (isinstance(recovery, dict) and recovery.get("qualification_status") == RECOVERY_TREE_STATUS
                 and recovery.get("iid_bytes") == TREE_QUALIFIED_IID_BYTES)
    p0_recovery = receipt.get("p0_handoff_capacity_recovery_corrective", {}) if matched else {}
    p0_recovered = (isinstance(p0_recovery, dict)
                    and p0_recovery.get("qualification_status") == P0_RECOVERY_TREE_STATUS
                    and p0_recovery.get("iid_bytes") == P0_RECOVERY_TREE_QUALIFIED_IID_BYTES
                    and p0_recovery.get("child_tree_ceiling_bytes") == RECOVERY_TREE_CEILING_BYTES
                    and p0_recovery.get("child_process_ceiling_bytes") == RECOVERY_TREE_CEILING_BYTES)
    return {"source_matches": matched, "profile": "PR195_CURRENT_SCALE_BOUNDED_V1" if matched else None,
            "iid_max_bytes": iid_max,
            "tree_ceiling_iid_max_bytes": P0_RECOVERY_TREE_QUALIFIED_IID_BYTES if p0_recovered else tree_bound,
            "tree_ceiling_profile": (P0_RECOVERY_TREE_STATUS if p0_recovered
                                     else RECOVERY_TREE_STATUS if recovered else None),
            "tree_ceiling_bytes": RECOVERY_TREE_CEILING_BYTES if (p0_recovered or recovered) else 8 * GIB}


def _git(root: Path, *args: str) -> str | None:
    try:
        p = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args],
                           capture_output=True, text=True, encoding="utf-8", timeout=10)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def windows_memory() -> dict:
    """System-wide commit accounting (not the process-limited PageFile fields)."""
    result = dict(total_physical_bytes=None, available_physical_bytes=None,
                  commit_limit_bytes=None, committed_bytes=None, available_commit_bytes=None,
                  memory_source="UNKNOWN")
    if os.name != "nt":
        return result  # V1 bands qualify the Windows owner host only.
    from ctypes import wintypes

    class Performance(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
            "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal", "PhysicalAvailable",
            "SystemCache", "KernelTotal", "KernelPaged", "KernelNonpaged", "PageSize")] + [
            (n, wintypes.DWORD) for n in ("HandleCount", "ProcessCount", "ThreadCount")]
    info = Performance()
    info.cb = ctypes.sizeof(info)
    api = ctypes.WinDLL("psapi", use_last_error=True).GetPerformanceInfo
    api.argtypes = [ctypes.POINTER(Performance), wintypes.DWORD]
    api.restype = wintypes.BOOL
    if api(ctypes.byref(info), info.cb):
        page = info.PageSize
        result.update(total_physical_bytes=info.PhysicalTotal * page,
                      available_physical_bytes=info.PhysicalAvailable * page,
                      commit_limit_bytes=info.CommitLimit * page, committed_bytes=info.CommitTotal * page,
                      available_commit_bytes=max(0, info.CommitLimit - info.CommitTotal) * page,
                      memory_source="GetPerformanceInfo")
    return result


def windows_inventory() -> dict:
    """Local CIM only; raw command lines are private inputs and never emitted in the result."""
    if os.name != "nt":
        return {"processes": None, "pagefiles": None}
    script = """
$ErrorActionPreference = 'Stop'
$processes = @(Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,CommandLine,WorkingSetSize)
try { $pages = @(Get-CimInstance Win32_PageFileUsage | Select-Object AllocatedBaseSize,CurrentUsage,PeakUsage) }
catch { $pages = $null }
@{processes=$processes;pagefiles=$pages} | ConvertTo-Json -Depth 4 -Compress
"""
    try:
        p = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        return json.loads(p.stdout) if p.returncode == 0 else {"processes": None, "pagefiles": None}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"processes": None, "pagefiles": None}


def _encoded_script(command: str) -> str | None:
    """Text of a PowerShell -EncodedCommand argument; None when it cannot be read in full."""
    found = re.findall(r'-encodedcommand\s+"?([A-Za-z0-9+/=]+)"?(?=\s|$)', command, re.I)
    if len(found) != 1 or len(re.findall("-encodedcommand", command, re.I)) != 1:
        return None
    try:
        text = base64.b64decode(found[0], validate=True).decode("utf-16-le")
    except (ValueError, UnicodeDecodeError):
        return None
    return text if text.strip() and "-encodedcommand" not in text.lower() else None


def process_summary(rows: list[dict] | None, root: Path, *, own_pid: int) -> dict:
    if rows is None:
        return {"writer_observation": "UNKNOWN", "active_writers": [], "largest_processes": []}
    by_pid = {int(r["ProcessId"]): r for r in rows}
    ancestors = set()
    pid = own_pid
    while pid in by_pid and pid not in ancestors:
        ancestors.add(pid)
        pid = int(by_pid[pid].get("ParentProcessId") or 0)
    writers, largest = [], []
    unknown_runtime = False
    # Recognize runtime entry scripts even when invoked with relative paths. Repository-bound
    # Python/PowerShell commands otherwise remain possible writers; never publish their arguments.
    entry = re.compile(r"(?:run_owner_daily|run_daily_producer|operate_stocklookup|daily_analysis_pipeline|stocklookup|daily_producer_pipeline|"
                       r"canonical_daily_operation|release_orchestrator|run_prospective_decision|"
                       r"publish_dashboard|run_daily_research_session)[.](?:py|ps1|cmd)\b", re.I)
    for row in rows:
        pid = int(row["ProcessId"])
        name = str(row.get("Name") or "UNKNOWN")
        command = str(row.get("CommandLine") or "")
        executable = name.lower()
        relevant = any(s in executable for s in ("python", "powershell", "pwsh", "node", "git", "chrome", "msedge", "code", "claude", "codex"))
        safe = {"pid": pid, "name": name, "working_set_bytes": int(row.get("WorkingSetSize") or 0)}
        if relevant:
            largest.append(safe)
        if pid in ancestors:
            continue
        interpreter = any(s in executable for s in ("python", "powershell", "pwsh", "cmd.exe", "node"))
        if interpreter and not command:
            unknown_runtime = True
        elif interpreter and "-encodedcommand" in command.lower():
            # Judge what the script says by the same rules as a plain command; unreadable stays unknown.
            script = _encoded_script(command)
            if script is None:
                unknown_runtime = True
            else:
                command += "\n" + script
        repo_bound = ("stock-core-private" in command.lower() or str(root).lower() in command.lower())
        # Standalone read-only check itself is not a runtime writer; do not exempt compound commands.
        readonly = (executable.startswith("python") and " -c " not in command and " -m " not in command
                    and re.search(r'(?:^|[\s"/\\])check_owner_daily_host_preflight\.py(?:["\s]|$)', command, re.I))
        if interpreter and not readonly and (entry.search(command) or repo_bound):
            writers.append({**safe, "role": "DAILY_PRODUCER_OR_REPOSITORY_RUNTIME_WRITER"})
    return {"writer_observation": "UNKNOWN" if unknown_runtime else "OBSERVED", "active_writers": sorted(writers, key=lambda r: r["pid"]),
            "largest_processes": sorted(largest, key=lambda r: (-r["working_set_bytes"], r["pid"]))[:10]}


def retained_sizes(root: Path) -> dict:
    """Stat bounded known artifact families only; never load IID/T0 payloads or recurse the store."""
    families = (
        ("iid", "operations-review/canonical-post-close-v1/????-??-??/enrichment/integrated_investment_decision_product.json"),
        ("iid", "operations-review/integrated-investment-decision-product-v1-????????/integrated_investment_decision_product_artifact.json"),
        ("t0", "operations-review/prospective-decision-retention-v1/????-??-??/*/prospective_decision_snapshot.json"),
    )
    candidates = {"iid": [], "t0": []}
    for kind, pattern in families:
        for path in root.glob(pattern):
            try:
                relative = path.relative_to(root).as_posix()
                match = re.search(r'(20\d{2})-?(\d{2})-?(\d{2})', relative)
                if match and path.is_file():
                    candidates[kind].append(("-".join(match.groups()), path.stat().st_size, relative))
            except OSError:
                continue
    result = {}
    for kind, rows in candidates.items():
        # Largest variant on the latest session is conservative and deterministic.
        session, size, path = max(rows) if rows else (None, None, None)
        result[kind] = {"session": session, "file_bytes": size, "path": path,
                        "basis": "FILE_STAT_ONLY_NOT_AUTHORITY_VALIDATION"}
    return result


def repository_observation(root: Path) -> dict:
    head, main = _git(root, "rev-parse", "HEAD"), _git(root, "rev-parse", "refs/heads/main")
    worktrees = _git(root, "worktree", "list", "--porcelain")
    states = []
    dirty = _git(root, "status", "--porcelain", "--untracked-files=no")
    if worktrees is not None:
        for line in worktrees.splitlines():
            if not line.startswith("worktree "):
                continue
            tree = Path(line[9:])
            marker = tree / ".git"
            git_dir = marker if marker.is_dir() else None
            if git_dir is None:
                try:
                    if marker.stat().st_size <= 4096:
                        pointer = marker.read_text(encoding="utf-8").strip()
                        if pointer.startswith("gitdir: "):
                            git_dir = (tree / pointer[8:]).resolve()
                except (OSError, UnicodeError):
                    pass
            states.append({"worktree": str(tree),
                           "tracked_dirty": bool(dirty) if tree.resolve() == root.resolve() and dirty is not None else None,
                           "index_lock_present": (git_dir / "index.lock").exists() if git_dir and git_dir.is_dir() else None})
    return {"head_sha": head, "main_sha": main, "origin_main_sha": _git(root, "rev-parse", "origin/main"),
            "ref_basis": "LOCAL_REFS_NO_FETCH", "worktrees": states,
            "writer_state_observed": worktrees is not None and all(r["index_lock_present"] is not None for r in states)}


def _research_readiness_reasons(root: Path) -> list[str]:
    from stocklookup_core.evidence.dual_reader_transcription import (
        DualReaderTtmConfigCorruptError, load_dual_reader_ttm_research_config,
    )

    try:
        enabled = load_dual_reader_ttm_research_config(root)["enabled"]
    except DualReaderTtmConfigCorruptError:
        return []  # The valuation materializer reports the configuration integrity failure.
    if enabled:
        try:
            from pypdf import PdfReader  # noqa: F401 - verify the replay import in this interpreter
        except Exception:  # The optional research overlay owns its fail-closed admission.
            return ["VALUATION_B_PDF_PARSER_UNAVAILABLE"]
    return []


def observe(root: Path, retained_root: Path | None = None) -> dict:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    inventory = windows_inventory()
    try:
        disk = shutil.disk_usage("C:\\").free if os.name == "nt" else None
    except OSError:
        disk = None
    storage = None
    if os.environ.get("STOCK_LOOKUP_WORKSPACE_PROFILE"):
        try:
            from stocklookup_core.evidence.runtime_paths import workspace_profile
            from stocklookup_core.evidence.retained_evidence_catalog import capacity_admission
            profile = workspace_profile()
            storage = {"classification": "READY", "capacity": capacity_admission(
                profile["capacity"], staging_bytes=profile["staging_bytes"], writer_bytes=profile["writer_bytes"])}
        except (OSError, ValueError, KeyError, TypeError) as exc:
            storage = {"classification": "BLOCKED", "reason": str(exc)}
    return {**windows_memory(), "c_free_bytes": disk, "disk_path": "C:\\", "storage": storage,
            "non_blocking_reasons": _research_readiness_reasons(root),
            "capacity_qualification": capacity_qualification(root) if os.name == "nt" else {},
            "pagefiles": inventory.get("pagefiles"), "pagefile_unit": "CIM_MEGABYTES",
            **process_summary(inventory.get("processes"), root, own_pid=os.getpid()),
            "repository": repository_observation(root),
            "retained": retained_sizes(retained_root or root)}


def evaluate(observation: dict) -> dict:
    """Pure deterministic classification. V1 operator bands, never a numerical score."""
    iid = observation.get("retained", {}).get("iid", {})
    size = iid.get("file_bytes")
    peak = int(size * 5.05) if isinstance(size, int) and size > 0 else None
    factor = max(1.0, peak / (7 * GIB)) if peak is not None else 1.0
    qualification = observation.get("capacity_qualification", {})
    iid_max = qualification.get("iid_max_bytes")
    # An absent bound means the offline artifact; a forged bound never exceeds the +1 % cap.
    iid_max = (min(iid_max, LIVE_REQUALIFICATION_MAX_IID_BYTES)
               if isinstance(iid_max, int) and not isinstance(iid_max, bool) and iid_max > 0 else QUALIFIED_IID_BYTES)
    qualified = (qualification.get("source_matches") is True
                 and qualification.get("profile") == "PR195_CURRENT_SCALE_BOUNDED_V1"
                 and isinstance(size, int) and 0 < size <= iid_max)
    p0_tree_qualified = (not qualified and qualification.get("source_matches") is True
                         and qualification.get("profile") == "PR195_CURRENT_SCALE_BOUNDED_V1"
                         and type(qualification.get("tree_ceiling_iid_max_bytes")) is int
                         and qualification["tree_ceiling_iid_max_bytes"] == P0_RECOVERY_TREE_QUALIFIED_IID_BYTES
                         and qualification.get("tree_ceiling_profile") == P0_RECOVERY_TREE_STATUS
                         and type(qualification.get("tree_ceiling_bytes")) is int
                         and qualification["tree_ceiling_bytes"] == RECOVERY_TREE_CEILING_BYTES
                         and type(size) is int
                         and LIVE_REQUALIFICATION_MAX_IID_BYTES < size <= P0_RECOVERY_TREE_QUALIFIED_IID_BYTES)
    legacy_tree_qualified = (not qualified and not p0_tree_qualified and qualification.get("source_matches") is True
                             and qualification.get("profile") == "PR195_CURRENT_SCALE_BOUNDED_V1"
                             and type(qualification.get("tree_ceiling_iid_max_bytes")) is int
                             and qualification["tree_ceiling_iid_max_bytes"] == TREE_QUALIFIED_IID_BYTES
                             and type(size) is int and LIVE_REQUALIFICATION_MAX_IID_BYTES < size <= TREE_QUALIFIED_IID_BYTES)
    tree_qualified = p0_tree_qualified or legacy_tree_qualified
    legacy_physical = int(6 * GIB * factor)
    recovered_tree = p0_tree_qualified or (
        legacy_tree_qualified and qualification.get("tree_ceiling_profile") == RECOVERY_TREE_STATUS
        and type(qualification.get("tree_ceiling_bytes")) is int
        and qualification["tree_ceiling_bytes"] == RECOVERY_TREE_CEILING_BYTES)
    tree_ceiling = RECOVERY_TREE_CEILING_BYTES if recovered_tree else 8 * GIB
    legacy_commit_green = 12.0 * GIB * factor
    legacy_commit_floor = 9.2 * GIB * factor
    if qualified or tree_qualified:
        tree_physical = RECOVERY_TREE_PHYSICAL_BYTES if recovered_tree else TREE_QUALIFIED_PHYSICAL_BYTES
        physical_green = min(legacy_physical, tree_physical if tree_qualified else QUALIFIED_PHYSICAL_BYTES)
        commit_green = min(legacy_commit_green, QUALIFIED_COMMIT_BYTES)
        commit_floor = min(legacy_commit_floor, commit_green * 9.2 / 12.0)
    else:
        physical_green = legacy_physical
        commit_green = legacy_commit_green
        commit_floor = legacy_commit_floor
    bounded_physical = physical_green < legacy_physical
    dimensions = {}
    if observation.get("storage") is not None:
        dimensions["storage"] = observation["storage"]
    reasons = list(observation.get("non_blocking_reasons", []))

    def dimension(name, value, green, floor, prefix):
        green, floor = int(green), int(floor)
        state = "BLOCKED" if value is None or value < floor else "READY" if value >= green else "AMBER"
        reason = prefix + ("_BLOCKED" if state == "BLOCKED" else "_OK" if state == "READY" else "_LOW")
        dimensions[name] = {"classification": state, "observed_bytes": value,
                            "green_min_bytes": int(green), "blocked_below_bytes": int(floor), "reason": reason}
        reasons.append(reason)

    dimension("commit", observation.get("available_commit_bytes"), commit_green, commit_floor, "COMMIT_HEADROOM")
    dimensions["commit"]["legacy_green_min_bytes"] = int(legacy_commit_green)
    dimension("physical", observation.get("available_physical_bytes"), physical_green, 2.5 * GIB * factor, "PHYSICAL_HEADROOM")
    dimensions["physical"]["legacy_green_min_bytes"] = legacy_physical
    dimensions["physical"]["capacity_basis"] = ("QUALIFIED_GUARDED_TREE_CEILING" if tree_qualified
                                               else "QUALIFIED_BOUNDED_PIPELINE" if bounded_physical else "LEGACY_IID_MODEL")
    dimension("disk", observation.get("c_free_bytes"), 25 * GIB, 17 * GIB, "DISK_HEADROOM")
    dimensions["physical"]["recommended_amber_min_bytes"] = int(3.5 * GIB * factor)
    repo = observation.get("repository", {})
    writers = observation.get("active_writers", [])
    locks = any(w.get("index_lock_present") for w in repo.get("worktrees", []))
    writer_known = observation.get("writer_observation") == "OBSERVED" and repo.get("writer_state_observed") is True
    writer_reason = "CONCURRENT_WRITER_PRESENT" if writers or locks else "WRITER_STATE_UNKNOWN" if not writer_known else "NO_CONCURRENT_WRITER_OBSERVED"
    dimensions["writers"] = {"classification": "READY" if writer_known and not writers and not locks else "BLOCKED", "reason": writer_reason}
    reasons.append(writer_reason)
    pages = observation.get("pagefiles")
    dimensions["pagefile"] = {"classification": "AMBER" if pages is None else "READY",
                              "reason": "PAGEFILE_STATE_UNKNOWN" if pages is None else "PAGEFILE_STATE_OBSERVED"}
    reasons.append(dimensions["pagefile"]["reason"])
    dimensions["scale_model"] = {"classification": "READY" if peak else "AMBER",
                                 "reason": "SCALE_MODEL_AVAILABLE" if peak else "SCALE_MODEL_UNAVAILABLE"}
    reasons.append(dimensions["scale_model"]["reason"])
    provenance_ready = bool(repo.get("head_sha") and repo.get("main_sha") and repo.get("head_sha") == repo.get("main_sha"))
    dimensions["provenance"] = {"classification": "READY" if provenance_ready else "AMBER",
                                "reason": "CURRENT_MAIN_IDENTIFIED" if provenance_ready else "CURRENT_MAIN_PROVENANCE_UNQUALIFIED"}
    reasons.append(dimensions["provenance"]["reason"])
    states = [r["classification"] for r in dimensions.values()]
    classification = "BLOCKED" if "BLOCKED" in states else "AMBER" if "AMBER" in states else "READY"
    if classification == "READY":
        reasons.append("HOST_PREFLIGHT_READY")
    return {"contract_version": CONTRACT_VERSION, "classification": classification,
            "runtime_capacity_guard_required": bounded_physical or tree_qualified,
            "capacity_admission": {"qualified_current_scale": qualified or tree_qualified,
                "basis": ("GUARDED_TREE_COMMIT_CEILING_PLUS_OWNER_AND_PHYSICAL_RESERVE" if tree_qualified
                          else "MEASURED_STAGES_PLUS_MODELED_RESERVES_NOT_LIVE_DAILY"),
                "qualified_iid_max_bytes": (P0_RECOVERY_TREE_QUALIFIED_IID_BYTES if p0_tree_qualified
                                            else TREE_QUALIFIED_IID_BYTES if tree_qualified else iid_max),
                "tree_ceiling_qualified_iid_max_bytes": (P0_RECOVERY_TREE_QUALIFIED_IID_BYTES if p0_tree_qualified
                                                         else TREE_QUALIFIED_IID_BYTES if tree_qualified else None),
                "offline_qualified_iid_bytes": QUALIFIED_IID_BYTES,
                "live_requalification_max_iid_bytes": LIVE_REQUALIFICATION_MAX_IID_BYTES,
                "observed_iid_bytes": size,
                "qualified_commit_green_bytes": QUALIFIED_COMMIT_BYTES,
                "measured_max_private_bytes": MEASURED_MAX_PRIVATE_BYTES,
                "measured_max_rss_bytes": MEASURED_MAX_RSS_BYTES,
                "october30_max_stage_private_bytes": 5268992000,
                "child_tree_commit_ceiling_bytes": tree_ceiling,
                "child_process_commit_ceiling_bytes": 7 * GIB,
                "owner_allowance_bytes": OWNER_ALLOWANCE_BYTES, "physical_reserve_bytes": PHYSICAL_RESERVE_BYTES,
                "runtime_commit_reserve_bytes": 2 * GIB,
                "physical_green_basis": (("ENFORCED_7GIB_TREE_CEILING_PLUS_OWNER_ALLOWANCE_PLUS_RUNTIME_ENFORCED_RESERVE" if recovered_tree
                                          else "ENFORCED_8GIB_TREE_CEILING_PLUS_OWNER_ALLOWANCE_PLUS_RUNTIME_ENFORCED_RESERVE") if tree_qualified
                                         else "MEASURED_MAX_PRIVATE_PLUS_OWNER_ALLOWANCE_PLUS_RUNTIME_ENFORCED_RESERVE"),
                "superseded_ceiling_physical_green_bytes": SUPERSEDED_CEILING_PHYSICAL_BYTES,
                "runtime_physical_floor_bytes": PHYSICAL_RESERVE_BYTES},
            "authority_effect": "NONE / OWNER_DAILY_HOST_PREFLIGHT_ONLY", "dimensions": dimensions,
            "reasons": reasons, "observations": observation,
            "peak_model": {"peak_basis": "MODELED_FROM_RETAINED_CURRENT_MAIN", "modeled_peak_bytes": peak,
                           "modeled_peak_scope": "IID_SIZE_SCALING_ESTIMATE_NOT_DAILY_HIGH_END",
                           "iid_multiplier": 5.05, "band_scale_factor": factor,
                           "memory_band_scaling_reference_bytes": 7 * GIB,
                           "revised_daily_child_working_band_bytes": [int(6.5 * GIB), 8 * GIB],
                           "working_band_high_end_is_floor_not_ceiling": True,
                           "benchmark_provenance": "OWNER_FINAL_REAL_SCALE_RETAINED_BENCHMARK_2026_10_04",
                           "benchmark_main_sha": "bf881cd4cc9453d351389de87ed2312c4a9e0150",
                           "delivery_resident_bytes_approx": int(1.98 * GIB),
                           "delivery_transient_additional_bytes_approx": int(2.88 * GIB),
                           "provenance": "OWNER_FINAL_REAL_SCALE_RETAINED_BENCHMARK_2026_10_04",
                           "forensics_main_sha": MODEL_MAIN, "observed_main_sha": repo.get("main_sha"),
                           "monday_measured_peak_bytes": None,
                           "historical_peak_bytes": 9853145088, "historical_peak_classification": "STALE"},
            "operator_action_required": classification != "READY",
            "operator_guidance": failure_guidance({"dimensions": dimensions}) if classification != "READY" else ["Launch Daily alone; existing evidence/runtime gates still apply."],
            "limitations": ["Point-in-time observation, not a writer lease or a measured Monday peak.",
                            "T0 file size is optional metadata; capture completeness and T0 availability remain independent."]}


def check(root: Path, retained_root: Path | None = None) -> dict:
    return evaluate(observe(Path(root).resolve(), retained_root))


def failure_guidance(result: dict) -> list[str]:
    """Explain the already observed gate; never take another measurement or override it."""
    lines = []
    for name, dimension in result.get("dimensions", {}).items():
        if dimension.get("classification") == "READY":
            continue
        observed, required = dimension.get("observed_bytes"), dimension.get("green_min_bytes")
        detail = (f"{observed / GIB:.3f} GiB available; READY requires {required / GIB:.3f} GiB"
                  if observed is not None and required is not None else "observation unavailable or not qualified")
        lines.append(f"{name}: {dimension.get('classification')} / {dimension.get('reason', 'UNQUALIFIED')}: {detail}.")
    if any(name in result.get("dimensions", {}) and
           result["dimensions"][name].get("classification") != "READY" for name in ("physical", "commit")):
        lines.append("Insufficient observed memory headroom; compare the host baseline with the retained workload model. "
                     "A larger pagefile does not create physical RAM.")
    return lines + ["Re-run host preflight; launch Daily alone only when READY."]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--retained-root", type=Path, default=None)
    args = parser.parse_args(argv)
    retained = args.retained_root or (Path(os.environ["STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT"])
                                    if os.environ.get("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT") else None)
    result = check(args.root, retained)
    print(json.dumps(result, indent=2, sort_keys=True))
    return {"READY": 0, "AMBER": 2, "BLOCKED": 3}[result["classification"]]


if __name__ == "__main__":
    raise SystemExit(main())
