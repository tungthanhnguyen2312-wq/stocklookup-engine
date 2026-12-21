"""Immutable incremental feedback publication and bounded dual-format reconstruction.

The representation never changes the v3 semantic object or its canonical identity.
Publication objects are permanent evidence, independent of evaluator caches.
"""
from __future__ import annotations

import hashlib
import codecs
import json
import math
import os
from pathlib import Path
import tempfile
from collections import Counter

PUBLICATION = "prospective_feedback_publication/v1"
DELTA = "prospective_feedback_delta/v1"
COMPLETION = "prospective_feedback_completion/v2"
SEMANTIC = "prospective_decision_outcome_feedback/v3"
PREFIX = "prospective_decision_outcome_feedback:"
STORE = "prospective-feedback-objects-v1"
RECIPE = "feedback_canonical/v1"
ARRAYS = {"feedback_records", "trigger_invalidation_outcomes"}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("FEEDBACK_DUPLICATE_KEY")
    return result


def _nonfinite(value):
    raise ValueError("FEEDBACK_NONFINITE_NUMBER")


def _float(value):
    number = float(value)
    if not math.isfinite(number):
        _nonfinite(value)
    return number


DECODER = json.JSONDecoder(object_pairs_hook=_unique, parse_constant=_nonfinite, parse_float=_float)


