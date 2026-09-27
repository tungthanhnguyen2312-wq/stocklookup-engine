"""HISTORICAL_BACKFILL runner: deterministic analysis of one already-completed session from retained,
verified RECOVERY_REPLAY evidence.

    RECOVERY_REPLAY (isolated, forensic, publication-forbidden)
        -> recovered evidence
        -> qualification boundary (every raw byte / journal / chain / identity re-verified, the
           recovery artifacts rebuilt byte-identically)
        -> HISTORICAL_BACKFILL analysis + local session artifacts

This is NOT a Daily and NOT a production entrypoint. It never calls a provider, never runs the
canonical Daily, never writes the producer checkout, a production runtime, the Dashboard, the AI
handoff repository or any current/latest pointer, and it can never satisfy M1 live acceptance.
The target session is always explicit and is kept separate from the execution time.

Reruns are idempotent: identical canonical content keeps the retained files byte-for-byte; different
content fails closed (``IMMUTABLE_BACKFILL_CONFLICT``).

Exit codes: 0 = written or unchanged; 2 = refused (roots, evidence integrity, conflict).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import historical_backfill_delivery as delivery  # noqa: E402
import historical_backfill_market_analysis as analysis  # noqa: E402
import recovery_replay as rr  # noqa: E402


def main(argv: Sequence[str] | None = None, *, production_roots: Sequence[Path] | None = None,
         now_iso: Callable[[], str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target-session", required=True)
    ap.add_argument("--recovery-root", required=True, help="root holding output/, runtime/, state/ of a COMPLETE recovery")
    ap.add_argument("--out-root", required=True, help="isolated local root for backfill artifacts")
    args = ap.parse_args(argv)
    try:
        recovery_root = rr.assert_isolated_roots({"recovery_root": args.recovery_root},
                                                 production_roots=production_roots)["recovery_root"]
        # The retained recovery evidence is read-only: the backfill root may not overlap it.
        out = rr.assert_isolated_roots({"historical_backfill_out": args.out_root}, production_roots=production_roots,
                                       read_only_roots=[recovery_root])["historical_backfill_out"]
        built = analysis.build_analysis(code_root=ROOT, recovery_root=recovery_root,
                                        target_session=args.target_session,
                                        generated_at=now_iso() if now_iso else None)
        written = analysis.write_outputs(out / "analysis", built)
        delivered = delivery.deliver(out / "analysis", recovery_root, out / "session")
    except (rr.RecoveryIsolationError, analysis.EvidenceIntegrityError, analysis.ImmutableBackfillConflict, ValueError) as exc:
        print(json.dumps({"status": "REFUSED", "execution_mode": "HISTORICAL_BACKFILL", "reason": f"{type(exc).__name__}:{exc}"}))
        return 2
    print(json.dumps({
        "status": "OK", "execution_mode": "HISTORICAL_BACKFILL", "target_session": built["result"]["target_session"],
        "analysis_status": written["status"],
        "canonical_content_sha256": written["result"]["canonical_content_sha256"],
        "input_manifest_identity": written["manifest"]["manifest_identity"],
        "session_artifacts": delivered["artifacts"], "provider_calls": 0,
        "m1_live_acceptance_eligible": False, "publication": "LOCAL_SESSION_ARTIFACTS_ONLY",
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
