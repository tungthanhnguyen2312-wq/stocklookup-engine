"""Offline, content-addressed import of Owner-downloaded Vietstock workbooks.

This module grants no official, PIT, execution or publication authority. Numeric
XML lexemes are read with Decimal: openpyxl's float conversion is not an exact
financial input. The existing normalized-long vocabulary is deliberately reused.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
import zipfile
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable
from xml.etree import ElementTree as ET

import openpyxl

from stocklookup_core.financial.structured_financial_research_input import (
    _BANK_OCF_LABELS, _FLOW_LABELS, _PERIOD_TOKENS, _SCOPE_TOKENS,
    _STOCK_LABELS, _structured_unit,
)

EXTRACTOR_VERSION = "vietstock_owner_export/1.1.0"
TIER = "PROVIDER_RESEARCH_V_OWNER"
SOURCE = "VietstockOwner"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return unicodedata.normalize("NFC", str(value)).strip()


def _fold(value: Any) -> str:
    value = unicodedata.normalize("NFD", _text(value).casefold().replace("đ", "d"))
    return " ".join("".join(c for c in value if not unicodedata.combining(c)).split())


def _label(value: Any) -> str:
    return re.sub(r"^(?:[ivx]+|\d+(?:\.\d+)*)[.\s-]+", "", _fold(value))


def _json(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _period(label: str) -> tuple[str, str, int | None]:
    token = _fold(label)
    match = re.fullmatch(r"quy\s*([1-4])\s*/\s*(\d{4})", token)
    if match:
        kind, year = "Q" + match[1], int(match[2])
        basis = "quarterly_discrete"
    else:
        match = re.fullmatch(r"(6|9)\s*thang\s*/\s*(\d{4})", token)
        if match:
            kind, basis, year = match[1] + "M", "cumulative_ytd", int(match[2])
        else:
            match = re.fullmatch(r"nam\s*/\s*(\d{4})", token)
            if not match:
                return "UNKNOWN", "UNKNOWN", None
            kind, basis, year = "FY", "cumulative_ytd", int(match[1])
    assert (kind, basis) in _PERIOD_TOKENS
    return kind, basis, year


def _unit(header: str) -> tuple[str, tuple[str, int, str] | None]:
    # Explicit spelling aliases only; never infer a monetary scale from numbers.
    token = _fold(header).replace("vn d", "vnd")
    token = token.split(":", 1)[-1].strip()
    if token in {"1 vnd", "vnd"}:
        canonical = "1 VND"
    elif token in {"1.000 vnd", "1,000 vnd", "nghin vnd", "ngan vnd"}:
        canonical = "1.000 VND"
    elif token in {"1.000.000 vnd", "1,000,000 vnd", "trieu vnd"}:
        canonical = "1.000.000 VND"
    elif token in {"usd", "1 usd"}:
        canonical = "USD"
    else:
        return header, None
    return canonical, _structured_unit(canonical)


def _family(labels: Iterable[str]) -> str:
    labels = [_fold(v) for v in labels]
    joined = "\n".join(labels)
    candidates = set()
    if any(v in joined for v in ("ngan hang me", "thu nhap lai thuan", "49/2014", "49/2024")):
        candidates.add("bank")
    if any(v in joined for v in ("doanh thu moi gioi chung khoan", "334/2016", "b02-ctck")):
        candidates.add("securities")
    if any(v in joined for v in ("doanh thu phi bao hiem", "232/2012", "bao cao tai chinh bao hiem")):
        candidates.add("insurance")
    if not candidates and any("doanh thu thuan ve ban hang va cung cap dich vu" in v for v in labels):
        candidates.add("corporate")
    return next(iter(candidates)) if len(candidates) == 1 else "UNKNOWN"


def _xml_sheets(raw: bytes) -> list[dict[str, tuple[str | None, bool]]]:
    """Read numeric lexical values and formula flags in workbook sheet order."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        relations = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {r.attrib["Id"]: r.attrib["Target"] for r in relations}
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        result = []
        for sheet in workbook.findall("s:sheets/s:sheet", NS):
            rid = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = targets[rid]
            path = target.lstrip("/") if target.startswith("/") else "xl/" + target
            cells = {}
            for cell in ET.fromstring(archive.read(path)).findall(".//s:sheetData/s:row/s:c", NS):
                val = cell.find("s:v", NS)
                numeric = cell.get("t", "n") == "n"
                cells[cell.attrib["r"]] = (val.text if numeric and val is not None else None,
                                           cell.find("s:f", NS) is not None)
            result.append(cells)
        return result


