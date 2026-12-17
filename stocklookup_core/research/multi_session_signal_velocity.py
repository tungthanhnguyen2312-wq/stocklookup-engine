"""Retained-only multi-session velocity research; semantic corrective V1.1."""
from __future__ import annotations
from collections import Counter, deque
from functools import lru_cache
import hashlib, io, json
import os
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence
import stocklookup_core.financial.fundamental_signal_consumption_contract as fundamental_signals
import stocklookup_core.evidence.prospective_decision_retention as retention
from stocklookup_core.evidence import source_file_fingerprint as native_fingerprint

# v1.3 (CURRENT_RESEARCH_FUNDAMENTAL_PROMOTION_HARDENING_V1): a fundamental_trajectory change
# between two records produced under different fundamental decision-policy epochs is
# NOT_COMPARABLE_POLICY_CHANGE, never an improving/deteriorating transition.
CONTRACT_VERSION="multi_session_signal_velocity/v1.3"
RESEARCH_TIER="PIT_SAFE_RETAINED_SESSION_TRANSITION_RESEARCH_ONLY"
AXES=("price_momentum","structural_repair","participation_confirmation","setup_maturation","market_support","sector_support","fundamental_trajectory")

def _canon(value: Any)->str: return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def _identity(payload:dict[str,Any])->dict[str,Any]:
    from stocklookup_core.evidence.bounded_artifact_stream import record_mapping_digest
    body={k:v for k,v in payload.items() if k not in {"artifact_identity","artifact_sha256"}}; digest=record_mapping_digest(body)
    payload.update(artifact_sha256=digest,artifact_identity="multi_session_signal_velocity:"+digest); return payload
def _load(path:Path)->dict[str,Any]|None:
    try: value=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError): return None
    return value if isinstance(value,dict) else None
def _rel(root:Path,path:Path)->str:
    try:return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:return str(path)

def _evidence(root:Path,relative:Path)->Path:
    """Exact retained path under the first governed evidence root holding it (checkout first).

    Split code/evidence roots (2026-10-19 T: cutover): the completed-session ledger stays in the
    Producer checkout while handoffs, T0 snapshots and operations are sealed under the
    operation-output root; reading them beside the checkout excluded every session."""
    from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
    return next((base/relative for base in governed_evidence_roots(root) if (base/relative).exists()), Path(root)/relative)

def _operation(root:Path,session:str,identity:str)->dict[str,Any]|None:
    base=_evidence(root,Path("operations-review")/"daily-research-session-operations-v1"/session)
    rows=[(p,_load(p)) for p in sorted(base.glob("*/run_manifest.json"))] if base.is_dir() else []
    rows=[(p,m) for p,m in rows if m and m.get("operation_identity")==identity]
    if len(rows)!=1:return None
    path,manifest=rows[0]
    return {"path":_rel(root,path)} if manifest.get("market_session")==session and manifest.get("generation_context")=="DAILY_PRODUCER_RETAINED_COMPLETED_SESSION" else None

_WARM_MIN_BYTES = 32 * 1024 * 1024
_WARM_RESERVE_BYTES = 512 * 1024 * 1024


def _available_physical_bytes() -> int | None:
    if os.name != "nt":
        return None
    import ctypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return int(status.ullAvailPhys)


def _should_warm_snapshot(size: int, available: int | None) -> bool:
    """Warm only a snapshot that fits beside a fixed reserve.

    A file larger than available memory would be read twice and still parse cold.
    """
    return (isinstance(size, int) and isinstance(available, int)
            and size >= _WARM_MIN_BYTES and available >= size + _WARM_RESERVE_BYTES)


def _warm_sequential_cache(path: Path) -> None:
    """Read a large snapshot sequentially, then discard the bytes.

    The verifier then re-reads the same cached file. On the USB evidence volume a
    cold 1.49 GB snapshot took 91.2 s (37.8 s CPU, 2,857 reads, 7,298,205 faults,
    54 MB peak working set). The same file after an 8 MB sequential pass took
    5.8 s plus 30.2 s of cached verification. Identities and retained axes do not
    change. The pass is skipped when it cannot stay in available memory.
    """
    try:
        size = path.stat().st_size
    except OSError:
        return
    if not _should_warm_snapshot(size, _available_physical_bytes()):
        return
    try:
        with path.open("rb", buffering=8 * 1024 * 1024) as handle:
            while handle.read(8 * 1024 * 1024):
                pass
    except OSError:
        return


