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

OUTPUT LOCATION -- CRITICAL: this artifact can carry real owner holdings, cash, NAV,
and margin figures. It is written under `pad.default_private_output_root()`
(`%USERPROFILE%\\.stocklookup\\portfolio\\portfolio_aware_decisions\\`) by default,
never under this repository's `operations-review/` (which is force-tracked for many
existing files despite being gitignored -- not the approved private boundary) or any
other tracked path. `--output` may still redirect explicitly, but the caller then owns
keeping that path outside Git/operations-review/Dashboard/AI-handoff.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import exchange_industry_classification as industry_classification  # noqa: E402
import financial_v2_current_input_authority as fv2_authority  # noqa: E402
import private_portfolio_context as ppc  # noqa: E402
import portfolio_aware_investment_decision as pad  # noqa: E402
from daily_session_level2_package import session_artifact_paths  # noqa: E402


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_governed_sector_snapshot(runtime_root: Path) -> dict | None:
    """Reuse Financial V2's own pinned, non-mtime input authority for the governed
    exchange industry-classification snapshot -- never a second sector-classification
    engine, never a filesystem-latest scan."""
    try:
        authority = fv2_authority.resolve(runtime_root)
    except fv2_authority.FinancialV2InputAuthorityError:
        return None
    if not authority.industry_snapshot_path.is_file():
        return None
    return industry_classification.load_snapshot(authority.industry_snapshot_path)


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
    parser.add_argument("--sector-map", type=Path, default=None,
                         help="Optional explicit {ticker: sector} JSON, governed map; takes precedence over "
                              "--use-financial-v2-sector-snapshot for any ticker it names.")
    parser.add_argument("--use-financial-v2-sector-snapshot", action="store_true",
                         help="Resolve missing sectors from this session's already-existing Financial V2 "
                              "exchange_industry_classification snapshot (reused, not recomputed) instead of "
                              "leaving them NOT_EVALUATED_MISSING_SECTOR.")
    parser.add_argument("--output", type=Path, default=None,
                         help="Defaults under the approved private boundary "
                              "(%%USERPROFILE%%\\.stocklookup\\portfolio\\portfolio_aware_decisions\\); "
                              "never operations-review/ or any tracked path.")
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
    governed_sector_snapshot = _load_governed_sector_snapshot(args.runtime_root) if args.use_financial_v2_sector_snapshot else None

    portfolio_state = pad.derive_portfolio_state(
        portfolio_snapshot=portfolio_snapshot, prices=prices, sector_by_ticker=sector_map,
        governed_sector_snapshot=governed_sector_snapshot,
    )
    artifact = pad.build_artifact(
        session=args.session, requested_at="", portfolio_state=portfolio_state, integrated_decision_artifact=integrated_artifact,
    )

    output_path = args.output or (pad.default_private_output_root() / f"{args.session}_portfolio_aware_investment_decision_artifact.json")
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
