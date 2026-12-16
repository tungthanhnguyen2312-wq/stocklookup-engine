"""Bounded retained-only reviewed-interim canonical ingress (no network, no acquisition).

Re-materializes the front-matter (review report) and statement pages of already retained
H1 2026 PDFs with the governed TSV-OCR path, proves the assurance state from the document,
regenerates the qualified facts, and (with --write) refreshes the existing official overlay.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.evidence.financial_evidence_currency_contract import DEFAULT_LANDING_ROOT, PUBLIC_ARTIFACT_DIR  # noqa: E402
from stocklookup_core.financial.financial_evidence_currency_refresh import PUBLIC_FACTS, PUBLIC_PRECEDENCE  # noqa: E402
from stocklookup_core.evidence.official_financial_assurance_evidence import resolve_document_assurance_evidence  # noqa: E402
from stocklookup_core.financial.official_financial_ocr_table_evidence import (  # noqa: E402
    materialize_tsv_pages, panel_facts_from_qualified_ocr, qualify_table_facts,
    resolve_scoped_statement_scope_evidence, resolve_scoped_unit_evidence,
    resolve_ambiguous_debt_line_code_cells,
)
from stocklookup_core.financial.reviewed_interim_canonical_ingress import (  # noqa: E402
    CONTRACT_VERSION, MILESTONE_ID, authority_projection, overlay_rows_from_panel_facts, precedence_row,
)

PERIOD = "2026-H1"
REPORT_NAME = "reviewed_interim_canonical_ingress_report.json"
EVIDENCE_SUBDIR = "currency-refresh-20260929"
PRIOR_H1_EVIDENCE_SUBDIR = "h1-2025-q3-20261124"
FRONT_MATTER_PAGES = (1, 2, 3, 4, 5, 6)
# Statement pages already identified by the prior geometry milestone; HPG is intentionally
# excluded (its unit blocker is not resolved by retained evidence).
DOCUMENTS = (
    {"ticker": "PNJ", "sha256": "db877169e7c19b4b81d60b37d5aab8f9938129a66b582c2229ffffebdca2a43d", "pages": (8, 9, 10, 11)},
    {"ticker": "PVD", "sha256": "a7360d2fc9a8a67a1535820813cda2bb8ef288466cd36c949e050c2f2a1b290a", "pages": (6, 7, 8, 9)},
    {"ticker": "VRE", "sha256": "7e9b9e39901a028972fff80bc1a4f9f5cab4c1526ce4029f9b853ccff6aeaac0", "pages": (7, 8, 10, 11, 12, 13)},
)


def ocr_page_text(page: Mapping[str, Any]) -> str:
    """OCR page text with one line per Tesseract line (block/paragraph/line), tokens in raw order.

    Line-based recognizers (unit, currency) need line boundaries; a page flattened to one line
    let any prose mention of "đơn vị" on a front page be parsed as a page-wide unit claim.
    Whitespace-normalized span checks are unaffected.
    """
    lines: dict[tuple[int, int, int], list[str]] = {}
    tokens = (page.get("ocr_derived_text_evidence") or {}).get("tokens") or []
    for token in sorted(tokens, key=lambda token: int(token.get("raw_token_order", 0))):
        h = token.get("tsv_hierarchy") or {}
        key = (int(h.get("block_num", 0)), int(h.get("par_num", 0)), int(h.get("line_num", 0)))
        lines.setdefault(key, []).append(str(token.get("text") or ""))
    return "\n".join(" ".join(words) for _, words in sorted(lines.items()))


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _record(evidence_root: Path, sha256: str) -> dict[str, Any]:
    manifest = json.loads((evidence_root / "official_document_acquisition_manifest.json").read_text(encoding="utf-8"))
    matches = [row for row in manifest["records"] if row.get("sha256") == sha256]
    if len(matches) != 1 or matches[0].get("acquisition_status") != "retained":
        raise ValueError("RETAINED_DOCUMENT_NOT_UNIQUE")
    return matches[0]


def run(*, landing_root: Path, document_specs=DOCUMENTS, reporting_period: str = PERIOD,
        allow_audited_annual_context: bool = False, annual_context_known_at: str | None = None,
        resolve_cash_flow_code_cells: bool = False, evidence_subdir: str | None = None,
        front_matter_pages=FRONT_MATTER_PAGES, allow_unqualified_native_fallback: bool = False,
        interim_qualified_at: str | None = None, normalize_superscript_digits: bool = False,
        allow_prior_h1_operands: bool = False) -> dict[str, Any]:
    from stocklookup_core.evidence.financial_evidence_currency_contract import COHORT, TARGET_PERIODS
    from stocklookup_core.evidence.official_ocr_layout_proof import layout_for
    prior_h1 = (allow_prior_h1_operands and reporting_period == "2025-H1"
                and all((layout_for(s["sha256"]) or {}).get("reporting_period") == "2025-H1"
                        and (layout_for(s["sha256"]) or {}).get("ticker") == s["ticker"] for s in document_specs))
    evidence_subdir = evidence_subdir or (PRIOR_H1_EVIDENCE_SUBDIR if prior_h1 else EVIDENCE_SUBDIR)
    if ((reporting_period not in TARGET_PERIODS and not prior_h1) or len(document_specs) > 3
            or any(s["ticker"] not in COHORT for s in document_specs)
            or not 1 <= len(front_matter_pages) <= 8
            or len(set(front_matter_pages)) != len(front_matter_pages)
            or any(not isinstance(p, int) or not 1 <= p <= 8 for p in front_matter_pages)
            or Path(evidence_subdir).name != evidence_subdir or evidence_subdir in {".", ".."}
            or sum(len(front_matter_pages)+len(s["pages"]) for s in document_specs) > 40):
        raise ValueError("RETAINED_OCR_BATCH_OUTSIDE_BOUNDED_CONTRACT")
    if reporting_period == "2025" and not allow_audited_annual_context:
        raise ValueError("AUDITED_ANNUAL_CONTEXT_REQUIRES_EXPLICIT_SCOPE")
    evidence_root = landing_root / evidence_subdir
    annual_known = annual_context_known_at or datetime.now(timezone.utc).isoformat()
    documents, overlay_rows, precedence, ocr_reads, materializations = [], [], [], 0, []
    proofs: list[dict[str, Any]] = []
    for spec in document_specs:
        record = _record(evidence_root, spec["sha256"])
        if record.get("reporting_period") != reporting_period:
            raise ValueError("RETAINED_DOCUMENT_PERIOD_BINDING_MISMATCH")
        known_at = record["observed_at"]
        if prior_h1:
            known_at = max((known_at, datetime.now(timezone.utc).isoformat()),
                           key=lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")))
        if interim_qualified_at is not None:
            # A rule admitted after the document was first observed makes its facts
            # later-known: qualification time is the floor, never the retained date.
            known_at = max((known_at, interim_qualified_at), key=lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")))
        if reporting_period == "2025":
            # Qualification is a conservative later bound when the retained batch
            # observation predates individual response completion. Never backdate it.
            known_at = max((known_at, annual_known), key=lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")))
        fallback = {"allow_unqualified_native_fallback": True} if allow_unqualified_native_fallback else {}
        if normalize_superscript_digits:
            # Existing governed adapter superscript_digit_to_ascii_non_amount/v1: years/labels only,
            # amount cells are never normalized (a damaged amount stays ambiguous).
            fallback["normalize_superscript_digits"] = True
        front = materialize_tsv_pages(record, evidence_root=evidence_root, pages=front_matter_pages, **fallback)
        statements = materialize_tsv_pages(record, evidence_root=evidence_root, pages=spec["pages"], **fallback)
        materializations.append({"ticker": spec["ticker"], "front": front, "statements": statements})
        ocr_reads += len(front_matter_pages) + len(spec["pages"])
        assurance = resolve_document_assurance_evidence(front)
        cells = (resolve_ambiguous_debt_line_code_cells(statements, record=record,
                    evidence_root=evidence_root, reporting_period=reporting_period,
                    include_operating_cash_flow=True) if resolve_cash_flow_code_cells else None)
        qualification = qualify_table_facts(
            statements, ticker=spec["ticker"], reporting_period=reporting_period,
            include_earnings_quality_components=reporting_period != "2025" or allow_audited_annual_context,
            scoped_unit_evidence=resolve_scoped_unit_evidence(statements),
            scoped_statement_scope_evidence=resolve_scoped_statement_scope_evidence(statements),
            line_code_cell_resolution=cells,
        )
        entry: dict[str, Any] = {
            "ticker": spec["ticker"], "document_sha256": spec["sha256"], "reporting_period": reporting_period,
            "observed_at": record["observed_at"], "knowledge_available_at": known_at,
            "assurance": {key: assurance.get(key) for key in (
                "state", "reason", "audit_or_review_status", "page_number", "scope_of_assurance", "matched_anchors",
                "evidence_id", "citation_id", "inheritance", "rendered_image_sha256",
                "title_span", "opinion_evidence", "materialization_id", "page_text_sha256")},
            "candidate_facts": [{"metric": fact["canonical_metric"], "value": fact["value"], "currency": fact["currency"],
                                 "source_unit_scale": fact["unit_scale"], "source_page": fact["source_lineage"]["source_page"],
                                 "line_code": fact["source_lineage"].get("line_code")} for fact in qualification["qualified_facts"]],
            "blocked_candidates": qualification["blocked_candidates"],
            "canonical_facts": [], "ingress_blocked": [],
        }
        if cells:
            entry["line_code_cell_resolution"] = cells
        if allow_unqualified_native_fallback:
            entry["native_fallback_pages"] = [{"page_number": page["page_number"],
                "route": page["route"], "native_failure_evidence": page.get("native_failure_evidence")}
                for materialization in (front, statements) for page in materialization["pages"]]
        if assurance["state"] == "QUALIFIED":
            from stocklookup_core.financial.financial_evidence_currency_refresh import _metadata_from_pages
            from official_source_registry import load_registry
            pages = {page['page_number']: ocr_page_text(page)
                     for materialization in (front, statements) for page in materialization['pages']}
            retained_path = (evidence_root / record['relative_path']).resolve()
            if not retained_path.is_relative_to(evidence_root.resolve()):
                raise ValueError('RETAINED_DOCUMENT_PATH_OUTSIDE_EVIDENCE_ROOT')
            retained_bytes = retained_path.read_bytes()
            metadata = _metadata_from_pages(pages, {**record,
                'immutable_bytes_verified':hashlib.sha256(retained_bytes).hexdigest()==record['sha256']})
            layout_proof = None
            from stocklookup_core.evidence.official_ocr_layout_proof import layout_for
            if layout_for(spec["sha256"]) is not None:
                layout_proof, metadata = _registered_layout_metadata(
                    record, spec, front, statements, metadata, front_matter_pages, retained_bytes)
                proofs.append(layout_proof)
            panel_facts = panel_facts_from_qualified_ocr(
                qualification, entity_type="corporate", statement_scope="consolidated",
                audit_or_review_status=assurance["audit_or_review_status"], assurance_evidence=assurance,
                document_metadata=metadata, source_record=record, retained_bytes=retained_bytes,
                source_registry=load_registry(), document_pages=pages, evidence_subdir=evidence_subdir,
                knowledge_available_at=known_at, observed_at=record["observed_at"],
                **({"ocr_layout_proof": layout_proof} if layout_proof is not None else {}),
            )
            rows, blocked = overlay_rows_from_panel_facts(panel_facts,
                allow_audited_annual_context=allow_audited_annual_context)
            entry["ingress_blocked"] = blocked
            for row in rows:
                # No exact-key legacy fact exists for an H1 flow (provider rows are quarterly); a
                # different-period legacy value would be NOT_COMPARABLE, never a match.
                projection = authority_projection(row)
                precedence.append(precedence_row(row, None))
                entry["canonical_facts"].append({
                    "metric": row["canonical_metric"], "value": row["normalized_value"], "currency": row["currency"],
                    "period": row["reporting_period"], "period_type": row["period_type"],
                    "period_start": row["period_start"], "period_end": row["period_end"],
                    "scope": row["statement_scope"], "source_unit_scale": row["source_unit_scale"],
                    "citation_id": row["citation_id"], "source_page": row["source_page"], "line_code": row["line_code"],
                    "audit_or_review_status": row["audit_or_review_status"], **projection})
            overlay_rows.extend(rows)
        documents.append(entry)
    report = {
        "contract_version": CONTRACT_VERSION, "milestone_id": MILESTONE_ID,
        "network_used": False, "raw_pdf_or_image_bytes_committed": False,
        "ocr_reads": {"front_matter_and_statement_pages": ocr_reads},
        "documents": documents,
        "candidate_fact_count": sum(len(item["candidate_facts"]) for item in documents),
        "canonical_fact_count": len(overlay_rows),
        "precedence_statuses": sorted({row["status"] for row in precedence}),
        "financial_v2_pin": {"authority_version": "2026-09-05.1", "changed": False},
        "semantic_identity": {
            "line_60": "net_income (total profit after tax); requires explicit row label",
            "line_61": "attributable_net_income (parent-attributable); requires explicit row label",
            "line_61_as_net_income": "FORBIDDEN",
            "historical_authority": "HISTORICAL_NET_INCOME_SEMANTIC_RECONCILIATION_REQUIRED",
            "historical_affected_known": ["HPG 2022 net_income=line61 (p3f13 semantic correction)",
                                          "HPG 2023 net_income=line61 (p3f13 semantic correction)",
                                          "annual OCR-path facts emitted by the pre-corrective STANDARD_FACT_RULES (line 61 as net_income); exhaustive count not audited"],
            "historical_rows_rewritten": False,
        },
        "valuation": {"pe_ttm_from_h1": False, "ps_ttm_from_h1": False, "pb_effect": "NONE"},
    }
    report["artifact_sha256"] = _hash(report)
    if proofs:
        report["ocr_layout_proofs"] = [{"document_sha256": p["document_sha256"], "proof_sha256": p["proof_sha256"],
                                        "layout": p["layout"]} for p in proofs]
        report.pop("artifact_sha256", None)
        report["artifact_sha256"] = _hash(report)
    return {"report": report, "overlay_rows": overlay_rows, "precedence_rows": precedence,
            "materializations": materializations, "ocr_layout_proofs": proofs, "evidence_root": str(evidence_root)}


def _registered_layout_metadata(record, spec, front, statements, metadata, front_matter_pages, retained_bytes):
    """Registered image-only layout: freeze the OCR proof and source currency/unit from statement pages.

    Only when the front matter states no currency/unit and every parsed declaration in the document
    agrees. Claims carry exact page/text spans with citation_kind statement_page_unit_declaration so
    admission replaces only the front-page unit recognizer check with the table-bound unit proof.
    """
    from stocklookup_core.evidence.official_ocr_layout_proof import (STATEMENT_UNIT_CITATION_KIND, build_ocr_proof,
                                           statement_unit_metadata_claims)
    from stocklookup_core.evidence.financial_metadata_envelope import qualify_document_metadata
    proof = build_ocr_proof(document_sha256=spec["sha256"], materializations=(front, statements))
    claims = dict(metadata.get("metadata_claims") or {})
    if all((claims.get(name) or {}).get("value") is not None for name in ("currency", "unit_scale")):
        return proof, metadata
    from stocklookup_core.evidence.financial_statement_unit_resolution import parse_explicit_unit_declaration
    unit = statement_unit_metadata_claims(proof, front_matter_pages, parse_explicit_unit_declaration)
    if unit is None:
        return proof, metadata
    span = {"citation_id": _hash({"doc": spec["sha256"], "page": unit["page"], "text": unit["text"]}),
            "document_sha256": spec["sha256"], "source_page": unit["page"], "text": unit["text"],
            "citation_kind": STATEMENT_UNIT_CITATION_KIND}
    claims["currency"] = {"value": unit["currency"], "evidence_span": span}
    claims["unit_scale"] = {"value": unit["unit_scale"], "evidence_span": span}
    document = dict(metadata.get("document") or {})
    candidate = {"issuer_identity": metadata.get("issuer_identity"), "entity_type": metadata.get("entity_type"),
                 "document": {**document, "sha256": document.get("document_sha256"),
                              "immutable_bytes_verified": hashlib.sha256(retained_bytes).hexdigest() == record["sha256"]},
                 "metadata": {**claims, **(metadata.get("optional_metadata_claims") or {})}}
    return proof, qualify_document_metadata(candidate)


def write_outputs(result: dict[str, Any], public_root: Path, *, preserve_other_periods: bool = False,
                  report_name: str = REPORT_NAME, preserve_other_documents: bool = False,
                  append_new_facts_only: bool = False) -> None:
    from stocklookup_core.financial.official_financial_filing_evidence import append_precedence_for_keys, official_fact_key
    from stocklookup_core.financial.official_financial_filing_evidence import plan_official_overlay_publication
    from stocklookup_core.evidence.official_document_qualification import admit_retained_financial_fact
    from stocklookup_core.evidence.official_document_qualification import _publish_official_artifacts
    # Publication is append-only for every mode: legacy preservation flags no longer
    # authorize removing or replacing any retained evidence row.
    if result.get("ocr_layout_proofs"):
        # Layout-proof rows never touch the byte-pinned legacy overlay.
        raise ValueError("LAYOUT_PROOF_RESULT_REQUIRES_write_layout_proof_outputs")
    path = public_root / PUBLIC_FACTS
    retained = path.read_bytes().decode("utf8") if path.exists() else ""
    plan = plan_official_overlay_publication(result["overlay_rows"], retained_text=retained,
                                             admission=admit_retained_financial_fact)
    if plan["text"] is None:
        return
    appended_keys = [official_fact_key(row) for row in plan["appended"]]
    prior_precedence = public_root / PUBLIC_PRECEDENCE
    old_precedence = prior_precedence.read_bytes().decode("utf8") if prior_precedence.exists() else ""
    report = dict(result["report"])
    report["overlay_write"] = {"policy": "APPEND_ONLY_NEW_EXACT_KEYS", "appended_fact_count": len(plan["appended"]),
                               "prior_fact_count": plan["prior_count"], "prior_facts_preserved": True}
    report.pop("artifact_sha256", None)
    report["artifact_sha256"] = _hash(report)
    rendered_report = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    # Serialize every companion before the facts commit point.
    public_root.mkdir(parents=True, exist_ok=True)
    _publish_official_artifacts({path: plan["text"],
                                 prior_precedence: append_precedence_for_keys(old_precedence, result["precedence_rows"], appended_keys),
                                 public_root / report_name: rendered_report}, commit_path=path)


def write_layout_proof_outputs(result: dict[str, Any], public_root: Path, *, report_name: str) -> dict[str, Any]:
    """Persist the retained OCR proof(s), then append newly admitted exact keys to the modern overlay.

    Admission is the full retained replay (``admit_retained_financial_fact``), which reloads the proof
    from the landing root by hash; a row that does not replay as ADMITTED is not published.
    """
    from stocklookup_core.financial.financial_evidence_currency_refresh import PUBLIC_LAYOUT_PROOF_FACTS, PUBLIC_LAYOUT_PROOF_PRECEDENCE
    from stocklookup_core.financial.official_financial_filing_evidence import append_precedence_for_keys, official_fact_key
    from stocklookup_core.financial.official_financial_filing_evidence import plan_official_overlay_publication
    from stocklookup_core.evidence.official_ocr_layout_proof import canonical_json as proof_json, proof_reference
    from stocklookup_core.evidence.official_document_qualification import (
        _publish_official_artifacts, admit_retained_financial_fact)
    for proof in result.get("ocr_layout_proofs") or []:
        target = Path(result["evidence_root"]) / proof_reference(proof)["relative_path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = proof_json(proof)
        if target.exists():
            if target.read_text(encoding="utf-8") != payload:
                raise ValueError("OCR_LAYOUT_PROOF_CONTENT_CONFLICT")
        else:
            target.write_text(payload, encoding="utf-8")
    rows = [row for row in result["overlay_rows"] if row.get("ocr_layout_proof")]
    path = public_root / PUBLIC_LAYOUT_PROOF_FACTS
    retained = path.read_bytes().decode("utf8") if path.exists() else ""
    plan = plan_official_overlay_publication(rows, retained_text=retained, admission=admit_retained_financial_fact)
    if plan["text"] is None:
        return {"appended": 0}
    appended_keys = [official_fact_key(row) for row in plan["appended"]]
    precedence_path = public_root / PUBLIC_LAYOUT_PROOF_PRECEDENCE
    old = precedence_path.read_bytes().decode("utf8") if precedence_path.exists() else ""
    report = dict(result["report"])
    report["overlay_write"] = {"policy": "APPEND_ONLY_NEW_EXACT_KEYS_MODERN_LAYOUT_PROOF_OVERLAY",
                               "overlay": PUBLIC_LAYOUT_PROOF_FACTS, "appended_fact_count": len(plan["appended"]),
                               "legacy_overlay_untouched": True}
    report.pop("artifact_sha256", None)
    report["artifact_sha256"] = _hash(report)
    public_root.mkdir(parents=True, exist_ok=True)
    _publish_official_artifacts({path: plan["text"],
                                 precedence_path: append_precedence_for_keys(old, result["precedence_rows"], appended_keys),
                                 public_root / report_name: json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"},
                                commit_path=path)
    return {"appended": len(plan["appended"]), "keys": appended_keys}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--landing-root", type=Path, default=Path(DEFAULT_LANDING_ROOT))
    parser.add_argument("--public-root", type=Path, default=ROOT / PUBLIC_ARTIFACT_DIR)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = run(landing_root=args.landing_root)
    if args.write:
        write_outputs(result, args.public_root, preserve_other_periods=True)
    print(json.dumps(result["report"], ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
