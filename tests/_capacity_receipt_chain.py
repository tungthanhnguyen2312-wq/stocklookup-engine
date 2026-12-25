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
from pathlib import Path

from _fixture_archive_store import (
    DELTA_SUFFIX,
    GZIP_SUFFIX,
    TEXT_SUFFIX,
    apply_reverse_delta,
    archive_artifact_path,
    archived_source_bytes as _store_archived_source_bytes,
    decompress_snapshot,
    normalize_lf,
    sha_lf,
    source_slug,
)
from tools.verify_retention_reader_transition import (
    E4_CHAIN_HEAD_SUCCESSOR,
    STANDARD_SUCCESSORS,
    _receipt,
)


def standard_added_paths(receipt) -> set:
    """Source paths added by standard successors (absent from every older surface)."""
    return {path for name in STANDARD_SUCCESSORS
            for path in (receipt.get(name) or {}).get("added_source_paths", [])}


def receipt_bytes(receipt) -> bytes:
    return (json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode()


def peel_one(receipt, name):
    corrective = receipt[name]
    prior = {k: v for k, v in receipt.items() if k != name}
    prior["source_sha256"] = dict(receipt["source_sha256"])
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


_PEEL_CHAIN_CACHE: dict[str, dict[str | None, bytes]] = {}


def _verified_peel_chain(receipt) -> dict[str | None, bytes]:
    """Verify every standard successor peel step once per exact receipt byte digest."""
    raw = receipt_bytes(receipt)
    digest = hashlib.sha256(raw).hexdigest()
    cached = _PEEL_CHAIN_CACHE.get(digest)
    if cached is not None:
        return cached
    chain: dict[str | None, bytes] = {}
    current = receipt
    current_bytes = raw
    for name in reversed(STANDARD_SUCCESSORS):
        if name in current:
            if list(current)[-1] != name:
                raise AssertionError(f"CAPACITY_SUCCESSOR_NOT_LAST:{name}")
            chain[name] = current_bytes
            current = peel_one(current, name)
            current_bytes = receipt_bytes(current)
    chain[None] = current_bytes
    if len(_PEEL_CHAIN_CACHE) > 4:
        _PEEL_CHAIN_CACHE.clear()
    _PEEL_CHAIN_CACHE[digest] = chain
    return chain


def peel_standard_successors(receipt, *, keep=()):
    """Peel standard successors newest first, stopping at any name in ``keep``."""
    keep_set = set(keep)
    has_peel = False
    for name in reversed(STANDARD_SUCCESSORS):
        if name in keep_set:
            break
        if name in receipt:
            has_peel = True
            break
    if not has_peel:
        return receipt
    chain = _verified_peel_chain(receipt)
    if keep_set:
        for name in reversed(STANDARD_SUCCESSORS):
            if name in keep_set:
                if name in chain:
                    return json.loads(chain[name])
                break
    return json.loads(chain[None])


def archived_receipt_bytes(root, successor_name: str, *, receipt: dict | None = None) -> bytes:
    """Digest-verified predecessor receipt LF bytes for ``successor_name``.

    Reads verbatim ``owner_daily_capacity_qualification.json.txt`` if present; otherwise
    reconstructs the exact predecessor receipt from ``config/owner_daily_capacity_qualification.json``
    and verifies ``sha256(rebuilt) == predecessor_receipt_sha256_lf``.
    """
    root = Path(root)
    live_receipt = receipt if receipt is not None else (_receipt(root / "config/owner_daily_capacity_qualification.json") or {})
    corrective = live_receipt[successor_name]
    expected_sha = corrective["predecessor_receipt_sha256_lf"]
    verbatim = root / corrective["source_archive"] / "owner_daily_capacity_qualification.json.txt"
    if verbatim.is_file():
        data = normalize_lf(verbatim.read_bytes())
        if hashlib.sha256(data).hexdigest() != expected_sha:
            raise AssertionError(f"CAPACITY_SUCCESSOR_RECEIPT_ARCHIVE_INVALID:{successor_name}")
        return data
    peeled = peel_standard_successors(live_receipt, keep=(successor_name,))
    prior = peel_one(peeled, successor_name)
    rebuilt = receipt_bytes(prior)
    if (hashlib.sha256(rebuilt).hexdigest() != expected_sha
            or list(prior)[-1] != corrective["predecessor_corrective"]):
        raise AssertionError(f"CAPACITY_SUCCESSOR_RECEIPT_REBUILD_INVALID:{successor_name}")
    return rebuilt


def archived_source_bytes(root, successor_name: str, source_path: str, *, receipt: dict | None = None) -> bytes:
    """Digest-verified archived LF bytes for ``(successor_name, source_path)``."""
    root = Path(root)
    live_receipt = receipt if receipt is not None else (_receipt(root / "config/owner_daily_capacity_qualification.json") or {})
    return _store_archived_source_bytes(
        root,
        successor_name,
        source_path,
        receipt=live_receipt,
        successors=STANDARD_SUCCESSORS,
    )


def peel_standard_source(root, relative, data: bytes, *, after: str | None = None) -> bytes:
    """Map live source bytes back to the bytes before every standard successor that changed them.

    Supports verbatim ``.txt``, lossless reverse deltas ``.rdelta.json``, and ``.txt.gz`` snapshots;
    any digest mismatch leaves ``data`` unchanged or fails closed, so tampered bytes are never adopted.
    """
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json")
    if receipt is None:
        return data
    names = STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(after) + 1:] if after else STANDARD_SUCCESSORS
    slug = source_slug(relative)
    for name in reversed(names):
        corrective = receipt.get(name)
        if not corrective or relative not in corrective.get("prior_source_sha256_lf", {}):
            continue
        if sha_lf(data) != corrective["active_source_sha256_lf"][relative]:
            continue
        archive_dir = root / corrective["source_archive"]
        txt = archive_dir / (slug + TEXT_SUFFIX)
        delta = archive_dir / (slug + DELTA_SUFFIX)
        gz = archive_dir / (slug + GZIP_SUFFIX)
        if txt.is_file():
            prior = normalize_lf(txt.read_bytes())
        elif delta.is_file():
            prior = apply_reverse_delta(data, delta.read_bytes(), expected_source_path=relative)
        elif gz.is_file():
            prior = decompress_snapshot(gz.read_bytes())
        else:
            raise FileNotFoundError(txt)
        if sha_lf(prior) != corrective["prior_source_sha256_lf"][relative]:
            raise AssertionError(f"CAPACITY_SUCCESSOR_ARCHIVE_INVALID:{name}:{relative}")
        data = prior
    return data


