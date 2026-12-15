"""Generic peel of standard capacity-receipt successors (Phase 0-D onwards).

A standard successor is the last key of ``config/owner_daily_capacity_qualification.json``
and carries ``predecessor_corrective``, ``predecessor_receipt_sha256_lf``,
``prior_source_sha256_lf`` and ``added_source_paths``. Peeling it restores the exact
predecessor receipt bytes, which the successor's own digest proves. Older tests that bind a
fixed historical corrective peel every later standard successor first, so a new successor
does not need another bespoke peel in each of them.
"""
from __future__ import annotations

import copy
import hashlib
import json

#: Successors that follow the standard schema, oldest first. Append new successors here.
STANDARD_SUCCESSORS = (
    "phase0d_valuation_context_dedup_corrective",
    "phase1a1_lean_daily_corrective",
    "phase1c_financial_parse_cache_corrective",
    "phase1b_private_surface_corrective",
    "compaction_location_fingerprint_corrective",
    "phase2b_engine_observations_corrective",
    "l1_private_local_valuation_corrective",
    "l2_current_share_basis_corrective",
    "l3_vowner_data_refresh_corrective",
    "l4_vowner_fundamental_trends_corrective",
    "l5_vowner_research_screen_corrective",
    "phase1a2_calendar_identity_corrective",
    "l9_price_freshness_corrective",
    "l6_decision_communication_corrective",
    "l7_valuation_basis_integrity_corrective",
    "l8_structure_base_setup_watch_corrective",
    "w2_bounded_release_snapshot_corrective",
    "w2_registered_share_conflict_corrective",
    "w2_l6_degenerate_invalidation_corrective",
    "phase2_b1b2_d1_workbench_corrective",
    "lean_daily_phase2b_corrective",
    "private_dashboard_independence_corrective",
    "root_consolidation_v7_v8_corrective",
    "private_dashboard_research_corrective",
    "research_suite_valuation_integration_corrective",
    "wave_20261215_consolidation_research_corrective",
    "major_consolidation_20261215_corrective",
    "major_consolidation_v11_20261215_corrective",
    "major_consolidation_v12_20261215_corrective",
    "major_consolidation_v13_pit_ca_20261215_corrective",
    "macro_a_historical_name_resolution_corrective",
    "macro_b_domain_package_consolidation_corrective",
)


def standard_added_paths(receipt) -> set:
    """Source paths added by standard successors (absent from every older surface)."""
    return {path for name in STANDARD_SUCCESSORS
            for path in (receipt.get(name) or {}).get("added_source_paths", [])}


