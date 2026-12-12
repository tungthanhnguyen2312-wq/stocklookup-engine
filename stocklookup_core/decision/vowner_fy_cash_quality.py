"""Local, descriptive FY cash quality from retained V-OWNER observations."""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

from stocklookup_core.decision import vowner_fundamental_trends as l4

PAID = "consolidated_cash_distributions_incl_possible_nci"
AFTER = "cfo_after_reported_capex"
BALANCES = ("total_equity", "nci", "short", "long")
# L4 metric, printed MS when present on this template.
LINES = {
    "parent_pat": ("parent_profit_after_tax", None),
    "total_pat": ("group_profit_after_tax", "60"),
    "cfo": ("operating_cash_flow", "20"),
    "reported_capex": ("reported_capex", "21"),
    "ms36": ("cash_dividends_paid", "36"),
    "short": ("borrowings_and_finance_leases_short", "321"),
    "long": ("borrowings_and_finance_leases_long", "339"),
    "total_equity": ("total_equity", "400"),
    "nci": ("noncontrolling_equity", None),
}
LIMITS = {
    "PAT_UP_CFO_DOWN": "Divergence does not establish earnings manipulation.",
    "CFO_TO_TOTAL_PAT": "A ratio below one does not establish default.",
    "DEBT_UP_CFO_WEAK": "Relative growth does not establish distress or use of proceeds.",
    "DISTRIBUTION_EXCEEDS_CFO": "Group cash paid may include NCI and cannot establish DPS.",
    "DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX": "Opening cash and other funding are excluded. Two years cannot establish dividend sustainability.",
    "SELF_FUNDING_GAP": "MS21 alone does not measure all investment or cash available to equity.",
}


def _printed_rows(path, digest, tracked):
    """Restore codes discarded by L4 and add CF21 under the identical byte pin."""
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for line in stream:
            sha.update(line)
            if not line.strip():
                continue
            row = json.loads(line)
            if (row["statement_family"] != "corporate"
                    or l4._SCOPE_TOKENS.get(row["consolidation"]) != "consolidated"
                    or row["period_kind"] not in ("FY", "Q4")):
                continue
            ticker = row["ticker"].strip().upper()
            if row["statement"] == "CF" and row["printed_ms_code"] == "21":
                metric = "reported_capex"
            else:
                metric = tracked.get((ticker, row["observation_id"]))
            if metric:
                yield ticker, dict(row, metric=metric)
    if sha.hexdigest() != digest:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH")


def _cell(value=None, ids=(), reason="MISSING"):
    return {"value": value, "observation_ids": sorted(set(ids)),
            "status": "AVAILABLE" if value is not None else "UNAVAILABLE",
            "reason": None if value is not None else reason}


def _resolve(rows):
    values = {r["value"] for r in rows if not r["is_blank"]
              and type(r["value"]) in (int, float) and math.isfinite(r["value"])}
    ids = [r["observation_id"] for r in rows]
    if len(values) != 1:
        return _cell(None, ids, "CONFLICT" if values else "MISSING")
    return _cell(values.pop(), ids)


def _derive(rule, function, **inputs):
    values = {k: v["value"] for k, v in inputs.items()}
    ids = [oid for v in inputs.values() for oid in v["observation_ids"]]
    missing = None in values.values()
    value = None if missing else function(**values)
    return dict(_cell(value, ids, "MISSING_INPUT" if missing else "INELIGIBLE_BASE"),
                rule=rule, inputs=values)


def _weak(debt, prior_debt, cfo, prior_cfo):
    if min(debt, prior_debt) <= 0:
        return None
    if debt <= prior_debt:
        return False
    if cfo < prior_cfo:
        return True
    if min(cfo, prior_cfo) <= 0:
        return None
    return debt * prior_cfo > cfo * prior_debt


def _measure(m, prev):
    def prior(key):
        return prev.get(key, _cell())

    m[PAID] = _derive("abs(MS36)", lambda ms36: abs(ms36), ms36=m["ms36"])
    m[AFTER] = _derive("CFO + signed MS21", lambda cfo, ms21: cfo + ms21,
                       cfo=m["cfo"], ms21=m["reported_capex"])
    m["total_debt"] = _derive("MS321 + MS339", lambda short, long: short + long,
                              short=m["short"], long=m["long"])
    m["parent_equity"] = _derive("MS400 - NCI", lambda equity, nci: equity - nci,
                                 equity=m["total_equity"], nci=m["nci"])
    m["average_parent_roe"] = _derive(
        "parent PAT / positive mean of adjacent FY parent equities",
        lambda pat, equity, prior_equity: 2 * pat / (equity + prior_equity)
        if equity + prior_equity > 0 else None,
        pat=m["parent_pat"], equity=m["parent_equity"], prior_equity=prior("parent_equity"))
    return {
        "PAT_UP_CFO_DOWN": _derive(
            "parent PAT > prior parent PAT and CFO < prior CFO",
            lambda pat, prior_pat, cfo, prior_cfo: pat > prior_pat and cfo < prior_cfo,
            pat=m["parent_pat"], prior_pat=prior("parent_pat"),
            cfo=m["cfo"], prior_cfo=prior("cfo")),
        "CFO_TO_TOTAL_PAT": _derive(
            "CFO / total PAT if total PAT > 0",
            lambda cfo, total_pat: cfo / total_pat if total_pat > 0 else None,
            cfo=m["cfo"], total_pat=m["total_pat"]),
        "DEBT_UP_CFO_WEAK": _derive(
            "Positive debt rises and CFO declines or grows slower (positive growth bases)",
            _weak, debt=m["total_debt"], prior_debt=prior("total_debt"),
            cfo=m["cfo"], prior_cfo=prior("cfo")),
        "DISTRIBUTION_EXCEEDS_CFO": _derive(
            "abs(MS36) > CFO", lambda paid, cfo: paid > cfo, paid=m[PAID], cfo=m["cfo"]),
        "DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX": _derive(
            "abs(MS36) > CFO + MS21", lambda paid, after: paid > after,
            paid=m[PAID], after=m[AFTER]),
        "SELF_FUNDING_GAP": _derive("CFO + MS21 < 0", lambda after: after < 0, after=m[AFTER]),
    }