def removed_source_bytes(root, relative: str) -> bytes:
    """Digest-verified last pinned bytes of a path a standard successor removed."""
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    match = next(
        ((name, receipt[name]) for name in reversed(STANDARD_SUCCESSORS)
         if relative in (receipt.get(name) or {}).get("removed_source_sha256_lf", {})),
        None,
    )
    if match is None:
        raise FileNotFoundError(root / relative)
    name, _ = match
    return _store_archived_source_bytes(root, name, relative, receipt=receipt, successors=STANDARD_SUCCESSORS)


def standard_successor_files(root) -> set:
    """Receipt and archived prior sources a copied boundary needs for the standard peel."""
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
            archive_dir = root / archive
            # Source peels read these artifacts only (verbatim .txt, .rdelta.json, or .txt.gz).
            for key in ("prior_source_sha256_lf", "removed_source_sha256_lf"):
                for path in correction.get(key, {}):
                    artifact = archive_artifact_path(archive_dir, path)
                    if artifact is not None:
                        files.add(artifact.relative_to(root).as_posix())
                    else:
                        files.add((Path(archive) / (source_slug(path) + TEXT_SUFFIX)).as_posix())
    if (root / "tests/fixtures/lean_daily_phase2b_source_transition_v1.json").is_file():
        files.add("tests/fixtures/lean_daily_phase2b_source_transition_v1.json")
        # A changed path a later successor relocated is served from that successor's archive.
        files.update(path for path in (receipt.get("lean_daily_phase2b_corrective") or {}).get("changed_source_paths", [])
                     if (root / path).is_file())
    return files


def later_archived_source(root, relative: str, after: str):
    """Archived predecessor Path of ``relative`` from the first standard successor newer than ``after``."""
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    names = list(STANDARD_SUCCESSORS)
    for name in names[names.index(after) + 1:]:
        corrective = receipt.get(name) or {}
        if relative in corrective.get("prior_source_sha256_lf", {}) or relative in corrective.get("removed_source_sha256_lf", {}):
            return archive_artifact_path(root / corrective["source_archive"], relative) or (
                root / corrective["source_archive"] / (source_slug(relative) + TEXT_SUFFIX)
            )
    return None


def later_archived_source_bytes(root, relative: str, after: str) -> bytes | None:
    """Digest-verified predecessor LF bytes of ``relative`` from the first standard successor newer than ``after``."""
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    names = list(STANDARD_SUCCESSORS)
    for name in names[names.index(after) + 1:]:
        corrective = receipt.get(name) or {}
        if relative in corrective.get("prior_source_sha256_lf", {}) or relative in corrective.get("removed_source_sha256_lf", {}):
            return archived_source_bytes(root, name, relative, receipt=receipt)
    return None


def copy_pinned(source, target) -> None:
    """Copy one repository file into a sandbox; a path a standard successor removed is skipped.

    The sandbox reads such a path through ``removed_source_bytes`` (its digest-verified
    archive, copied by ``standard_successor_files``); any other missing file still fails.
    """
    import shutil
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
    source = Path(source)
    if source.is_file():
        return source.read_bytes()
    root = Path(__file__).resolve().parents[1]
    return removed_source_bytes(root, source.resolve().relative_to(root).as_posix())
