"""Read-only bounded replay of the IID serializer projection (one record at a time)."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from stocklookup_core.evidence.iid_record_references import (
    _REFERENCE_PATHS, _path_value, resolve_iid_record, sparse_iid_record,
)
from stocklookup_core.evidence.artifact_stream import ObjectStream


def pretty_bytes(value, depth=0):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return len(text.encode("utf-8")) + 2 * depth * text.count("\n")


def measure(path):
    before_records = after_records = count = mismatches = 0
    savings = Counter()
    # Reconstruct indent=2 serialized lengths, including unchanged envelope metadata.
    before_total = after_total = 2  # opening brace + newline
    top_count = 0
    with Path(path).open(encoding="utf-8") as source:
        parser = ObjectStream(source, sorted_required=False)
        for key in parser.members():
            if top_count:
                before_total += 2  # comma + newline
                after_total += 2
            prefix = 2 + len(json.dumps(key, ensure_ascii=False).encode("utf-8")) + 2
            before_total += prefix
            after_total += prefix
            top_count += 1
            if key != "records":
                size = pretty_bytes(parser.value(), 1)
                before_total += size
                after_total += size
                continue
            before_total += 2
            after_total += 2
            for ticker in parser.members():
                old = parser.value()
                new = sparse_iid_record(old)
                count += 1
                mismatches += resolve_iid_record(new) != old
                old_size, new_size = pretty_bytes(old, 2), pretty_bytes(new, 2)
                before_records += old_size
                after_records += new_size
                ticker_prefix = 4 + len(json.dumps(ticker, ensure_ascii=False).encode("utf-8")) + 2
                separator = 2 if count > 1 else 0
                before_total += ticker_prefix + separator + old_size
                after_total += ticker_prefix + separator + new_size
                for parts, _ in _REFERENCE_PATHS:
                    present, value = _path_value(old, parts)
                    if present:
                        _, projected = _path_value(new, parts)
                        savings["/".join(parts)] += pretty_bytes(value, 2 + len(parts)) - pretty_bytes(projected, 2 + len(parts))
            before_total += 4  # newline + two spaces + closing records brace
            after_total += 4
        if parser.peek():
            raise ValueError("TRAILING_JSON")
    before_total += 2  # newline + closing document brace
    after_total += 2
    actual = Path(path).stat().st_size
    # The production writer terminates its JSON with a newline.
    with Path(path).open("rb") as source:
        source.seek(-1, 2)
        trailing = source.read(1) == b"\n"
    before_total += int(trailing)
    after_total += int(trailing)
    if before_total != actual:
        raise ValueError(f"PRETTY_SERIALIZER_LENGTH_MISMATCH:{before_total}:{actual}")
    return {"records": count, "semantic_mismatches": mismatches,
            "bytes_before": actual, "bytes_after": after_total,
            "bytes_saved": actual - after_total, "per_path_bytes_saved": dict(savings),
            "new_capacity_measurement": False, "release_authority": "NOT_GRANTED"}


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("iid", type=Path)
    report = measure(args.parse_args().iid)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(bool(report["semantic_mismatches"]))
