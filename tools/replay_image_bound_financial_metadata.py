"""Offline, opt-in IMAGE/OCR candidate proof. Never a native-text or admission adapter."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from official_financial_ocr_table_evidence import OCR_CONFIG, _render_image_bytes
from official_financial_period_identity import (
    recognize_statement_period, recognize_scope, recognize_currency,
    recognize_unit_scale, recognize_audit_or_review,
)
from official_source_registry import admit, load_registry

CONTRACT = "image_bound_financial_metadata_candidate/v1"
FIELDS = frozenset({"issuer", "reporting_period", "periodicity", "statement_scope",
                    "currency", "unit_scale", "audit_or_review_status"})
SHARED_REGIONS = (frozenset({"reporting_period", "periodicity"}), frozenset({"currency", "unit_scale"}))


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def text(value):
    return " ".join(unicodedata.normalize("NFC", str(value)).split()).casefold()


def _sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _time(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")
    return stamp


def validate_request(request):
    """Reject broad scans and ambiguous/overlapping claims before rendering or OCR."""
    if request.get("contract_version") != CONTRACT:
        raise ValueError("CONTRACT_MISMATCH")
    if request.get("intended_use") != "OFFLINE_CANDIDATE_REVIEW_ONLY":
        raise ValueError("INTENDED_USE_OUTSIDE_CANDIDATE_CONTRACT")
    claims = request["claims"]
    if not isinstance(claims, list) or len(claims) != len(FIELDS) or {c["field"] for c in claims} != FIELDS:
        raise ValueError("EXACT_METADATA_FIELDS_REQUIRED")
    if not _sha(request["document_sha256"]):
        raise ValueError("DOCUMENT_HASH_REQUIRED")
    for claim in claims:
        if type(claim["page"]) is not int or claim["page"] < 1 or not claim["literal_text"].strip():
            raise ValueError("CLAIM_PAGE_OR_LITERAL_INVALID")
        box = claim["region"]
        if len(box) != 4 or any(type(v) is not int for v in box) or not (0 <= box[0] < box[2] and 0 <= box[1] < box[3]):
            raise ValueError("REGION_INVALID")
        if claim["field"] == "unit_scale" and (type(claim["value"]) is not int or claim["value"] <= 0):
            raise ValueError("UNIT_SCALE_INTEGER_REQUIRED")
        support = claim.get("supporting_literal_spans", [])
        if not isinstance(support, list) or len(support) > 3 or any(not isinstance(s, str) or not s.strip() for s in support):
            raise ValueError("SUPPORTING_LITERAL_SPANS_INVALID")
    if len({c["page"] for c in claims}) > 8:
        raise ValueError("PAGE_BUDGET_EXCEEDED")
    for i, left in enumerate(claims):
        for right in claims[i + 1:]:
            a, b = left["region"], right["region"]
            overlap = left["page"] == right["page"] and max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])
            allowed = (frozenset({left["field"], right["field"]}) in SHARED_REGIONS
                       and a == b and left["literal_text"] == right["literal_text"]
                       and left.get("supporting_literal_spans", []) == right.get("supporting_literal_spans", []))
            if overlap and not allowed:
                raise ValueError("OVERLAPPING_METADATA_REGIONS")


def capture_regions(pdf, request, engine):
    """One fresh subprocess/render/OCR pass from independently re-read original bytes."""
    validate_request(request)
    raw = Path(pdf).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != request["document_sha256"]:
        raise ValueError("ORIGINAL_DOCUMENT_HASH_MISMATCH")
    import fitz
    from PIL import Image
    engine = Path(engine).resolve(strict=True)
    profile = {"renderer": "PyMuPDF", "pymupdf_version": fitz.VersionBind,
               "mupdf_version": fitz.VersionFitz, "render": dict(OCR_CONFIG),
               "engine_version": subprocess.run([str(engine), "--version"], check=True, capture_output=True, text=True, timeout=10).stdout.splitlines()[0],
               "engine_sha256": hashlib.sha256(engine.read_bytes()).hexdigest(), "traineddata_sha256": {}}
    for language in ("vie", "eng"):
        model = engine.parent / "tessdata" / (language + ".traineddata")
        profile["traineddata_sha256"][language] = hashlib.sha256(model.read_bytes()).hexdigest()
    if request.get("expected_profile") is not None and request["expected_profile"] != profile:
        raise ValueError("RENDER_OCR_PROFILE_MISMATCH")
    output, cached = [], {}
    with tempfile.TemporaryDirectory(prefix="image-metadata-candidate-") as tmp:
        directory = Path(tmp)
        snapshot = directory / "immutable-source.pdf"
        snapshot.write_bytes(raw)
        for claim in request["claims"]:
            page = claim["page"]
            if page not in cached:
                png, identity = _render_image_bytes(snapshot, page)
                cached[page] = (Image.open(BytesIO(png)), identity)
            image, identity = cached[page]
            box = claim["region"]
            if box[2] > image.width or box[3] > image.height:
                raise ValueError("REGION_OUT_OF_PAGE")
            if (box[2] - box[0]) * (box[3] - box[1]) > image.width * image.height * 0.9:
                raise ValueError("REGION_BUDGET_EXCEEDED")
            region = image.crop(tuple(box))
            stream = BytesIO(); region.save(stream, format="PNG"); region_bytes = stream.getvalue()
            # Identical unit/scale or period/periodicity regions are OCR'd only once per pass.
            key = (page, tuple(box))
            if key not in cached:
                region_path = directory / (str(len(output)) + ".png")
                region_path.write_bytes(region_bytes)
                result = subprocess.run([str(engine), str(region_path), "stdout", "--tessdata-dir", str(engine.parent / "tessdata"),
                                         "-l", "vie+eng", "--psm", "6", "tsv"], check=True, capture_output=True, timeout=60)
                from official_financial_ocr_table_evidence import _parse_tsv
                tokens = _parse_tsv(result.stdout, page_number=page, image_sha256=hashlib.sha256(region_bytes).hexdigest())
                lines = {}
                for token in tokens:
                    h = token["tsv_hierarchy"]
                    lines.setdefault((h["block_num"], h["par_num"], h["line_num"]), []).append(token["text"])
                observed = "\n".join(" ".join(words) for words in lines.values())
                cached[key] = (observed, hashlib.sha256(result.stdout).hexdigest())
            observed, tsv_sha = cached[key]
            output.append({"field": claim["field"], "page": page, "region": box,
                           "page_identity": identity, "region_sha256": hashlib.sha256(region_bytes).hexdigest(),
                           "observed_text": observed, "raw_tsv_sha256": tsv_sha})
    return {"document_sha256": sha, "profile": profile, "claims": output}


def _semantic_value(field, literal, request):
    if field == "issuer":
        return request["issuer_legal_name"] if text(request["issuer_legal_name"]) in text(literal) else None
    if field in {"reporting_period", "periodicity"}:
        recognized = recognize_statement_period(literal)
        if field == "periodicity":
            return "interim" if recognized["periodicity"] in {"interim_h1", "quarterly_q2"} else recognized["periodicity"]
        return recognized["period"]
    function = {"statement_scope": recognize_scope, "currency": recognize_currency,
                "unit_scale": recognize_unit_scale, "audit_or_review_status": recognize_audit_or_review}[field]
    return function(literal).get(field)


def evaluate_candidate(request, first, second, source_record, *, source_admitted,
                       attestation=None, review_approval=None, numerical_observations=()):
    """Validate candidate evidence; an external review digest is NOT identity authentication.

    Only the CLI establishes real replays. Caller dictionaries in unit tests are
    test fixtures, never official evidence. This result is unusable by fact admission.
    """
    blocked, pending = [], []
    try:
        validate_request(request)
        source = request["source"]
        if not source_admitted:
            blocked.append("OFFICIAL_SOURCE_NOT_ADMITTED")
        for key in ("ticker", "document_id", "source_id", "observed_at", "published_at"):
            if source.get(key) != source_record.get(key):
                blocked.append("SOURCE_RECORD_MISMATCH:" + key)
        if source["source_locator"] != source_record["canonical_url"] or request["document_sha256"] != source_record["sha256"]:
            blocked.append("SOURCE_IDENTITY_MISMATCH")
        if not source.get("document_id") or not source.get("ticker"):
            blocked.append("ISSUER_DOCUMENT_BINDING_MISSING")
        observed, known, cutoff = (_time(source[key]) for key in ("observed_at", "knowledge_available_at", "cutoff"))
        expected_known = (source_record.get("a1_temporal_projection", {}).get("knowledge_resolution", {}).get("knowledge_available_at")
                          or source_record.get("knowledge_available_at"))
        if source["knowledge_available_at"] != expected_known:
            blocked.append("KNOWLEDGE_SOURCE_PROOF_MISSING")
        if not observed <= known <= cutoff:
            blocked.append("KNOWLEDGE_CUTOFF_NOT_PROVEN")
        if source.get("published_at") is not None:
            # Do not reinterpret a signature/date in an image as source publication time.
            blocked.append("PUBLICATION_PROOF_OUTSIDE_CANDIDATE_V1")
        if first != second:
            blocked.append("INDEPENDENT_REPLAY_DISAGREEMENT")
        if first["document_sha256"] != request["document_sha256"]:
            blocked.append("REPLAY_DOCUMENT_MISMATCH")
        replayed = {c["field"]: c for c in first["claims"]}
        if len(first["claims"]) != len(FIELDS) or set(replayed) != FIELDS or not first.get("profile"):
            raise ValueError("REPLAY_FIELDS_OR_PROFILE_INVALID")
        for claim in request["claims"]:
            field = claim["field"]; actual = replayed[field]
            if (actual["page"] != claim["page"] or actual["region"] != claim["region"]
                    or not _sha(actual["region_sha256"]) or not _sha(actual["page_identity"]["rendered_image_sha256"])
                    or not _sha(actual["raw_tsv_sha256"])):
                blocked.append("PAGE_REGION_IDENTITY_MISMATCH:" + field)
            fragments = [claim["literal_text"], *claim.get("supporting_literal_spans", [])]
            if any(text(fragment) not in text(actual["observed_text"]) for fragment in fragments):
                blocked.append("OCR_LITERAL_DISAGREEMENT:" + field)
            # Several literal anchors may support one claim within this SAME crop
            # (e.g. review report title plus2410). Never pass this as native page text.
            if (_semantic_value(field, "\n".join(fragments), request) != claim["value"]
                    or _semantic_value(field, actual["observed_text"], request) != claim["value"]):
                blocked.append("METADATA_SEMANTIC_MISMATCH:" + field)
            if field == "statement_scope":
                # The existing recognizer selects one scope; this candidate additionally
                # refuses explicit contradictory lines instead of assembling a winner.
                scopes = {recognize_scope(line).get("statement_scope")
                          for line in actual["observed_text"].splitlines()}
                if {"consolidated", "standalone"} <= scopes:
                    blocked.append("AMBIGUOUS_STATEMENT_SCOPE")
        # Documentary observations only. Historical prose belongs in a separate
        # reconciliation ledger, never in this financial source-observation set.
        documentary = [o["value_vnd"] for o in numerical_observations if o.get("evidence_class") == "DOCUMENTARY_OBSERVATION"]
        if any(type(value) is not int for value in documentary):
            raise ValueError("DOCUMENTARY_INTEGER_VALUE_REQUIRED")
        values = set(documentary)
        if len(values) > 1:
            blocked.append("NUMERICAL_SOURCE_CONFLICT")
        proof_identity = digest({"request": request, "replay": first})
        if attestation is None or review_approval is None:
            pending.append("INDEPENDENT_VISUAL_ATTESTATION_REQUIRED")
        else:
            reviewer = attestation.get("reviewer_id")
            if (not reviewer or reviewer == request.get("transcribed_by")
                    or attestation.get("method") != "ORIGINAL_PDF_REGION_VISUAL_REVIEW"
                    or attestation.get("proof_identity") != proof_identity
                    or attestation.get("claims") != request["claims"]
                    or not attestation.get("review_evidence_locator")
                    or review_approval.get("attestation_sha256") != digest(attestation)
                    or review_approval.get("reviewer_id") != reviewer
                    or not review_approval.get("approval_record")):
                pending.append("INDEPENDENT_VISUAL_ATTESTATION_NOT_BOUND")
            try:
                if _time(attestation["reviewed_at"]) < observed:
                    pending.append("REVIEW_TIME_INVALID")
            except (KeyError, ValueError, TypeError):
                pending.append("REVIEW_TIME_INVALID")
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
        blocked.append("MALFORMED_OR_UNSUPPORTED_PROOF:" + str(exc))
        proof_identity = None
    result = {"contract_version": CONTRACT,
              "status": "EVIDENCE_BLOCKED" if blocked else "REVIEW_PENDING" if pending else "CANDIDATE_REPLAY_CONFIRMED",
              "blockers": sorted(set(blocked)), "pending": sorted(set(pending)),
              "proof_identity": proof_identity, "source_kind": "RENDERED_IMAGE_DERIVED_OCR_NOT_NATIVE_TEXT",
              "two_replays_establish": "REPRODUCIBILITY_ONLY_NOT_INDEPENDENT_VISUAL_CONFIRMATION",
              "review_trust_scope": "EXPLICIT_EXTERNAL_DIGEST_APPROVAL_NOT_REVIEWER_AUTHENTICATION",
              "canonical_admission_allowed": False, "asset_admission_eligible": False,
              "financial_facts_published": 0, "roa_published": 0, "authority_effect": "NONE"}
    result["candidate_identity"] = digest(result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pdf", "request", "source-record", "engine", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("attestation", "review-approval", "numerical-observations"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise ValueError("OUTPUT_MUST_BE_NEW")
    def load(path):
        return json.loads(path.read_text(encoding="utf-8")) if path else None
    request, source = load(args.request), load(args.source_record)
    if request["document_sha256"] != source["sha256"]:
        raise ValueError("SOURCE_RECORD_DOCUMENT_MISMATCH")
    # Two separate reads, render instances, temp directories and OCR subprocesses.
    first = capture_regions(args.pdf, request, args.engine)
    second = capture_regions(args.pdf, request, args.engine)
    source_admitted = admit(source["source_id"], source["canonical_url"], source["document_class"],
                            registry=load_registry(), now=_time(source["observed_at"]))["decision"] == "admitted"
    result = evaluate_candidate(request, first, second, source, source_admitted=source_admitted,
                                attestation=load(args.attestation), review_approval=load(args.review_approval),
                                numerical_observations=load(args.numerical_observations) or [])
    args.output.mkdir(parents=True)
    for name, value in (("first-replay", first), ("second-replay", second), ("result", result)):
        (args.output / (name + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
