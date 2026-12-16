"""Generic local TSV-OCR table evidence for image-only official financial filings.

This module deliberately keeps source-image evidence separate from OCR-derived text.
It accepts only exact, positioned value cells selected by a visible two-period table
header and the standard financial-statement line-code taxonomy.
"""
from __future__ import annotations

import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import re
import subprocess
from typing import Any, Mapping, Sequence

from stocklookup_core.evidence.annual_financial_ocr_materialization import DEFAULT_ENGINE, parse_accounting_integer, sha256_file
from stocklookup_core.evidence.official_financial_assurance_evidence import REVIEWED, validate_assurance_claim
from stocklookup_core.evidence.official_financial_period_identity import period_bounds
from stocklookup_core.financial.official_financial_structural_table import match_geometry_ambiguous_line_code_cell, match_geometry_table_row, match_quarterly_four_column_row
from stocklookup_core.evidence.financial_statement_unit_resolution import declaration_from_tokens, resolve_unit_for_scope


CONTRACT_VERSION = "official_financial_ocr_table_evidence/v1"
OCR_CONFIG = {"dpi": 240, "colorspace": "gray", "language": "vie+eng", "psm": 6, "format": "tsv"}
# A single, field-scoped secondary mode.  This is never available to values or
# labels and is intentionally not a retry policy.
CELL_CODE_READ_CONTRACT = "ocr_cell_code_read/v1"
CELL_CODE_READ_CONFIG = {
    "base_render": {"dpi": 240, "colorspace": "gray"}, "upscale_factor": 4,
    "resample": "lanczos", "language": "eng", "psm": 8,
    "tesseract_variables": {"tessedit_char_whitelist": "0123456789"},
}
_VALID_LINE_CODE_RE = re.compile(r"^[0-9]{1,3}$")
STANDARD_FACT_RULES = (
    ("cash_and_equivalents", "balance_sheet", "110"),
    # Both retained statement layouts exist. attempt resolves 270/280 by
    # literal total-assets identity, never by code alone or ticker/year.
    ("total_assets", "balance_sheet", "270"),
    ("shareholders_equity", "balance_sheet", "400"),
    ("revenue", "income_statement", "10"),
    # Two distinct canonical concepts (canonical_financial_facts.METRIC_REGISTRY): line 60 is total
    # profit after tax (net_income); line 61 is profit attributable to the parent
    # (attributable_net_income). Line 61 must never be labelled net_income.
    ("net_income", "income_statement", "60"),
    ("attributable_net_income", "income_statement", "61"),
    ("operating_cash_flow", "cash_flow", "20"),
)
from stocklookup_core.evidence.financial_row_identity import (
    ROW_LABEL_CONTRACT, _identity_fold, row_label_supports_metric as _row_label_supports_metric,
)
from stocklookup_core.evidence.official_document_qualification import register_native_artifact_builder


def _build_native_pdf_artifact(**kwargs: Any) -> dict[str, Any]:
    """Late-bound adapter so retained zero-native-candidate replay uses the root PDF builder."""
    from stocklookup_core.financial import official_financial_pdf_page_evidence
    return official_financial_pdf_page_evidence.build_artifact(**kwargs)


register_native_artifact_builder(_build_native_pdf_artifact)


def row_label_supports_metric(metric: str, label: str) -> bool:
    """Legacy OCR slot keeps its independently patchable heading normalizer."""
    return _row_label_supports_metric(metric, label, normalizer=_normalize)


EARNINGS_COMPONENT_RULES = (
    ("investment_property_disposal_result", "income_statement", "21"),
    ("provision_charge_or_reversal_adjustment", "cash_flow", "03"),
)


DEBT_COMPONENT_RULES = (
    ("short_term_borrowings", "balance_sheet", "320"),
    ("long_term_borrowings_or_finance_leases", "balance_sheet", "338"),
)
DEBT_COMPONENT_LABEL_TERMS = {
    # Geometry reconstruction can place wrapped OCR label fragments on nearby
    # physical baselines; require each identity-bearing term independently.
    "short_term_borrowings": ("vay", "ngan", "han"),
    "long_term_borrowings_or_finance_leases": ("vay", "dai", "han"),
}
_FAMILY_ANCHORS = {
    # Circular 200 uses both the older ``Bảng cân đối kế toán`` heading and
    # the current ``Báo cáo tình hình tài chính`` heading.  The latter is a
    # statement-family cue only; row, unit, column and citation checks remain
    # independently fail-closed below.
    "balance_sheet": (("bang can", "ke toan"), ("bao cao tinh hinh", "tai chinh"), ("balance", "sheet")),
    "income_statement": (("bao cao ket qua", "kinh doanh"), ("income", "statement")),
    "cash_flow": (("bao cao luu chuyen", "tien"), ("cash", "flow")),
}


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


from stocklookup_core.evidence.financial_document_text import _normalize


def _parse_tsv(raw: bytes, *, page_number: int, image_sha256: str) -> list[dict[str, Any]]:
    rows = raw.decode("utf-8", errors="replace").splitlines()
    if not rows or rows[0].split("\t")[:12] != ["level", "page_num", "block_num", "par_num", "line_num", "word_num", "left", "top", "width", "height", "conf", "text"]:
        raise ValueError("OCR_TSV_SCHEMA_INVALID")
    tokens = []
    for raw_order, row in enumerate(rows[1:]):
        parts = row.split("\t")
        if len(parts) < 12 or not parts[11].strip():
            continue
        try:
            x, top, width, height = (float(parts[index]) for index in (6, 7, 8, 9))
            confidence = float(parts[10])
        except ValueError as exc:
            raise ValueError("OCR_TSV_POSITION_INVALID") from exc
        text = parts[11].strip()
        token = {
            "text": text, "x0": x, "x1": x + width, "top": top, "bottom": top + height,
            "bbox": {"left": x, "top": top, "width": width, "height": height, "coordinate_system": "rendered_image_pixels_top_left"},
            "confidence": confidence, "raw_token_order": raw_order,
            "tsv_hierarchy": {key: int(parts[index]) for key, index in (("level", 0), ("page_num", 1), ("block_num", 2), ("par_num", 3), ("line_num", 4), ("word_num", 5))},
            "provenance": "OCR_TSV_POSITIONED_TOKEN",
            "token_id": _hash({"page": page_number, "image_sha256": image_sha256, "raw_token_order": raw_order, "text": text, "bbox": [x, top, width, height]}),
        }
        tokens.append(token)
    return tokens


