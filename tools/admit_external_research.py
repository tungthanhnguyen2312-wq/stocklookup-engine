"""Offline admission of explicitly supplied AI-web result files into a private store."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.research import external_research_observations as research


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--provenance", type=Path, help="JSON filename -> conversation URL; never inferred")
    parser.add_argument("--pin-output", type=Path)
    parser.add_argument("--comparison-input", type=Path, help="Explicit prices/current_shares/official_events/owner_charter envelopes")
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--price-session", required=True)
    parser.add_argument("--report-output", required=True, type=Path)
    args = parser.parse_args()
    provenance = json.loads(args.provenance.read_bytes()) if args.provenance else {}
    files = sorted(args.input_dir.glob("*_RESULT_*.json"))
    if not files:
        parser.error("No *_RESULT_*.json files")
    target, manifest = research.write_snapshot([(p, provenance.get(p.name)) for p in files], args.output_root)
    pin = {"contract_version": research.CONTRACT, "relative_path": target.resolve().relative_to(ROOT).as_posix(),
           "rows_sha256": manifest["rows_sha256"], "manifest_sha256": research.sha((target / "manifest.json").read_bytes()),
           "first_eligible_session": args.price_session}
    if args.pin_output:
        args.pin_output.write_bytes(research.encoded(pin))
    rows = [json.loads(line) for line in (target / "rows.jsonl").read_bytes().splitlines()]
    comparison = json.loads(args.comparison_input.read_bytes()) if args.comparison_input else {}
    context = research.build_context(rows, snapshot_sha256=manifest["rows_sha256"], as_of=args.as_of,
                                    prices=comparison.get("prices"), price_session=args.price_session)
    reconciliation = research.reconcile_shares(rows, **{k: comparison[k] for k in
        ("current_shares", "official_events", "owner_charter") if k in comparison})
    args.report_output.parent.mkdir(parents=True, exist_ok=True)
    report = {"manifest": manifest, "forward_valuation": context["forward_valuation"],
              "share_reconciliation": reconciliation, "comparison_input_sha256":
              research.sha(args.comparison_input.read_bytes()) if args.comparison_input else None}
    args.report_output.write_bytes(research.encoded(report))
    (args.report_output.parent / research.SIDECAR).write_bytes(research.encoded(context))
    print(json.dumps({"snapshot": pin, "counts": manifest["counts_by_schema"],
                      "rejected": len(manifest["rejected"]), "context_bytes": len(research.encoded(context))}))


if __name__ == "__main__":
    main()
