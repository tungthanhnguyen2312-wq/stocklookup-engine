"""official_financial_structural_table/v1 -- structural recognizer for GENERAL-CORPORATE
bilingual / non-form-code financial statement PDFs.

This is a versioned extension of ``official_financial_pdf_page_evidence`` /
``financial_statement_template_recognizer``, not a new architecture.  It is dispatched
only as a FALLBACK when the existing exact-form recognizer (``official_financial_pdf_
page_evidence.discover_tables``, gated on the literal Circular-200 form-code strings
B01-DN/HN, B02-DN/HN, B03-DN/HN) finds zero tables in a retained native-text corporate
PDF -- the stable AAA exact-form path is never touched or reordered.

Real retained evidence (VNM/HPG/PAN 2022-2025 annual reports) shows the blocked
corporate corpus splits into distinct, evidenced structural families rather than one
generic "bilingual" shape:

* ``ROW_MAJOR_WITH_LINE_CODES`` -- one physical row carries label + VAS line code +
  optional note + current/comparative values together (e.g. PAN: "1. Gross revenue ...
  01 32 16,757,498,726,518 13,716,602,098,224").
* ``COLUMN_MAJOR_WITH_LINE_CODES`` -- the PDF's text layer was drawn column-by-column:
  all row labels, then all line codes, then all note refs, then all current-year
  values, then all comparative-year values, as separate parallel runs of equal length
  (e.g. HPG: 19 label lines, then 19 code lines "01".."60", then two 19-line value
  runs).  A naive per-line row walker silently mispairs labels and values on this
  family; it requires positional run reconstruction instead.
* ``ROW_MAJOR_NO_LINE_CODES`` -- IFRS-style bilingual statements with no VAS line code
  at all, label + current + comparative only (e.g. VNM: "Total assets 56,993,245
  54,232,491").

Recognition is evidence-driven and deterministic throughout: statement-family / period-
column / unit-scale recognition reuse the existing generic, already-tested
``financial_statement_template_recognizer`` functions unchanged; only row/value
extraction -- genuinely unhandled by the existing form-code-table-fragment pipeline --
is new here.  Every extracted value still passes through the existing governed
``annual_financial_ocr_materialization.verified_extraction`` citation-proof contract
(raw label and raw value must be literal substrings of the source page text).

TICKER_SPECIFIC_EXTRACTION_BRANCH_COUNT = 0.  No logic here is keyed on ticker symbol,
issuer name, hostname, or document SHA; layout-family and anchor tables are keyed only
on canonical-metric name and structural evidence.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from typing import Any, Mapping, Sequence

from stocklookup_core.evidence.annual_financial_ocr_materialization import parse_accounting_integer, verified_extraction
from stocklookup_core.financial.financial_statement_template_recognizer import (
    GENERIC_METRIC_RULES,
    RecognizedUnitScale,
    STATEMENT_PATTERNS,
    StatementType,
    _normalize_text,
    recognize_period_column_layout,
    recognize_statement_type,
    recognize_unit_and_scale,
)


VERSION = "official_financial_structural_table/v2"
EXTRACTION_METHOD = "pypdf_native_text_structural_v2"
GEOMETRY_RECOGNIZER_VERSION = "column_major_geometry/v2"

#: The 7-metric AAA/P3-F13 corporate contract, minus total_interest_bearing_debt.
#: Debt's two-component aggregation (GENERIC_DEBT_COMPONENTS) is Vietnamese-anchor-only
#: and its verified_debt_extraction label qualification is stricter than a single-row
#: match; extending it needs its own evidenced anchors and is out of this bounded pass.
CORPORATE_METRICS = (
    "total_assets", "shareholders_equity", "cash_and_equivalents",
    "revenue", "net_income", "operating_cash_flow",
)

_METRIC_CODE: dict[str, str] = {name: str(spec["standard_line_code"]) for name, spec in GENERIC_METRIC_RULES.items()}
_METRIC_STATEMENT: dict[str, StatementType] = {name: spec["statement_type"] for name, spec in GENERIC_METRIC_RULES.items()}

#: Additive English/IFRS-style label anchors, each evidenced from the retained target
#: corpus (see operations-review/retained-official-financial-pdf-extraction-scaleout-
#: v1-20260827/).  These never replace or reorder financial_statement_template_
#: recognizer.GENERIC_METRIC_RULES's own Vietnamese anchors -- they are a separate,
#: purely additive table consulted only by this module's own row matching, so the
#: exact-form AAA path (which never imports this module) is unaffected.
_ENGLISH_ANCHORS: dict[str, tuple[str, ...]] = {
    "revenue": ("net revenue", "revenue"),
    "net_income": ("net profit after tax", "net profit"),
    "attributable_net_income": ("profit after tax attributable to parent", "shareholders of the parent company", "of the parent"),
    "operating_cash_flow": (
        "net cash flows from operating activities",
        "net cash generated from operating activities",
        "net cash flow from operating activities",
    ),
    "total_assets": ("total assets",),
    "shareholders_equity": ("total equity", "equity"),
    "cash_and_equivalents": ("cash and cash equivalents",),
}

_VN_TITLE_MARKERS = ("bang can doi", "bao cao ket qua", "bao cao luu chuyen", "bang can boi")
_CONSOLIDATED_LEAD_IN_STOPWORDS = {"the", "a", "an", "on", "in", "of", "comprise", "comprises", "and", "code"}


def _heading_marks_consolidated(page_text: str, statement_type: StatementType) -> bool:
    """Whether this page's OWN statement-title occurrence is explicitly consolidated.

    recognize_statement_type matches the first pattern that appears anywhere in
    STATEMENT_PATTERNS[type]["titles"] tuple order -- since the generic "balance
    sheet" is a literal substring of "consolidated balance sheet" and sits earlier in
    that tuple, its own title_match can never report the consolidated variant even
    when the page literally says "CONSOLIDATED BALANCE SHEET".  This finds the
    left-most occurrence of ANY known title for this statement type in the page (the
    same occurrence recognize_statement_type would have anchored on) and checks only
    a small window immediately around IT for an explicit consolidated/hop-nhat marker
    -- not the whole page (which would also catch an unrelated narrative mention of
    "the consolidated net profit" far away) and not a fixed top-of-page window (some
    filings place the real heading mid-page, sharing it with a highlights summary).
    """
    norm = _normalize_text(page_text)
    best_position = None
    best_title = ""
    for title in STATEMENT_PATTERNS[statement_type]["titles"]:
        position = norm.find(title)
        if position >= 0 and (best_position is None or position < best_position):
            best_position, best_title = position, title
    if best_position is None:
        return False
    window = norm[max(0, best_position - 60):best_position + len(best_title) + 20]
    marker_pos = window.find("consolidated")
    if marker_pos == -1:
        return "hop nhat" in window
    # A real heading opens directly with "CONSOLIDATED ..." (at most a company name or
    # page number precedes it).  An inline cross-reference inside notes prose --
    # "(Code 224 on Consolidated Balance sheet)", "...which comprise the consolidated
    # balance sheet..." -- always has a preposition/article immediately before it.
    lead_in_words = window[:marker_pos].split()
    return not lead_in_words or lead_in_words[-1] not in _CONSOLIDATED_LEAD_IN_STOPWORDS


def _is_front_matter_or_divider_page(page_text: str) -> bool:
    """A table-of-contents / section-divider / audit-opinion page never IS a primary
    statement table, even when it names one -- a TOC page can legitimately list
    "Consolidated balance sheet" as an entry (HPG23 p5), a section divider can list
    the same title as one of several sub-items (HPG23 p77 "PART VII / AUDITED
    FINANCIAL STATEMENTS / 1. / 2. / 3."), and an auditor's opinion narrates "...which
    comprise the consolidated balance sheet as at 31 December..." in prose (HPG23
    p81).  Recognized by the page's OWN heading region, not by statement-type content.
    """
    heading_lines = [line for line in page_text.splitlines() if line.strip()][:6]
    heading_norm = _normalize_text("\n".join(heading_lines))
    if any(marker in heading_norm for marker in ("notes to", "thuyet minh", "contents", "independent auditor", "auditor s report", "kiem toan doc lap")):
        return True
    bare_enumeration_lines = sum(1 for line in heading_lines if re.fullmatch(r"[0-9]{1,2}\.\s*", line.strip()))
    return bare_enumeration_lines >= 2


_DASH_TOKENS = {"-", "–", "—"}
# A rendering artifact seen in some of these PDFs' native text layers inserts a
# spurious space before a thousands-grouping comma (e.g. "37 ,165,930" for
# "37,165,930" -- confirmed on VNM).  The optional \s? absorbs that gap so the WHOLE
# fragmented span is captured as one token, rather than the plain, unspaced pattern
# only matching from the second comma-group onward and silently returning a truncated
# number (e.g. "165,930") as if it were the real value.  parse_accounting_integer
# still requires an exact, space-free match, so a token this regex captures WITH an
# embedded space correctly fails closed as UNPARSEABLE instead of being repaired.
_NUM_TOKEN_RE = re.compile(r"\(?[0-9]{1,3}(?:\s?[.,][0-9]{3})+\)?")
_CODE_LINE_RE = re.compile(r"^\(?[0-9]{1,3}\)?$")
_NOTE_TOKEN_RE = re.compile(r"^[0-9]{1,2}(?:\.[0-9]{1,2})?$")
_VAS_NOTE_REFERENCE_RE = re.compile(r"^V\.[0-9]{1,2}(?:\([a-z]\))?$")


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _anchors_for(metric: str) -> tuple[str, ...]:
    base = tuple(GENERIC_METRIC_RULES[metric]["label_anchors"])
    extra = _ENGLISH_ANCHORS.get(metric, ())
    seen: list[str] = []
    for anchor in base + extra:
        if anchor not in seen:
            seen.append(anchor)
    return tuple(seen)


_ORDINAL_PREFIX_RE = re.compile(r"^(?:[ivxlcdm]{1,4}\.|[0-9]{1,2}\.|[a-z]\)|-)\s*")


def _anchor_matches(norm_line: str, anchor: str) -> bool:
    """A short/generic anchor (<=2 words) must lead the line; a specific one may match anywhere.

    Guards against a bare anchor like "equity" matching a narrower sub-line such as
    "equity attributable to equity holders" ahead of the true total-equity row.  A
    leading list marker ("1. ", "iii.", "a)") is stripped first so a genuinely
    leading anchor like "3.  Net revenue from goods sold ..." still qualifies.

    A single-word anchor additionally requires the very next word to be numeric (a
    value, code, or note reference), not another word -- "Equity 37,165,930" is the
    real total-equity row, but "Equity investments in other entities 26,121,..." is a
    same-anchor-prefixed but semantically different line (PAN's balance sheet has
    both).  A two-word anchor like "net revenue" is specific enough that its own
    legitimate explanatory continuation ("net revenue FROM goods sold ...") must
    still be accepted, so this stricter check is not applied there.
    """
    words = anchor.split()
    if len(words) == 1:
        unprefixed = _ORDINAL_PREFIX_RE.sub("", norm_line, count=1)
        if unprefixed == anchor:
            return True
        if not unprefixed.startswith(anchor + " "):
            return False
        remainder = unprefixed[len(anchor):].lstrip()
        return not remainder or not remainder[0].isalpha()
    if len(words) == 2:
        unprefixed = _ORDINAL_PREFIX_RE.sub("", norm_line, count=1)
        return unprefixed == anchor or unprefixed.startswith(anchor + " ")
    return anchor in norm_line


def _page_map(pages: Sequence[Mapping[str, Any]]) -> dict[int, str]:
    return {int(page["page_number"]): str(page["page_text"]) for page in pages}


def recognize_layout_family(pages: Sequence[Mapping[str, Any]]) -> str:
    """Classify a document's structural layout family from real recognizer evidence.

    Families are derived from the retained target corpus, not invented ahead of
    evidence: NARRATIVE_ONLY_NO_EMBEDDED_STATEMENT (no page recognizes as any
    statement type -- e.g. an annual-report narrative volume whose statements are a
    separate document), NOTES_DOMINANT_WITH_FRONT_STATEMENT_PAGES (the document is
    mostly notes-to-financial-statements text, with at most a few front primary-
    statement pages), BILINGUAL_ENGLISH_TITLED_STATEMENT_TABLE (recognized pages carry
    English-language statement titles rather than Vietnamese form-code titles), or
    OTHER_STRUCTURED_CORPORATE for anything else recognized but not fitting either.
    """
    hits: list[tuple[int, str, str | None, bool]] = []
    notes_pages = 0
    for page in pages:
        text = str(page.get("page_text", ""))
        norm = _normalize_text(text)
        if "thuyet minh" in norm[:600] or "notes to the consolidated financial statements" in norm[:600] or "notes to financial statements" in norm[:600]:
            notes_pages += 1
        statement_type, title, form_code, is_continuation = recognize_statement_type(text)
        if statement_type is not None:
            hits.append((int(page["page_number"]), title, form_code, is_continuation))
    if not hits:
        return "NARRATIVE_ONLY_NO_EMBEDDED_STATEMENT"
    if notes_pages and notes_pages >= max(3, len(pages) * 0.4):
        return "NOTES_DOMINANT_WITH_FRONT_STATEMENT_PAGES"
    english_hits = sum(
        1 for _, title, form_code, _ in hits
        if title and title != "continuation_anchors_match" and not form_code and not any(marker in title for marker in _VN_TITLE_MARKERS)
    )
    if english_hits >= max(1, len(hits) // 2):
        return "BILINGUAL_ENGLISH_TITLED_STATEMENT_TABLE"
    return "OTHER_STRUCTURED_CORPORATE"


def _contiguous_blocks(page_numbers: Sequence[int]) -> list[list[int]]:
    blocks: list[list[int]] = []
    for page_no in sorted(page_numbers):
        if blocks and page_no == blocks[-1][-1] + 1:
            blocks[-1].append(page_no)
        else:
            blocks.append([page_no])
    return blocks


def select_consolidated_block(page_map: Mapping[int, str], statement_type: StatementType) -> tuple[list[int] | None, dict[str, Any]]:
    """Pick the one CONSOLIDATED block for a statement type, or block with an explicit reason.

    Never assumes consolidated scope from being the only block; never picks between
    multiple consolidated-marked blocks (e.g. a consolidated block plus a separate/
    parent-company block of the same statement type in the same filing).
    """
    recognized: dict[int, str] = {}
    for page_no in sorted(page_map):
        statement, title, _form_code, _is_continuation = recognize_statement_type(page_map[page_no])
        if statement == statement_type:
            recognized[page_no] = title
    if not recognized:
        return None, {"state": "STATEMENT_NOT_RECOGNIZED", "reason": f"NO_PAGE_RECOGNIZED_AS_{statement_type.value.upper()}"}
    blocks = _contiguous_blocks(list(recognized))
    consolidated_blocks = []
    for block in blocks:
        marked = False
        for page_no in block:
            if _is_front_matter_or_divider_page(page_map[page_no]):
                continue
            if _heading_marks_consolidated(page_map[page_no], statement_type):
                marked = True
                break
        if marked:
            consolidated_blocks.append(block)
    if len(consolidated_blocks) == 1:
        return consolidated_blocks[0], {"state": "SELECTED", "reason": "SINGLE_CONSOLIDATED_MARKED_BLOCK", "candidate_block_count": len(blocks)}
    if len(consolidated_blocks) > 1:
        # A table-of-contents entry, a narrative page discussing a policy, or a notes
        # paragraph can still carry an exact "consolidated <statement>" phrase near a
        # few incidental numbers without being genuine tabular evidence.  Require the
        # stronger, later-stage bar too: does this specific block ALSO independently
        # resolve real unit/currency AND period-column evidence (recognize_unit_and_
        # scale / recognize_period_column_layout, the same functions the real table
        # extraction itself depends on)?  A heading-only false positive reliably fails
        # this; only genuine statement tables carry both a unit declaration and an
        # unambiguous current/comparative column header.
        structurally_evidenced = [block for block in consolidated_blocks if _block_resolves_unit_and_period(page_map, block, statement_type)]
        if len(structurally_evidenced) == 1:
            return structurally_evidenced[0], {"state": "SELECTED", "reason": "SINGLE_BLOCK_WITH_UNIT_AND_PERIOD_EVIDENCE", "candidate_block_count": len(consolidated_blocks)}
        if not structurally_evidenced:
            return None, {"state": "STATEMENT_FAMILY_AMBIGUOUS", "reason": "MULTIPLE_CONSOLIDATED_MARKED_BLOCKS_NONE_WITH_UNIT_AND_PERIOD_EVIDENCE", "candidate_block_count": len(consolidated_blocks)}
        return None, {"state": "STATEMENT_FAMILY_AMBIGUOUS", "reason": "MULTIPLE_CONSOLIDATED_BLOCKS_WITH_UNIT_AND_PERIOD_EVIDENCE", "candidate_block_count": len(structurally_evidenced)}
    return None, {"state": "STATEMENT_SCOPE_UNPROVEN", "reason": "NO_EXPLICIT_CONSOLIDATED_MARKER_ON_ANY_BLOCK", "candidate_block_count": len(blocks)}


def _resolve_period_layout(page_text: str, statement_type: StatementType, target_period: str):
    """recognize_period_column_layout, tolerant of a bottom-of-page header row.

    recognize_period_column_layout only scans a page's first 30 lines for the
    current/comparative header.  That is correct for a row-major page (the header
    always leads the table), but the column-major layout family (see module
    docstring) draws the whole table as parallel label/code/value runs and only
    states "Code Note 2023 VND 2022 VND" as a short header AFTER all of them --
    genuinely past line 30 on a page with 90+ rows.  Retried against the page's own
    last 30 lines only when the normal top-of-page scan finds nothing; never invents
    an ordering the header text itself does not state.
    """
    try:
        return recognize_period_column_layout(page_text, statement_type, target_period)
    except ValueError:
        pass
    lines = page_text.splitlines()
    if len(lines) <= 30:
        return None
    try:
        return recognize_period_column_layout("\n".join(lines[-30:]), statement_type, target_period)
    except ValueError:
        return None


def _block_resolves_unit_and_period(page_map: Mapping[int, str], block: Sequence[int], statement_type: StatementType) -> bool:
    """Probe whether a candidate block independently carries real table evidence.

    Deliberately reuses the exact functions recognize_structural_statement_tables
    uses for the real table build, so this is never a looser or different bar than
    what final extraction itself requires.
    """
    unit = None
    for page_no in block:
        unit = recognize_unit_and_scale(page_map[page_no]) or _fallback_unit_and_scale(page_map[page_no])
        if unit is not None:
            break
    if unit is None:
        return False
    target_period = _infer_target_period({page_no: page_map[page_no] for page_no in block})
    if target_period is None:
        return False
    return any(_resolve_period_layout(page_map[page_no], statement_type, target_period) is not None for page_no in block)


def _infer_target_period(block_text_by_page: Mapping[int, str]) -> str | None:
    """Infer the filing's target fiscal year from the block's own header-region evidence.

    Deterministic and table-local: scans only the top of each page in the block for
    lines carrying an explicit period anchor (current/prior-year labels, "ended",
    "as at", a closing/opening-balance label, or a dd/mm/yyyy date) and collects the
    4-digit years on those lines.  Never guesses column order -- that remains
    recognize_period_column_layout's job once a target year is established.  Blocks
    (returns None) when zero or more than two distinct plausible years are found.
    """
    candidates: set[int] = set()
    for text in block_text_by_page.values():
        for line in text.splitlines()[:40]:
            norm = _normalize_text(line)
            if not any(anchor in norm for anchor in (
                "nam nay", "nam truoc", "cuoi nam", "dau nam", "current year", "prior year",
                "previous year", "ended", "as at", "closing balance", "opening balance", "31/12",
            )):
                continue
            for year in re.findall(r"20[0-3][0-9]", line):
                candidates.add(int(year))
    if not candidates or len(candidates) > 2:
        return None
    return str(max(candidates))


def _cell_state(token: str | None) -> dict[str, Any]:
    if token is None:
        return {"raw_text": "", "state": "BLANK", "parsed_value": None, "sign": None}
    token = token.strip()
    if token in _DASH_TOKENS:
        return {"raw_text": token, "state": "DASH", "parsed_value": None, "sign": None}
    if not token:
        return {"raw_text": "", "state": "BLANK", "parsed_value": None, "sign": None}
    try:
        value, sign = parse_accounting_integer(token)
    except ValueError:
        return {"raw_text": token, "state": "UNPARSEABLE", "parsed_value": None, "sign": None}
    return {"raw_text": token, "state": "NUMERIC", "parsed_value": value, "sign": sign}


def _extract_note_reference(line: str, label_end: int, value_start: int) -> str | None:
    between = line[label_end:value_start].strip()
    return between if between and _NOTE_TOKEN_RE.fullmatch(between) else None


def _dash_tokens_outside_parens(text: str) -> list[tuple[str, int, int]]:
    """Dash-shaped tokens that are not inside a (...) span.

    A genuine nil/not-applicable value cell is a standalone dash.  A formula
    annotation like "(10 = 01 - 02)" or "(30 = 20 + (21 - 22) + 24 - (25 + 26))" --
    common on the label-only run of a column-major layout (see module docstring) --
    also contains bare "-" characters as arithmetic minus signs; treating one of
    those as a nil cell would silently misreport a formula reference as this row's
    value.  Tracking paren depth is a cheap, reliable way to tell them apart: every
    observed formula annotation is itself fully parenthesized.
    """
    depth = 0
    result: list[tuple[str, int, int]] = []
    for match in re.finditer(r"[()]|(?<![\w.,])[-–—](?![\w.,\d])", text):
        token = match.group(0)
        if token == "(":
            depth += 1
        elif token == ")":
            depth = max(0, depth - 1)
        elif depth == 0:
            result.append((token, match.start(), match.end()))
    return result


def _row_major_match(block_text_by_page: Mapping[int, str], metric: str) -> dict[str, Any] | None:
    """Row-major: a stitched line window carries the anchor label and >=1 value token."""
    code = _METRIC_CODE[metric]
    anchors = _anchors_for(metric)
    for page_no in sorted(block_text_by_page):
        lines = block_text_by_page[page_no].splitlines()
        for start in range(len(lines)):
            window = [line for line in lines[start:start + 3] if line.strip()]
            if not window:
                continue
            joined = " ".join(part.strip() for part in window)
            norm = _normalize_text(joined)
            matched_anchor = next((anchor for anchor in anchors if _anchor_matches(norm, anchor)), None)
            if matched_anchor is None:
                continue
            # The anchor must open this window, not merely appear somewhere inside it.
            # Without this, a window starting one (unrelated) line early -- e.g.
            # "Current assets 37 ,501,520 ..." immediately followed by "Cash and cash
            # equivalents  2,225,944 ..." -- also satisfies the anchor check once its
            # 3-line join happens to include the real label line, and the FIRST
            # numeric token found would then be the wrong, preceding row's value, not
            # this row's.  Requiring the anchor within the first ~15 characters keeps
            # the window anchored to its own label while still tolerating a short
            # numbered/lettered prefix ("1. Gross revenue ...").
            if norm.find(matched_anchor) > 15:
                continue
            tokens_with_pos = [(match.group(0), match.start(), match.end()) for match in _NUM_TOKEN_RE.finditer(joined)]
            dash_positions = _dash_tokens_outside_parens(joined)
            cells = sorted(tokens_with_pos + dash_positions, key=lambda item: item[1])
            if not cells:
                continue
            has_code = bool(code) and bool(re.search(rf"\b{re.escape(code)}\b", joined))
            note = _extract_note_reference(joined, 0, cells[0][1]) if len(joined[:cells[0][1]].split()) <= 6 else None
            return {
                "page": page_no, "line_text": joined, "matched_anchor": matched_anchor,
                "current_raw": cells[0][0], "comparative_raw": cells[1][0] if len(cells) > 1 else None,
                "has_code": has_code, "note_reference": note, "layout": "row_major",
            }
    return None


def _column_runs(lines: Sequence[str]) -> list[tuple[str, int, int, list[str]]]:
    """Maximal parallel runs of pure line-code lines and pure value lines, in order."""
    runs: list[tuple[str, int, int, list[str]]] = []
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if _CODE_LINE_RE.fullmatch(stripped):
            start = index
            items: list[str] = []
            while index < len(lines) and _CODE_LINE_RE.fullmatch(lines[index].strip()):
                items.append(lines[index].strip())
                index += 1
            if len(items) >= 5:
                runs.append(("code", start, index, items))
            continue
        if _NUM_TOKEN_RE.fullmatch(stripped) or stripped in _DASH_TOKENS:
            start = index
            items = []
            while index < len(lines) and (_NUM_TOKEN_RE.fullmatch(lines[index].strip()) or lines[index].strip() in _DASH_TOKENS):
                items.append(lines[index].strip())
                index += 1
            if len(items) >= 5:
                runs.append(("value", start, index, items))
            continue
        index += 1
    return runs


def _column_major_match(block_text_by_page: Mapping[int, str], metric: str) -> dict[str, Any] | None:
    """Column-major: the text layer draws all labels, then all codes, then value runs.

    Trusted only when the code-run and both following value-runs have IDENTICAL
    length (proving positional alignment), and only when an anchor for this metric is
    independently found in the label region preceding the code-run -- position alone
    is never sufficient proof of which row a code belongs to.
    """
    code = _METRIC_CODE.get(metric)
    if not code:
        return None
    anchors = _anchors_for(metric)
    for page_no in sorted(block_text_by_page):
        lines = block_text_by_page[page_no].splitlines()
        runs = _column_runs(lines)
        code_runs = [run for run in runs if run[0] == "code"]
        value_runs = [run for run in runs if run[0] == "value"]
        for run in code_runs:
            _, run_start, run_end, items = run
            if code not in items:
                continue
            position = items.index(code)
            # A value run's start index equals the code run's (exclusive) end index
            # when the two are contiguous -- the normal, expected case (no line sits
            # between the last code and the first value).  ">=" is required, not ">":
            # the latter off-by-one silently excluded every immediately-contiguous
            # value run and could only ever match when something else separated them.
            following = [value_run for value_run in value_runs if value_run[1] >= run_end]
            if len(following) < 2:
                continue
            current_run, comparative_run = following[0], following[1]
            if len(current_run[3]) != len(items) or len(comparative_run[3]) != len(items):
                continue
            label_region_lines = lines[:run_start]
            label_region_norm = _normalize_text("\n".join(label_region_lines))
            matched_anchor = next((anchor for anchor in anchors if anchor in label_region_norm), None)
            if matched_anchor is None:
                continue
            label_line = next((line for line in label_region_lines if matched_anchor in _normalize_text(line)), None)
            if label_line is None:
                continue
            return {
                "page": page_no, "line_text": label_line.strip(), "matched_anchor": matched_anchor,
                "current_raw": current_run[3][position], "comparative_raw": comparative_run[3][position],
                "has_code": True, "note_reference": None, "layout": "column_major",
            }
    return None


def _vertical_tolerance(tokens: Sequence[Mapping[str, Any]]) -> float:
    """Derive a bounded same-baseline tolerance from this page's own token geometry."""
    levels = sorted({float(token["top"]) for token in tokens})
    jitter = [b - a for a, b in zip(levels, levels[1:]) if 0 < b - a <= 4.0]
    if jitter:
        jitter.sort()
        median = jitter[len(jitter) // 2]
        return round(min(3.0, max(0.5, median * 3.0 + 0.25)), 4)
    sizes = sorted(max(0.1, float(token.get("font_size", 1.0))) for token in tokens)
    median_size = sizes[len(sizes) // 2] if sizes else 1.0
    return round(min(3.0, max(0.5, median_size * 0.75)), 4)


def reconstruct_physical_lines(tokens: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Rebuild physical lines from native token geometry, never stream ordering.

    The result preserves raw callback order and x-sorted geometric order.  The
    tolerance is per-page, deterministic, bounded, and included in the contract so
    a later parser revision cannot silently change row grouping.
    """
    usable = [dict(token) for token in tokens if str(token.get("text", "")).strip()]
    tolerance = _vertical_tolerance(usable)
    lines: list[dict[str, Any]] = []
    for token in sorted(usable, key=lambda row: (-float(row["top"]), int(row.get("raw_token_order", 0)))):
        line = next((item for item in lines if abs(float(item["baseline"]) - float(token["top"])) <= tolerance), None)
        if line is None:
            line = {"line_id": len(lines), "baseline": float(token["top"]), "raw_tokens": []}
            lines.append(line)
        line["raw_tokens"].append(token)
    for line in lines:
        geometric = sorted(line["raw_tokens"], key=lambda row: (float(row["x0"]), int(row.get("raw_token_order", 0))))
        line["tokens"] = geometric
        line["text"] = " ".join(str(token["text"]) for token in geometric)
        line["bbox"] = {
            "x0": min(float(token["x0"]) for token in geometric), "x1": max(float(token["x1"]) for token in geometric),
            "top": min(float(token["top"]) for token in geometric), "bottom": max(float(token["bottom"]) for token in geometric),
        }
    lines.sort(key=lambda row: -float(row["baseline"]))
    for index, line in enumerate(lines):
        line["line_id"] = index
    return {"recognizer_version": GEOMETRY_RECOGNIZER_VERSION, "vertical_tolerance": tolerance, "lines": lines}


def _x_clusters(tokens: Sequence[Mapping[str, Any]], gap: float = 35.0) -> list[list[Mapping[str, Any]]]:
    clusters: list[list[Mapping[str, Any]]] = []
    for token in sorted(tokens, key=lambda row: float(row["x0"])):
        if not clusters or float(token["x0"]) - float(clusters[-1][-1]["x0"]) > gap:
            clusters.append([token])
        else:
            clusters[-1].append(token)
    return clusters


def _discover_column_bands_with_year(lines: Sequence[Mapping[str, Any]], target_period: str) -> dict[str, Any] | None:
    """Discover code/note/value x-bands with explicit two-period header evidence."""
    # Header labels can occupy two nearby physical baselines (year above VND).  This
    # is a semantic header group, not a relaxation of physical-line reconstruction:
    # each component line remains preserved and its total bounded vertical span is
    # recorded below.
    header = None
    all_header_tokens = [token for line in lines for token in line["tokens"]]
    page_form_code_header = bool(re.search(r"form\s*b\s*0[1-3]", _normalize_text(" ".join(str(token["text"]) for token in all_header_tokens))))
    heights = sorted(max(0.1, float(token["bottom"]) - float(token["top"])) for token in all_header_tokens)
    median_height = heights[len(heights) // 2] if heights else 1.0
    page_height = max((float(token["bottom"]) for token in all_header_tokens), default=0.0) - min((float(token["top"]) for token in all_header_tokens), default=0.0)
    # OCR may split a header across baselines farther apart than native text.  The
    # join envelope is therefore derived from the page's median glyph height and
    # capped as a fraction of the rendered page, never a ticker/page pixel magic
    # distance.
    header_span = min(page_height * 0.03, max(8.0, median_height * 3.0))
    for start in range(len(lines)):
        group = [lines[start]]
        for candidate in lines[start + 1:]:
            if abs(float(candidate["baseline"]) - float(group[0]["baseline"])) <= header_span:
                group.append(candidate)
            else:
                break
        text = " ".join(str(line["text"]) for line in group)
        normalized = _normalize_text(text)
        # Both native English reports (``Code Note``) and VAS statements rendered
        # through local OCR (``Mã Thuyết minh``) identify the code/note/value
        # table header explicitly.  This is a header vocabulary extension, not an
        # issuer/page exception; two independently visible year labels remain
        # mandatory below.
        has_code_header = _has_explicit_code_header(group)
        # A scanned Vietnamese prescribed form can retain the exact visible form
        # identifier while OCR damages the non-authoritative header word "Code".
        # Form B01/B02/B03 plus two spatially positioned years is independent
        # layout evidence; it does not reinterpret any row character or value.
        form_code_header = page_form_code_header or bool(re.search(r"form\s*b\s*0[1-3]", normalized))
        if (has_code_header or form_code_header) and target_period in text and len(set(re.findall(r"20[0-3][0-9]", text))) >= 2:
            header = {"lines": group, "text": text, "form_code_header": form_code_header}
            break
    if header is None:
        return None
    # Physical lines are stored in reading order for reconstruction, which can
    # reverse two nearby OCR header baselines.  Period columns are spatial, so
    # establish their order from the positioned year tokens rather than joined
    # text order.
    header_tokens = [token for line in header["lines"] for token in line["tokens"]]
    header_year_tokens = [
        token for token in header_tokens
        if re.fullmatch(r"20[0-3][0-9]", str(token["text"]).strip())
    ]
    ordered_years = list(dict.fromkeys(
        str(token["text"]).strip() for token in sorted(header_year_tokens, key=lambda token: float(token["x0"]))
    ))
    # Native PDF visitor callbacks may emit a complete header phrase in one text
    # object (for example ``Code Note 2024 2023``).  That is still explicit header
    # evidence, but it has no independent glyph boxes for its two years.  Preserve
    # the historical native-text behavior by using its literal header order only in
    # that case.  OCR TSV words always have their own boxes and may not use this
    # fallback: period-band authority for OCR remains spatially evidenced.
    year_geometry_proven = len(ordered_years) >= 2
    if not year_geometry_proven:
        has_ocr_tokens = any(str(token.get("provenance", "NATIVE_PDF_POSITIONED_TOKEN")) == "OCR_TSV_POSITIONED_TOKEN" for token in header_tokens)
        if has_ocr_tokens:
            return None
        ordered_years = list(dict.fromkeys(re.findall(r"20[0-3][0-9]", str(header["text"]))))
    if len(ordered_years) < 2:
        return None
    comparative = next((year for year in ordered_years if year != target_period), None)
    if comparative is None:
        return None
    all_tokens = [token for line in lines for token in line["tokens"]]
    # Period bands are established only from exact parseable numeric cells.  A
    # dash is a reported nil marker, never a number and never a band anchor; this
    # keeps blank/dash distinct from zero and prevents an OCR artefact beside a
    # value from widening the numeric cell band.
    amount_tokens = []
    for token in all_tokens:
        raw = str(token["text"]).strip()
        if "." not in raw and "," not in raw:
            continue
        try:
            parse_accounting_integer(raw)
        except ValueError:
            continue
        amount_tokens.append(token)
    # Right-aligned values with different digit widths can split one printed
    # column into two start-x clusters. Coalesce only clusters whose rendered
    # glyph extents overlap; adjacent columns remain spatially distinct.
    amount_clusters = []
    for cluster in _x_clusters(amount_tokens):
        if amount_clusters and min(float(token["x0"]) for token in cluster) <= max(
                float(token["x1"]) for token in amount_clusters[-1]):
            amount_clusters[-1].extend(cluster)
        else:
            amount_clusters.append(list(cluster))
    amount_clusters = [cluster for cluster in amount_clusters if len(cluster) >= 3]
    if len(amount_clusters) < 2:
        return None
    first_cluster, second_cluster = amount_clusters[-2:]
    if ordered_years[0] == target_period:
        current_cluster, comparative_cluster = first_cluster, second_cluster
    elif ordered_years[1] == target_period:
        comparative_cluster, current_cluster = first_cluster, second_cluster
    else:  # defensive: target period was required above, so do not infer a fallback.
        return None
    year_tokens = [token for token in header_tokens if str(token["text"]).strip() in {target_period, comparative}]
    current_year_tokens = [token for token in year_tokens if str(token["text"]).strip() == target_period]
    comparative_year_tokens = [token for token in year_tokens if str(token["text"]).strip() == comparative]
    if year_geometry_proven:
        if len(current_year_tokens) != 1 or len(comparative_year_tokens) != 1:
            return None
    left_edge = min(float(token["x0"]) for token in current_cluster)
    short_numeric = [token for token in all_tokens if _CODE_LINE_RE.fullmatch(str(token["text"]).strip()) and float(token["x0"]) < left_edge]
    short_clusters = [cluster for cluster in _x_clusters(short_numeric, gap=20.0) if len(cluster) >= 3]
    if not short_clusters:
        return None
    # Bind the code/note bands to the visible header labels where available.
    # Selecting the right-most short-number clusters is unsafe for OCR tables:
    # note references and incidental integers in a description can lie to the
    # right of the actual code column.
    code_header_tokens = [token for token in header_tokens if _normalize_text(str(token["text"])) in {"code", "ma"}]
    note_header_tokens = [token for token in header_tokens if _normalize_text(str(token["text"])) in {"note", "thuyet"}]

    def nearest_cluster(header_tokens: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]] | None:
        if not header_tokens:
            return None
        header_x = sum(float(token["x0"]) for token in header_tokens) / len(header_tokens)
        return min(
            short_clusters,
            key=lambda cluster: abs(
                (sum(float(token["x0"]) for token in cluster) / len(cluster)) - header_x
            ),
        )

    if not code_header_tokens and not note_header_tokens:
        # See the native fused-header compatibility note above.  The historical
        # native path had an explicit two-run code/note layout and no individual
        # header-word boxes; retain that behavior without applying it to OCR.
        has_ocr_tokens = any(str(token.get("provenance", "NATIVE_PDF_POSITIONED_TOKEN")) == "OCR_TSV_POSITIONED_TOKEN" for token in header_tokens)
        if has_ocr_tokens:
            if not header.get("form_code_header"):
                return None
            # The visible prescribed form establishes that the left-most compact
            # integer column is the statement line-code field.  Do not invent a
            # note band when its own header glyphs are unavailable.
            code_cluster, note_cluster = short_clusters[0], None
        else:
            code_cluster = short_clusters[-2] if len(short_clusters) >= 2 else short_clusters[-1]
            note_cluster = short_clusters[-1] if len(short_clusters) >= 2 else None
    else:
        code_cluster = nearest_cluster(code_header_tokens)
        if code_cluster is None:
            code_cluster = max(short_clusters, key=lambda cluster: (len(cluster), -float(cluster[0]["x0"])))
        note_cluster = nearest_cluster(note_header_tokens)
        if note_cluster is code_cluster:
            note_cluster = None
    def band(cluster: Sequence[Mapping[str, Any]]) -> dict[str, float]:
        # OCR amount starts can shift left from row to row while a year heading
        # is aligned over the right side of the values.  Preserve the entire
        # rendered value extent, not merely the range of token starts.
        return {
            "x0": round(min(float(token["x0"]) for token in cluster) - 2.0, 4),
            "x1": round(max(float(token["x1"]) for token in cluster) + 2.0, 4),
        }
    current_band, comparative_band = band(current_cluster), band(comparative_cluster)
    if year_geometry_proven and (not _in_band(current_year_tokens[0], current_band) or not _in_band(comparative_year_tokens[0], comparative_band)):
        return None
    return {
        "recognizer_version": GEOMETRY_RECOGNIZER_VERSION,
        "header_evidence": {"line_ids": [line["line_id"] for line in header["lines"]], "text": header["text"],
                            "bbox": {"x0": min(line["bbox"]["x0"] for line in header["lines"]), "x1": max(line["bbox"]["x1"] for line in header["lines"]),
                                     "top": min(line["bbox"]["top"] for line in header["lines"]), "bottom": max(line["bbox"]["bottom"] for line in header["lines"])},
                            **({"period_header_class": "EXPLICIT_YEAR",
                                "period_identities": {
                                    side: _period_header_span(selected, header_line_id=next(
                                        line["line_id"] for line in header["lines"] if selected[0] in line["tokens"]),
                                        header_class="EXPLICIT_YEAR")
                                    for side, selected in (("current", current_year_tokens),
                                                           ("comparative", comparative_year_tokens))}}
                               if year_geometry_proven else {})},
        "current_period_label": target_period, "comparative_period_label": comparative,
        "bands": {"line_code": band(code_cluster), "note_reference": band(note_cluster) if note_cluster is not None else None, "current_period_value": current_band, "comparative_period_value": comparative_band},
    }


_PERIOD_DATE_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


def _period_header_span(tokens: Sequence[Mapping[str, Any]], *, header_line_id: int,
                        header_class: str, parsed_date: date | None = None) -> dict[str, Any]:
    """Preserve actual positioned header tokens; the synthetic binding tokens stay internal."""
    return {
        "header_class": header_class,
        "raw_text": " ".join(str(token["text"]).strip() for token in tokens),
        "x0": min(float(token["x0"]) for token in tokens),
        "x1": max(float(token["x1"]) for token in tokens),
        "header_line_id": int(header_line_id),
        "source_token_orders": [int(token.get("raw_token_order", 0)) for token in tokens],
        "parsed_date": parsed_date.isoformat() if parsed_date is not None else None,
    }


def _parse_explicit_header_date(text: str) -> date | None:
    """Parse only explicit complete date forms; no OCR correction belongs here."""
    raw = str(text).strip()
    numeric = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](20[0-3]\d)", raw)
    if numeric:
        day, month, year = (int(item) for item in numeric.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None
    english = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]+)\s+(20[0-3]\d)", raw)
    if english:
        day, month_name, year = english.groups()
        month = _PERIOD_DATE_MONTHS.get(_normalize_text(month_name))
        if month is None:
            return None
        try:
            return date(int(year), month, int(day))
        except ValueError:
            return None
    return None


def _date_header_spans(header_lines: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[tuple[int, ...]] = set()
    for line in header_lines:
        tokens = list(line["tokens"])
        for start in range(len(tokens)):
            for end in range(start + 1, min(len(tokens), start + 3) + 1):
                span = tokens[start:end]
                parsed = _parse_explicit_header_date(" ".join(str(token["text"]).strip() for token in span))
                if parsed is None:
                    continue
                key = tuple(int(token.get("raw_token_order", 0)) for token in span)
                if key not in seen:
                    seen.add(key)
                    found.append(_period_header_span(span, header_line_id=int(line["line_id"]),
                                                    header_class="EXPLICIT_FULL_DATE", parsed_date=parsed))
    return found


def _semantic_header_spans(header_lines: Sequence[Mapping[str, Any]], *, phrases: Sequence[str],
                           header_class: str) -> list[dict[str, Any]]:
    """Match exact normalized header-token sequences, never page-wide prose."""
    phrase_tokens = sorted((tuple(_normalize_text(item).split()) for item in phrases), key=lambda item: (-len(item), item))
    matches: list[dict[str, Any]] = []
    source_lines: dict[tuple[int, ...], list[Mapping[str, Any]]] = {}
    token_lines = {}
    for line in header_lines:
        for token in line["tokens"]:
            hierarchy = token.get("tsv_hierarchy") or {}
            key = tuple(hierarchy.get(k) for k in ("page_num", "block_num", "par_num", "line_num"))
            if all(isinstance(value, int) and value > 0 for value in key):
                source_lines.setdefault(key, []).append(token)
                token_lines[int(token["raw_token_order"])] = int(line["line_id"])
    # A word's glyph baseline can split an otherwise literal OCR header phrase.
    # Reconstruct only source lines inside this already bounded header group.
    # Native PDF tokens retain their physical-line path; no text is repaired.
    logical_lines = []
    for tokens in source_lines.values():
        tokens = sorted(tokens, key=lambda token: int(token["raw_token_order"]))
        if len({int(token["raw_token_order"]) for token in tokens}) != len(tokens):
            continue
        logical_lines.append({"tokens": tokens, "line_id": token_lines[int(tokens[0]["raw_token_order"])]})
    for line in [*header_lines, *logical_lines]:
        tokens = list(line["tokens"])
        words = [_normalize_text(str(token["text"])) for token in tokens]
        for token, word in zip(tokens, words):
            if any(len(phrase) > 1 and word == " ".join(phrase) for phrase in phrase_tokens):
                matches.append(_period_header_span([token], header_line_id=token_lines.get(int(token.get("raw_token_order", 0)), int(line["line_id"])), header_class=header_class))
        for start in range(len(tokens)):
            for phrase in phrase_tokens:
                end = start + len(phrase)
                if tuple(words[start:end]) == phrase:
                    matches.append(_period_header_span(tokens[start:end], header_line_id=token_lines.get(int(tokens[start].get("raw_token_order", 0)), int(line["line_id"])), header_class=header_class))
                    break
    unique = {(item["header_line_id"], item["x0"], item["x1"], item["raw_text"]): item for item in matches}
    spans = [unique[key] for key in sorted(unique)]
    # "Số cuối năm" and its "cuối năm" alias refer to the same positioned
    # source phrase. Preserve the longest literal span, while distinct phrases
    # remain competing evidence. Never merge neighbouring or repeated headings.
    return [span for span in spans if not any(
        span["header_class"] == other["header_class"]
        and set(span["source_token_orders"]) < set(other["source_token_orders"])
        for other in spans)]



def _has_explicit_code_header(lines: Sequence[Mapping[str, Any]]) -> bool:
    text = _normalize_text(" ".join(str(line["text"]) for line in lines))
    if "code" in text or ("ma" in text and "thuyet" in text):
        return True
    # Prescribed cash-flow forms may omit a note column. The literal positioned
    # code label is sufficient; bare "Mã" in page prose is not.
    return len(_semantic_header_spans(lines, phrases=("ma so",), header_class="LINE_CODE")) == 1


def _interim_period_end(target_period: str) -> date | None:
    match = re.fullmatch(r"(20[0-3][0-9])-(H1|Q[1-4])", target_period)
    if match is None:
        return None
    month = {"H1": 6, "Q1": 3, "Q2": 6, "Q3": 9, "Q4": 12}[match.group(2)]
    return date(int(match.group(1)), month, 31 if month in {3, 12} else 30)


def _semantic_period_header_candidates(lines: Sequence[Mapping[str, Any]], *, target_period: str,
                                       statement_family: str | None) -> list[dict[str, Any]]:
    """Find one table-local non-year period pair before feeding the existing band engine."""
    target_match = re.match(r"^(20[0-3][0-9])(?:-(?:H1|Q[1-4]))?$", str(target_period))
    if target_match is None:
        return []
    target_year = int(target_match.group(1))
    all_tokens = [token for line in lines for token in line["tokens"]]
    page_form_code_header = bool(re.search(r"form\s*b\s*0[1-3]", _normalize_text(" ".join(str(token["text"]) for token in all_tokens))))
    heights = sorted(max(0.1, float(token["bottom"]) - float(token["top"])) for token in all_tokens)
    median_height = heights[len(heights) // 2] if heights else 1.0
    page_height = max((float(token["bottom"]) for token in all_tokens), default=0.0) - min((float(token["top"]) for token in all_tokens), default=0.0)
    header_span = min(page_height * 0.03, max(8.0, median_height * 3.0))
    family = str(statement_family or "").strip().lower()
    candidates: list[dict[str, Any]] = []
    for start in range(len(lines)):
        group = [lines[start]]
        for line in lines[start + 1:]:
            if abs(float(line["baseline"]) - float(group[0]["baseline"])) <= header_span:
                group.append(line)
            else:
                break
        text = " ".join(str(line["text"]) for line in group)
        normalized = _normalize_text(text)
        has_code_header = _has_explicit_code_header(group)
        form_code_header = page_form_code_header or bool(re.search(r"form\s*b\s*0[1-3]", normalized))
        if not (has_code_header or form_code_header):
            continue
        dates = _date_header_spans(group)
        current_dates = [item for item in dates if item["parsed_date"] and int(item["parsed_date"][:4]) == target_year]
        comparative_dates = [item for item in dates if item not in current_dates]
        if len(dates) == 2 and len(current_dates) == 1 and len(comparative_dates) == 1:
            comparative_year = int(comparative_dates[0]["parsed_date"][:4])
            if family == "balance_sheet" or comparative_year < target_year:
                candidates.append({"header_class": "EXPLICIT_FULL_DATE", "header_lines": group,
                                   "current": current_dates[0], "comparative": comparative_dates[0]})
        # An interim balance sheet may compare against the opening date of the same
        # year (``30/6/2026`` and ``1/1/2026``).  The year alone cannot pick the
        # current column there, so only the literal date equal to the interim
        # period end may; the other literal date must be strictly earlier.
        interim_end = _interim_period_end(str(target_period))
        if family == "balance_sheet" and interim_end is not None and len(dates) == 2 and len(current_dates) == 2:
            exact = [item for item in dates if item["parsed_date"] == interim_end.isoformat()]
            earlier = [item for item in dates if item["parsed_date"] < interim_end.isoformat()]
            if len(exact) == 1 and len(earlier) == 1:
                candidates.append({"header_class": "EXPLICIT_FULL_DATE", "header_lines": group,
                                   "current": exact[0], "comparative": earlier[0]})
        if family == "balance_sheet":
            closing = _semantic_header_spans(group, phrases=("closing balance", "so cuoi nam", "cuoi nam", "so cuoi ky", "cuoi ky"), header_class="CLOSING_BALANCE")
            opening = _semantic_header_spans(group, phrases=("opening balance", "so dau nam", "dau nam", "so dau ky", "dau ky"), header_class="OPENING_BALANCE")
            if len(closing) == 1 and len(opening) == 1:
                candidates.append({"header_class": "CLOSING_OPENING_BALANCE", "header_lines": group,
                                   "current": closing[0], "comparative": opening[0]})
        if family in {"balance_sheet", "income_statement", "cash_flow"}:
            current = _semantic_header_spans(group, phrases=("current year", "this year", "nam nay", "ky nay", "current"), header_class="CURRENT_PERIOD")
            prior = _semantic_header_spans(group, phrases=("previous year", "prior year", "last year", "nam truoc", "ky truoc", "prior"), header_class="COMPARATIVE_PERIOD")
            if len(current) == 1 and len(prior) == 1:
                candidates.append({"header_class": "CURRENT_PRIOR", "header_lines": group,
                                   "current": current[0], "comparative": prior[0]})
    unique = {
        # A multiline OCR header can be reached from more than one physical-line
        # start.  Those are the same candidate when their exact spans coincide;
        # different spans remain competing candidates and therefore fail closed.
        json.dumps({"header_class": item["header_class"], "current": item["current"],
                    "comparative": item["comparative"]}, sort_keys=True): item
        for item in candidates
    }
    return [unique[key] for key in sorted(unique)]


def _contains_nonyear_period_header_evidence(lines: Sequence[Mapping[str, Any]]) -> bool:
    """Prevent a malformed or competing explicit date from falling through to year text."""
    all_tokens = [token for line in lines for token in line["tokens"]]
    heights = sorted(max(0.1, float(token["bottom"]) - float(token["top"])) for token in all_tokens)
    median_height = heights[len(heights) // 2] if heights else 1.0
    page_height = max((float(token["bottom"]) for token in all_tokens), default=0.0) - min((float(token["top"]) for token in all_tokens), default=0.0)
    header_span = min(page_height * 0.03, max(8.0, median_height * 3.0))
    for start in range(len(lines)):
        group = [lines[start]]
        for line in lines[start + 1:]:
            if abs(float(line["baseline"]) - float(group[0]["baseline"])) <= header_span:
                group.append(line)
            else:
                break
        text = _normalize_text(" ".join(str(line["text"]) for line in group))
        has_code_header = _has_explicit_code_header(group)
        if not has_code_header:
            continue
        if re.search(r"\b\d{1,2}[./-]\d{1,2}[./-]20[0-3]\d\b", text) or re.search(
            r"\b\d{1,2}\s+(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+20[0-3]\d\b", text
        ):
            return True
    return False


def _with_period_binding_tokens(lines: Sequence[Mapping[str, Any]], *, candidate: Mapping[str, Any],
                                target_period: str) -> list[dict[str, Any]]:
    """Inject ephemeral, positioned binding markers for the existing year-band engine."""
    target_match = re.match(r"^(20[0-3][0-9])(?:-(?:H1|Q[1-4]))?$", str(target_period))
    if target_match is None:
        return []
    current_marker = target_match.group(1)
    comparative_marker = str(int(current_marker) - 1)
    source_orders = set(candidate["current"]["source_token_orders"] + candidate["comparative"]["source_token_orders"])
    markers_by_line: dict[int, list[tuple[str, Mapping[str, Any]]]] = {}
    markers_by_line.setdefault(int(candidate["current"]["header_line_id"]), []).append((current_marker, candidate["current"]))
    markers_by_line.setdefault(int(candidate["comparative"]["header_line_id"]), []).append((comparative_marker, candidate["comparative"]))
    result: list[dict[str, Any]] = []
    for line in lines:
        copied = {**line, "tokens": []}
        for token in line["tokens"]:
            token_copy = dict(token)
            # A date phrase may include a standalone year token.  It is source
            # evidence retained above, but must not become a duplicate synthetic
            # year marker in the internal compatibility route.
            if int(token.get("raw_token_order", 0)) in source_orders and re.fullmatch(r"20[0-3][0-9]", str(token_copy["text"]).strip()):
                token_copy["text"] = "period_source_year"
            copied["tokens"].append(token_copy)
        if int(line["line_id"]) in markers_by_line:
            for offset, (marker, span) in enumerate(markers_by_line[int(line["line_id"])]):
                template = next((item for item in line["tokens"] if int(item.get("raw_token_order", 0)) in span["source_token_orders"]), line["tokens"][0])
                # A date span's left edge is its conventional column alignment;
                # semantic labels may be wider and therefore bind by their center.
                anchor = float(span["x0"]) if span["header_class"] == "EXPLICIT_FULL_DATE" else (float(span["x0"]) + float(span["x1"])) / 2.0
                copied["tokens"].append({**dict(template), "text": marker, "x0": anchor, "x1": anchor + 1.0,
                                         "raw_token_order": 9_000_000 + int(line["line_id"]) * 10 + offset})
        copied["text"] = " ".join(str(token["text"]) for token in copied["tokens"])
        result.append(copied)
    return result


def discover_column_bands(lines: Sequence[Mapping[str, Any]], target_period: str, *,
                          statement_family: str | None = None) -> dict[str, Any] | None:
    """Resolve one table-local period header pair and bind it through the established geometry engine."""
    semantic_candidates = _semantic_period_header_candidates(lines, target_period=target_period, statement_family=statement_family)
    if len(semantic_candidates) > 1:
        return None
    if len(semantic_candidates) == 1:
        candidate = semantic_candidates[0]
        target_match = re.match(r"^(20[0-3][0-9])(?:-(?:H1|Q[1-4]))?$", str(target_period))
        if target_match is None:
            return None
        resolved = _discover_column_bands_with_year(
            _with_period_binding_tokens(lines, candidate=candidate, target_period=target_period), target_match.group(1),
        )
        if resolved is None:
            return None
        resolved["current_period_label"] = candidate["current"]["raw_text"]
        resolved["comparative_period_label"] = candidate["comparative"]["raw_text"]
        resolved["header_evidence"] = {
            **resolved["header_evidence"], "period_header_class": candidate["header_class"],
            "period_identities": {"current": candidate["current"], "comparative": candidate["comparative"]},
        }
        return resolved
    if _contains_nonyear_period_header_evidence(lines):
        return None
    return _discover_column_bands_with_year(lines, target_period)


def _in_band(token: Mapping[str, Any], band: Mapping[str, float] | None) -> bool:
    if band is None:
        return False
    return float(band["x0"]) <= float(token["x0"]) <= float(band["x1"])


def match_geometry_table_row(
    page: Mapping[str, Any],
    *,
    line_code: str,
    target_period: str,
    label_anchors: Sequence[str] = (),
    require_label_anchor: bool = False,
    bind_wrapped_label: bool = False,
) -> dict[str, Any] | None:
    """Return one exact code-addressed OCR/native table row from positioned tokens.

    This is intentionally a geometry and published-statement-taxonomy matcher.  It
    does not use fuzzy text to identify a canonical financial metric: callers give
    the applicable standardized line code and statement family.  Labels are retained
    as evidence and may be required by native-text callers, while scan OCR can remain
    safely code-addressed when diacritics are not recovered faithfully.
    """
    tokens = page.get("positioned_tokens") or []
    if not tokens:
        return None
    # This public helper is the TSV-OCR adapter boundary.  Native PDFs use the
    # established ``_geometry_column_major_match`` path above; accepting a mixed
    # token source here would make its evidence provenance ambiguous.
    if {str(token.get("provenance", "")) for token in tokens} != {"OCR_TSV_POSITIONED_TOKEN"}:
        return None
    reconstruction = reconstruct_physical_lines(tokens)
    lines = reconstruction["lines"]
    discovered = discover_column_bands(lines, target_period, statement_family=page.get("statement_family"))
    if discovered is None:
        return None
    bands = discovered["bands"]
    if max(bands["current_period_value"]["x0"], bands["comparative_period_value"]["x0"]) <= min(bands["current_period_value"]["x1"], bands["comparative_period_value"]["x1"]):
        return None

    code_lines = []
    for line in lines:
        codes = [token for token in line["tokens"] if _in_band(token, bands["line_code"]) and _CODE_LINE_RE.fullmatch(str(token["text"]).strip())]
        if codes:
            code_lines.append((float(line["baseline"]), line, codes))
    target = [(baseline, line, codes) for baseline, line, codes in code_lines if any(str(token["text"]).strip() == str(line_code) for token in codes)]
    if len(target) != 1:
        return None
    baseline, line, _ = target[0]
    # Delimit with every visible short code-column row, not solely codes whose
    # glyphs survived OCR as digits.  A malformed neighbouring code (for example
    # ``02`` read as ``0²``) must still keep its value cells out of line 10.
    delimiter_baselines = {
        float(candidate["baseline"])
        for candidate in lines
        if float(candidate["baseline"]) != baseline
        and any(_in_band(token, bands["line_code"]) for token in candidate["tokens"])
    }
    other_baselines = sorted(delimiter_baselines)
    below = max((value for value in other_baselines if value < baseline), default=None)
    above = min((value for value in other_baselines if value > baseline), default=None)
    # Code rows delimit a table record, so a wrapped label/value may occupy a
    # different physical baseline without becoming a neighbouring record.
    lower_bound = (baseline + below) / 2.0 if below is not None else float("-inf")
    upper_bound = (baseline + above) / 2.0 if above is not None else float("inf")
    row_lines = [item for item in lines if lower_bound < float(item["baseline"]) <= upper_bound]
    row_tokens = [token for row in row_lines for token in row["tokens"]]
    # A rendered scan may have its code column to the left of the label column
    # (unlike the already-supported native column-major family).  The label band
    # is therefore the bounded space between the code and note/value bands, not
    # a stream-order or fixed-side assumption.
    label_right = float((bands["note_reference"] or bands["current_period_value"])["x0"])
    candidate_label_bands = (
        {"x0": 0.0, "x1": float(bands["line_code"]["x0"])},
        {"x0": float(bands["line_code"]["x1"]), "x1": label_right},
    )
    candidates = []
    # VAS notes are printed ``V.1`` / ``V.19(a)``, which the integer note-band
    # detector cannot cluster.  Without a note band, only such exact literal
    # tokens between the code and value columns are a note cell, not a label;
    # any other or damaged text there stays a competing label (fail closed).
    vas_notes = [] if bands["note_reference"] is not None else [
        token for token in row_tokens
        if candidate_label_bands[1]["x0"] < float(token["x0"]) and float(token["x1"]) < candidate_label_bands[1]["x1"]
        and _VAS_NOTE_REFERENCE_RE.fullmatch(str(token["text"]).strip())]
    for candidate_band in candidate_label_bands:
        candidate_tokens = [token for token in row_tokens
                            if candidate_band["x0"] < float(token["x0"])
                            and float(token["x1"]) < candidate_band["x1"]
                            and token not in vas_notes]
        if any(any(ch.isalpha() for ch in str(token["text"])) for token in candidate_tokens):
            candidates.append((candidate_band, candidate_tokens))
    # The midpoint envelope can contain an off-row margin annotation on the
    # opposite side of the code. Resolve sidedness only when exactly one side
    # has an alphabetic token vertically overlapping the actual code token.
    # This is geometric evidence, never a choice by financial meaning. Keep all
    # wrapped fragments on that side; competing labels on the code row still block.
    if len(candidates) > 1:
        code_tokens = [token for token in line["tokens"]
                       if _in_band(token, bands["line_code"])
                       and str(token["text"]).strip() == str(line_code)]
        if len(code_tokens) != 1:
            return None
        code_token = code_tokens[0]
        def on_code_row(token):
            overlap = min(float(token["bottom"]), float(code_token["bottom"])) - max(float(token["top"]), float(code_token["top"]))
            # Both boxes must share at least half their height: a tall gutter
            # glyph spanning several rows cannot establish a competing label.
            height = max(float(token["bottom"]) - float(token["top"]), float(code_token["bottom"]) - float(code_token["top"]))
            return height > 0 and overlap / height >= 0.5
        candidates = [(band, selected) for band, selected in candidates
                      if any(any(ch.isalpha() for ch in str(token["text"])) and on_code_row(token)
                             for token in selected)]
        if len(candidates) != 1:
            return None
    label_band, label_tokens = candidates[0] if candidates else (candidate_label_bands[1], [])
    label_binding = {"contract": "physical_midpoint_label/v1"}
    # TSV hierarchy binds a wrapped label to its own code line through the next
    # visible code-column line. Only labels use this window; amount cells retain
    # the independent physical midpoint bounds above, including damaged codes.
    target_codes = [t for t in line["tokens"] if _in_band(t, bands["line_code"])
                    and str(t["text"]).strip() == str(line_code)]
    if bind_wrapped_label and len(target_codes) == 1:
        hierarchy = target_codes[0].get("tsv_hierarchy") or {}
        prefix = tuple(hierarchy.get(k) for k in ("page_num", "block_num", "par_num"))
        start_line = hierarchy.get("line_num")
        if all(v is not None for v in prefix) and isinstance(start_line, int):
            same_block = [t for t in tokens if tuple((t.get("tsv_hierarchy") or {}).get(k)
                          for k in ("page_num", "block_num", "par_num")) == prefix]
            ends = [(t.get("tsv_hierarchy") or {}).get("line_num") for t in same_block
                    if _in_band(t, bands["line_code"])
                    and isinstance((t.get("tsv_hierarchy") or {}).get("line_num"), int)
                    and t["tsv_hierarchy"]["line_num"] > start_line]
            if ends:
                end_line = min(ends)
                window = [t for t in same_block if isinstance(t["tsv_hierarchy"].get("line_num"), int)
                          and start_line <= t["tsv_hierarchy"]["line_num"] < end_line]
                wrapped_candidates = []
                for band in candidate_label_bands:
                    selected = [t for t in window if band["x0"] < float(t["x0"])
                                and float(t["x1"]) < band["x1"]]
                    if any(any(c.isalpha() for c in str(t["text"])) for t in selected):
                        wrapped_candidates.append((band, selected))
                if len(wrapped_candidates) != 1:
                    return None
                label_band, label_tokens = wrapped_candidates[0]
                label_binding = {"contract": "tsv_code_line_label/v1", "hierarchy_prefix": list(prefix),
                                 "start_line_inclusive": start_line, "end_line_exclusive": end_line}
    # TSV word order preserves wrapped lines and words on a shared OCR line.
    # Glyph tops vary with accents; sorting individual tops scrambles that text.
    label_tokens.sort(key=lambda token: int(token["raw_token_order"]))
    raw_fragments = [str(token["text"]) for token in label_tokens]
    reconstructed_label = " ".join(raw_fragments)
    normalized_label = _normalize_text(reconstructed_label)
    anchor = next((item for item in label_anchors if _anchor_matches(normalized_label, item)), None)
    if require_label_anchor and anchor is None:
        return None
    current = [token for token in row_tokens if _in_band(token, bands["current_period_value"])]
    comparative = [token for token in row_tokens if _in_band(token, bands["comparative_period_value"])]
    if any(token in comparative for token in current) or len(current) != 1 or len(comparative) != 1:
        return None
    note = next((str(token["text"]).strip() for token in row_tokens if _in_band(token, bands["note_reference"]) and _NOTE_TOKEN_RE.fullmatch(str(token["text"]).strip())), None)
    if note is None and len(vas_notes) == 1:
        note = str(vas_notes[0]["text"]).strip()
    row_bbox = {
        "x0": min(float(token["x0"]) for token in row_tokens), "x1": max(float(token["x1"]) for token in row_tokens),
        "top": min(float(token["top"]) for token in row_tokens), "bottom": max(float(token["bottom"]) for token in row_tokens),
    }
    return {
        "page": int(page["page_number"]), "line_text": reconstructed_label, "matched_anchor": anchor,
        "current_raw": str(current[0]["text"]), "comparative_raw": str(comparative[0]["text"]),
        "has_code": True, "note_reference": note, "layout": "column_major_geometry",
        "row_object": {"document_sha": page.get("document_sha256"), "page": int(page["page_number"]), "table_id": None,
            "statement_family": page.get("statement_family"), "row_bbox": row_bbox, "raw_label_fragments": raw_fragments,
            "reconstructed_label": reconstructed_label, "line_code": str(line_code), "note_reference": note,
            "label_binding": label_binding, "label_source_token_orders": [int(t["raw_token_order"]) for t in label_tokens],
            "current_period_label": discovered["current_period_label"], "current_raw_value": str(current[0]["text"]),
            "current_value_bbox": {k: current[0][k] for k in ("x0", "x1", "top", "bottom")},
            "comparative_period_label": discovered["comparative_period_label"], "comparative_raw_value": str(comparative[0]["text"]),
            "comparative_value_bbox": {k: comparative[0][k] for k in ("x0", "x1", "top", "bottom")},
            "recognizer_version": GEOMETRY_RECOGNIZER_VERSION, "physical_line_reconstruction": {"vertical_tolerance": reconstruction["vertical_tolerance"], "line_id": line["line_id"], "row_baseline_bounds": [lower_bound, upper_bound]},
            "column_bands": {**discovered, "bands": {**discovered["bands"], "label": label_band}},
        },
    }


def match_geometry_ambiguous_line_code_cell(
    page: Mapping[str, Any],
    *,
    target_period: str,
    required_label_terms: Sequence[str],
) -> dict[str, Any] | None:
    """Locate one malformed OCR line-code cell without interpreting its characters.

    This is deliberately a crop-locator, not a correction routine.  The caller may
    use its returned row geometry to re-read *only* a line-code cell, but still has
    to independently prove the requested code from that secondary raw OCR output.
    """
    tokens = page.get("positioned_tokens") or []
    if not tokens or {str(token.get("provenance", "")) for token in tokens} != {"OCR_TSV_POSITIONED_TOKEN"}:
        return None
    reconstruction = reconstruct_physical_lines(tokens)
    lines = reconstruction["lines"]
    discovered = discover_column_bands(lines, target_period, statement_family=page.get("statement_family"))
    if discovered is None:
        return None
    bands = discovered["bands"]
    if max(bands["current_period_value"]["x0"], bands["comparative_period_value"]["x0"]) <= min(bands["current_period_value"]["x1"], bands["comparative_period_value"]["x1"]):
        return None
    normalized_terms = tuple(_normalize_text(term) for term in required_label_terms if _normalize_text(term))
    if not normalized_terms:
        return None
    delimiter_baselines = sorted({
        float(line["baseline"])
        for line in lines
        if any(_in_band(token, bands["line_code"]) for token in line["tokens"])
    })
    candidates = []
    for line in lines:
        code_tokens = [token for token in line["tokens"] if _in_band(token, bands["line_code"])]
        # An exact token remains on the primary path.  This helper is specifically
        # for an OCR-malformed code cell and refuses multiple competing candidates.
        if len(code_tokens) != 1 or _CODE_LINE_RE.fullmatch(str(code_tokens[0]["text"]).strip()):
            continue
        baseline = float(line["baseline"])
        below = max((value for value in delimiter_baselines if value < baseline), default=None)
        above = min((value for value in delimiter_baselines if value > baseline), default=None)
        lower_bound = (baseline + below) / 2.0 if below is not None else float("-inf")
        upper_bound = (baseline + above) / 2.0 if above is not None else float("inf")
        row_lines = [item for item in lines if lower_bound < float(item["baseline"]) <= upper_bound]
        row_tokens = [token for row in row_lines for token in row["tokens"]]
        label_right = float((bands["note_reference"] or bands["current_period_value"])["x0"])
        label_band = {"x0": float(bands["line_code"]["x1"]), "x1": label_right}
        label_tokens = [token for token in row_tokens if label_band["x0"] < float(token["x0"]) < label_band["x1"]]
        label_tokens.sort(key=lambda token: (float(token["top"]), float(token["x0"]), int(token.get("raw_token_order", 0))))
        raw_fragments = [str(token["text"]) for token in label_tokens]
        reconstructed_label = " ".join(raw_fragments)
        normalized_label = _normalize_text(reconstructed_label)
        if not all(term in normalized_label for term in normalized_terms):
            continue
        current = [token for token in row_tokens if _in_band(token, bands["current_period_value"])]
        comparative = [token for token in row_tokens if _in_band(token, bands["comparative_period_value"])]
        if any(token in comparative for token in current) or len(current) != 1 or len(comparative) != 1:
            continue
        note = next((str(token["text"]).strip() for token in row_tokens if _in_band(token, bands["note_reference"]) and _NOTE_TOKEN_RE.fullmatch(str(token["text"]).strip())), None)
        row_bbox = {
            "x0": min(float(token["x0"]) for token in row_tokens), "x1": max(float(token["x1"]) for token in row_tokens),
            "top": min(float(token["top"]) for token in row_tokens), "bottom": max(float(token["bottom"]) for token in row_tokens),
        }
        candidates.append({
            "page": int(page["page_number"]), "line_text": reconstructed_label,
            "observed_line_code_raw": str(code_tokens[0]["text"]),
            "code_cell_bbox": {key: code_tokens[0][key] for key in ("x0", "x1", "top", "bottom")},
            "code_row_bbox": dict(line["bbox"]),
            "current_raw": str(current[0]["text"]), "comparative_raw": str(comparative[0]["text"]),
            "row_object": {"document_sha": page.get("document_sha256"), "page": int(page["page_number"]), "table_id": None,
                "statement_family": page.get("statement_family"), "row_bbox": row_bbox, "raw_label_fragments": raw_fragments,
                "reconstructed_label": reconstructed_label, "observed_line_code_raw": str(code_tokens[0]["text"]), "note_reference": note,
                "current_period_label": discovered["current_period_label"], "current_raw_value": str(current[0]["text"]),
                "current_value_bbox": {key: current[0][key] for key in ("x0", "x1", "top", "bottom")},
                "comparative_period_label": discovered["comparative_period_label"], "comparative_raw_value": str(comparative[0]["text"]),
                "comparative_value_bbox": {key: comparative[0][key] for key in ("x0", "x1", "top", "bottom")},
                "recognizer_version": GEOMETRY_RECOGNIZER_VERSION,
                "physical_line_reconstruction": {"vertical_tolerance": reconstruction["vertical_tolerance"], "line_id": line["line_id"], "row_baseline_bounds": [lower_bound, upper_bound]},
                "column_bands": {**discovered, "bands": {**discovered["bands"], "label": label_band}},
            },
        })
    return candidates[0] if len(candidates) == 1 else None


def _geometry_column_major_match(page: Mapping[str, Any], metric: str, target_period: str) -> dict[str, Any] | None:
    tokens = page.get("positioned_tokens") or []
    if not tokens:
        return None
    reconstruction = reconstruct_physical_lines(tokens)
    lines = reconstruction["lines"]
    discovered = discover_column_bands(lines, target_period, statement_family=_METRIC_STATEMENT[metric].value)
    if discovered is None:
        return None
    bands = discovered["bands"]
    if max(bands["current_period_value"]["x0"], bands["comparative_period_value"]["x0"]) <= min(bands["current_period_value"]["x1"], bands["comparative_period_value"]["x1"]):
        return None
    code = _METRIC_CODE.get(metric)
    if not code:
        return None
    # A wrapped label may precede its code/value line by one physical baseline.  The
    # permitted gap is derived from this page's closest distinct baselines, not text
    # similarity or a fixed line count.
    baselines = [float(line["baseline"]) for line in lines]
    steps = [abs(a - b) for a, b in zip(baselines, baselines[1:]) if abs(a - b) >= 6.0]
    continuation_gap = min(steps) * 1.5 if steps else 0.0
    anchors = _anchors_for(metric)
    for index, line in enumerate(lines):
        code_tokens = [token for token in line["tokens"] if _in_band(token, bands["line_code"])]
        if not any(str(token["text"]).strip() == code for token in code_tokens):
            continue
        fragments = [token for token in line["tokens"] if float(token["x0"]) < bands["line_code"]["x0"]]
        if index and continuation_gap:
            prior = lines[index - 1]
            prior_fragments = [token for token in prior["tokens"] if float(token["x0"]) < bands["line_code"]["x0"]]
            prior_has_code_or_value = any(
                _in_band(token, bands["line_code"]) or _in_band(token, bands["current_period_value"]) or _in_band(token, bands["comparative_period_value"])
                for token in prior["tokens"]
            )
            if prior_fragments and not prior_has_code_or_value and abs(float(prior["baseline"]) - float(line["baseline"])) <= continuation_gap:
                fragments = prior_fragments + fragments
        raw_fragments = [str(token["text"]) for token in fragments]
        reconstructed_label = " ".join(raw_fragments)
        norm_label = _normalize_text(reconstructed_label)
        anchor = next((item for item in anchors if _anchor_matches(norm_label, item)), None)
        if anchor is None:
            continue
        current = [token for token in line["tokens"] if _in_band(token, bands["current_period_value"])]
        comparative = [token for token in line["tokens"] if _in_band(token, bands["comparative_period_value"])]
        if any(token in comparative for token in current):
            return None
        if len(current) != 1 or len(comparative) != 1:
            return None
        note = next((str(token["text"]).strip() for token in line["tokens"] if _in_band(token, bands["note_reference"]) and _NOTE_TOKEN_RE.fullmatch(str(token["text"]).strip())), None)
        citation_label = next((fragment for fragment in raw_fragments if anchor in _normalize_text(fragment)), max(raw_fragments, key=len, default=""))
        if not citation_label:
            return None
        return {
            "page": int(page["page_number"]), "line_text": citation_label, "matched_anchor": anchor,
            "current_raw": str(current[0]["text"]), "comparative_raw": str(comparative[0]["text"]),
            "has_code": True, "note_reference": note, "layout": "column_major_geometry",
            "row_object": {"document_sha": page.get("document_sha256"), "page": int(page["page_number"]), "table_id": None,
                "statement_family": None, "row_bbox": line["bbox"], "raw_label_fragments": raw_fragments,
                "reconstructed_label": reconstructed_label, "line_code": code, "note_reference": note,
                "current_period_label": discovered["current_period_label"], "current_raw_value": str(current[0]["text"]),
                "current_value_bbox": {k: current[0][k] for k in ("x0", "x1", "top", "bottom")},
                "comparative_period_label": discovered["comparative_period_label"], "comparative_raw_value": str(comparative[0]["text"]),
                "comparative_value_bbox": {k: comparative[0][k] for k in ("x0", "x1", "top", "bottom")},
                "recognizer_version": GEOMETRY_RECOGNIZER_VERSION, "physical_line_reconstruction": {"vertical_tolerance": reconstruction["vertical_tolerance"], "line_id": line["line_id"]},
                "column_bands": discovered},
        }
    return None


def match_metric_row(block_text_by_page: Mapping[int, str], metric: str, *, positioned_pages: Mapping[int, Mapping[str, Any]] | None = None, target_period: str | None = None) -> dict[str, Any] | None:
    """Dispatch: row-major evidence first, column-major positional reconstruction second."""
    if positioned_pages is not None and target_period is not None:
        for page_no in sorted(positioned_pages):
            match = _geometry_column_major_match(positioned_pages[page_no], metric, target_period)
            if match is not None:
                return match
    return _row_major_match(block_text_by_page, metric) or _column_major_match(block_text_by_page, metric)


_BARE_CURRENCY_LINE_RE = re.compile(r"^(VND|USD)[\s,]*(million|billion|thousand|tri[eệ]u|t[yỷ]|ngh[iì]n)?$", re.IGNORECASE)
_SCALE_WORDS = {"million": 1_000_000, "billion": 1_000_000_000, "thousand": 1_000,
                "trieu": 1_000_000, "ty": 1_000_000_000, "nghin": 1_000}


def _fallback_unit_and_scale(page_text: str) -> RecognizedUnitScale | None:
    """A bare "VND million" / "VND" header-column label, with no "Unit:"/"Đơn vị" word.

    Evidenced from VNM/HPG: these column headers repeat the currency+scale as its own
    standalone line ("31/12/2024 / VND million / 31/12/2023 / VND million") instead of
    a declarative unit line, which the reused recognize_unit_and_scale (requiring the
    literal word unit/đơn vị) never matches.  Tried only when that function finds
    nothing on the table's own pages.
    """
    for line in page_text.splitlines():
        match = _BARE_CURRENCY_LINE_RE.fullmatch(line.strip())
        if not match:
            continue
        scale_key = _normalize_text(match.group(2) or "")
        scale = _SCALE_WORDS.get(scale_key, 1)
        currency = match.group(1).upper()
        return RecognizedUnitScale(currency=currency, unit_scale=scale, unit_label=line.strip(), evidence_text=line.strip())
    return None


def recognize_structural_statement_tables(pages: Sequence[Mapping[str, Any]]) -> tuple[dict[StatementType, dict[str, Any]], list[dict[str, Any]]]:
    """Phase 3/4/5/6: recognize one consolidated table per statement type, or block it.

    Returns (tables_by_type, blocked) where each table dict carries page range,
    statement family, unit/currency evidence, and period-column evidence -- all
    table-local, never borrowed from an unrelated page.
    """
    page_map = _page_map(pages)
    tables: dict[StatementType, dict[str, Any]] = {}
    blocked: list[dict[str, Any]] = []
    for statement_type in StatementType:
        block, selection = select_consolidated_block(page_map, statement_type)
        if block is None:
            blocked.append({"statement_family": statement_type.value, **selection})
            continue
        block_text = {page_no: page_map[page_no] for page_no in block}
        unit = None
        for page_no in block:
            unit = recognize_unit_and_scale(page_map[page_no]) or _fallback_unit_and_scale(page_map[page_no])
            if unit is not None:
                break
        if unit is None:
            blocked.append({"statement_family": statement_type.value, "state": "UNIT_OR_CURRENCY_MISSING_ON_TABLE",
                             "reason": "NO_UNIT_SCALE_EVIDENCE_ON_SELECTED_BLOCK_PAGES", "pages": block})
            continue
        target_period = _infer_target_period(block_text)
        if target_period is None:
            blocked.append({"statement_family": statement_type.value, "state": "PERIOD_YEAR_UNPROVEN",
                             "reason": "ZERO_OR_AMBIGUOUS_YEAR_EVIDENCE_ON_SELECTED_BLOCK_PAGES", "pages": block})
            continue
        period_layout = None
        for page_no in block:
            period_layout = _resolve_period_layout(page_map[page_no], statement_type, target_period)
            if period_layout is not None:
                break
        if period_layout is None:
            blocked.append({"statement_family": statement_type.value, "state": "PERIOD_COLUMN_AMBIGUOUS",
                             "reason": "PERIOD_COLUMN_NOT_RESOLVED_ON_TOP_OR_BOTTOM_OF_ANY_BLOCK_PAGE", "pages": block})
            continue
        heading_line = next((line.strip() for line in page_map[block[0]].splitlines() if line.strip()), "")
        tables[statement_type] = {
            "recognizer_identity": VERSION, "document_identity": None, "page_range": [block[0], block[-1]],
            "pages": block, "statement_family": statement_type.value, "table_heading": heading_line,
            "current_period_column": period_layout.current_period_label,
            "comparative_period_column": period_layout.comparative_period_label,
            "period_header_evidence": period_layout.header_evidence, "target_period": target_period,
            "unit_currency": unit.currency, "unit_scale": unit.unit_scale, "unit_label": unit.unit_label,
            "unit_evidence_text": unit.evidence_text, "continuation_pages": block[1:],
            "statement_scope": "consolidated",
        }
    return tables, blocked


#: Broadened, evidenced English/bilingual self-identification patterns.  Each was
#: found verbatim in the retained target corpus (VNM: "Stock ticker on HOSE: VNM";
#: HPG: "Stock sticker: HPG" / "Stock sticker symbol: HPG" -- the source document's
#: own spelling, not a typo introduced here; PAN: "Securities Symbol PAN", "under the
#: ticker PAN", "stock symbol PAN since").  A caller-supplied ticker is never accepted
#: as proof by itself -- the retained PDF must still state it, exactly like the
#: existing Vietnamese-only document_metadata() invariant this module does not modify.
_TICKER_SELF_STATEMENT_RE = re.compile(
    r"stock\s+ticker\s+on\s+hose:?\s*\n?\s*([A-Z]{3,5})"
    r"|stock\s+sticker(?:\s+symbol)?:?\s*\n?\s*([A-Z]{3,5})"
    r"|securities\s+symbol\s+([A-Z]{3,5})"
    r"|under\s+the\s+ticker\s+([A-Z]{3,5})"
    r"|stock\s+symbol\s+([A-Z]{3,5})\s+since",
    re.IGNORECASE,
)
_AUDIT_ANCHORS = (
    "bao cao kiem toan doc lap", "independent auditor", "report of independent auditor",
    "auditors report", "based on our audit", "opinion on the consolidated financial statements",
)


def structural_document_identity_claims(pages: Sequence[Mapping[str, Any]], ticker: str) -> dict[str, Any]:
    """Bilingual issuer/ticker self-statement and audit-opinion-presence claims.

    Deliberately separate from official_financial_pdf_page_evidence.document_metadata,
    which stays untouched: this is additive evidence used only by the structural
    fallback path, never a relaxation of the existing Vietnamese-only function's own
    AAA-tested behaviour.
    """
    ticker = str(ticker).upper()
    ticker_matched = False
    ticker_evidence = None
    audited = False
    audit_evidence = None
    for page in pages:
        text = str(page.get("page_text", ""))
        if not ticker_matched:
            for match in _TICKER_SELF_STATEMENT_RE.finditer(text):
                found = next(group for group in match.groups() if group)
                if found.upper() == ticker:
                    ticker_matched = True
                    ticker_evidence = {"page": int(page["page_number"]), "text": match.group(0)}
                    break
        if not audited:
            norm = _normalize_text(text)
            anchor = next((a for a in _AUDIT_ANCHORS if a in norm), None)
            if anchor:
                audited = True
                audit_evidence = {"page": int(page["page_number"]), "matched_anchor": anchor}
        if ticker_matched and audited:
            break
    return {
        "ticker_self_stated": ticker_matched, "ticker_evidence": ticker_evidence,
        "audit_or_review_status": "audited" if audited else None, "audit_evidence": audit_evidence,
    }


def _row_source_span(page_text: str, raw_value: str, label: str) -> dict[str, Any]:
    position = page_text.find(raw_value)
    if position < 0:
        return {"start": None, "end": None, "text": label, "coordinate_status": "UNAVAILABLE_FOR_DERIVED_OR_WRAPPED_ROW"}
    start = page_text.rfind("\n", 0, position) + 1
    end = page_text.find("\n", position)
    if end < 0:
        end = len(page_text)
    return {"start": start, "end": end, "text": page_text[start:end], "coordinate_status": "NATIVE_TEXT_LINE"}


def build_structural_candidates(*, document: Mapping[str, Any], pages: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Phase 7-9: recognize tables, parse rows, map canonical identity, build citation-proof candidates.

    Returns (candidates, blocked) in the SAME candidate shape official_financial_pdf_
    page_evidence.extract_candidates already produces, so build_artifact's existing
    panel-fact construction and P3-F13 ingress consume either source unmodified.
    """
    page_map = _page_map(pages)
    layout_family = recognize_layout_family(pages)
    tables, blocked = recognize_structural_statement_tables(pages)
    if not tables:
        return [], blocked or [{"state": "STRUCTURE_INSUFFICIENT", "reason": "NO_STATEMENT_TABLE_RECOGNIZED", "layout_family": layout_family}]

    document_id = document.get("document_id")
    document_sha256 = document["sha256"]
    ticker = str(document["ticker"]).upper()
    official_url = document.get("official_url")
    identity_claims = structural_document_identity_claims(pages, ticker)
    if not identity_claims["ticker_self_stated"]:
        blocked.append({"state": "OFFICIAL_FACT_CANDIDATE_BLOCKED", "reason": "TICKER_SELF_STATEMENT_UNPROVEN", "layout_family": layout_family})
    if identity_claims["audit_or_review_status"] is None:
        blocked.append({"state": "OFFICIAL_FACT_CANDIDATE_BLOCKED", "reason": "AUDIT_OR_REVIEW_STATUS_UNPROVEN", "layout_family": layout_family})
    document_qualified = identity_claims["ticker_self_stated"] and identity_claims["audit_or_review_status"] is not None

    candidates: list[dict[str, Any]] = []
    for metric in CORPORATE_METRICS:
        statement_type = _METRIC_STATEMENT[metric]
        table = tables.get(statement_type)
        if table is None:
            continue
        block_text = {page_no: page_map[page_no] for page_no in table["pages"]}
        positioned_pages = {int(page["page_number"]): page for page in pages if int(page["page_number"]) in table["pages"]}
        match = match_metric_row(block_text, metric, positioned_pages=positioned_pages, target_period=table["target_period"])
        if match is None:
            blocked.append({"statement_family": statement_type.value, "canonical_metric": metric,
                             "state": "STRUCTURE_INSUFFICIENT", "reason": "ROW_NOT_STRUCTURALLY_MATCHED", "pages": table["pages"]})
            continue
        current = _cell_state(match["current_raw"])
        comparative = _cell_state(match.get("comparative_raw"))
        if current["state"] != "NUMERIC":
            blocked.append({"statement_family": statement_type.value, "canonical_metric": metric,
                             "state": "STRUCTURE_INSUFFICIENT", "reason": f"CURRENT_PERIOD_CELL_{current['state']}",
                             "pages": table["pages"], "raw_text": current["raw_text"]})
            continue
        source_page_no = match["page"]
        source_page_text = page_map[source_page_no]
        try:
            extraction = verified_extraction(
                {"document_sha256": document_sha256, "pages": [{"page": source_page_no, "status": "text_available",
                                                                 "text": source_page_text, "document_id": document_id,
                                                                 "document_sha256": document_sha256,
                                                                 "materialization_id": f"structural:{document_sha256}:{source_page_no}",
                                                                 "text_sha256": hashlib.sha256(source_page_text.encode("utf-8")).hexdigest(),
                                                                 "extraction_engine": EXTRACTION_METHOD}]},
                page=source_page_no, raw_label=match["line_text"], raw_value=current["raw_text"],
                unit=table["unit_label"], statement=statement_type.value, visual_source_page_verified=True,
            )
        except ValueError as error:
            blocked.append({"statement_family": statement_type.value, "canonical_metric": metric,
                             "state": "STRUCTURE_INSUFFICIENT", "reason": str(error), "pages": table["pages"]})
            continue
        table_id = _hash({"document": document_sha256, "statement_family": statement_type.value,
                           "pages": table["pages"], "recognizer": VERSION})
        if match.get("row_object") is not None:
            match["row_object"]["table_id"] = table_id
            match["row_object"]["statement_family"] = statement_type.value
            match["row_object"]["unit_currency_lineage"] = {
                "currency": table["unit_currency"], "unit_scale": table["unit_scale"], "unit_evidence_text": table["unit_evidence_text"],
            }
        # verified_extraction's own "normalized_value" is only the parsed displayed
        # integer (e.g. 2,225,944 as printed) -- it does not know the table's unit
        # scale.  The actual base-currency value requires multiplying by unit_scale,
        # exactly like official_financial_pdf_page_evidence's own candidate builder
        # (normalized = value * fact.unit_scale) -- skipping this silently understated
        # every value on a non-1 scale table (confirmed via Phase 13 reconciliation:
        # VNM's "VND million" table produced a value 1,000,000x too small).
        normalized_value = extraction["normalized_value"] * table["unit_scale"]
        candidates.append({
            "ticker": ticker, "canonical_metric": metric, "canonical_mapping_state": "CANONICAL_IDENTITY_EXACT",
            "raw_row_label": match["line_text"], "raw_numeric_text": current["raw_text"],
            "parsed_numeric_value": current["parsed_value"], "normalized_value": normalized_value,
            "currency": table["unit_currency"], "unit_scale": table["unit_scale"], "fiscal_period": table["target_period"],
            "statement_scope": table["statement_scope"], "audit_or_review_status": identity_claims["audit_or_review_status"],
            "document_sha256": document_sha256, "official_url": official_url, "page_number": source_page_no,
            "statement_family": statement_type.value, "table_id": table_id, "table_heading": table["table_heading"],
            "period_column_label": table["current_period_column"], "source_span": _row_source_span(source_page_text, current["raw_text"], match["line_text"]),
            "extraction_method": EXTRACTION_METHOD,
            "qualification_status": "OFFICIAL_FACT_QUALIFIED" if document_qualified else "OFFICIAL_FACT_CANDIDATE_BLOCKED",
            "structural_evidence": {
                "recognizer_identity": VERSION, "layout_family": layout_family, "row_layout": match["layout"],
                "matched_anchor": match["matched_anchor"], "note_reference": match.get("note_reference"),
                "comparative_raw_text": comparative["raw_text"], "comparative_state": comparative["state"],
                "comparative_parsed_value": comparative["parsed_value"],
                "period_header_evidence": table["period_header_evidence"],
                "comparative_period_column": table["comparative_period_column"],
                "unit_evidence_text": table["unit_evidence_text"], "continuation_pages": table["continuation_pages"],
                "row_object": match.get("row_object"),
            },
        })
    return candidates, blocked


def reconcile_against_existing_panel(candidates: Sequence[Mapping[str, Any]], existing_panel: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Phase 13: compare newly qualified structural candidates against the existing
    P3-F13 panel by (ticker, canonical_metric, reporting_period, statement_scope).

    Several of this milestone's target tickers (VNM, HPG, PAN, QNS, GAS) already
    carry OFFICIAL_QUALIFIED P3-F13 facts for these exact identities and periods,
    sourced through an earlier, differently-evidenced route -- not the page/table-
    cited extraction this module performs.  A colliding key is classified
    (EXACT_MATCH / VALUE_CONFLICT / NOT_COMPARABLE) and marked ineligible for
    ingress; it is never merged over the existing fact.  Only a genuinely new key
    (no existing entry at all) is marked eligible -- callers must still route it
    through the existing p3f13_official_financial_evidence_scaleout.
    merge_document_qualified_facts_into_panel ingress themselves; this function only
    classifies, it never mutates a panel.
    """
    existing_by_key: dict[tuple[str, str, str, str | None], dict[str, Any]] = {}
    for issuer in existing_panel.get("issuers", []):
        ticker = str(issuer.get("issuer_identity", {}).get("ticker", "")).upper()
        for fact in issuer.get("facts", []):
            if fact.get("qualification_state") != "QUALIFIED":
                continue
            key = (ticker, str(fact.get("canonical_metric")), str(fact.get("reporting_period")), fact.get("statement_scope"))
            existing_by_key[key] = fact
    records: list[dict[str, Any]] = []
    for candidate in candidates:
        if candidate.get("qualification_status") != "OFFICIAL_FACT_QUALIFIED":
            continue
        key = (str(candidate["ticker"]).upper(), str(candidate["canonical_metric"]), str(candidate["fiscal_period"]), candidate["statement_scope"])
        existing = existing_by_key.get(key)
        new_value = candidate["normalized_value"]
        if existing is None:
            records.append({
                "ticker": key[0], "canonical_metric": key[1], "reporting_period": key[2], "statement_scope": key[3],
                "classification": "NOT_COMPARABLE_NEW_KEY", "existing_value": None, "new_value": new_value,
                "new_document_sha256": candidate["document_sha256"], "eligible_for_ingress": True,
            })
            continue
        existing_value = existing.get("value")
        classification = "EXACT_MATCH" if existing_value == new_value else "VALUE_CONFLICT"
        records.append({
            "ticker": key[0], "canonical_metric": key[1], "reporting_period": key[2], "statement_scope": key[3],
            "classification": classification, "existing_value": existing_value, "new_value": new_value,
            "existing_source_lineage": existing.get("source_lineage"), "new_document_sha256": candidate["document_sha256"],
            "eligible_for_ingress": False,
        })
    return records


# OFFICIAL_UNREVIEWED_QUARTERLY_STATEMENT_INTAKE_V1 ----------------------------------------
# Vietnamese quarterly income statements print four value columns: this quarter, the same
# quarter of the prior year, and year-to-date for both years.  The two-column band engine
# above must never bind a quarterly target to the year-to-date (date-labelled) pair, so a
# quarterly target is resolved only here, with explicit quarter-versus-cumulative evidence.
QUARTERLY_FOUR_COLUMN_RECOGNIZER = "quarterly_four_column_income_statement/v1"
_QUARTER_WORDS = frozenset({"quy", "quarter", "uy"})
_QUARTER_NUMERALS = {1: {"i", "1", "01"}, 2: {"ii", "2", "02"}, 3: {"iii", "3", "03"}, 4: {"iv", "4", "04"}}
_CUMULATIVE_PHRASES = (("luy", "ke"), ("year", "to", "date"), ("6", "thang"), ("06", "thang"), ("sau", "thang"))
_AMOUNT_RE = re.compile(r"^\(?-?\d{1,3}(?:[.,]\d{3})+\)?$")


def _quarter_marker_tokens(line_tokens: Sequence[Mapping[str, Any]], quarter: int, year: int) -> list[Mapping[str, Any]]:
    words = [_normalize_text(str(token["text"])) for token in line_tokens]
    found = []
    for index, word in enumerate(words):
        compact = re.fullmatch(rf"0?{quarter}/(20[0-3]\d)", word)
        if compact and index and words[index - 1] in _QUARTER_WORDS:
            found.append(line_tokens[index - 1])
            continue
        if word in _QUARTER_WORDS and index + 1 < len(words) and words[index + 1] in _QUARTER_NUMERALS[quarter]:
            found.append(line_tokens[index])
    return found


_QUARTER_END = {1: (31, 3), 2: (30, 6), 3: (30, 9), 4: (31, 12)}


def _is_period_end_date(word: str, quarter: int, year: int) -> bool:
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(20[0-3]\d)", word)
    return bool(match) and (int(match.group(1)), int(match.group(2))) == _QUARTER_END[quarter] and int(match.group(3)) in {year, year - 1}


def _cumulative_marker_tokens(line_tokens: Sequence[Mapping[str, Any]], quarter: int, year: int) -> list[Mapping[str, Any]]:
    words = [_normalize_text(str(token["text"])) for token in line_tokens]
    found = []
    for index in range(len(words)):
        if any(tuple(words[index:index + len(phrase)]) == phrase for phrase in _CUMULATIVE_PHRASES):
            found.append(line_tokens[index])
        elif _is_period_end_date(words[index], quarter, year):
            found.append(line_tokens[index])  # only the period-end date, never a circular's issue date
    return found


def _period_side_tokens(line_tokens: Sequence[Mapping[str, Any]], year: int, quarter: int) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    current, prior = [], []
    words = [_normalize_text(str(token["text"])) for token in line_tokens]
    for index, word in enumerate(words):
        token = line_tokens[index]
        # Only a bare year, a "q/yyyy" quarter cell or the exact period-end date names a column.
        bare = re.fullmatch(r"(20[0-3]\d)", word) or re.fullmatch(rf"0?{quarter}/(20[0-3]\d)", word)
        dated = re.fullmatch(r"\d{1,2}/\d{1,2}/(20[0-3]\d)", word) if _is_period_end_date(word, quarter, year) else None
        column_year = int((bare or dated).group(1)) if (bare or dated) else None
        if column_year == year:
            current.append(token)
        elif column_year == year - 1:
            prior.append(token)
        elif word == "nam" and index + 1 < len(words) and words[index + 1] == "nay":
            current.append(token)
        elif word == "nam" and index + 1 < len(words) and words[index + 1] == "truoc":
            prior.append(token)
    return current, prior


def _centre_y(token: Mapping[str, Any]) -> float:
    return (float(token["top"]) + float(token["bottom"])) / 2.0


def _tsv_lines(tokens: Sequence[Mapping[str, Any]]) -> list[list[Mapping[str, Any]]]:
    groups: dict[tuple, list[Mapping[str, Any]]] = {}
    for token in tokens:
        h = token.get("tsv_hierarchy") or {}
        groups.setdefault((h.get("block_num"), h.get("par_num"), h.get("line_num")), []).append(token)
    return [sorted(group, key=lambda t: float(t["x0"])) for group in groups.values()]


def match_quarterly_four_column_row(page: Mapping[str, Any], *, line_code: str, target_period: str) -> dict[str, Any] | None:
    """Return this-quarter and prior-year-quarter amounts of one coded row, or None (fail closed)."""
    target = re.fullmatch(r"(20[0-3]\d)-Q([1-4])", str(target_period))
    tokens = [t for t in (page.get("positioned_tokens") or []) if str(t.get("text", "")).strip()]
    if target is None or not tokens or {str(t.get("provenance", "")) for t in tokens} != {"OCR_TSV_POSITIONED_TOKEN"}:
        return None
    year, quarter = int(target.group(1)), int(target.group(2))
    amounts_all = [t for t in tokens if _AMOUNT_RE.fullmatch(str(t["text"]).strip())]
    if not amounts_all:
        return None
    height = sorted(float(t["bottom"]) - float(t["top"]) for t in amounts_all)[len(amounts_all) // 2]
    first_amount_x = min(float(t["x0"]) for t in amounts_all)
    code_re = re.compile(r"^\d{2}[a-z]?$")
    # A coded row is anchored on its two-digit line code (left of every amount column);
    # its amounts are the grouped figures whose vertical centre lies in the code's band.
    codes = [t for t in tokens if code_re.fullmatch(_normalize_text(str(t["text"]))) and float(t["x1"]) < first_amount_x]

    def coded_rows(slope: float, window: float) -> list[dict[str, Any]]:
        found = []
        for code in codes:
            band = [t for t in amounts_all if abs(_centre_y(t) - (_centre_y(code) + slope * (float(t["x1"]) - float(code["x1"])))) <= height * window]
            if band:
                found.append({"code": _normalize_text(str(code["text"])), "code_token": code,
                              "amounts": sorted(band, key=lambda t: float(t["x0"]))})
        return found
    # Page skew is measured, not assumed: the median slope of rows that already show four
    # amounts on a near-horizontal band.  Rows are then grouped along that slope.
    seed = [row for row in coded_rows(0.0, 0.7) if len(row["amounts"]) == 4]
    slopes = sorted((_centre_y(row["amounts"][-1]) - _centre_y(row["code_token"])) /
                    max(1.0, float(row["amounts"][-1]["x1"]) - float(row["code_token"]["x1"])) for row in seed)
    slope = slopes[len(slopes) // 2] if len(slopes) >= 3 else 0.0
    rows = coded_rows(slope, 0.6)
    if len(rows) < 3:
        return None
    # The code column is the aligned x position shared by the coded rows; a two-digit
    # token elsewhere (a date in the title, a note number) is not a line code.
    code_x = sorted(float(row["code_token"]["x0"]) for row in rows)[len(rows) // 2]
    rows = [row for row in rows if abs(float(row["code_token"]["x0"]) - code_x) <= height * 1.5]
    if not rows:
        return None
    first_row_top = min(_centre_y(row["code_token"]) for row in rows) - height
    header_lines = [[t for t in line if _centre_y(t) < first_row_top] for line in _tsv_lines(tokens)]
    header_lines = [line for line in header_lines if line]
    quarter_marks = [t for line in header_lines for t in _quarter_marker_tokens(line, quarter, year)]
    cumulative_marks = [t for line in header_lines for t in _cumulative_marker_tokens(line, quarter, year)]
    if not quarter_marks or not cumulative_marks or min(float(t["x0"]) for t in quarter_marks) >= min(float(t["x0"]) for t in cumulative_marks):
        return None
    full = [row for row in rows if len(row["amounts"]) == 4]
    if len(full) < 3:
        return None
    edges = [sorted(float(row["amounts"][i]["x1"]) for row in full)[len(full) // 2] for i in range(4)]
    spacing = min(b - a for a, b in zip(edges, edges[1:]))
    if spacing <= 0:
        return None
    tolerance = spacing * 0.35
    cumulative_left = min(float(t["x0"]) for t in cumulative_marks)
    if not edges[1] < cumulative_left + spacing * 0.5 <= edges[3] + tolerance:
        return None  # the cumulative heading must sit over the right-hand pair
    # Column headings live in the band between the quarter/cumulative headings and the first
    # coded row; page titles ("Quý II năm 2026", "1 January ... 30 June 2026") are outside it.
    heading_top = min(_centre_y(t) for t in quarter_marks + cumulative_marks) - height * 2.0
    band_lines = [[t for t in line if _centre_y(t) >= heading_top] for line in header_lines]
    current_side, prior_side = [], []
    for line in band_lines:
        c, p = _period_side_tokens(line, year, quarter)
        current_side += c
        prior_side += p
    def column_of(token):
        # Headings may be centred or right aligned; bind by the nearest amount right edge.
        right = float(token["x1"])
        column = min(range(4), key=lambda i: abs(edges[i] - right))
        return column if abs(edges[column] - right) <= spacing * 0.6 else None
    columns_current = {column_of(t) for t in current_side} - {None}
    columns_prior = {column_of(t) for t in prior_side} - {None}
    if columns_current & columns_prior or 0 in columns_prior or 1 in columns_current:
        return None
    if 0 in columns_current and 1 in columns_prior:
        period_binding = "EXPLICIT_QUARTER_COLUMN_YEARS"
    elif not ({0, 1} & (columns_current | columns_prior)) and len(quarter_marks) >= 2             and 2 in columns_current and 3 in columns_prior:
        # Both quarter headings are visible but their year cells are illegible; the
        # cumulative pair names both years current-then-prior (prescribed B02a order).
        period_binding = "QUARTER_PAIR_BY_EXPLICIT_CUMULATIVE_ORDER"
    else:
        return None
    matches = [row for row in rows if row["code"] == str(line_code)]
    if len(matches) != 1:
        return None
    row = matches[0]
    assigned: dict[int, Mapping[str, Any]] = {}
    for amount in row["amounts"]:
        distances = [abs(float(amount["x1"]) - edge) for edge in edges]
        column = min(range(4), key=lambda i: distances[i])
        if distances[column] > tolerance or column in assigned:
            return None
        assigned[column] = amount
    if 0 not in assigned or 1 not in assigned:
        return None
    code_token = row["code_token"]
    label_tokens = sorted((t for t in tokens if abs(_centre_y(t) - _centre_y(code_token)) <= height * 0.7
                           and float(t["x1"]) < float(row["amounts"][0]["x0"]) and t is not code_token
                           and any(ch.isalpha() for ch in str(t["text"]))), key=lambda t: float(t["x0"]))
    label = " ".join(str(t["text"]) for t in label_tokens)
    return {
        "page": int(page["page_number"]), "line_text": label, "matched_anchor": None,
        "current_raw": str(assigned[0]["text"]), "comparative_raw": str(assigned[1]["text"]),
        "has_code": True, "note_reference": None, "layout": "quarterly_four_column_geometry",
        "row_object": {"document_sha": page.get("document_sha256"), "page": int(page["page_number"]), "table_id": None,
            "statement_family": page.get("statement_family"), "reconstructed_label": label, "line_code": str(line_code),
            "current_period_label": f"{year}-Q{quarter}", "comparative_period_label": f"{year - 1}-Q{quarter}",
            "current_raw_value": str(assigned[0]["text"]), "comparative_raw_value": str(assigned[1]["text"]),
            "current_value_bbox": {k: assigned[0][k] for k in ("x0", "x1", "top", "bottom")},
            "comparative_value_bbox": {k: assigned[1][k] for k in ("x0", "x1", "top", "bottom")},
            "year_to_date_values_ignored": sorted(int(i) for i in assigned if i >= 2),
            "column_right_edges": edges, "quarter_marker_orders": sorted(int(t["raw_token_order"]) for t in quarter_marks),
            "cumulative_marker_orders": sorted(int(t["raw_token_order"]) for t in cumulative_marks),
            "period_binding": period_binding, "measured_skew_slope": slope, "recognizer_version": QUARTERLY_FOUR_COLUMN_RECOGNIZER},
    }