def _project_snapshot(path: Path, *, raw_proof: dict | None = None) -> tuple[dict[str, Any] | None, bool]:
    """Verify the entire immutable source, retaining only the seven consumed axes.

    A projection is private to the observer, never a replacement T0. Full public
    discovery remains available for callers explicitly requiring the snapshot.
    """
    _warm_sequential_cache(path)
    from stocklookup_core.evidence.bounded_artifact_stream import ObjectStream, canonical_bytes
    records = {}
    valid = True
    def consume(ticker, row):
        nonlocal valid
        if not isinstance(row, Mapping) or row.get("ticker") != ticker:
            valid = False
            return
        decision = row.get("integrated_decision_at_t0")
        if isinstance(decision, Mapping) and decision.get("ticker") == ticker:
            records[ticker] = {"integrated_decision_identity": row.get("integrated_decision_identity"),
                              "velocity_axes": {name: _axis(decision, name) for name in AXES}}
    # Both native hash domains contain the same record fields. Encode each
    # field once, feeding the bytes to both digests; the record domain excludes
    # only its own identity. Keep the frozen sorted-unique parser unchanged.
    root_digest = hashlib.sha256(b"{")
    metadata, first = {}, True
    try:
        source_stream = (path.open(encoding="utf-8") if raw_proof is None
                         else _HashedStream(path))
        with source_stream as source:
            parser = ObjectStream(source if raw_proof is None else source.text)
            for key in parser.members():
                included = key != "snapshot_identity"
                if included:
                    if not first: root_digest.update(b",")
                    first = False
                    root_digest.update(canonical_bytes(key)); root_digest.update(b":")
                if key == "records":
                    root_digest.update(b"{")
                    for index, ticker in enumerate(parser.members()):
                        row = parser.value()
                        if index: root_digest.update(b",")
                        root_digest.update(canonical_bytes(ticker)); root_digest.update(b":")
                        if not isinstance(row, Mapping):
                            root_digest.update(canonical_bytes(row)); valid = False
                            continue
                        record_digest = hashlib.sha256(b"{")
                        root_digest.update(b"{"); record_first = True
                        for position, name in enumerate(sorted(row)):
                            prefix = canonical_bytes(name) + b":"
                            value = canonical_bytes(row[name])
                            if position: root_digest.update(b",")
                            root_digest.update(prefix); root_digest.update(value)
                            if name != "prospective_snapshot_record_identity":
                                if not record_first: record_digest.update(b",")
                                record_first = False
                                record_digest.update(prefix); record_digest.update(value)
                        root_digest.update(b"}"); record_digest.update(b"}")
                        if row.get("prospective_snapshot_record_identity") != retention.RECORD_PREFIX + record_digest.hexdigest():
                            valid = False
                        consume(ticker, row)
                    root_digest.update(b"}")
                else:
                    value = parser.value(); metadata[key] = value
                    if included: root_digest.update(canonical_bytes(value))
            if parser.peek(): raise ValueError("ACCEPTANCE_TRAILING_JSON")
            if raw_proof is not None:
                raw_sha, read_bytes = source.finish()
                raw_proof.update(sha256=raw_sha, size=read_bytes)
        root_digest.update(b"}")
        digest = root_digest.hexdigest()
    except (OSError, ValueError):
        return None, False
    valid = valid and metadata.get("contract_version") == retention.CONTRACT_VERSION
    valid = valid and metadata.get("snapshot_identity") == retention.SNAPSHOT_PREFIX + digest
    return dict(metadata, records=records), valid


# Receipt I/O stays local and stdlib-only: this observer must not join the import component of the
# T+ verifier modules (tests/test_e5_runtime_seams.py keeps that component's size exact).
_RECEIPT_MAX_BYTES = 64 * 1024 * 1024


class _HashingBinary(io.RawIOBase):
    def __init__(self, path: Path):
        self._file = open(path, "rb", buffering=0)
        self.digest = hashlib.sha256()
        self.bytes_read = 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        count = self._file.readinto(buffer)
        if count:
            self.digest.update(memoryview(buffer)[:count])
            self.bytes_read += count
        return count

    def close(self) -> None:
        try:
            self._file.close()
        finally:
            super().close()


