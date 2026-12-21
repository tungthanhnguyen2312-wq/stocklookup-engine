"""Resumable, foreground-only DNSE current-session liquidity scale-out."""
from __future__ import annotations
import argparse, json, os, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from stocklookup_core.acquisition import dnse_secrets_env, vn_time
from stocklookup_core.acquisition.dnse_access import CREDENTIAL_ENV_PAIRS, credentials_for_request
from stocklookup_core.acquisition.dnse_bulk_market_data import ThreadLocalSessionPool, fetch_capability_raw
from stocklookup_core.research.market_wide_current_liquidity_research import build_artifact, content_identity
DEFAULT_SNAPSHOT=ROOT/"operations-review"/"p3f9b-market-wide-exact-session-scaleout-20260821"/"p3f9b_mva_exact_session_snapshot.json"; DEFAULT_OUT=ROOT/"operations-review"/"market-wide-current-liquidity-research-v1-20260823"
# Pool-wide cap for the keep-alive path: about 5x the measured per-call rate
# (about 6 req/s), so 3,366 GETs take about 2 minutes instead of 9.5.
DNSE_MAX_REQUESTS_PER_SECOND=30.0
def _norm(x): return {"ok":bool(x.get("ok")),"body":x.get("body"),"disposition":"PROVIDER_REJECTED" if not x.get("ok") else None,"reason":x.get("error_code")}
def _one(t,k,s,day,request_get=None):
    start=datetime.fromisoformat(day).replace(tzinfo=vn_time.VN_TZ); end=start+timedelta(days=1)-timedelta(seconds=1)
    return t,_norm(fetch_capability_raw("trades_latest",api_key=k,api_secret=s,symbol=t,query={},request_get=request_get)),_norm(fetch_capability_raw("ohlc",api_key=k,api_secret=s,symbol=None,query={"type":"STOCK","symbol":t,"resolution":"1D","from":int(start.timestamp()),"to":int(end.timestamp())},request_get=request_get))
def _load(path):
    x=json.loads(Path(path).read_text(encoding="utf-8")); return x,sorted(x["records"])