def parse_export(path: str | Path, *, expected_sha256: str | None = None) -> list[dict[str, Any]]:
    """Retain every printed line/column, including blanks and semantic unknowns."""
    raw = Path(path).read_bytes()
    digest = _sha(raw)
    if expected_sha256 is not None and expected_sha256.lower() != digest:
        raise ValueError("SOURCE_SHA256_MISMATCH")
    lexemes = _xml_sheets(raw)
    workbook = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    observations = []
    try:
        sheets = []
        for sheet in workbook:
            # Vietstock's actual sample advertises A1:J4 despite hundreds of cells.
            sheet.reset_dimensions()
            sheets.append((sheet.title, list(sheet.values)))
        family = _family([title for title, _ in sheets] +
                         [_text(row[0]) for _, rows in sheets for row in rows if row])
        headers = {
            "ma ck": "ticker", "ky/nam": "period_label", "ky-nam": "period_label",
            "trang thai hop nhat": "consolidation", "trang thai kiem toan": "audit_status",
            "cong ty kiem toan": "auditor", "y kien kiem toan": "audit_opinion",
            "ngay cong bo bao cao": "vendor_disclosure_date", "ngay ky kiem toan": "vendor_audit_sign_date",
        }
        for sheet_index, (title, rows) in enumerate(sheets):
            metadata, start, unit_headers, updated = {}, None, set(), None
            for number, row in enumerate(rows, 1):
                for cell in row:
                    text = _text(cell)
                    if _fold(text).startswith("don vi tinh:"):
                        unit_headers.add(text)
                    if _fold(text).startswith("ngay cap nhat:"):
                        updated = text.split(":", 1)[1].strip()
                if row and _fold(row[0]) in headers:
                    metadata[headers[_fold(row[0])]] = row
                if len(row) > 1 and _fold(row[1]) == "ms" and start is None:
                    start = number
            if not {"ticker", "period_label", "consolidation"} <= metadata.keys() or start is None:
                raise ValueError("MISSING_COLUMN_HEADERS:" + title)
            unit_text, unit = _unit(next(iter(unit_headers))) if len(unit_headers) == 1 else ("UNKNOWN", None)
            folded_title = _fold(title)
            statement = ("IS" if "ket qua kinh doanh" in folded_title else
                         "CF" if "luu chuyen tien te" in folded_title else
                         "BS" if any(s in folded_title for s in ("tinh hinh tai chinh", "can doi ke toan")) else "UNKNOWN")
            hierarchy = {}
            for row_number, row in enumerate(rows[start:], start + 1):
                if not row or not _text(row[0]):
                    continue
                if _fold(row[0]) == "vietstock":
                    break
                if len(row) > 1 and _fold(row[1]) == "ms":
                    continue
                # Section headings have no numeric cells and no MS; retain real
                # blank line items too, but not empty headings/footer addresses.
                if len(row) < 3:
                    continue
                item = _text(row[0])
                # Printed hierarchy distinguishes repeated children (e.g. original
                # cost under tangible/intangible assets and direct/indirect CF).
                prefix = re.match(r"^([A-Z]|[IVX]+|\d+(?:\.\d+)*|[a-z])[.\s-]+", item)
                if prefix:
                    token = prefix[1]
                    level = (1 if len(token) == 1 and token in "ABCDEFGH" else
                             2 if re.fullmatch(r"[IVX]+", token) else
                             3 + token.count(".") if token[0].isdigit() else 6)
                    hierarchy = {k: v for k, v in hierarchy.items() if k < level}
                    parent_label = " / ".join(hierarchy.values())
                    hierarchy[level] = item
                else:
                    parent_label = " / ".join(hierarchy.values())
                    # Unnumbered parents also have dash-prefixed children in
                    # CTCK cash-flow tables (company cash vs customer cash).
                    if not item.startswith("-"):
                        hierarchy = {k: v for k, v in hierarchy.items() if k < 5}
                        parent_label = " / ".join(hierarchy.values())
                        hierarchy[5] = item
                for column in range(2, len(metadata["ticker"])):
                    def meta(name: str) -> str:
                        values = metadata.get(name, ())
                        return _text(values[column]) if column < len(values) else ""
                    ticker = meta("ticker").upper()
                    if not ticker:
                        continue
                    kind, basis, year = _period(meta("period_label"))
                    coordinate = f"{openpyxl.utils.get_column_letter(column + 1)}{row_number}"
                    lexeme, formula = lexemes[sheet_index].get(coordinate, (None, False))
                    native = lexeme if lexeme is not None else _text(row[column] if column < len(row) else None)
                    value, errors = None, []
                    if formula:
                        errors.append("FORMULA_NOT_SOURCE_VALUE")
                    elif native:
                        try:
                            number = Decimal(native)
                            if not number.is_finite() or number != number.to_integral_value():
                                raise InvalidOperation
                            value = int(number)
                        except InvalidOperation:
                            errors.append("VALUE_NOT_EXACT_INTEGER")
                    if year is None:
                        errors.append("ERR_NONSTANDARD_PERIOD_LENGTH")
                    if meta("consolidation") not in _SCOPE_TOKENS:
                        errors.append("UNKNOWN_SCOPE")
                    if unit is None:
                        errors.append("UNKNOWN_UNIT")
                    if family == "UNKNOWN":
                        errors.append("UNKNOWN_STATEMENT_FAMILY")
                    if statement == "UNKNOWN":
                        errors.append("UNKNOWN_STATEMENT")
                    if not re.fullmatch(r"[A-Z0-9]{1,12}", ticker):
                        errors.append("TICKER_SHAPE")
                    item = _text(row[0])
                    observations.append({
                        "ticker": ticker, "period_label": meta("period_label"),
                        "period_kind": kind, "period_basis": basis, "period_year": year,
                        "consolidation": meta("consolidation"), "unit": unit_text,
                        "statement": statement, "statement_family": family, "item": item,
                        "parent_label": parent_label,
                        "printed_ms_code": _text(row[1]) or None, "value": value,
                        "native_text": native, "is_blank": not native and not formula,
                        "audit_status": meta("audit_status") or None, "auditor": meta("auditor") or None,
                        "audit_opinion": meta("audit_opinion") or None,
                        "vendor_disclosure_date": meta("vendor_disclosure_date") or None,
                        "vendor_publish_date": meta("vendor_disclosure_date") or None,
                        "vendor_audit_sign_date": meta("vendor_audit_sign_date") or None,
                        "vendor_data_updated": updated,
                        "source": SOURCE, "source_class": "V-OWNER",
                        # A rename/location change must not alter retained rows.
                        "source_file": "sha256:" + digest + ".xlsx", "source_sha256": digest,
                        "source_sheet": title, "source_cell": coordinate,
                        "observation_id": _sha(_json([digest, title, coordinate])),
                        "extractor_version": EXTRACTOR_VERSION, "reason_codes": errors,
                    })
    finally:
        workbook.close()
    return observations


