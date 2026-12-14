"""Local, descriptive FY cash quality from retained V-OWNER observations."""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path


PAID = "consolidated_cash_distributions_incl_possible_nci"
AFTER = "cfo_after_reported_capex"
BALANCES = ("total_equity", "nci", "short", "long")
OFFICIAL_CONTRADICTIONS = (
    dict(ticker="DXG", fiscal_year=2025, field="parent_pat",
         vendor_value=363_941_990_827, official_value=230_881_012_655,
         document_sha256="b4383cff611c43a7d26f6d9b6a3a72c3d0273975b8781b41f1fd43daf58d8e30",
         pdf_page=10, line_code="61"),
    dict(ticker="NVL", fiscal_year=2025, field="parent_pat",
         vendor_value=1_861_407_508_211, official_value=1_743_741_158_759,
         document_sha256="8a1cb94cbe9ef5d98550ef6ab734f54f99ecb9376f43c8aa4a3662cd6d5d0353",
         pdf_page=12, line_code="61"),
)
# L4 metric, printed MS when present on this template.
LINES = {
    "parent_pat": ("parent_profit_after_tax", None),
    "total_pat": ("group_profit_after_tax", "60"),
    "cfo": ("operating_cash_flow", "20"),
    "trading_securities_change": ("trading_securities_change", "13"),
    "reported_capex": ("reported_capex", "21"),
    "ms36": ("cash_dividends_paid", "36"),
    "short": ("borrowings_and_finance_leases_short", "321"),
    "long": ("borrowings_and_finance_leases_long", "339"),
    "total_equity": ("total_equity", "400"),
    "nci": ("noncontrolling_equity", None),
}
PARENT_PAT_LIMIT = ("Equality with total PAT under material NCI indicates a probable vendor cell defect; "
                    "the year is withheld, not corrected.")
LIMITS = {
    "PAT_UP_CFO_DOWN": "Divergence does not establish earnings manipulation. " + PARENT_PAT_LIMIT,
    "CFO_TO_TOTAL_PAT": "A ratio below one does not establish default.",
    "DEBT_UP_CFO_WEAK": "Relative growth does not establish distress or use of proceeds.",
    "DISTRIBUTION_EXCEEDS_CFO": "Group cash paid may include NCI and cannot establish DPS.",
    "DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX": "Opening cash and other funding are excluded. Two years cannot establish dividend sustainability.",
    "SELF_FUNDING_GAP": "MS21 alone does not measure all investment or cash available to equity.",
}
# Metric limits are displayed with the flag limits but are not flags.
METRIC_LIMITS = {
    "AVERAGE_PARENT_ROE": ("One annual value per adjacent FY pair. V-OWNER history starts at FY2024, so most issuers have one value, "
                           "so it cannot establish an ROE trend, a multi-year average, reinvestment returns or CAGR. "
                           "Parent equity is MS400 minus NCI as printed. " + PARENT_PAT_LIMIT),
}


def _printed_rows(path, digest, tracked, session_date=None):
    """Restore printed codes and supplemental CF lines under the identical byte pin."""
    from stocklookup_core.decision import vowner_fundamental_trends as l4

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
            if session_date is not None:
                disclosed = l4._parse_vendor_date(row.get("vendor_disclosure_date"))
                if disclosed and disclosed > session_date:
                    continue
            if row["statement"] == "CF" and row["printed_ms_code"] == "21":
                metric = "reported_capex"
            elif (row["statement"] == "CF" and row["printed_ms_code"] == "13"
                  and "chung khoan kinh doanh" in l4._fold(row["item"])):
                metric = "trading_securities_change"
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


def _resolve(rows, *, outflow=False):
    observed = [r for r in rows if not r["is_blank"]
                and type(r["value"]) in (int, float) and math.isfinite(r["value"])]
    values = {r["value"] for r in observed}
    ids = [r["observation_id"] for r in observed or rows]
    if len(values) != 1:
        return _cell(None, ids, "CONFLICT" if values else "MISSING")
    value = values.pop()
    if outflow and value > 0:
        return _cell(None, ids, "UNEXPECTED_OUTFLOW_SIGN")
    return _cell(value, ids)


