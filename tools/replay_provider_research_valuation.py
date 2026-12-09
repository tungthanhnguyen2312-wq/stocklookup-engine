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
from stocklookup_core.financial import provider_financial_monetary_basis_verdict as monetary_verdict
from stocklookup_core.evidence.entity_classification_contract import resolve_current_research_entity_applicability

METRICS = ("market_cap", "P/E", "P/E_TTM", "P/B", "P/B_CURRENT_RESEARCH", "P/S", "P/S_TTM",
           "EPS", "EPS_TTM_PROXY_CURRENT_SHARES", "EPS_TTM_WEIGHTED_AVG", "BVPS", "EBITDA", "EV", "EV/EBITDA", "EV/Sales",
           "earnings_yield", "earnings_yield_TTM", "ROE", "ROA", "ROE_TTM", "ROA_TTM")
FOCUS = ("HPG", "SSI", "PAN", "POW", "EVF", "ACB", "BID", "CTG", "HDB", "MBB", "TCB", "VCB", "VPB")
FIELDS = d3.PARENT | {"shareholders_equity", "total_equity", "revenue", "operating_profit",
                     "depreciation_and_amortization", "total_interest_bearing_debt", "cash_and_cash_equivalents", "total_assets",
                     d3.WEIGHTED_SHARES} | d3.DEBT_COMPONENTS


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