class _HashedStream:
    """UTF-8 text view of a file whose raw bytes are hashed as they are read."""

    def __init__(self, path: Path):
        self.raw = _HashingBinary(path)
        self.text = io.TextIOWrapper(io.BufferedReader(self.raw, buffer_size=1 << 20), encoding="utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.text.close()
        return False

    def finish(self) -> tuple[str, int]:
        while self.raw.readinto(bytearray(1 << 20)):
            pass
        return self.raw.digest.hexdigest(), self.raw.bytes_read


def _atomic_write_json(path: Path, value: Any, *, allow_nan: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=allow_nan).encode("utf-8")
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".velocity-state-", suffix=".tmp", delete=False) as out:
            temporary = Path(out.name)
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def _read_state_json(path: Path) -> dict[str, Any] | None:
    try:
        if path.stat().st_size > _RECEIPT_MAX_BYTES:
            return None
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


@lru_cache(maxsize=1)
def _projection_verifier_sha() -> str:
    from stocklookup_core.evidence import bounded_artifact_stream

    digest = hashlib.sha256()
    for module in (__file__, retention.__file__, bounded_artifact_stream.__file__,
                   fundamental_signals.__file__, native_fingerprint.__file__):
        digest.update(hashlib.sha256(Path(module).read_bytes()).digest())
    return digest.hexdigest()


def _projection_fingerprint(path: Path) -> dict | None:
    if any(native_fingerprint.path_has_reparse_point(p) for p in (path, *path.parents)):
        return None
    proof = native_fingerprint.source_file_fingerprint(path)
    if not proof or not all(proof.get(key) for key in ("volume", "file_id", "change")):
        return None
    return proof


def _cached_projection(path: Path, identity: str | None, session: str,
                       receipt_root: Path | None) -> tuple[dict | None, bool]:
    """Reuse only a receipt created by this verifier for unchanged original bytes."""
    prefix = retention.SNAPSHOT_PREFIX
    if receipt_root is None or not isinstance(identity, str) or not identity.startswith(prefix):
        return _project_snapshot(path)
    token = identity[len(prefix):]
    if len(token) != 64 or any(ch not in "0123456789abcdef" for ch in token):
        return _project_snapshot(path)
    receipt_path = receipt_root / (token + ".json")
    try:
        proof = _projection_fingerprint(path)
        if (proof is None or
                any(os.path.lexists(p) and native_fingerprint.path_has_reparse_point(p)
                    for p in (receipt_path, *receipt_path.parents))):
            return _project_snapshot(path)
        binding = {"fingerprint": proof, "session": session, "snapshot_identity": identity,
                   "verifier_sha256": _projection_verifier_sha()}
    except OSError:
        return _project_snapshot(path)

    receipt = _read_state_json(receipt_path)
    if receipt is not None and receipt.get("binding") == binding:
        receipt_digest = receipt.pop("receipt_sha256", None)
        snap = receipt.get("projection")
        raw_sha = receipt.get("source_sha256")
        try:
            if (isinstance(snap, dict) and snap.get("snapshot_identity") == identity
                    and snap.get("session") == session
                    and snap.get("contract_version") == retention.CONTRACT_VERSION
                    and isinstance(snap.get("records"), dict)
                    and isinstance(snap.get("source_integrated_decision_artifact"), dict)
                    and isinstance(raw_sha, str)
                    and len(raw_sha) == 64 and all(ch in "0123456789abcdef" for ch in raw_sha)
                    and hashlib.sha256(_canon(receipt).encode("utf-8")).hexdigest() == receipt_digest
                    and _projection_fingerprint(path) == proof):
                return snap, True
        except (OSError, ValueError, RecursionError):
            pass

    raw_proof: dict[str, Any] = {}
    snap, valid = _project_snapshot(path, raw_proof=raw_proof)
    if not valid or snap is None or snap.get("session") != session or snap.get("snapshot_identity") != identity:
        return snap, valid
    after = _projection_fingerprint(path)
    if (after is not None and after != proof) or raw_proof.get("size") != proof["size"]:
        return snap, False
    if after is None:
        # The full verifier remains the authority when the native identity is unavailable.
        return snap, valid
    receipt = {"binding": binding, "projection": snap, "source_sha256": raw_proof["sha256"]}
    try:
        receipt["receipt_sha256"] = hashlib.sha256(_canon(receipt).encode("utf-8")).hexdigest()
        _atomic_write_json(receipt_path, receipt, allow_nan=False)
    except (OSError, ValueError):
        pass  # Receipts are optional derived output.
    return snap, valid