def _path(out,i): return out/"batches"/f"batch-{i:03d}.json"
def batch(snapshot,out,index,size,session,workers,*,loaded=None,credentials=None,request_get=None,executor=None,session_factory=None):
    universe,candidates=loaded if loaded is not None else _load(snapshot)
    symbols=candidates[index*size:(index+1)*size]; target=_path(out,index)
    if not symbols: raise ValueError("BATCH_INDEX_OUT_OF_RANGE")
    if target.exists():
        old=json.loads(target.read_text(encoding="utf-8"))
        if old["symbols"]==symbols and old["session"]==session: print(f"REUSED {target}"); return
        raise ValueError("BATCH_PATH_CONFLICT")
    if credentials is None:
        dnse_secrets_env.ensure_credentials_loaded()
        creds=credentials_for_request()
    else:
        creds=credentials
    if not creds: raise RuntimeError("DNSE_CREDENTIAL_INJECTION_REQUIRED")
    owned_session_pool=None
    active_request_get=request_get
    if active_request_get is None:
        owned_session_pool=ThreadLocalSessionPool(pool_connections=1,pool_maxsize=1,session_factory=session_factory,max_requests_per_second=DNSE_MAX_REQUESTS_PER_SECOND)
        active_request_get=owned_session_pool
    owned_executor=executor is None
    pool=ThreadPoolExecutor(max_workers=workers) if owned_executor else executor
    try:
        trades={}; ohlc={}
        futures=[pool.submit(_one,t,*creds,session,active_request_get) for t in symbols]
        for future in as_completed(futures):
            t,a,b=future.result(); trades[t]=a; ohlc[t]=b
        target.parent.mkdir(parents=True,exist_ok=True); target.write_text(json.dumps({"snapshot_identity":universe.get("snapshot_identity"),"session":session,"symbols":symbols,"trades":trades,"ohlc":ohlc},ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8"); print(target)
    finally:
        if owned_executor: pool.shutdown(wait=True)
        if owned_session_pool is not None: owned_session_pool.close()
        for a,b in CREDENTIAL_ENV_PAIRS: os.environ.pop(a,None); os.environ.pop(b,None)
def consolidate(snapshot,out,session,*,loaded=None):
    universe,candidates=loaded if loaded is not None else _load(snapshot)
    seen=[]; trades={}; ohlc={}
    for path in sorted((out/"batches").glob("batch-*.json")):
        x=json.loads(path.read_text(encoding="utf-8"))
        if x.get("snapshot_identity")!=universe.get("snapshot_identity") or x.get("session")!=session: raise ValueError("BATCH_IDENTITY_MISMATCH")
        seen+=x["symbols"]; trades.update(x["trades"]); ohlc.update(x["ohlc"])
    if sorted(seen)!=candidates or len(seen)!=len(set(seen)): raise ValueError(f"INCOMPLETE_BATCH_SET:{len(set(seen))}/{len(candidates)}")
    a=build_artifact(candidates=candidates,trades=trades,ohlc=ohlc,requested_at=f"SESSION_BOUND:{session}"); a["resolved_completed_session"]=session; a["universe"]["source_snapshot_identity"]=universe.get("snapshot_identity")
    # build_artifact() stamps artifact_sha256/artifact_identity BEFORE the two lines above add
    # resolved_completed_session and universe.source_snapshot_identity, so that stamp used to
    # cover a strict subset of the persisted payload. Re-stamp over the complete final dict so
    # the recorded hash actually reproduces from 100% of what gets written to disk -- the same
    # contract every content_identity() sibling (dnse_fhsc_market_composition_scaleout.py,
    # dnse_fhsc_volume_basis.py) already guarantees.
    identity=content_identity(a); a["artifact_sha256"]=identity["artifact_sha256"]; a["artifact_identity"]=identity["artifact_identity"]
    (out/"market_wide_current_liquidity_research_artifact.json").write_text(json.dumps(a,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8"); print(a["artifact_identity"])
def all_batches(snapshot,out,size,session,workers,*,request_get=None,session_factory=None):
    """One foreground worker, with the same durable per-batch recovery boundary.

    Reuses request-routing input, the worker executor, and thread-local HTTP
    sessions across batches while keeping each batch's durable flush boundary,
    response release, provider concurrency, and credential cleanup unchanged.
    """
    if size <= 0 or workers <= 0: raise ValueError("POSITIVE_BATCH_SIZE_AND_WORKERS_REQUIRED")
    loaded=_load(snapshot)
    creds=None
    pool=None
    session_pool=None
    try:
        for index in range((len(loaded[1])+size-1)//size):
            if not _path(out,index).exists():
                if creds is None:
                    dnse_secrets_env.ensure_credentials_loaded()
                    creds=credentials_for_request()
                    if not creds: raise RuntimeError("DNSE_CREDENTIAL_INJECTION_REQUIRED")
                if pool is None:
                    pool=ThreadPoolExecutor(max_workers=workers)
                if request_get is None and session_pool is None:
                    session_pool=ThreadLocalSessionPool(pool_connections=1,pool_maxsize=1,session_factory=session_factory,max_requests_per_second=DNSE_MAX_REQUESTS_PER_SECOND)
            batch(snapshot,out,index,size,session,workers,loaded=loaded,credentials=creds,request_get=request_get if request_get is not None else session_pool,executor=pool)
        if pool is not None:
            pool.shutdown(wait=True)
            pool=None
        if session_pool is not None:
            session_pool.close()
            session_pool=None
        consolidate(snapshot,out,session,loaded=loaded)
    finally:
        if pool is not None: pool.shutdown(wait=True)
        if session_pool is not None: session_pool.close()
        creds=None
        for a,b in CREDENTIAL_ENV_PAIRS: os.environ.pop(a,None); os.environ.pop(b,None)

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument("--universe-snapshot",default=str(DEFAULT_SNAPSHOT)); p.add_argument("--out-dir",default=str(DEFAULT_OUT)); p.add_argument("--session",default="2026-08-21"); p.add_argument("--batch-index",type=int); p.add_argument("--batch-size",type=int,default=100); p.add_argument("--workers",type=int,default=8); p.add_argument("--consolidate",action="store_true"); p.add_argument("--all-batches",action="store_true"); a=p.parse_args(argv); out=Path(a.out_dir)
    if sum((a.consolidate, a.all_batches, a.batch_index is not None)) != 1: p.error("choose exactly one execution mode")
    if a.all_batches: all_batches(a.universe_snapshot,out,a.batch_size,a.session,a.workers)
    elif a.consolidate: consolidate(a.universe_snapshot,out,a.session)
    elif a.batch_index is not None: batch(a.universe_snapshot,out,a.batch_index,a.batch_size,a.session,a.workers)
    else: p.error("choose --batch-index or --consolidate")
if __name__=="__main__": main()
