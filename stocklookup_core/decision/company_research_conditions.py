"""Proposed research conditions over explicitly ordered private card snapshots."""
import math
import re
from decimal import Decimal

SCHEMA = "company_research_conditions/v1"
TIER = "PRIVATE_RETROSPECTIVE_RESEARCH"
VINTAGE = "LATEST_RESTATED_NOT_PIT"
LABEL = "RESEARCH_CONDITIONS_PROPOSED_NOT_STRATEGY"
ROLES = ("STRENGTHEN", "WEAKEN", "RENEW_RESEARCH", "POTENTIAL_INVALIDATION")
AUDIT_TIER = "VOWNER_PRIVATE_VENDOR_METADATA"
QUALIFIED = "QUALIFIED_EXCEPT_FOR"
AUDIT_RULES = {
    "LATEST_ANNUAL_QUALIFIED": "Ý kiến kiểm toán năm có ngoại trừ. Đọc cơ sở ngoại trừ trước khi sử dụng số liệu báo cáo.",
    "LATEST_REVIEW_QUALIFIED": "Kết luận soát xét có ngoại trừ. Đọc cơ sở ngoại trừ trước khi sử dụng số liệu báo cáo.",
    "EMPHASIS_OF_MATTER_RECENT": "Đọc đoạn nhấn mạnh trong báo cáo kiểm toán hoặc soát xét gần đây.",
}
SPECIAL = {
    "NEGATIVE_CFO_POSITIVE_PAT": "years.<FY>.core.cfo",
    "INVENTORY_OUTGROWS_SALES": "years.<FY>.inputs.inventory",
    "CIP_INCREASES_YOY": "years.<FY>.inputs.cip",
    "TWO_QUALIFIED_ANNUALS": "audit_evidence.entries",
}
RESULTS = ("MET", "NOT_MET", "DATA_UNAVAILABLE", "NON_COMPARABLE")
FIELDS = {"id", "ticker", "role", "metric_path", "test", "rationale_vi", "evidence_needed", "status"}
YOY = ("INCREASES_YOY", "DECREASES_YOY")
FLAGS = ("FLAG_TRUE", "FLAG_FALSE")
PATH = re.compile(r"(?:years\.(?:<FY>|[1-9][0-9]{3})\.(?:core|metrics|sector)|summary)\.[A-Za-z0-9_]+")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _parse(test):
    n, expected = 1, True
    if isinstance(test, dict) and test.get("kind") == "CONSECUTIVE_FY":
        _require(test.keys() == {"kind", "n", "inner"}, "Invalid persistence fields")
        n, test = test["n"], test["inner"]
        _require(type(n) is int and 1 <= n <= 3, "Expected 1 to 3 fiscal years")
    if isinstance(test, dict):
        _require(test.keys() == {"kind", "expected"} and test["kind"] in YOY
                 and type(test["expected"]) is bool, "Expected boolean direction")
        test, expected = test["kind"], test["expected"]
    _require(test in YOY + FLAGS + ("SIGN_POSITIVE", "SIGN_NEGATIVE"), "Invalid test")
    return test, n, expected


def validate(config):
    _require(isinstance(config, dict) and config.keys() == {"schema", "conditions"}
             and config["schema"] == SCHEMA and isinstance(config["conditions"], dict)
             and config["conditions"], "Invalid condition schema")
    for ticker, rows in config["conditions"].items():
        _require(isinstance(ticker, str) and re.fullmatch("[A-Z0-9]+", ticker)
                 and isinstance(rows, list) and rows, "Invalid ticker group")
        seen = set()
        for row in rows:
            _require(isinstance(row, dict) and row.keys() == FIELDS, "Invalid condition fields")
            _require(all(isinstance(row[k], str) and row[k].strip() for k in FIELDS - {"metric_path", "test"})
                     and row["ticker"] == ticker and row["role"] in ROLES
                     and row["status"] == "PROPOSED" and row["id"] not in seen, "Invalid condition")
            seen.add(row["id"])
            path = row["metric_path"]
            if isinstance(row["test"], str) and row["test"] in SPECIAL:
                _require(path == SPECIAL[row["test"]], "Invalid fixed test path")
                continue
            kind, _, _ = _parse(row["test"])
            if path is not None:
                _require(isinstance(path, str) and PATH.fullmatch(path), "Invalid card path")
                if path.startswith("summary."):
                    _require(kind not in YOY and isinstance(row["test"], str), "Summary needs a single test")