def discover_retained_snapshots(root:str|Path, *, project_axes: bool = False, progress_callback=None,
                                on_qualified=None,
                                projection_receipt_root: Path | None = None)->dict[str,Any]:
    """Completed-session ledger -> exact handoff -> exact immutable snapshot only."""
    repo=Path(root); registry=_load(repo/"config"/"daily_research_session_input_registry.json") or {}; completed=registry.get("completed_sessions") or {}
    inventory=[]; qualified=[]
    from stocklookup_core.acquisition.owner_daily_progress import safe_callback
    sessions = sorted(str(s) for s,e in completed.items() if isinstance(s,str) and isinstance(e,Mapping) and e.get("status")=="COMPLETED_RETAINED_EVIDENCE")
    def report(status):
        safe_callback(progress_callback, {"component": "Canonical Daily", "subtask": "retained_t0_sessions",
            "task_label": "XÃ¡c minh cÃ¡c phiÃªn T0 Ä‘Ã£ lÆ°u", "progress_kind": "SESSIONS",
            "completed": len(inventory), "total": len(sessions), "status": status})
    report("BEGIN")
    for session in sessions:
        handoff_path=_evidence(repo,Path("operations-review")/"canonical-post-close-v1"/session/"session_handoff_bundle.json"); handoff=_load(handoff_path); declared=(handoff or {}).get("prospective_decision_snapshot") or {}; ident=declared.get("identity") if isinstance(declared,Mapping) else None
        digest=ident.removeprefix(retention.SNAPSHOT_PREFIX) if isinstance(ident,str) else ""; path=_evidence(repo,Path("operations-review")/"prospective-decision-retention-v1"/session/digest/"prospective_decision_snapshot.json")
        snap, valid = (_cached_projection(path, ident, session, projection_receipt_root)
                       if project_axes else (_load(path), None))
        reasons=[]; operation=None
        if not snap: reasons.append("EXACT_HANDOFF_SNAPSHOT_NOT_RETAINED_OR_UNREADABLE")
        else:
            source=snap.get("source_integrated_decision_artifact") or {}; operation=_operation(repo,session,str(snap.get("daily_session_operation_identity") or ""))
            if not (valid if project_axes else retention.validate_snapshot(snap)):reasons.append("SNAPSHOT_CONTENT_IDENTITY_INVALID")
            if snap.get("session")!=session:reasons.append("HANDOFF_SESSION_MISMATCH")
            if not handoff:reasons.append("CANONICAL_HANDOFF_NOT_RETAINED")
            else:
                if ident!=snap.get("snapshot_identity"):reasons.append("HANDOFF_SNAPSHOT_IDENTITY_MISMATCH")
                if handoff.get("daily_session_operation_identity")!=snap.get("daily_session_operation_identity"):reasons.append("HANDOFF_OPERATION_IDENTITY_MISMATCH")
                if handoff.get("integrated_investment_decision_product_identity")!=source.get("artifact_identity"):reasons.append("HANDOFF_SOURCE_DECISION_IDENTITY_MISMATCH")
            if operation is None:reasons.append("COMPLETED_DAILY_OPERATION_NOT_RETAINED")
        row={"session":session,"snapshot_path":_rel(repo,path),"snapshot_identity":(snap or {}).get("snapshot_identity") or ident,"classification":"QUALIFIED" if not reasons else "EXCLUDED","reason_codes":reasons or ["EXACT_T0_SNAPSHOT_AND_HANDOFF_BOUND"],"canonical_handoff_path":_rel(repo,handoff_path) if handoff else None,"operation_manifest_path":operation.get("path") if operation else None}
        inventory.append(row)
        report("RUNNING")
        if snap and not reasons:
            item = {"snapshot": snap, "inventory": row, **({"axis_projection": True} if project_axes else {})}
            if on_qualified is None:
                qualified.append(item)
            else:
                on_qualified(item)
    report("END")
    return {"contract_version":CONTRACT_VERSION,"inventory":inventory,"qualified_snapshots":qualified,"qualified_session_chain":[x["session"] for x in inventory if x["classification"]=="QUALIFIED"],"classification_counts":dict(sorted(Counter(x["classification"] for x in inventory).items()))}

