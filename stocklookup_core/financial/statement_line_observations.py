"""Generic statement-line observations from retained official filing page text.

Offline engine boundary used by the Phase 2 golden-benchmark runner.  It reads page text that
was produced from the retained document itself (native text layer, or positioned TSV OCR of the
rendered page under ``official_financial_ocr_table_evidence``) and emits literal observations:
the printed value of a statement line selected by the form's line code and a supporting label,
in the requested period column.  It never infers a value that is not printed: a line printed
with a dash is reported as ``PRINTED_DASH`` and a line that is not found is not observed.

Line-code knowledge is keyed by the printed form family (corporate ``DN``, securities company
``CTCK``, credit institution ``TCTD``), never by ticker, issuer name or document hash.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

CONTRACT_VERSION = "statement_line_observations/v1"

PRINTED = "PRINTED"
PRINTED_DASH = "PRINTED_DASH"


def fold(text: str) -> str:
    """Accent-insensitive, case-insensitive, whitespace-collapsed form of ``text``."""
    # Tesseract reads a small "o" as MASCULINE ORDINAL ("dºanh", "khºản").
    text = str(text).replace("đ", "d").replace("Đ", "D").replace("º", "o")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    # OCR renders the horn of "Ư/Ơ" as an apostrophe ("LU'U"); it carries no letter of its own.
    text = re.sub(r"(?<=\w)['’`‘](?=\w)", "", text)
    return " ".join(text.casefold().split())


# --------------------------------------------------------------------------------------------
# Page text layer
# --------------------------------------------------------------------------------------------

def ocr_page_lines(page: Mapping[str, Any]) -> list[str]:
    """Physical lines of one ``materialize_tsv_pages`` page, in reading order."""
    tokens = ((page.get("ocr_derived_text_evidence") or {}).get("tokens")) or []
    lines: dict[tuple[int, int, int], list[Mapping[str, Any]]] = {}
    for token in tokens:
        h = token.get("tsv_hierarchy") or {}
        lines.setdefault((h.get("block_num", 0), h.get("par_num", 0), h.get("line_num", 0)), []).append(token)
    ordered = sorted(lines.values(), key=lambda toks: (min(t["top"] for t in toks), min(t["x0"] for t in toks)))
    return [" ".join(t["text"] for t in sorted(toks, key=lambda t: t["x0"])) for toks in ordered]


def ocr_page_tokens(page: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return list(((page.get("ocr_derived_text_evidence") or {}).get("tokens")) or [])


# --------------------------------------------------------------------------------------------
# Numbers
# --------------------------------------------------------------------------------------------

_DASH_TOKENS = {"-", "–", "—", "−"}
# Vietnamese filings group thousands with '.' (or ',' in some English-layout filings).  A value
# is a run of 1-3 digits followed by groups of exactly 3, optionally in parentheses (negative).
# Values of 1,000 or more are always grouped: an ungrouped four-digit number is a year.
_AMOUNT = re.compile(r"^\(?-?\d{1,3}(?:[.,]\d{3})+\)?$|^\(?-?\d{1,3}\)?$")


# Tesseract renders some printed '2' glyphs as SUPERSCRIPT TWO inside amounts ("10.²10.7²3").
# The substitution is accepted only when the result is a well-formed grouped amount.
_GLYPH_DIGITS = str.maketrans({"²": "2", "³": "3", "¹": "1"})


def parse_amount(token: str) -> int | None:
    """Integer value of one printed amount token; ``None`` when it is not an amount."""
    # OCR marks glued to either end (``~``, ``º``, quotes, bars) are not part of the amount.
    t = token.strip().strip(";:|'\"~º°`‘’“”»«›‹*_").lstrip("—–=").rstrip(".,").translate(_GLYPH_DIGITS)
    if not _AMOUNT.match(t):
        return None
    negative = t.startswith("(") and t.endswith(")") or t.startswith("-") or t.startswith("(-")
    digits = re.sub(r"[^\d]", "", t)
    if not digits:
        return None
    value = int(digits)
    return -value if negative else value


def _is_word(token: str) -> bool:
    """A label word: two letters in a row once OCR digit glyphs ("\u00b2") are read as digits."""
    return re.search(r"[^\W\d_]{2,}", token.translate(_GLYPH_DIGITS)) is not None


def _has_letter(token: str) -> bool:
    return re.search(r"[^\W\d_]", token.translate(_GLYPH_DIGITS)) is not None


def is_dash(token: str) -> bool:
    return token.strip() in _DASH_TOKENS


# --------------------------------------------------------------------------------------------
# Form families and line semantics
# --------------------------------------------------------------------------------------------

FORM_CORPORATE = "DN"
FORM_SECURITIES = "CTCK"
FORM_CREDIT_INSTITUTION = "TCTD"


def recognize_form_family(page_texts: Iterable[str]) -> str | None:
    """The printed statement form family, from literal form codes only."""
    page_texts = list(page_texts)
    counts = {FORM_CORPORATE: 0, FORM_SECURITIES: 0, FORM_CREDIT_INSTITUTION: 0}
    for text in page_texts:
        f = fold(text).replace(" ", "")
        counts[FORM_SECURITIES] += len(re.findall(r"b0[1-4][a-z]?[-–—−]ctck", f))
        counts[FORM_CREDIT_INSTITUTION] += len(re.findall(r"b0[1-5][a-z]?/tctd", f))
        counts[FORM_CORPORATE] += len(re.findall(r"b0[1-3][a-z]?[-–—−]dn", f))
    best = max(counts.values())
    if best == 0:
        return _family_from_statement_labels(page_texts)
    winners = [k for k, v in counts.items() if v == best]
    return winners[0] if len(winners) == 1 else None


# Statement line labels that exist in only one form family (used only when no form code is printed).
_FAMILY_LABELS = {
    FORM_CREDIT_INSTITUTION: ("thu nhap lai thuan", "tong thu nhap hoat dong"),
    FORM_SECURITIES: ("cong doanh thu hoat dong", "loi nhuan ke toan sau thue"),
    FORM_CORPORATE: ("doanh thu thuan ve ban hang va cung cap dich vu",),
}


def _family_from_statement_labels(page_texts: Iterable[str]) -> str | None:
    folded = fold(" ".join(page_texts))
    hits = [k for k, labels in _FAMILY_LABELS.items() if all(l in folded for l in labels)]
    return hits[0] if len(hits) == 1 else None


@dataclass(frozen=True)
class LineSpec:
    statement: str            # "BS", "IS", "CF", "OFF_BS"
    codes: tuple[str, ...]    # printed line codes, any accepted
    anchors: tuple[str, ...]  # folded label fragments; at least one must be on the row
    unit: str = "VND"
    excludes: tuple[str, ...] = ()  # folded fragments that disqualify a row (e.g. sub-totals)


LINE_SPECS: dict[str, dict[str, LineSpec]] = {
    FORM_CORPORATE: {
        "net_revenue": LineSpec("IS", ("10",), ("doanh thu thuan",)),
        # The first anchor is the primary label: it alone identifies a row whose code is unreadable.
        "npat": LineSpec("IS", ("60",), ("loi nhuan sau thue",), excludes=("cong ty me", "kiem soat", "thieu so", "chu so huu", "phan bo cho")),
        "npat_parent": LineSpec("IS", ("61",), ("cong ty me", "chu so huu cua cong ty")),
        "basic_eps": LineSpec("IS", ("70",), ("lai co ban",), "VND_PER_SHARE"),
        "diluted_eps": LineSpec("IS", ("71",), ("suy giam", "pha loang"), "VND_PER_SHARE"),
        "total_equity": LineSpec("BS", ("400",), ("von chu so huu",)),
        "non_controlling_interest": LineSpec("BS", ("429",), ("khong kiem soat", "kiem soat")),
        "cfo": LineSpec("CF", ("20",), ("tien thuan tu hoat dong kinh doanh", "hoat dong kinh doanh", "chuyen tien thuan tu"),
                       excludes=("truoc nhung thay", "truoc thay doi")),
    },
    FORM_SECURITIES: {
        "operating_revenue": LineSpec("IS", ("20",), ("cong doanh thu hoat dong",)),
        "npat": LineSpec("IS", ("200",), ("loi nhuan ke toan sau thue",), excludes=("cong ty me", "kiem soat", "thieu so", "chu so huu", "phan bo cho")),
        "npat_parent": LineSpec("IS", ("201",), ("chu so huu", "sau thue phan bo cho")),
        "basic_eps": LineSpec("IS", ("501",), ("lai co ban",), "VND_PER_SHARE"),
        "diluted_eps": LineSpec("IS", ("502",), ("pha loang", "suy giam"), "VND_PER_SHARE"),
        "total_equity": LineSpec("BS", ("400",), ("von chu so huu",)),
        "non_controlling_interest": LineSpec("BS", ("418",), ("khong kiem soat", "kiem soat")),
        "cfo": LineSpec("CF", ("60",), ("hoat dong kinh doanh",), excludes=("truoc nhung thay", "truoc thay doi")),
        "outstanding_shares": LineSpec("OFF_BS", ("006",), ("dang luu hanh",), "SHARES"),
        "treasury_shares": LineSpec("OFF_BS", ("007",), ("co phieu quy",), "SHARES"),
    },
    FORM_CREDIT_INSTITUTION: {},
}

# Credit-institution statements print roman-numeral section codes that move between years
# (e.g. profit after tax XIII in one filing, XII in another); rows are selected by label only.
LINE_SPECS[FORM_CREDIT_INSTITUTION] = {
    "net_interest_income": LineSpec("IS", (), ("thu nhap lai thuan",)),
    "total_operating_income": LineSpec("IS", (), ("tong thu nhap hoat dong",)),
    "npat": LineSpec("IS", (), ("loi nhuan sau thue",)),
    # Consolidated credit-institution statements print the owners' share as profit "of the bank's
    # shareholders" (allocated to them); a standalone entity has no such line (single owner class).
    "npat_parent": LineSpec("IS", (), ("co dong cua ngan hang", "cho co dong cua ngan", "co dong ngan hang")),
    "basic_eps": LineSpec("IS", (), ("lai co ban tren co phieu",), "VND_PER_SHARE"),
    "total_equity": LineSpec("BS", (), ("tong von chu so huu",)),
    "non_controlling_interest": LineSpec("BS", (), ("khong kiem soat",)),
    "cfo": LineSpec("CF", (), ("tien thuan tu hoat dong kinh doanh",), excludes=("truoc nhung thay", "truoc thay doi")),
}

STATEMENT_TITLES = {
    "BS": ("bang can doi ke toan", "tinh hinh tai chinh"),
    "IS": ("ket qua hoat dong", "bao cao thu nhap", "ket qua kinh doanh"),
    "CF": ("luu chuyen tien te",),
    "OFF_BS": ("chi tieu ngoai bang", "ngoai bao cao tinh hinh tai chinh", "ngoai bang can doi"),
}


def _statement_page_rank(text: str, titles: Sequence[str]) -> int:
    """How strongly a page is the statement itself rather than a mention of it.

    The primary statement page prints its title in the page heading together with an explicit
    unit declaration; summaries, auditor letters and notes mention the title elsewhere.
    """
    lines = str(text).splitlines()
    heading = fold(" ".join(lines[:10]))
    rank = 2 if any(anchor_in(heading, t) for t in titles) else 0
    if any(unit_scale_of_line(line) is not None for line in lines[:15]):
        rank += 1
    if re.search(r"b\s*0[1-5]", heading):
        rank += 1
    return rank


def classify_statement_pages(pages: Mapping[int, str]) -> dict[str, list[int]]:
    """Pages whose heading carries a statement title, strongest statement pages first."""
    out: dict[str, list[int]] = {k: [] for k in STATEMENT_TITLES}
    ranks: dict[tuple[str, int], int] = {}
    for number in sorted(pages):
        head = fold("\n".join(str(pages[number]).splitlines()[:25]))
        for kind, titles in STATEMENT_TITLES.items():
            if any(anchor_in(head, t) for t in titles):
                out[kind].append(number)
                ranks[(kind, number)] = _statement_page_rank(pages[number], titles)
    for kind in out:
        out[kind].sort(key=lambda n: (-ranks[(kind, n)], n))
    return out


_UNIT_LINE = re.compile(r"(?:^|\W)[bdo][oe]n\s*v[ij1l](?:\s*tinh)?\s*[:;.]?\s*(.*)$")
_SCALE_WORDS = (("trieu", 1_000_000), ("nghin", 1_000), ("ngan", 1_000), ("ty", 1_000_000_000))


def unit_scale_of_line(line: str) -> int | None:
    """Scale of one explicit VND unit declaration line ("Đơn vị tính: triệu VND"), OCR-tolerant."""
    found = _UNIT_LINE.search(fold(line))
    if not found:
        return None
    rest = found.group(1).split()
    if not any(w.strip(".:;()") in ("vnd", "vnd.", "dong", "vnđ") for w in rest):
        return None
    from difflib import SequenceMatcher
    scales = {scale for w in rest for word, scale in _SCALE_WORDS
              if (w == word if len(word) <= 2 else SequenceMatcher(None, w, word).ratio() >= 0.6)}
    if len(scales) > 1:
        return None
    return scales.pop() if scales else 1


# Scale words of a column header, OCR-tolerant in the one letter OCR most often damages
# ("Trigu"/"Tri¢u" for "Triệu"); "ty dong" needs the currency word to tell it from other text.
_HEADER_SCALE = re.compile(r"\btri\Su\b|\bnghin\b|\bngan\b|\bty (?:vnd|dong)\b")
_HEADER_SCALE_PAIR = re.compile(r"\b(tri\Su|nghin|ngan|ty)\s+(?:vnd|dong)\b")
_HEADER_SCALE_VALUE = {"tri": 1_000_000, "ngh": 1_000, "nga": 1_000, "ty": 1_000_000_000}


def page_unit_scale(text: str) -> int | None:
    """Scale from an explicit unit declaration on the page; ``None`` if absent or conflicting.

    A column-header line that prints the currency over every value column ("VND VND VND VND") is
    an explicit declaration of base units.
    """
    scales = {s for line in str(text).splitlines() if (s := unit_scale_of_line(line)) is not None}
    if not scales and any((len(re.findall(r"\bvnd\b", folded)) >= 2 or re.fullmatch(r"\W*vnd\W*", folded))
                          and not _HEADER_SCALE.search(folded)
                          for folded in (fold(line) for line in str(text).splitlines()[:15])):
        scales = {1}
    if not scales:
        # "Triệu VND Triệu VND": the scaled currency printed over every value column.  A header that
        # prints the currency over several columns with a single scale word in it is read the same way.
        for folded in (fold(line) for line in str(text).splitlines()[:15]):
            pairs = [_HEADER_SCALE_VALUE[w[:3]] for w in _HEADER_SCALE_PAIR.findall(folded)]
            if len(set(pairs)) == 1 and (len(pairs) >= 2 or len(re.findall(r"\bvnd\b", folded)) >= 3):
                scales.add(pairs[0])
    return scales.pop() if len(scales) == 1 else None


def anchor_in(text: str, anchor: str, *, min_ratio: float = 0.8) -> bool:
    """Folded ``anchor`` occurs in folded ``text`` exactly, or OCR-tolerantly word-aligned."""
    if anchor in text:
        return True
    if len(anchor) >= 12 and anchor.replace(" ", "") in text.replace(" ", ""):
        return True  # OCR ran the label's words together ("Loinhuansauthue")
    from difflib import SequenceMatcher
    if len(anchor) >= 16:
        # Words run together AND one letter misread ("Laico ban trén cé phiếu"): a near-literal match
        # of the whole unspaced label, anchored on its first letters.
        packed, target = re.sub(r"[^a-z0-9]", "", text), anchor.replace(" ", "")
        for k in (m.start() for m in re.finditer(re.escape(target[:3]), packed)):
            if SequenceMatcher(None, packed[k:k + len(target)], target).ratio() >= 0.88:
                return True
    words, target = text.split(), anchor.split()
    n = len(target)

    def close(a: str, b: str) -> bool:
        return SequenceMatcher(None, a, b).ratio() >= 0.6

    for k in range(0, max(0, len(words) - n) + 1):
        window = words[k:k + n]
        # Every word of three letters or more must stay recognisable, so that OCR noise is
        # tolerated but a different word ("truoc" for "sau") never is.
        if (len(window) == n and close(window[0], target[0]) and close(window[-1], target[-1])
                and all(len(b) < 3 or SequenceMatcher(None, a, b).ratio() >= 0.5 for a, b in zip(window, target))
                and SequenceMatcher(None, " ".join(window), anchor).ratio() >= min_ratio):
            return True
    return False


_TOKEN = re.compile(r"\(?-?[\d.,]+\)?|[-–—−]|\S+")


@dataclass
class RowMatch:
    page: int
    line: str
    values: list[Any]           # int or PRINTED_DASH, in printed column order
    label: str
    damaged: bool = False       # a value column is printed but unreadable (OCR garbage with digits)
    exact: bool = True          # the anchor matched literally (not only OCR-tolerantly)
    rejoined: list[Any] | None = None  # values with OCR-split digit groups rejoined, if that differs


_SPLIT_GROUP = (re.compile(r"(\d[.,])\s+(\d{3}(?:[.,]\d{3})*\)?)(?=\s|$)"), re.compile(r"(\d)\s+([.,]\d{3})"))


_BROKEN_GROUP = re.compile(r"(?:^|\s)[.,]\d{3}(?:[.,]\d{3})*\)?(?=\s|$)")


def _rejoined_values(tail: str) -> list[Any] | None:
    joined = tail
    for pattern in _SPLIT_GROUP:
        joined = pattern.sub(r"\1\2", joined)
    return _row_values(joined) if joined != tail else None


_NOTE_REF = re.compile(r"^\d{1,2}(?:\.\d{1,2})?(?:\([a-z0-9]{1,3}\))?$")


def _damaged_after_first_value(tail: str) -> bool:
    """An unreadable digit-bearing token after the first printed value: a column was lost."""
    tokens = tail.split()
    first = next((k for k, t in enumerate(tokens) if parse_amount(t) is not None), None)
    return first is not None and _damaged_tail(" ".join(tokens[first + 1:]))


def _damaged_tail(tail: str) -> bool:
    """A token that holds digits yet is neither an amount, a dash nor a note reference."""
    for tok in tail.split():
        if not re.search(r"\d", tok.translate(_GLYPH_DIGITS)) or is_dash(tok) or parse_amount(tok) is not None:
            continue
        if _NOTE_REF.match(tok.translate(_GLYPH_DIGITS).strip(".,;:|")):
            continue
        return True
    return False


def _row_values(tail: str) -> list[Any]:
    vals: list[Any] = []
    for tok in tail.split():
        if is_dash(tok):
            vals.append(PRINTED_DASH)
            continue
        v = parse_amount(tok)
        if v is not None:
            vals.append(v)
    return vals


def _leading_code(line: str) -> str | None:
    """The printed line code that opens a statement row ("10 Doanh thu ..."), if any."""
    tokens = line.split()
    if not tokens:
        return None
    # "15." numbers a line item in the printed order; a line code carries no trailing period.
    head = tokens[0].translate(_GLYPH_DIGITS).strip("():")
    return head if re.fullmatch(r"\d{2,3}", head) else None


def _carries_values(line: str) -> bool:
    """A line prints statement values: a digit-grouped amount or a dash outside the label words."""
    for tok in line.split():
        if _has_letter(tok):
            continue
        if is_dash(tok):
            return True
        value = parse_amount(tok)
        if value is not None and re.search(r"\d[.,]\d{3}", tok.translate(_GLYPH_DIGITS)):
            return True
    return False


def find_rows(pages: Mapping[int, str], page_numbers: Sequence[int], spec: LineSpec) -> list[RowMatch]:
    """Every printed row on the given pages that carries the spec's line code (if any) and anchor."""
    found: list[RowMatch] = []
    for number in page_numbers:
        lines = str(pages[number]).splitlines()
        for i, line in enumerate(lines):
            # The label is on the row itself, or wrapped onto the row's preceding line(s) when
            # those lines carry no values of their own (a value-bearing line is another row).
            parts = [line]
            if _leading_code(line) is None:
                for k in (i - 1, i - 2):
                    if k < 0 or _carries_values(lines[k]):
                        break
                    parts.insert(0, lines[k])
                    if _leading_code(lines[k]) is not None:
                        break  # the row's own first line
            own_code = _leading_code(parts[0])
            # A label that wraps after the values ("... của Công ty" / "mẹ") continues on the next
            # line when that line carries no values.
            following = lines[i + 1] if i + 1 < len(lines) else ""
            first_letter = next((c for c in following if c.isalpha()), "")
            # A wrapped label continues in lower case ("mẹ"); a capitalised line opens the next row.
            if (following and not _carries_values(following) and _leading_code(following) is None
                    and first_letter.islower()):
                parts_with_next = parts + [following]
            else:
                parts_with_next = parts
            # Match the label words only: values and codes printed between two halves of a wrapped
            # label must not break the label apart.
            context = fold(" ".join(t for t in " ".join(parts_with_next).split()
                                    if parse_amount(t) is None and not is_dash(t)))
            if not any(anchor_in(context, a) for a in spec.anchors):
                continue
            exact = any(a in context or a.replace(" ", "") in context.replace(" ", "") for a in spec.anchors)
            # Label words only, so amounts printed inside a wrapped label do not hide a sub-total.
            own = fold(" ".join(t for t in " ".join(parts_with_next).split()
                                if parse_amount(t) is None and not is_dash(t)))
            if any(anchor_in(own, x) for x in spec.excludes):
                continue
            tokens = line.split()
            last_alpha = max((k for k, t in enumerate(tokens) if _is_word(t)), default=-1)
            if spec.codes:
                idx = next((k for k, t in enumerate(tokens) if t.translate(_GLYPH_DIGITS).strip("().:") in spec.codes), None)
                if idx is None and len(parts) > 1 and any(
                        p.split() and p.split()[0].translate(_GLYPH_DIGITS).strip("().:") in spec.codes for p in parts[:-1]):
                    # Code printed at the start of a label that wraps onto the value line.
                    idx = last_alpha
                if idx is None and own_code is not None:
                    continue  # the row prints another line code
                if idx is None and not anchor_in(fold(" ".join(t for t in line.split()
                                                         if parse_amount(t) is None and not is_dash(t))),
                                                 spec.anchors[0]):
                    continue  # without a readable code, the row's own label must be the primary label
                if idx is None:
                    # An unreadable code glyph ("60" read as "çç") still identifies the row when the
                    # label matches and no other line code is printed before the values.
                    first_amount = next((k for k in range(last_alpha + 1, len(tokens))
                                         if parse_amount(tokens[k]) is not None), None)
                    if first_amount is None or re.fullmatch(r"\d{2,3}", tokens[first_amount]):
                        continue
                    idx = last_alpha
                tail = " ".join(tokens[idx + 1:])
            else:
                # Label-only rows: values are the amount tokens after the last alphabetic token.
                tail = " ".join(tokens[last_alpha + 1:])
            values = _row_values(tail)
            rejoined = _rejoined_values(tail)
            if _BROKEN_GROUP.search(tail):
                # A split amount ("963,087 ,575,991"): the raw columns are not values.
                values, rejoined = (rejoined or []), None
            if values:
                found.append(RowMatch(number, line, values, " ".join(parts), _damaged_after_first_value(tail),
                                      exact, rejoined))
    return found


