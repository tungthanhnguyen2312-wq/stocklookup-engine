"""Proposed research conditions over explicitly ordered private card snapshots."""
import math
import re
from decimal import Decimal

SCHEMA = "company_research_conditions/v1"
TIER = "PRIVATE_RETROSPECTIVE_RESEARCH"
VINTAGE = "LATEST_RESTATED_NOT_PIT"
LABEL = "RESEARCH_CONDITIONS_PROPOSED_NOT_STRATEGY"
ROLES = ("STRENGTHEN", "WEAKEN", "RENEW_RESEARCH", "INVALIDATION_CANDIDATE")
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
            kind, _, _ = _parse(row["test"])
            path = row["metric_path"]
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


def _decide(operands, kind, expected):
    if any(op["status"] not in (None, "VALID", "PROXY") for op in operands):
        return "NON_COMPARABLE"
    values = [op["value"] for op in operands]
    if not values or None in values:
        return "DATA_UNAVAILABLE"
    if kind in FLAGS:
        if not all(type(v) is bool for v in values):
            return "NON_COMPARABLE"
        met = all(v == (kind == "FLAG_TRUE") for v in values)
    else:
        if not all(type(v) is int or (type(v) in (float, Decimal) and math.isfinite(v)) for v in values):
            return "NON_COMPARABLE"
        if kind in YOY:
            met = all((b > a if kind == "INCREASES_YOY" else b < a) == expected
                      for a, b in zip(values, values[1:]))
        else:
            met = all(v > 0 if kind == "SIGN_POSITIVE" else v < 0 for v in values)
    return "MET" if met else "NOT_MET"


def _observe(row, snapshot):
    card, years = snapshot
    path = row["metric_path"]
    if path is None or card is None:
        return dict(result="DATA_UNAVAILABLE", operands=[], reason="NOTES_REQUIRED" if path is None else "NO_CARD")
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


def evaluate(conditions, current_cards, previous_cards=None):
    """Apply the same proposals independently to each snapshot, with no implicit history."""
    validate(conditions)
    tickers = {}
    for ticker, rows in sorted(conditions["conditions"].items()):
        current = _snapshot(current_cards, ticker)
        prior = _snapshot(previous_cards, ticker) if previous_cards is not None else None
        summary = {role: dict.fromkeys(RESULTS, 0) for role in ROLES}
        observations = []
        for row in rows:
            item = {**row, **_observe(row, current)}
            if prior is not None:
                before = _observe(row, prior)
                item["previous"] = before
                item["transition"] = _transition(before["result"], item["result"], prior[0], current[0])
            summary[row["role"]][item["result"]] += 1
            observations.append(item)
        tickers[ticker] = dict(summary=summary, conditions=observations)
    return dict(schema="company_research_condition_results/v1", source_tier=TIER, vintage=VINTAGE,
                label=LABEL, authority="NONE", tickers=tickers)
