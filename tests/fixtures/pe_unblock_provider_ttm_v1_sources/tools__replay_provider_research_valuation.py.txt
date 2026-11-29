"""Read-only D3 valuation-tail replay over an exact retained session baseline.

Does not run Daily, load credentials, publish, or rewrite any retained input.
Existing official/D2 evaluation is preserved; only the new D3 materialization
tail is replayed. This is not a new historical/PIT result.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import copy
import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.evidence.artifact_stream import ObjectStream, source_hash
from stocklookup_core.evidence.bounded_json import canonical_bytes
from stocklookup_core.financial.structured_financial_period_semantics import content_identity as semantic_identity
from stocklookup_core.valuation import provider_research_valuation as d3
from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import content_identity as raw_identity

METRICS = ("market_cap", "P/E", "P/E_TTM", "P/B", "P/B_CURRENT_RESEARCH", "P/S", "P/S_TTM",
           "EPS", "BVPS", "EBITDA", "EV", "EV/EBITDA", "EV/Sales", "earnings_yield", "ROE", "ROA")
FOCUS = ("HPG", "SSI", "PAN", "POW", "EVF")
FIELDS = d3.PARENT | {"shareholders_equity", "total_equity", "revenue", "operating_profit",
                     "depreciation_and_amortization", "total_interest_bearing_debt", "cash_and_cash_equivalents", "total_assets"}


def tally(methods, counter):
    for key in METRICS:
        item = methods.get(key) or {}
        status = item.get("status")
        if status == "READY":
            bucket = "usable"
        elif status == "RESEARCH_USABLE":
            bucket = "research"
        elif status == "NOT_APPLICABLE":
            bucket = "N/A"
        else:
            bucket = "blocked"
            reasons = item.get("blocker_reason_codes") or ["NOT_MATERIALIZED" if not item else status or "UNKNOWN"]
            counter[key]["blocked_by_reason"].update(reasons)
        counter[key][bucket] += 1


def coverage_counter():
    return {metric: {"usable": 0, "research": 0, "blocked": 0, "N/A": 0,
                     "blocked_by_reason": Counter()} for metric in METRICS}


def stream_baseline(path, consume):
    """Hash nested record envelopes without decoding their whole populations.

    Matches the existing record_artifact_loading envelope traversal; each record
    still passes ObjectStream's unchanged member limit and sorted/unique checks.
    """
    digest, metadata, count = hashlib.sha256(), {}, 0
    encode = lambda value: digest.update(canonical_bytes(value))
    def read_object(parser, *, root=False, record_container=False):
        nonlocal count
        digest.update(b"{")
        first = True
        for key in parser.members():
            include = not root or key not in {"artifact_identity", "artifact_sha256", "requested_at"}
            if include:
                if not first:
                    digest.update(b",")
                first = False
                encode(key)
                digest.update(b":")
            if include and key in {"records", "valuation_balance_sheet_divergence_context"} and parser.peek() == "{":
                read_object(parser, record_container=root and key == "records")
            else:
                value = parser.value()
                if include:
                    encode(value)
                if root and key != "records":
                    metadata[key] = value
                if record_container:
                    consume(key, value)
                    count += 1
        digest.update(b"}")
    with path.open(encoding="utf-8") as source:
        parser = ObjectStream(source)
        read_object(parser, root=True)
        if parser.peek():
            raise ValueError("ACCEPTANCE_TRAILING_JSON")
    return metadata, digest.hexdigest(), count


def replay(evidence_root: Path, session: str):
    ops = evidence_root / "operations-review"
    stamp = session.replace("-", "")
    raw_path = ops / f"market-wide-current-valuation-v1-{stamp}-session{stamp}/market_wide_current_valuation_artifact.json"
    evaluated_path = ops / f"financial-analysis-product-v2-{stamp}/current_research_valuation_context_artifact.json"
    semantic_dir = ops / "market-wide-structured-financial-period-semantics-v1-20260905"
    semantic_path = semantic_dir / "structured_financial_period_semantics_artifact.json"
    facts_path = semantic_dir / "structured_financial_period_semantics_facts.jsonl.gz"
    sources = {name: {"relative_path": p.relative_to(evidence_root).as_posix(), "sha256": source_hash(p)}
               for name, p in (("raw", raw_path), ("evaluated", evaluated_path), ("semantics", semantic_path), ("facts", facts_path))}
    raw = json.loads(raw_path.read_bytes())
    if raw.get("valuation_session") != session or raw_identity(raw)["artifact_sha256"] != raw["artifact_sha256"]:
        raise ValueError("RAW_SOURCE_IDENTITY_OR_SESSION_MISMATCH")
    semantic = json.loads(semantic_path.read_bytes())
    if semantic_identity(semantic)["artifact_sha256"] != semantic["artifact_sha256"]:
        raise ValueError("SEMANTIC_SOURCE_IDENTITY_MISMATCH")
    rows_by_ticker = defaultdict(list)
    rights = d3.load_rights()
    excluded = Counter()
    semantic_count = 0
    digest = hashlib.sha256()
    with gzip.open(facts_path, "rb") as stream:
        for line in stream:
            digest.update(line)
            item = json.loads(line)
            semantic_count += 1
            if item.get("canonical_metric") in FIELDS and item.get("source_status") == "provider_reported":
                rows_by_ticker[item.get("ticker")].append(item)
                _, reason = d3.rights_grant(item, rights)
                if reason:
                    excluded[(str((item.get("source_lineage") or {}).get("provider")), item["canonical_metric"], reason)] += 1
    expected = semantic["facts_payload"]
    # The payload binding is a digest over canonical JSONL, not the gzip container.
    if digest.hexdigest() != expected["canonical_jsonl_sha256"] or semantic_count != expected["record_count"]:
        raise ValueError("SEMANTIC_FACTS_PAYLOAD_BINDING_MISMATCH")
    before, after = coverage_counter(), coverage_counter()
    public_status_only, public_values_withheld, public_reasons = Counter(), Counter(), Counter()
    focus, footprint, changes, seen = {}, [], Counter(), set()

    def consume(ticker, row):
        seen.add(ticker)
        original = row["methods"]
        tally(original, before)
        methods = copy.deepcopy(original)
        raw_record = raw["records"].get(ticker) or {}
        share = raw_record.get("share_basis_input") or {}
        cap = methods.get("market_cap") or {}
        d3.apply(methods, ticker=ticker, entity=row.get("entity_class") or "unknown", session=session,
                 rows=rows_by_ticker.get(ticker, ()), share=share, market_cap=cap, rights=rights)
        tally(methods, after)
        public = d3.project_surface({"valuation": {"method_diagnostics": methods}}, rights=rights)["valuation"]["method_diagnostics"]
        for key in METRICS:
            if (public.get(key) or {}).get("distribution_status") == "STATUS_ONLY":
                public_status_only[key] += 1
                public_reasons[public[key]["distribution_reason"]] += 1
                if d3.numeric((methods.get(key) or {}).get("value")):
                    public_values_withheld[key] += 1
            if d3.numeric((public.get(key) or {}).get("value")):
                raise ValueError("PUBLIC_REPLAY_VALUE_WITHOUT_DISTRIBUTION_PROOF:" + key)
        for key, value in original.items():
            if methods[key] != value:
                changes["existing_methods_changed"] += 1
                if value.get("status") in {"READY", "RESEARCH_USABLE", "PE_NOT_MEANINGFUL"}:
                    raise ValueError("OFFICIAL_OR_D2_PRECEDENCE_REGRESSION")
        encoder = lambda obj: len(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8"))
        footprint.append(encoder(methods) - encoder(original))
        if ticker in FOCUS:
            focus[ticker] = {"entity_class": row.get("entity_class"), "metrics": {
                key: {"before": {k: (original.get(key) or {}).get(k) for k in ("status", "value", "period_basis", "blocker_reason_codes")},
                      "after": {k: (methods.get(key) or {}).get(k) for k in ("status", "value", "period_basis", "tier", "blocker_reason_codes")},
                      "public": public.get(key)}
                for key in METRICS}}

    metadata, identity, count = stream_baseline(evaluated_path, consume)
    if identity != metadata["artifact_sha256"] or metadata.get("source_valuation_identity") != raw["artifact_identity"]:
        raise ValueError("EVALUATED_SOURCE_IDENTITY_OR_RAW_BINDING_MISMATCH")
    if set(raw["records"]) - seen:
        raise ValueError("RAW_NAMES_DROPPED_BY_EVALUATED_BASELINE")
    # Input bytes must remain unchanged; this replay has no write route to them.
    for name, p in (("raw", raw_path), ("evaluated", evaluated_path), ("semantics", semantic_path), ("facts", facts_path)):
        if source_hash(p) != sources[name]["sha256"]:
            raise ValueError("READ_ONLY_INPUT_CHANGED:" + name)
    return {"task_id": "HL-20261129-CODEX-D3-RIGHTS-ACTIVATION", "session": session,
            "mode": "RETAINED_EVALUATED_BASELINE_PLUS_D3_MATERIALIZATION_TAIL_NOT_FULL_DAILY_OR_PIT",
            "denominator": count, "raw_denominator": len(raw["records"]),
            "evaluated_names_without_raw_record": sorted(seen - set(raw["records"])),
            "sources": sources, "before": before, "after": after, "cohort": focus,
            "public_status_only": public_status_only,
            "public_values_withheld": public_values_withheld, "public_distribution_reasons": public_reasons,
            "rights_grants": len(rights.get("grants") or []), "provider_rows_evaluated": sum(map(len, rows_by_ticker.values())),
            "rights_exclusions": [{"provider": p, "field": f, "reason": r, "rows": n} for (p, f, r), n in sorted(excluded.items())],
            "existing_methods_changed": changes["existing_methods_changed"],
            "added_compact_method_bytes": {"total": sum(footprint), "max_per_ticker": max(footprint), "mean_per_ticker": sum(footprint) / count},
            "limitations": ["No new grant or source qualification created", "No complete Daily rerun",
                            "Vietstock CLOSED inputs not joined", "Official/D2 baseline preserved verbatim",
                            "No production writes or publication"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--session", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to((ROOT / ".stocklookup/scratch").resolve()):
        raise ValueError("OUTPUT_MUST_BE_WORKTREE_SCRATCH")
    result = replay(args.evidence_root.resolve(), args.session)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("denominator", "rights_grants", "existing_methods_changed", "added_compact_method_bytes")}))


if __name__ == "__main__":
    main()
