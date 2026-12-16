"""Read-only owner inspection of existing decision-intelligence projections."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import math
import re
from pathlib import Path

SOURCES = {
    "universe": ("current_universe_status_and_session_coverage_resolution/v1", "input_candidates"),
    "technical": ("same_session_technical_coverage_disposition/v1", "session"),
    "valuation": ("market_wide_current_valuation/v1", "valuation_session"),
    "intelligence": ("market_wide_current_corporate_intelligence/v1", "session"),
    "events": ("current_official_event_context/v1", "research_session"),
}


def configure_parser(sub):
    parser = sub.add_parser("research", help="Inspect explicit retained research; read-only, offline.")
    actions = parser.add_subparsers(dest="research_action", required=True)
    coverage = actions.add_parser("coverage", help="Full-universe coverage with optional ticker and retained panel context.")
    coverage.add_argument("--session", required=True)
    for name in SOURCES:
        coverage.add_argument("--" + name, type=Path, required=True, help="Exact retained artifact path.")
    coverage.add_argument("--ticker", action="append", default=[], help="Display focus ticker (repeatable); denominator stays complete.")
    coverage.add_argument("--panel", type=Path, help="Optional existing historical_temporal_research_panel/v1 JSON projection.")
    calibration = actions.add_parser("calibration", help="Descriptive outcome review; genuine maturity and population limits preserved.")
    calibration.add_argument("--feedback", type=Path, required=True)
    economics = actions.add_parser("economics", help="Selected company economics evidence packets; no structural or capital judgment.")
    economics.add_argument("--facts", type=Path, required=True, help="Exact already-qualified official JSONL overlay.")
    economics.add_argument("--cutoff", required=True, help="Explicit timezone-bearing consultation knowledge cutoff.")
    economics.add_argument("--ticker", action="append", required=True, help="Selected study ticker (repeatable); not a universe/peer cohort.")
    economics.add_argument("--canonical-packet", type=Path, help="Optional existing sealed decision packet reference; never enriched in place.")
    quality = actions.add_parser("financial-quality", help="Explain existing admitted earnings/cash evidence and valuation limits; offline, non-voting.")
    quality.add_argument("--fundamental", type=Path, required=True, help="Existing sealed market-wide current fundamental research projection; no raw/Hub intake.")
    quality.add_argument("--cutoff", required=True, help="Timezone-bearing consultation knowledge cutoff.")
    quality.add_argument("--ticker", action="append", required=True)
    quality.add_argument("--format", choices=("json", "markdown"), default="json")
    currency = actions.add_parser("financial-currency", help="Selected financial reporting basis and source/cutoff reconciliation; offline opt-in.")
    currency.add_argument("--financial-product", type=Path, required=True, help="Exact financial_analysis_product_integration/v1 JSON.")
    currency.add_argument("--facts", type=Path, required=True, help="Exact existing official JSONL overlay; standing gates are rechecked.")
    currency.add_argument("--cohort-report", type=Path, help="Exact sealed financial-evidence refresh report with retained/check receipts.")
    currency.add_argument("--provider-observations", type=Path, help="Optional exact structured period-semantics JSONL or JSONL.gz; joins compact source refs.")
    currency.add_argument("--source-checks", type=Path, help="Optional explicit descriptive check/notice receipt JSONL; no authority or route admission.")
    currency.add_argument("--session", required=True)
    currency.add_argument("--cutoff", required=True)
    currency.add_argument("--ticker", action="append", required=True)
    currency.add_argument("--canonical-packet", type=Path, help="Optional sealed packet reference; no in-place enrichment or backdating.")
    currency.add_argument("--format", choices=("json", "markdown"), default="json")


def _session(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("INVALID_SESSION")
    return value


def _digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _decode(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("DUPLICATE_SOURCE_KEY")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError("NONFINITE_SOURCE_NUMBER")

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("NONFINITE_SOURCE_NUMBER")
        return number

    body = json.loads(text, object_pairs_hook=unique, parse_constant=nonfinite, parse_float=finite_float)
    if not isinstance(body, dict):
        raise ValueError("SOURCE_NOT_AN_OBJECT")
    return body


def _json(path):
    return _decode(path.read_text(encoding="utf-8"))


def _economics(args, paths):
    import stocklookup_core.portfolio.long_term_company_economics_evidence as economics
    from stocklookup_core.decision.human_ai_decision_evidence_packet import build_packet

    cutoff = economics._time(args.cutoff)
    tickers = [t.strip().upper() for t in args.ticker]
    if not tickers or len(tickers) > 32 or len(set(tickers)) != len(tickers):
        raise ValueError("ECONOMICS_INVALID_SELECTION")
    if any(not t or not t.isascii() or not t.isalnum() for t in tickers):
        raise ValueError("INVALID_TICKER")
    rows = []
    with paths["facts"].open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = _decode(line)
                if not isinstance(row.get("ticker"), str) or not row["ticker"]:
                    raise ValueError("ECONOMICS_FACT_SUBJECT_REQUIRED")
                rows.append(row)
    canonical = None
    if "canonical_packet" in paths:
        from stocklookup_core.decision import current_research_decision_packet as owner

        artifact = _json(paths["canonical_packet"])
        owner.replay(artifact)
        if any(artifact.get(k) != v for k, v in owner.content_identity(artifact).items()):
            raise ValueError("CANONICAL_PACKET_IDENTITY_MISMATCH")
        if date.fromisoformat(_session(artifact.get("research_session"))) > cutoff.date():
            raise ValueError("CANONICAL_PACKET_SESSION_AFTER_CONSULTATION")
        if not set(tickers) <= set(artifact["records"]):
            raise ValueError("CANONICAL_PACKET_SELECTED_SUBJECT_MISMATCH")
        canonical = {"artifact_identity": artifact["artifact_identity"], "research_session": artifact["research_session"],
                     "use": "REFERENCE_ONLY_NOT_PROOF_ECONOMICS_KNOWN_AT_DECISION_TIME"}
    matrices = [economics.build(ticker=t, knowledge_cutoff=args.cutoff, official_rows=rows) for t in sorted(tickers)]
    comparison = economics.compare_selected(matrices)
    packets = {m["ticker"]: build_packet(ticker=m["ticker"], company_economics=m,
                canonical_packet_identity=canonical["artifact_identity"] if canonical else None,
                sections={"comparison": {"company_economics_selected_comparison": {"claim": {"warning": True}, "value": comparison}}}) for m in matrices}
    return {"contract_version": economics.CONTRACT_VERSION, "knowledge_cutoff": args.cutoff,
            "temporal_use": "CONSULTATION_KNOWLEDGE_CUTOFF_NOT_SEALED_DECISION_TIME",
            "selection_basis": comparison["selection_basis"], "canonical_reference": canonical,
            "packets": packets, "comparison": comparison, "production": "OFFLINE_OPT_IN_ONLY"}


def _financial_quality(args, paths):
    import stocklookup_core.financial.market_wide_current_fundamental_research as owner
    from stocklookup_core.portfolio.long_term_company_economics_evidence import _time
    from stocklookup_core.financial.interim_earnings_cash_research import financial_quality_decision_bridge, render_financial_quality
    from stocklookup_core.decision.human_ai_decision_evidence_packet import build_packet

    source = _json(paths["fundamental"])
    if source.get("contract_version") != owner.CONTRACT_VERSION or any(
            source.get(k) != v for k, v in owner.content_identity(source).items()):
        raise ValueError("FINANCIAL_QUALITY_SOURCE_IDENTITY_INVALID")
    boundary = _time(args.cutoff)
    source_cutoff = _time(source.get("session_cutoff"))
    if source_cutoff > boundary or _session(source.get("research_session")) != source_cutoff.date().isoformat():
        raise ValueError("FINANCIAL_QUALITY_SOURCE_CUTOFF_INVALID")
    tickers = [t.strip().upper() for t in args.ticker]
    if not tickers or len(tickers) > 32 or len(set(tickers)) != len(tickers) or any(not re.fullmatch(r"[A-Z0-9]{1,16}", t) for t in tickers):
        raise ValueError("INVALID_BOUNDED_TICKER_SELECTION")
    if not isinstance(source.get("records"), dict):
        raise ValueError("FINANCIAL_QUALITY_SOURCE_RECORDS_INVALID")
    records, packets = {}, {}
    for ticker in sorted(tickers):
        record = source["records"].get(ticker)
        if record is not None and not isinstance(record, dict):
            raise ValueError("FINANCIAL_QUALITY_SOURCE_RECORDS_INVALID")
        # Re-check field receipts at the ORIGINAL source cutoff as well as the
        # consultation cutoff; a forged future field cannot ride an older seal.
        bridge = financial_quality_decision_bridge(record, ticker=ticker, knowledge_cutoff=source["session_cutoff"])
        bridge["knowledge_cutoff"] = args.cutoff
        bridge["source_session"] = source["research_session"]
        bridge["source_cutoff"] = source["session_cutoff"]
        bridge["source_artifact_identity"] = source["artifact_identity"]
        bridge["temporal_use"] = "RETAINED_PROJECTION_AT_SOURCE_CUTOFF_NOT_NEW_FACTS_OR_HISTORICAL_PIT_PROOF"
        records[ticker] = bridge
        packets[ticker] = build_packet(ticker=ticker, sections={
            "stock": {"financial_quality_research": {"claim": {"warning": True}, "value": bridge}},
            "uncertainty": {"financial_quality_unknowns": {"claim": {"warning": True}, "value": bridge["unknowns"]}},
            "counter_thesis": {"financial_quality_thesis_tests": {"claim": {"warning": True}, "value": bridge["thesis_tests"]}}})
    return {"contract_version": "financial_quality_decision_bridge/v1", "records": records, "packets": packets,
            "source_artifact_identity": source["artifact_identity"], "source_session": source["research_session"],
            "knowledge_cutoff": args.cutoff, "presentation": "\n\n".join(render_financial_quality(r) for r in records.values()),
            "production": "OFFLINE_OPT_IN_ONLY", "non_voting": True, "is_actionable": False}


def _financial_currency(args, paths):
    import gzip
    from stocklookup_core.financial import financial_reporting_currency as currency
    from stocklookup_core.decision.human_ai_decision_evidence_packet import build_packet

    tickers = [t.strip().upper() for t in args.ticker]
    if not tickers or len(tickers) > 32 or len(set(tickers)) != len(tickers) or any(not re.fullmatch(r"[A-Z0-9]{1,16}", t) for t in tickers):
        raise ValueError("INVALID_BOUNDED_TICKER_SELECTION")

    def rows(name):
        if name not in paths:
            return []
        path = paths[name]
        opener = gzip.open if path.suffix == ".gz" else open
        selected = []
        with opener(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    row = _decode(line)
                    if not isinstance(row.get("ticker"), str) or not row["ticker"]:
                        raise ValueError("FINANCIAL_SOURCE_SUBJECT_REQUIRED")
                    if row["ticker"] in tickers:
                        selected.append(row)
        return selected

    projection = currency.build(financial_product=_json(paths["financial_product"]), official_rows=rows("facts"),
        tickers=tickers, decision_session=_session(args.session), knowledge_cutoff=args.cutoff,
        cohort_report=_json(paths["cohort_report"]) if "cohort_report" in paths else None,
        provider_observations=rows("provider_observations"), source_checks=rows("source_checks"))
    canonical = None
    if "canonical_packet" in paths:
        from stocklookup_core.decision import current_research_decision_packet as owner

        packet = _json(paths["canonical_packet"])
        owner.replay(packet)
        if any(packet.get(k) != v for k, v in owner.content_identity(packet).items()):
            raise ValueError("CANONICAL_PACKET_IDENTITY_MISMATCH")
        if _session(packet.get("research_session")) > args.session or not set(tickers) <= set(packet["records"]):
            raise ValueError("CANONICAL_PACKET_SESSION_OR_SUBJECT_MISMATCH")
        canonical = {"artifact_identity": packet["artifact_identity"], "research_session": packet["research_session"],
                     "use": "REFERENCE_ONLY_NOT_PROOF_FINANCIAL_CONTEXT_KNOWN_AT_DECISION_TIME"}
    packets = {t: build_packet(ticker=t, decision_session=args.session, financial_reporting_currency=projection,
                              canonical_packet_identity=canonical["artifact_identity"] if canonical else None,
                              sections={"comparison": {"financial_reporting_selected_comparison": {"claim": {"warning": True},
                                        "value": projection["selected_comparison"]}}}) for t in sorted(tickers)}
    return {"contract_version": currency.CONTRACT_VERSION, "projection": projection, "packets": packets,
            "canonical_reference": canonical, "presentation": currency.render_markdown(projection), "production": "OFFLINE_OPT_IN_ONLY"}


def inspect(args):
    # Hash before and after projection: a changing file never produces a success.
    names = {"coverage": list(SOURCES), "calibration": ["feedback"], "economics": ["facts"],
             "financial-currency": ["financial_product", "facts"], "financial-quality": ["fundamental"]}[args.research_action]
    if args.research_action == "financial-currency":
        names.extend(name for name in ("cohort_report", "provider_observations", "source_checks", "canonical_packet") if getattr(args, name, None))
    if args.research_action == "coverage" and args.panel:
        names.append("panel")
    if args.research_action == "economics" and args.canonical_packet:
        names.append("canonical_packet")
    paths = {name: getattr(args, name).resolve(strict=True) for name in names}
    before = {name: _digest(path) for name, path in paths.items()}
    if args.research_action == "coverage":
        import stocklookup_core.decision.decision_intelligence_coverage_calibration as spine
        session = _session(args.session)
        bodies = {}
        for name, (contract, session_key) in SOURCES.items():
            body = _json(paths[name])
            if body.get("contract_version") != contract:
                raise ValueError("SOURCE_CONTRACT_MISMATCH:" + name)
            declared = body.get(session_key)
            if name == "universe":
                declared = declared.get("resolved_completed_session") if isinstance(declared, dict) else None
            if declared != session:
                raise ValueError("SOURCE_SESSION_MISMATCH:" + name)
            if name != "events":
                records = body.get("records")
                if not isinstance(records, dict) or any(not isinstance(row, dict) for row in records.values()):
                    raise ValueError("SOURCE_RECORDS_MALFORMED:" + name)
            else:
                records = body.get("all_current_universe_event_records")
                if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
                    raise ValueError("SOURCE_RECORDS_MALFORMED:events")
            bodies[name] = body
        index = spine.join_coverage_artifacts(session=session, **bodies)
        tickers = tuple(dict.fromkeys(t.strip().upper() for t in args.ticker)) or spine.FOCUS_TICKERS
        if any(not t or not t.isascii() or not t.isalnum() for t in tickers):
            raise ValueError("INVALID_TICKER")
        historical = None
        if args.panel:
            from stocklookup_core.research import historical_temporal_research_panel as panel
            historical = _json(paths["panel"])
            if historical.get("contract_version") != panel.CONTRACT_VERSION or not isinstance(historical.get("rows"), list):
                raise ValueError("PANEL_CONTRACT_MISMATCH")
            for row in historical["rows"]:
                if not isinstance(row, dict) or _session(row.get("session")) > session:
                    raise ValueError("PANEL_FUTURE_SESSION")
                if not isinstance(row.get("fields"), dict):
                    raise ValueError("PANEL_FIELDS_MALFORMED")
        reports = spine.focus_reports(index, historical, tickers=tickers)
        if historical is None:
            for report in reports.values():
                report["retention_limitation"] = "HISTORICAL_PANEL_NOT_SUPPLIED"
        result = {
            "contract_version": spine.CONTRACT_VERSION,
            "session": session,
            "coverage_index_identity": index["index_identity"],
            "coverage_summary": index["summary"],
            "focus": reports,
            "historical_context_supplied": historical is not None,
            "temporal_use": "CURRENT_RESEARCH_INSPECTION_NOT_PIT",
        }
    elif args.research_action == "economics":
        result = _economics(args, paths)
    elif args.research_action == "financial-currency":
        result = _financial_currency(args, paths)
    elif args.research_action == "financial-quality":
        result = _financial_quality(args, paths)
    else:
        import stocklookup_core.decision.decision_outcome_calibration_review as calibration
        import stocklookup_core.decision.prospective_decision_outcome_feedback as feedback
        from stocklookup_core.evidence.feedback_publication import open_feedback
        feedback_reader = open_feedback(paths["feedback"])
        feedback_closure = feedback_reader.verify("full")["closure"]
        metadata = {}

        def retain_header(key, value):
            if key == "contract_version":
                metadata[key] = value

        rows = []
        for record in calibration.iter_feedback_records(paths["feedback"], on_metadata=retain_header):
            rows.extend(calibration.compact_horizons(record))
        if metadata.get("contract_version") != feedback.CONTRACT_VERSION:
            raise ValueError("SOURCE_CONTRACT_MISMATCH:feedback")
        result = calibration.review_observations(rows)
        result["temporal_use"] = "RETAINED_OUTCOME_REVIEW_NOT_DECISION_TIME"
        if feedback_reader.verify("full")["closure"] != feedback_closure:
            raise ValueError("SOURCE_CHANGED_DURING_INSPECTION")
        result["feedback_dependency_closure"] = [
            {"name": Path(path).name, "sha256": digest} for path, digest in sorted(feedback_closure.items())]
    if before != {name: _digest(path) for name, path in paths.items()}:
        raise ValueError("SOURCE_CHANGED_DURING_INSPECTION")
    result.update(status="AVAILABLE", persisted=False, authority_effect="NONE",
                  source_references={name: {"name": path.name, "sha256": before[name]} for name, path in paths.items()},
                  source_reference_limit="BYTE_REFERENCES_ONLY_NOT_TRUST_OR_AUTHORITY_QUALIFICATION")
    return result


def run(args):
    try:
        result = inspect(args)
        payload = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError) as exc:
        # Do not expose host paths or source bodies in an error report.
        reason = str(exc).split(":", 1)[0] if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError) else type(exc).__name__
        if not re.fullmatch(r"[A-Z][A-Z0-9_]+", reason):
            reason = type(exc).__name__
        print(json.dumps({"status": "UNAVAILABLE", "reason": reason, "persisted": False, "authority_effect": "NONE"}))
        return 2
    print(result["presentation"] if getattr(args, "format", "json") == "markdown" else payload)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    configure_parser(sub)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
