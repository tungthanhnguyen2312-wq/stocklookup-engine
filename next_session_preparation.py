"""Thin, local next-session preparation projection over a qualified historical backfill.

The existing tactical entry rule and relative-momentum percentile conventions supply the
classification. This projection adds evidence eligibility, temporal labels, and future checks.
It is neither a recommendation engine nor an Ordinary Daily publication path.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any, Mapping

from current_market_sector_leadership_context import _percentile
from historical_backfill_delivery import digest, identified, qualify, read, write_stable
from price_structure_breakout_context import NEAR
from sector_relative_research_context import MIN_COHORT_MEMBERS, _bucket
from watchlist_tactical_entry_classifier import RULE_DEFINITIONS, _entry_state_rule

CONTRACT = "next_session_decision_preparation/v1"
STATES = (
    "RELATIVE_STRENGTH_LEADERSHIP", "EARLY_BOTTOM_PROBE_CANDIDATE",
    "CONFIRMATION_REQUIRED", "OVERSOLD_OR_DISLOCATION_UNCONFIRMED",
    "FALLING_KNIFE_AVOID_FOR_NOW", "INSUFFICIENT_EVIDENCE",
)
DISPLAY_LIMIT = 5  # Presentation selection only; all eligible names remain in the machine artifact.


def verify_identity(payload: Mapping[str, Any], label: str) -> None:
    body = {k: v for k, v in payload.items() if k not in {"artifact_sha256", "artifact_identity"}}
    sha = digest(body)
    if payload.get("artifact_sha256") != sha or not str(payload.get("artifact_identity", "")).endswith(":" + sha):
        raise ValueError(f"{label}_IDENTITY_MISMATCH")


def load_baseline(root: Path, recovery_root: Path) -> dict[str, Any]:
    analysis_root, session_root = root / "analysis", root / "session"
    analysis = read(analysis_root / "deterministic_market_analysis.json")
    manifest = read(analysis_root / "analysis_input_manifest.json")
    recovery = read(recovery_root / "output" / "recovery_session_market_reconstruction.json")
    quality = read(recovery_root / "output" / "recovery_acquisition_quality.json")
    qualify(analysis, manifest, recovery, quality)
    # Bounded manifest/file check. The expensive 1,683-journal recovery audit already produced
    # this immutable backfill; this milestone rechecks only its five retained source file hashes.
    for label, item in manifest["files"].items():
        path = Path(item["path"]).resolve()
        if not path.is_relative_to(recovery_root.resolve()) or not path.is_file():
            raise ValueError(f"RETAINED_SOURCE_PATH_INVALID:{label}")
        raw = path.read_bytes()
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"RETAINED_SOURCE_FILE_HASH_MISMATCH:{label}")
    artifacts = {name: read(session_root / f"{name}.json") for name in
                 ("evidence_packet", "research_posture", "ai_research_handoff", "dashboard_session")}
    for name, payload in artifacts.items():
        verify_identity(payload, name.upper())
    if not (session_root / "session_research_summary.md").is_file():
        raise ValueError("SESSION_RESEARCH_SUMMARY_MISSING")
    if artifacts["evidence_packet"].get("lineage", {}).get("analysis_identity") != analysis["canonical_content_sha256"]:
        raise ValueError("EVIDENCE_PACKET_ANALYSIS_LINEAGE_MISMATCH")
    posture = artifacts["research_posture"]
    if posture.get("research_action_posture") != "NOT_ISSUED_NOT_PIT_QUALIFIED":
        raise ValueError("BACKFILL_ACTION_POSTURE_UNEXPECTED")
    if posture.get("evidence_packet_identity") != artifacts["evidence_packet"]["artifact_identity"]:
        raise ValueError("RESEARCH_POSTURE_PACKET_LINEAGE_MISMATCH")
    handoff = artifacts["ai_research_handoff"]
    if (handoff.get("evidence_packet_identity") != artifacts["evidence_packet"]["artifact_identity"]
            or handoff.get("research_posture_identity") != posture["artifact_identity"]
            or handoff.get("consumer_delivery") != "NOT_ATTEMPTED"):
        raise ValueError("AI_HANDOFF_LINEAGE_OR_DELIVERY_MISMATCH")
    dashboard = artifacts["dashboard_session"]
    if (dashboard.get("operating_mode") != "HISTORICAL_BACKFILL"
            or dashboard.get("research_posture_identity") != posture["artifact_identity"]
            or dashboard.get("latest_pointer") not in (None, "NOT_UPDATED")
            or dashboard.get("production_runtime") not in (None, "NOT_WRITTEN")):
        raise ValueError("DASHBOARD_MODE_MISMATCH")
    exact = set(quality["disposition_tickers"]["EXACT_SESSION_OBSERVED"])
    content = analysis["content"]
    if exact != set(content["per_ticker"]) or exact != set(recovery["per_ticker"]):
        raise ValueError("EXACT_SESSION_TICKER_SET_MISMATCH")
    if quality["candidate_count"] != sum(len(v) for v in quality["disposition_tickers"].values()):
        raise ValueError("CANDIDATE_PARTITION_MISMATCH")
    return {"analysis": analysis, "manifest": manifest, "recovery": recovery,
            "quality": quality, "session_artifacts": artifacts}


def condition(metric: str, operator: str, value: Any, *, baseline_session: str,
              basis: str = "SAME_DNSE_ADJUSTED_RETROSPECTIVE_BASIS") -> dict[str, Any]:
    return {"future_metric": metric, "operator": operator, "baseline_value": value,
            "baseline_session": baseline_session, "comparison_basis": basis}


def evidence_reason(ticker: str, row: Mapping[str, Any] | None, rec: Mapping[str, Any] | None,
                    disposition: str) -> str | None:
    if disposition != "EXACT_SESSION_OBSERVED":
        return "NO_EXACT_SESSION_BAR:" + disposition
    if row is None or rec is None:
        return "EXACT_SESSION_ANALYSIS_RECORD_MISSING"
    if row.get("prior_session_class") != "ADJACENT_COHORT_PREVIOUS_SESSION":
        return "NON_ADJACENT_PRIOR_CLOSE"
    if not isinstance(row.get("momentum_20d"), (int, float)) or row.get("close_vs_ma20") not in {"ABOVE", "AT", "BELOW"}:
        return "TECHNICAL_MA20_OR_MOMENTUM_UNAVAILABLE"
    if not isinstance(row.get("rvol20"), (int, float)):
        return "RELATIVE_VOLUME_UNAVAILABLE"
    bar = rec.get("session_bar") or {}
    ma20 = (rec.get("technical_context_latest_20") or {}).get("ma_20")
    if not isinstance(ma20, (int, float)) or ma20 <= 0 or not all(isinstance(bar.get(k), (int, float)) for k in ("open", "high", "low", "close", "volume")):
        return "SESSION_BAR_OR_MA20_LEVEL_UNAVAILABLE"
    return None


def classify(row: Mapping[str, Any], rec: Mapping[str, Any], *, momentum_bucket: str,
             sector_bucket: str | None, market_percentile: float, sector_percentile: float | None,
             rvol_median: float, baseline_session: str, market_denominator: int = 0,
             sector_denominator: int = 0) -> dict[str, Any]:
    bar = rec["session_bar"]
    close = float(bar["close"])
    ma20 = float(rec["technical_context_latest_20"]["ma_20"])
    elevated = row["rvol20"] > rvol_median
    near = abs(close / ma20 - 1) <= NEAR
    today_positive = row["session_return"] > 0
    rule, tactical = _entry_state_rule(
        near_ma20=near, above_ma20=row["close_vs_ma20"] == "ABOVE",
        momentum_positive=row["momentum_20d"] > 0, momentum_bucket=momentum_bucket,
        today_positive=today_positive, elevated_volume=elevated,
        volatility_regime="UNKNOWN", sector_momentum_bucket=sector_bucket,
    )
    # Missing cross-sectional volatility means the canonical rule cannot claim BASE_BUILDING or
    # BREAKOUT_READY. All other states use only the available inputs above.
    if tactical == "EARLY_REVERSAL_CANDIDATE" and today_positive and row["structure"].get("breakout_event") != "BREAKOUT_FAILURE":
        state = "EARLY_BOTTOM_PROBE_CANDIDATE"
    elif (momentum_bucket == "UPPER_QUARTILE" and row["close_vs_ma20"] == "ABOVE"
          and row["momentum_20d"] > 0 and today_positive and elevated
          and sector_bucket in {"UPPER_MIDDLE", "UPPER_QUARTILE"}
          and tactical in {"UPTREND_CONFIRMED", "BREAKOUT_READY"}):
        state = "RELATIVE_STRENGTH_LEADERSHIP"
    elif tactical == "BREAKDOWN_RISK" or (tactical == "DOWNTREND" and momentum_bucket == "LOWER_QUARTILE" and elevated and not today_positive):
        state = "FALLING_KNIFE_AVOID_FOR_NOW"
    elif tactical == "DOWNTREND" or (tactical == "DISTRIBUTION_RISK" and momentum_bucket == "LOWER_QUARTILE"):
        state = "OVERSOLD_OR_DISLOCATION_UNCONFIRMED"
    else:
        state = "CONFIRMATION_REQUIRED"
    # These are research checks, never executable orders or fixed stop losses. Their values are
    # observed 25 September levels, not a 28 September forecast.
    low, high = float(bar["low"]), float(bar["high"])
    def c(metric: str, operator: str, value: Any, *, basis: str = "SAME_DNSE_ADJUSTED_RETROSPECTIVE_BASIS") -> dict[str, Any]:
        return condition(metric, operator, value, baseline_session=baseline_session, basis=basis)
    hold_low = c("session_low", ">=", low)
    reclaim_ma = c("session_close", ">", ma20)
    extend_high = c("session_close", ">", high)
    rvol_confirm = c("rvol20_vs_same_session_cohort_median", ">", "COHORT_MEDIAN", basis="DIMENSIONLESS_SAME_PROVIDER_RATIO")
    if state in {"EARLY_BOTTOM_PROBE_CANDIDATE", "CONFIRMATION_REQUIRED"} and row["close_vs_ma20"] == "BELOW":
        confirmation = [hold_low, reclaim_ma, c("momentum_20d", ">", 0, basis="SAME_TECHNICAL_METHOD")]
    elif state == "RELATIVE_STRENGTH_LEADERSHIP":
        confirmation = [hold_low, extend_high, c("session_close", ">", ma20)]
    elif state == "FALLING_KNIFE_AVOID_FOR_NOW":
        confirmation = [hold_low, reclaim_ma, c("momentum_20d", ">", 0, basis="SAME_TECHNICAL_METHOD")]
    else:
        confirmation = [hold_low, reclaim_ma] if row["close_vs_ma20"] == "BELOW" else [hold_low, extend_high]
    confirmation.append(rvol_confirm)
    invalidation = [c("session_low", "<", low)]
    if state == "RELATIVE_STRENGTH_LEADERSHIP":
        invalidation.append(c("session_close", "<", ma20))
    rebound = ("TECHNICAL_REBOUND_UNCONFIRMED" if tactical == "SELLING_PRESSURE_EASING" and today_positive and row["momentum_20d"] < 0
               else "STABILIZATION_UNCONFIRMED" if tactical == "SELLING_PRESSURE_EASING" else "NOT_IDENTIFIED")
    warnings = ["HISTORICAL_BACKFILL_NOT_PIT_QUALIFIED", "ADJUSTED_RETROSPECTIVE_PRICE_NOT_RAW_AS_TRADED",
                "SOURCE_PRICE_UNIT_UNDOCUMENTED", "NO_ACTIONABLE_POSTURE_OR_SIZING",
                "SECTOR_LABEL_CURRENT_OVERLAY_NOT_PIT" if row.get("industry_overlay") else "SECTOR_OVERLAY_UNAVAILABLE",
                "CROSS_SECTIONAL_VOLATILITY_UNAVAILABLE_CANONICAL_BASE_AND_BREAKOUT_STATES_NOT_CLAIMED"]
    return {
        "eligibility": "ELIGIBLE", "preparation_state": state, "tactical_state": tactical,
        "tactical_rule_id": rule, "tactical_rule": RULE_DEFINITIONS[rule],
        "rebound_assessment": rebound,
        "technical_state": row["structure"],
        "sector_context": {"industry_overlay": row.get("industry_overlay"), "temporal_status": "CURRENT_OVERLAY_NOT_PIT",
                           "sector_momentum_bucket": sector_bucket, "sector_percentile": sector_percentile,
                           "sector_denominator": sector_denominator},
        "relative_strength_context": {"market_momentum_bucket": momentum_bucket,
                                      "market_percentile": market_percentile,
                                      "market_denominator": market_denominator,
                                      "method": "current_market_sector_leadership_context._percentile + sector_relative_research_context._bucket"},
        "participation_context": {"rvol20": row["rvol20"], "eligible_cohort_median_rvol20": rvol_median,
                                  "above_cohort_median": elevated, "liquidity_sizing_authority": "BLOCKED"},
        "confirmation_conditions": confirmation, "confirmation_logic": "ALL_CONDITIONS_RESEARCH_CHECK",
        "confirmation_semantics": "RECONSIDER_ONLY_NOT_ENTRY" if state in {"FALLING_KNIFE_AVOID_FOR_NOW", "OVERSOLD_OR_DISLOCATION_UNCONFIRMED"} else "POTENTIAL_SETUP_UPGRADE_NOT_ENTRY",
        "invalidation_conditions": invalidation, "invalidation_logic": "ANY_CONDITION_TRIGGERS_REVIEW",
        "supporting_feature_values": {"session_bar": bar, "ma20": ma20, "momentum_20d": row["momentum_20d"],
                                      "session_return": row["session_return"], "close_location_value": row.get("close_location_value")},
        "warnings": warnings,
    }


def build(baseline: Mapping[str, Any], intended_next_session: str) -> dict[str, Any]:
    analysis, recovery, quality = (baseline[k] for k in ("analysis", "recovery", "quality"))
    session = analysis["target_session"]
    if date.fromisoformat(intended_next_session) <= date.fromisoformat(session):
        raise ValueError("NEXT_SESSION_MUST_FOLLOW_BASELINE")
    baseline_label = date.fromisoformat(session).strftime("%d/%m")
    next_label = date.fromisoformat(intended_next_session).strftime("%d/%m")
    content = analysis["content"]
    rows = content["per_ticker"]
    by_disposition = {ticker: disposition for disposition, names in quality["disposition_tickers"].items() for ticker in names}
    reasons = {ticker: evidence_reason(ticker, rows.get(ticker), recovery["per_ticker"].get(ticker), by_disposition[ticker])
               for ticker in sorted(by_disposition)}
    eligible = [t for t in sorted(by_disposition) if reasons[t] is None]
    if not eligible:
        raise ValueError("NO_NEXT_SESSION_PREPARATION_ELIGIBLE_TICKERS")
    rvol_median = median(rows[t]["rvol20"] for t in eligible)
    market_momentum = [rows[t]["momentum_20d"] for t in eligible]
    sectors: dict[str, list[float]] = defaultdict(list)
    for t in eligible:
        if rows[t].get("industry_overlay"):
            sectors[rows[t]["industry_overlay"]].append(rows[t]["momentum_20d"])
    records: dict[str, dict[str, Any]] = {}
    for ticker in sorted(by_disposition):
        base = {"ticker": ticker, "baseline_session": session,
                "intended_next_session": intended_next_session, "execution_mode": "NEXT_SESSION_PREPARATION_FROM_HISTORICAL_BACKFILL",
                "temporal_status": "SESSION_RECONSTRUCTED_NOT_PIT_QUALIFIED",
                "evidence_identities": {"analysis_content_sha256": analysis["canonical_content_sha256"],
                                        "reconstruction": recovery["artifact_identity"],
                                        "evidence_packet": baseline["session_artifacts"]["evidence_packet"]["artifact_identity"]}}
        if reasons[ticker] is not None:
            records[ticker] = {**base, "eligibility": "EXCLUDED", "exclusion_reason": reasons[ticker],
                               "preparation_state": "INSUFFICIENT_EVIDENCE", "confirmation_conditions": [],
                               "invalidation_conditions": [], "warnings": ["NO_NEXT_SESSION_THESIS_FROM_UNQUALIFIED_EVIDENCE"]}
            continue
        row, rec = rows[ticker], recovery["per_ticker"][ticker]
        market_percentile = _percentile(market_momentum, row["momentum_20d"])
        market_bucket = _bucket(market_percentile)
        sector_values = sectors.get(row.get("industry_overlay"), [])
        sector_percentile = (_percentile(sector_values, row["momentum_20d"])
                             if len(sector_values) >= MIN_COHORT_MEMBERS else None)
        sector_bucket = _bucket(sector_percentile) if sector_percentile is not None else None
        classified = classify(row, rec, momentum_bucket=market_bucket,
                              sector_bucket=sector_bucket, market_percentile=market_percentile,
                              sector_percentile=sector_percentile, rvol_median=rvol_median,
                              baseline_session=session, market_denominator=len(market_momentum),
                              sector_denominator=len(sector_values))
        records[ticker] = {**base, **classified, "acquired_at": rec["acquired_at"],
                           "knowledge_available_at": rec["acquired_at"],
                           "observation_time": session, "source_provenance": "VERIFIED_DNSE_RECOVERY_RAW"}
    exclusion_counts = dict(sorted(Counter(reason for reason in reasons.values() if reason is not None).items()))
    state_counts = dict(sorted(Counter(r["preparation_state"] for r in records.values()).items()))
    technically_analyzable = sum(isinstance(r.get("momentum_20d"), (int, float)) and r.get("close_vs_ma20") in {"ABOVE", "AT", "BELOW"} for r in rows.values())
    regime = content["market_regime_breadth"]
    baseline_market = {
        "breadth": content["breadth_and_returns"]["breadth"],
        "median_rvol20": content["relative_volume"]["distribution"]["median"],
        "above_ma20_count": regime["trend_breadth"]["input_statistics"]["positive_count"],
        "positive_momentum20_count": regime["momentum_breadth"]["input_statistics"]["positive_count"],
        "technical_denominator": regime["trend_breadth"]["input_statistics"]["denominator"],
        "above_ma20_share": regime["trend_breadth"]["input_statistics"]["positive_share"],
        "positive_momentum20_share": regime["momentum_breadth"]["input_statistics"]["positive_share"],
        "return_breadth_descriptor": regime["session_return_breadth"]["descriptor"],
        "trend_breadth_descriptor": regime["trend_breadth"]["descriptor"],
        "momentum_breadth_descriptor": regime["momentum_breadth"]["descriptor"],
        "participation_descriptor": regime["trend_participation"]["descriptor"],
        "stronger_industry_overlays": content["group_overlay"]["industry"]["strongest_groups_descriptive"],
        "weaker_industry_overlays": content["group_overlay"]["industry"]["weakest_groups_descriptive"],
        "net_positive_industry_groups": content["group_overlay"]["industry"]["net_positive_group_count"],
    }
    playbook = {
        "recovery_confirmation": [
            f"{next_label} advancers exceed decliners over a qualified exact-session comparable cohort",
            f"above-MA20 count and positive-20-session-momentum count exceed {baseline_label} baselines on comparable denominators",
            f"median relative volume exceeds the {baseline_label} baseline without down-session concentration",
            f"leadership broadens beyond the {baseline_label} stronger industry overlays; candidate lows hold and MA20/pivot checks pass",
        ],
        "weak_rebound": [
            f"{next_label} advancers exceed decliners but above-MA20 or positive-momentum participation does not improve",
            f"median relative volume remains at or below the {baseline_label} baseline, or strength stays concentrated in a few groups",
            f"price rebounds fail MA20/pivot confirmation while {baseline_label} lows hold",
        ],
        "breakdown_continuation": [
            f"{next_label} decliners exceed advancers with lower above-MA20 and positive-momentum counts",
            f"{baseline_label} lows break among prepared names with above-median relative volume",
            f"previous leaders lose MA20 or their {baseline_label} lows; risk posture requires fresh Ordinary Daily evidence",
        ],
        "comparison_rule": f"Compare only qualified same-method, same-basis and cohort-labelled {next_label} observations; missing axes remain UNKNOWN.",
        "machine_checks": {
            "recovery_confirmation": {"all": [
                {"future_metric": "advancing", "operator": ">", "other_future_metric": "declining"},
                {"future_metric": "above_ma20_share", "operator": ">", "baseline_value": baseline_market["above_ma20_share"]},
                {"future_metric": "positive_momentum20_share", "operator": ">", "baseline_value": baseline_market["positive_momentum20_share"]},
                {"future_metric": "median_rvol20", "operator": ">", "baseline_value": baseline_market["median_rvol20"]},
            ]},
            "weak_rebound": {"all": [
                {"future_metric": "advancing", "operator": ">", "other_future_metric": "declining"},
                {"any": [
                    {"future_metric": "above_ma20_share", "operator": "<=", "baseline_value": baseline_market["above_ma20_share"]},
                    {"future_metric": "positive_momentum20_share", "operator": "<=", "baseline_value": baseline_market["positive_momentum20_share"]},
                    {"future_metric": "median_rvol20", "operator": "<=", "baseline_value": baseline_market["median_rvol20"]},
                ]},
            ]},
            "breakdown_continuation": {"all": [
                {"future_metric": "declining", "operator": ">", "other_future_metric": "advancing"},
                {"future_metric": "above_ma20_share", "operator": "<", "baseline_value": baseline_market["above_ma20_share"]},
                {"future_metric": "positive_momentum20_share", "operator": "<", "baseline_value": baseline_market["positive_momentum20_share"]},
            ]},
        },
    }
    body = {
        "contract_version": CONTRACT, "baseline_session": session, "intended_next_session": intended_next_session,
        "execution_mode": "NEXT_SESSION_PREPARATION_FROM_HISTORICAL_BACKFILL",
        "publication": "LOCAL_ONLY", "provider_calls": 0, "m1_live_acceptance_eligible": False,
        "is_actionable": False, "pit_status": "NOT_PIT_QUALIFIED",
        "evidence_identities": {"analysis_content_sha256": analysis["canonical_content_sha256"],
                                "analysis_manifest": baseline["manifest"]["manifest_identity"],
                                "evidence_packet": baseline["session_artifacts"]["evidence_packet"]["artifact_identity"],
                                "recovery_reconstruction": recovery["artifact_identity"]},
        "coverage": {"total_attempted": quality["candidate_count"], "exact_session": quality["exact_session_count"],
                     "technically_analyzable": technically_analyzable, "next_session_prep_eligible": len(eligible),
                     "excluded_by_reason": exclusion_counts, "preparation_state_counts": state_counts},
        "baseline_market": baseline_market, "market_playbook": playbook, "records": records,
        "warnings": ["RESEARCH_PREPARATION_ONLY_NO_BUY_SELL_ORDER", "HISTORICAL_BACKFILL_NOT_PIT_QUALIFIED",
                     "SECTOR_CLASSIFICATION_CURRENT_OVERLAY_NOT_PIT", "SOURCE_PRICE_UNIT_UNDOCUMENTED",
                     "NO_NEW_PROVIDER_ACQUISITION", "NO_PRODUCTION_OR_LATEST_POINTER_MUTATION"],
    }
    return identified("next_session_decision_preparation", body)


def shortlist(product: Mapping[str, Any]) -> dict[str, Any]:
    records = product["records"]
    def key(row: Mapping[str, Any]) -> tuple[float, float, str]:
        relative = row["relative_strength_context"]
        sector = row["sector_context"]["sector_percentile"]
        return (-relative["market_percentile"], -(sector if sector is not None else -1), row["ticker"])
    by_state: dict[str, list[dict[str, Any]]] = {}
    for state in STATES[:-1]:
        pool = [r for r in records.values() if r["preparation_state"] == state]
        if state == "FALLING_KNIFE_AVOID_FOR_NOW":
            pool.sort(key=lambda r: (r["relative_strength_context"]["market_percentile"], r["ticker"]))
        elif state == "CONFIRMATION_REQUIRED":
            pool.sort(key=lambda r: (0 if r["rebound_assessment"] == "TECHNICAL_REBOUND_UNCONFIRMED" else 1, *key(r)))
        else:
            pool.sort(key=key)
        by_state[state] = pool[:DISPLAY_LIMIT]
    return identified("next_session_preparation_watchlist", {
        "contract_version": "next_session_preparation_watchlist/v1",
        "baseline_session": product["baseline_session"],
        "intended_next_session": product["intended_next_session"],
        "execution_mode": product["execution_mode"], "temporal_status": "NOT_PIT_QUALIFIED",
        "source_preparation_identity": product["artifact_identity"],
        "selection_rule": "Deterministic per-state presentation selection; no ranking or recommendation authority",
        "display_limit_per_state": DISPLAY_LIMIT, "states": by_state,
    })


def render_markdown(product: Mapping[str, Any], watch: Mapping[str, Any]) -> str:
    market, coverage = product["baseline_market"], product["coverage"]
    baseline_label = date.fromisoformat(product["baseline_session"]).strftime("%d/%m")
    next_label = date.fromisoformat(product["intended_next_session"]).strftime("%d/%m")
    lines = [f"# {next_label} next-session preparation from {product['baseline_session']}", "",
             "Historical backfill; retrospective and not PIT qualified. Research checks only.", "",
             "Numeric levels use DNSE adjusted retrospective source units, not executable trade prices; compare only on a matching basis.", "",
             "## MARKET SETUP", "",
             f"Recovered cohort: {market['breadth']['advancing']} up / {market['breadth']['declining']} down / {market['breadth']['unchanged']} unchanged; median RVOL {market['median_rvol20']:.2f}x.",
             f"Trend {market['trend_breadth_descriptor']}; momentum {market['momentum_breadth_descriptor']}; participation {market['participation_descriptor']}.",
             "Stronger current industry overlays: " + ", ".join(market["stronger_industry_overlays"]) + ".",
             "Weaker current industry overlays: " + ", ".join(market["weaker_industry_overlays"]) + ".", ""]
    headings = [
        ("EARLY_BOTTOM_PROBE_CANDIDATE", "POTENTIAL EARLY-BOTTOM / PROBE CANDIDATES"),
        ("CONFIRMATION_REQUIRED", "CONFIRMATION WATCHLIST"),
        ("RELATIVE_STRENGTH_LEADERSHIP", "RELATIVE-STRENGTH LEADERS"),
        ("FALLING_KNIFE_AVOID_FOR_NOW", "FALLING-KNIFE / AVOID"),
    ]
    for state, heading in headings:
        lines += [f"## {heading}", ""]
        selected = watch["states"][state]
        if not selected:
            lines.append("No qualified name selected.")
        for row in selected:
            features = row["supporting_feature_values"]
            def value(c: Mapping[str, Any]) -> str:
                v = c["baseline_value"]
                return f"{v:.6g}" if isinstance(v, float) else str(v)
            confirm = "; ".join(f"{c['future_metric']} {c['operator']} {value(c)}" for c in row["confirmation_conditions"])
            invalidate = "; ".join(f"{c['future_metric']} {c['operator']} {value(c)}" for c in row["invalidation_conditions"])
            lines += [f"- **{row['ticker']}** — {row['tactical_state']} ({row['tactical_rule_id']}); {baseline_label} return {features['session_return']:+.2%}, momentum20 {features['momentum_20d']:+.2%}, RVOL {row['participation_context']['rvol20']:.2f}x.",
                      f"  - {next_label} {'reconsider' if row['confirmation_semantics'] == 'RECONSIDER_ONLY_NOT_ENTRY' else 'confirm'}: {confirm}.", f"  - Invalidate/review: {invalidate}."]
            if row["rebound_assessment"] == "TECHNICAL_REBOUND_UNCONFIRMED":
                lines.append("  - Technical rebound only; reversal is unconfirmed.")
        lines.append("")
    lines += [f"## {next_label} CONFIRMATION CHECKLIST", ""]
    for key, title in (("recovery_confirmation", "Recovery confirmation"), ("weak_rebound", "Weak rebound"),
                       ("breakdown_continuation", "Breakdown continuation")):
        lines.append(f"### {title}")
        lines.extend(f"- {item}" for item in product["market_playbook"][key])
        lines.append("")
    lines += [f"Coverage: {coverage['next_session_prep_eligible']} eligible / {coverage['exact_session']} exact-session / {coverage['total_attempted']} attempted; {coverage['technically_analyzable']} technically analyzable.",
              "All thresholds are research comparisons on the same adjusted price basis; the source price unit is undocumented. No executable price, size, probability, or Friday PIT claim is made.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backfill-root", type=Path, required=True)
    parser.add_argument("--recovery-root", type=Path, required=True)
    parser.add_argument("--next-session", required=True)
    args = parser.parse_args()
    root = args.backfill_root.resolve()
    baseline = load_baseline(root, args.recovery_root.resolve())
    product = build(baseline, args.next_session)
    watch = shortlist(product)
    output = root / f"next-session-{args.next_session}"
    if output.exists() and (output.is_symlink() or output.resolve().parent != root):
        raise ValueError("NEXT_SESSION_OUTPUT_ROOT_REDIRECTED")
    write_stable(output / "next_session_preparation.json", product)
    write_stable(output / "next_session_watchlist.json", watch)
    write_stable(output / "next_session_market_playbook.md", render_markdown(product, watch))
    print(json.dumps({"status": "OK", "artifact_identity": product["artifact_identity"],
                      "watchlist_identity": watch["artifact_identity"], "coverage": product["coverage"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
