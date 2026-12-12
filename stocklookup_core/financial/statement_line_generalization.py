"""Offline DN statement observer. None represents UNKNOWN to the Golden runner."""
from __future__ import annotations

import re

from . import statement_line_observations as base

TARGETS = {"total_equity", "net_revenue", "npat", "cfo"}
FORM = {"BS": "1", "IS": "2", "CF": "3"}
YEAR = re.compile(r"(?:\d{1,2}[./-]\d{1,2}[./-])?(20\d{2})$")
_FORM_CODE = re.compile(
    r"\bb\s*[0o]\s*([1-5])\s*[a-z]?\s*[-/‐‑‒–—−]+\s*"
    r"(d\s*n|c\s*t\s*c\s*k|t\s*c\s*t\s*d)\b"
)
_TOTALS = {
    "BS": ("100", "200", "270", "300", "400", "440"),
    "IS": ("10", "20", "30", "50", "60"),
    "CF": ("20", "30", "40", "50"),
}


def _forms(text):
    return {(number, family.replace(" ", "").upper())
            for number, family in _FORM_CODE.findall(text)}


def _titles(head):
    # Scope and interim qualifiers can occur before or after the statement name.
    return {kind for kind in FORM if any(title in head for title in base.STATEMENT_TITLES[kind])}


def _structured(text, statement):
    """Require ordered totals on distinct lines, ignoring amounts and formulas."""
    codes = _TOTALS[statement]
    seen = []
    for line in text.splitlines():
        row = re.sub(r"\([^()]*=[^()]*\)", "", base.fold(line))
        tokens = {word.strip("|,;:") for word in row.split()}
        matches = tokens.intersection(codes)
        if len(matches) == 1:
            code = matches.pop()
            if not seen or codes.index(code) > codes.index(seen[-1]):
                seen.append(code)
    if statement == "IS" and not {"10", "60"}.intersection(seen):
        return False
    if statement == "CF" and "40" not in seen:
        return False
    return len(seen) >= 3


def recognize_form_family(page_texts):
    """Resolve one family per document. Never break contradictory votes by count."""
    pages = list(page_texts)
    folded = [base.fold(text) for text in pages]
    document = " ".join(folded)
    families = {family for text in folded for _, family in _forms(text)}
    families.update(family for family, labels in base._FAMILY_LABELS.items()
                    if all(label in document for label in labels))
    structured = set()
    sector_heading = False
    for text, body in zip(pages, folded):
        head = base.fold(" ".join(text.splitlines()[:20]))
        titles = _titles(head)
        printed = {number for number, family in _forms(head) if family == base.FORM_CORPORATE}
        # A contents page lists several statements, each title with its own printed code: skip it.
        if len(titles) > 1 and printed == {FORM[kind] for kind in titles}:
            continue
        if printed and (len(printed) > 1 or len(titles) > 1):
            return None
        if len(titles) != 1:
            continue
        # A bank named in a note or deposit row is not the reporting entity.
        if re.match(r"(?:ngan hang (?:tmcp|thuong mai)|cong ty (?:co phan )?chung khoan)\b", head):
            sector_heading = True
        statement = titles.pop()
        if printed and printed != {FORM[statement]}:
            return None
        if _structured(text, statement):
            structured.add(statement)
            if statement == "IS" and re.search(r"\bdoanh thu thuan (?:ve )?ban hang\b", body):
                families.add(base.FORM_CORPORATE)
    # Equity and cash-flow totals separately overlap other reporting regimes.
    if {"BS", "CF"} <= structured and not families:
        families.add(base.FORM_CORPORATE)
    if sector_heading and base.FORM_CORPORATE in families:
        return None
    return families.pop() if len(families) == 1 else None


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
    if _forms(head) - {(FORM[statement], base.FORM_CORPORATE)}:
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

    def same_row(first, token):
        distance = center(token) - center(first)
        if distance <= (token["bottom"] - token["top"]) * .55:
            return True
        # A tall comparative amount can straddle the baseline of shorter words.
        overlap = min(first["bottom"], token["bottom"]) - max(first["top"], token["top"])
        height = min(t["bottom"] - t["top"] for t in (first, token))
        return overlap >= .65 * height and distance <= .75 * height

    rows = []
    for token in sorted(tokens, key=center):
        # A short table-rule fragment can seed a band above the real row.
        if token["text"].strip() == "|":
            continue
        if not rows or not same_row(rows[-1][0], token):
            rows.append([])
        rows[-1].append(token)
    return [sorted(row, key=lambda t: t["x0"]) for row in rows]


_DECLARATION = re.compile(r"\bd\s*o\s*[nm]\s*v\s*i\s*t\s*i\s*n\s*h\b\s*[:;.]?\s*(.*)")
_PRINTED_UNIT = re.compile(r"(nghin|ngan|trieu|ty)?(vnd|dong)")


