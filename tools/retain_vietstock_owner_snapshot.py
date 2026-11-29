"""Retain a verified Owner export snapshot. No acquisition or runtime writes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.valuation.provider_research_valuation import verify_owner_snapshot


def retain(normalized_dir: Path, retained_root: Path, pin: dict) -> Path:
    verify_owner_snapshot(normalized_dir, pin)
    relative = "operations-review/vietstock-owner-research-v1/" + pin["rows_sha256"]
    if pin.get("relative_path") != relative:
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    target = retained_root / relative
    if not target.resolve().is_relative_to(retained_root.resolve()):
        raise ValueError("V_OWNER_SNAPSHOT_PATH_INVALID")
    payloads = {name: (normalized_dir / name).read_bytes() for name in
                ("manifest.json", "observations.jsonl", "research_facts.jsonl")}
    # Validate all destinations first; never overwrite retained bytes.
    for name, raw in payloads.items():
        if (target / name).exists() and (target / name).read_bytes() != raw:
            raise ValueError("IMMUTABLE_OUTPUT_CONFLICT:" + name)
    target.mkdir(parents=True, exist_ok=True)
    for name, raw in payloads.items():
        if not (target / name).exists():
            with (target / name).open("xb") as stream:
                stream.write(raw)
    verify_owner_snapshot(target, pin)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--normalized-dir", required=True, type=Path)
    parser.add_argument("--retained-root", required=True, type=Path)
    parser.add_argument("--pin", type=Path, default=ROOT / "config/vietstock_owner_research_snapshot.json")
    args = parser.parse_args()
    target = retain(args.normalized_dir, args.retained_root, json.loads(args.pin.read_bytes()))
    print(json.dumps({"status": "VERIFIED_RETAINED", "relative_path": target.relative_to(args.retained_root).as_posix()}))


if __name__ == "__main__":
    main()