def _load(data):
    return DECODER.decode(data.decode("utf-8") if isinstance(data, bytes) else data)


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _seal(path, data):
    """Fsync then link: an existing immutable destination is never overwritten."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("FEEDBACK_IMMUTABLE_OUTPUT_CONFLICT")
        return
    fd, temporary = tempfile.mkstemp(prefix=".feedback-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError("FEEDBACK_IMMUTABLE_OUTPUT_CONFLICT")
    finally:
        Path(temporary).unlink(missing_ok=True)


def locator(row, occurrences):
    source = row.get("t0_snapshot_identity") or (row.get("source_artifact") or {}).get("identity")
    key = canonical([source, row.get("decision_session"), row.get("ticker"), row.get("decision_identity")]).decode()
    occurrence = occurrences[key]
    occurrences[key] += 1
    return canonical([key, occurrence]).decode()


class _UTF8Source:
    """Read decoded chunks while retaining true byte offsets (no newline cookies)."""
    def __init__(self, path):
        self.handle = Path(path).open("rb")
        self.decoder = codecs.getincrementaldecoder("utf-8")()

    def read(self, size):
        raw = self.handle.read(size)
        return self.decoder.decode(raw, final=not raw)

    def tell(self):
        return self.handle.tell() - len(self.decoder.getstate()[0])

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.handle.close()


MEMBER_LIMIT_CHARS = 64 * 1024 * 1024


def _stream(path):
    from stocklookup_core.evidence.artifact_stream import ObjectStream
    handle = _UTF8Source(path)
    # Largest legacy scalar member (required_ticker_cases) is ~13.6 MB on 2026-12-04; refill doubling
    # overshoots a 16 Mi-char buffer, so the bound is 64 Mi chars (still bounded, ~128 MB worst case).
    parser = ObjectStream(handle, limit=MEMBER_LIMIT_CHARS, sorted_required=False)
    parser.decoder = DECODER
    return handle, parser


def _elements(parser):
    parser.take("[")
    if parser.peek() != "]":
        while True:
            yield parser.value()
            if parser.peek() == "]":
                break
            parser.take(",")
    parser.take("]")


def _discard(parser, depth=0):
    if depth > 128:
        raise ValueError("FEEDBACK_METADATA_DEPTH_LIMIT")
    if parser.peek() == "{":
        for _ in parser.members():
            _discard(parser, depth + 1)
    elif parser.peek() == "[":
        parser.take("[")
        if parser.peek() != "]":
            while True:
                _discard(parser, depth + 1)
                if parser.peek() == "]":
                    break
                parser.take(",")
        parser.take("]")
    else:
        return parser.value()
    return None


class LegacyFeedback:
    def __init__(self, path):
        self.path = Path(path)

    def metadata(self):
        result = {}
        handle, parser = _stream(self.path)
        with handle:
            for key in parser.members():
                if key in ARRAYS:
                    for _ in _elements(parser):
                        pass
                else:
                    result[key] = parser.value()
            if parser.peek():
                raise ValueError("FEEDBACK_TRAILING_CONTENT")
        return result

    def iter_feedback_records(self, *, on_metadata=None):
        found = False
        handle, parser = _stream(self.path)
        with handle:
            for key in parser.members():
                if key == "feedback_records":
                    found = True
                    for row in _elements(parser):
                        if not isinstance(row, dict):
                            raise ValueError("FEEDBACK_RECORD_NOT_AN_OBJECT")
                        yield row
                else:
                    value = _discard(parser)
                    if on_metadata is not None:
                        on_metadata(key, value)
            if parser.peek():
                raise ValueError("FEEDBACK_TRAILING_CONTENT")
        if not found:
            raise ValueError("FEEDBACK_RECORDS_ABSENT")

    def iter_section(self, name):
        handle, parser = _stream(self.path)
        with handle:
            for key in parser.members():
                if key == name:
                    if parser.peek() == "[":
                        yield from _elements(parser)
                    else:
                        yield parser.value()
                else:
                    _discard(parser)
            if parser.peek():
                raise ValueError("FEEDBACK_TRAILING_CONTENT")

    def iter_canonical_bytes(self, include_identity=True):
        metadata = self.metadata()
        keys = sorted(set(metadata) | ARRAYS)
        yield b"{"
        first = True
        for key in keys:
            if key == "artifact_identity" and not include_identity:
                continue
            if not first:
                yield b","
            first = False
            yield canonical(key) + b":"
            if key in ARRAYS:
                yield b"["
                for index, item in enumerate(self.iter_section(key)):
                    if index:
                        yield b","
                    yield canonical(item)
                yield b"]"
            else:
                yield canonical(metadata[key])
        yield b"}"

    def closure(self):
        return {str(self.path.resolve()): _sha(self.path)}

    def verify(self, scope="full"):
        if scope not in {"requested", "full"}:
            raise ValueError("FEEDBACK_VERIFICATION_SCOPE")
        before = self.closure()
        if scope == "full" and self.metadata().get("artifact_identity") is not None:
            digest = hashlib.sha256()
            for block in self.iter_canonical_bytes(False):
                digest.update(block)
            if self.metadata().get("artifact_identity") != PREFIX + digest.hexdigest():
                raise ValueError("FEEDBACK_LOGICAL_IDENTITY_MISMATCH")
        else:
            for _ in self.iter_feedback_records():
                pass
        if self.closure() != before:
            raise ValueError("FEEDBACK_SOURCE_CHANGED_DURING_USE")
        return {"scope": scope, "closure": before}


class ObjectStore:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.verified = {}
        self.external_verified = {}
        self._handles = {}

    def read_slice(self, path, offset, length):
        """Bounded positional read through a small handle LRU (no reopen per row)."""
        key = str(path)
        handle = self._handles.pop(key, None)
        if handle is None:
            if len(self._handles) >= 8:
                oldest = next(iter(self._handles))
                self._handles.pop(oldest).close()
            handle = open(path, "rb")
        self._handles[key] = handle
        handle.seek(offset)
        return handle.read(length)

    def close(self):
        for handle in self._handles.values():
            handle.close()
        self._handles.clear()

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    def object_path(self, digest):
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("FEEDBACK_OBJECT_DIGEST_INVALID")
        return self.path / "sha256" / digest[:2] / digest

    def put(self, data):
        digest = hashlib.sha256(data).hexdigest()
        _seal(self.object_path(digest), data)
        return {"sha256": digest, "size": len(data)}

    def check(self, reference):
        path = self.object_path(reference["sha256"])
        stat = path.stat()
        signature = (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
        if self.verified.get(reference["sha256"]) != signature:
            if stat.st_size != reference["size"] or _sha(path) != reference["sha256"]:
                raise ValueError("FEEDBACK_OBJECT_INTEGRITY")
            self.verified[reference["sha256"]] = signature
        elif stat.st_size != reference["size"]:
            raise ValueError("FEEDBACK_OBJECT_INTEGRITY")
        return path

    def get(self, reference):
        return _load(self.check(reference).read_bytes())


def _reference(path, relative_to):
    return {"path": os.path.relpath(path, relative_to).replace("\\", "/"),
            "sha256": _sha(path), "size": Path(path).stat().st_size}


def _check_reference(reference, relative_to):
    path = (Path(relative_to) / reference["path"]).resolve()
    if any(part in {"_partitions", "_settled_store"} for part in path.parts):
        raise ValueError("FEEDBACK_CACHE_REFERENCE_FORBIDDEN")
    if path.stat().st_size != reference["size"] or _sha(path) != reference["sha256"]:
        raise ValueError("FEEDBACK_PARENT_INTEGRITY")
    return path


def _legacy_index(path, store):
    """Additive offset index; the sealed full file is read, never rewritten."""
    path = Path(path)
    before = _reference(path, store.path)
    completion = _load(path.with_name(path.name + ".complete.json").read_bytes())
    if (completion.get("contract_version") != "prospective_feedback_completion/v1"
            or completion.get("artifact_size") != before["size"]
            or completion.get("artifact_raw_sha256") != before["sha256"]):
        raise ValueError("FEEDBACK_BASE_NOT_SEALED")
    entries, occurrences = [], Counter()
    handle, parser = _stream(path)
    with handle:
        for key in parser.members():
            if key != "feedback_records":
                _discard(parser)
                continue
            parser.take("[")
            if parser.peek() != "]":
                while True:
                    parser.peek()
                    start = handle.tell() - len(parser.buffer[parser.position:].encode("utf-8"))
                    row = parser.value()
                    end = handle.tell() - len(parser.buffer[parser.position:].encode("utf-8"))
                    entries.append([locator(row, occurrences), hashlib.sha256(canonical(row)).hexdigest(),
                                    {"base": before, "offset": start, "length": end - start}])
                    if parser.peek() == "]":
                        break
                    parser.take(",")
            parser.take("]")
        if parser.peek():
            raise ValueError("FEEDBACK_TRAILING_CONTENT")
    if _reference(path, store.path) != before:
        raise ValueError("FEEDBACK_SOURCE_CHANGED_DURING_USE")
    index = {"contract_version": "prospective_feedback_base_index/v1", "base": before, "entries": entries}
    # The index lives only in the content-addressed store; sealed session directories gain no files.
    ref = store.put(canonical(index))
    return entries, before, ref


class PublishedFeedback:
    def __init__(self, path, *, seen=None, unsealed=False):
        self.path = Path(path).resolve()
        self.manifest = _load(self.path.read_bytes())
        self.physical_sha = _sha(self.path)
        m = self.manifest
        if m.get("contract_version") != PUBLICATION or m.get("semantic_contract") != SEMANTIC or m.get("recipe") != RECIPE:
            raise ValueError("FEEDBACK_PUBLICATION_CONTRACT")
        seen = set() if seen is None else set(seen)
        if self.path in seen:
            raise ValueError("FEEDBACK_PARENT_CYCLE")
        seen.add(self.path)
        self.store = ObjectStore(self.path.parent / m["store"])
        if self.store.path.name != STORE:
            raise ValueError("FEEDBACK_OBJECT_STORE_INVALID")
        self.parent = None
        if m.get("parent"):
            parent_path = _check_reference(m["parent"], self.path.parent)
            self.parent = open_feedback(parent_path, _seen=seen)
        self._entries = None
        self.completion_sha = None
        if not unsealed:
            completion_bytes = self.path.with_name(self.path.name + ".complete.json").read_bytes()
            self.completion_sha = hashlib.sha256(completion_bytes).hexdigest()
            completion = _load(completion_bytes)
            if (completion.get("contract_version") != COMPLETION
                    or completion.get("artifact_raw_sha256") != self.physical_sha
                    or completion.get("artifact_size") != self.path.stat().st_size
                    or any(completion.get(k) != m.get(k) for k in
                           ("artifact_identity", "logical_size", "logical_raw_sha256", "record_count"))):
                raise ValueError("FEEDBACK_COMPLETION_INTEGRITY")

    def iter_entries(self):
        count, seen = 0, set()
        for page in self.manifest["index_pages"]:
            for entry in self.store.get(page):
                if entry[0] in seen:
                    raise ValueError("FEEDBACK_INDEX_COUNT_OR_DUPLICATE")
                seen.add(entry[0])
                count += 1
                yield entry
        if count != self.manifest["record_count"]:
            raise ValueError("FEEDBACK_INDEX_COUNT_OR_DUPLICATE")

    def entries(self):
        if self._entries is None:
            self._entries = list(self.iter_entries())
        return self._entries

    def _row_bytes(self, entry):
        key, digest, ref = entry
        if (type(ref.get("offset")) is not int or ref["offset"] < 0
                or type(ref.get("length")) is not int or not 0 < ref["length"] <= 16 * 1024 * 1024
                or ("base" in ref) == ("object" in ref)):
            raise ValueError("FEEDBACK_ROW_OFFSET_INVALID")
        if "base" in ref:
            path = (self.store.path / ref["base"]["path"]).resolve()
            stat = path.stat()
            signature = (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
            cache_key = (str(path), ref["base"]["sha256"])
            if self.store.external_verified.get(cache_key) != signature:
                path = _check_reference(ref["base"], self.store.path)
                self.store.external_verified[cache_key] = signature
            source_size = stat.st_size
        else:
            path = self.store.check(ref["object"])
            source_size = ref["object"]["size"]
        # The checks above already established the source size. A subsequent
        # short read or row digest mismatch still fails the integrity check.
        if ref["offset"] + ref["length"] > source_size:
            raise ValueError("FEEDBACK_ROW_OFFSET_INVALID")
        raw = self.store.read_slice(path, ref["offset"], ref["length"])
        if len(raw) != ref["length"]:
            raise ValueError("FEEDBACK_ROW_OFFSET_INVALID")
        if hashlib.sha256(raw).hexdigest() == digest:
            return raw  # already the exact canonical bytes the digest binds
        row = _load(raw)  # non-canonical (pretty legacy) slice: prove by re-canonicalising
        data = canonical(row) if isinstance(row, dict) else b""
        if not isinstance(row, dict) or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("FEEDBACK_ROW_INTEGRITY")
        return data

    def _row(self, entry):
        return _load(self._row_bytes(entry))

    def metadata(self):
        stored = self.store.get(self.manifest["sections"])
        if stored.get("recipe") != RECIPE:
            raise ValueError("FEEDBACK_SECTION_RECIPE")
        values = stored["values"]
        for key, recipe in stored["row_sections"].items():
            if key != "required_ticker_cases":
                raise ValueError("FEEDBACK_SECTION_RECIPE")
            values[key] = {ticker: [self._row(self.entries()[item[1]]) if item[0] == "row" else item[1]
                                     for item in items] for ticker, items in recipe.items()}
        return {**values, "artifact_identity": self.manifest["artifact_identity"]}

    def iter_feedback_records(self, *, on_metadata=None):
        before = self.closure()
        self._verify_delta()
        if on_metadata:
            for key, value in self.metadata().items():
                on_metadata(key, value if not isinstance(value, (dict, list)) else None)
        occurrences = Counter()
        for entry in self.entries():
            row = self._row(entry)
            if locator(row, occurrences) != entry[0]:
                raise ValueError("FEEDBACK_ROW_LOCATOR_MISMATCH")
            yield row
        if self.closure() != before:
            raise ValueError("FEEDBACK_SOURCE_CHANGED_DURING_USE")

    def iter_section(self, name):
        if name == "feedback_records":
            yield from self.iter_feedback_records()
        elif name == "trigger_invalidation_outcomes":
            for row in self.iter_feedback_records():
                yield row["trigger_invalidation_outcome"] | {"feedback_identity": row["feedback_identity"], "ticker": row["ticker"]}
        else:
            value = self.metadata()[name]
            yield from value if isinstance(value, list) else [value]

    def iter_canonical_bytes(self, include_identity=True):
        before = self.closure()
        self._verify_delta()
        metadata = self.metadata()
        yield from _canonical_stream(metadata, self.entries(), self._row_bytes, include_identity)
        if self.closure() != before:
            raise ValueError("FEEDBACK_SOURCE_CHANGED_DURING_USE")

    def closure(self, *, transitive=False):
        result = {str(self.path): _sha(self.path)}
        if result[str(self.path)] != self.physical_sha:
            raise ValueError("FEEDBACK_SOURCE_CHANGED_DURING_USE")
        if self.completion_sha is not None:
            completion_path = self.path.with_name(self.path.name + ".complete.json")
            result[str(completion_path)] = _sha(completion_path)
            if result[str(completion_path)] != self.completion_sha:
                raise ValueError("FEEDBACK_SOURCE_CHANGED_DURING_USE")
        refs = [self.manifest["sections"], self.manifest["delta"], *self.manifest["index_pages"]]
        if self.manifest.get("base_index"):
            refs.append(self.manifest["base_index"])
        bases = {}
        object_refs = {ref["sha256"]: ref for ref in refs}
        for entry in self.iter_entries():
            ref = entry[2]
            if "base" in ref:
                bases[ref["base"]["path"]] = ref["base"]
            else:
                object_refs[ref["object"]["sha256"]] = ref["object"]
        for ref in bases.values():
            path = _check_reference(ref, self.store.path)
            result[str(path)] = ref["sha256"]
        for ref in object_refs.values():
            self.store.verified.pop(ref["sha256"], None)
            result[str(self.store.check(ref))] = ref["sha256"]
        if self.parent:
            if transitive:
                if isinstance(self.parent, PublishedFeedback):
                    result.update(self.parent.closure(transitive=True))
                else:
                    result.update(self.parent.closure())
            else:
                ancestor = self.parent
                while isinstance(ancestor, PublishedFeedback):
                    actual = _sha(ancestor.path)
                    if actual != ancestor.physical_sha:
                        raise ValueError("FEEDBACK_PARENT_INTEGRITY")
                    result[str(ancestor.path)] = actual
                    ancestor = ancestor.parent
        return result

    def _verify_delta(self):
        delta = self.store.get(self.manifest["delta"])
        expected_parent = (self.manifest.get("parent") or {}).get("sha256")
        if delta.get("contract_version") != DELTA or delta.get("parent_sha256") != expected_parent:
            raise ValueError("FEEDBACK_DELTA_PARENT_MISMATCH")
        if isinstance(self.parent, PublishedFeedback):
            prior = {e[0]: e for e in self.parent.iter_entries()}
        elif self.parent:
            index = self.store.get(self.manifest["base_index"])
            if index["base"]["sha256"] != expected_parent:
                raise ValueError("FEEDBACK_BASE_PARENT_MISMATCH")
            prior = {e[0]: e for e in index["entries"]}
        else:
            prior = {}
        current = {e[0]: e for e in self.iter_entries()}
        expected = {key for key in prior.keys() | current.keys() if prior.get(key) != current.get(key)}
        operations = delta["operations"]
        if dict(Counter(op["operation"] for op in operations)) != self.manifest["operation_counts"]:
            raise ValueError("FEEDBACK_DELTA_OPERATION_COUNT")
        if len({op["locator"] for op in operations}) != len(operations) or {op["locator"] for op in operations} != expected:
            raise ValueError("FEEDBACK_DELTA_COMPLETENESS")
        for op in operations:
            key = op["locator"]
            if op.get("predecessor") != (prior[key][1] if key in prior else None):
                raise ValueError("FEEDBACK_DELTA_PREDECESSOR")
            if key in current:
                if op.get("operation") != "upsert" or op.get("entry") != current[key]:
                    raise ValueError("FEEDBACK_DELTA_UPSERT")
            elif op.get("operation") != "remove":
                raise ValueError("FEEDBACK_DELTA_REMOVAL")

    def verify(self, scope="full", *, _transitive=True):
        if scope not in {"requested", "full"}:
            raise ValueError("FEEDBACK_VERIFICATION_SCOPE")
        before = self.closure(transitive=scope == "full" and _transitive)
        self._verify_delta()
        if scope == "full":
            metadata = self.metadata()
            logical, raw, size = _identity_and_raw(
                _canonical_stream(metadata, self.entries(), self._row_bytes, False),
                self.manifest["artifact_identity"], metadata)
            if PREFIX + logical != self.manifest["artifact_identity"]:
                raise ValueError("FEEDBACK_LOGICAL_IDENTITY_MISMATCH")
            if size != self.manifest["logical_size"] or raw != self.manifest["logical_raw_sha256"]:
                raise ValueError("FEEDBACK_LOGICAL_BYTES_MISMATCH")
            if _transitive:
                ancestor = self.parent
                while isinstance(ancestor, PublishedFeedback):
                    ancestor._verify_delta()
                    ancestor = ancestor.parent
        if self.closure(transitive=scope == "full" and _transitive) != before:
            raise ValueError("FEEDBACK_SOURCE_CHANGED_DURING_USE")
        return {"scope": scope, "closure": before}


def _canonical_stream(metadata, entries, row_bytes, include_identity):
    """Canonical full view: one verified pass over row bytes; trigger projections replayed from memory."""
    triggers = []
    yield b"{"
    first = True
    for key in sorted(set(metadata) | ARRAYS):
        if key == "artifact_identity" and not include_identity:
            continue
        if not first:
            yield b","
        first = False
        yield canonical(key) + b":"
        if key == "feedback_records":
            yield b"["
            for index, entry in enumerate(entries):
                data = row_bytes(entry)
                if index:
                    yield b","
                yield data
                row = _load(data)
                triggers.append(canonical(row["trigger_invalidation_outcome"]
                                          | {"feedback_identity": row["feedback_identity"], "ticker": row["ticker"]}))
            yield b"]"
        elif key == "trigger_invalidation_outcomes":
            if len(triggers) != len(entries):
                raise ValueError("FEEDBACK_SECTION_ORDER")
            yield b"["
            for index, data in enumerate(triggers):
                if index:
                    yield b","
                yield data
            yield b"]"
            triggers = []
        else:
            yield canonical(metadata[key])
    yield b"}"


def _identity_and_raw(logical_blocks, identity, metadata):
    """Hash the logical view and, when artifact_identity is the first sorted member, the raw view too."""
    keys = sorted((set(metadata) | ARRAYS) - {"artifact_identity"})
    if not keys or keys[0] <= "artifact_identity":
        raise ValueError("FEEDBACK_SECTION_ORDER")
    logical, raw, size, first = hashlib.sha256(), hashlib.sha256(), 0, True
    for block in logical_blocks:
        logical.update(block)
        if first:
            if not block.startswith(b"{"):
                raise ValueError("FEEDBACK_SECTION_ORDER")
            head = b"{" + canonical("artifact_identity") + b":" + canonical(identity) + b","
            raw.update(head)
            size += len(head)
            block = block[1:]
            first = False
        raw.update(block)
        size += len(block)
    return logical.hexdigest(), raw.hexdigest(), size


def open_feedback(path, *, _seen=None, _unsealed=False):
    path = Path(path)
    # Bounded detection even when the first legacy member is a very large array.
    with path.open("rb") as source:
        prefix = source.read(512)
    if prefix.startswith(b'{"contract_version":"' + PUBLICATION.encode() + b'"'):
        return PublishedFeedback(path, seen=_seen, unsealed=_unsealed)
    return LegacyFeedback(path)


def publish_feedback(output, *, rows, sections, store_root, parent=None, input_digest=None,
                     code_digest=None, inputs_summary=None, session=None, stage="POST_HANDOFF",
                     segment_proofs=None, row_partitions=None, boundary_hook=None):
    """Publish from repeatable qualified rows, under the caller's publication lease.

    Only changed rows enter bounded packs. Ordered pages retain unchanged references.
    The optional hook is an offline crash-injection seam, never a recovery launcher.
    """
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    store = ObjectStore(store_root)
    parent_reader = open_feedback(parent) if parent else None
    parent_ref = _reference(parent, output.parent) if parent else None
    base_index = None
    if isinstance(parent_reader, PublishedFeedback):
        parent_reader.verify("requested")
        prior_entries = parent_reader.entries()
    elif parent_reader:
        # _legacy_index binds the sealed completion (size + raw sha) and parses every row once.
        prior_entries, _, base_index = _legacy_index(parent, store)
    else:
        prior_entries = []
    prior = {e[0]: e for e in prior_entries}
    entries, operations, pending, pack = [], [], [], bytearray()
    occurrences = Counter()

    def flush():
        if not pending:
            return
        ref = store.put(bytes(pack))
        for entry in pending:
            entry[2]["object"] = ref
        pack.clear()
        pending.clear()

    def work_items():
        previous_segments = {}
        if isinstance(parent_reader, PublishedFeedback):
            offset = 0
            for proof in parent_reader.manifest.get("segment_proofs", []):
                count = proof["row_count"]
                previous_segments[proof["session"]] = (proof, prior_entries[offset:offset + count])
                offset += count
            if previous_segments and offset != len(prior_entries):
                raise ValueError("FEEDBACK_SEGMENT_COUNT_MISMATCH")
        if row_partitions is None:
            for row in rows():
                yield row, None
        else:
            for proof, selected_rows in row_partitions:
                old = previous_segments.get(proof["session"])
                if old is not None and old[0] == proof:
                    for entry in old[1]:
                        yield None, entry
                else:
                    for row in selected_rows():
                        yield row, None

    for row, reused in work_items():
        if reused is not None:
            entries.append(reused)
            continue
        key = locator(row, occurrences)
        data = canonical(row)
        digest = hashlib.sha256(data).hexdigest()
        old = prior.get(key)
        if old and old[1] == digest:
            entry = old
        else:
            entry = [key, digest, {"offset": len(pack), "length": len(data)}]
            pending.append(entry)
            pack.extend(data + b"\n")
            operations.append({"operation": "upsert", "locator": key,
                               "predecessor": old[1] if old else None, "entry": entry})
        entries.append(entry)
        if len(pack) >= 4 * 1024 * 1024:
            flush()
    flush()
    keys = {e[0] for e in entries}
    for key, entry in prior.items():
        if key not in keys:
            operations.append({"operation": "remove", "locator": key, "predecessor": entry[1]})
    values = dict(sections)
    row_sections = {}
    if "required_ticker_cases" in values:
        by_digest = {entry[1]: position for position, entry in enumerate(entries)}
        recipe = {}
        for ticker, cases in values.pop("required_ticker_cases").items():
            recipe[ticker] = []
            for case in cases:
                position = by_digest.get(hashlib.sha256(canonical(case)).hexdigest())
                recipe[ticker].append(["row", position] if position is not None else ["value", case])
        row_sections["required_ticker_cases"] = recipe
    sections_ref = store.put(canonical({"recipe": RECIPE, "values": values, "row_sections": row_sections}))
    pages = [store.put(canonical(entries[i:i + 256])) for i in range(0, len(entries), 256)]
    manifest = {"contract_version": PUBLICATION, "semantic_contract": SEMANTIC, "recipe": RECIPE,
                "session": session, "stage": stage,
                "store": os.path.relpath(store.path, output.parent).replace("\\", "/"),
                "parent": parent_ref, "base_index": base_index, "record_count": len(entries),
                "operation_counts": dict(Counter(op["operation"] for op in operations)),
                "index_pages": pages, "sections": sections_ref, "segment_proofs": segment_proofs or [],
                "delta": store.put(canonical({"contract_version": DELTA,
                    "parent_sha256": parent_ref["sha256"] if parent_ref else None, "operations": operations})),
                "input_digest": input_digest, "code_digest": code_digest, "inputs_summary": inputs_summary or {}}
    # Build the virtual view before exposing the manifest; no full artifact spool.
    view = object.__new__(PublishedFeedback)
    view.path, view.manifest, view.store, view.parent, view._entries = output, manifest, store, parent_reader, entries
    # No source manifest exists yet; canonical reconstruction uses verified row refs.
    # The logical stream is spooled to a temporary file in the store so the raw view (identity
    # member first) is hashed from a sequential read instead of a second verified row pass.
    metadata = dict(sections)
    spool_fd, spool = tempfile.mkstemp(prefix=".feedback-view-", dir=store.path)
    try:
        logical = hashlib.sha256()
        # Feedback rows are often larger than the default file buffer. Batch
        # sequential writes at the same granularity used for the hash replay.
        with os.fdopen(spool_fd, "wb", buffering=1 << 22) as out:
            for block in _canonical_stream(metadata, entries, view._row_bytes, False):
                logical.update(block)
                out.write(block)
        manifest["artifact_identity"] = PREFIX + logical.hexdigest()

        def spooled():
            with open(spool, "rb") as source:
                for block in iter(lambda: source.read(1 << 22), b""):
                    yield block
        relogical, raw, size = _identity_and_raw(spooled(), manifest["artifact_identity"], metadata)
        if relogical != logical.hexdigest():
            raise ValueError("FEEDBACK_LOGICAL_IDENTITY_MISMATCH")
    finally:
        Path(spool).unlink(missing_ok=True)
    manifest["logical_size"], manifest["logical_raw_sha256"] = size, raw
    if boundary_hook:
        boundary_hook("objects")
    # Contract first makes dispatch bounded and unambiguous; other members canonical.
    manifest_bytes = b'{"contract_version":' + canonical(PUBLICATION) + b"," + canonical({k: v for k, v in manifest.items() if k != "contract_version"})[1:]
    _seal(output, manifest_bytes)
    if boundary_hook:
        boundary_hook("manifest")
    opened = open_feedback(output, _unsealed=True)
    # Read-back: every referenced object re-hashed and the delta proven complete; the logical
    # identity above was computed from exactly these verified objects.
    opened.verify("requested", _transitive=False)
    if opened.entries() != entries:
        raise ValueError("FEEDBACK_INDEX_COUNT_OR_DUPLICATE")
    opened.store.close()
    completion = {"contract_version": COMPLETION, "artifact_identity": manifest["artifact_identity"],
                  "artifact_size": len(manifest_bytes), "artifact_raw_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                  "logical_size": size, "logical_raw_sha256": raw, "record_count": len(entries),
                  "input_digest": input_digest, "code_digest": code_digest, "inputs_summary": inputs_summary or {}}
    _seal(output.with_name(output.name + ".complete.json"), canonical(completion))
    if boundary_hook:
        boundary_hook("completion")
    return completion