def _normalize_units(text):
    """Repair only the declaration, leaving row text and conflicting scales intact."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        folded = base.fold(line)
        match = _DECLARATION.search(folded)
        if match:
            # Keep a recognized long-form currency intact, including marginal OCR
            # marks. The page parser still checks for conflicting declarations.
            if (re.fullmatch(r"dong\s+viet\s+nam(?:\W+[a-z]{0,2})?", match[1].strip())
                    and base.unit_scale_of_line(line) == 1):
                continue
            unit = _PRINTED_UNIT.fullmatch(re.sub(r"\s+", "", match[1].strip(" .;|()")))
            if unit:
                lines[i] = folded[:match.start()] + "don vi tinh: " + " ".join(unit.groups("")).strip()
            elif match[1]:
                return None
        elif i < 15 and "_" in line:
            # OCR can attach the table rule to a printed column currency.
            cleaned = re.sub(r"(?i)(?<!\w)_+vnd_*(?!\w)", "VND", line)
            if len(re.findall(r"(?i)\bvnd\b", cleaned)) >= 2:
                lines[i] = cleaned
    return "\n".join(lines)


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


_GROUPED = r"\d{1,3}(?:[.,]\d{3})+"
_NATIVE_AMOUNT = re.compile(rf"(?:{_GROUPED}|\({_GROUPED}\))")


def _native_half_year(words, spec, year):
    """Use PDF stream order for displaced labels, x coordinates for the two amounts."""
    # PyMuPDF words are (left, top, right, bottom, text, block, line, index).
    tokens = [w[4] for w in words]
    dates = [(i, int(m[1])) for i, token in enumerate(tokens)
             if (m := re.fullmatch(r"30[./-]0?6[./-](20\d{2})", token))]
    pairs = [(i, j, a, b) for (i, a), (j, b) in zip(dates, dates[1:])
             if abs(words[i][1] - words[j][1]) <= 6]
    if len(pairs) != 1:
        return None
    left, right, current, comparative = pairs[0]
    gap = words[right][2] - words[left][2]
    if gap <= 0 or (current, comparative) != (year, year - 1):
        return None
    code, = spec.codes
    matches = []
    for i in range(right + 1, len(words) - 2):
        if tokens[i] != code:
            continue
        j = i + 1
        if re.fullmatch(r"[IVX]+\.\d+", tokens[j]):
            j += 1
        cells = words[j:j+2]
        if len(cells) != 2 or any(not _NATIVE_AMOUNT.fullmatch(w[4]) for w in cells):
            continue
        if (words[i][2] >= cells[0][0] or cells[0][2] >= cells[1][0]
                or abs(cells[0][1] - cells[1][1]) > max(w[3] - w[1] for w in cells)
                or min(w[1] for w in cells) <= words[left][1]
                or any(abs(w[2] - words[h][2]) > gap * .4 for w, h in zip(cells, (left, right)))):
            continue
        matches.append((i, j))
    if len(matches) != 1:
        return None
    i, j = matches[0]
    prefix = base.fold(" ".join(tokens[right+1:i]))
    if spec.statement == "CF":
        # A separate label column must end the operating section before investing.
        anchor = spec.anchors[0]
        if (prefix.count(anchor) != 1 or "hoat dong dau tu" not in prefix.split(anchor)[1]
                or tokens[i-3:i-2] != ["17"] or tokens[j+2:j+3] != ["21"]):
            return None
        evidence = anchor
    else:
        formula = {"10": r"10\s*=\s*01\s*-\s*02", "60": r"60\s*=\s*50\s*-\s*51\s*-\s*52"}[code]
        label = re.search(r"\b" + spec.anchors[0] + r"\b.{0,100}?\(\s*" + formula + r"\s*\)$", prefix)
        if not label or any(x in label[0] for x in spec.excludes):
            return None
        evidence = label[0]
    value, prior = map(base.parse_amount, tokens[j:j+2])
    if value is not None and prior is not None:
        return value, evidence + " " + " ".join(tokens[i:j+2])


def observe_statement_field(pages, *, field_name, period_kind, family, statement_pages=None,
                            positioned=None, period="", native_words=None):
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
        text = _normalize_units(text)
        if text is None:
            continue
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
        elif (native_words and n in native_words and period.startswith("H1/")
              and spec.statement in ("IS", "CF") and not (positioned and n in positioned)):
            hit = _native_half_year(native_words[n], spec, int(period[-4:]))
            if hit:
                value, evidence = hit
                observations.append(base.Observation(field_name, str(value * scale), base.PRINTED,
                                                     n, evidence, scale))
    return observations[0] if len(observations) == 1 else None
