"""Offline text-layer income extraction. Research candidates, never admission or PIT.

Only explicitly supported printed layouts are accepted. A readable number beside an
unreadable label/header is not a fact. No OCR repair, ticker-specific rules or units
inferred from magnitude are used here. PDF dependency is lazy for arithmetic users.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

EXTRACTOR_VERSION = "official-income-bridge/1.0.0"
TIER = "OFFICIAL_DOCUMENT_DETERMINISTIC_EXTRACT_RESEARCH"
METHOD = "OFFICIAL_FY_PLUS_9M_BRIDGE"
TICKERS = tuple("ACB BID CTG DGC FPT GAS GEX GVR HDB HPG KBC MBB MSN MWG NVL PAN PNJ POW PVD REE SSI TCB VCB VCG VHM VIC VNM VPB VRE".split())


class NeedsSecondReader(ValueError):
    """The printed semantic/geometry contract could not be read unambiguously."""


def fold(text: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
                            if not unicodedata.combining(c)).split())


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_unit(header: str) -> dict:
    """Read only the statement header, never notes or document metadata."""
    # "hoạt động" is not a monetary unit. Only an explicit unit line or a
    # header row consisting entirely of currency/unit tokens may establish it.
    unit_token = r"(?:(?:nghin|ngan|trieu|thousand|million)\s+)?(?:vnd|dong)"
    unit_lines = []
    for line in header.splitlines():
        n = fold(line)
        if "don vi" in n:
            unit_lines.append(n.split("don vi", 1)[1])
        elif re.fullmatch(r"(?:" + unit_token + r"\s*)+", n):
            unit_lines.append(n)
    n = " ".join(unit_lines)
    units = set()
    for match in re.finditer(r"(?:(nghin|ngan|trieu|thousand|million)\s+)?(?:vnd|dong)\b", n):
        scale = {None: 1, "nghin": 1000, "ngan": 1000, "thousand": 1000,
                 "trieu": 1000000, "million": 1000000}[match[1]]
        units.add(scale)
    if len(units) != 1:
        raise NeedsSecondReader("UNIT_MISSING_OR_AMBIGUOUS")
    return {"currency": "VND", "scale": units.pop(), "header_raw_text": header}


def parse_integer(raw: str) -> int:
    raw = raw.strip()
    if raw in {"-", "–", "—"}:
        return 0  # explicit printed nil, never an absent cell
    if not re.fullmatch(r"(?:-?\d+|-?\d{1,3}(?:[.]\d{3})+|-?\d{1,3}(?:[,]\d{3})+|\(\d+\)|\(\d{1,3}(?:[.]\d{3})+\)|\(\d{1,3}(?:[,]\d{3})+\))", raw):
        raise NeedsSecondReader("GARBLED_OR_UNSUPPORTED_NUMBER:" + raw)
    negative = raw.startswith("(")
    value = int(raw.strip("()").replace(".", "").replace(",", ""))
    return -value if negative else value


def _row(lines: list[str], code: str, phrase: str, count: int) -> tuple[str, str, list[str]]:
    matches = [line for line in lines if re.search(r"(?<!\w)" + re.escape(code) + r"(?!\w)", line)
               and phrase in fold(line)]
    if len(matches) != 1:
        raise NeedsSecondReader("LINE_MISSING_OR_AMBIGUOUS:" + code)
    line = matches[0]
    # PyMuPDF sort=True retains horizontal whitespace. End-of-row cells must be
    # separate; embedded OCR spaces, footnotes or missing columns are rejected.
    fields = re.split(r"\s{2,}|\t+", line.strip())
    if len(fields) < count + 1:
        raise NeedsSecondReader("COLUMN_GEOMETRY:" + code)
    raw = fields[-count:]
    for value in raw:
        parse_integer(value)
    label = " ".join(fields[:-count])
    if phrase not in fold(label) or not re.search(r"(?<!\w)" + re.escape(code) + r"(?!\w)", label):
        raise NeedsSecondReader("COLUMN_GEOMETRY:" + code)
    return line, label, raw


def _column_headers(header: str, year: int, period: str) -> list[dict]:
    n = fold(header)
    starts = re.findall(r"tu ngay\s+(\d{1,2})[/.-](\d{1,2})[/.-](20\d{2})", n)
    if any((int(day), int(month), int(y)) != (1, 1, year) for day, month, y in starts):
        raise NeedsSecondReader("ERR_NONSTANDARD_PERIOD_LENGTH")
    # Explicit calendar-period support only. Neither filenames nor report metadata
    # can establish a fiscal window, scope, or numeric column order.
    if period == "Q3":
        if not ("luy ke" in n and ("quy iii" in n or "quy 3" in n)):
            raise NeedsSecondReader("Q3_YTD_AND_STANDALONE_HEADERS_REQUIRED")
        group_lines = [fold(line) for line in header.splitlines() if "luy ke" in fold(line)]
        if len(group_lines) != 1 or not re.search(r"quy (?:iii|3).*luy ke", group_lines[0]):
            raise NeedsSecondReader("COLUMN_GROUP_ORDER_AMBIGUOUS")
        labels = re.findall(r"nam\s+(20\d{2}|nay|truoc)", n)
        expected = [str(year), str(year - 1)] * 2
        if labels[-4:] not in (expected, ["nay", "truoc"] * 2):
            raise NeedsSecondReader("COLUMN_YEAR_ORDER_AMBIGUOUS")
        if str(year) not in n or not (re.search(r"30\s*[/.-]\s*0?9", n) or "9 thang" in n or "09 thang" in n or f"quy iii nam {year}" in n):
            raise NeedsSecondReader("ERR_NONSTANDARD_PERIOD_LENGTH")
        keys = [("quarter_current", year, "QUARTER"), ("quarter_prior", year - 1, "QUARTER"),
                ("ytd_current", year, "9M_YTD"), ("ytd_prior", year - 1, "9M_YTD")]
    else:
        if "luy ke" in n or "quy iii" in n:
            raise NeedsSecondReader("ERR_NONSTANDARD_PERIOD_LENGTH")
        if period == "FY":
            if not (re.search(r"31\s*[/.-]\s*12", n) or f"nam {year}" in n):
                raise NeedsSecondReader("FY_HEADER_REQUIRED")
            basis = "FY"
        elif period == "H1":
            if not ("6 thang" in n or "06 thang" in n or re.search(r"30\s*[/.-]\s*0?6", n)):
                raise NeedsSecondReader("H1_HEADER_REQUIRED")
            basis = "6M_YTD"
        else:
            raise NeedsSecondReader("UNSUPPORTED_PERIOD")
        labels = re.findall(r"nam\s+(20\d{2}|nay|truoc)", n)
        if str(year) not in n or labels[-2:] not in ([str(year), str(year - 1)], ["nay", "truoc"]):
            raise NeedsSecondReader("COLUMN_YEAR_ORDER_AMBIGUOUS")
        keys = [("ytd_current", year, basis), ("ytd_prior", year - 1, basis)]
    return [{"key": key, "year": y, "period_basis": basis, "column_index": i,
             "column_header": header} for i, (key, y, basis) in enumerate(keys)]


def extract_page_text(text: str, *, year: int, period: str, document_sha256: str,
                      page: int = 1) -> dict:
    """Parse one complete statement page; pure function used by synthetic tests.

    Unsupported split-page tables and multi-line row labels deliberately require a
    second reader rather than stitching unrelated numeric rows together.
    """
    try:
        lines = text.splitlines()
        n = fold(text)
        if "ket qua" not in n or "hop nhat" not in n:
            raise NeedsSecondReader("CONSOLIDATED_INCOME_STATEMENT_HEADER_REQUIRED")
        title_lines = [fold(line) for line in lines if "ket qua" in fold(line)]
        if not any("hop nhat" in line for line in title_lines) or any("rieng" in line for line in title_lines):
            raise NeedsSecondReader("CONSOLIDATED_INCOME_STATEMENT_HEADER_REQUIRED")
        # Stop header before the first data row, including statements with Roman codes.
        start = next((i for i, line in enumerate(lines) if re.match(r"\s*(?:0[1-9]|I[. ]|1[. ])\s*", line)
                      and len(re.findall(r"\d[.,]\d{3}", line)) >= 2), None)
        if start is None:
            raise NeedsSecondReader("TABLE_HEADER_BOUNDARY_UNKNOWN")
        header = "\n".join(lines[:start])
        unit = parse_unit(header)
        columns = _column_headers(header, year, period)
        count = len(columns)
        if "ctck" in n or ("chung khoan" in n and re.search(r"\b203\b", n)):
            family = "SECURITIES"
            specs = [("200", "loi nhuan sau thue", "total_pat"),
                     ("203", "khong kiem soat", "nci")]
        elif "tctd" in n or ("ngan hang" in n and "thu nhap lai" in n):
            family = "BANK"
            parent = [line for line in lines if "loi nhuan sau thue" in fold(line)
                      and "ngan hang me" in fold(line)]
            if parent:
                if len(parent) != 1:
                    raise NeedsSecondReader("BANK_PARENT_LINE_AMBIGUOUS")
                code = re.match(r"\s*([IVX]+|\d+)[.]?\s", parent[0])
                if not code:
                    raise NeedsSecondReader("BANK_PRINTED_LINE_CODE_REQUIRED")
                specs = [(code[1], "ngan hang me", "parent_pat")]
                if any(re.match(r"\s*XIII[.\s]", line) or re.match(r"\s*XIV[.\s]", line) for line in lines):
                    specs += [("XIII", "loi nhuan sau thue", "total_pat"),
                              ("XIV", "khong kiem soat", "nci")]
            else:
                specs = [("XIII", "loi nhuan sau thue", "total_pat"),
                         ("XIV", "khong kiem soat", "nci")]
        elif ("b02" in n.replace(" ", "") or "doanh thu" in n) and "cong ty me" in n:
            family = "CORPORATE"
            specs = [("61", "loi nhuan sau thue", "parent_pat")]
            if any(re.match(r"\s*(?:60|62)\s", line) for line in lines):
                specs += [("60", "loi nhuan sau thue", "total_pat"),
                          ("62", "khong kiem soat", "nci")]
        else:
            raise NeedsSecondReader("STATEMENT_FAMILY_UNKNOWN")
        cells = []
        values = {}
        for code, phrase, metric in specs:
            line, label, raw_values = _row(lines, code, phrase, count)
            if metric == "parent_pat" and family == "CORPORATE" and "cong ty me" not in fold(label):
                raise NeedsSecondReader("PARENT_LABEL_REQUIRED")
            values[metric] = [parse_integer(v) for v in raw_values]
            for column, raw, value in zip(columns, raw_values, values[metric]):
                cells.append({"document_sha256": document_sha256, "page": page,
                              "printed_line_code": code, "label_text": label,
                              "row_raw_text": line, "raw_text": raw, "parsed_value": value,
                              "unit": unit, "scope": "Hợp nhất", "extraction_method": "TEXT_LAYER",
                              "metric": metric, **column})
        parents = values.get("parent_pat")
        if parents is None:
            parents = [a - b for a, b in zip(values["total_pat"], values["nci"])]
        failures = []
        if "total_pat" in values and "nci" in values:
            # Inputs in the same printed unit: at most one unit of rounding residual
            # for the sum of two independently rounded allocation components.
            for column, total, parent, nci in zip(columns, values["total_pat"], parents, values["nci"]):
                if abs(total - parent - nci) > (1 if unit["scale"] > 1 else 0):
                    failures.append("PAT_ALLOCATION_IDENTITY:" + column["key"])
        return {"status": "BLOCKED" if failures else "EXTRACTED", "reasons": failures,
                "family": family, "unit": unit, "cells": cells,
                "parent_pat": {column["key"]: value * unit["scale"] for column, value in zip(columns, parents)},
                "parent_method": "DIRECT_PRINTED_PARENT" if "parent_pat" in values else "TOTAL_PAT_MINUS_NCI",
                "document_sha256": document_sha256, "page": page, "year": year, "period": period}
    except NeedsSecondReader as exc:
        return {"status": "NEEDS_SECOND_READER", "reasons": [str(exc)], "cells": [],
                "parent_pat": {}, "document_sha256": document_sha256, "page": page,
                "year": year, "period": period}


def bridge_profit(fy: int | None, current_ytd: int | None, prior_ytd: int | None,
                  *, standard_period: bool = True) -> dict:
    if not standard_period:
        return {"status": "BLOCKED", "ttm_parent_profit_vnd": None, "reasons": ["ERR_NONSTANDARD_PERIOD_LENGTH"]}
    if any(v is None for v in (fy, current_ytd, prior_ytd)):
        return {"status": "BLOCKED", "ttm_parent_profit_vnd": None, "reasons": ["ERR_GAP_QUARTER"]}
    return {"status": "READY_RESEARCH", "ttm_parent_profit_vnd": fy + current_ytd - prior_ytd, "reasons": []}


def annual_profit(fy: int | None) -> dict:
    """At fiscal year-end, the audited full-year numerator is already TTM (T2)."""
    return {"status": "READY_RESEARCH" if fy is not None else "BLOCKED",
            "ttm_parent_profit_vnd": fy, "reasons": [] if fy is not None else ["AUDITED_FY_REQUIRED"],
            "method": "OFFICIAL_AUDITED_FY"}


def _render_handoff(doc, pages: list[int], scratch: Path, digest: str) -> dict:
    """Render exact candidate pages or a labelled front-matter contact sheet.

    No income page is asserted for scans. The reader can request any other page
    with the CLI's --render-document/--render-page options, without OCR or network.
    """
    from PIL import Image, ImageDraw
    directory = scratch / "images" / digest
    directory.mkdir(parents=True, exist_ok=True)
    if pages:
        paths = []
        for index in pages:
            target = directory / f"page-{index + 1}.png"
            if not target.exists():
                doc[index].get_pixmap(dpi=110).save(target)
            paths.append(target.relative_to(scratch).as_posix())
        return {"page_image_paths": paths, "image_kind": "CANDIDATE_PAGES"}
    target = directory / "front-16-contact-sheet.png"
    if not target.exists():
        sheet = Image.new("RGB", (1000, 4 * 360), "#dddddd")
        draw = ImageDraw.Draw(sheet)
        for i in range(min(16, len(doc))):
            pix = doc[i].get_pixmap(dpi=25, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            img.thumbnail((244, 330))
            x, y = (i % 4) * 250, (i // 4) * 360
            sheet.paste(img, (x, y + 22))
            draw.text((x + 5, y + 4), f"PDF page {i + 1}", fill="black")
        sheet.save(target)
    return {"page_image_paths": [target.relative_to(scratch).as_posix()],
            "image_kind": "CONTACT_SHEET_PAGE_LOCATION_UNRESOLVED",
            "rendered_pages": list(range(1, min(16, len(doc)) + 1)),
            "unrendered_pages": list(range(17, len(doc) + 1))}


def extract_document(path: Path, *, year: int, period: str, scratch: Path) -> dict:
    import pymupdf
    digest = sha256(path)
    with pymupdf.open(path) as doc:
        candidates, loose, extracted = [], [], []
        text_pages = 0
        for i, page in enumerate(doc):
            text = page.get_text(sort=True)
            text_pages += bool(text.strip())
            n = fold(text)
            # No notes or narrative pages: require table codes as well as a title.
            numeric_codes = bool(re.search(r"(?m)(?<!\S)61\s", text) and re.search(r"(?m)(?<!\S)62\s", text))
            if numeric_codes:
                loose.append(i)
            if ("ket qua" in n and (numeric_codes or "tctd" in n or "ctck" in n)):
                candidates.append(i)
                result = extract_page_text(text, year=year, period=period, document_sha256=digest, page=i + 1)
                extracted.append(result)
        successes = [r for r in extracted if r["status"] != "NEEDS_SECOND_READER"]
        if len(successes) == 1:
            result = successes[0]
        else:
            result = {"status": "NEEDS_SECOND_READER", "reasons": [
                "MULTIPLE_STATEMENT_TABLES" if len(successes) > 1 else
                "TEXT_LAYER_MISSING" if text_pages <= 2 else "TEXT_LAYER_GARBLED_OR_LAYOUT_UNSUPPORTED"],
                "cells": [], "parent_pat": {}, "document_sha256": digest, "year": year, "period": period,
                "candidate_failures": [{"page": r["page"], "reasons": r["reasons"]} for r in extracted]}
        result.update({"document_file": path.name, "page_count": len(doc), "text_page_count": text_pages})
        if result["status"] == "NEEDS_SECOND_READER":
            result.update(_render_handoff(doc, candidates or loose, scratch, digest))
        return result


def cross_check(ticker: str, reports: dict[str, dict], *, year: int) -> dict:
    """Latest Q3 comparative wins. Missing checks are explicit, never passing.

    H1 + Q3 = 9M is an independent identity across filings (possible revisions
    block until reconciled). FY-9M is an implied Q4, not an independent proof.
    No profitability/sign/growth threshold is invented as an accounting identity.
    """
    fy_key, old_q3, new_q3 = str(year - 1), f"{year - 1}-Q3", f"{year}-Q3"
    reasons, checks = [], []
    def values(key):
        report = reports.get(key, {})
        return report.get("parent_pat", {}) if report.get("status") == "EXTRACTED" else {}
    fy, old, new = values(fy_key), values(old_q3), values(new_q3)
    for key in (fy_key, old_q3, new_q3, f"{year - 1}-H1", f"{year}-H1"):
        report = reports.get(key)
        if report is None or report.get("status") != "EXTRACTED":
            reasons.append(key + ":" + ("MISSING_DOCUMENT" if report is None else ",".join(report["reasons"])))
    restated = None
    if old and new:
        delta = new["ytd_prior"] - old["ytd_current"]
        restated = delta != 0
        checks.append({"check": "9M_PRIOR_VINTAGE", "status": "RESTATED" if restated else "MATCH",
                       "original_vnd": old["ytd_current"], "latest_vnd": new["ytd_prior"], "delta_vnd": delta,
                       "selected_document": new_q3, "selected_column": "ytd_prior"})
    else:
        checks.append({"check": "9M_PRIOR_VINTAGE", "status": "UNAVAILABLE"})
    if new:
        latest_half = values(f"{year}-H1")
        if latest_half and "quarter_prior" in new:
            residual = new["ytd_prior"] - latest_half["ytd_prior"] - new["quarter_prior"]
            scale = max(reports[f"{year}-H1"]["unit"]["scale"], reports[new_q3]["unit"]["scale"])
            bound = scale if scale > 1 else 0
            checks.append({"check": f"{year - 1}_LATEST_COMPARATIVE_H1_PLUS_Q3_EQUALS_9M",
                           "status": "PASS" if abs(residual) <= bound else "FAIL",
                           "residual_vnd": residual, "rounding_bound_vnd": bound})
            if abs(residual) > bound:
                reasons.append(f"{year - 1}:LATEST_COMPARATIVE_H1_Q3_IDENTITY_FAILED_RECONCILE_VINTAGES")
        else:
            checks.append({"check": f"{year - 1}_LATEST_COMPARATIVE_H1_PLUS_Q3_EQUALS_9M", "status": "UNAVAILABLE"})
    for y, q3, column in ((year - 1, old, "quarter_current"), (year, new, "quarter_current")):
        half = values(f"{y}-H1")
        if half and q3:
            residual = q3["ytd_current"] - half["ytd_current"] - q3[column]
            scale = max(reports[f"{y}-H1"]["unit"]["scale"], reports[f"{y}-Q3"]["unit"]["scale"])
            passed = abs(residual) <= (scale if scale > 1 else 0)
            checks.append({"check": f"{y}_H1_PLUS_Q3_EQUALS_9M", "status": "PASS" if passed else "FAIL",
                           "residual_vnd": residual, "rounding_bound_vnd": scale if scale > 1 else 0})
            if not passed:
                reasons.append(f"{y}:H1_Q3_YTD_IDENTITY_FAILED_RECONCILE_VINTAGES")
        else:
            checks.append({"check": f"{y}_H1_PLUS_Q3_EQUALS_9M", "status": "UNAVAILABLE"})
    if fy and new:
        q4 = fy["ytd_current"] - new["ytd_prior"]
        checks.append({"check": "FY_MINUS_LATEST_9M_IMPLIED_Q4", "status": "SANITY_ONLY",
                       "implied_q4_vnd": q4, "fy_vnd": fy["ytd_current"], "nine_months_vnd": new["ytd_prior"],
                       "plausibility": "UNASSESSED_NO_INDEPENDENT_Q4",
                       "limitation": "An implied remainder is tautological; losses and seasonality are allowed."})
    else:
        checks.append({"check": "FY_MINUS_LATEST_9M_IMPLIED_Q4", "status": "UNAVAILABLE"})
    if fy and old:
        checks.append({"check": "FY_MINUS_ORIGINAL_Q3_9M_IMPLIED_Q4", "status": "SANITY_ONLY",
                       "implied_q4_vnd": fy["ytd_current"] - old["ytd_current"],
                       "fy_vnd": fy["ytd_current"], "nine_months_vnd": old["ytd_current"],
                       "plausibility": "UNASSESSED_NO_INDEPENDENT_Q4"})
    else:
        checks.append({"check": "FY_MINUS_ORIGINAL_Q3_9M_IMPLIED_Q4", "status": "UNAVAILABLE"})
    result = bridge_profit(fy.get("ytd_current"), new.get("ytd_current"), new.get("ytd_prior"))
    reasons.extend(result["reasons"])
    if reasons:
        result.update(status="BLOCKED", ttm_parent_profit_vnd=None, reasons=reasons)
    families = {r["family"] for r in reports.values() if r.get("status") == "EXTRACTED"}
    if len(families) > 1:
        result.update(status="BLOCKED", ttm_parent_profit_vnd=None)
        result["reasons"].append("INCONSISTENT_STATEMENT_FAMILY")
    return {"ticker": ticker, "target_period": f"{year}-Q3", **result, "restated": restated,
            "checks": checks, "tier": TIER, "method": METHOD, "authority": "NOT_ADMITTED",
            "pit": False, "is_actionable": False, "extractor_version": EXTRACTOR_VERSION,
            "reports": reports}


def read_fetch_log(path: Path) -> dict:
    records = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 6 and parts[0] == "OK":
            _, ticker, period, size, digest, url = parts
            if re.fullmatch(r"[0-9a-f]{64}", digest):
                key = f"{ticker}_{period}.pdf"
                record = {"source_url": url, "retrieval_host": urlsplit(url).hostname,
                          "retained_bytes": int(size), "retained_sha256": digest,
                          "document_role": "ATTACHMENT", "source_class": "OFFICIAL_ISSUER_DOCUMENT",
                          "retrieval_route": "MIRROR_HOST", "rights": "LOCAL_TASK_ONLY_NO_DISTRIBUTION_GRANT"}
                if key in records and records[key] != record:
                    raise ValueError("Conflicting fetch log provenance: " + key)
                records[key] = record
    return records


def _write_content_addressed(path: Path, data: bytes) -> None:
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("Content address collision: " + str(path))
    else:
        path.write_bytes(data)


def run_batch(input_dir: Path, output_dir: Path, *, year: int = 2026,
              tickers: tuple[str, ...] = TICKERS, annual_year: int | None = None) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    log_path = input_dir / "fetch_log.txt"
    provenance = read_fetch_log(log_path)
    rows, documents = [], []
    periods = (str(annual_year),) if annual_year is not None else (
        str(year - 1), f"{year - 1}-H1", f"{year}-H1", f"{year - 1}-Q3", f"{year}-Q3")
    for ticker in tickers:
        reports = {}
        for key in periods:
            path = input_dir / f"{ticker}_{key}.pdf"
            if not path.is_file():
                continue
            source = provenance.get(path.name)
            digest = sha256(path)
            if source is None or source["retained_sha256"] != digest or source["retained_bytes"] != path.stat().st_size:
                result = {"status": "BLOCKED", "reasons": ["FETCH_LOG_PROVENANCE_MISMATCH"],
                          "cells": [], "parent_pat": {}, "document_sha256": digest, "document_file": path.name}
            else:
                report_year = int(key[:4])
                period = key[5:] if "-" in key else "FY"
                result = extract_document(path, year=report_year, period=period, scratch=output_dir)
                result["provenance"] = source
                result["assurance_basis"] = "TASK_RETAINED_INPUT_CLASSIFICATION"
                result["assurance"] = "AUDITED" if period == "FY" and "kiemtoan" in source["source_url"].lower() else (
                    "REVIEWED" if "soatxet" in source["source_url"].lower() else "QUARTERLY")
                if period == "FY" and result["assurance"] != "AUDITED":
                    result["status"] = "BLOCKED"
                    result["reasons"].append("AUDITED_FY_PROVENANCE_REQUIRED")
            reports[key] = result
            documents.append({"file": path.name, "sha256": digest, "status": result["status"]})
        if annual_year is None:
            rows.append(cross_check(ticker, reports, year=year))
        else:
            report = reports.get(str(annual_year), {})
            value = report.get("parent_pat", {}).get("ytd_current") if report.get("status") == "EXTRACTED" else None
            annual = annual_profit(value)
            if value is None:
                annual["reasons"].extend(report.get("reasons", ["MISSING_DOCUMENT"]))
            rows.append({"ticker": ticker, "target_period": f"{annual_year}-FY", **annual,
                         "tier": TIER, "authority": "NOT_ADMITTED", "pit": False, "is_actionable": False,
                         "extractor_version": EXTRACTOR_VERSION, "reports": reports, "checks": [
                             {"check": "AUDITED_FY_IS_TTM", "status": "PASS" if value is not None else "UNAVAILABLE"}]})
    payload = b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8") for row in rows)
    digest = hashlib.sha256(payload).hexdigest()
    _write_content_addressed(output_dir / f"rows-{digest}.jsonl", payload)
    manifest = {"schema": "official_income_bridge_manifest/v1", "rows_sha256": digest,
                "rows_file": f"rows-{digest}.jsonl", "row_count": len(rows), "input_documents": documents,
                "fetch_log_sha256": sha256(log_path), "extractor_version": EXTRACTOR_VERSION,
                "extractor_source_sha256": sha256(Path(__file__)), "tier": TIER,
                "method": METHOD if annual_year is None else "OFFICIAL_AUDITED_FY",
                "target_period": f"{year}-Q3" if annual_year is None else f"{annual_year}-FY", "authority": "NOT_ADMITTED", "pit": False,
                "source_class_basis": "Issuer-document classification supplied by task; mirror provenance retained; no independent issuer-route qualification."}
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    _write_content_addressed(output_dir / f"manifest-{hashlib.sha256(manifest_bytes).hexdigest()}.json", manifest_bytes)
    (output_dir / "manifest.json").write_bytes(manifest_bytes)
    table = ["| Ticker | TTM parent profit (VND) | Status | Reasons |", "|---|---:|---|---|"]
    for row in rows:
        table.append(f"| {row['ticker']} | {row['ttm_parent_profit_vnd'] if row['ttm_parent_profit_vnd'] is not None else 'NULL'} | {row['status']} | {'; '.join(row['reasons']) or 'All required identities passed'} |")
    (output_dir / "coverage.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    return manifest