def _derive(rule, function, **inputs):
    values = {k: v["value"] for k, v in inputs.items()}
    ids = [oid for v in inputs.values() for oid in v["observation_ids"]]
    if any(v.get("reason") == "SUSPECT_PARENT_PAT" for v in inputs.values()):
        return dict(_cell(None, ids, "SUSPECT_PARENT_PAT"), rule=rule, inputs=values)
    missing = None in values.values()
    value = None if missing else function(**values)
    # A rejected outflow sign stays visible downstream instead of collapsing into MISSING_INPUT.
    sign = any(v["value"] is None and v.get("reason") == "UNEXPECTED_OUTFLOW_SIGN" for v in inputs.values())
    reason = ("UNEXPECTED_OUTFLOW_SIGN" if sign else "MISSING_INPUT") if missing else "INELIGIBLE_BASE"
    return dict(_cell(value, ids, reason),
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


def _diagnostics(metrics, flags, unit):
    notes = []
    ratio = flags["CFO_TO_TOTAL_PAT"]["value"]
    if ratio is not None and abs(ratio) > 4:
        notes.append("EXTREME_CFO_TO_TOTAL_PAT")
    paid = metrics[PAID]["value"]
    if unit.strip().upper() in ("1 VND", "VND") and paid is not None and 0 < paid < 100_000_000:
        notes.append("SMALL_GROUP_DISTRIBUTION_VND")
    cfo = metrics["cfo"]["value"]
    change = metrics["trading_securities_change"]["value"]
    if None not in (cfo, change) and change > cfo > 0:
        notes.append("TRADING_SECURITIES_RELEASE_EXCEEDS_CFO")
    return notes


def _ticker(ticker, entity, excluded, rows):
    from stocklookup_core.decision import vowner_fundamental_trends as l4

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
        m = {k: _resolve(groups[year, unit, "FY", k], outflow=k in ("reported_capex", "ms36"))
             for k in LINES}
        q4 = {k: _resolve(groups[year, unit, "Q4", k]) for k in BALANCES}
        conflicts = [k for k in BALANCES if None not in (q4[k]["value"], m[k]["value"])
                     and q4[k]["value"] != m[k]["value"]]
        parent, total, nci, equity = (m[k]["value"] for k in ("parent_pat", "total_pat", "nci", "total_equity"))
        pat_notes = []
        if (parent is not None and parent == total and nci is not None
                and equity is not None and equity > 0 and 20 * abs(nci) >= equity):
            pat_notes.append("PARENT_PAT_IDENTICAL_TO_TOTAL_WITH_MATERIAL_NCI")
        for entry in OFFICIAL_CONTRADICTIONS:
            if (entry["ticker"] == ticker and entry["fiscal_year"] == year
                    and entry["field"] == "parent_pat" and entry["vendor_value"] == parent):
                m["parent_pat"]["official_evidence"] = {
                    k: entry[k] for k in ("document_sha256", "pdf_page", "line_code", "official_value")
                }
                pat_notes.append("PARENT_PAT_CONTRADICTED_BY_AUDITED_STATEMENT")
                break
        if pat_notes:
            # Preserve the printed amount for lineage, but withhold its use in both FY pairs.
            m["parent_pat"].update(status="UNAVAILABLE", reason="SUSPECT_PARENT_PAT")
        flags = _measure(m, history.get((year - 1, unit), {}))
        for key in conflicts:
            m[key]["warning"] = "Q4_BALANCE_DIFFERS"
        history[year, unit] = m
        window = 1
        while (year - window, unit) in history:
            window += 1
        out["years"].append(dict(
            year=year, unit=unit, currency=info[2], status="AVAILABLE",
            metrics=m, flags=flags, q4_balances=q4, q4_conflicts=conflicts,
            diagnostics=pat_notes + _diagnostics(m, flags, unit),
            q4_conflict_count=len(conflicts), evidence_window_years=window,
            cycle_sufficiency="INSUFFICIENT_FOR_THROUGH_CYCLE" if window < 5 else "NOT_ASSESSED"))
    return dict(out, status="AVAILABLE" if history else "UNAVAILABLE",
                years_count=len({y for y, _ in history}),
                flag_years_count={
                    key: len({y["year"] for y in out["years"] if "flags" in y
                              and y["flags"][key]["value"] is not None})
                    for key in LIMITS})


def build_vowner_fy_cash_quality(retained_root: Path, *, repo_root=None, rights=None,
                                session_pin=None, session_date=None) -> dict:
    from stocklookup_core.decision import vowner_fundamental_trends as l4

    root = repo_root or l4._repo_root()
    config = l4.load_trends_config(root)
    allowed, reason = l4._check_surface_rights(
        l4.load_rights() if rights is None else rights, surface="LOCAL", repo_root=root)
    if not allowed:
        raise PermissionError(reason)
    store = l4.owner_store
    explicit = l4._build_session_pin(session_pin) if session_pin is not None else None
    pin = store.resolve_active_snapshot(retained_root=retained_root, repo_root=root, pin=explicit)
    if not pin:
        raise ValueError("V_OWNER_SNAPSHOT_DISABLED")
    folder = Path(pin["folder"])
    _, meta = l4.load_owner_snapshot(retained_root=retained_root, repo_root=root,
                                     snapshot_dir=folder, pin=pin)
    if not meta or (session_pin is not None and
                    meta["snapshot_identity"] != session_pin.get("snapshot_identity")):
        raise ValueError("V_OWNER_SNAPSHOT_VERIFICATION_FAILED")
    path = folder / "observations.jsonl"
    stream, stats = l4._stream_verified_observations(
        path, expected_rows_sha256=pin["rows_sha256"], limits=store.resolve_limits(pin),
        session_date=session_date)
    tracked = {(t, r["observation_id"]): r["metric"] for t, scopes in stream.items()
               for r in scopes.get("consolidated", [])}
    rows = defaultdict(list)
    for ticker, row in _printed_rows(path, pin["rows_sha256"], tracked, session_date):
        rows[ticker].append(row)
    profiles = l4.load_layered_entity_profiles()
    excluded = config["entity_classes_not_applicable_corporate_working_capital"]
    results = [_ticker(t, profiles.get(t, "unknown"), excluded, rows[t])
               for t in sorted(set(stream) | set(rows))]
    counts = {k: sum(k in y.get("q4_conflicts", ()) for r in results for y in r["years"])
              for k in BALANCES}
    return dict(schema="vowner_fy_cash_quality/1", surface="LOCAL", authority=l4.AUTHORITY,
                tier=l4.TIER, source_class=l4.SOURCE_CLASS,
                attribution=l4.ATTRIBUTION, distribution_boundary=l4.DISTRIBUTION_BOUNDARY,
                knowledge_clock=l4.KNOWLEDGE_CLOCK, snapshot_identity=meta["snapshot_identity"],
                source_counts=stats, basis="Consolidated FY, vendor-labelled audited. Q4 diagnostic only.",
                does_not_prove=dict(LIMITS, **METRIC_LIMITS), rows=results,
                q4_conflicts_by_field=counts, q4_conflict_count=sum(counts.values()))


def build_local_fy_cash_quality_section(retained_root: Path, *, session: str, session_pin,
                                        rights, repo_root: Path | None = None) -> dict:
    """Session-frozen LOCAL Dashboard section. Never fall back to a live snapshot."""
    from stocklookup_core.decision import vowner_fundamental_trends as l4

    base = dict(schema="local_fy_cash_quality/1", surface="LOCAL", session=session)
    try:
        date = l4._parse_iso_date(session)
        if not date or not session_pin or session_pin.get("enabled") is False or rights is None:
            return dict(base, status="UNAVAILABLE", reason="INVALID_SESSION_INPUT", rows=[])
        report = build_vowner_fy_cash_quality(
            retained_root, repo_root=repo_root, rights=rights,
            session_pin=session_pin, session_date=date)
        if not any(row["status"] == "AVAILABLE" for row in report["rows"]):
            return dict(base, status="UNAVAILABLE", reason="NO_ELIGIBLE_FY", rows=[])
        return dict(report, **base, status="AVAILABLE", reason=None)
    except Exception as exc:
        # Display-only boundary. Do not leak paths or source data in errors.
        reason = "LOCAL_RIGHTS_DENIED" if isinstance(exc, PermissionError) else "FY_BUILD_FAILED"
        return dict(base, status="UNAVAILABLE", reason=reason, rows=[])
