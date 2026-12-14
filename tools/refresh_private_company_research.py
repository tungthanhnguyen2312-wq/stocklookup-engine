"""Refresh company research on a LOCAL private dashboard after Daily."""
import argparse
import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stocklookup_core.decision.private_company_research_view import (
    build_company_research_view, write_company_research_view,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cards", "conditions", "desk", "private-dashboard"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--diagnostics", type=Path, default=None,
                        help="optional value_trap_research_diagnostics.json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        payload = build_company_research_view(args.cards, args.conditions, args.desk, args.diagnostics)
        result = write_company_research_view(payload, args.private_dashboard, dry_run=args.dry_run)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