def _usable_values(values: Sequence[Any], unit: str) -> list[Any]:
    """Drop note references and stray marks.  VND amounts on statements are digit-grouped."""
    if unit == "VND":
        return [v for v in values if v == PRINTED_DASH or abs(v) >= 1000 or v == 0]
    # Per-share and share counts: a single stray digit (OCR of a mark or page edge) is not a value.
    return [v for v in values if v == PRINTED_DASH or abs(v) >= 10]


PERIOD_ANNUAL = "ANNUAL"
PERIOD_QUARTER = "QUARTER"
PERIOD_YEAR_TO_DATE = "YEAR_TO_DATE"
PERIOD_INSTANT = "INSTANT"
# Prior year as restated (e.g. after a State Audit): the restated comparative balance of an interim
# balance sheet, or the restated column of a restatement table [restated, published, difference].
PERIOD_RESTATED_INSTANT = "RESTATED_INSTANT"
PERIOD_RESTATED_ANNUAL = "RESTATED_ANNUAL"


def interim_layout(page_text: str) -> str:
    """Which interim columns an income-statement page prints: ``QUARTER_AND_YTD``, ``QUARTER``, ``YTD``."""
    head = fold(" ".join(str(page_text).splitlines()[:30]))
    quarter = bool(re.search(r"\bquy\b|\bquarter\b", head))
    ytd = bool(re.search(r"\b(9|chin) thang\b|\bluy ke\b|\btu dau nam\b", head))
    if quarter and ytd:
        return "QUARTER_AND_YTD"
    return "QUARTER" if quarter else ("YTD" if ytd else "UNKNOWN")