def _ticker(ticker, entity, excluded, rows):
    out = dict(ticker=ticker, entity_class=entity, years=[])
    if entity in excluded:
        return dict(out, status=l4.NOT_APPLICABLE_ENTITY_CLASS)
    if entity != "corporate":
        return dict(out, status="UNKNOWN_ENTITY_CLASS")

    groups = defaultdict(list)
    periods = set()
    names = {metric: key for key, (metric, _) in LINES.items()}
    for row in rows:
        key = names.get(row["metric"])
        if not key or not row["observation_id"]:
            continue
        code = LINES[key][1]
        if code and row["printed_ms_code"] != code:
            continue
        year, unit, kind = row["period_year"], row["unit"], row["period_kind"]
        if (kind == "FY" and row["period_basis"] == "cumulative_ytd"
                and l4._fold(row["audit_status"] or "") == "kiem toan"):
            periods.add((year, unit))
        elif kind != "Q4" or key not in BALANCES:
            continue
        groups[year, unit, kind, key].append(row)

    history = {}
    for year, unit in sorted(periods, key=lambda p: (p[0], p[1] or "")):
        info = l4._structured_unit(unit or "")
        if info and info[2] == "USD" and unit.strip().upper() not in ("1 USD", "USD"):
            info = None
        if not info:
            out["years"].append(dict(year=year, unit=unit, status="UNKNOWN_UNIT"))
            continue
        m = {k: _resolve(groups[year, unit, "FY", k]) for k in LINES}
        q4 = {k: _resolve(groups[year, unit, "Q4", k]) for k in BALANCES}
        conflicts = [k for k in BALANCES if None not in (q4[k]["value"], m[k]["value"])
                     and q4[k]["value"] != m[k]["value"]]
        flags = _measure(m, history.get((year - 1, unit), {}))
        history[year, unit] = m
        window = 1
        while (year - window, unit) in history:
            window += 1
        out["years"].append(dict(
            year=year, unit=unit, currency=info[2], status="AVAILABLE",
            metrics=m, flags=flags, q4_balances=q4, q4_conflicts=conflicts,
            q4_conflict_count=len(conflicts), evidence_window_years=window,
            cycle_sufficiency="INSUFFICIENT_FOR_THROUGH_CYCLE" if window < 5 else "NOT_ASSESSED"))
    return dict(out, status="AVAILABLE" if history else "UNAVAILABLE",
                years_count=len({y for y, _ in history}),
                flag_years_count={
                    key: len({y["year"] for y in out["years"] if "flags" in y
                              and y["flags"][key]["value"] is not None})
                    for key in LIMITS})


def build_vowner_fy_cash_quality(retained_root: Path) -> dict:
    root = l4._repo_root()
    config = l4.load_trends_config(root)
    allowed, reason = l4._check_surface_rights(l4.load_rights(), surface="LOCAL", repo_root=root)
    if not allowed:
        raise PermissionError(reason)
    store = l4.owner_store
    pin = store.resolve_active_snapshot(retained_root=retained_root, repo_root=root)
    if not pin:
        raise ValueError("V_OWNER_SNAPSHOT_DISABLED")
    folder = Path(pin["folder"])
    _, meta = l4.load_owner_snapshot(retained_root=retained_root, repo_root=root,
                                     snapshot_dir=folder, pin=pin)
    if not meta:
        raise ValueError("V_OWNER_SNAPSHOT_VERIFICATION_FAILED")
    path = folder / "observations.jsonl"
    stream, stats = l4._stream_verified_observations(
        path, expected_rows_sha256=pin["rows_sha256"], limits=store.resolve_limits(pin),
        session_date=None)
    tracked = {(t, r["observation_id"]): r["metric"] for t, scopes in stream.items()
               for r in scopes.get("consolidated", [])}
    rows = defaultdict(list)
    for ticker, row in _printed_rows(path, pin["rows_sha256"], tracked):
        rows[ticker].append(row)
    profiles = l4.load_layered_entity_profiles()
    excluded = config["entity_classes_not_applicable_corporate_working_capital"]
    results = [_ticker(t, profiles.get(t, "unknown"), excluded, rows[t])
               for t in sorted(set(stream) | set(rows))]
    return dict(schema="vowner_fy_cash_quality/1", surface="LOCAL", authority=l4.AUTHORITY,
                tier=l4.TIER, source_class=l4.SOURCE_CLASS,
                attribution=l4.ATTRIBUTION, distribution_boundary=l4.DISTRIBUTION_BOUNDARY,
                knowledge_clock=l4.KNOWLEDGE_CLOCK, snapshot_identity=meta["snapshot_identity"],
                source_counts=stats, basis="Consolidated FY, vendor-labelled audited. Q4 diagnostic only.",
                does_not_prove=LIMITS, rows=results,
                q4_conflict_count=sum(y.get("q4_conflict_count", 0) for r in results for y in r["years"]))
