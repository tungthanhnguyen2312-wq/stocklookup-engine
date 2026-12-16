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

from tools.verify_retention_reader_transition import (
    E4_CHAIN_HEAD_SUCCESSOR, STANDARD_SUCCESSORS, _receipt, peel_standard_source, removed_source_bytes,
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