# Gross revenue and income lines are normally non-negative in every quarter, so their year-to-date
# is not smaller than the last quarter.  Profit and cash lines carry no such bound (earlier quarters
# can be losses) and never decide the order.  Because the revenue bound is not absolute either, the
# printed header outranks it: they must agree, and either alone decides only when the other is silent.
_MONOTONE_LABEL = re.compile(r"\bdoanh thu\b|\bthu nhap\b")
_QUARTER_WORD = re.compile(r"\bquy\b|\bquarter\b")
_YTD_WORD = re.compile(r"\bluy ke\b|\btu dau nam\b|\b(?:6|9|sau|chin) thang\b")


def _header_ytd_first(page_text: str) -> bool | None:
    """Column order printed in the table header: a header line naming both column groups."""
    votes = set()
    for line in str(page_text).splitlines()[:40]:
        folded = fold(line)
        if "bao cao" in folded or "cho ky" in folded or "ket thuc" in folded:
            continue  # titles and period captions name both periods but are not column headers
        quarter, ytd = _QUARTER_WORD.search(folded), _YTD_WORD.search(folded)
        if quarter and ytd:
            votes.add(ytd.start() < quarter.start())
    return votes.pop() if len(votes) == 1 else None


def interim_ytd_first(page_text: str) -> bool | None:
    """Whether a four-column interim income statement prints year-to-date before the quarter.

    Read from the page itself: a printed header naming both column groups, and revenue/income rows
    with four positive values (year-to-date >= quarter in both the current and comparative pair).
    Row votes must be unanimous and agree with the header; otherwise ``None`` (the column is
    ambiguous and the row is not read).
    """
    strong = set()
    for line in str(page_text).splitlines():
        tokens = line.split()
        last_alpha = max((k for k, t in enumerate(tokens) if _is_word(t)), default=-1)
        vals = [v for v in _row_values(" ".join(tokens[last_alpha + 1:])) if v != PRINTED_DASH and abs(v) >= 1000]
        if len(vals) != 4 or not all(v > 0 for v in vals):
            continue
        if vals[0] > vals[2] and vals[1] > vals[3]:
            vote = True
        elif vals[0] < vals[2] and vals[1] < vals[3]:
            vote = False
        else:
            continue
        label = fold(" ".join(tokens[:last_alpha + 1]))
        if _MONOTONE_LABEL.search(label):
            strong.add(vote)
    rows = strong
    if len(rows) > 1:
        return None
    row_vote = next(iter(rows), None)
    header = _header_ytd_first(page_text)
    if row_vote is not None and header is not None and row_vote != header:
        return None
    return row_vote if row_vote is not None else header