def _state(value:Any,table:Mapping[str,str])->str:
    text=str(value or "").upper()
    if not text or text in {"UNKNOWN","UNAVAILABLE","INSUFFICIENT","NONE","NOT_PROVIDED","FIELD_NOT_RETAINED_AT_T0"}:return "UNAVAILABLE"
    return next((state for needle,state in table.items() if needle in text),"NEUTRAL")

def _axis(record:Mapping[str,Any],name:str)->dict[str,Any]:
    axes=record.get("evidence_axes") or {}; technical=axes.get("TACTICAL_STRUCTURE") or {}; momentum=record.get("momentum_context") or {}; participation=axes.get("PARTICIPATION_CONFIRMATION") or {}; market=axes.get("MARKET_SECTOR") or {}; fundamental=axes.get("FUNDAMENTAL") or {}
    if name=="price_momentum":
        raw=momentum.get("price_direction_1d"); return {"state":_state(raw,{"UP":"IMPROVING","DOWN":"DETERIORATING"}),"source_field":"momentum_context.price_direction_1d","source_identity":(axes.get("MOMENTUM") or {}).get("lineage",{}).get("source_artifact_identity"),"source_state":raw}
    if name=="structural_repair":
        c=technical.get("context") or {}; raw=c.get("market_structure_state") or record.get("market_structure_state"); breakout=c.get("breakout_state_v3") or record.get("breakout_state_v3"); text=" ".join(str(x or "") for x in (raw,breakout))
        return {"state":_state(text,{"BREAKDOWN":"ADVERSE","BEARISH":"ADVERSE","FAILED":"ADVERSE","BASE":"REPAIRING","EARLY_BULLISH":"REPAIRING","UPTREND":"CONSTRUCTIVE","CONFIRMED":"CONSTRUCTIVE","BREAKOUT":"CONSTRUCTIVE"}),"source_field":"TACTICAL_STRUCTURE.context.market_structure_state+breakout_state_v3","source_identity":technical.get("lineage",{}).get("source_artifact_identity"),"source_state":{"market_structure_state":raw,"breakout_state_v3":breakout}}
    if name=="participation_confirmation":
        c=participation.get("context") or {}; raw=(c.get("participation_detail") or {}).get("participation_state") or participation.get("state")
        return {"state":_state(raw,{"EXPANDING":"IMPROVING","CONTRACTING":"DETERIORATING","CONTRADICTION":"DIVERGENT"}),"source_field":"PARTICIPATION_CONFIRMATION.context.participation_detail.participation_state","source_identity":participation.get("lineage",{}).get("participation_artifact_identity") or participation.get("lineage",{}).get("source_artifact_identity"),"source_state":raw}
    if name=="setup_maturation":
        raw=(technical.get("context") or {}).get("breakout_state_v3") or record.get("breakout_state_v3")
        return {"state":_state(raw,{"FAILED":"INVALID","BREAKDOWN":"INVALID","DOWNTREND":"INVALID","BASE":"BUILDING","EARLY":"EARLY","READY":"CONFIRMED","CONFIRMED":"CONFIRMED"}),"source_field":"TACTICAL_STRUCTURE.context.breakout_state_v3","source_identity":technical.get("lineage",{}).get("source_artifact_identity"),"source_state":raw}
    if name in {"market_support","sector_support"}:
        c=market.get("context") or {}; field="market_regime" if name=="market_support" else "sector_leadership"; raw=c.get(field) or (record.get("market_sector_context") or {}).get(field)
        return {"state":_state(raw,{"SUPPORT":"SUPPORTIVE","LEADING":"SUPPORTIVE","ADVERSE":"ADVERSE","LAGGING":"ADVERSE","MIXED":"MIXED"}),"source_field":"MARKET_SECTOR.context."+field,"source_identity":market.get("lineage",{}).get("source_artifact_identity"),"source_state":raw}
    raw=fundamental.get("state") or record.get("fundamental_state")
    return {"state":_state(raw,{"IMPROV":"IMPROVING","REPAIR":"IMPROVING","DETERIORAT":"DETERIORATING","WEAK":"DETERIORATING"}),"source_field":"FUNDAMENTAL.state","source_identity":fundamental.get("lineage",{}).get("source_artifact_identity"),"source_state":raw,"policy_epoch":fundamental_signals.policy_epoch(record)}