def _snapshot(cards, ticker):
    if ticker not in cards:
        return None, {}
    card = cards[ticker]
    _require(isinstance(card, dict) and card.get("ticker") == ticker
             and card.get("schema") == "company_research_cards/v1"
             and card.get("source_tier") == TIER and card.get("vintage") == VINTAGE
             and isinstance(card.get("years"), dict), "Invalid private card for " + ticker)
    years = {}
    for key, data in card["years"].items():
        _require(re.fullmatch("[1-9][0-9]{3}", str(key)) and int(key) not in years
                 and isinstance(data, dict), "Invalid fiscal year")
        years[int(key)] = data
    return card, years


def _operand(fy, cell):
    if cell is None:
        return dict(fy=fy, value=None, status=None, reason="MISSING_CELL")
    if not isinstance(cell, dict):
        return dict(fy=fy, value=None, status="INVALID", reason="EXPECTED_METRIC")
    return dict(fy=fy, value=cell.get("value"), status=cell.get("status") or "INVALID",
                reason=cell.get("reason"))


def _operand_issue(operands, boolean=False):
    if any(op["status"] not in (None, "VALID", "PROXY") for op in operands):
        return "NON_COMPARABLE"
    values = [op["value"] for op in operands]
    if not values or None in values:
        return "DATA_UNAVAILABLE"
    if boolean:
        if not all(type(v) is bool for v in values):
            return "NON_COMPARABLE"
    elif not all(type(v) is int or (type(v) in (float, Decimal) and math.isfinite(v)) for v in values):
        return "NON_COMPARABLE"
    return None


def _decide(operands, kind, expected):
    issue = _operand_issue(operands, kind in FLAGS)
    if issue:
        return issue
    values = [op["value"] for op in operands]
    if kind in FLAGS:
        met = all(v == (kind == "FLAG_TRUE") for v in values)
    elif kind in YOY:
        met = all((b > a if kind == "INCREASES_YOY" else b < a) == expected
                  for a, b in zip(values, values[1:]))
    else:
        met = all(v > 0 if kind == "SIGN_POSITIVE" else v < 0 for v in values)
    return "MET" if met else "NOT_MET"


def _audit_flags(card):
    flags = card.get("audit_flags") if card else None
    evidence = card.get("audit_evidence") if card else None
    if not isinstance(flags, list) or not all(isinstance(f, str) for f in flags):
        return None
    if "NO_VOWNER_COVERAGE" in flags:
        return None
    if evidence is not None and (not isinstance(evidence, dict) or evidence.get("source_tier") != AUDIT_TIER):
        return None
    return flags


def _annual_pair(card, years):
    flags = _audit_flags(card)
    entries = (card.get("audit_evidence") or {}).get("entries") if flags is not None else None
    missing = dict(result="DATA_UNAVAILABLE", operands=[], reason="ANNUAL_EVIDENCE_REQUIRED")
    if not years or not isinstance(entries, list):
        return missing
    operands = []
    for fy in (max(years) - 1, max(years)):
        classes = [e.get("opinion_class") for e in entries
                   if isinstance(e, dict) and e.get("period_label") == f"Năm/{fy}"]
        if len(classes) != 1 or classes[0] not in (QUALIFIED, "UNMODIFIED"):
            return missing
        operands.append(dict(fy=fy, value=classes[0], status=AUDIT_TIER, reason=None))
    if ("LATEST_ANNUAL_QUALIFIED" in flags) != (operands[-1]["value"] == QUALIFIED):
        return dict(result="NON_COMPARABLE", operands=operands, reason="CONFLICTING_ANNUAL_FLAG")
    met = all(op["value"] == QUALIFIED for op in operands)
    return dict(result="MET" if met else "NOT_MET", operands=operands)


def _fixed_financial_test(kind, years):
    if not years:
        return dict(result="DATA_UNAVAILABLE", operands=[], reason="NO_FY")
    last = max(years)
    fields = {
        "NEGATIVE_CFO_POSITIVE_PAT": ("cfo", "total_pat"),
        "INVENTORY_OUTGROWS_SALES": ("inventory", "sales"),
        "CIP_INCREASES_YOY": ("cip",),
    }[kind]
    window = [last] if fields[0] == "cfo" else [last - 1, last]
    operands = []
    for fy in window:
        data = years.get(fy, {})
        for field in fields:
            if field in ("inventory", "cip"):
                value = data.get("inputs", {}).get(field)
                cell = None if value is None else dict(value=value, reason="RAW_CARD_INPUT",
                                                       status="SUSPECT" if data.get("suspect") else "PROXY")
            else:
                cell = data.get("core", {}).get(field)
            operands.append(dict(_operand(fy, cell), field=field))
    issue = _operand_issue(operands)
    if issue:
        return dict(result=issue, operands=operands)
    if len({years[y].get("inputs", {}).get("_close") for y in window}) > 1:
        return dict(result="NON_COMPARABLE", operands=operands, reason="FY_CLOSE_CHANGED")
    values = [op["value"] for op in operands]
    if kind == "NEGATIVE_CFO_POSITIVE_PAT":
        met = values[0] < 0 < values[1]
    elif kind == "CIP_INCREASES_YOY":
        met = values[1] > values[0]
    else:
        inv, sales, new_inv, new_sales = (Decimal(str(v)) for v in values)
        if inv <= 0 or sales <= 0:
            return dict(result="NON_COMPARABLE", operands=operands, reason="NON_POSITIVE_BASE")
        met = new_inv * sales > new_sales * inv
    return dict(result="MET" if met else "NOT_MET", operands=operands)