def _small(v: Any) -> bool:
    return v != PRINTED_DASH and abs(v) < 10


def select_column(values: Sequence[Any], *, statement: str, period_kind: str, unit: str,
                  layout: str = "UNKNOWN", ytd_first: bool | None = None,
                  note_column: bool = True) -> Any | None:
    """Printed value for the requested period from a row's value columns.

    Vietnamese statements print the current period first and the comparative second; an interim
    income statement prints [quarter, prior-year quarter, year-to-date, prior year-to-date].  A
    row whose column count does not fit the requested layout is not observed (fail closed).

    Per-share values below 10 (zero, small profits or losses) are valid values, but a single digit
    can also be a note reference or an OCR stray.  They are kept when the row prints exactly the
    expected columns on a page without a note column; otherwise the value is read only when both
    readings (kept and dropped) give the same column, else the row is not read.
    """
    if unit != "VND" and any(_small(v) for v in values):
        interim = statement == "IS" and period_kind in (PERIOD_QUARTER, PERIOD_YEAR_TO_DATE)
        expected = (3 if period_kind == PERIOD_RESTATED_ANNUAL
                    else 4 if interim and layout not in ("QUARTER", "YTD") else 2)
        if len(values) == expected and not note_column:
            return _select_column(values, statement=statement, period_kind=period_kind, unit=unit,
                                  layout=layout, ytd_first=ytd_first, keep_small=True)
        # Columns end with the comparative: a small token after [note reference, columns...] is a
        # stray mark at the page edge, not a column value.
        values = list(values)
        while len(values) > expected + 1 and _small(values[-1]):
            values = values[:-1]
        if not any(_small(v) for v in values):
            return _select_column(values, statement=statement, period_kind=period_kind, unit=unit,
                                  layout=layout, ytd_first=ytd_first, keep_small=False)
        kept = _select_column(values, statement=statement, period_kind=period_kind, unit=unit,
                              layout=layout, ytd_first=ytd_first, keep_small=True)
        dropped = _select_column(values, statement=statement, period_kind=period_kind, unit=unit,
                                 layout=layout, ytd_first=ytd_first, keep_small=False)
        return kept if kept == dropped else None
    return _select_column(values, statement=statement, period_kind=period_kind, unit=unit,
                          layout=layout, ytd_first=ytd_first, keep_small=False)


