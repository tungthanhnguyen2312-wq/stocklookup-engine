"""Independent offline verification of the reverse-delta and compressed fixture archive store.

Runs completely offline without Git history or network, proving:
  1. Every archived predecessor receipt, prior source, and removed source across all
     STANDARD_SUCCESSORS rebuilds to exact LF bytes matching its recorded SHA-256.
  2. Reverse-delta and deterministic gzip codecs roundtrip losslessly on all edge cases.
  3. Any tampering with deltas, snapshots, live anchors, or receipt pins fails closed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import pytest

from _capacity_receipt_chain import (
    STANDARD_SUCCESSORS,
    _verified_peel_chain,
    archived_receipt_bytes,
    archived_source_bytes,
    peel_one,
    peel_standard_source,
    peel_standard_successors,
    receipt_bytes,
    removed_source_bytes,
)
from _fixture_archive_store import (
    DELTA_SUFFIX,
    GZIP_SUFFIX,
    REVERSE_DELTA_SCHEMA,
    apply_reverse_delta,
    compress_snapshot,
    decompress_snapshot,
    make_reverse_delta,
    sha_lf,
    source_slug,
)

ROOT = Path(__file__).resolve().parents[1]


def test_all_standard_successor_archives_rebuild_exact_sha256_offline():
    """Rebuild and SHA-256-verify every receipt, prior source, and removed source offline."""
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    receipt_count = 0
    prior_count = 0
    removed_count = 0
    rdelta_count = 0
    gzip_count = 0

    # Verify the full peel chain once for this unmodified read-only receipt.
    peel_chain = _verified_peel_chain(receipt)

    for name in STANDARD_SUCCESSORS:
        corrective = receipt[name]
        arch_dir = ROOT / corrective["source_archive"]

        # Class D receipt snapshot must not be duplicated verbatim in standard successor archives.
        assert not (arch_dir / "owner_daily_capacity_qualification.json.txt").exists(), name
        rebuilt_receipt = archived_receipt_bytes(ROOT, name, receipt=json.loads(peel_chain[name]))
        assert hashlib.sha256(rebuilt_receipt).hexdigest() == corrective["predecessor_receipt_sha256_lf"]
        receipt_count += 1

        for path, expected_sha in corrective.get("prior_source_sha256_lf", {}).items():
            rebuilt = archived_source_bytes(ROOT, name, path, receipt=receipt)
            assert hashlib.sha256(rebuilt).hexdigest() == expected_sha, (name, path)
            prior_count += 1
            if (arch_dir / (source_slug(path) + DELTA_SUFFIX)).is_file():
                rdelta_count += 1

        for path, expected_sha in corrective.get("removed_source_sha256_lf", {}).items():
            rebuilt = archived_source_bytes(ROOT, name, path, receipt=receipt)
            assert hashlib.sha256(rebuilt).hexdigest() == expected_sha, (name, path)
            removed_count += 1
            if (arch_dir / (source_slug(path) + GZIP_SUFFIX)).is_file():
                gzip_count += 1

    # Floors, not exact counts: every release appends one successor and none may disappear.
    assert receipt_count == len(STANDARD_SUCCESSORS) >= 120
    assert prior_count >= 1075
    assert removed_count >= 187
    assert rdelta_count > 800
    assert gzip_count > 150


@pytest.mark.parametrize("newer,older", [
    (b"alpha\nbeta\ngamma\n", b"alpha\nDELTA\ngamma\n"),
    (b"line1\nline2\n", b""),
    (b"", b"restored\n"),
    (b"no-trailing-newline", b"no-trailing-newline-old"),
    ("Tiếng Việt\nDòng 2\r\nDòng 3\n".encode("utf-8"), "Tiếng Việt\nCũ\n".encode("utf-8")),
    (b"same\nfile\n", b"same\nfile\n"),
])
def test_reverse_delta_roundtrip_and_determinism(newer, older):
    delta_a = make_reverse_delta("demo/sample.py", newer, older)
    delta_b = make_reverse_delta("demo/sample.py", newer, older)
    assert delta_a == delta_b
    payload = json.loads(delta_a.decode("utf-8"))
    assert payload["schema"] == REVERSE_DELTA_SCHEMA
    assert apply_reverse_delta(newer, delta_a, expected_source_path="demo/sample.py") == older.replace(b"\r\n", b"\n")


def test_compressed_snapshot_is_deterministic_and_verifies_sha():
    raw = "Lợi nhuận sau thuế\r\n12345\n".encode("utf-8")
    gz_a = compress_snapshot(raw)
    gz_b = compress_snapshot(raw)
    assert gz_a == gz_b
    expected = sha_lf(raw)
    assert decompress_snapshot(gz_a, expected_sha256_lf=expected) == raw.replace(b"\r\n", b"\n")
    with pytest.raises(AssertionError, match="COMPRESSED_SNAPSHOT_SHA_MISMATCH"):
        decompress_snapshot(gz_a, expected_sha256_lf="0" * 64)


@pytest.mark.parametrize("tamper", ["schema", "source_path", "from_sha", "to_sha", "ops", "newer_bytes"])
def test_reverse_delta_rejects_tampering(tamper):
    newer = b"a\nb\nc\n"
    older = b"a\nB\nc\n"
    delta = make_reverse_delta("x/y.py", newer, older)
    payload = json.loads(delta.decode("utf-8"))
    if tamper == "schema":
        payload["schema"] = "wrong/v0"
    elif tamper == "source_path":
        payload["source_path"] = "other/file.py"
    elif tamper == "from_sha":
        payload["from_sha256_lf"] = "0" * 64
    elif tamper == "to_sha":
        payload["to_sha256_lf"] = "0" * 64
    elif tamper == "ops":
        payload["ops"] = [["r", 1, 2, "CORRUPTED\n"]]
    elif tamper == "newer_bytes":
        newer = b"a\nb\nc\n# tampered\n"
    mutated = json.dumps(payload).encode("utf-8")
    with pytest.raises(ValueError):
        apply_reverse_delta(newer, mutated, expected_source_path="x/y.py")


def test_sandbox_tamper_refusal_for_live_anchor_delta_gzip_and_receipt(tmp_path):
    receipt_rel = "config/owner_daily_capacity_qualification.json"
    receipt = json.loads((ROOT / receipt_rel).read_bytes())

    # Pick a delta-backed prior path (stocklookup_core/decision/private_owner_surface.py)
    delta_path = "stocklookup_core/decision/private_owner_surface.py"
    delta_succ = next(
        name for name in reversed(STANDARD_SUCCESSORS)
        if delta_path in receipt[name].get("prior_source_sha256_lf", {})
    )
    # Copy receipt, live anchor, and all delta links for delta_path into tmp_path
    (tmp_path / receipt_rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / receipt_rel, tmp_path / receipt_rel)
    (tmp_path / delta_path).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / delta_path, tmp_path / delta_path)
    slug = source_slug(delta_path)
    for name in STANDARD_SUCCESSORS:
        c = receipt[name]
        if delta_path in c.get("prior_source_sha256_lf", {}):
            src_delta = ROOT / c["source_archive"] / (slug + DELTA_SUFFIX)
            dst_delta = tmp_path / c["source_archive"] / (slug + DELTA_SUFFIX)
            dst_delta.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src_delta, dst_delta)

    # Untampered sandbox succeeds and matches peel_standard_source
    rebuilt = archived_source_bytes(tmp_path, delta_succ, delta_path)
    assert hashlib.sha256(rebuilt).hexdigest() == receipt[delta_succ]["prior_source_sha256_lf"][delta_path]
    peeled = peel_standard_source(tmp_path, delta_path, (tmp_path / delta_path).read_bytes(), after=STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(delta_succ) - 1])
    assert peeled == rebuilt

    # 1. Tampering with the live anchor fails closed
    live_copy = tmp_path / delta_path
    orig_live = live_copy.read_bytes()
    live_copy.write_bytes(orig_live + b"\n# tamper\n")
    with pytest.raises((AssertionError, ValueError)):
        archived_source_bytes(tmp_path, delta_succ, delta_path)
    live_copy.write_bytes(orig_live)

    # 2. Tampering with the .rdelta.json fails closed
    delta_copy = tmp_path / receipt[delta_succ]["source_archive"] / (slug + DELTA_SUFFIX)
    orig_delta = delta_copy.read_bytes()
    mutated = json.loads(orig_delta.decode("utf-8"))
    mutated["ops"].append(["i", 0, "# injected\n"])
    delta_copy.write_bytes(json.dumps(mutated).encode("utf-8"))
    with pytest.raises((AssertionError, ValueError)):
        archived_source_bytes(tmp_path, delta_succ, delta_path)
    delta_copy.write_bytes(orig_delta)

    # 3. Tampering with a .txt.gz removed snapshot fails closed
    rem_succ, rem_path = next(
        (name, path)
        for name in STANDARD_SUCCESSORS
        for path in receipt[name].get("removed_source_sha256_lf", {})
        if (ROOT / receipt[name]["source_archive"] / (source_slug(path) + GZIP_SUFFIX)).is_file()
    )
    rem_gz_src = ROOT / receipt[rem_succ]["source_archive"] / (source_slug(rem_path) + GZIP_SUFFIX)
    rem_gz_dst = tmp_path / receipt[rem_succ]["source_archive"] / (source_slug(rem_path) + GZIP_SUFFIX)
    rem_gz_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(rem_gz_src, rem_gz_dst)
    assert hashlib.sha256(removed_source_bytes(tmp_path, rem_path)).hexdigest() == receipt[rem_succ]["removed_source_sha256_lf"][rem_path]
    rem_gz_dst.write_bytes(compress_snapshot(b"tampered removed source\n"))
    with pytest.raises(AssertionError, match="CAPACITY_RELOCATION_ARCHIVE_INVALID"):
        removed_source_bytes(tmp_path, rem_path)

    # 4. Tampering with a receipt predecessor pin bypasses cache and fails closed
    tampered_receipt = json.loads((tmp_path / receipt_rel).read_bytes())
    tampered_receipt[delta_succ]["predecessor_receipt_sha256_lf"] = "0" * 64
    with pytest.raises(AssertionError, match="CAPACITY_SUCCESSOR_PEEL_MISMATCH"):
        peel_standard_successors(tampered_receipt)
    with pytest.raises(AssertionError, match="CAPACITY_SUCCESSOR_PEEL_MISMATCH"):
        archived_receipt_bytes(tmp_path, delta_succ, receipt=tampered_receipt)