def _render_image_bytes(source: Path, page_number: int) -> tuple[bytes, dict[str, Any]]:
    """Re-render the immutable source page under the primary render contract."""
    import fitz
    document = fitz.open(source)
    try:
        if page_number < 1 or page_number > document.page_count:
            raise ValueError("PAGE_OUT_OF_RANGE")
        page = document[page_number - 1]
        pixmap = page.get_pixmap(matrix=fitz.Matrix(OCR_CONFIG["dpi"] / 72.0, OCR_CONFIG["dpi"] / 72.0), colorspace=fitz.csGRAY, alpha=False)
        image_bytes = pixmap.tobytes("png")
        return image_bytes, {"rendered_image_sha256": hashlib.sha256(image_bytes).hexdigest(), "rendered_width": pixmap.width,
                             "rendered_height": pixmap.height, "source_page_rotation": page.rotation}
    finally:
        document.close()


# OFFICIAL_UNREVIEWED_QUARTERLY_STATEMENT_INTAKE_V1 opt-in adapters.  Both are off by
# default, so every existing materialization, token id and identity is byte-identical.
ORIENTATION_CONTRACT = "tesseract_osd_orientation_correction/v1"
ORIENTATION_MIN_CONFIDENCE = 5.0
GLYPH_NORMALIZATION_CONTRACT = "superscript_digit_to_ascii_non_amount/v1"
_SUPERSCRIPT_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
# An amount cell (grouped digits, optional parentheses/sign) is never normalized: the
# existing numeric policy keeps a damaged amount ambiguous rather than repairing it.
_AMOUNT_TOKEN = re.compile(r"^[(\-—]?[\d⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3}([.,][\d⁰¹²³⁴⁵⁶⁷⁸⁹]{3})+[)]?$")


def _osd_orientation(engine: Path, image_bytes: bytes) -> dict[str, Any] | None:
    result = subprocess.run([str(engine), "stdin", "stdout", "--psm", "0"], input=image_bytes, capture_output=True)
    text = result.stdout.decode("utf-8", errors="ignore")
    rotate = re.search(r"Rotate:\s*(\d+)", text)
    confidence = re.search(r"Orientation confidence:\s*([\d.]+)", text)
    if result.returncode != 0 or rotate is None or confidence is None:
        return None
    return {"rotate_degrees": int(rotate.group(1)), "confidence": float(confidence.group(1))}


def _corrected_orientation(engine: Path, image_bytes: bytes) -> tuple[bytes, dict[str, Any] | None]:
    """Rotate a rendered page only when Tesseract OSD is confident the content is rotated."""
    osd = _osd_orientation(engine, image_bytes)
    if osd is None or osd["rotate_degrees"] not in {90, 180, 270} or osd["confidence"] < ORIENTATION_MIN_CONFIDENCE:
        return image_bytes, None
    import io
    from PIL import Image
    corrected = io.BytesIO()
    Image.open(io.BytesIO(image_bytes)).rotate(-osd["rotate_degrees"], expand=True).save(corrected, "PNG")
    data = corrected.getvalue()
    return data, {"contract_version": ORIENTATION_CONTRACT, **osd, "min_confidence": ORIENTATION_MIN_CONFIDENCE,
                  "rendered_image_sha256": hashlib.sha256(image_bytes).hexdigest(),
                  "corrected_image_sha256": hashlib.sha256(data).hexdigest()}


def _normalize_glyph_digits(tokens: list[dict[str, Any]]) -> int:
    changed = 0
    for index, token in enumerate(tokens):
        text = token["text"]
        if _AMOUNT_TOKEN.match(text):
            continue
        fixed = text.translate(_SUPERSCRIPT_DIGITS)
        previous = tokens[index - 1] if index else {}
        quarter_label = (fixed in {"1", "2", "3", "4"}
                         and str(previous.get("text", "")).casefold() in {"quy", "quý", "quarter"}
                         and all(k in previous and k in token for k in ("x0", "x1", "top", "bottom"))
                         and 0 <= token["x0"] - previous["x1"] <= 4 * (token["bottom"] - token["top"])
                         and abs(token["top"] - previous["top"]) <= max(token["bottom"] - token["top"], previous["bottom"] - previous["top"]))
        if fixed != text and (re.fullmatch(r"20[0-3]\d", fixed) or any(ch.isalpha() for ch in fixed) or quarter_label):
            token["source_text"], token["text"] = text, fixed
            token["glyph_normalization"] = GLYPH_NORMALIZATION_CONTRACT
            changed += 1
    return changed


def retain_numeric_glyph_boxes(tokens, *, image_bytes, image_sha256, image_height, engine, engine_version):
    """Character boxes from the identical full page/config; never from a resized cell crop."""
    if not any("²" in t["text"] and _AMOUNT_TOKEN.fullmatch(t["text"]) for t in tokens):
        return
    result = subprocess.run([str(engine), "stdin", "stdout", "-l", OCR_CONFIG["language"],
                             "--psm", str(OCR_CONFIG["psm"]), "makebox"],
                            input=image_bytes, capture_output=True)
    if result.returncode:
        return  # no evidence means the existing numeric gate still blocks
    boxes = []
    for line in result.stdout.decode("utf-8").splitlines():
        fields = line.rsplit(" ", 5)
        if len(fields) != 6:
            continue
        try:
            char, left, bottom, right, top, _ = fields
            boxes.append(dict(text=char, x0=int(left), x1=int(right),
                              top=image_height-int(top), bottom=image_height-int(bottom)))
        except ValueError:
            return
    for token in tokens:
        if "²" not in token["text"] or not _AMOUNT_TOKEN.fullmatch(token["text"]):
            continue
        selected = [b for b in boxes if token["x0"] <= (b["x0"]+b["x1"])/2 <= token["x1"]
                    and token["top"] <= (b["top"]+b["bottom"])/2 <= token["bottom"]]
        if "".join(b["text"] for b in selected) == token["text"]:
            token["glyph_evidence"] = {"contract_version": "tesseract_makebox_same_render/v1",
                "rendered_image_sha256": image_sha256, "engine_version": engine_version,
                "config": dict(OCR_CONFIG), "boxes": selected}