def _select_column(values: Sequence[Any], *, statement: str, period_kind: str, unit: str,
                   layout: str, ytd_first: bool | None, keep_small: bool) -> Any | None:
    vals = list(values) if keep_small else _usable_values(values, unit)
    numbers = [v for v in vals if v != PRINTED_DASH]
    if len(numbers) in (2, 4) and len(vals) > len(numbers) and (
            len(numbers) == 4 or period_kind != PERIOD_QUARTER and statement != "IS"
            or period_kind in (PERIOD_ANNUAL, PERIOD_INSTANT)):
        # Every column holds a number, so the dashes are printed cell separators ("| — 1.475...").
        vals = numbers
    if (unit != "VND" and statement == "IS" and period_kind in (PERIOD_QUARTER, PERIOD_YEAR_TO_DATE)
            and len(values) == 4 and len(vals) < 4):
        # Exactly the four interim columns are printed: a short garbled comparative ("6") keeps
        # its position, so the current quarter and year-to-date columns stay identified.
        vals = list(values)
    # A dash between the label and the first value is a leader/separator, not a column value.
    while len(vals) in (3, 5) and vals[0] == PRINTED_DASH:
        vals = vals[1:]
    if unit != "VND" and len(vals) > 4:
        vals = vals[-4:]
    if period_kind == PERIOD_RESTATED_INSTANT:
        nums = [v for v in vals if v != PRINTED_DASH]
        return nums[1] if statement == "BS" and len(nums) == 2 == len(vals) else None
    if period_kind == PERIOD_RESTATED_ANNUAL:
        if len(vals) != 3 or vals[0] == PRINTED_DASH or vals[1] == PRINTED_DASH:
            return None
        difference = 0 if vals[2] == PRINTED_DASH else vals[2]
        # Read only when the printed difference reconciles the two columns.
        return vals[0] if vals[0] - vals[1] == difference else None
    if period_kind in (PERIOD_ANNUAL, PERIOD_INSTANT) or (period_kind == PERIOD_YEAR_TO_DATE and statement == "CF"):
        if len(vals) >= 2 and unit != "VND":
            return vals[-2]  # a short note reference may precede [current, comparative]
        # [current, comparative]: both columns must be read, else the column is ambiguous.
        return vals[0] if len(vals) == 2 or (len(vals) == 1 and unit != "VND") else None
    if statement != "IS":
        return None
    if len(vals) >= 4:
        vals = vals[-4:]
        if ytd_first is None:
            return None
        quarter, ytd = (vals[2], vals[0]) if ytd_first else (vals[0], vals[2])
        return quarter if period_kind == PERIOD_QUARTER else ytd
    if len(vals) == 2 and (layout, period_kind) in (("QUARTER", PERIOD_QUARTER), ("YTD", PERIOD_YEAR_TO_DATE)):
        return vals[0]
    return None


