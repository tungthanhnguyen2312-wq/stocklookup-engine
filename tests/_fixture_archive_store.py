"""Offline lossless reverse-delta and compressed-snapshot store for capacity archives.

Python standard library only, deterministic, no network, no Git history required.

Each standard capacity successor archive directory may store an archived file in one of three
self-verifying representations (looked up in order):
  1. Verbatim LF text: ``<slug>.txt`` (used for paths read directly by bound tools).
  2. Reverse line-delta: ``<slug>.rdelta.json`` (schema ``capacity_archive_reverse_delta/v1``),
     mapping the verified next-newer version (anchored on the live checkout or a final removed
     snapshot) back to the exact prior LF bytes, with both ``from_sha256_lf`` and
     ``to_sha256_lf`` verified at every step.
  3. Deterministic gzip snapshot: ``<slug>.txt.gz`` (``compresslevel=9, mtime=0``), used for
     one-time removed source snapshots, verified against ``removed_source_sha256_lf``.

Historical predecessor receipts (``owner_daily_capacity_qualification.json.txt``) are
reconstructed deterministically from ``config/owner_daily_capacity_qualification.json`` via
``peel_one`` and verified against ``predecessor_receipt_sha256_lf`` (or read verbatim if
present on disk).
"""
from __future__ import annotations

import difflib
import gzip
import hashlib
import json
import os
from pathlib import Path

REVERSE_DELTA_SCHEMA = "capacity_archive_reverse_delta/v1"
DELTA_SUFFIX = ".rdelta.json"
GZIP_SUFFIX = ".txt.gz"
TEXT_SUFFIX = ".txt"

# Verified reverse-delta chain cache keyed by (resolved_root, source_path, successors).
# Every entry records the exact stat signature (size, mtime_ns) of the anchor and every
# candidate archive file consulted (None when absent), plus the exact receipt pins used.
# Any file edit, creation, deletion, or in-memory receipt pin change invalidates the entry
# and triggers a full cryptographic re-verification from scratch.
_CHAIN_CACHE: dict[tuple[str, str, tuple[str, ...]], tuple[
    tuple[tuple[str, tuple[int, int] | None], ...],
    tuple[tuple, ...],
    int,
    dict[str, bytes],
]] = {}
_MAX_CHAIN_CACHE_ENTRIES = 512


def _stat_sig(path: str) -> tuple[int, int] | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_size, st.st_mtime_ns)


def _record_pin(receipt: dict, step_name: str, source_path: str) -> tuple:
    step = receipt.get(step_name) or {}
    return (
        step_name,
        step.get("source_archive"),
        (step.get("active_source_sha256_lf") or {}).get(source_path),
        (step.get("prior_source_sha256_lf") or {}).get(source_path),
    )


def _anchor_record(
    root: Path,
    source_path: str,
    receipt: dict,
    successors: tuple[str, ...],
) -> tuple[bytes, int, list[tuple[str, tuple[int, int] | None]], tuple]:
    live = root / source_path
    live_str = str(live)
    live_sig = _stat_sig(live_str)
    stats: list[tuple[str, tuple[int, int] | None]] = [(live_str, live_sig)]
    if live_sig is not None and live.is_file():
        return normalize_lf(live.read_bytes()), len(successors), stats, ("LIVE", live_str)
    for idx in range(len(successors) - 1, -1, -1):
        name = successors[idx]
        corrective = receipt.get(name) or {}
        if source_path in corrective.get("removed_source_sha256_lf", {}):
            expected = corrective["removed_source_sha256_lf"][source_path]
            archive_dir = root / corrective["source_archive"]
            slug = source_slug(source_path)
            txt = archive_dir / (slug + TEXT_SUFFIX)
            txt_str = str(txt)
            txt_sig = _stat_sig(txt_str)
            stats.append((txt_str, txt_sig))
            if txt_sig is not None and txt.is_file():
                data = normalize_lf(txt.read_bytes())
                if hashlib.sha256(data).hexdigest() != expected:
                    raise AssertionError(f"CAPACITY_RELOCATION_ARCHIVE_INVALID:{source_path}")
                return data, idx, stats, ("REMOVED", name, corrective["source_archive"], expected)
            gz = archive_dir / (slug + GZIP_SUFFIX)
            gz_str = str(gz)
            gz_sig = _stat_sig(gz_str)
            stats.append((gz_str, gz_sig))
            if gz_sig is not None and gz.is_file():
                data = decompress_snapshot(gz.read_bytes())
                if hashlib.sha256(data).hexdigest() != expected:
                    raise AssertionError(f"CAPACITY_RELOCATION_ARCHIVE_INVALID:{source_path}")
                return data, idx, stats, ("REMOVED", name, corrective["source_archive"], expected)
            raise FileNotFoundError(txt)
    raise FileNotFoundError(live)