_FAMILIES = {"corporate": "INDUSTRIAL_STATEMENT", "bank": "BANK_STATEMENT", "securities": "SECURITIES_STATEMENT"}


def _metric(row: dict[str, Any]) -> str | None:
    family = _FAMILIES.get(row["statement_family"])
    label = _label(row["item"])
    code = row.get("printed_ms_code")
    if family == "SECURITIES_STATEMENT" and row["statement"] == "IS":
        # B02-CTCK 201 is allocation to owners, NOT NPATMI. Parent
        # earnings are accounting PAT (200) less NCI (203), including funds 202.
        if code == "200" and label == "loi nhuan ke toan sau thue tndn (90-100)":
            return "group_profit_after_tax"
        if code == "203" and label == "loi nhuan thuan phan bo cho loi ich co dong khong kiem soat":
            return "noncontrolling_profit"
        if code == "201":
            return None
    if family == "BANK_STATEMENT" and row["statement"] == "BS":
        if label == "von va cac quy":
            return "total_equity"
        if label in {"loi ich co dong khong kiem soat", "loi ich cua co dong thieu so"}:
            return "noncontrolling_equity"
    if family == "SECURITIES_STATEMENT" and row["statement"] == "BS":
        if code == "410" and label == "von chu so huu":
            return "total_equity"
        if code == "418" and label == "loi ich co dong khong nam quyen kiem soat":
            return "noncontrolling_equity"
    for metric, statement, label in (*_FLOW_LABELS.get(family, ()), *_STOCK_LABELS.get(family, ())):
        if row["statement"] == statement and _label(row["item"]) == _label(label):
            return metric
    label = _label(row["item"])
    if row["statement"] == "CF" and label in {_label(v) for v in _BANK_OCF_LABELS}:
        return "operating_cash_flow"
    if row["statement"] == "BS":
        if _fold(row["item"]) == "d. von chu so huu" and family == "INDUSTRIAL_STATEMENT":
            return "total_equity"
        if label in {"tong von chu so huu", "von chu so huu thuoc chu so huu cong ty me"}:
            return "total_equity" if label == "tong von chu so huu" else "parent_equity"
        if label in {"von chu so huu thuoc co dong cong ty me", "von chu so huu cua co dong cua cong ty me"}:
            return "parent_equity"
        if label in {"loi ich co dong khong kiem soat", "loi ich cua co dong thieu so"}:
            return "noncontrolling_equity"
    if row["statement"] == "IS" and row["printed_ms_code"] == "70" and label == "lai co ban tren co phieu":
        return "reported_eps"
    if row["statement"] == "IS" and family == "BANK_STATEMENT" and label in {
        "tong loi nhuan truoc thue (ix-x)", "loi nhuan truoc thue (ix-x)",
    }:
        return "profit_before_tax"
    return None


