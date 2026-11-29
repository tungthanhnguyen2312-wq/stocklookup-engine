"""Import manually downloaded Vietstock exports, offline and private only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.financial.vietstock_owner_export_import import import_exports


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="XLSX files or landing directories")
    parser.add_argument("--output-root", type=Path, default=ROOT / "data-landing/vietstock-owner-exports/normalized")
    args = parser.parse_args()
    paths = sorted({file for path in args.inputs for file in (path.glob("*.xlsx") if path.is_dir() else [path])})
    if not paths:
        parser.error("NO_XLSX_INPUTS")
    try:
        manifests = import_exports(paths, args.output_root)
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps({"imports": manifests}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