def normalize_lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def sha_lf(data: bytes) -> str:
    return hashlib.sha256(normalize_lf(data)).hexdigest()


def source_slug(source_path: str) -> str:
    return source_path.replace("/", "__")


def make_reverse_delta_payload(source_path: str, newer_bytes: bytes, older_bytes: bytes) -> dict:
    """Build and roundtrip-verify a lossless line-level reverse delta from newer -> older."""
    newer_lf = normalize_lf(newer_bytes)
    older_lf = normalize_lf(older_bytes)
    a = newer_lf.splitlines(keepends=True)
    b = older_lf.splitlines(keepends=True)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    ops: list[list] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "delete":
            ops.append(["d", i1, i2])
        elif tag == "insert":
            ops.append(["i", i1, b"".join(b[j1:j2]).decode("utf-8")])
        elif tag == "replace":
            ops.append(["r", i1, i2, b"".join(b[j1:j2]).decode("utf-8")])
        else:
            raise ValueError(f"UNSUPPORTED_DIFF_TAG:{tag}")
    payload = {
        "schema": REVERSE_DELTA_SCHEMA,
        "source_path": source_path,
        "from_sha256_lf": hashlib.sha256(newer_lf).hexdigest(),
        "to_sha256_lf": hashlib.sha256(older_lf).hexdigest(),
        "ops": ops,
    }
    rebuilt = apply_reverse_delta_payload(newer_lf, payload, expected_source_path=source_path)
    if rebuilt != older_lf:
        raise AssertionError(f"REVERSE_DELTA_ROUNDTRIP_MISMATCH:{source_path}")
    return payload


