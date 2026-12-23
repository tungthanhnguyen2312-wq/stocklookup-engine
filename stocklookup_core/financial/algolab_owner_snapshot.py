"""Offline, content-addressed Algolab owner-account financial research snapshots."""
from __future__ import annotations

import calendar
import hashlib
import json
import math
import re
from datetime import date, datetime
from pathlib import Path

from stocklookup_core.acquisition.artifact_io import atomic_write_json
from stocklookup_core.financial import monetary_basis_contract as basis

GRANT = "HL_OWNER_20261222_ALGOLAB_ACCOUNT_PERSONAL_RESEARCH"
PROVIDER = "AlgolabOwner"
STORE = "operations-review/algolab-owner-research-v1"
CLOCK = "VENDOR_DATES_ONLY_NOT_PIT"
SCHEMA = "algolab_owner_snapshot/v1"
# HL 2026-12-22 acceptance: algolab-recon-20261222/RECON_2026Q3.md,
# official consolidated samples HPG, PAN, NVL, PVD, PNJ, SSI; sole statement otherwise.
SCOPE_EVIDENCE = "VENDOR_SCOPE_VERIFIED_AGAINST_OFFICIAL_SAMPLE_20261222"
DA_EVIDENCE = "REPORTED_CF_DEPRECIATION_LINE"
PARENT_ITEM = {"BANK": "algolab_owner:bank:23000", "SECURITIES": "algolab_owner:securities:23003-23500",
               "INSURANCE": "algolab_owner:insurance:23000"}
LIMIT = 128 * 1024 * 1024
# Explicit code mappings, verified against retained form-specific labels.
MAPPINGS = {
    "NON_FINANCE": {
        "income": {"attributable_net_income": (23000,), "revenue": (21001,),
                   "operating_profit": (23110,), "profit_before_tax": (23800,)},
        "balance": {"total_equity": (14000,), "parent_equity": (14000, -14240),
                    "non_controlling_interests": (14240,), "total_assets": (12700,),
                    "cash_and_cash_equivalents": (11100,),
                    "borrowings_and_finance_leases": (13110, 13340)},
        "cash": {"operating_cash_flow": (32000,), "depreciation_and_amortization": (22230,)}
    },
    "BANK": {
        "income": {"attributable_net_income": (23000,), "revenue": (421701,),
                   "profit_before_tax": (23800,)},
        "balance": {"total_equity": (14000,), "parent_equity": (14000, -14240),
                    "total_assets": (12700,)},
        "cash": {},
    },
    "SECURITIES": {
        "income": {"attributable_net_income": (23003, -23500), "revenue": (21001,),
                   "operating_profit": (23110,), "profit_before_tax": (23800,)},
        "balance": {"total_equity": (14000,), "parent_equity": (14000, -14240),
                    "total_assets": (12700,), "cash_and_cash_equivalents": (11100,)},
        "cash": {},
    },
    "INSURANCE": {
        "income": {"attributable_net_income": (23000,), "revenue": (21001,),
                   "profit_before_tax": (23800,)},
        "balance": {"total_equity": (14000,), "parent_equity": (14000, -14240),
                    "non_controlling_interests": (14240,), "total_assets": (12700,)},
        "cash": {},
    },
}


