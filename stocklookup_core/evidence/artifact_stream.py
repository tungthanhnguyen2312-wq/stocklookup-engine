"""Bounded sorted-unique JSON verification; caller owns any sanitization policy."""
import hashlib
import json
from stocklookup_core.evidence.bounded_json import canonical_bytes, json_bytes


class ObjectStream:
    """Bounded stdlib JSON object reader; never materialize the records container."""
    def __init__(self, source, *, limit=16 * 1024 * 1024, sorted_required=True):
        # ``sorted_required=False`` is for projection-only readers that never hash canonical bytes;
        # duplicate keys are still rejected (fail closed) via the seen-set below.
        self.source, self.limit, self.sorted_required = source, limit, sorted_required
        self.buffer, self.position, self.eof = "", 0, False
        self.decoder = json.JSONDecoder()
        self.hint = 0  # characters of the last large member; sizes the next refill so a record is decoded ~once

    def fill(self, size=64 * 1024):
        self.buffer = self.buffer[self.position:]
        self.position = 0
        chunk = self.source.read(size)
        self.eof = not chunk
        self.buffer += chunk
        if len(self.buffer) > self.limit:
            raise ValueError("ACCEPTANCE_JSON_MEMBER_LIMIT")

    def peek(self):
        while True:
            while self.position < len(self.buffer) and self.buffer[self.position].isspace():
                self.position += 1
            if self.position < len(self.buffer):
                return self.buffer[self.position]
            if self.eof:
                return ""
            self.fill()

    def take(self, expected):
        if self.peek() != expected:
            raise ValueError("ACCEPTANCE_JSON_SYNTAX")
        self.position += 1

    def value(self):
        self.peek()
        # Refill is sized from the previous large member and doubles on failure, so a record is
        # re-scanned O(1) times instead of once per 64 KiB chunk.
        want = min(max(64 * 1024, int(self.hint * 1.25)), self.limit // 2)  # prefill never pushes a legal member over the limit
        target = min(max(256 * 1024, want), self.limit // 2)
        remaining = len(self.buffer) - self.position
        if remaining < want and not self.eof:
            self.fill(target - remaining)
        while True:
            try:
                value, end = self.decoder.raw_decode(self.buffer, self.position)
                # A numeric token at a chunk boundary might be only a prefix.
                numeric_prefix = isinstance(value, (int, float)) and end < len(self.buffer) and self.buffer[end] not in " \t\r\n,]}"
                if (end == len(self.buffer) or numeric_prefix) and not self.eof:
                    self.fill(want)
                    want = min(want * 2, self.limit)
                    continue
                if end - self.position > 4096:
                    self.hint = end - self.position
                self.position = end
                return value
            except json.JSONDecodeError:
                if self.eof:
                    raise
                room = self.limit - (len(self.buffer) - self.position)
                self.fill(min(want, room) if room > 0 else 1)
                want = min(want * 2, self.limit)

    def members(self):
        self.take("{")
        if self.peek() == "}":
            self.take("}")
            return
        previous = None
        seen = set() if not self.sorted_required else None
        while True:
            key = self.value()
            if self.sorted_required:
                if not isinstance(key, str) or previous is not None and key <= previous:
                    raise ValueError("ACCEPTANCE_OBJECT_NOT_SORTED_UNIQUE")
            else:
                if not isinstance(key, str) or key in seen:
                    raise ValueError("ACCEPTANCE_OBJECT_DUPLICATE_OR_NON_STRING_KEY")
                seen.add(key)
            previous = key
            self.take(":")
            yield key
            next_character = self.peek()
            if next_character == "}":
                self.take("}")
                return
            self.take(",")


def source_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def stream_artifact(path, *, excluded, on_record, sanitize=None):
    digest = hashlib.sha256()
    digest.update(b"{")
    metadata, first, count = {}, True, 0
    def encode(value):
        if sanitize is not None:
            for chunk in json_bytes(sanitize(value)):
                digest.update(chunk)
        else:
            # Same canonical bytes as retention._json_bytes (verified by test), without the pure-Python iterencode path.
            digest.update(canonical_bytes(value))
    with path.open(encoding="utf-8") as source:
        parser = ObjectStream(source)
        for key in parser.members():
            included = key not in excluded
            if included:
                if not first: digest.update(b",")
                first = False
                encode(key);digest.update(b":")
            if key == "records":
                if not included: raise ValueError("ACCEPTANCE_RECORDS_EXCLUDED")
                digest.update(b"{")
                record_first = True
                for ticker in parser.members():
                    row = parser.value()
                    if not record_first: digest.update(b",")
                    record_first = False
                    encode(ticker);digest.update(b":");encode(row)
                    on_record(ticker, row)
                    count += 1
                digest.update(b"}")
            else:
                value = parser.value()
                metadata[key] = value
                if included: encode(value)
        if parser.peek(): raise ValueError("ACCEPTANCE_TRAILING_JSON")
    digest.update(b"}")
    return metadata, digest.hexdigest(), count