@dataclass
class Observation:
    field: str
    value: str | None
    provenance: str
    page: int | None
    evidence: str
    scale: int | None = None
    notes: list[str] = field(default_factory=list)


# The owners'-share line exists only when a statement splits a total between the parent's owners
# and non-controlling interests.  An entity whose statements print no non-controlling interest
# line has a single owner class: its printed total IS the owners' share (same printed line).
_OWNER_SHARE_OF = {"npat_parent": ("npat", "IS"), "equity_parent": ("total_equity", "BS")}
_NCI_ANCHORS = ("khong kiem soat", "co dong thieu so", "loi ich cua co dong thieu so")


def _prints_nci(pages: Mapping[int, str], page_numbers: Sequence[int]) -> bool:
    # OCR may run the label's words together ("Loiichctacé déngkhéngkiém soat").
    return any(anchor_in(folded, a) or any(x in folded.replace(" ", "") for x in ("kiemsoat", "thieuso"))
               for p in page_numbers for line in str(pages[p]).splitlines()
               for folded in (fold(line),) for a in _NCI_ANCHORS)


_NET_AFTER_NCI = LineSpec("IS", (), ("loi nhuan thuan trong nam", "loi nhuan thuan trong ky"))
_TOTAL_BEFORE_NCI = LineSpec("IS", (), ("loi nhuan sau thue",))
_NCI_ROW = LineSpec("IS", (), _NCI_ANCHORS)