def _observe(row, snapshot):
    card, years = snapshot
    path = row["metric_path"]
    if path is None or card is None:
        return dict(result="DATA_UNAVAILABLE", operands=[], reason="NOTES_REQUIRED" if path is None else "NO_CARD")
    if path == "audit_flags":
        flags = _audit_flags(card)
        if flags is None:
            return dict(result="DATA_UNAVAILABLE", operands=[], reason="NO_VOWNER_COVERAGE")
        return dict(result="MET" if row["id"] in flags else "NOT_MET",
                    operands=[dict(fy=None, value=flags, status=AUDIT_TIER, reason=None)])
    if row["test"] == "TWO_QUALIFIED_ANNUALS":
        return _annual_pair(card, years)
    if isinstance(row["test"], str) and row["test"] in SPECIAL:
        return _fixed_financial_test(row["test"], years)
    kind, n, expected = _parse(row["test"])
    if path.startswith("summary."):
        cell = card.get("summary", {}).get(path.split(".")[1])
        periods = cell.get("years") if isinstance(cell, dict) else None
        if isinstance(cell, dict) and "start" in cell and years:
            periods = [cell["start"], max(years)]
        elif path == "summary.median_parent_roe":
            periods = sorted(y for y, data in years.items()
                             if data.get("core", {}).get("average_parent_roe", {}).get("value") is not None)
        operands = [_operand(periods, cell)]
    else:
        _, anchor, block, name = path.split(".")
        last = max(years, default=None) if anchor == "<FY>" else int(anchor)
        if last is None:
            return dict(result="DATA_UNAVAILABLE", operands=[], reason="NO_FY")
        window = range(last - n + 1 - int(kind in YOY), last + 1)
        operands = [_operand(y, years.get(y, {}).get(block, {}).get(name)) for y in window]
        closes = {years[y].get("inputs", {}).get("_close") for y in window if y in years}
        if len(closes) > 1:
            return dict(result="NON_COMPARABLE", operands=operands, reason="FY_CLOSE_CHANGED")
    return dict(result=_decide(operands, kind, expected), operands=operands)


def _transition(old, new, prior, current):
    if prior and current and any(prior.get(k) != current.get(k) for k in ("template", "unit")):
        return None
    if old == new:
        return "UNCHANGED"
    if {old, new} == {"MET", "NOT_MET"}:
        return "NEWLY_MET" if new == "MET" else "NO_LONGER_MET"
    return None  # Losing or gaining coverage does not establish a crossing.


def _compare(row, current, prior):
    item = {**row, **_observe(row, current)}
    if prior is not None:
        before = _observe(row, prior)
        item["previous"] = before
        item["transition"] = _transition(before["result"], item["result"], prior[0], current[0])
    return item


def evaluate(conditions, current_cards, previous_cards=None):
    """Apply the same proposals independently to each snapshot, with no implicit history."""
    validate(conditions)
    tickers = {}
    triggers = {}
    for ticker in sorted(set(current_cards) | set(previous_cards or {}) | set(conditions["conditions"])):
        current = _snapshot(current_cards, ticker)
        prior = _snapshot(previous_cards, ticker) if previous_cards is not None else None
        triggers[ticker] = [
            _compare(dict(id=flag, ticker=ticker, role="RENEW_RESEARCH", status="PROPOSED",
                          test="FLAG_IN_LIST", metric_path="audit_flags", rationale_vi=reason,
                          evidence_needed="Báo cáo kiểm toán hoặc soát xét gốc."), current, prior)
            for flag, reason in AUDIT_RULES.items()
        ]
        if ticker not in conditions["conditions"]:
            continue
        summary = {role: dict.fromkeys(RESULTS, 0) for role in ROLES}
        observations = []
        for row in conditions["conditions"][ticker]:
            item = _compare(row, current, prior)
            summary[row["role"]][item["result"]] += 1
            observations.append(item)
        tickers[ticker] = dict(summary=summary, conditions=observations)
    return dict(schema="company_research_condition_results/v1", source_tier=TIER, vintage=VINTAGE,
                label=LABEL, authority="NONE", tickers=tickers,
                audit_triggers=dict(source_tier=AUDIT_TIER, tickers=triggers))