RANK={"price_momentum":{"DETERIORATING":0,"NEUTRAL":1,"IMPROVING":2},"structural_repair":{"ADVERSE":0,"NEUTRAL":1,"REPAIRING":2,"CONSTRUCTIVE":3},"participation_confirmation":{"DETERIORATING":0,"DIVERGENT":1,"NEUTRAL":1,"IMPROVING":2},"setup_maturation":{"INVALID":0,"NEUTRAL":1,"BUILDING":2,"EARLY":3,"CONFIRMED":4},"market_support":{"ADVERSE":0,"MIXED":1,"NEUTRAL":1,"SUPPORTIVE":2},"sector_support":{"ADVERSE":0,"MIXED":1,"NEUTRAL":1,"SUPPORTIVE":2},"fundamental_trajectory":{"DETERIORATING":0,"NEUTRAL":1,"IMPROVING":2}}
def _trajectory(name:str,history:Sequence[Mapping[str,Any]])->dict[str,Any]:
    valid_rows=[x for x in history if x["state"]!="UNAVAILABLE"]
    # Only observations under the latest policy epoch are compared: a state produced under an
    # earlier fundamental decision policy is never a comparable prior (only fundamental axes carry one).
    epoch=valid_rows[-1].get("policy_epoch") if valid_rows else None
    policy_break=bool(epoch) and any(x.get("policy_epoch")!=epoch for x in valid_rows)
    last_break=bool(epoch) and len(valid_rows)>1 and valid_rows[-2].get("policy_epoch")!=epoch
    if policy_break: valid_rows=[x for x in valid_rows if x.get("policy_epoch")==epoch]
    valid=[x["state"] for x in valid_rows]; changes=[RANK[name][b]-RANK[name][a] for a,b in zip(valid,valid[1:])]; last=changes[-1] if changes else None
    direction=fundamental_signals.NOT_COMPARABLE_POLICY_CHANGE if last_break else "IMPROVING" if last and last>0 else "DETERIORATING" if last and last<0 else "UNCHANGED" if last==0 else "NOT_COMPARABLE"
    def persist(window:list[int])->str:
        if len(window)<2:return "INSUFFICIENT_HISTORY"
        if all(x>0 for x in window):return "IMPROVEMENT_PERSISTENT"
        if all(x<0 for x in window):return "DETERIORATION_PERSISTENT"
        if any(x>0 for x in window) and any(x<0 for x in window):return "MIXED"
        return "NO_CLEAR_DIRECTION"
    p3=persist(changes[-2:])
    recent=changes[-3:]
    pattern="REVERSING" if len(changes)>1 and changes[-1]*changes[-2]<0 else "CONTINUING_IMPROVEMENT" if len(recent)>=2 and sum(x>0 for x in recent)>=2 and not any(x<0 for x in recent) else "CONTINUING_DETERIORATION" if len(recent)>=2 and sum(x<0 for x in recent)>=2 and not any(x>0 for x in recent) else "MIXED" if p3=="MIXED" else "STALLED" if p3=="NO_CLEAR_DIRECTION" else "INSUFFICIENT_HISTORY"
    return {"latest_transition":direction,"recent_direction":direction,"valid_observation_count":len(valid),"policy_epoch_excluded_observation_count":len([x for x in history if x["state"]!="UNAVAILABLE"])-len(valid),"retained_session_span":{"first":valid_rows[0].get("session") if valid_rows else None,"last":valid_rows[-1].get("session") if valid_rows else None},"unavailable_observation_count":len(history)-len(valid),"continuity_state":"CONTIGUOUS_RETAINED_OBSERVATIONS" if len(valid)==len(history) else "GAPS_OR_UNAVAILABLE_OBSERVATIONS","window_3_state":p3,"window_5_state":persist(changes[-4:]),"persistence":p3,"trajectory_pattern":pattern,"acceleration_state":"NOT_EVALUABLE_CATEGORICAL_ONLY","improving_transitions":sum(x>0 for x in changes),"deteriorating_transitions":sum(x<0 for x in changes),"unchanged_transitions":sum(x==0 for x in changes),"recent_reversal":bool(len(changes)>1 and changes[-1]*changes[-2]<0)}