def replay(evidence_root: Path, session: str, *, unblock: bool = False, vietstock_owner_root: Path | None = None):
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
    verdict = monetary_verdict.resolve(ROOT) if unblock else None
    entity_authority = resolve_current_research_entity_applicability(list(raw["records"])) if unblock else None
    excluded = Counter()
    semantic_count = 0
    inventory = Counter()
    parent_mappings = Counter()
    digest = hashlib.sha256()
    with gzip.open(facts_path, "rb") as stream:
        for line in stream:
            digest.update(line)
            item = json.loads(line)
            semantic_count += 1
            if item.get("source_status") == "provider_reported":
                src = item.get("source_lineage") or {}
                inventory[(str(src.get("provider")), str(item.get("statement_family")),
                           str(item.get("period_semantic_state")))] += 1
                if item.get("canonical_metric") in d3.PARENT:
                    parent_mappings[(str(src.get("provider")), str(src.get("raw_item_id")), item["canonical_metric"])] += 1
            if item.get("canonical_metric") in FIELDS and d3.retain_candidate(item):
                rows_by_ticker[item.get("ticker")].append(item)
                _, reason = d3.rights_grant(item, rights)
                if reason:
                    excluded[(str((item.get("source_lineage") or {}).get("provider")), item["canonical_metric"], reason)] += 1
    expected = semantic["facts_payload"]
    # The payload binding is a digest over canonical JSONL, not the gzip container.
    if digest.hexdigest() != expected["canonical_jsonl_sha256"] or semantic_count != expected["record_count"]:
        raise ValueError("SEMANTIC_FACTS_PAYLOAD_BINDING_MISMATCH")
    owner_rows = []
    if vietstock_owner_root is not None:
        from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
        policy = owner_store.load_policy(ROOT)
        if (vietstock_owner_root / "MANIFEST.jsonl").is_file():
            # Read-only landing replay: rebuild the corrected extractor output
            # in scratch; never modify the retained 1.0.0 normalized snapshots.
            import tempfile
            from stocklookup_core.financial.vietstock_owner_export_import import import_exports
            entries = [json.loads(line) for line in (vietstock_owner_root / "MANIFEST.jsonl").read_text(encoding="utf-8").splitlines()]
            paths = sorted({vietstock_owner_root / entry["file"] for entry in entries})
            for entry in entries:
                path = vietstock_owner_root / entry["file"]
                if source_hash(path) != entry["sha256"]:
                    raise ValueError("OWNER_EXPORT_MANIFEST_HASH_MISMATCH")
            with tempfile.TemporaryDirectory(dir=ROOT / ".stocklookup/scratch") as scratch:
                manifests = import_exports(paths, Path(scratch))
                combined = next((m for m in manifests if m["snapshot_kind"] == "SOURCE_SET"), manifests[-1])
                snapshot = Path(scratch) / combined["snapshot_sha256"]
                pin = owner_store._pin_from_manifest(combined, policy)
                d3.verify_owner_snapshot(snapshot, pin)
                owner_rows = d3.load_owner_rows(snapshot_dir=snapshot, pin=pin)
        else:
            manifest = json.loads((vietstock_owner_root / "manifest.json").read_bytes())
            pin = owner_store._pin_from_manifest(manifest, policy)
            d3.verify_owner_snapshot(vietstock_owner_root, pin)
            owner_rows = d3.load_owner_rows(snapshot_dir=vietstock_owner_root, pin=pin)
        if not owner_rows:
            raise ValueError("V_OWNER_REPLAY_SNAPSHOT_ABSENT")
    owner_by_ticker = defaultdict(list)
    for item in owner_rows:
        owner_by_ticker[item["ticker"]].append(item)
    before, after = coverage_counter(), coverage_counter()
    public_status_only, public_values_withheld, public_reasons = Counter(), Counter(), Counter()
    focus, footprint, changes, seen = {}, [], Counter(), set()
    groups = {}
    diagnoses = {}
    scope_transport = Counter()
    debt_lineage_repairs = 0

    def consume(ticker, row):
        nonlocal debt_lineage_repairs
        seen.add(ticker)
        original = row["methods"]
        raw_record = raw["records"].get(ticker) or {}
        share = raw_record.get("share_basis_input") or {}
        entity = row.get("entity_class") or "unknown"
        resolved = ((entity_authority or {}).get("records") or {}).get(ticker) or {}
        if entity == "unknown" and resolved.get("applicability_status") == "RESOLVED":
            entity = resolved["entity_class"]
        if unblock:
            original = copy.deepcopy(original)
            d3.apply(original, ticker=ticker, entity=row.get("entity_class") or "unknown", session=session,
                     rows=rows_by_ticker.get(ticker, ()), share=share, market_cap=original.get("market_cap") or {}, rights=rights)
        if vietstock_owner_root is not None:
            original = copy.deepcopy(row["methods"])
            d3.apply(original, ticker=ticker, entity=entity, session=session,
                     rows=rows_by_ticker.get(ticker, ()), share=share,
                     market_cap=original.get("market_cap") or {}, rights=rights, semantic_basis_verdict=verdict)
        tally(original, before)
        methods = copy.deepcopy(original if vietstock_owner_root is not None else row["methods"] if unblock else original)
        cap = methods.get("market_cap") or {}
        rows = rows_by_ticker.get(ticker, ())
        d3.apply(methods, ticker=ticker, entity=entity, session=session,
                 rows=[*rows, *owner_by_ticker.get(ticker, ())], share=share, market_cap=cap, rights=rights, semantic_basis_verdict=verdict)
        tally(methods, after)
        if unblock:
            group = (raw_record.get("financial_input") or {}).get("authority") or "EVALUATED_ONLY_NO_RAW"
            aggregate = groups.setdefault(group, {"tickers": 0, "before": coverage_counter(), "after": coverage_counter(),
                                                 "facts": Counter()})
            aggregate["tickers"] += 1
            tally(original, aggregate["before"])
            tally(methods, aggregate["after"])
            prepared = d3.prepare_rows(rows, verdict)
            parents = [r for r in rows if r["canonical_metric"] in d3.PARENT]
            equities = [r for r in rows if r["canonical_metric"] in {"shareholders_equity", "total_equity"}]
            flags = {"NO_PROVIDER_ROWS": not rows,
                     "NO_PARENT_PROFIT_ROWS": not any(r["canonical_metric"] in d3.PARENT for r in rows),
                     "NO_ANNUAL_PARENT_ROWS": not any(r["canonical_metric"] in d3.PARENT and r.get("period_semantic_state") == "ANNUAL" for r in rows),
                     "NO_TTM_PARENT_ROWS": not any(r["canonical_metric"] in d3.PARENT and r.get("period_semantic_state") == "TTM" for r in rows),
                     "NO_EQUITY_ROWS": not any(r["canonical_metric"] in {"shareholders_equity", "total_equity"} for r in rows),
                     "ENTITY_UNKNOWN_RAW": raw_record.get("entity_class") == "unknown",
                     "ENTITY_UNKNOWN_EVALUATED": row.get("entity_class") == "unknown",
                     "ENTITY_UNKNOWN_AFTER_LAYERED_RESOLUTION": entity == "unknown",
                     "SHARE_BASIS_UNAVAILABLE": not (share.get("research_proxy_eligible") or share.get("authoritative_current_market_cap_eligible")),
                     "CAP_UNAVAILABLE": cap.get("status") not in {"READY", "RESEARCH_USABLE"}}
            for name, records in (("PARENT", parents), ("EQUITY", equities)):
                flags[name + "_ONLY_UNKNOWN_SCOPE"] = bool(records) and not any(
                    r.get("statement_scope") in {"consolidated", "standalone", "separate"} for r in records)
                flags[name + "_NO_MONETARY_ENVELOPE"] = bool(records) and not any(r.get("monetary_basis") for r in records)
            aggregate["facts"].update(k for k, v in flags.items() if v)
            for a, b in zip(rows, prepared):
                if a.get("statement_scope") != b.get("statement_scope"):
                    scope_transport[str((a.get("source_lineage") or {}).get("provider"))] += 1
                if b.get("derivation_evidence"):
                    debt_lineage_repairs += 1
            diagnoses[ticker] = {"group": group, "entity_before": row.get("entity_class"), "entity_after": entity,
                "flags": sorted(k for k, v in flags.items() if v),
                "row_count_by_provider_family": dict(Counter(str(r["source_lineage"]["provider"]) + ":" + r["statement_family"] for r in rows)),
                "P/E_before": original.get("P/E"), "P/E_after": methods.get("P/E"),
                "new_research_methods": [k for k in METRICS if (methods.get(k) or {}).get("status") == "RESEARCH_USABLE" and
                                         (original.get(k) or {}).get("status") not in {"READY", "RESEARCH_USABLE"}]}
        public = d3.project_surface({"valuation": {"method_diagnostics": methods}}, rights=rights)["valuation"]["method_diagnostics"]
        for key in METRICS:
            if (public.get(key) or {}).get("distribution_status") == "STATUS_ONLY":
                public_status_only[key] += 1
                public_reasons[public[key]["distribution_reason"]] += 1
                if d3.numeric((methods.get(key) or {}).get("value")):
                    public_values_withheld[key] += 1
            def numeric_leaks(value):
                if isinstance(value, dict):
                    return sum(numeric_leaks(v) for v in value.values())
                if isinstance(value, list):
                    return sum(numeric_leaks(v) for v in value)
                return int(d3.numeric(value))
            if methods.get(key, {}).get("provider") == "VietstockOwner" and numeric_leaks(public.get(key)):
                raise ValueError("PUBLIC_V_OWNER_NUMERIC_SUBTREE_LEAK:" + key)
            if d3.numeric((public.get(key) or {}).get("value")):
                raise ValueError("PUBLIC_REPLAY_VALUE_WITHOUT_DISTRIBUTION_PROOF:" + key)
        for key, value in original.items():
            if methods[key] != value:
                changes["existing_methods_changed"] += 1
                if (value.get("status") in {"READY", "RESEARCH_USABLE", "PE_NOT_MEANINGFUL", "NOT_APPLICABLE"}
                        and not d3.legacy_sector_ttm_na(key, value, entity)
                        and not (value.get("tier") == d3.TIER and methods[key].get("provider") == "VietstockOwner")
                        and not (key in {"P/B", "BVPS"} and entity in d3.FINANCIAL and not value.get("tier")
                                 and value.get("status") == "NOT_APPLICABLE"
                                 and value.get("blocker_reason_codes") == ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]
                                 and methods[key].get("provider") == "VietstockOwner")):
                    raise ValueError("OFFICIAL_OR_D2_PRECEDENCE_REGRESSION:" + ticker + ":" + key)
        encoder = lambda obj: len(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8"))
        footprint.append(encoder(methods) - encoder(original))
        if ticker in FOCUS:
            focus[ticker] = {"entity_class": entity, "metrics": {
                key: {"before": {k: (original.get(key) or {}).get(k) for k in ("status", "value", "period_basis", "blocker_reason_codes")},
                      "after": {k: (methods.get(key) or {}).get(k) for k in ("status", "value", "period_basis", "tier", "provider", "period_end", "statement_scope", "share_basis_label", "calculation_basis", "source_fact_refs", "blocker_reason_codes", "labels", *d3.TTM_FIELDS)},
                      "public": public.get(key)}
                for key in METRICS}}

    metadata, identity, count = stream_baseline(evaluated_path, consume)
    if identity != metadata["artifact_sha256"] or metadata.get("source_valuation_identity") != raw["artifact_identity"]:
        raise ValueError("EVALUATED_SOURCE_IDENTITY_OR_RAW_BINDING_MISMATCH")
    if set(raw["records"]) - seen:
        raise ValueError("RAW_NAMES_DROPPED_BY_EVALUATED_BASELINE")
    anchor_checks = []
    if unblock:
        contract = verdict["semantic_basis_registry"]["contracts"]["VCI:balance_sheet"]
        for anchor in contract["qualification_evidence"]["reconciliation"]["anchors"]:
            matches = [r for r in rows_by_ticker.get(anchor["ticker"], ())
                       if r["canonical_metric"] == anchor["canonical_metric"]
                       and r.get("native_period_label") == anchor["reporting_period"]
                       and r["source_lineage"]["provider"] == "VCI"]
            anchor_checks.append({"ticker": anchor["ticker"], "metric": anchor["canonical_metric"],
                "period": anchor["reporting_period"], "citation_id": anchor["citation_id"],
                "verdict_classification": anchor["classification"],
                "retained_value_matches_pinned_anchor": any(r["reported_value"] == anchor["provider_value"] for r in matches)})
        if any(not a["retained_value_matches_pinned_anchor"] for a in anchor_checks
               if a["verdict_classification"] == "EXACT_OR_DISPLAY_ROUNDED"):
            raise ValueError("PINNED_MONETARY_ANCHOR_RETAINED_VALUE_MISMATCH")
    # Input bytes must remain unchanged; this replay has no write route to them.
    for name, p in (("raw", raw_path), ("evaluated", evaluated_path), ("semantics", semantic_path), ("facts", facts_path)):
        if source_hash(p) != sources[name]["sha256"]:
            raise ValueError("READ_ONLY_INPUT_CHANGED:" + name)
    return {"task_id": "HL-20261129-CODEX-PE-UNBLOCK" if unblock else "HL-20261129-CODEX-D3-RIGHTS-ACTIVATION", "session": session,
            "mode": "RETAINED_EVALUATED_BASELINE_PLUS_D3_MATERIALIZATION_TAIL_NOT_FULL_DAILY_OR_PIT",
            "denominator": count, "raw_denominator": len(raw["records"]),
            "evaluated_names_without_raw_record": sorted(seen - set(raw["records"])),
            "sources": sources, "before": before, "after": after, "cohort": focus,
            "diagnostic_groups": groups, "ticker_diagnoses": diagnoses, "scope_transport_rows": scope_transport,
            "debt_lineage_repairs": debt_lineage_repairs,
            "monetary_basis_verdict_identity": (verdict or {}).get("artifact_identity"),
            "monetary_anchor_cross_checks": anchor_checks,
            "entity_authority_identity": (entity_authority or {}).get("artifact_identity"),
            "vietstock_owner_rows": len(owner_rows), "public_numeric_leaks": 0,
            "vietstock_owner_snapshot": pin if vietstock_owner_root is not None else None,
            "public_status_only": public_status_only,
            "public_values_withheld": public_values_withheld, "public_distribution_reasons": public_reasons,
            "rights_grants": len(rights.get("grants") or []), "provider_rows_evaluated": sum(map(len, rows_by_ticker.values())),
            "retained_provider_inventory": [{"provider": p, "family": f, "period_state": s, "rows": n}
                                             for (p, f, s), n in sorted(inventory.items())],
            "retained_parent_mappings": [{"provider": p, "raw_item_id": raw, "canonical_metric": metric, "rows": n}
                                         for (p, raw, metric), n in sorted(parent_mappings.items())],
            "rights_exclusions": [{"provider": p, "field": f, "reason": r, "rows": n} for (p, f, r), n in sorted(excluded.items())],
            "existing_methods_changed": changes["existing_methods_changed"],
            "added_compact_method_bytes": {"total": sum(footprint), "max_per_ticker": max(footprint), "mean_per_ticker": sum(footprint) / count},
            "limitations": ["No new grant or source qualification created", "No complete Daily rerun",
                            "V-OWNER joined with vendor dates only; not a historical PIT replay" if vietstock_owner_root is not None else "V-OWNER snapshot not supplied", "Official/D2 baseline preserved verbatim",
                            "No production writes or publication"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--session", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--vietstock-owner-root", type=Path, help="Read-only Owner landing directory or verified normalized snapshot")
    parser.add_argument("--unblock", action="store_true", help="Compare the D3 tail with/without the pinned metadata bridge")
    parser.add_argument("--baseline", type=Path, help="Exact prior replay: use its after counts/cohort as the before measurement")
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to((ROOT / ".stocklookup/scratch").resolve()):
        raise ValueError("OUTPUT_MUST_BE_WORKTREE_SCRATCH")
    result = replay(args.evidence_root.resolve(), args.session, unblock=args.unblock,
                    vietstock_owner_root=args.vietstock_owner_root.resolve() if args.vietstock_owner_root else None)
    if args.vietstock_owner_root:
        result["task_id"] = "HL-20261129-CODEX-VOWNER-D3-WIRING"
    if args.baseline:
        prior = json.loads(args.baseline.read_bytes())
        if any(prior.get(k) != result[k] for k in ("session", "sources", "denominator", "raw_denominator")):
            raise ValueError("COMPARISON_BASELINE_INPUT_IDENTITY_MISMATCH")
        missing = {"usable": 0, "research": 0, "blocked": result["denominator"], "N/A": 0,
                   "blocked_by_reason": {"NOT_MATERIALIZED": result["denominator"]}}
        result["before"] = {k: prior["after"].get(k, copy.deepcopy(missing)) for k in METRICS}
        for ticker, cohort in result["cohort"].items():
            for metric, item in cohort["metrics"].items():
                item["before"] = ((prior["cohort"].get(ticker) or {}).get("metrics", {}).get(metric) or {}).get(
                    "after", {"status": "NOT_MATERIALIZED", "value": None, "blocker_reason_codes": ["NOT_MATERIALIZED"]})
        result["comparison_baseline"] = {"sha256": source_hash(args.baseline), "measurement": "PRIOR_REPLAY_AFTER"}
        result["diagnostic_groups_comparison"] = "RECONSTRUCTED_D3_BEFORE_VS_CURRENT; top-level before uses exact saved PE-unblock baseline"
        result["task_id"] = "HL-20261129-CODEX-PE-TTM-r2"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("denominator", "rights_grants", "existing_methods_changed", "added_compact_method_bytes")}))


if __name__ == "__main__":
    main()
