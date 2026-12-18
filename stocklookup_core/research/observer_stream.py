"""Bounded I/O for the non-voting Daily observers. Preserve native JSON bytes."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from stocklookup_core.acquisition.artifact_io import retain_immutable_file, AtomicWriteError
from stocklookup_core.evidence.bounded_artifact_stream import (
    ObjectStream, canonical_bytes, pretty_record_chunks, record_mapping_digest,
)


@contextmanager
def _prepared(destination):
    """Only a new, private sibling may be compressed. Existing outputs are read-only."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".observer-", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        if os.name == "nt":
            # Same transparent LZNT1 as retained_session_compaction, before writing.
            try:
                subprocess.run(["compact.exe", "/c", "/q", str(path)], timeout=10,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            except (OSError, subprocess.SubprocessError):
                pass  # Storage optimization only. The logical bytes must still be sealed.
        with path.open("r+b") as out:
            yield out
            out.flush()
            os.fsync(out.fileno())
        try:
            retain_immutable_file(destination, path)
        except AtomicWriteError as exc:
            raise ValueError("IMMUTABLE_ARTIFACT_CONFLICT:" + str(destination)) from exc
    finally:
        path.unlink(missing_ok=True)


def write_volume(path, artifact):
    with _prepared(path) as out:
        out.writelines(pretty_record_chunks(artifact))


def _pretty(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).replace(
        "\n", os.linesep).encode("utf-8")


def write_velocity(path, session, discover):
    """Stream canonical hash and pretty bytes together, backfilling only the fixed header."""
    from stocklookup_core.research import multi_session_signal_velocity as velocity

    meta = velocity.build_artifact(qualified_snapshots=[])
    validation = meta["validation"]
    histories, counts = {}, Counter()
    newline = os.linesep.encode()
    marker = b'"records": ['
    prefix, _ = _pretty(meta).split(marker, 1)
    body = {k: v for k, v in meta.items() if k not in {"artifact_identity", "artifact_sha256"}}
    head, _ = canonical_bytes(body).split(b'"records":[', 1)
    digest = hashlib.sha256(head + b'"records":[')
    with _prepared(path) as out:
        out.write(prefix + marker)

        def consume(item):
            day = item["snapshot"]["session"]
            validation["retained_sessions"].append(day)
            for record in velocity._session_records(item, histories):
                if validation["latest_session"] != day:
                    counts.clear()
                    validation["latest_session"] = day
                counts[record["overall_transition_state"]] += 1
                if validation["record_count"]:
                    digest.update(b",")
                    out.write(b",")
                digest.update(canonical_bytes(record))
                out.write(newline + b"    " + _pretty(record).replace(newline, newline + b"    "))
                validation["record_count"] += 1

        discovery = discover(consume)
        if session not in validation["retained_sessions"]:
            raise ValueError("CURRENT_SESSION_SNAPSHOT_NOT_QUALIFIED_AFTER_HANDOFF")
        meta["source_inventory"] = body["source_inventory"] = discovery["inventory"]
        validation["retained_session_count"] = len(validation["retained_sessions"])
        validation["latest_session_cohort_counts"] = dict(sorted(counts.items()))
        digest.update(canonical_bytes(body).split(b'"records":[', 1)[1])
        meta["artifact_sha256"] = digest.hexdigest()
        meta["artifact_identity"] = "multi_session_signal_velocity:" + digest.hexdigest()
        final, suffix = _pretty(meta).split(marker, 1)
        if len(final) != len(prefix):
            raise ValueError("VELOCITY_HEADER_WIDTH_CHANGED")
        if validation["record_count"]:
            out.write(newline + b"  ")
        out.write(suffix + newline)
        out.seek(0)
        out.write(final)
    return {"artifact_identity": meta["artifact_identity"], "validation": validation}


class _VerifiedSession(dict):
    """A session projection, never a replacement full artifact."""

    def check(self, session):
        if self._session != session or record_mapping_digest(self) != self._projection:
            raise ValueError("VOLUME_FLOW_VELOCITY_IDENTITY_INVALID")


def check_velocity_identity(artifact, session):
    if type(artifact) is _VerifiedSession:
        artifact.check(session)
        return
    body = {k: v for k, v in artifact.items() if k not in {"artifact_identity", "artifact_sha256"}}
    digest = record_mapping_digest(body)
    if (artifact.get("artifact_sha256") != digest
            or artifact.get("artifact_identity") != "multi_session_signal_velocity:" + digest):
        raise ValueError("VOLUME_FLOW_VELOCITY_IDENTITY_INVALID")


_SMALL_INPUT = 16 * 1024**2


def read_velocity(path, session):
    """Hash every historical record, retaining only rows read by exact-session consumers."""
    path = Path(path)
    if path.stat().st_size <= _SMALL_INPUT:
        # Small diagnostic inputs may predate sorted storage. Callers still verify full objects.
        return json.loads(path.read_bytes())
    result = _VerifiedSession()
    digest = hashlib.sha256(b"{")
    first = True
    with path.open(encoding="utf-8") as source:
        parser = ObjectStream(source)
        for key in parser.members():
            if key in {"artifact_identity", "artifact_sha256"}:
                result[key] = parser.value()
                continue
            if not first:
                digest.update(b",")
            first = False
            digest.update(canonical_bytes(key) + b":")
            if key != "records":
                result[key] = parser.value()
                digest.update(canonical_bytes(result[key]))
                continue
            result[key] = []
            parser.take("[")
            digest.update(b"[")
            if parser.peek() != "]":
                while True:
                    row = parser.value()
                    if not isinstance(row, dict) or not isinstance(row.get("session"), str):
                        raise ValueError("VELOCITY_SESSION_SNAPSHOT_BINDING_INVALID")
                    digest.update(canonical_bytes(row))
                    if row["session"] == session:
                        result[key].append(row)
                    if parser.peek() == "]":
                        break
                    parser.take(",")
                    digest.update(b",")
            parser.take("]")
            digest.update(b"]")
        if parser.peek() or "records" not in result:
            raise ValueError("VELOCITY_RECORD_STREAM_INVALID")
    digest.update(b"}")
    if (result.get("artifact_sha256") != digest.hexdigest()
            or result.get("artifact_identity") != "multi_session_signal_velocity:" + digest.hexdigest()):
        raise ValueError("VOLUME_FLOW_VELOCITY_IDENTITY_INVALID")
    result._session = session
    result._projection = record_mapping_digest(result)
    return result