def _overall(axes:Mapping[str,Any],quality:str)->tuple[str,list[str],list[str]]:
    if quality=="INSUFFICIENT_RETAINED_EVIDENCE":return "INSUFFICIENT_EVIDENCE",[],[]
    veto=[n for n,x in axes.items() if n in {"structural_repair","setup_maturation"} and x["state"] in {"ADVERSE","INVALID"}]
    supporting=[n for n,x in axes.items() if x["trajectory"]["persistence"]=="IMPROVEMENT_PERSISTENT" and x.get("source_identity")]
    unique={axes[n]["source_identity"] for n in supporting}
    if veto:return "DETERIORATING",supporting,veto
    if len(unique)>=2:return "PERSISTENT_IMPROVEMENT",supporting,[]
    positive=[n for n,x in axes.items() if x["trajectory"]["latest_transition"]=="IMPROVING"]; negative=[n for n,x in axes.items() if x["trajectory"]["latest_transition"]=="DETERIORATING"]
    if positive and negative:return "MIXED_TRANSITION",positive,negative
    if positive:return "EARLY_IMPROVEMENT",positive,[]
    if negative:return "DETERIORATING",[],negative
    return "STABLE",[],[]

class _Epoch:
    """Five observations cover all recent windows. Totals and span cover all history."""
    def __init__(self):
        self.recent = deque(maxlen=5)
        self.count = self.up = self.down = 0
        self.first = None

    def add(self, session, state, ranks):
        if self.recent:
            change = ranks[state] - ranks[self.recent[-1]["state"]]
            self.up += change > 0
            self.down += change < 0
        else:
            self.first = session
        self.count += 1
        self.recent.append({"session": session, "state": state})


class _History:
    """Per ticker and axis. Unavailable rows neither reset nor advance the policy epoch."""
    def __init__(self):
        self.total = self.valid = 0
        self.epochs = {}
        self.latest = self.previous = None

    def observe(self, name, axis):
        self.total += 1
        if axis["state"] != "UNAVAILABLE":
            self.previous, self.latest = self.latest, axis.get("policy_epoch")
            self.valid += 1
            if self.latest not in self.epochs:
                self.epochs[self.latest] = _Epoch()
            self.epochs[self.latest].add(axis["session"], axis["state"], RANK[name])
        epoch = self.epochs.get(self.latest) or _Epoch()
        result = _trajectory(name, epoch.recent)
        if self.latest and self.valid > 1 and self.latest != self.previous:
            result["latest_transition"] = result["recent_direction"] = (
                fundamental_signals.NOT_COMPARABLE_POLICY_CHANGE)
        result.update(
            valid_observation_count=epoch.count,
            policy_epoch_excluded_observation_count=self.valid - epoch.count,
            unavailable_observation_count=self.total - epoch.count,
            continuity_state=("CONTIGUOUS_RETAINED_OBSERVATIONS" if self.total == epoch.count
                              else "GAPS_OR_UNAVAILABLE_OBSERVATIONS"),
            improving_transitions=epoch.up, deteriorating_transitions=epoch.down,
            unchanged_transitions=max(0, epoch.count - 1) - epoch.up - epoch.down,
        )
        result["retained_session_span"]["first"] = epoch.first
        return result