def receipt_bytes(receipt) -> bytes:
    return (json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode()


def peel_one(receipt, name):
    prior = copy.deepcopy(receipt)
    corrective = prior.pop(name)
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for path in corrective["added_source_paths"]:
        del prior["source_sha256"][path]
    if positions := corrective.get("removed_source_positions"):
        items = list(prior["source_sha256"].items())
        for path, index in sorted(positions.items(), key=lambda item: item[1]):
            items.insert(index, (path, corrective["removed_source_sha256_lf"][path]))
        prior["source_sha256"] = dict(items)
    if hashlib.sha256(receipt_bytes(prior)).hexdigest() != corrective["predecessor_receipt_sha256_lf"]:
        raise AssertionError(f"CAPACITY_SUCCESSOR_PEEL_MISMATCH:{name}")
    return prior


def peel_standard_successors(receipt, *, keep=()):
    """Peel standard successors newest first, stopping at any name in ``keep``."""
    for name in reversed(STANDARD_SUCCESSORS):
        if name in keep:
            break
        if name in receipt:
            if list(receipt)[-1] != name:
                raise AssertionError(f"CAPACITY_SUCCESSOR_NOT_LAST:{name}")
            receipt = peel_one(receipt, name)
    return receipt


def _sha_lf(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


_RECEIPTS: dict = {}


def _receipt(path):
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key not in _RECEIPTS:
        _RECEIPTS.clear()
        _RECEIPTS[key] = json.loads(path.read_bytes())
    return _RECEIPTS[key]


def peel_standard_source(root, relative, data: bytes, *, after: str | None = None) -> bytes:
    """Map live source bytes back to the bytes before every standard successor that changed them.

    Uses the successor's own active/prior pins and its archived prior source; any mismatch leaves
    the bytes unchanged, so a tampered or unrelated file is never silently substituted.
    """
    from pathlib import Path
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json")
    if receipt is None:
        return data
    names = STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(after) + 1:] if after else STANDARD_SUCCESSORS
    for name in reversed(names):
        corrective = receipt.get(name)
        if not corrective or relative not in corrective.get("prior_source_sha256_lf", {}):
            continue
        if _sha_lf(data) != corrective["active_source_sha256_lf"][relative]:
            continue
        archive = root / corrective["source_archive"] / (relative.replace("/", "__") + ".txt")
        prior = archive.read_bytes().replace(b"\r\n", b"\n")
        if _sha_lf(prior) != corrective["prior_source_sha256_lf"][relative]:
            raise AssertionError(f"CAPACITY_SUCCESSOR_ARCHIVE_INVALID:{name}:{relative}")
        data = prior
    return data


def install_standard_source_peel():
    """Make the historical source-transition peel chain start from pre-standard-successor bytes.

    The chain's first link for every historical corrective is
    ``_phase0c_feedback_publication_prior_bytes``; wrapping it once means later standard
    successors need no bespoke ``*_prior_bytes`` block in the tools module.
    """
    from tools import verify_retention_reader_transition as transition
    original = transition._phase0c_feedback_publication_prior_bytes
    if getattr(original, "_standard_successor_peel", False):
        return

    def peeled(root, relative, active):
        return original(root, relative, peel_standard_source(root, relative, active))

    peeled._standard_successor_peel = True
    peeled.__wrapped__ = original
    transition._phase0c_feedback_publication_prior_bytes = peeled
    transition._standard_successor_live_bytes = peel_standard_source

    # The earliest reader opens the old path before the standard peel can run.
    # Start removed sources at their last pinned bytes and retain every older peel.
    before_earnings = transition._source_bytes_before_earnings_quality

    def before_earnings_with_relocations(root, relative):
        receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
        # Newest relocation first: its archive holds the last pinned bytes of the removed path.
        corrective = next((receipt[name] for name in reversed(STANDARD_SUCCESSORS)
                           if relative in (receipt.get(name) or {}).get("removed_source_sha256_lf", {})), {})
        expected = corrective.get("removed_source_sha256_lf", {}).get(relative)
        if expected is None:
            return before_earnings(root, relative)
        archive = root / corrective["source_archive"] / (relative.replace("/", "__") + ".txt")
        prior = archive.read_bytes().replace(b"\r\n", b"\n")
        if _sha_lf(prior) != expected:
            raise AssertionError(f"CAPACITY_RELOCATION_ARCHIVE_INVALID:{relative}")
        live = transition._p0_handoff_capacity_prior_bytes(root, relative, prior)
        return transition._earnings_quality_prior_bytes(root, relative, live)

    transition._source_bytes_before_earnings_quality = before_earnings_with_relocations

    def live_source_bytes(root, relative):
        # A historical link names the path its transition pinned. Once a standard successor
        # relocates or retires that path, read the successor's archived last pinned bytes.
        path = root / relative
        if path.is_file():
            return path.read_bytes()
        return removed_source_bytes(root, relative)

    def e4_tail_source_bytes(root, relative):
        live = live_source_bytes(root, relative).replace(b"\r\n", b"\n")
        return peel_standard_source(root, relative, live, after=E4_CHAIN_HEAD_SUCCESSOR)

    transition._live_source_bytes = live_source_bytes
    transition._e4_tail_source_bytes = e4_tail_source_bytes


#: Standard successor whose sources are the E4 transition chain head (lean-daily link).
E4_CHAIN_HEAD_SUCCESSOR = "lean_daily_phase2b_corrective"


def removed_source_bytes(root, relative: str) -> bytes:
    """Digest-verified last pinned bytes of a path a standard successor removed."""
    from pathlib import Path
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    corrective = next((receipt[name] for name in reversed(STANDARD_SUCCESSORS)
                       if relative in (receipt.get(name) or {}).get("removed_source_sha256_lf", {})), None)
    if corrective is None:
        raise FileNotFoundError(root / relative)
    archive = root / corrective["source_archive"] / (relative.replace("/", "__") + ".txt")
    prior = archive.read_bytes()
    if _sha_lf(prior) != corrective["removed_source_sha256_lf"][relative]:
        raise AssertionError(f"CAPACITY_RELOCATION_ARCHIVE_INVALID:{relative}")
    return prior


def standard_successor_files(root) -> set:
    """Receipt and archived prior sources a copied boundary needs for the standard peel."""
    from pathlib import Path
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    files = {"config/owner_daily_capacity_qualification.json"}
    l8_transition = "tests/fixtures/l8_structure_setup_e4_source_transition_v1.json"
    if (root / l8_transition).is_file():
        files.add(l8_transition)
    for name in STANDARD_SUCCESSORS:
        correction = receipt.get(name) or {}
        archive = correction.get("source_archive")
        if archive:
            # Source peels read these blobs only. Receipt tests check full predecessor
            # receipts independently, without copying the growing chain into every sandbox.
            for key in ("prior_source_sha256_lf", "removed_source_sha256_lf"):
                files.update((Path(archive) / (path.replace("/", "__") + ".txt")).as_posix()
                             for path in correction.get(key, {}))
    if (root / "tests/fixtures/lean_daily_phase2b_source_transition_v1.json").is_file():
        files.add("tests/fixtures/lean_daily_phase2b_source_transition_v1.json")
        # A changed path a later successor relocated is served from that successor's archive.
        files.update(path for path in (receipt.get("lean_daily_phase2b_corrective") or {}).get("changed_source_paths", [])
                     if (root / path).is_file())
    return files


def later_archived_source(root, relative: str, after: str):
    """Archived predecessor bytes of ``relative`` from the first standard successor newer than ``after``.

    Wave-specific source-transition tests verify their recorded active pins against live
    files. Once a later standard successor changes or retires such a file, its archive holds
    the exact bytes that wave left behind; this returns that archive path (or ``None``), so a
    new successor needs no bespoke fallback in each older wave's test.
    """
    from pathlib import Path
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    names = list(STANDARD_SUCCESSORS)
    for name in names[names.index(after) + 1:]:
        corrective = receipt.get(name) or {}
        if relative in corrective.get("prior_source_sha256_lf", {}) or relative in corrective.get("removed_source_sha256_lf", {}):
            return root / corrective["source_archive"] / (relative.replace("/", "__") + ".txt")
    return None


def copy_pinned(source, target) -> None:
    """Copy one repository file into a sandbox; a path a standard successor removed is skipped.

    The sandbox reads such a path through ``removed_source_bytes`` (its digest-verified
    archive, copied by ``standard_successor_files``); any other missing file still fails.
    """
    import shutil
    from pathlib import Path
    source, target = Path(source), Path(target)
    if source.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        return
    root = Path(__file__).resolve().parents[1]
    relative = source.resolve().relative_to(root).as_posix()
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    if not any(relative in (receipt.get(name) or {}).get("removed_source_sha256_lf", {}) for name in STANDARD_SUCCESSORS):
        raise FileNotFoundError(source)


def pinned_bytes(source) -> bytes:
    """Bytes of a repository file, or the digest-verified archive of one a standard successor removed.

    Sandboxes for sealed source transitions materialise the historical path with these bytes,
    so the sealed transition is still verified against exactly the source it pinned.
    """
    from pathlib import Path
    source = Path(source)
    if source.is_file():
        return source.read_bytes()
    root = Path(__file__).resolve().parents[1]
    return removed_source_bytes(root, source.resolve().relative_to(root).as_posix())
