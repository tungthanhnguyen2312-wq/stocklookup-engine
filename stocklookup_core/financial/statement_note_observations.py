"""Generic note-field observations from retained official filing page text.

Companion of :mod:`statement_line_observations` for values that Vietnamese filings print in the
notes rather than on a statement line:

* ``issued_shares`` / ``treasury_shares`` / ``outstanding_shares`` -- the share-count rows of the
  owners' equity / share capital note (unit SHARES, period-end column);
* ``cash_dividend_per_share`` -- a cash dividend printed per share (VND/share), or as a percent of
  par when only the percentage is printed, for a dividend dated inside the queried period;
* ``accounting_circular`` -- the authority ids printed in the accounting-regime paragraph
  ("Chế độ kế toán áp dụng"), normalized like ``TT 200/2014/TT-BTC`` / ``QĐ 479/2004/QĐ-NHNN``.

The observer reads only the page text of the one retained document.  It reports what is printed:
a row printed with a dash is ``PRINTED_DASH`` (value ``None``) and a field that is not found is not
observed (``None``); nothing is guessed and an absent field is never reported as zero.  All label
knowledge is generic Vietnamese filing vocabulary (accent-folded, OCR tolerant); nothing branches
on ticker, issuer, file name, page number or document hash.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Mapping, Sequence

from stocklookup_core.financial.statement_line_observations import (
    PRINTED,
    PRINTED_DASH,
    Observation,
    anchor_in,
    fold,
    is_dash,
    parse_amount,
)

CONTRACT_VERSION = "statement_note_observations/v1"

SHARE_FIELDS = ("issued_shares", "treasury_shares", "outstanding_shares")
DIVIDEND_FIELD = "cash_dividend_per_share"
CIRCULAR_FIELD = "accounting_circular"
NOTE_FIELDS = SHARE_FIELDS + (DIVIDEND_FIELD, CIRCULAR_FIELD)


# --------------------------------------------------------------------------------------------
# Periods
# --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class PeriodWindow:
    start: date
    end: date


def period_window(period: str) -> PeriodWindow | None:
    """Calendar window of a benchmark period query (``FY2025``, ``Q3/2026``, ``9M/2026`` ...)."""
    p = str(period).strip().upper()
    m = re.match(r"^FY(\d{4})", p)
    if m:
        y = int(m.group(1))
        return PeriodWindow(date(y, 1, 1), date(y, 12, 31))
    m = re.match(r"^Q([1-4])/(\d{4})", p)
    if m:
        q, y = int(m.group(1)), int(m.group(2))
        first = 3 * (q - 1) + 1
        return PeriodWindow(date(y, first, 1), _month_end(y, first + 2))
    m = re.match(r"^(3|6|9|12)M/(\d{4})", p)
    if m:
        n, y = int(m.group(1)), int(m.group(2))
        return PeriodWindow(date(y, 1, 1), _month_end(y, n))
    m = re.match(r"^H([12])/(\d{4})", p)
    if m:
        h, y = int(m.group(1)), int(m.group(2))
        return PeriodWindow(date(y, 1 if h == 1 else 7, 1), _month_end(y, 6 if h == 1 else 12))
    return None


def _month_end(year: int, month: int) -> date:
    if month == 12:
        return date(year, 12, 31)
    return date.fromordinal(date(year, month + 1, 1).toordinal() - 1)


_DATE_NUMERIC = re.compile(r"(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*((?:19|20)\d{2})(?!\d)")
_DATE_WORDS = re.compile(r"ngay\s+(\d{1,2})\s+thang\s+(\d{1,2})\s+nam\s+((?:19|20)\d{2})")


def find_dates(folded: str) -> list[tuple[int, date]]:
    """Calendar dates printed in folded text, with their character offsets, in order."""
    found: list[tuple[int, date]] = []
    for rx in (_DATE_NUMERIC, _DATE_WORDS):
        for m in rx.finditer(folded):
            try:
                found.append((m.start(), date(int(m.group(3)), int(m.group(2)), int(m.group(1)))))
            except ValueError:
                continue
    return sorted(found)


# --------------------------------------------------------------------------------------------
# Row reading helpers
# --------------------------------------------------------------------------------------------

_ALPHA = re.compile(r"[^\W\d_]{2,}")


def _split_label_values(line: str) -> tuple[str, list[str]]:
    """Label text (through the last alphabetic token) and the value tokens after it."""
    tokens = line.split()
    last_alpha = max((k for k, t in enumerate(tokens) if _ALPHA.search(t)), default=-1)
    return " ".join(tokens[:last_alpha + 1]), tokens[last_alpha + 1:]


_DATE_TOKEN = re.compile(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}")


def _value_slots(tokens: Sequence[str], *, min_digits: int = 4) -> list[Any]:
    """Printed value columns: ints, ``PRINTED_DASH``, or ``None`` for a malformed amount.

    Tokens with fewer than ``min_digits`` digits (note references, stray marks) are not columns.
    Percentage tokens (``100,00%``) and calendar dates (``31/12/2025``) are skipped.  A malformed
    digit run keeps its column position as ``None`` so a column is never shifted.
    """
    slots: list[Any] = []
    for raw in tokens:
        tok = raw.strip().strip(";:|'\"!")
        if not tok or tok.endswith("%") or _DATE_TOKEN.fullmatch(tok):
            continue
        if is_dash(tok) or tok in {"=", "~"}:
            slots.append(PRINTED_DASH)
            continue
        digits = re.sub(r"[^\d²³¹]", "", tok)
        if len(digits) < min_digits:
            continue
        slots.append(parse_amount(tok))
    return slots


_HEADER_END_WORDS = ("cuoi nam", "cuoi ky", "cuoi quy", "cuoi thang")
_HEADER_OPEN_WORDS = ("dau nam", "dau ky", "dau quy")


def _column_index(lines: Sequence[str], row: int, window: PeriodWindow | None, *, lookback: int = 14) -> int:
    """Index of the period-end column for the row at ``lines[row]`` (default: the first column).

    The nearest header above the row decides: printed column dates (the period end, or the later
    of two dates, is the period-end column) or the words "cuối kỳ/năm" vs "đầu kỳ/năm".
    """
    for k in range(row - 1, max(-1, row - 1 - lookback), -1):
        text = fold(lines[k])
        dates = [d for _, d in find_dates(text)]
        if len(dates) >= 2:
            if window is not None and window.end in dates:
                return dates.index(window.end)
            return 0 if dates[0] >= dates[1] else 1
        end_pos = min((text.find(w) for w in _HEADER_END_WORDS if w in text), default=-1)
        open_pos = min((text.find(w) for w in _HEADER_OPEN_WORDS if w in text), default=-1)
        if end_pos >= 0 and open_pos >= 0:
            return 0 if end_pos < open_pos else 1
    return 0


# --------------------------------------------------------------------------------------------
# Share counts (owners' equity / share capital note)
# --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ShareRowSpec:
    anchors: tuple[str, ...]           # ordered by preference; any one must label the row
    excludes: tuple[str, ...] = ()


SHARE_ROWS: dict[str, ShareRowSpec] = {
    "issued_shares": ShareRowSpec(
        ("da ban ra cong chung", "da phat hanh", "dang ky phat hanh", "da dang ky"),
        ("luu hanh", "mua lai", "co phieu quy", "binh quan", "menh gia", "trong nam", "trong ky")),
    "treasury_shares": ShareRowSpec(
        ("co phieu quy", "duoc mua lai", "da mua lai"),
        ("luu hanh", "binh quan", "menh gia", "ban ra cong chung", "trong nam", "trong ky")),
    "outstanding_shares": ShareRowSpec(
        ("dang luu hanh",),
        ("binh quan", "menh gia", "trong nam", "trong ky", "dau nam", "dau ky", "gia quyen")),
}

_SHARE_CONTEXT = ("so luong", "so co phieu", "(co phieu)", "don vi: co phieu", "don vi tinh: co phieu")
_EPS_CONTEXT = ("lai co ban", "lai suy giam", "lai tren co phieu", "binh quan gia quyen")
_SHARE_WORD = re.compile(r"\b(?:c[oaod06eb]|cd)\s+ph[ij1l]?[eê]u\b|\bco\s+phan\b")


def _has_share_wording(label: str) -> bool:
    if "co phieu" in label or "co phan" in label or _SHARE_WORD.search(label):
        return True
    return anchor_in(label, "co phieu") or anchor_in(label, "co phan")


def _share_context(lines: Sequence[str], row: int, label: str, label_raw: str) -> bool:
    raw_folded = fold(label_raw)
    if "vnd" in raw_folded.split() or len(label.split()) > 25:
        return False
    head_lines = lines[max(0, row - 12):row]
    head = fold(" ".join(head_lines))
    # Never confuse an EPS average-share table with the share-capital note.
    if any(anchor_in(head, e) for e in _EPS_CONTEXT):
        return False
    if any(anchor_in(label, c) for c in ("so luong", "so co phieu")):
        return True
    if any(anchor_in(head, c) for c in _SHARE_CONTEXT):
        return True
    # A standalone "Cổ phiếu" sub-heading immediately above the table (without VND unit).
    recent = [fold(l).strip() for l in lines[max(0, row - 6):row]]
    if any(r in ("co phieu", "(co phieu)") or (len(r) <= 20 and _has_share_wording(r)) for r in recent):
        if "vnd" not in head and "dong" not in head:
            return True
    return False


def _is_ordinary_preferred_pairs(lines: Sequence[str], row: int, slots: Sequence[Any]) -> bool:
    if len(slots) != 4:
        return False
    head = fold(" ".join(lines[max(0, row - 8):row]))
    return "pho thong" in head and "uu dai" in head


_TABLE_HEADER_HINTS = ("vnd", "so cuoi", "so dau", "ky nay", "ky truoc", "mau so")


def _wrapped_share_label(lines: Sequence[str], row: int, label_raw: str) -> str:
    """Join up to 3 preceding value-less label lines (e.g. 'Số lượng cổ phiếu' / 'đã phát hành')."""
    parts = [label_raw]
    for k in (row - 1, row - 2, row - 3):
        if k < 0:
            break
        prev = lines[k].strip()
        if not prev:
            break
        fprev = fold(prev)
        if any(h in fprev for h in _TABLE_HEADER_HINTS) or fprev in ("co phieu", "(co phieu)"):
            break
        prev_label, prev_tail = _split_label_values(prev)
        if _value_slots(prev_tail) or find_dates(fprev):
            break
        if re.match(r"^(?:\d+\.\d+|[ivx]+\.)\s+", fprev):
            break
        parts.insert(0, prev_label if not prev_tail else prev)
    return fold(" ".join(parts))


def _observe_shares(pages: Mapping[int, str], field_name: str, window: PeriodWindow | None) -> Observation | None:
    spec = SHARE_ROWS[field_name]
    for anchor in spec.anchors:
        for number in sorted(pages):
            lines = str(pages[number]).splitlines()
            for i, line in enumerate(lines):
                label_raw, tail = _split_label_values(line)
                if label_raw.rstrip().endswith(":"):
                    continue
                slots = _value_slots(tail)
                if not slots:
                    continue
                label = _wrapped_share_label(lines, i, label_raw)
                if not anchor_in(label, anchor) or any(x in label for x in spec.excludes):
                    continue
                if not anchor.startswith("co phieu") and not _has_share_wording(label):
                    continue
                if not _share_context(lines, i, label, label_raw):
                    continue
                # Strip leading separator/leader dash ("— 168.861.212 121.343.091").
                while len(slots) in (3, 5) and slots[0] == PRINTED_DASH:
                    slots = slots[1:]
                col = _column_index(lines, i, window)
                if (len(slots) >= 4 and len(slots) % 2 == 0
                        and (_is_shares_vnd_pairs(slots) or _is_ordinary_preferred_pairs(lines, i, slots))):
                    # [shares, VND] or [ordinary, preferred] pairs per date column.
                    col *= 2
                if col >= len(slots):
                    continue
                value = slots[col]
                evidence = f"p{number}: {line.strip()}"
                if value == PRINTED_DASH:
                    return Observation(field_name, None, PRINTED_DASH, number, evidence)
                if value is None:
                    return None
                if abs(value) < 1000 or (value < 0 and field_name != "treasury_shares"):
                    # Malformed or implausible period-end amount: fail closed (never shift column).
                    return None
                return Observation(field_name, str(value), PRINTED, number, evidence, 1)
    return None


def _is_shares_vnd_pairs(slots: Sequence[Any]) -> bool:
    ints = [s if isinstance(s, int) else None for s in slots]
    pairs = [(ints[k], ints[k + 1]) for k in range(0, len(ints) - 1, 2)]
    return any(a and b and (b == a * 10000 or abs(b * 100 - a) <= 100) for a, b in pairs)


# --------------------------------------------------------------------------------------------
# Cash dividend per share
# --------------------------------------------------------------------------------------------

_PER_SHARE = re.compile(
    r"(\d{1,3}(?:[.,]\d{3})+|\d{2,5})\s*(?:dong|vnd|vnđ|d)\s*(?:/|tren|cho\s+moi|moi)\s*(?:0?1\s*)?(?:co\s*phieu|cp)\b")
_PER_SHARE_ALT = re.compile(
    r"\b(?:0?1|mot|moi)\s*(?:co\s*phieu|cp)\s*(?:duoc\s*nhan|nhan|huong|la|:|=)\s*(\d{1,3}(?:[.,]\d{3})+|\d{2,5})\s*(?:dong|vnd|vnđ)\b")
_PERCENT = re.compile(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{1,2})?)\s*%")
_CASH_WORDS = ("bang tien", "tien mat")
_STOCK_ONLY_WORDS = ("bang co phieu", "co phieu thuong", "phat hanh co phieu", "co phieu tra co tuc", "tang von")
_DIVIDEND_WORDS = ("co tuc", "chia loi nhuan")
_DIVIDEND_RE = re.compile(r"\bc[oaed06]\s*tuc\b|\bchia\s+loi\s+nhuan\b")
_CASH_FLOW_DIVIDEND = re.compile(r"\bc[oaed06]\s*tuc.{0,25}(?:da\s+tra|tra\s+cho\s+c)")
_NON_DIVIDEND_PRICE_WORDS = (
    "menh gia", "gia phat hanh", "gia chuyen doi", "gia chao ban",
    "gia tham chieu", "gia mua", "gia ban", "gia von", "gia tri",
)
_NON_DIVIDEND_PCT_WORDS = (
    "thue suat", "so huu", "gop von", "bieu quyet", "lai suat", "trich quy",
)


def _has_dividend_word(text: str) -> bool:
    if _DIVIDEND_RE.search(text):
        return True
    if "tuc" in text or "nhuan" in text:
        return any(anchor_in(text, w) for w in _DIVIDEND_WORDS)
    return False


def _has_cash_dividend_outflow(pages: Mapping[int, str]) -> bool:
    for text in pages.values():
        f = fold(text)
        if ("da tra" in f or "tra cho" in f) and _CASH_FLOW_DIVIDEND.search(f):
            return True
    return False


def _match_per_share(text: str) -> int | None:
    for rx in (_PER_SHARE, _PER_SHARE_ALT):
        for m in rx.finditer(text):
            prefix = text[max(0, m.start() - 50):m.start()]
            if any(w in prefix for w in _NON_DIVIDEND_PRICE_WORDS):
                continue
            val = parse_amount(m.group(1))
            if val is not None and val > 0:
                return val
    return None


def _observe_dividend(pages: Mapping[int, str], window: PeriodWindow | None) -> Observation | None:
    if window is None:
        return None
    found: list[tuple[int, Any, str]] = []
    cf_cash_div: bool | None = None
    for number in sorted(pages):
        lines = str(pages[number]).splitlines()
        for i, line in enumerate(lines):
            own = fold(line)
            per_share_val = _match_per_share(own)
            if not _has_dividend_word(own) and per_share_val is None and "%" not in own:
                continue
            # A dividend sentence may wrap: read it with its neighbours.
            context = fold(" ".join(lines[max(0, i - 2):i + 3]))
            if not _has_dividend_word(context):
                continue
            has_cash = any(w in context for w in _CASH_WORDS)
            if not has_cash:
                if "%" not in own or "ty le" not in own:
                    continue
                if any(w in context for w in _STOCK_ONLY_WORDS):
                    continue
                if not any(w in context for w in ("chi tra", "tra co tuc", "chia co tuc")):
                    continue
                if cf_cash_div is None:
                    cf_cash_div = _has_cash_dividend_outflow(pages)
                if not cf_cash_div:
                    continue
            dates = [d for _, d in find_dates(context)]
            if not dates or not any(window.start <= d <= window.end for d in dates):
                continue
            if per_share_val is not None:
                found.append((number, ("VND", per_share_val), f"p{number}: {line.strip()}"))
                continue
            if ("menh gia" in context or "ty le" in context) and (
                    _has_dividend_word(own) or any(w in own for w in _CASH_WORDS + ("ty le",))):
                for pm in _PERCENT.finditer(own):
                    prefix = own[max(0, pm.start() - 40):pm.start()]
                    if not any(w in prefix for w in _NON_DIVIDEND_PCT_WORDS):
                        pct = pm.group(1).replace(",", ".")
                        found.append((number, ("PCT", pct), f"p{number}: {line.strip()}"))
                        break
    if not found:
        return None
    vnd = [f for f in found if f[1][0] == "VND"]
    chosen = vnd or found
    values = {f[1] for f in chosen}
    if len(values) != 1:
        # Several different per-share figures in the period: not a single literal observation.
        if len({f[1] for f in vnd}) == 1 and vnd:
            chosen = vnd
        else:
            return None
    number, (kind, value), evidence = chosen[0]
    note = "UNIT_VND_PER_SHARE" if kind == "VND" else "UNIT_PERCENT_OF_PAR"
    return Observation(DIVIDEND_FIELD, str(value), PRINTED, number, evidence, 1, [note])


# --------------------------------------------------------------------------------------------
# Accounting regime authority ids
# --------------------------------------------------------------------------------------------

_REGIME_HEADINGS = ("che do ke toan ap dung", "chuan muc va che do ke toan", "che do va chuan muc ke toan",
                    "che do ke toan va chuan muc", "thay doi trong cac chinh sach ke toan")
_AUTHORITY = re.compile(
    r"(?<![\d/])(\d{1,4})\s*/\s*((?:19|20)\s?\d\s?\d)\s*/\s*(tt|q[dbpð]|od|0d)\s*[-–—]\s*(btc|nhnn)\b")
_HEADING = re.compile(r"^\W{0,4}(?:[ivx]{1,4}|\d{1,2}|[a-z])(?:\.\d{1,2})*[.)]?\s+\S")
_NOT_EFFECTIVE = ("chua co hieu luc", "chua ap dung", "chua duoc ap dung")
_REPLACED = ("thay the", "het hieu luc", "bai bo")
_CHUAN_MUC = re.compile(r"\bchu[aod]n(?:\W+\S{1,2})?\W+m[uvy][ct]?\b")
_FORM_HEADER = re.compile(r"(?:ban\s+hanh|kem)\s+theo\b")


def normalize_authority(number: str, year: str, kind: str, agency: str) -> str:
    kind = "TT" if kind == "tt" else "QĐ"
    year_digits = re.sub(r"\D", "", year)
    return f"{kind} {int(number)}/{year_digits}/{kind}-{agency.upper()}"


def _is_heading(line: str) -> bool:
    text = fold(line).strip()
    return bool(text) and len(text) <= 90 and bool(_HEADING.match(text)) and not _AUTHORITY.search(text)


def _clause_bounds(text: str, start: int, end: int) -> tuple[str, str]:
    """Clause text before and after the span ``[start, end)`` (clauses end at ';' or '. ')."""
    before = text[:start]
    cut = max(before.rfind(";"), before.rfind(". "))
    after = text[end:]
    stops = [p for p in (after.find(";"), after.find(". ")) if p >= 0]
    nxt = _AUTHORITY.search(after)
    if nxt:
        stops.append(nxt.start())
    return before[cut + 1:], after[:min(stops)] if stops else after


def _sentence_before(text: str, start: int) -> str:
    before = text[:start]
    cut = before.rfind(". ")
    return before[cut + 2:] if cut >= 0 else before


def _excluded(text: str, m: re.Match) -> bool:
    """Ids the paragraph cites as replaced/repealed, or as issuing accounting standards (VAS lists)."""
    clause_before, clause_after = _clause_bounds(text, m.start(), m.end())
    if any(w in clause_before for w in _REPLACED):
        return True
    # A separate "và các Chuẩn mực ..." noun phrase after a regime circular is not part of its scope.
    after_own = re.split(r"\bva\s+(?:cac\s+)?chu[aod]n\b", clause_after, maxsplit=1)[0]
    if _CHUAN_MUC.search(after_own) and "che do" not in _CHUAN_MUC.split(after_own, maxsplit=1)[0]:
        return True
    # Bullet list introduced by "Chuẩn mực kế toán ... bao gồm:" / "... ban hành theo:" within the same sentence.
    sent_before = _sentence_before(text, m.start())
    colon = sent_before.rfind(":")
    if colon >= 0:
        intro = sent_before[:colon]
        last_semi = intro.rfind(";")
        tail_intro = intro[last_semi + 1:] if last_semi >= 0 else intro
        if _CHUAN_MUC.search(tail_intro) and "che do" not in tail_intro:
            return True
    return False


def _is_page_chrome(line: str) -> bool:
    f = fold(line)
    return "ban hanh theo thong tu" in f or "kem theo thong tu" in f or "mau so b" in f


def _section_ids(lines: Sequence[str], start: int, *, page_break_at: int) -> list[str]:
    kept: list[str] = []
    body = 0
    for k in range(start + 1, min(len(lines), start + 45)):
        line = lines[k]
        if k >= page_break_at and _is_page_chrome(line):
            continue
        own = fold(line).strip()
        if any(w in own for w in _NOT_EFFECTIVE):
            break
        if _is_heading(line) and (kept or body >= 3):
            break
        if not own:
            continue
        body += 1
        kept.append(own)
    text = " ".join(kept)
    ids: list[str] = []
    for m in _AUTHORITY.finditer(text):
        if _excluded(text, m):
            continue
        ident = normalize_authority(*m.groups())
        if ident not in ids:
            ids.append(ident)
    return ids


def _form_header_circulars(pages: Mapping[int, str]) -> Observation | None:
    """Authority id printed in a statement/note form header when no regime paragraph names one.

    Form headers repeat across pages; when multiple pages carry a form header, single-page OCR
    misreads (e.g. ``43/2020`` on one page vs ``43/2026`` on ten) are rejected by consensus.
    """
    counts: dict[str, int] = {}
    evidence_by_id: dict[str, tuple[int, str]] = {}
    for number in sorted(pages):
        head_lines = str(pages[number]).splitlines()[:12]
        head = fold(" ".join(head_lines))
        if not re.search(r"\bb\s*0[1-9]", head):
            continue
        seen_on_page: set[str] = set()
        for m in _AUTHORITY.finditer(head):
            before = head[max(0, m.start() - 50):m.start()]
            if not _FORM_HEADER.search(before):
                continue
            ident = normalize_authority(*m.groups())
            if ident not in seen_on_page:
                seen_on_page.add(ident)
                counts[ident] = counts.get(ident, 0) + 1
                evidence_by_id.setdefault(ident, (number, f"p{number}: {' '.join(l.strip() for l in head_lines[:5])}"))
    if not counts:
        return None
    best = max(counts.values())
    min_pages = 2 if best >= 2 else 1
    ids = [ident for ident, n in counts.items() if n >= min_pages]
    if ids:
        page, ev = evidence_by_id[ids[0]]
        return Observation(CIRCULAR_FIELD, ids, PRINTED, page, ev)  # type: ignore[arg-type]
    return None


def _observe_circular(pages: Mapping[int, str]) -> Observation | None:
    for number in sorted(pages):
        lines = str(pages[number]).splitlines()
        for i, line in enumerate(lines):
            text = fold(line)
            if len(text) > 90 or ("toan" not in text and "todn" not in text):
                continue
            if not any(anchor_in(text, h) for h in _REGIME_HEADINGS):
                continue
            # The paragraph may continue onto the next page.
            following = lines + _continuation(pages, number)
            ids = _section_ids(following, i, page_break_at=len(lines))
            if ids:
                return Observation(CIRCULAR_FIELD, ids, PRINTED, number, f"p{number}: {line.strip()}")  # type: ignore[arg-type]
    return _form_header_circulars(pages)


def _continuation(pages: Mapping[int, str], number: int) -> list[str]:
    nxt = pages.get(number + 1)
    return str(nxt).splitlines() if nxt else []


# --------------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------------

def observe_note_field(pages: Mapping[int, str], *, field_name: str, period: str,
                       family: str | None) -> Observation | None:
    """Literal value of one note field printed in one filing, or ``None`` when not observed.

    ``family`` (``DN`` / ``CTCK`` / ``TCTD`` / ``None``) is accepted for interface symmetry with
    the statement-line observer; the note vocabulary used here is shared by all form families.
    """
    del family  # note labels are common to every printed form family
    window = period_window(period)
    if field_name in SHARE_FIELDS:
        return _observe_shares(pages, field_name, window)
    if field_name == DIVIDEND_FIELD:
        return _observe_dividend(pages, window)
    if field_name == CIRCULAR_FIELD:
        return _observe_circular(pages)
    return None
