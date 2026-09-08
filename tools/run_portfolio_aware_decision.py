"""Materialize a portfolio_aware_investment_decision/v1 artifact from a session's
retained integrated_investment_decision_product/v1 artifact plus the local private
portfolio state.

Reads the private portfolio snapshot only through `private_portfolio_context.
portfolio_status()` (never opens or re-parses the workbook itself) -- if no
workbook has ever been imported, this tool still runs and produces a well-formed
`NOT_EVALUATED` artifact for every ticker rather than failing. No network call, no
Daily run, no Dashboard/AI-handoff publication.

Optional `--portfolio-snapshot <path.json>` substitutes a SYNTHETIC snapshot for
research/demonstration instead of the local private import (this is how the
program's own isolated demonstration tests exercise the module -- see
tests/test_portfolio_aware_investment_decision_20260908_demonstration.py). Never
point this flag at a real owner workbook export outside `.stocklookup/scratch/` or
equivalent test-only storage.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import private_portfolio_context as ppc  # noqa: E402
import portfolio_aware_investment_decision as pad  # noqa: E402
from daily_session_level2_package import session_artifact_paths  # noqa: E402


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, help="Session date, e.g. 2026-09-08.")
    parser.add_argument("--runtime-root", type=Path, default=ROOT, help="Root containing operations-review/.")
    parser.add_argument("--integrated-decision-artifact", type=Path, default=None,
                         help="Explicit path; defaults to the session's retained integrated_investment_decision_product artifact.")
    parser.add_argument("--portfolio-snapshot", type=Path, default=None,
                         help="SYNTHETIC portfolio_snapshot/v1 JSON for research/demonstration only; "
                              "defaults to the local private import via private_portfolio_context.portfolio_status().")
    parser.add_argument("--prices", type=Path, default=None, help="Optional {ticker: price} JSON, public market data.")
    parser.add_argument("--sector-map", type=Path, default=None, help="Optional {ticker: sector} JSON, governed map.")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    if args.integrated_decision_artifact is not None:
        integrated_path = args.integrated_decision_artifact
    else:
        integrated_path = session_artifact_paths(args.runtime_root, args.session)["integrated_investment_decision_product"]
    integrated_artifact = load(integrated_path)

    if args.portfolio_snapshot is not None:
        portfolio_snapshot = load(args.portfolio_snapshot)
    else:
        status = ppc.portfolio_status()
        portfolio_snapshot = status.get("snapshot")  # None when status == "NOT_IMPORTED" -- honest OWNER_INPUT_NOT_PRESENT

    prices = load(args.prices) if args.prices is not None else None
    sector_map = load(args.sector_map) if args.sector_map is not None else None

    portfolio_state = pad.derive_portfolio_state(portfolio_snapshot=portfolio_snapshot, prices=prices, sector_by_ticker=sector_map)
    artifact = pad.build_artifact(
        session=args.session, requested_at="", portfolio_state=portfolio_state, integrated_decision_artifact=integrated_artifact,
    )

    output_path = args.output or (ROOT / "operations-review" / f"portfolio-aware-investment-decision-v1-{args.session.replace('-', '')}" / "portfolio_aware_investment_decision_artifact.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(artifact, sort_keys=True, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "artifact_identity": artifact["artifact_identity"],
        "portfolio_state_status": portfolio_state["status"],
        "coverage": artifact["coverage"],
        "output": str(output_path),
    }, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
