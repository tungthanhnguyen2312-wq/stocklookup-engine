"""Offline daily rollforward over already-retained post-close artifacts."""
from __future__ import annotations
import json
from pathlib import Path
from stocklookup_core.decision.prospective_daily_rollforward import build_learning_ledger, latest_exact_session, seal_daily_snapshot
from stocklookup_core.research.prospective_research_learning import write_immutable

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'operations-review/prospective-daily-rollforward-v1-20260821'

def _load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding='utf-8'))

def run() -> tuple[dict, dict]:
    scaleout_20 = _load('operations-review/p3f9b-market-wide-exact-session-scaleout-20260820/p3f9b_market_wide_exact_session_scaleout_artifact.json')
    scaleout_21 = _load('operations-review/p3f9b-market-wide-exact-session-scaleout-20260821/p3f9b_market_wide_exact_session_scaleout_artifact.json')
    if latest_exact_session([scaleout_20, scaleout_21]) != '2026-08-21':
        raise ValueError('NEXT_T_STATE_ALREADY_HAS_FUTURE_OBSERVATION')
    t0 = _load('operations-review/prospective-research-learning-v1-20260820/caa5136ad5787d4ae13ccc9d450e1312b55e6307a83042a24013a8e321b61c4a.json')
    t1 = seal_daily_snapshot(scaleout_21,
        _load('operations-review/p3f9b-market-wide-exact-session-scaleout-20260821/p3f9b_mva_exact_session_snapshot.json'),
        _load('operations-review/p3f9b-market-wide-exact-session-scaleout-20260821/p3f7_mva_daily_research_bundle_exact_session.json'), t0)
    first = _load('operations-review/first-real-prospective-attribution-v1-20260821/first_real_prospective_attribution_artifact.json')
    ledger = build_learning_ledger([t0, t1], first, ['2026-08-20', '2026-08-21'])
    return t1, ledger

if __name__ == '__main__':
    snapshot, ledger = run(); OUT.mkdir(parents=True, exist_ok=True)
    write_immutable(OUT / '2026-08-21.snapshot.json', snapshot)
    write_immutable(OUT / 'prospective_learning_ledger.json', ledger)
    print(snapshot['snapshot_identity']); print(ledger['ledger_identity'])
