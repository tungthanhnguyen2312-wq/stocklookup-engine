"""Resumable, foreground-only DNSE current-session liquidity scale-out."""
from __future__ import annotations
import argparse, sys
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import vn_time
from stocklookup_core.acquisition.dnse_bulk_market_data import fetch_capability_raw
from market_wide_current_liquidity_research import (
    _norm_fetch_result as _norm,
    batch_path as _path,
    build_artifact,
    consolidate_from_meta,
    content_identity,
    load_snapshot_meta,
    run_all_batches as _run_all_batches,
    run_batch_from_meta,
)
DEFAULT_SNAPSHOT=ROOT/"operations-review"/"p3f9b-market-wide-exact-session-scaleout-20260821"/"p3f9b_mva_exact_session_snapshot.json"; DEFAULT_OUT=ROOT/"operations-review"/"market-wide-current-liquidity-research-v1-20260823"
def _one(t,k,s,day):
    start=datetime.fromisoformat(day).replace(tzinfo=vn_time.VN_TZ); end=start+timedelta(days=1)-timedelta(seconds=1)
    return t,_norm(fetch_capability_raw("trades_latest",api_key=k,api_secret=s,symbol=t,query={})),_norm(fetch_capability_raw("ohlc",api_key=k,api_secret=s,symbol=None,query={"type":"STOCK","symbol":t,"resolution":"1D","from":int(start.timestamp()),"to":int(end.timestamp())}))
def _load(path):
    snapshot_identity,candidates=load_snapshot_meta(path)
    return {"snapshot_identity":snapshot_identity},candidates
def batch(snapshot,out,index,size,session,workers):
    snapshot_identity,candidates=load_snapshot_meta(snapshot)
    run_batch_from_meta(snapshot_identity,candidates,Path(out),index,size,session,workers,clear_env=True,fetcher=_one)
def consolidate(snapshot,out,session):
    snapshot_identity,candidates=load_snapshot_meta(snapshot)
    consolidate_from_meta(snapshot_identity,candidates,Path(out),session)
def run_all_batches(snapshot,out,session,*,batch_size=100,workers=8,consolidate_after=True,on_batch_begin=None,on_batch_complete=None,on_consolidate_begin=None,on_consolidate_end=None):
    _run_all_batches(snapshot,out,session,batch_size=batch_size,workers=workers,consolidate_after=consolidate_after,on_batch_begin=on_batch_begin,on_batch_complete=on_batch_complete,on_consolidate_begin=on_consolidate_begin,on_consolidate_end=on_consolidate_end,fetcher=_one)
def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument("--universe-snapshot",default=str(DEFAULT_SNAPSHOT)); p.add_argument("--out-dir",default=str(DEFAULT_OUT)); p.add_argument("--session",default="2026-08-21"); p.add_argument("--batch-index",type=int); p.add_argument("--batch-size",type=int,default=100); p.add_argument("--workers",type=int,default=8); p.add_argument("--all-batches",action="store_true"); p.add_argument("--consolidate",action="store_true"); a=p.parse_args(argv); out=Path(a.out_dir)
    if a.all_batches: run_all_batches(a.universe_snapshot,out,a.session,batch_size=a.batch_size,workers=a.workers,consolidate_after=a.consolidate)
    elif a.consolidate: consolidate(a.universe_snapshot,out,a.session)
    elif a.batch_index is not None: batch(a.universe_snapshot,out,a.batch_index,a.batch_size,a.session,a.workers)
    else: p.error("choose --batch-index, --all-batches, or --consolidate")
if __name__=="__main__": main()