def make_reverse_delta(source_path: str, newer_bytes: bytes, older_bytes: bytes) -> bytes:
    payload = make_reverse_delta_payload(source_path, newer_bytes, older_bytes)
    return (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def apply_reverse_delta_payload(
    newer_bytes: bytes,
    payload: dict,
    *,
    expected_source_path: str | None = None,
) -> bytes:
    """Apply a verified reverse line-delta payload to ``newer_bytes``; fail closed on mismatch."""
    if not isinstance(payload, dict) or payload.get("schema") != REVERSE_DELTA_SCHEMA:
        raise ValueError("REVERSE_DELTA_SCHEMA_INVALID")
    required = {"schema", "source_path", "from_sha256_lf", "to_sha256_lf", "ops"}
    if set(payload) != required:
        raise ValueError("REVERSE_DELTA_FIELDS_INVALID")
    if expected_source_path is not None and payload["source_path"] != expected_source_path:
        raise ValueError(f"REVERSE_DELTA_SOURCE_PATH_MISMATCH:{expected_source_path}")
    newer_lf = normalize_lf(newer_bytes)
    actual_from = hashlib.sha256(newer_lf).hexdigest()
    if actual_from != payload["from_sha256_lf"]:
        raise ValueError(
            f"REVERSE_DELTA_FROM_SHA_MISMATCH:{payload['source_path']}:{actual_from}!={payload['from_sha256_lf']}"
        )
    a = newer_lf.splitlines(keepends=True)
    ops = payload["ops"]
    if not isinstance(ops, list):
        raise ValueError("REVERSE_DELTA_OPS_INVALID")
    out: list[bytes] = []
    pos = 0
    for op in ops:
        if not isinstance(op, list) or not op:
            raise ValueError("REVERSE_DELTA_OP_INVALID")
        tag = op[0]
        if tag == "d" and len(op) == 3:
            _, i1, i2 = op
            if not (isinstance(i1, int) and isinstance(i2, int) and pos <= i1 <= i2 <= len(a)):
                raise ValueError("REVERSE_DELTA_BOUNDS_INVALID")
            out.extend(a[pos:i1])
            pos = i2
        elif tag == "i" and len(op) == 3:
            _, i1, text = op
            if not (isinstance(i1, int) and isinstance(text, str) and pos <= i1 <= len(a)):
                raise ValueError("REVERSE_DELTA_BOUNDS_INVALID")
            out.extend(a[pos:i1])
            out.append(text.encode("utf-8"))
            pos = i1
        elif tag == "r" and len(op) == 4:
            _, i1, i2, text = op
            if not (isinstance(i1, int) and isinstance(i2, int) and isinstance(text, str) and pos <= i1 <= i2 <= len(a)):
                raise ValueError("REVERSE_DELTA_BOUNDS_INVALID")
            out.extend(a[pos:i1])
            out.append(text.encode("utf-8"))
            pos = i2
        else:
            raise ValueError(f"REVERSE_DELTA_OP_INVALID:{tag}")
    out.extend(a[pos:])
    rebuilt = b"".join(out)
    actual_to = hashlib.sha256(rebuilt).hexdigest()
    if actual_to != payload["to_sha256_lf"]:
        raise ValueError(
            f"REVERSE_DELTA_TO_SHA_MISMATCH:{payload['source_path']}:{actual_to}!={payload['to_sha256_lf']}"
        )
    return rebuilt


def apply_reverse_delta(
    newer_bytes: bytes,
    delta_bytes: bytes,
    *,
    expected_source_path: str | None = None,
) -> bytes:
    payload = json.loads(delta_bytes.decode("utf-8"))
    return apply_reverse_delta_payload(newer_bytes, payload, expected_source_path=expected_source_path)


def compress_snapshot(raw_bytes: bytes) -> bytes:
    """Deterministically gzip-compress LF-normalized bytes (``mtime=0``, level 9)."""
    return gzip.compress(normalize_lf(raw_bytes), compresslevel=9, mtime=0)


def decompress_snapshot(gz_bytes: bytes, *, expected_sha256_lf: str | None = None) -> bytes:
    raw = normalize_lf(gzip.decompress(gz_bytes))
    if expected_sha256_lf is not None and hashlib.sha256(raw).hexdigest() != expected_sha256_lf:
        raise AssertionError("COMPRESSED_SNAPSHOT_SHA_MISMATCH")
    return raw


def archive_artifact_path(archive_dir: Path, source_path: str) -> Path | None:
    """Locate the on-disk archive artifact for ``source_path`` (.txt, .rdelta.json, or .txt.gz)."""
    slug = source_slug(source_path)
    for suffix in (TEXT_SUFFIX, DELTA_SUFFIX, GZIP_SUFFIX):
        candidate = archive_dir / (slug + suffix)
        if candidate.is_file():
            return candidate
    return None


def _read_removed_snapshot(root: Path, corrective: dict, source_path: str) -> bytes:
    expected = corrective["removed_source_sha256_lf"][source_path]
    archive_dir = root / corrective["source_archive"]
    slug = source_slug(source_path)
    txt = archive_dir / (slug + TEXT_SUFFIX)
    if txt.is_file():
        data = normalize_lf(txt.read_bytes())
        if hashlib.sha256(data).hexdigest() != expected:
            raise AssertionError(f"CAPACITY_RELOCATION_ARCHIVE_INVALID:{source_path}")
        return data
    gz = archive_dir / (slug + GZIP_SUFFIX)
    if gz.is_file():
        data = decompress_snapshot(gz.read_bytes())
        if hashlib.sha256(data).hexdigest() != expected:
            raise AssertionError(f"CAPACITY_RELOCATION_ARCHIVE_INVALID:{source_path}")
        return data
    raise FileNotFoundError(txt)


def _anchor_bytes_for_path(
    root: Path,
    source_path: str,
    receipt: dict,
    successors: tuple[str, ...],
) -> tuple[bytes, int]:
    """Return ``(anchor_lf_bytes, start_index_exclusive)`` for peeling ``source_path`` backward.

    If the file exists in the live checkout, start above the newest successor.
    Otherwise start at the newest successor that recorded ``source_path`` in
    ``removed_source_sha256_lf`` using its digest-verified removed snapshot.
    """
    live = root / source_path
    if live.is_file():
        return normalize_lf(live.read_bytes()), len(successors)
    for idx in range(len(successors) - 1, -1, -1):
        corrective = receipt.get(successors[idx]) or {}
        if source_path in corrective.get("removed_source_sha256_lf", {}):
            return _read_removed_snapshot(root, corrective, source_path), idx
    raise FileNotFoundError(live)


def archived_source_bytes(
    root: Path,
    successor_name: str,
    source_path: str,
    *,
    receipt: dict,
    successors: tuple[str, ...],
) -> bytes:
    """Reconstruct and cryptographically verify archived LF bytes for ``(successor_name, source_path)``."""
    root = Path(root)
    corrective = receipt[successor_name]
    archive_dir = root / corrective["source_archive"]
    slug = source_slug(source_path)

    # 1. Removed source at this successor: read direct .txt or .txt.gz snapshot.
    if source_path in corrective.get("removed_source_sha256_lf", {}):
        return _read_removed_snapshot(root, corrective, source_path)

    if source_path not in corrective.get("prior_source_sha256_lf", {}):
        raise KeyError(f"SOURCE_NOT_IN_SUCCESSOR_ARCHIVE:{successor_name}:{source_path}")

    expected_prior = corrective["prior_source_sha256_lf"][source_path]

    # 2. Fast path: verbatim .txt on disk.
    txt = archive_dir / (slug + TEXT_SUFFIX)
    if txt.is_file():
        data = normalize_lf(txt.read_bytes())
        if hashlib.sha256(data).hexdigest() != expected_prior:
            raise AssertionError(f"CAPACITY_SUCCESSOR_ARCHIVE_INVALID:{successor_name}:{source_path}")
        return data

    # 3. Direct .txt.gz fallback (if a prior blob was ever stored as a full compressed snapshot).
    gz = archive_dir / (slug + GZIP_SUFFIX)
    if gz.is_file():
        data = decompress_snapshot(gz.read_bytes())
        if hashlib.sha256(data).hexdigest() != expected_prior:
            raise AssertionError(f"CAPACITY_SUCCESSOR_ARCHIVE_INVALID:{successor_name}:{source_path}")
        return data

    # 4. Reverse-delta chain anchored on the live file (or final removed snapshot) walking backward.
    target_idx = successors.index(successor_name)
    cache_key = (os.path.normcase(os.path.abspath(root)), source_path, successors)
    cached = _CHAIN_CACHE.get(cache_key)
    data: bytes | None = None
    loop_start = -1
    stats: list[tuple[str, tuple[int, int] | None]] = []
    pins: list[tuple] = []
    steps: dict[str, bytes] = {}
    oldest_idx = -1

    if cached is not None:
        c_stats, c_pins, c_oldest, c_steps = cached
        anchor_pin = c_pins[0]
        pins_ok = True
        if anchor_pin[0] == "REMOVED":
            corr = receipt.get(anchor_pin[1]) or {}
            if (corr.get("source_archive") != anchor_pin[2]
                    or (corr.get("removed_source_sha256_lf") or {}).get(source_path) != anchor_pin[3]):
                pins_ok = False
        if pins_ok:
            for step_pin in c_pins[1:]:
                if _record_pin(receipt, step_pin[0], source_path) != step_pin:
                    pins_ok = False
                    break
        if pins_ok and all(_stat_sig(p) == sig for p, sig in c_stats):
            if successor_name in c_steps:
                return c_steps[successor_name]
            if target_idx < c_oldest:
                data = c_steps[successors[c_oldest]]
                loop_start = c_oldest - 1
                stats = list(c_stats)
                pins = list(c_pins)
                steps = dict(c_steps)
                oldest_idx = c_oldest
        else:
            _CHAIN_CACHE.pop(cache_key, None)

    if data is None:
        data, start_idx, stats, anchor_pin = _anchor_record(root, source_path, receipt, successors)
        if start_idx <= target_idx:
            raise AssertionError(f"CAPACITY_SUCCESSOR_CHAIN_ANCHOR_OLDER:{successor_name}:{source_path}")
        loop_start = start_idx - 1
        pins = [anchor_pin]
        steps = {}
        oldest_idx = start_idx

    for idx in range(loop_start, target_idx - 1, -1):
        step_name = successors[idx]
        step = receipt.get(step_name) or {}
        if source_path not in step.get("prior_source_sha256_lf", {}):
            pins.append(_record_pin(receipt, step_name, source_path))
            continue
        step_active = step["active_source_sha256_lf"][source_path]
        step_prior = step["prior_source_sha256_lf"][source_path]
        if hashlib.sha256(data).hexdigest() != step_active:
            raise AssertionError(f"CAPACITY_SUCCESSOR_ACTIVE_SHA_MISMATCH:{step_name}:{source_path}")
        step_dir = root / step["source_archive"]
        step_txt = step_dir / (slug + TEXT_SUFFIX)
        step_delta = step_dir / (slug + DELTA_SUFFIX)
        step_gz = step_dir / (slug + GZIP_SUFFIX)
        step_txt_str, step_delta_str, step_gz_str = str(step_txt), str(step_delta), str(step_gz)
        txt_sig = _stat_sig(step_txt_str)
        stats.append((step_txt_str, txt_sig))
        if txt_sig is not None and step_txt.is_file():
            prior = normalize_lf(step_txt.read_bytes())
        else:
            delta_sig = _stat_sig(step_delta_str)
            stats.append((step_delta_str, delta_sig))
            if delta_sig is not None and step_delta.is_file():
                prior = apply_reverse_delta(data, step_delta.read_bytes(), expected_source_path=source_path)
            else:
                gz_sig = _stat_sig(step_gz_str)
                stats.append((step_gz_str, gz_sig))
                if gz_sig is not None and step_gz.is_file():
                    prior = decompress_snapshot(step_gz.read_bytes())
                else:
                    raise FileNotFoundError(step_delta)
        if hashlib.sha256(prior).hexdigest() != step_prior:
            raise AssertionError(f"CAPACITY_SUCCESSOR_ARCHIVE_INVALID:{step_name}:{source_path}")
        pins.append(_record_pin(receipt, step_name, source_path))
        steps[step_name] = prior
        oldest_idx = idx
        data = prior

    if hashlib.sha256(data).hexdigest() != expected_prior:
        raise AssertionError(f"CAPACITY_SUCCESSOR_ARCHIVE_INVALID:{successor_name}:{source_path}")
    if len(_CHAIN_CACHE) >= _MAX_CHAIN_CACHE_ENTRIES and cache_key not in _CHAIN_CACHE:
        _CHAIN_CACHE.clear()
    _CHAIN_CACHE[cache_key] = (tuple(stats), tuple(pins), oldest_idx, steps)
    return data