def _session_records(item, histories):
    snapshot=item["snapshot"]; inv=item["inventory"]; session=snapshot["session"]
    for ticker,sealed in sorted((snapshot.get("records") or {}).items()):
        decision=(sealed or {}).get("integrated_decision_at_t0") if isinstance(sealed,Mapping) else None
        projected = sealed.get("velocity_axes") if item.get("axis_projection") is True and isinstance(sealed, Mapping) else None
        if projected is None and (not isinstance(decision,Mapping) or decision.get("ticker")!=ticker):continue
        if ticker not in histories:
            histories[ticker] = {n: _History() for n in AXES}
        prior = histories[ticker]
        axes={n:dict(projected[n]) if projected is not None else _axis(decision,n) for n in AXES}
        for n in AXES:
            axes[n]["session"]=session
            axes[n]["trajectory"]=prior[n].observe(n, axes[n])
        unavailable=[n for n,x in axes.items() if x["state"]=="UNAVAILABLE"]; quality="COMPLETE_RETAINED_EVIDENCE" if not unavailable else "PARTIAL_RETAINED_EVIDENCE" if len(unavailable)<len(AXES) else "INSUFFICIENT_RETAINED_EVIDENCE"; overall,support,contradict=_overall(axes,quality)
        yield {"ticker":ticker,"session":session,"source_sequence_index":prior[AXES[0]].total,"source_snapshot_identity":snapshot.get("snapshot_identity"),"source_integrated_decision_identity":sealed.get("integrated_decision_identity"),"source_operation_identity":snapshot.get("daily_session_operation_identity"),"source_paths":{"snapshot":inv.get("snapshot_path"),"canonical_handoff":inv.get("canonical_handoff_path"),"operation_manifest":inv.get("operation_manifest_path")},"axes":axes,"evidence_quality":{"state":quality,"unavailable_axes":unavailable},"overall_transition_state":overall,"independent_supporting_axes":support,"contradicting_axes":contradict,"research_tier":RESEARCH_TIER,"is_actionable":False}

def build_artifact(*,qualified_snapshots:Sequence[Mapping[str,Any]],source_inventory:Sequence[Mapping[str,Any]]|None=None)->dict[str,Any]:
    histories={}; records=[]
    for item in sorted(qualified_snapshots,key=lambda x:str(x["snapshot"].get("session"))):
        records.extend(_session_records(item, histories))
    latest=records[-1]["session"] if records else None; cohort=[r for r in records if r["session"]==latest]
    artifact={"schema_version":"1.2.0","contract_version":CONTRACT_VERSION,"supersedes":{"contract_version":"multi_session_signal_velocity/v1.1","status":"SUPERSEDED_FOR_CATEGORICAL_ACCELERATION_TERMINOLOGY","old_artifacts_immutable":True},"research_tier":RESEARCH_TIER,"source_inventory":list(source_inventory or []),"records":records,"validation":{"retained_session_count":len(qualified_snapshots),"retained_sessions":[x["snapshot"]["session"] for x in qualified_snapshots],"record_count":len(records),"latest_session":latest,"latest_session_cohort_counts":dict(sorted(Counter(r["overall_transition_state"] for r in cohort).items())),"lead_time_diagnostic":{"status":"NOT_EVALUABLE_NO_FORWARD_OUTCOME_CONTRACT"},"false_transition_diagnostic":{"status":"NOT_EVALUABLE_NO_FORWARD_OUTCOME_CONTRACT"},"limits":["NO_FUTURE_PRICE_OR_OUTCOME_DATA","NO_SCORE_OR_PROBABILITY","MISSING_OBSERVATIONS_NOT_INTERPOLATED","CATEGORICAL_ORDINAL_RANKS_NOT_CARDINAL_ACCELERATION"]},"authority_boundary":{"retained_t0_only":True,"no_provider_or_network":True,"no_historical_reconstruction":True,"no_score_probability_or_recommendation":True,"no_execution_or_sizing":True,"is_actionable":False}}
    return _identity(artifact)
def build_from_retained_root(root:str|Path, *, progress_callback=None,
                             projection_receipt_root: Path | None = None)->dict[str,Any]:
    discovery = discover_retained_snapshots(root, project_axes=True,
        projection_receipt_root=projection_receipt_root, progress_callback=progress_callback)
    return build_artifact(qualified_snapshots=discovery["qualified_snapshots"], source_inventory=discovery["inventory"])
def write_immutable(path:str|Path,artifact:Mapping[str,Any])->Path:
    from stocklookup_core.acquisition.artifact_io import retain_immutable_file, AtomicWriteError
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix='.velocity-', suffix='.tmp', delete=False) as out:
            temporary = Path(out.name)
            for block in retention._json_bytes(artifact, pretty=True): out.write(block)
            out.flush(); os.fsync(out.fileno())
        try:
            retain_immutable_file(destination, temporary)
        except AtomicWriteError as exc:
            raise ValueError("IMMUTABLE_ARTIFACT_CONFLICT:"+str(destination)) from exc
        return destination
    finally:
        if temporary is not None: temporary.unlink(missing_ok=True)