def encode(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded(path, limit=LIMIT):
    if path.is_symlink() or path.stat().st_size > limit:
        raise ValueError("ALGOLAB_FILE_LIMIT")
    return path.read_bytes()


def quarter_index(label):
    if not re.fullmatch(r"\d{4}-Q[1-4]", label):
        raise ValueError("ALGOLAB_PERIOD_INVALID")
    return int(label[:4]) * 4 + int(label[-1]) - 1


def normalize(data, entry, *, quality_history=False):
    ticker, statement = entry["ticker"], entry["statement"]
    form = data["form"]
    if data["symbol"] != ticker or data["period"] != "quarter" or data["statement"] != statement:
        raise ValueError("ALGOLAB_RESPONSE_MISMATCH")
    periods = data["periods"]
    if len(periods) > 20 or len(set(periods)) != len(periods):
        raise ValueError("ALGOLAB_PERIOD_INVALID")
    indices = {quarter_index(p): p for p in periods}
    if not indices or data["lines"]["columns"] != ["code", "name", "level", "parent", *periods]:
        raise ValueError("ALGOLAB_COLUMNS_INVALID")
    lines = {}
    for line in data["lines"]["rows"]:
        code = int(line[0])
        if code in lines or len(line) != 4 + len(periods):
            raise ValueError("ALGOLAB_LINE_CONFLICT")
        lines[code] = dict(zip(periods, line[4:]))
    rows, flags = [], []
    target = max(indices)
    clock = datetime.fromisoformat(entry["fetched_utc"].replace("Z", "+00:00"))
    if clock.utcoffset() is None:
        raise ValueError("ALGOLAB_CLOCK_INVALID")
    def value(codes, index):
        label = indices.get(index)
        values = [lines.get(abs(c), {}).get(label) for c in codes]
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
            return None
        return sum(v if c > 0 else -v for c, v in zip(codes, values))
    for metric, codes in MAPPINGS.get(form, {}).get(statement, {}).items():
        def qualified(index):
            result = value(codes, index)
            if metric == "attributable_net_income" and result is not None:
                total = value((23003,), index)
                # Parent PAT can exceed total PAT when minority interests report a loss.
                # Retained CEO/CTD and official NVL/PNJ Q3 reconciliation prove this.
                nci = value((23500,), index)
                reconciled_loss = (total is not None and nci is not None and nci < 0
                                   and math.isclose(result, total - nci, rel_tol=1e-6, abs_tol=0.001))
                if total is None or (result > total + 0.000001 and not reconciled_loss):
                    flags.append({"ticker": ticker, "period": indices[index], "reason": "PARENT_EXCEEDS_TOTAL_OR_TOTAL_MISSING"})
                    return None
            return result
        if quality_history:
            windows = [(index, 1) for index in sorted(indices) if metric in {
                "attributable_net_income", "revenue", "operating_cash_flow", "parent_equity", "borrowings_and_finance_leases"}]
        else:
            windows = [(target, count) for count in ([1] if statement == "balance" else [1, 4])]
        for target, count in windows:
            window = list(range(target - count + 1, target + 1))
            values = [qualified(i) for i in window]
            if any(v is None for v in values):
                continue
            year, q = divmod(target, 4)
            month = (q + 1) * 3
            end = date(year, month, calendar.monthrange(year, month)[1])
            sy, sq = divmod(window[0], 4)
            operands = [f"{entry['sha256']}:{abs(c)}:{indices[i]}" for i in window for c in codes]
            fact = {"ticker": ticker, "canonical_metric": metric,
                    "reported_value": sum(values), "source_status": "provider_reported",
                    "lineage_complete": True, "statement_scope": "consolidated",
                    "scope_evidence": SCOPE_EVIDENCE,
                    "period_end": end.isoformat(), "native_period_label": indices[target],
                    "period_start": None if statement == "balance" else date(sy, sq * 3 + 1, 1).isoformat(),
                    "period_semantic_state": "POINT_IN_TIME_BALANCE_SHEET" if statement == "balance" else "TTM" if count == 4 else "STANDALONE_QUARTER",
                    "knowledge_available_at": clock.isoformat(), "knowledge_time_basis": CLOCK,
                    "source_class": "ALGOLAB-OWNER", "owner_derivation_method": "SUM_FOUR_REPORTED_STANDALONE_QUARTERS" if count == 4 else "REPORTED_QUARTER",
                    "ttm_operand_provenance": operands if count == 4 else None,
                    "monetary_basis": {"currency": "VND", "normalized_unit": "VND", "native_scale": "billion",
                                       "multiplier_to_vnd": 10**9, "basis_status": basis.RESEARCH_CONTRACT_QUALIFIED,
                                       "basis_source": "ALGOLAB_EVALUATED_BILLION_VND"},
                    "source_lineage": {"provider": PROVIDER, "source_file": "sha256:" + entry["sha256"],
                                       "source_sha256": entry["sha256"], "source_observation_ids": operands}}
            if metric == "attributable_net_income" and form in PARENT_ITEM:
                fact["source_lineage"]["raw_item_id"] = PARENT_ITEM[form]
            if metric == "depreciation_and_amortization":
                # HL accepted VAS indirect cash-flow line 02, including intangible fixed assets.
                fact["reported_metric_method"] = DA_EVIDENCE
            fact["source_lineage"]["fact_id"] = sha(encode(fact))
            fact["statement_form"] = form
            rows.append(fact)
    return rows, flags


def entity_form_conflict(rows, entity):
    expected = {"corporate": "NON_FINANCE", "bank": "BANK",
                "finance_company": "BANK", "securities": "SECURITIES",
                "insurance": "INSURANCE"}.get(entity)
    forms = {r.get("statement_form") for r in rows if r.get("statement_form")}
    return len(forms) > 1 or bool(forms and expected and forms != {expected})


def verify_rights(repo_root):
    grants = json.loads(bounded(repo_root / "config/provider_research_valuation_rights.json"))["grants"]
    if not any(g["grant_id"] == GRANT and g["provider"] == "Algolab"
               and g["status"] == "REVIEWED_ALLOWED" and g["derived_research"] is True
               and g["surfaces"] == {"LOCAL": "ALLOWED", "PRIVATE_CONSUMER": "ALLOWED",
                                     "PRIVATE_AI_HANDOFF": "DENY", "PUBLIC_DASHBOARD": "DENY"} for g in grants):
        raise ValueError("ALGOLAB_RIGHTS_UNAUTHORIZED")


def build(raw_store, output_store, *, repo_root, activate=False):
    verify_rights(repo_root)
    entries = {}
    for line in bounded(raw_store / "ledger.jsonl", 16 * 1024 * 1024).splitlines():
        entry = json.loads(line)
        entries[entry["ticker"], entry["statement"]] = entry
    rows, flags, inputs, quality_rows = [], [], [], []
    if len(entries) > 6000:
        raise ValueError("ALGOLAB_INPUT_LIMIT")
    for (ticker, statement), entry in sorted(entries.items()):
        if entry["status"] != "OK":
            continue
        if not re.fullmatch(r"[A-Z0-9]{1,12}", ticker) or statement not in {"income", "balance", "cash"}:
            raise ValueError("ALGOLAB_PATH_INVALID")
        raw = bounded(raw_store / "raw" / ticker / (statement + "_quarter.json"), 2 * 1024 * 1024)
        if sha(raw) != entry["sha256"] or len(raw) != entry["bytes"]:
            raise ValueError("ALGOLAB_LEDGER_MISMATCH")
        body = json.loads(raw)
        if body["status"] == "ok" and entry.get("form") is None and body["data"].get("form") is None:
            flags.append({"ticker": ticker, "statement": statement, "reason": "NO_STATEMENT_TABLE"})
            continue
        if body["status"] != "ok" or body["data"].get("form") != entry["form"]:
            raise ValueError("ALGOLAB_RESPONSE_INVALID")
        mapped, issues = normalize(body["data"], entry)
        rows.extend({key: value for key, value in row.items() if key != "statement_form"}
                    for row in mapped)
        history, _ = normalize(body["data"], entry, quality_history=True)
        quality_rows.extend(history)
        flags.extend(issues)
        inputs.append({k: entry[k] for k in ("ticker", "statement", "sha256", "bytes", "fetched_utc", "form")})
    payloads = {"quality_rows.jsonl": b"".join(map(encode, quality_rows)),
                "rows.jsonl": b"".join(map(encode, rows)),
                "facts.jsonl": b"".join(encode({"metric": r["canonical_metric"], "ticker": r["ticker"],
                    "period_end": r["period_end"], "period_semantics": r["period_semantic_state"],
                    "value": r["reported_value"], "operands": r["source_lineage"]["source_observation_ids"]})
                    for r in rows),
                "diagnostics.jsonl": b"".join(map(encode, flags))}
    manifest = {"schema": SCHEMA, "knowledge_clock": CLOCK, "inputs": inputs,
                "scope_evidence": SCOPE_EVIDENCE, "depreciation_evidence": DA_EVIDENCE,
                "hashes": {k: sha(v) for k, v in payloads.items()}, "row_count": len(rows)}
    identity = sha(encode(manifest))
    payloads["manifest.json"] = encode(manifest)
    folder = output_store / "snapshots" / identity
    folder.mkdir(parents=True, exist_ok=True)
    for name, raw in payloads.items():
        target = folder / name
        if not target.exists():
            try:
                with target.open("xb") as out:
                    out.write(raw)
            except FileExistsError:
                pass
        if bounded(target) != raw:
            raise ValueError("ALGOLAB_IMMUTABLE_CONFLICT")
    pointer = {"schema": SCHEMA, "snapshot_identity": identity}
    if activate:
        atomic_write_json(output_store / "ACTIVE_SNAPSHOT.json", pointer)
    return pointer


def load(retained_root, *, repo_root, pin=None, quality_history=False):
    try:
        verify_rights(repo_root)
        store = Path(retained_root) / STORE
        pointer = pin if pin is not None else json.loads(bounded(store / "ACTIVE_SNAPSHOT.json", 4096))
        identity = pointer["snapshot_identity"]
        if pointer["schema"] != SCHEMA or not re.fullmatch(r"[a-f0-9]{64}", identity):
            raise ValueError("ALGOLAB_POINTER_INVALID")
        folder = store / "snapshots" / identity
        manifest_raw = bounded(folder / "manifest.json", 16 * 1024 * 1024)
        if sha(manifest_raw) != identity:
            raise ValueError("ALGOLAB_MANIFEST_MISMATCH")
        manifest = json.loads(manifest_raw)
        if set(manifest["hashes"]) != {"rows.jsonl", "facts.jsonl", "diagnostics.jsonl", "quality_rows.jsonl"}:
            raise ValueError("ALGOLAB_MANIFEST_MEMBERS_INVALID")
        raw = bounded(folder / "rows.jsonl")
        if (sha(raw) != manifest["hashes"]["rows.jsonl"]
                or any(sha(bounded(folder / name)) != manifest["hashes"][name]
                       for name in ("facts.jsonl", "diagnostics.jsonl", "quality_rows.jsonl"))):
            raise ValueError("ALGOLAB_SNAPSHOT_MISMATCH")
        rows = [json.loads(line) for line in raw.splitlines()]
        if len(rows) != manifest["row_count"] or len(rows) > 100000:
            raise ValueError("ALGOLAB_ROW_LIMIT")
        if quality_history:
            history = bounded(folder / "quality_rows.jsonl")
            if sha(history) != manifest["hashes"]["quality_rows.jsonl"]:
                raise ValueError("ALGOLAB_QUALITY_SNAPSHOT_MISMATCH")
            rows = [json.loads(line) for line in history.splitlines()]
            if len(rows) > 100000:
                raise ValueError("ALGOLAB_QUALITY_ROW_LIMIT")
        forms = {entry["sha256"]: entry["form"] for entry in manifest["inputs"]}
        for row in rows:
            row["statement_form"] = forms[row["source_lineage"]["source_sha256"]]
            row["source_lineage"]["snapshot_identity"] = identity
        return rows, pointer
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return [], None