def materialize_tsv_pages(record: Mapping[str, Any], *, evidence_root: Path, pages: Sequence[int], engine: Path = DEFAULT_ENGINE,
                          allow_unqualified_native_fallback: bool = False, detect_orientation: bool = False,
                          normalize_superscript_digits: bool = False) -> dict[str, Any]:
    """Render fixed pages after native routing and preserve raw positioned TSV tokens."""
    import fitz
    root = Path(evidence_root)
    source = (root / str(record["relative_path"])).resolve()
    if not source.is_file() or sha256_file(source) != str(record["sha256"]):
        raise ValueError("RETAINED_SOURCE_HASH_MISMATCH")
    engine = Path(engine)
    version = subprocess.run([str(engine), "--version"], capture_output=True, check=True, text=True).stdout.splitlines()[0]
    materialized_pages = []
    document = fitz.open(source)
    try:
        native_text_pages = {number: bool(document[number - 1].get_text("text").strip()) for number in pages if 1 <= number <= document.page_count}
    finally:
        document.close()
    if any(number not in native_text_pages for number in pages):
        raise ValueError("PAGE_OUT_OF_RANGE")
    native_failure = None
    if allow_unqualified_native_fallback and any(native_text_pages.values()):
        from stocklookup_core.evidence.financial_evidence_currency_contract import ENTITY_FAMILY
        if ENTITY_FAMILY.get(str(record.get("ticker") or "").upper()) != "corporate":
            raise ValueError("NATIVE_OCR_FALLBACK_REQUIRES_DECLARED_CORPORATE_ISSUER")
        # A text layer can be present but unusable (broken embedded font maps).
        # Re-run the existing native extractor against these immutable bytes;
        # OCR never supplements or replaces any native candidate.
        from stocklookup_core.financial.official_financial_pdf_page_evidence import build_artifact
        native = build_artifact(document={**dict(record), "entity_type": "corporate",
            "official_url": record["canonical_url"], "retrieved_at": record["observed_at"]}, path=source)
        if native.get("fact_candidates") or native.get("p3f13_panel_facts"):
            raise ValueError("NATIVE_FINANCIAL_CANDIDATES_PRESENT_OCR_FALLBACK_REFUSED")
        native_failure = {"document_sha256": record["sha256"], "native_artifact_identity": native["artifact_identity"],
            "candidate_count": 0, "trigger": "EXPLICIT_OPT_IN_AFTER_NATIVE_ZERO_CANDIDATES",
            "native_page_text_sha256": {str(number): _hash(next(p["page_text"] for p in native["page_evidence"]
                if p["page_number"] == number)) for number in pages}}
    for number in pages:
        if number not in native_text_pages:
            raise ValueError("PAGE_OUT_OF_RANGE")
        if native_text_pages[number] and native_failure is None:
            materialized_pages.append({"page_number": number, "route": "NATIVE_TEXT_AVAILABLE_USE_NATIVE_PATH"})
            continue
        image_bytes, render = _render_image_bytes(source, number)
        orientation = None
        if detect_orientation:
            image_bytes, orientation = _corrected_orientation(engine, image_bytes)
        image_sha256 = orientation["corrected_image_sha256"] if orientation else render["rendered_image_sha256"]
        result = subprocess.run([str(engine), "stdin", "stdout", "-l", OCR_CONFIG["language"], "--psm", str(OCR_CONFIG["psm"]), "tsv"], input=image_bytes, capture_output=True, check=True)
        tokens = _parse_tsv(result.stdout, page_number=number, image_sha256=image_sha256)
        # Same-render character evidence is retained only for U+00B2 amount tokens.
        import PIL.Image
        retain_numeric_glyph_boxes(tokens, image_bytes=image_bytes, image_sha256=image_sha256,
                                   image_height=PIL.Image.open(BytesIO(image_bytes)).height,
                                   engine=engine, engine_version=version)
        adapters = {}
        if orientation:
            adapters["orientation_correction"] = orientation
        if normalize_superscript_digits:
            changed = _normalize_glyph_digits(tokens)
            if changed:
                adapters["glyph_normalization"] = {"contract_version": GLYPH_NORMALIZATION_CONTRACT, "tokens_normalized": changed}
        materialized_pages.append({**({"ocr_adapters": adapters} if adapters else {}),
            "page_number": number, "route": "UNQUALIFIED_NATIVE_TSV_OCR" if native_text_pages[number] else "IMAGE_ONLY_TSV_OCR",
            **({"native_failure_evidence": native_failure} if native_text_pages[number] else {}),
            "positioned_token_provenance": "OCR_TSV_POSITIONED_TOKEN", "source_image_evidence": {"document_sha256": record["sha256"], "source_page": number, **render},
            "ocr_derived_text_evidence": {"engine_version": version, "config": OCR_CONFIG, "tokens": tokens, "token_count": len(tokens)},
        })
    return {"contract_version": CONTRACT_VERSION, "document_id": record["document_id"], "document_sha256": record["sha256"], "ocr_config": OCR_CONFIG, "pages": materialized_pages, "materialization_id": _hash({"document_sha256": record["sha256"], "pages": materialized_pages})}


def _statement_family(tokens: Sequence[Mapping[str, Any]]) -> str | None:
    text = _normalize(" ".join(str(token["text"]) for token in sorted(tokens, key=lambda token: int(token["raw_token_order"]))))
    matches = [family for family, alternatives in _FAMILY_ANCHORS.items() if any(all(anchor in text for anchor in option) for option in alternatives)]
    return matches[0] if len(matches) == 1 else None


def _is_explicit_statement_continuation(tokens: Sequence[Mapping[str, Any]]) -> bool:
    text = _normalize(" ".join(str(token["text"]) for token in sorted(tokens, key=lambda token: int(token["raw_token_order"]))))
    return "tiep theo" in text or "continued" in text


