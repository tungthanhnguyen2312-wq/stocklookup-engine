"""Private financial changes between explicitly ordered P5-A snapshots."""
from __future__ import annotations

from collections import Counter
from math import isfinite

from . import fy_opportunity_discovery as fy

PRIVATE = "LOCAL_PRIVATE_ONLY_NO_GIT_NO_PUBLIC_PUBLISH"
DECIDED = {"PASS", "FAIL"}
META = ("snapshot_identity", "authority", "tier", "source_class", "attribution",
        "distribution_boundary", "knowledge_clock", "basis", "fiscal_years", "surface")


def _clauses(lens, row, periods):
    if not row or row["status"] not in DECIDED:
        return {}
    first, last = periods
    a, b = (row["operands"][p] for p in periods)
    if lens == fy.GROWTH:
        return {
            "LNST công ty mẹ năm đầu > 0": a["parent_pat"]["value"] > 0,
            "LNST công ty mẹ tăng": b["parent_pat"]["value"] > a["parent_pat"]["value"],
            "CFO năm đầu > 0": a["cfo"]["value"] > 0,
            "CFO không giảm": b["cfo"]["value"] >= a["cfo"]["value"],
        }
    if lens == fy.RECOVERY:
        return {"LNST công ty mẹ năm đầu ≤ 0": a["parent_pat"]["value"] <= 0,
                "LNST công ty mẹ năm cuối > 0": b["parent_pat"]["value"] > 0}
    _, flag, repeated = fy.RULES[lens]
    return {f"{p}.{flag}": row["operands"][p][flag]["value"]
            for p in (periods if repeated else [last])}


def _require(condition):
    if not condition:
        raise ValueError("INVALID_PRIVATE_SNAPSHOT")


def _validate_row(lens, row, periods):
    metrics, flag, repeated = fy.RULES[lens]
    status = row["status"]
    _require(status in DECIDED | {"INSUFFICIENT_DATA", "NOT_APPLICABLE"})
    _require(isinstance(row["ticker"], str) and row["ticker"].strip())
    _require(isinstance(row["reasons"], list) and bool(row["reasons"]) == (status not in DECIDED))
    _require(row["operands"].keys() == row["diagnostics"].keys() <= set(periods))
    ids = set()
    units = set()
    for period, cells in row["operands"].items():
        unit = row["diagnostics"][period]["unit"]
        _require(isinstance(unit, str) and unit.strip())
        units.add(unit)
        expected = set(metrics)
        if flag and (repeated or period == periods[-1]):
            expected.add(flag)
        _require(cells.keys() == expected)
        for name, cell in cells.items():
            refs = cell["observation_ids"]
            _require(isinstance(refs, list) and all(isinstance(i, str) and i.strip() for i in refs))
            ids.update(refs)
            if status in DECIDED:
                value = cell["value"]
                _require(cell["status"] == "AVAILABLE" and refs)
                _require(type(value) is bool if name == flag else
                         type(value) in (int, float) and isfinite(value))
    _require(row["observation_ids"] == sorted(ids))
    if status in DECIDED:
        _require(len(row["operands"]) == 2 and len(units) == 1 and row["entity_class"] == "corporate")
        _require(all(_clauses(lens, row, periods).values()) == (status == "PASS"))


def _index(snapshot):
    _require(snapshot["schema"] == "fy_opportunity_discovery/1" and snapshot["surface"] == "LOCAL"
             and snapshot["distribution_boundary"] == PRIVATE and snapshot["rule_version"] == "P5-A/1")
    meta = {k: snapshot[k] for k in META}
    _require(all(meta.values()) and snapshot["lenses"].keys() == fy.RULES.keys())
    a, b = meta["fiscal_years"]
    _require(type(a) is type(b) is int and 0 < a == b - 1)
    periods = [f"FY{a}", f"FY{b}"]
    index = {}
    universe = None
    for lens, group in snapshot["lenses"].items():
        rows = {}
        for row in group["rows"]:
            _validate_row(lens, row, periods)
            _require(row["ticker"] not in rows)
            rows[row["ticker"]] = row
        counts = Counter(r["status"] for r in rows.values())
        expected = dict(total=len(rows), applicable=len(rows) - counts["NOT_APPLICABLE"],
                        evaluable=counts["PASS"] + counts["FAIL"], matched=counts["PASS"],
                        failed=counts["FAIL"], insufficient=counts["INSUFFICIENT_DATA"],
                        not_applicable=counts["NOT_APPLICABLE"])
        _require(all(group[k] == v for k, v in expected.items()))
        _require(universe is None or universe == rows.keys())
        universe = rows.keys()
        index[lens] = rows
    return meta, periods, index


def _basis(row, meta):
    return dict(basis=meta["basis"], fiscal_years=meta["fiscal_years"],
                units={p: d["unit"] for p, d in row["diagnostics"].items()},
                observation_ids={p: {k: sorted(c["observation_ids"]) for k, c in cells.items()}
                                 for p, cells in row["operands"].items()})


def _transition(old, new, baseline, changes):
    if baseline:
        return "BASELINE_ESTABLISHED"
    if new not in DECIDED:
        return "EVIDENCE_LOST" if old in DECIDED else "STILL_NOT_MATCH"
    if old not in DECIDED:
        return "NEWLY_EVALUABLE"
    if changes:
        return "BASIS_CHANGED"
    if new == "PASS":
        return "STILL_MATCH" if old == "PASS" else "NEW_MATCH"
    return "LOST_MATCH" if old == "PASS" else "STILL_NOT_MATCH"


def compare_opportunity_snapshots(current, *, previous=None):
    """Absence of a predecessor must be explicit. Never search for another snapshot."""
    baseline = previous is None
    try:
        if not baseline and previous.get("rule_version") != current.get("rule_version"):
            raise ValueError("RULE_VERSION_MISMATCH")
        after, years, right = _index(current)
        before, prior, left = (None, [], {}) if baseline else _index(previous)
    except (AttributeError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("INVALID_PRIVATE_SNAPSHOT") from exc

    rows = []
    for lens in sorted(right):
        earlier = left.get(lens, {})
        for ticker in sorted(earlier.keys() | right[lens].keys()):
            a, b = earlier.get(ticker), right[lens].get(ticker)
            old, new = (r["status"] if r else "ABSENT" for r in (a, b))
            changes = []
            if old in DECIDED and new in DECIDED:
                x, y = _basis(a, before), _basis(b, after)
                changes = [k for k in x if x[k] != y[k]]
            status = _transition(old, new, baseline, changes)
            start, end = _clauses(lens, a, prior), _clauses(lens, b, years)
            clauses = [dict(clause=k, before=start.get(k), after=end.get(k))
                       for k in sorted(start.keys() | end.keys()) if start.get(k) != end.get(k)]
            rows.append(dict(ticker=ticker, lens=lens, status=status, before=a, after=b,
                             basis_changes=changes, changed_clauses=clauses))
    return dict(schema="opportunity_thesis_delta/1", rule_version=current["rule_version"],
                surface="LOCAL", distribution_boundary=PRIVATE, before=before, after=after,
                status="BASELINE_ESTABLISHED" if baseline else "COMPARED", rows=rows)