def _follows_nci_deduction(pages, row) -> bool:
    lines = [l for l in str(pages[row.page]).splitlines() if l.strip()]
    for k, line in enumerate(lines):
        if line == row.line:
            previous = fold(" ".join(lines[max(0, k - 2):k]))
            return any(anchor_in(previous, a) for a in _NCI_ANCHORS)
    return False


def _observe_after_nci_deduction(pages, *, field_name, period_kind, statement_pages):
    """The net-profit row printed directly after the non-controlling deduction row, or ``None``."""
    observed = _observe_spec(pages, _NET_AFTER_NCI, field_name=field_name, period_kind=period_kind,
                             statement_pages=statement_pages, row_filter=_follows_nci_deduction)
    if observed is None:
        return None
    # Position and label alone do not make a row the owners' share: it must reconcile with the
    # after-tax total and the non-controlling row printed on the same page (total - |NCI|).
    on_page = {"IS": [observed.page]}
    total = _observe_spec(pages, _TOTAL_BEFORE_NCI, field_name="npat", period_kind=period_kind,
                          statement_pages=on_page)
    nci = _observe_spec(pages, _NCI_ROW, field_name="npat_nci", period_kind=period_kind,
                        statement_pages=on_page)
    if total is None or nci is None or total.value is None or nci.value is None:
        return None
    if int(total.value) - abs(int(nci.value)) != int(observed.value):
        return None
    observed.notes.append("NET_PROFIT_AFTER_NCI_DEDUCTION_RECONCILED")
    return observed


def _observe_owner_share(pages, *, field_name, period_kind, family, statement_pages):
    total_field, statement = _OWNER_SHARE_OF[field_name]
    spec = LINE_SPECS.get(family or "", {}).get(field_name)
    if spec is not None:
        direct = _observe_spec(pages, spec, field_name=field_name, period_kind=period_kind,
                               statement_pages=statement_pages)
        if direct is not None:
            return direct
    if field_name == "npat_parent" and family == FORM_CREDIT_INSTITUTION:
        after_nci = _observe_after_nci_deduction(pages, field_name=field_name, period_kind=period_kind,
                                                 statement_pages=statement_pages)
        if after_nci is not None:
            return after_nci
    total = observe_statement_field(pages, field_name=total_field, period_kind=period_kind, family=family,
                                    statement_pages=statement_pages)
    if total is None:
        return None
    # The split, when it exists, is printed on the statement that prints the total.
    if _prints_nci(pages, [p for p in (total.page, total.page + 1) if p in pages and
                           (p == total.page or p in statement_pages.get(statement, []))]):
        return None  # split exists but the owners' line was not read: never substitute the total
    return Observation(field_name, total.value, total.provenance, total.page, total.evidence, total.scale,
                       ["SINGLE_OWNER_CLASS_NO_NON_CONTROLLING_INTEREST_PRINTED"])


def observe_statement_field(pages: Mapping[int, str], *, field_name: str, period_kind: str,
                            family: str | None, statement_pages: Mapping[str, Sequence[int]] | None = None
                            ) -> Observation | None:
    """Literal value of one statement line for one period, or ``None`` when not observed."""
    statement_pages = statement_pages or classify_statement_pages(pages)
    if field_name in _OWNER_SHARE_OF:
        return _observe_owner_share(pages, field_name=field_name, period_kind=period_kind, family=family,
                                    statement_pages=statement_pages)
    spec = LINE_SPECS.get(family or "", {}).get(field_name)
    observed = None if spec is None else _observe_spec(pages, spec, field_name=field_name,
                                                        period_kind=period_kind, statement_pages=statement_pages)
    if observed is None and field_name in _EPS_NOTE_ANCHORS and family is not None:
        observed = _observe_eps_note(pages, field_name=field_name, period_kind=period_kind)
    return observed


# Earnings per share are also printed in their own note ("Lãi cơ bản trên cổ phiếu"), the only place
# some filings print diluted EPS.  The note table prints [current, comparative] for the year or the
# year to date; it is read only when the statement line gives nothing.
_EPS_NOTE_ANCHORS = {"basic_eps": ("lai co ban tren",), "diluted_eps": ("lai suy giam tren", "pha loang")}
_EPS_NOTE_TITLE = "lai co ban tren co phieu"
_NOTE_SECTION = re.compile(r"(?:^|\s)\S{0,2}\d{1,2}\.\d{1,2}\.?\s+\D")
# A restatement sub-table inside the note prints the comparative period before/after adjustment.
_RESTATEMENT_SUBTABLE = ("trinh bay lai", "truoc dieu chinh", "sau dieu chinh")