def _pages_by_statement_family(materialization: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    staged = []
    for raw_page in sorted(materialization.get("pages") or [], key=lambda item: int(item.get("page_number", 0))):
        payload = raw_page.get("ocr_derived_text_evidence") or {}
        tokens = payload.get("tokens") or []
        staged.append((raw_page, payload, tokens, _statement_family(tokens)))
    known = {int(raw_page["page_number"]): family for raw_page, _, _, family in staged if family}
    pages: dict[str, list[dict[str, Any]]] = {}
    for raw_page, payload, tokens, direct_family in staged:
        number = int(raw_page["page_number"])
        family = direct_family
        continued_from_page = None
        # A page without a statement title is admissible only when it says that it
        # continues and the immediately preceding selected page has one unique,
        # already-recognized family.  This never bridges a page gap or a family
        # ambiguity.
        if family is None and _is_explicit_statement_continuation(tokens):
            predecessor = known.get(number - 1)
            if predecessor:
                family, continued_from_page = predecessor, number - 1
                known[number] = family
        if family:
            pages.setdefault(family, []).append({"page_number": number, "document_sha256": materialization["document_sha256"],
                "statement_family": family, "positioned_token_provenance": raw_page.get("positioned_token_provenance"),
                "positioned_tokens": tokens, "source_image_evidence": raw_page.get("source_image_evidence"),
                "primary_ocr_evidence": {"engine_version": payload.get("engine_version"), "config": payload.get("config")},
                **({"native_failure_evidence": raw_page["native_failure_evidence"]} if raw_page.get("native_failure_evidence") else {}),
                "continued_from_page": continued_from_page})
    return pages


def resolve_scoped_unit_evidence(materialization: Mapping[str, Any]) -> dict[str, Any]:
    """Collect only explicit unit declarations on the exact OCR statement page."""
    declarations = []
    for family, pages in _pages_by_statement_family(materialization).items():
        for page in pages:
            page_declarations = declaration_from_tokens(
                tokens=page["positioned_tokens"], document_sha256=str(materialization["document_sha256"]),
                page_number=int(page["page_number"]), statement_family=family,
                table_id=f"ocr-page:{materialization['document_sha256']}:{page['page_number']}:{family}",
            )
            declarations.extend(page_declarations)
            if page_declarations or page.get("continued_from_page") is None:
                continue
            predecessor = [item for item in declarations if item.get("document_sha256") == materialization["document_sha256"]
                           and item.get("statement_family") == family and int(item.get("page_number", -1)) == int(page["continued_from_page"])]
            semantics = {(item.get("currency"), item.get("unit_scale")) for item in predecessor}
            if len(semantics) == 1 and predecessor:
                inherited = sorted(predecessor, key=lambda item: str(item.get("evidence_id", "")))[0]
                declarations.append({**inherited, "scope_level": "statement_page", "page_number": int(page["page_number"]),
                                     "table_id": None, "continuation_of_page": int(page["continued_from_page"]),
                                     "evidence_id": _hash({"continuation": inherited["evidence_id"], "page": page["page_number"]})})
    return {"contract_version": "financial_statement_scoped_unit_resolution/v1",
            "document_sha256": materialization["document_sha256"], "declarations": declarations}


def resolve_scoped_statement_scope_evidence(materialization: Mapping[str, Any]) -> dict[str, Any]:
    """Recover only an explicit consolidated/separate title on each OCR table page.

    A scope marker in prose is not enough: the marker must occur in the heading
    region of the same recognized statement page.  Continuation pages are kept
    distinct, so a title on one page cannot silently authorize another page.
    """
    declarations = []
    for family, pages in _pages_by_statement_family(materialization).items():
        for page in pages:
            tokens = list(page["positioned_tokens"])
            if not tokens:
                continue
            top = min(float(token.get("top", 0.0)) for token in tokens)
            bottom = max(float(token.get("bottom", top)) for token in tokens)
            heading_limit = top + max(1.0, (bottom - top) * 0.35)
            heading = [token for token in tokens if float(token.get("top", top)) <= heading_limit]
            normalized = _normalize(" ".join(str(token.get("text", "")) for token in heading))
            markers = []
            if "hop nhat" in normalized or "consolidated" in normalized:
                markers.append("consolidated")
            if "bao cao rieng" in normalized or "separate" in normalized:
                markers.append("separate")
            if len(markers) != 1:
                if page.get("continued_from_page") is not None:
                    predecessor = [item for item in declarations if item.get("statement_family") == family
                                   and int(item.get("page_number", -1)) == int(page["continued_from_page"])]
                    scopes = {item.get("statement_scope") for item in predecessor}
                    if len(scopes) == 1 and predecessor:
                        inherited = sorted(predecessor, key=lambda item: str(item.get("evidence_id", "")))[0]
                        declarations.append({**inherited, "page_number": int(page["page_number"]),
                                             "continuation_of_page": int(page["continued_from_page"]),
                                             "evidence_id": _hash({"continuation": inherited["evidence_id"], "page": page["page_number"]})})
                continue
            marker = markers[0]
            marker_tokens = [token for token in heading if _normalize(str(token.get("text", ""))) in {"hop", "nhat", "consolidated", "rieng", "separate"}]
            declarations.append({
                "statement_scope": marker, "scope_level": "statement_page",
                "document_sha256": materialization["document_sha256"], "page_number": int(page["page_number"]),
                "statement_family": family,
                "source_span": {"token_ids": [str(token.get("token_id", "")) for token in marker_tokens],
                                "raw_token_order": [int(token.get("raw_token_order", 0)) for token in marker_tokens]},
                "evidence_text": " ".join(str(token.get("text", "")) for token in heading),
                "evidence_id": _hash({"document_sha256": materialization["document_sha256"], "page_number": page["page_number"],
                                      "statement_family": family, "statement_scope": marker,
                                      "raw_token_order": [int(token.get("raw_token_order", 0)) for token in marker_tokens]}),
            })
    return {"contract_version": "financial_statement_scoped_scope_resolution/v1",
            "document_sha256": materialization["document_sha256"], "declarations": declarations}


def resolve_statement_scope_for_page(scope_evidence: Mapping[str, Any], *, document_sha256: str,
                                     page_number: int, statement_family: str) -> dict[str, Any]:
    """Resolve one exact statement page's explicit scope marker, failing on conflict."""
    declarations = [dict(item) for item in scope_evidence.get("declarations") or [] if
                    item.get("document_sha256") == document_sha256 and int(item.get("page_number", -1)) == page_number
                    and item.get("statement_family") == statement_family and item.get("scope_level") == "statement_page"]
    scopes = {item.get("statement_scope") for item in declarations}
    if len(scopes) != 1:
        return {"state": "STATEMENT_SCOPE_BLOCKED", "reason": "SCOPED_STATEMENT_SCOPE_MISSING_OR_CONFLICTING",
                "evidence": sorted(declarations, key=lambda item: str(item.get("evidence_id", "")))}
    evidence = sorted(declarations, key=lambda item: str(item.get("evidence_id", "")))[0]
    return {"state": "QUALIFIED", "statement_scope": evidence["statement_scope"], "evidence": evidence}


def _code_crop_bbox(locator: Mapping[str, Any], source_image: Mapping[str, Any]) -> dict[str, int]:
    """Derive a code-cell crop only from the code band and its physical row."""
    bands = locator["row_object"]["column_bands"]["bands"]
    row = locator["code_row_bbox"]
    width = int(source_image["rendered_width"])
    height = int(source_image["rendered_height"])
    left = max(0, min(width, math.floor(float(bands["line_code"]["x0"]))))
    right = max(left + 1, min(width, math.ceil(float(bands["line_code"]["x1"]))))
    top = max(0, min(height, math.floor(float(row["top"]))))
    bottom = max(top + 1, min(height, math.ceil(float(row["bottom"]))))
    if left >= right or top >= bottom:
        raise ValueError("LINE_CODE_CROP_BOUNDS_INVALID")
    return {"left": left, "top": top, "right": right, "bottom": bottom,
            "coordinate_system": "base_rendered_image_pixels_top_left"}


def assess_secondary_line_code_raw(expected_line_code: str, raw_output: str) -> tuple[str, str]:
    """Accept only the exact raw, field-scoped ASCII line code; never repair it."""
    field_raw = str(raw_output).strip()
    exact_ascii_code = bool(_VALID_LINE_CODE_RE.fullmatch(field_raw)) and field_raw.isascii()
    if not exact_ascii_code:
        return field_raw, "SECONDARY_CODE_NOT_EXACT"
    if field_raw != expected_line_code:
        return field_raw, "CONFLICTING_PRIMARY_SECONDARY_CODE"
    return field_raw, "QUALIFIED_BY_SECONDARY_RAW_CODE"


def _run_secondary_line_code_read(
    locator: Mapping[str, Any], *, expected_line_code: str, source: Path,
    source_image: Mapping[str, Any], primary_ocr_evidence: Mapping[str, Any], materialization_id: str, engine: Path,
) -> dict[str, Any]:
    """Run the one fixed, field-scoped secondary OCR read for one malformed cell."""
    from PIL import Image
    image_bytes, render = _render_image_bytes(source, int(locator["page"]))
    if render["rendered_image_sha256"] != source_image.get("rendered_image_sha256"):
        raise ValueError("PRIMARY_RENDER_IDENTITY_MISMATCH")
    crop_bbox = _code_crop_bbox(locator, source_image)
    with Image.open(BytesIO(image_bytes)) as image:
        crop = image.crop((crop_bbox["left"], crop_bbox["top"], crop_bbox["right"], crop_bbox["bottom"]))
        crop_buffer = BytesIO()
        crop.save(crop_buffer, format="PNG")
        crop_bytes = crop_buffer.getvalue()
        enlarged = crop.resize((crop.width * CELL_CODE_READ_CONFIG["upscale_factor"], crop.height * CELL_CODE_READ_CONFIG["upscale_factor"]), Image.Resampling.LANCZOS)
        enlarged_buffer = BytesIO()
        enlarged.save(enlarged_buffer, format="PNG")
        secondary_input = enlarged_buffer.getvalue()
    command = [str(engine), "stdin", "stdout", "-l", CELL_CODE_READ_CONFIG["language"], "--psm", str(CELL_CODE_READ_CONFIG["psm"])]
    for key, value in CELL_CODE_READ_CONFIG["tesseract_variables"].items():
        command.extend(["-c", f"{key}={value}"])
    result = subprocess.run(command, input=secondary_input, capture_output=True, check=True)
    raw_output = result.stdout.decode("utf-8", errors="replace")
    field_raw, disposition = assess_secondary_line_code_raw(expected_line_code, raw_output)
    primary = {"raw_token": locator["observed_line_code_raw"], "bbox": locator["code_cell_bbox"],
               "base_render_identity": dict(source_image), "full_page_ocr": dict(primary_ocr_evidence),
               "materialization_id": materialization_id}
    return {
        "contract_version": CELL_CODE_READ_CONTRACT, "expected_line_code": expected_line_code,
        "primary_evidence": primary, "row_identity": locator["row_object"],
        "code_band_bbox": dict(locator["row_object"]["column_bands"]["bands"]["line_code"]), "crop_bbox": crop_bbox,
        "crop_image_sha256": hashlib.sha256(crop_bytes).hexdigest(), "secondary_input_sha256": hashlib.sha256(secondary_input).hexdigest(),
        "secondary_ocr": {"engine": Path(engine).name, "config": CELL_CODE_READ_CONFIG, "raw_output": raw_output,
                           "field_raw": field_raw, "run_count": 1},
        "competing_code_candidate_count": 1, "disposition": disposition,
    }


def resolve_ambiguous_debt_line_code_cells(
    materialization: Mapping[str, Any], *, record: Mapping[str, Any], evidence_root: Path,
    reporting_period: str, engine: Path = DEFAULT_ENGINE, include_operating_cash_flow: bool = False,
) -> dict[str, Any]:
    """Resolve one malformed code cell per debt component and optional operating flow.

    Exact primary codes stay authoritative.  For a malformed code, all candidate
    rows are located before one fixed crop read is permitted; no output can be used
    to adjust the crop, OCR configuration, or requested code.
    """
    root = Path(evidence_root)
    source = (root / str(record["relative_path"])).resolve()
    if not source.is_file() or sha256_file(source) != str(record["sha256"]) or str(record["sha256"]) != str(materialization["document_sha256"]):
        raise ValueError("RETAINED_SOURCE_HASH_MISMATCH")
    pages_by_family = _pages_by_statement_family(materialization)
    cells = []
    rules = DEBT_COMPONENT_RULES
    label_terms = dict(DEBT_COMPONENT_LABEL_TERMS)
    if include_operating_cash_flow:
        rules += (("operating_cash_flow", "cash_flow", "20"),)
        label_terms["operating_cash_flow"] = ("thuan", "hoat", "dong", "kinh", "doanh")
    for metric, family, code in rules:
        primary_matches = [match_geometry_table_row(page, line_code=code, target_period=reporting_period) for page in pages_by_family.get(family, [])]
        primary_matches = [match for match in primary_matches if match is not None]
        if len(primary_matches) == 1:
            cells.append({"canonical_metric": metric, "expected_line_code": code, "state": "PRIMARY_EXACT", "match": primary_matches[0], "secondary_run_count": 0})
            continue
        locators = [match_geometry_ambiguous_line_code_cell(page, target_period=reporting_period, required_label_terms=label_terms[metric]) for page in pages_by_family.get(family, [])]
        locators = [item for item in locators if item is not None]
        if len(locators) != 1:
            cells.append({"canonical_metric": metric, "expected_line_code": code, "state": "BLOCKED", "reason": "AMBIGUOUS_CODE_CELL_ROW_NOT_UNIQUE", "primary_match_count": len(primary_matches), "secondary_run_count": 0})
            continue
        page = next(item for item in pages_by_family[family] if int(item["page_number"]) == int(locators[0]["page"]))
        cell = _run_secondary_line_code_read(locators[0], expected_line_code=code, source=source,
                                             source_image=page["source_image_evidence"], primary_ocr_evidence=page["primary_ocr_evidence"],
                                             materialization_id=str(materialization["materialization_id"]), engine=Path(engine))
        entry = {"canonical_metric": metric, "expected_line_code": code, "primary_match_count": len(primary_matches),
                 "secondary_run_count": 1, "cell_evidence": cell}
        if cell["disposition"] == "QUALIFIED_BY_SECONDARY_RAW_CODE":
            match = dict(locators[0])
            row_object = dict(match["row_object"])
            row_object["line_code"] = code
            match["row_object"] = row_object
            entry.update({"state": "QUALIFIED", "match": match})
        else:
            entry.update({"state": "BLOCKED", "reason": cell["disposition"]})
        cells.append(entry)
    return {"contract_version": CELL_CODE_READ_CONTRACT, "document_sha256": materialization["document_sha256"],
            "materialization_id": materialization["materialization_id"], "cells": cells,
            "resolution_id": _hash({"document_sha256": materialization["document_sha256"], "materialization_id": materialization["materialization_id"], "cells": cells})}


_PROFIT_LOSS_QUALIFIER = re.compile(r"(nhuan)\s*/?\s*\((?:lo|ie|le)\)")


def _quarterly_label_supports_metric(metric: str, label: str) -> bool:
    """Quarterly path only: "Lợi nhuận/(lỗ)" carries a short sign qualifier in parentheses.

    The qualifier (and its OCR damage, e.g. "(Ié)") is dropped only directly after "nhuận";
    every identity-bearing and forbidden term of the existing contract still applies.
    """
    from stocklookup_core.evidence.financial_row_identity import _identity_fold
    folded = _PROFIT_LOSS_QUALIFIER.sub(lambda match: match.group(1), _identity_fold(label))
    return folded != _identity_fold(label) and row_label_supports_metric(metric, folded)


def qualify_table_facts(materialization: Mapping[str, Any], *, ticker: str, reporting_period: str, currency: str = "VND", unit_scale: int = 1,
                        include_earnings_quality_components: bool = False,
                        line_code_cell_resolution: Mapping[str, Any] | None = None,
                        scoped_unit_evidence: Mapping[str, Any] | None = None,
                        scoped_statement_scope_evidence: Mapping[str, Any] | None = None,
                        quarterly_four_column: bool = False) -> dict[str, Any]:
    """Produce qualified and blocked candidates; no panel mutation occurs here."""
    if quarterly_four_column and not re.fullmatch(r"20[0-3]\d-Q[1-4]", str(reporting_period)):
        raise ValueError("QUARTERLY_FOUR_COLUMN_REQUIRES_QUARTER_PERIOD")
    qualified: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    pages_by_family = _pages_by_statement_family(materialization)
    resolved_cells = {str(item.get("canonical_metric")): item for item in (line_code_cell_resolution or {}).get("cells", [])}
    def attempt(metric: str, family: str, code: str) -> dict[str, Any] | None:
        matches = []
        rejected_labels = []
        for page in pages_by_family.get(family, []):
            for candidate_code in (("270", "280") if metric == "total_assets" else (code,)):
                if quarterly_four_column:
                    # A quarterly target never falls back to the two-column (year-to-date) engine.
                    match = match_quarterly_four_column_row(page, line_code=candidate_code, target_period=reporting_period)
                else:
                    match = match_geometry_table_row(page, line_code=candidate_code, target_period=reporting_period)
                # Label-only fallback; amounts, units and periods are never repaired.
                if match and not quarterly_four_column and not row_label_supports_metric(metric, str(match.get("line_text") or "")):
                    wrapped = match_geometry_table_row(page, line_code=candidate_code, target_period=reporting_period,
                                                       bind_wrapped_label=True)
                    if wrapped and row_label_supports_metric(metric, str(wrapped.get("line_text") or "")):
                        match = wrapped
                if match and metric == "total_assets" and not row_label_supports_metric(metric,
                        str((match.get("row_object") or {}).get("reconstructed_label") or match.get("line_text") or "")):
                    rejected_labels.append(candidate_code)
                    continue
                if match is not None:
                    matches.append((match, candidate_code))
        if metric == "total_assets" and not matches and rejected_labels:
            blocked.append({"canonical_metric": metric, "line_code": rejected_labels[0], "statement_family": family,
                            "state": "BLOCKED", "reason": "ROW_LABEL_DOES_NOT_SUPPORT_METRIC"})
            return None
        cell_resolution = resolved_cells.get(metric)
        cell_evidence = None
        if len(matches) == 1:
            match, code = matches[0]
        elif cell_resolution and cell_resolution.get("state") == "QUALIFIED":
            match = cell_resolution["match"]
            cell_evidence = cell_resolution.get("cell_evidence")
        else:
            blocked.append({"canonical_metric": metric, "line_code": code, "statement_family": family, "state": "BLOCKED", "reason": "ROW_NOT_UNIQUE_OR_NOT_GEOMETRICALLY_RESOLVED", "match_count": len(matches)})
            return None
        label_text = str((match.get("row_object") or {}).get("reconstructed_label") or match.get("line_text") or "")
        if not (row_label_supports_metric(metric, label_text) or (quarterly_four_column and _quarterly_label_supports_metric(metric, label_text))):
            blocked.append({"canonical_metric": metric, "line_code": code, "statement_family": family, "state": "BLOCKED",
                            "reason": "ROW_LABEL_DOES_NOT_SUPPORT_METRIC"})
            return None
        table_id = f"ocr-page:{materialization['document_sha256']}:{match['page']}:{family}"
        unit = ({"state": "QUALIFIED", "scope_level": "legacy_caller_contract", "currency": currency,
                 "unit_scale": unit_scale, "unit_label": currency, "evidence": None}
                if scoped_unit_evidence is None else resolve_unit_for_scope(
                    scoped_unit_evidence.get("declarations") or [], document_sha256=str(materialization["document_sha256"]),
                    page_number=int(match["page"]), statement_family=family, table_id=table_id))
        if unit["state"] != "QUALIFIED":
            blocked.append({"canonical_metric": metric, "line_code": code, "statement_family": family,
                            "state": "BLOCKED", "reason": "UNIT_SCALE_BLOCKED", "unit_resolution": unit})
            return None
        scope = None if scoped_statement_scope_evidence is None else resolve_statement_scope_for_page(
            scoped_statement_scope_evidence, document_sha256=str(materialization["document_sha256"]),
            page_number=int(match["page"]), statement_family=family,
        )
        if scope is not None and (scope["state"] != "QUALIFIED" or scope["statement_scope"] != "consolidated"):
            blocked.append({"canonical_metric": metric, "line_code": code, "statement_family": family,
                            "state": "BLOCKED", "reason": "STATEMENT_SCOPE_BLOCKED", "scope_resolution": scope})
            return None
        source_page = next(page for page in pages_by_family[family] if page["page_number"] == match["page"])
        from stocklookup_core.evidence.official_ocr_layout_proof import numeric_token_value
        numeric_raw, numeric_proof = numeric_token_value(match["current_raw"], source_page.get("positioned_tokens") or [],
            (source_page.get("source_image_evidence") or {}).get("rendered_image_sha256"),
            match["row_object"].get("current_value_bbox") or {})
        try:
            value = parse_accounting_integer(numeric_raw)[0] * int(unit["unit_scale"])
        except ValueError:
            blocked.append({"canonical_metric": metric, "line_code": code, "statement_family": family, "state": "BLOCKED", "reason": "OCR_NUMERIC_AMBIGUITY", "raw_value": match["current_raw"]})
            return None
        reason_codes = ["OFFICIAL_EVIDENCE_QUALIFIED", "IMAGE_ONLY_TSV_OCR_GEOMETRY", "EXACT_LINE_CODE"]
        if quarterly_four_column:
            reason_codes = ["OFFICIAL_QUARTERLY_STATEMENT_ROW", "IMAGE_ONLY_TSV_OCR_QUARTERLY_FOUR_COLUMN", "EXACT_LINE_CODE"]
        source_page = next(page for page in pages_by_family[family] if page["page_number"] == match["page"])
        if source_page.get("native_failure_evidence"):
            reason_codes[1] = "UNQUALIFIED_NATIVE_TSV_OCR_GEOMETRY"
        if cell_evidence:
            reason_codes[-1] = "CELL_LEVEL_EXACT_LINE_CODE"
        lineage = {"document_sha256": materialization["document_sha256"], "source_page": match["page"], "line_code": code,
                   "row_object": match["row_object"], "source_image_evidence": next(page["source_image_evidence"] for page in pages_by_family[family] if page["page_number"] == match["page"]),
                   "ocr_derived_text_evidence": {"materialization_id": materialization["materialization_id"], "current_raw": match["current_raw"], "comparative_raw": match["comparative_raw"]},
                   "table_id": table_id, "unit_evidence": unit, "statement_scope_evidence": scope}
        if numeric_proof:
            lineage["ocr_derived_text_evidence"]["numeric_glyph_proof"] = numeric_proof
        if source_page.get("native_failure_evidence"):
            lineage["native_failure_evidence"] = source_page["native_failure_evidence"]
        if cell_evidence:
            lineage["line_code_cell_evidence"] = cell_evidence
        fact = {"canonical_metric": metric, "value": value, "currency": unit["currency"], "unit_scale": unit["unit_scale"], "reporting_period": reporting_period, "statement_family": family, "qualification_state": "QUALIFIED", "reason_codes": reason_codes, "source_lineage": lineage}
        if quarterly_four_column:
            fact.update(qualification_state="QUALIFIED_UNREVIEWED_QUARTERLY_RESEARCH",
                        evidence_tier="UNREVIEWED_QUARTERLY", audit_or_review_status="unreviewed",
                        official_fact_admitted=False, strict_valuation_eligible=False,
                        existing_consumer_usable=False)
            fact["column_role"] = "CURRENT_QUARTER"
            try:
                prior_value = parse_accounting_integer(match["comparative_raw"])[0] * int(unit["unit_scale"])
            except ValueError:
                blocked.append({"canonical_metric": metric, "line_code": code, "statement_family": family, "state": "BLOCKED",
                                "reason": "OCR_NUMERIC_AMBIGUITY", "raw_value": match["comparative_raw"], "column_role": "PRIOR_YEAR_QUARTER"})
            else:
                year, quarter = reporting_period.split("-")
                prior_period = f"{int(year) - 1}-{quarter}"
                comparatives.append({**fact, "value": prior_value, "reporting_period": prior_period, "column_role": "PRIOR_YEAR_QUARTER",
                                     "reason_codes": [*reason_codes, "COMPARATIVE_COLUMN_OF_LATER_REPORT"]})
        return fact
    comparatives: list[dict[str, Any]] = []
    rules = [rule for rule in STANDARD_FACT_RULES if rule[1] == "income_statement"] if quarterly_four_column else STANDARD_FACT_RULES
    for rule in rules:
        fact = attempt(*rule)
        if fact:
            qualified.append(fact)
    if quarterly_four_column:
        # Quarterly scope is the income statement: balance sheets equal the reviewed H1 date and
        # quarterly cash flows are cumulative.  Comparatives are separate prior-year facts.
        qualified.extend(comparatives)
        return {"contract_version": CONTRACT_VERSION, "ticker": ticker, "document_sha256": materialization["document_sha256"],
                "reporting_period": reporting_period, "qualified_facts": qualified, "blocked_candidates": blocked,
                "candidate_count": len(qualified) + len(blocked)}
    if include_earnings_quality_components:
        for name, family, code in EARNINGS_COMPONENT_RULES:
            component = attempt(name, family, code)
            if component:
                qualified.append(component)
    components = [attempt(name, family, code) for name, family, code in DEBT_COMPONENT_RULES]
    if all(components) and len({(item["currency"], item["unit_scale"]) for item in components}) == 1:
        short, long = components
        qualified.append({
            "canonical_metric": "total_interest_bearing_debt", "value": short["value"] + long["value"],
            "currency": short["currency"], "unit_scale": short["unit_scale"], "reporting_period": reporting_period,
            "statement_family": "balance_sheet", "qualification_state": "QUALIFIED",
            "reason_codes": ["OFFICIAL_EVIDENCE_QUALIFIED", "IMAGE_ONLY_TSV_OCR_GEOMETRY", "EXPLICIT_DEBT_COMPONENT_SUM"],
            "debt_components": components,
            "source_lineage": {"document_sha256": materialization["document_sha256"], "source_page": short["source_lineage"]["source_page"],
                "source_pages": [short["source_lineage"]["source_page"], long["source_lineage"]["source_page"]],
                "row_object": short["source_lineage"]["row_object"], "source_image_evidence": short["source_lineage"]["source_image_evidence"],
                "ocr_derived_text_evidence": short["source_lineage"]["ocr_derived_text_evidence"], "unit_evidence": short["source_lineage"]["unit_evidence"], "debt_component_lineages": [short["source_lineage"], long["source_lineage"]]},
        })
    else:
        blocked.append({"canonical_metric": "total_interest_bearing_debt", "state": "BLOCKED", "reason": "DEBT_COMPONENT_INCOMPLETE"})
    return {"contract_version": CONTRACT_VERSION, "ticker": ticker, "document_sha256": materialization["document_sha256"], "reporting_period": reporting_period, "qualified_facts": qualified, "blocked_candidates": blocked, "candidate_count": len(qualified) + len(blocked)}


def panel_facts_from_qualified_ocr(
    qualification: Mapping[str, Any], *, entity_type: str, statement_scope: str,
    audit_or_review_status: str, knowledge_available_at: str, observed_at: str,
    assurance_evidence: Mapping[str, Any] | None = None,
    document_metadata: Mapping[str, Any] | None = None,
    source_record: Mapping[str, Any] | None = None, retained_bytes: bytes | None = None,
    source_registry: Mapping[str, Any] | None = None, document_pages: Mapping[int, str] | None = None,
    evidence_subdir: str | None = None, ocr_layout_proof: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Adapt already-qualified OCR geometry facts to the existing P3-F13 ingress shape.

    This function is deliberately document-generic: issuer, period, source hash and
    exact row evidence come only from ``qualification``.  It never re-parses or
    repairs OCR text, and refuses incomplete metadata before an ingress candidate
    can be constructed.

    Assurance is one explicit contract (``official_financial_assurance_evidence``): only
    ``audited`` or ``reviewed`` may ingress, and ``reviewed`` additionally requires the
    retained-document evidence that proves it.  The status is preserved on every fact.
    """
    if any(fact.get("evidence_tier") == "UNREVIEWED_QUARTERLY"
           or fact.get("qualification_state") == "QUALIFIED_UNREVIEWED_QUARTERLY_RESEARCH"
           for fact in qualification.get("qualified_facts") or []):
        raise ValueError("UNREVIEWED_QUARTERLY_REQUIRES_SEPARATE_RESEARCH_TIER")
    if statement_scope != "consolidated":
        raise ValueError("OCR_DOCUMENT_METADATA_NOT_QUALIFIED")
    ticker = str(qualification.get("ticker") or "").upper()
    document_sha = str(qualification.get("document_sha256") or "")
    period = str(qualification.get("reporting_period") or "")
    if not ticker or not document_sha or not period:
        raise ValueError("OCR_QUALIFICATION_IDENTITY_MISSING")
    assurance = validate_assurance_claim(audit_or_review_status, assurance_evidence, document_sha256=document_sha)
    try:
        period_start, period_end = period_bounds(period)
    except ValueError as error:
        raise ValueError("OCR_PERIOD_NOT_SUPPORTED") from error
    annual = period.isdigit()
    if audit_or_review_status == REVIEWED and annual:
        raise ValueError("REVIEWED_STATUS_REQUIRES_INTERIM_PERIOD")
    if not str(knowledge_available_at) or str(knowledge_available_at)[:10] <= period_end:
        raise ValueError("KNOWLEDGE_TIME_NOT_AFTER_PERIOD_END")
    output: list[dict[str, Any]] = []
    _layout_ref = None
    if ocr_layout_proof is not None:
        from stocklookup_core.evidence.official_ocr_layout_proof import proof_reference
        _layout_ref = proof_reference(ocr_layout_proof)
    instantaneous = {"cash_and_equivalents", "total_assets", "shareholders_equity", "total_interest_bearing_debt"}
    for fact in qualification.get("qualified_facts") or []:
        if fact.get("qualification_state") != "QUALIFIED":
            continue
        lineage = dict(fact.get("source_lineage") or {})
        row = dict(lineage.get("row_object") or {})
        source_image = dict(lineage.get("source_image_evidence") or {})
        ocr = dict(lineage.get("ocr_derived_text_evidence") or {})
        if not row or not source_image or not ocr or source_image.get("document_sha256") != document_sha:
            raise ValueError("OCR_ROW_EVIDENCE_INCOMPLETE")
        citation_id = _hash({"contract": CONTRACT_VERSION, "document_sha256": document_sha,
                             "page": lineage.get("source_page"), "statement_family": fact.get("statement_family"),
                             "line_code": lineage.get("line_code"), "row_object": row,
                             "rendered_image_sha256": source_image.get("rendered_image_sha256"),
                             "materialization_id": ocr.get("materialization_id")})
        metric = str(fact["canonical_metric"])
        output.append({
            "issuer_identity": ticker, "entity_type": entity_type, "applicability_state": "APPLICABLE",
            "authority_tier": "promoted_corporate_evidence", "canonical_metric": metric,
            "value": fact["value"], "currency": fact["currency"], "unit_scale": fact["unit_scale"],
            "reporting_period": period, "period_type": "annual" if annual else "interim",
            "period_start": period_start, "period_end": period_end, "statement_scope": statement_scope,
            "audit_or_review_status": audit_or_review_status,
            "statement_family": fact["statement_family"],
            "temporal_nature": "instant" if metric in instantaneous else "duration",
            "qualification_state": "QUALIFIED", "is_positive_authority": True,
            "knowledge_available_at": knowledge_available_at, "observed_at": observed_at,
            "temporal_envelope": {"as_of": period, "domain": "financial_statement",
                "field_id": f"ocr-tsv:{document_sha}:{metric}:{period}", "field_name": metric,
                "freshness_status": "historical", "knowledge_available_at": knowledge_available_at,
                "observed_at": observed_at, "pit_eligible": True, "pit_status": "QUALIFIED",
                "quality_status": "qualified", "value": fact["value"]},
            "reason_codes": list(fact.get("reason_codes") or []),
            "source_lineage": {"provider": "official_issuer_ir", "authority_tier": "promoted_corporate_evidence",
                "document_sha256": document_sha, "citation_id": citation_id, "evidence_id": citation_id,
                "source_page": lineage.get("source_page"), "line_code": lineage.get("line_code"),
                "row_object": row, "source_image_evidence": source_image,
                "ocr_derived_text_evidence": ocr, "unit_evidence": lineage.get("unit_evidence"),
                "assurance_evidence": assurance,
                "document_metadata": document_metadata,
                "raw_value_text": ocr.get("current_raw"),
                "raw_row_label": row.get("reconstructed_label"),
                "source_span": {"text": str(row.get("reconstructed_label") or "") + " " + str(ocr.get("current_raw") or ""),
                    "document_sha256": document_sha, "source_page": lineage.get("source_page"), "citation_id": citation_id},
                "evidence_subdir": evidence_subdir,
                **({"native_failure_evidence": lineage["native_failure_evidence"]} if lineage.get("native_failure_evidence") else {}),
                **({"ocr_layout_proof": _layout_ref, "ocr_unit_evidence": lineage.get("unit_evidence")}
                   if _layout_ref is not None else {}),
                "extraction_method": "unqualified_native_tsv_ocr_geometry" if lineage.get("native_failure_evidence") else "image_only_tsv_ocr_geometry"},
        })
        from stocklookup_core.financial.official_financial_filing_evidence import admit_official_financial_fact
        projected = output[-1]
        admission_row = {**projected, "ticker": ticker, "document_sha256": document_sha,
            "citation_id": citation_id, "normalized_value": fact["value"], "unit_scale": 1,
            "source_unit_scale": fact["unit_scale"], "document_metadata": document_metadata,
            "assurance_evidence": assurance, "raw_value_text": ocr.get("current_raw"),
            "raw_row_label": projected["source_lineage"]["raw_row_label"],
            "source_span": projected["source_lineage"]["source_span"],
            **({"ocr_layout_proof": _layout_ref, "ocr_row_object": row,
                "ocr_unit_evidence": lineage.get("unit_evidence")} if _layout_ref is not None else {})}
        admission = admit_official_financial_fact(admission_row, source_record=source_record,
            retained_bytes=retained_bytes, registry=source_registry, document_pages=document_pages,
            **({"ocr_layout_proof": ocr_layout_proof} if _layout_ref is not None else {}))
        projected["admission"] = admission
        if admission["state"] != "ADMITTED":
            projected.update(qualification_state="UNQUALIFIED", is_positive_authority=False,
                             authority_tier="unqualified_official_candidate")
            projected["reason_codes"] = sorted(set(projected["reason_codes"] + admission["reason_codes"]))
            projected["temporal_envelope"].update(pit_eligible=False, pit_status="UNKNOWN", quality_status="unqualified")
            projected["source_lineage"]["authority_tier"] = "unqualified_official_candidate"
    return output
