"""Offline DN statement observer. None represents UNKNOWN to the Golden runner."""
from __future__ import annotations

import re

from . import statement_line_observations as base

TARGETS = {"total_equity", "net_revenue", "npat", "cfo"}
FORM = {"BS": "1", "IS": "2", "CF": "3"}
YEAR = re.compile(r"(?:\d{1,2}[./-]\d{1,2}[./-])?(20\d{2})$")


def cash_flow_method(text):
    head = base.fold(" ".join(text.splitlines()[:25]))
    direct = bool(re.search(r"\btruc tiep\b|tien thu tu ban hang", head))
    indirect = bool(re.search(r"\bgian tiep\b|dieu chinh cho cac khoan|loi nhuan truoc thue"
                              r"|truoc thue.{0,100}khau hao", head))
    if direct == indirect:
        return "UNKNOWN"
    return "DIRECT" if direct else "INDIRECT"


def _eligible(text, statement, kind, period):
    head = base.fold(" ".join(text.splitlines()[:20]))
    forms = re.findall(r"b\s*0([1-5])[a-z]?\s*[-/–—−]\s*(dn|ctck|tctd)", head)
    if any(pair != (FORM[statement], "dn") for pair in forms):
        return False
    if not any(base.anchor_in(head, title) for title in base.STATEMENT_TITLES[statement]):
        return False
    if statement == "CF" and cash_flow_method(text) == "UNKNOWN":
        return False
    if statement == "BS":
        if kind != base.PERIOD_INSTANT:
            return False
        dates = re.findall(r"\b(?:30|31)[./-](\d{1,2})[./-](20\d{2})\b", head)
        month = 6 if period.startswith("H1") else 12 if period.startswith("FY") else None
        if month and dates and (month, period[-4:]) not in {(int(m), y) for m, y in dates}:
            return False
    elif kind == base.PERIOD_ANNUAL:
        if re.search(r"\bquy\b|\b(sau|chin|6|9) thang\b|luy ke", head):
            return False
    elif kind == base.PERIOD_YEAR_TO_DATE:
        marker = r"(sau|6) thang|30[./-]0?6" if period.startswith("H1") else r"(chin|9) thang|luy ke|tu dau nam|30[./-]0?9"
        if not re.search(marker, head):
            return False
    elif kind != base.PERIOD_QUARTER or "quy" not in head:
        return False
    years = re.findall(r"\b20\d{2}\b", head)
    return (period[-4:] in years if period else bool(years or "nam nay" in head or "cuoi ky" in head))


def _bands(tokens):
    """Reassemble words split across TSV blocks using vertical centers."""
    def center(t):
        return (t["top"] + t["bottom"]) / 2

    rows = []
    for token in sorted(tokens, key=center):
        if not rows or center(token) - center(rows[-1][0]) > (token["bottom"] - token["top"]) * .55:
            rows.append([])
        rows[-1].append(token)
    return [sorted(row, key=lambda t: t["x0"]) for row in rows]


def _positioned(tokens, spec, year):
    """Return (has explicit paired columns, unambiguous cell or None)."""
    headers = []
    hits = []
    for row in _bands(tokens):
        words = [t["text"] for t in row]
        years = [(t, int(m[1])) for t in row if (m := YEAR.fullmatch(t["text"]))]
        folded = [base.fold(w) for w in words]
        if not years and "truoc" in folded and "nay" in folded and folded.index("truoc") < folded.index("nay"):
            years = [(row[folded.index("truoc")], year - 1), (row[folded.index("nay")], year)]
        if len(years) >= 2:
            headers.append(years)
            continue
        label = base.fold(" ".join(words))
        if not headers or not any(code in words for code in spec.codes):
            continue
        if spec.anchors[0] not in label or any(x in label for x in spec.excludes):
            continue
        pair = headers[-1]
        if (spec.statement == "BS" and len(pair) == 2 and all(y == year for _, y in pair)
                and re.match(r"0?1[./-]0?1[./-]", pair[1][0]["text"])
                and re.match(r"(?:30|31)[./-]", pair[0][0]["text"])):
            return False, None
        if len(pair) != 2 or {y for _, y in pair} != {year, year - 1}:
            return True, None
        gap = pair[1][0]["x1"] - pair[0][0]["x1"]
        if gap <= 0:
            return True, None
        cells = {}
        for header, y in pair:
            nearby = [t["text"] for t in row if abs(t["x1"] - header["x1"]) < gap * .32]
            if len(nearby) != 1 or nearby[0] in spec.codes:
                return True, None
            word = nearby[0]
            if word.startswith("(") != word.endswith(")"):
                return True, None
            cells[y] = base.PRINTED_DASH if base.is_dash(word) else base.parse_amount(word)
            if cells[y] is None:
                return True, None
        hits.append((cells[year], " ".join(words)))
    inverted = any(len(pair) == 2 and pair[0][1] < pair[1][1] for pair in headers)
    return inverted or bool(hits), hits[0] if len(hits) == 1 else None


def observe_statement_field(pages, *, field_name, period_kind, family, statement_pages=None,
                            positioned=None, period=""):
    query = dict(field_name=field_name, period_kind=period_kind, family=family)
    if family != base.FORM_CORPORATE or field_name not in TARGETS:
        return base.observe_statement_field(pages, **query, statement_pages=statement_pages)
    spec = base.LINE_SPECS[family][field_name]
    candidates = (statement_pages or base.classify_statement_pages(pages))[spec.statement]
    eligible = {n: pages[n] for n in candidates if _eligible(pages[n], spec.statement, period_kind, period)}
    if not eligible:
        return None
    if any(not base._separate_statement_page(t) for t in eligible.values()):
        eligible = {n: t for n, t in eligible.items() if not base._separate_statement_page(t)}
    observations = []
    for n, text in eligible.items():
        scale = base.page_unit_scale(text)
        if scale is None:
            continue
        annual_pair = period_kind in (base.PERIOD_INSTANT, base.PERIOD_ANNUAL) or period.startswith("H1")
        if annual_pair and positioned and n in positioned:
            years = re.findall(r"\b20\d{2}\b", base.fold(text))
            year = int(period[-4:]) if period else max(map(int, years), default=0)
            explicit, hit = _positioned(base.ocr_page_tokens(positioned[n]), spec, year)
            if explicit:
                if hit:
                    value, evidence = hit
                    dash = value == base.PRINTED_DASH
                    observations.append(base.Observation(field_name, None if dash else str(value * scale),
                                                         base.PRINTED_DASH if dash else base.PRINTED,
                                                         n, evidence, scale))
                continue
        # Never apply current-first positional reading to a reversed native pair.
        if annual_pair and any(
                re.search(r"(?:nam|ky) truoc.*(?:nam|ky) nay", base.fold(line))
                or (len(ys := re.findall(r"\b20\d{2}\b", line)) == 2 and ys[0] < ys[1])
                for line in text.splitlines()[:20]):
            continue
        if period.startswith("H1") and spec.statement == "IS":
            # Six-month two-column IS uses the same current/comparative pair as FY.
            if "quy" in base.fold(" ".join(text.splitlines()[:20])):
                continue
            query["period_kind"] = base.PERIOD_ANNUAL
        observed = base.observe_statement_field({n: text}, **query, statement_pages={spec.statement: [n]})
        if observed:
            observations.append(observed)
    return observations[0] if len(observations) == 1 else None