def _quarter(row: dict[str, Any]) -> int | None:
    if row["period_year"] is None:
        return None
    suffix = row["period_kind"]
    quarter = {"6M": 2, "9M": 3, "FY": 4}.get(suffix)
    if suffix in {"Q1", "Q2", "Q3", "Q4"}:
        quarter = int(suffix[1])
    return row["period_year"] * 4 + quarter - 1 if quarter else None


def derive_research_facts(observations: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """No vintage overwrites, cross-scope splicing, annualization or EPS proxy."""
    rows = sorted(observations, key=lambda r: r["observation_id"])
    # Reuse exact label classification across gap diagnostics; scanning every
    # source row for each missing operand makes combined snapshots quadratic.
    metrics = {r["observation_id"]: _metric(r) for r in rows}
    alternatives_by_period = defaultdict(list)
    for row in rows:
        alternatives_by_period[(row["ticker"], metrics[row["observation_id"]], row["period_year"], row["period_kind"])].append(row)
    groups = defaultdict(list)
    cells = defaultdict(list)
    for row in rows:
        key = (row["ticker"], row["statement_family"], row["consolidation"], row["unit"])
        groups[key].append(row)
        cells[key + (row["period_year"], row["period_kind"], row["period_basis"], row["statement"], row.get("parent_label", ""), row["item"])].append(row)
    conflicts = [{"cell": list(key), "values": sorted({r["value"] for r in values if r["value"] is not None}),
                  "observation_ids": sorted(r["observation_id"] for r in values)}
                 for key, values in sorted(cells.items(), key=lambda pair: str(pair[0]))
                 if len({r["value"] for r in values if r["value"] is not None}) > 1]
    facts = []
    for key, group in sorted(groups.items()):
        ticker, family, scope, unit = key
        indices = [_quarter(r) for r in group if _quarter(r) is not None]
        target = max(indices) if indices else None
        semantic_errors = sorted({code for r in group for code in r["reason_codes"]
                                  if code != "VALUE_NOT_EXACT_INTEGER" and code != "FORMULA_NOT_SOURCE_VALUE"})
        metric_rows = defaultdict(list)
        for row in group:
            metric = metrics[row["observation_id"]]
            if metric:
                metric_rows[(metric, row["period_year"], row["period_kind"])].append(row)

        def get(metric: str, year: int, kind: str) -> dict[str, Any]:
            if metric == "parent_profit_after_tax" and family == "securities":
                return combine("B02_CTCK_200_MINUS_203_NOT_201",
                               [get("group_profit_after_tax", year, kind), get("noncontrolling_profit", year, kind)], [1, -1])
            found = metric_rows.get((metric, year, kind), [])
            valid = [r for r in found if r["value"] is not None and not r["reason_codes"]]
            values = {r["value"] for r in valid}
            errors = sorted({c for r in found for c in r["reason_codes"]})
            if len(values) > 1:
                errors.append("CONFLICTING_RESTATEMENT")
            if not values:
                errors.append("ERR_GAP_QUARTER")
                alternatives = [r for r in alternatives_by_period.get((ticker, metric, year, kind), ())
                                if r["value"] is not None]
                if any(r["consolidation"] != scope for r in alternatives):
                    errors.append("ERR_SCOPE_MISMATCH")
                if any(r["unit"] != unit for r in alternatives):
                    errors.append("ERR_UNIT_MISMATCH")
            return {"value": next(iter(values)) if len(values) == 1 and not errors else None,
                    "reason_codes": errors, "operands": sorted({r["observation_id"] for r in valid}),
                    "audited": bool(valid) and all(_fold(r["audit_status"]) == "kiem toan" for r in valid)}

        def combine(method: str, parts: list[dict[str, Any]], signs: list[int]) -> dict[str, Any]:
            reasons = sorted(set(semantic_errors + [c for p in parts for c in p["reason_codes"]]))
            # Decimal validates the source lexeme; Python integers keep sums
            # exact even beyond the default Decimal arithmetic precision.
            value = sum(p["value"] * s for p, s in zip(parts, signs)) if not reasons else None
            return {"method": method, "status": "BLOCKED" if reasons else "RESEARCH_USABLE",
                    "value": int(value) if value is not None else None, "reason_codes": reasons,
                    "operands": sorted({oid for p in parts for oid in p["operands"]}),
                    "audited": all(p.get("audited", False) for p in parts)}

        def fact(metric: str, result: dict[str, Any], **extra: Any) -> None:
            facts.append({"ticker": ticker, "statement_family": family, "consolidation": scope,
                          "unit": unit, "metric": metric, "target_fiscal_quarter_index": target,
                          "source_class": "V-OWNER", "provider": SOURCE, "tier": TIER,
                          "pit_eligible": False, "is_actionable": False,
                          **result, **extra})

        if target is None:
            year, quarter = 0, 0
        else:
            year, rem = divmod(target, 4)
            quarter = rem + 1
        for metric in ("parent_profit_after_tax", "net_revenue", "profit_before_tax", "operating_cash_flow"):
            if quarter == 4:
                annual = get(metric, year, "FY")
                bridge = combine("FY", [annual], [1])
            else:
                suffix = {1: "Q1", 2: "6M", 3: "9M"}.get(quarter, "UNKNOWN")
                annual = get(metric, year - 1, "FY")
                bridge = combine("R3b_FY_PREV_PLUS_YTD_CUR_MINUS_YTD_PREV",
                                 [annual, get(metric, year, suffix), get(metric, year - 1, suffix)], [1, 1, -1])
            quarters = []
            for index in range((target or 0) - 3, (target or 0) + 1):
                qyear, qrem = divmod(index, 4)
                quarters.append(get(metric, qyear, f"Q{qrem + 1}"))
            standalone = combine("SUM_FOUR_REPORTED_STANDALONE_QUARTERS", quarters, [1] * 4)
            selected = bridge if bridge["value"] is not None and (annual["audited"] or standalone["value"] is None) else standalone
            conflict_codes = sorted({c for result in (bridge, standalone) for c in result["reason_codes"]
                                     if c == "CONFLICTING_RESTATEMENT"})
            if conflict_codes:
                selected = {"method": "UNRESOLVED_RESTATEMENT", "status": "BLOCKED", "value": None,
                            "reason_codes": conflict_codes, "operands": sorted(set(bridge["operands"] + standalone["operands"]))}
            difference = bridge["value"] - standalone["value"] if bridge["value"] is not None and standalone["value"] is not None else None
            fact(metric + "_ttm", selected,
                 reconciliation={"bridge": bridge, "standalone_quarters": standalone,
                                 "bridge_fy_audited": annual["audited"], "diff": difference,
                                 "implied_audit_adjustment": difference if annual["audited"] else None,
                                 "limitation": "Difference can also reflect vendor revisions; not independent audit proof."})

        def latest(metric: str) -> list[tuple[str, dict[str, Any]]]:
            # Stock balances at Q2/6M or Q4/FY share an end date, but are not
            # silently reconciled when the vendor supplies different values.
            kinds = [k for k, q in ((f"Q{quarter}", quarter), ("6M", 2), ("9M", 3), ("FY", 4)) if q == quarter]
            return [(kind, get(metric, year, kind)) for kind in dict.fromkeys(kinds)
                    if (metric, year, kind) in metric_rows]

        def stock(metric: str) -> dict[str, Any]:
            candidates = [p for _, p in latest(metric)]
            valid = [p for p in candidates if p["value"] is not None]
            values = {p["value"] for p in valid}
            errors = [c for p in candidates for c in p["reason_codes"] if c != "ERR_GAP_QUARTER"]
            if len(values) > 1:
                errors.append("CONFLICTING_SAME_END_BALANCES")
            if not valid:
                errors.append("MISSING_LATEST_STOCK")
            return {"value": next(iter(values)) if len(values) == 1 and not errors else None,
                    "reason_codes": errors, "operands": sorted({oid for p in valid for oid in p["operands"]})}

        for metric in ("total_equity", "total_assets", "cash_and_equivalents"):
            fact(metric, combine("LATEST_REPORTED_BALANCE", [stock(metric)], [1]))
        parent = stock("parent_equity")
        parent_result = (combine("LATEST_REPORTED_PARENT_EQUITY", [parent], [1])
                         if parent["value"] is not None else
                         combine("TOTAL_EQUITY_MINUS_NONCONTROLLING_EQUITY", [stock("total_equity"), stock("noncontrolling_equity")], [1, -1]))
        fact("parent_equity", parent_result)
        debt = combine("SHORT_PLUS_LONG_BORROWINGS_AND_FINANCE_LEASES",
                       [stock("borrowings_and_finance_leases_short"), stock("borrowings_and_finance_leases_long")], [1, 1])
        fact("borrowings_and_finance_leases", debt, limitations=["Includes finance leases; not qualified interest-bearing debt."])
        fact("interest_bearing_debt", {"status": "BLOCKED", "value": None, "reason_codes": ["FINANCE_LEASE_SPLIT_UNRESOLVED"]})
        eps_rows = [r for r in group if _metric(r) == "reported_eps" and r["value"] is not None and _quarter(r) is not None]
        eps_target = max((_quarter(r) for r in eps_rows), default=None)
        eps_periods = sorted({(r["period_year"], r["period_kind"]) for r in eps_rows if _quarter(r) == eps_target})
        for eps_year, kind in eps_periods:
            value = get("reported_eps", eps_year, kind)
            fact("latest_eps_as_reported", combine("REPORTED_VAS30_CODE_70_NO_TTM", [value], [1]),
                 period_year=eps_year, period_kind=kind, unit=unit,
                 limitations=["Reported native EPS; no monetary header scale conversion or share-basis qualification."])
        if not eps_periods:
            fact("latest_eps_as_reported", {"status": "BLOCKED", "value": None, "reason_codes": ["NO_REPORTED_EPS_CODE_70"]})
        fact("EPS_TTM_WEIGHTED_AVG", {"status": "BLOCKED", "value": None,
                                     "reason_codes": ["NO_QUALIFIED_TTM_WEIGHTED_AVERAGE_SHARES_AND_EPS_NUMERATOR"]})
    return {"facts": facts, "conflicts": conflicts}


def import_exports(paths: Iterable[str | Path], output_root: str | Path) -> list[dict[str, Any]]:
    """Write each source plus a combined snapshot for cross-file periods/conflicts.

    A multi-source identity hashes the sorted source hashes, never input paths,
    argument order or wall time. A single-source identity is its raw file hash.
    """
    sources = {}
    for path in paths:
        parsed = parse_export(path)
        if not parsed:
            raise ValueError("NO_OBSERVATIONS")
        sources[parsed[0]["source_sha256"]] = parsed
    snapshots = [(digest, rows, [digest]) for digest, rows in sorted(sources.items())]
    if len(sources) > 1:
        identities = sorted(sources)
        snapshots.append((_sha(_json(identities)), [r for digest in identities for r in sources[digest]], identities))
    results = []
    for digest, rows, identities in snapshots:
        if not rows:
            raise ValueError("NO_OBSERVATIONS")
        rows_raw = b"".join(_json(row) for row in rows)
        derived = derive_research_facts(rows)
        facts_raw = b"".join(_json(fact) for fact in derived["facts"])
        conflicts_raw = b"".join(_json(conflict) for conflict in derived["conflicts"])
        manifest = {"snapshot_sha256": digest, "source_sha256": identities[0] if len(identities) == 1 else None,
                    "source_sha256s": identities, "snapshot_kind": "SOURCE" if len(identities) == 1 else "SOURCE_SET",
                    "extractor_version": EXTRACTOR_VERSION, "rows_sha256": _sha(rows_raw),
                    "facts_sha256": _sha(facts_raw), "conflicts_sha256": _sha(conflicts_raw),
                    "observation_count": len(rows), "fact_count": len(derived["facts"]),
                    "conflict_count": len(derived["conflicts"]), "source_class": "V-OWNER", "tier": TIER,
                    "knowledge_clock": "VENDOR_DATES_ONLY_NOT_PIT", "projection": "LOCAL_ONLY",
                    "normalized_long_contract": "structured_financial_research_input/v1"}
        folder = Path(output_root) / digest
        payloads = {"observations.jsonl": rows_raw, "research_facts.jsonl": facts_raw,
                    "conflicts.jsonl": conflicts_raw, "manifest.json": _json(manifest)}
        # Validate every existing byte before writing anything; never repair an
        # altered content-addressed result by silently overwriting it.
        for name, content in payloads.items():
            target = folder / name
            if target.exists() and target.read_bytes() != content:
                raise ValueError("IMMUTABLE_OUTPUT_CONFLICT:" + str(target))
        folder.mkdir(parents=True, exist_ok=True)
        for name, content in payloads.items():
            target = folder / name
            if not target.exists():
                with target.open("xb") as stream:
                    stream.write(content)
        results.append(manifest)
    return results
