"""Document-level assurance (audited vs reviewed) evidence for official financial statements.

The OCR panel adapter previously accepted only the literal ``"audited"``.  Reviewed
interim statements (``Báo cáo soát xét``) are a distinct assurance state, not an upgrade
of audited.  This module owns the single allowed-status vocabulary and the recognizer
that proves a status from retained page tokens.  A caller-supplied status string is a
claim, never proof: the reviewed state is only valid together with evidence produced here.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Mapping, Sequence

CONTRACT_VERSION = "official_financial_assurance_evidence/v1"
AUDITED = "audited"
REVIEWED = "reviewed"
ALLOWED_ASSURANCE_STATUSES = frozenset({AUDITED, REVIEWED})

_REVIEW_TITLE = ("bao", "cao", "soat", "xet")
_AUDIT_TITLE = ("bao", "cao", "kiem", "toan", "doc", "lap")
_REVIEW_ENGAGEMENT = ("hop dong dich vu soat xet", "soat xet so 2410")
_REVIEW_DISCLAIMER = "khong dua ra y kien kiem toan"
_AUDIT_OPINION = ("chung toi da kiem toan", "y kien kiem toan cua chung toi")
_AUDITOR_OPINION_TITLE = ("y", "kien", "cua", "kiem", "toan", "vien")
_EN_AUDIT_TITLE = ("independent", "auditors", "report")
_EN_OPINION_TITLE = ("auditors", "opinion")
_EN_OPINION_ANCHORS = ("in our opinion", "consolidated financial statements",
                       "consolidated financial statements present fairly",
                       "in all material respects", "accounting standards")
_EN_REVIEW_DISCLAIMER = "do not express an audit opinion"
_EN_REVIEW_TITLE = ("report", "on", "review", "of", "interim", "financial", "information")
# Vietnamese auditors' English reports title the same report by its subject (e.g. Deloitte
# Vietnam, POW 2025-H1/2026-H1) and cite the Vietnamese standard as "VSRE 2410".
_EN_REVIEW_TITLE_STATEMENTS = ("report", "on", "review", "of", "interim", "consolidated",
                               "financial", "statements")
_EN_REVIEW_ENGAGEMENT = ("review engagements 2410", "review engagement 2410",
                         "review engagements vsre 2410")
_EN_REVIEW_STANDARD_NAME = ("vietnamese standard on review engagements",
                            "vietnamese standards on review engagements")
_EN_REVIEW_SCOPE = ("interim consolidated financial information", "interim consolidated financial statements")


def _explicit_consolidated_opinion(tokens):
    """Literal opinion heading and scope/fair-presentation wording; no OCR repair."""
    text = _page_text(tokens)
    from stocklookup_core.evidence.official_financial_period_identity import assurance_language_is_negative
    if assurance_language_is_negative(text):
        return None
    heading = _title_span(tokens, _AUDITOR_OPINION_TITLE)
    anchors = ("hop nhat", "da phan anh", "khia canh trong yeu", "chuan muc")
    if heading and all(anchor in text for anchor in anchors) and _REVIEW_DISCLAIMER not in text:
        return heading, list(anchors)
    return None


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _normalize(value: str) -> str:
    from stocklookup_core.evidence.financial_document_text import _normalize as normalize
    return normalize(value)


def assurance_status_is_qualified(status: Any) -> bool:
    """The one contract: only explicit ``audited`` or ``reviewed`` may ingress."""
    return isinstance(status, str) and status in ALLOWED_ASSURANCE_STATUSES


def _ordered(tokens: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return sorted(tokens, key=lambda token: int(token.get("raw_token_order", 0)))


def _title_span(tokens: Sequence[Mapping[str, Any]], title: Sequence[str]) -> list[Mapping[str, Any]] | None:
    """Consecutive OCR tokens whose normalized text equals ``title`` (in reading order)."""
    words = [(_normalize(str(token.get("text", ""))), token) for token in _ordered(tokens)]
    words = [(word, token) for word, token in words if word]
    for start in range(len(words) - len(title) + 1):
        if all(words[start + offset][0] == title[offset] for offset in range(len(title))):
            return [words[start + offset][1] for offset in range(len(title))]
    return None


def _page_text(tokens: Sequence[Mapping[str, Any]]) -> str:
    return _normalize(" ".join(str(token.get("text", "")) for token in _ordered(tokens)))


def resolve_document_assurance_evidence(materialization: Mapping[str, Any]) -> dict[str, Any]:
    """Prove reviewed/audited status from OCR page tokens of one retained document.

    Reviewed requires, on one page: the report title ``BÁO CÁO SOÁT XÉT``, wording that
    scopes it to *consolidated* and *interim* statements, and the review engagement
    (VSRE 2410).  A page that carries the audit-report title is an audit candidate; a
    document with both kinds of page, or none, is not resolved.  Filename, issuer or period
    convention and caller arguments are never consulted.
    """
    document_sha = str(materialization.get("document_sha256") or "")
    reviewed: list[dict[str, Any]] = []
    audited: list[dict[str, Any]] = []
    pages = {int(page.get("page_number", 0)): page for page in materialization.get("pages") or []}
    for page in materialization.get("pages") or []:
        tokens = (page.get("ocr_derived_text_evidence") or {}).get("tokens") or []
        if not tokens:
            continue
        text = _page_text(tokens)
        from stocklookup_core.evidence.official_financial_period_identity import assurance_language_is_negative
        if assurance_language_is_negative(text):
            continue
        number = int(page.get("page_number", 0))
        review_title = _title_span(tokens, _REVIEW_TITLE)
        audit_title = _title_span(tokens, _AUDIT_TITLE)
        english_title = _title_span(tokens, _EN_AUDIT_TITLE)
        english_review_title = (_title_span(tokens, _EN_REVIEW_TITLE)
                                or _title_span(tokens, _EN_REVIEW_TITLE_STATEMENTS))
        if (english_title and not review_title and not english_review_title and "we have audited" in text
                and "consolidated financial statements" in text
                and _EN_REVIEW_DISCLAIMER not in text):
            for opinion_number in (number, number + 1):
                opinion_page = pages.get(opinion_number) or {}
                opinion_tokens = (opinion_page.get("ocr_derived_text_evidence") or {}).get("tokens") or []
                opinion_text = _page_text(opinion_tokens)
                # POW prints the literal heading "Opinion", immediately followed
                # by "In our opinion". A prose occurrence of "opinion" is not a heading.
                pow_heading = _title_span(opinion_tokens, ("opinion", "in", "our", "opinion"))
                heading = (_title_span(opinion_tokens, _EN_OPINION_TITLE)
                           or (pow_heading[:1] if pow_heading else None))
                other_title = _title_span(opinion_tokens, _EN_AUDIT_TITLE)
                continued_title = _title_span(opinion_tokens, (*_EN_AUDIT_TITLE, "continued"))
                if (not heading or not all(anchor in opinion_text for anchor in _EN_OPINION_ANCHORS)
                        or assurance_language_is_negative(opinion_text)
                        or _EN_REVIEW_DISCLAIMER in opinion_text
                        or _REVIEW_DISCLAIMER in opinion_text
                        or _title_span(opinion_tokens, _REVIEW_TITLE)
                        or _title_span(opinion_tokens, _EN_REVIEW_TITLE)
                        or _title_span(opinion_tokens, _EN_REVIEW_TITLE_STATEMENTS)
                        or (opinion_number != number and (
                            (bool(other_title)
                             and int(other_title[0].get("raw_token_order", 0)) < int(heading[0].get("raw_token_order", 0))
                             and not (continued_title and continued_title[:len(_EN_AUDIT_TITLE)] == other_title))
                            or _title_span(opinion_tokens, _AUDIT_TITLE)))):
                    continue
                audited.append({"page_number": number, "title_tokens": english_title,
                    "anchors": ["independent auditors report", "we have audited", *_EN_OPINION_ANCHORS],
                    "text": text + " " + opinion_text, "page": page,
                    "opinion_evidence": {"page_number": opinion_number,
                        "token_ids": [str(t.get("token_id", "")) for t in heading],
                        "rendered_image_sha256": (opinion_page.get("source_image_evidence") or {}).get("rendered_image_sha256"),
                        "page_text_sha256": _hash(opinion_text)}})
                break
        if english_review_title and not audit_title and not english_title:
            engagement = [phrase for phrase in _EN_REVIEW_ENGAGEMENT
                          if re.search(r"\b" + re.escape(phrase) + r"\b", text)]
            # The Vietnamese standard citation may be separated from its name by an OCR artifact;
            # both exact literals must then be present on the same report page.
            if not engagement and re.search(r"\bvsre 2410\b", text):
                named = [phrase for phrase in _EN_REVIEW_STANDARD_NAME
                         if re.search(r"\b" + re.escape(phrase) + r"\b", text)]
                if named:
                    engagement = [named[0], "vsre 2410"]
            scope = [phrase for phrase in _EN_REVIEW_SCOPE
                     if re.search(r"\b" + re.escape(phrase) + r"\b", text)]
            if engagement and scope:
                anchors = [_normalize(" ".join(str(t.get("text", "")) for t in english_review_title)),
                           *engagement, *scope]
                if _EN_REVIEW_DISCLAIMER in text:
                    anchors.append(_EN_REVIEW_DISCLAIMER)
                reviewed.append({"page_number": number, "title_tokens": english_review_title,
                                 "anchors": anchors, "text": text, "page": page})
        if review_title and not audit_title:
            engagement = [phrase for phrase in _REVIEW_ENGAGEMENT if phrase in text]
            if engagement and "hop nhat" in text and "giua nien do" in text:
                anchors = ["bao cao soat xet", *engagement, "hop nhat", "giua nien do"]
                if _REVIEW_DISCLAIMER in text:
                    anchors.append(_REVIEW_DISCLAIMER)
                reviewed.append({"page_number": number, "title_tokens": review_title, "anchors": anchors, "text": text, "page": page})
        elif audit_title and not review_title and _REVIEW_DISCLAIMER not in text:
            if any(phrase in text for phrase in _AUDIT_OPINION) and "hop nhat" in text:
                audited.append({"page_number": number, "title_tokens": audit_title, "anchors": ["bao cao kiem toan doc lap", "hop nhat"], "text": text, "page": page})
                continue
            # The auditor opinion may continue on the immediately next page of
            # this same document. Never bridge a missing page or another report.
            if "hop nhat" not in text:
                continue
            for opinion_number in (number, number + 1):
                opinion_page = pages.get(opinion_number) or {}
                opinion_tokens = (opinion_page.get("ocr_derived_text_evidence") or {}).get("tokens") or []
                opinion_text = _page_text(opinion_tokens)
                proof = _explicit_consolidated_opinion(opinion_tokens)
                if (not proof or _title_span(opinion_tokens, _REVIEW_TITLE)
                        or (opinion_number != number and _title_span(opinion_tokens, _AUDIT_TITLE))):
                    continue
                heading, anchors = proof
                audited.append({"page_number": number, "title_tokens": audit_title,
                    "anchors": ["bao cao kiem toan doc lap", "y kien cua kiem toan vien", *anchors],
                    "text": text + " " + opinion_text, "page": page,
                    "opinion_evidence": {"page_number": opinion_number,
                        "token_ids": [str(t.get("token_id", "")) for t in heading],
                        "rendered_image_sha256": (opinion_page.get("source_image_evidence") or {}).get("rendered_image_sha256"),
                        "page_text_sha256": _hash(opinion_text)}})
                break
    base = {"contract_version": CONTRACT_VERSION, "document_sha256": document_sha}
    if reviewed and audited:
        return {**base, "state": "BLOCKED", "reason": "ASSURANCE_STATUS_AMBIGUOUS", "audit_or_review_status": None}
    hits, status = (reviewed, REVIEWED) if reviewed else (audited, AUDITED)
    if not hits:
        return {**base, "state": "BLOCKED", "reason": "ASSURANCE_STATUS_NOT_EXPLICIT", "audit_or_review_status": None}
    hit = sorted(hits, key=lambda item: item["page_number"])[0]
    image = hit["page"].get("source_image_evidence") or {}
    span = {"token_ids": [str(token.get("token_id", "")) for token in hit["title_tokens"]],
            "raw_token_order": [int(token.get("raw_token_order", 0)) for token in hit["title_tokens"]]}
    evidence_id = _hash({"contract": CONTRACT_VERSION, "document_sha256": document_sha, "page_number": hit["page_number"],
                         "status": status, "anchors": hit["anchors"], "title_span": span,
                         "rendered_image_sha256": image.get("rendered_image_sha256"),
                         "materialization_id": materialization.get("materialization_id")})
    if hit.get("opinion_evidence"):
        evidence_id = _hash({"base_evidence_id": evidence_id, "opinion_evidence": hit["opinion_evidence"]})
    native = materialization.get("native_text_evidence")
    if native:
        evidence_id = _hash({"base_evidence_id": evidence_id, "native_text_evidence": native})
    return {**base, "state": "QUALIFIED", "audit_or_review_status": status, "page_number": hit["page_number"],
            "scope_of_assurance": "consolidated_interim_statements" if status == REVIEWED else "consolidated_statements",
            "matched_anchors": hit["anchors"], "title_span": span,
            "opinion_evidence": hit.get("opinion_evidence"),
            "page_text_sha256": _hash(hit["text"]), "rendered_image_sha256": image.get("rendered_image_sha256"),
            "materialization_id": materialization.get("materialization_id"),
            **({"native_text_evidence": native} if native else {}),
            "evidence_id": evidence_id, "citation_id": evidence_id,
            "inheritance": "document_level_report_applies_to_all_statements_in_document"}


def validate_assurance_claim(status: Any, evidence: Mapping[str, Any] | None, *, document_sha256: str) -> dict[str, Any] | None:
    """Fail closed unless the claim is an allowed status backed by matching evidence.

    Neither allowed status can be established by a caller's word.
    """
    if not assurance_status_is_qualified(status):
        raise ValueError("OCR_DOCUMENT_METADATA_NOT_QUALIFIED")
    if evidence is None:
        raise ValueError(f"{str(status).upper()}_STATUS_REQUIRES_RETAINED_DOCUMENT_EVIDENCE")
    if not isinstance(evidence, Mapping):
        raise ValueError("ASSURANCE_EVIDENCE_DOES_NOT_SUPPORT_STATUS")
    if (evidence.get("state") != "QUALIFIED" or evidence.get("audit_or_review_status") != status
            or evidence.get("document_sha256") != document_sha256 or not evidence.get("evidence_id")):
        raise ValueError("ASSURANCE_EVIDENCE_DOES_NOT_SUPPORT_STATUS")
    return dict(evidence)


def assurance_proof_is_bound(status: Any, evidence: Mapping[str, Any] | None, *, document_sha256: str) -> bool:
    """Replay the existing resolver identity; a seal is binding, not source authentication."""
    import re
    try:
        proof = validate_assurance_claim(status, evidence, document_sha256=document_sha256)
    except ValueError:
        return False
    if not proof or proof.get("contract_version") != CONTRACT_VERSION:
        return False
    span = proof.get("title_span")
    if not isinstance(span, Mapping) or not span.get("token_ids"):
        return False
    expected = _hash({"contract": CONTRACT_VERSION, "document_sha256": document_sha256,
        "page_number": proof.get("page_number"), "status": status,
        "anchors": proof.get("matched_anchors"), "title_span": span,
        "rendered_image_sha256": proof.get("rendered_image_sha256"),
        "materialization_id": proof.get("materialization_id")})
    if proof.get("opinion_evidence"):
        expected = _hash({"base_evidence_id": expected, "opinion_evidence": proof["opinion_evidence"]})
    native = proof.get("native_text_evidence")
    if native:
        expected = _hash({"base_evidence_id": expected, "native_text_evidence": native})
    source_bound = (isinstance(native, Mapping) and native.get("document_sha256") == document_sha256
        and native.get("method") == "retained_pdf_native_text"
        and bool(re.fullmatch(r"[0-9a-f]{64}", str(native.get("pages_sha256") or "")))) if native else bool(
            re.fullmatch(r"[0-9a-f]{64}", str(proof.get("rendered_image_sha256") or "")))
    scope = "consolidated_interim_statements" if status == REVIEWED else "consolidated_statements"
    return bool(proof.get("evidence_id") == expected and proof.get("citation_id") == expected
        and proof.get("scope_of_assurance") == scope and proof.get("matched_anchors")
        and source_bound and all(re.fullmatch(r"[0-9a-f]{64}", str(proof.get(key) or "")) for key in
                ("materialization_id", "page_text_sha256")))


def resolve_native_document_assurance(document_sha256: str, pages: Mapping[int, str]) -> dict[str, Any]:
    """Reuse report recognition on actual native PDF text, without claiming an image exists."""
    page_rows = [{"page_number": number, "ocr_derived_text_evidence": {"tokens": [
        {"text": word, "token_id": f"native:{number}:{index}", "raw_token_order": index}
        for index, word in enumerate(text.split())]}} for number, text in sorted(pages.items())]
    identity = _hash(page_rows)
    return resolve_document_assurance_evidence({"document_sha256": document_sha256,
        "materialization_id": identity, "pages": page_rows,
        "native_text_evidence": {"method": "retained_pdf_native_text", "document_sha256": document_sha256,
            "pages_sha256": identity, "page_numbers": sorted(pages)}})