def _eps_note_sections(pages: Mapping[int, str]):
    """(page, lines) of each EPS note section, ending at the next numbered note or a restatement."""
    for page, text in sorted(pages.items()):
        if _separate_statement_page(text):
            continue
        section = None
        for line in str(text).splitlines():
            folded = fold(line)
            heading = _NOTE_SECTION.search(folded) and not _carries_values(line)
            if heading and anchor_in(folded, _EPS_NOTE_TITLE):
                section = []
                continue
            if section is None:
                continue
            if heading or any(marker in folded for marker in _RESTATEMENT_SUBTABLE):
                yield page, section
                section = None
                continue
            section.append(line)
        if section:
            yield page, section


def _observe_eps_note(pages, *, field_name, period_kind):
    if period_kind not in (PERIOD_ANNUAL, PERIOD_YEAR_TO_DATE):
        return None  # the note prints the year or the year to date, never the quarter
    spec = LineSpec("NOTE", (), _EPS_NOTE_ANCHORS[field_name], "VND_PER_SHARE")
    found = []
    for page, section in _eps_note_sections(pages):
        for row in find_rows({page: "\n".join(section)}, [page], spec):
            if row.damaged:
                continue  # a lost column leaves the position unknown
            value = select_column(row.values, statement="NOTE", period_kind=PERIOD_ANNUAL,
                                  unit=spec.unit, note_column=False)
            if value is not None and value != PRINTED_DASH:
                found.append((value, page, row.label))
    if len({value for value, _, _ in found}) != 1:
        return None  # absent, or sections that disagree
    value, page, label = found[0]
    return Observation(field_name, str(value), PRINTED, page, label, 1, ["EPS_NOTE_SECTION"])


def _prints_note_column(text: str) -> bool:
    """Whether the statement table prints a note-reference column ("Thuyết minh" / "TM")."""
    head = fold(" ".join(str(text).splitlines()[:40]))
    return bool(re.search(r"\bthuyet minh\b|\btm\b", head))


def _separate_statement_page(text: str) -> bool:
    return any(re.search(r"\brieng\b", fold(line)) for line in str(text).splitlines()[:8])


def _observe_spec(pages, spec, *, field_name, period_kind, statement_pages, row_filter=None):
    candidates = list(statement_pages.get(spec.statement, []))
    rows = find_rows(pages, candidates, spec)
    if row_filter is not None:
        rows = [r for r in rows if row_filter(pages, r)]
    # A literal label match outranks an OCR-tolerant one (a detail line that only resembles it).
    rows = [r for r in rows if r.exact] + [r for r in rows if not r.exact]
    # Separate ("riêng") statements printed beside the consolidated ones are a different reporting
    # entity: when the document prints the consolidated statement, the separate one is never read.
    if any(not _separate_statement_page(pages[p]) for p in candidates[:3]):
        rows = [r for r in rows if not _separate_statement_page(pages[r.page])]
    restated = period_kind in (PERIOD_RESTATED_INSTANT, PERIOD_RESTATED_ANNUAL)
    for row in rows:
        if restated and "trinh bay lai" not in fold(pages[row.page]):
            continue  # a restated figure is read only from a page that declares the restatement
        if row.damaged and spec.unit != "VND":
            continue  # fail closed: a short per-share row lost a column, so position is unknown
        ytd_first = interim_ytd_first(pages[row.page])
        if ytd_first is None:
            # Continuation pages of an interim income statement keep the first page's column order.
            prior = sorted(p for p in candidates if p < row.page and p >= row.page - 2)
            ytd_first = next((y for p in reversed(prior) if (y := interim_ytd_first(pages[p])) is not None), None)
        note_column = _prints_note_column(pages[row.page])
        value = select_column(row.values, statement=spec.statement, period_kind=period_kind, unit=spec.unit,
                              layout=interim_layout(pages[row.page]), ytd_first=ytd_first,
                              note_column=note_column)
        if value is None and row.rejoined is not None:
            value = select_column(row.rejoined, statement=spec.statement, period_kind=period_kind, unit=spec.unit,
                                  layout=interim_layout(pages[row.page]), ytd_first=ytd_first,
                                  note_column=note_column)
        if value is None:
            continue
        if value == PRINTED_DASH:
            return Observation(field_name, None, PRINTED_DASH, row.page, row.label)
        scale = 1
        if spec.unit == "VND":
            scale = page_unit_scale(pages[row.page])
            if scale is None:
                # The statement's unit is declared once per statement; continuation pages inherit.
                prior = [p for p in candidates if row.page - 2 <= p < row.page]
                scale = next((s for p in reversed(prior) if (s := page_unit_scale(pages[p])) is not None), None)
            if scale is None:
                continue
        if row.damaged and _split_by_damage(row.line, value):
            continue  # fail closed: the value may be the head or tail of an amount OCR split apart
        return Observation(field_name, str(value * scale), PRINTED, row.page, row.label, scale)
    return None


def _split_by_damage(line: str, value: Any) -> bool:
    """Whether every printed token of ``value`` touches an unreadable digit-bearing token.

    "18.714 887,80? 220.5" is one amount split by OCR: its readable head is not the printed value.
    """
    tokens = str(line).split()

    def fragment(j: int) -> bool:
        # A damaged digit token with no letters is a piece of an amount; one with letters ("VỊ.17")
        # is a damaged note reference or label and leaves its neighbour intact.
        return 0 <= j < len(tokens) and _damaged_tail(tokens[j]) and not re.search(r"[^\W\d_]", tokens[j])

    hits = [k for k, t in enumerate(tokens) if parse_amount(t) == value]
    return bool(hits) and all(fragment(k - 1) or fragment(k + 1) for k in hits)
