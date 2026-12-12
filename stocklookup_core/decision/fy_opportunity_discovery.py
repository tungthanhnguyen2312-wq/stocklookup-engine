"""Independent private FY comparisons over a verified local P2 report."""
from __future__ import annotations

from collections import Counter

from .vowner_fy_cash_quality import AFTER, PAID

GROWTH = "CASH_SUPPORTED_GROWTH"
RECOVERY = "PROFIT_RECOVERY"
CONVERSION = "CASH_CONVERSION_REVIEW"
PRESSURE = "REPEATED_DISTRIBUTION_PRESSURE"
SHORTFALL = "REPEATED_POST_PURCHASE_SHORTFALL"
DEBT = "DEBT_PRESSURE"

# Required metrics in each year, P2 flag and whether both flags are needed.
RULES = {
    GROWTH: (("parent_pat", "cfo"), None, False),
    RECOVERY: (("parent_pat",), None, False),
    CONVERSION: (("parent_pat", "cfo"), "PAT_UP_CFO_DOWN", False),
    DEBT: (("total_debt", "cfo"), "DEBT_UP_CFO_WEAK", False),
    PRESSURE: ((PAID, "cfo"), "DISTRIBUTION_EXCEEDS_CFO", True),
    SHORTFALL: ((PAID, AFTER), "DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX", True),
}


def _pair(row, years):
    if row["status"] == "NOT_APPLICABLE_ENTITY_CLASS":
        return [], ["NOT_APPLICABLE_ENTITY_CLASS"]
    if row["entity_class"] != "corporate":
        return [], ["UNKNOWN_ENTITY_CLASS"]
    periods = []
    reasons = []
    for year in years:
        candidates = [y for y in row["years"] if y["year"] == year]
        if not candidates:
            reasons.append(f"FY{year}.MISSING_PERIOD")
        elif len(candidates) != 1:
            reasons.append(f"FY{year}.AMBIGUOUS_UNIT")
        elif candidates[0]["status"] != "AVAILABLE" or not (candidates[0]["unit"] or "").strip():
            reasons.append(f"FY{year}.UNKNOWN_UNIT")
        else:
            periods.append(candidates[0])
    if len(periods) == 2 and periods[0]["unit"] != periods[1]["unit"]:
        reasons.append("UNIT_MISMATCH")
    return periods, reasons


def _evaluate(row, years, lens):
    pair, reasons = _pair(row, years)
    result = dict(ticker=row["ticker"], entity_class=row["entity_class"],
                  status="INSUFFICIENT_DATA", reasons=reasons, operands={},
                  observation_ids=[], diagnostics={})
    if row["status"] == "NOT_APPLICABLE_ENTITY_CLASS":
        result["status"] = "NOT_APPLICABLE"
    metrics, flag, repeated = RULES[lens]
    ids = set()
    flags = []
    for y in pair:
        fy = f"FY{y['year']}"
        cells = {k: y["metrics"][k] for k in metrics}
        if flag and (repeated or y["year"] == years[-1]):
            cells[flag] = y["flags"][flag]
            flags.append(cells[flag]["value"])
        result["operands"][fy] = cells
        result["diagnostics"][fy] = dict(
            unit=y["unit"], notes=sorted(y["diagnostics"]), q4_conflicts=sorted(y["q4_conflicts"]),
            average_parent_roe=y["metrics"]["average_parent_roe"],
            total_debt=y["metrics"]["total_debt"])
        for name, cell in cells.items():
            ids.update(cell["observation_ids"])
            if cell["value"] is None or cell["status"] != "AVAILABLE":
                reasons.append(f"{fy}.{name}.{cell['reason'] or 'UNAVAILABLE'}")
    result["observation_ids"] = sorted(ids)
    if lens == RECOVERY:
        current = next((y for y in pair if y["year"] == years[-1]), None)
        cfo = current["metrics"]["cfo"] if current else None
        confirmation = "INSUFFICIENT_DATA"
        if cfo and cfo["value"] is not None:
            confirmation = "PASS" if cfo["value"] > 0 else "FAIL"
        result["cfo_confirmation"] = dict(status=confirmation, cfo=cfo)
    if reasons:
        return result

    prior, current = (y["metrics"] for y in pair)
    if lens == GROWTH:
        matched = (current["parent_pat"]["value"] > prior["parent_pat"]["value"] > 0
                   and current["cfo"]["value"] >= prior["cfo"]["value"] > 0)
    elif lens == RECOVERY:
        matched = prior["parent_pat"]["value"] <= 0 < current["parent_pat"]["value"]
    else:
        matched = all(value is True for value in flags)
    result["status"] = "PASS" if matched else "FAIL"
    return result


def build_fy_opportunity_discovery(report, *, year=None):
    """Use one common ending year across the entire snapshot."""
    if (report.get("schema") != "vowner_fy_cash_quality/1" or report.get("surface") != "LOCAL"
            or not report.get("snapshot_identity")):
        raise ValueError("VERIFIED_LOCAL_FY_REPORT_REQUIRED")
    rows = sorted(report["rows"], key=lambda r: r["ticker"])
    if year is None:
        year = max((y["year"] for row in rows for y in row["years"]), default=None)
    if type(year) is not int or year < 2:
        raise ValueError("FY_END_YEAR_REQUIRED")
    years = [year - 1, year]
    lenses = {}
    for lens in sorted(RULES):
        results = [_evaluate(row, years, lens) for row in rows]
        counts = Counter(r["status"] for r in results)
        lenses[lens] = dict(
            total=len(rows), applicable=len(rows) - counts["NOT_APPLICABLE"],
            evaluable=counts["PASS"] + counts["FAIL"], matched=counts["PASS"],
            failed=counts["FAIL"], insufficient=counts["INSUFFICIENT_DATA"],
            not_applicable=counts["NOT_APPLICABLE"], rows=results)
    metadata = {k: report[k] for k in (
        "surface", "snapshot_identity", "authority", "tier", "source_class", "attribution",
        "distribution_boundary", "knowledge_clock", "basis")}
    return dict(metadata, schema="fy_opportunity_discovery/1", rule_version="P5-A/1",
                fiscal_years=years, lenses=lenses)
