"""Local, session-scoped consumers of a verified historical market analysis.

This is a qualification boundary, not the ordinary Daily publisher. It never updates a latest
pointer, a production runtime, or an AI consumer repository. Every artifact carries
``operating_mode = HISTORICAL_BACKFILL`` and the target session separately from the execution time.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from execution_context import ExecutionContext, HISTORICAL_BACKFILL

ANALYSIS_CONTRACT = "historical_backfill_session_market_analysis/v1"

# Feature / use-case fitness for a HISTORICAL_BACKFILL session. One unavailable authority narrows
# only its dependent surface; it never erases the session analysis.
ELIGIBLE = "ELIGIBLE_HISTORICAL_DESCRIPTIVE"
SURFACE_FITNESS: dict[str, dict[str, Any]] = {
    "MARKET_SESSION_ANALYSIS": {"status": ELIGIBLE, "reason_codes": ["VERIFIED_RETAINED_EXACT_SESSION_BARS"]},
    "BREADTH_AND_RETURN_DISTRIBUTION": {"status": ELIGIBLE, "reason_codes": ["RECOVERED_COMPARABLE_COHORT_NOT_OFFICIAL_MARKET"]},
    "SESSION_BAR_STRUCTURE": {"status": ELIGIBLE, "reason_codes": ["TARGET_SESSION_OHLC_RETAINED"]},
    "RELATIVE_VOLUME_PARTICIPATION": {"status": ELIGIBLE, "reason_codes": ["DIMENSIONLESS_SAME_PROVIDER_RATIO_ONLY"]},
    "TECHNICAL_SESSION_ANALYSIS": {"status": ELIGIBLE, "reason_codes": ["OBSERVATIONS_DATED_AT_OR_BEFORE_TARGET_ONLY", "ADJUSTED_RETROSPECTIVE_BASIS"]},
    "MARKET_REGIME_BREADTH_DESCRIPTORS": {"status": ELIGIBLE, "reason_codes": ["EXISTING_RULE_ON_RECOVERED_COHORT"]},
    "SECTOR_GROUP_OVERLAY": {"status": "CURRENT_OVERLAY_NOT_PIT", "reason_codes": ["CLASSIFICATION_ACQUIRED_OR_RETAINED_LATER"]},
    "FOREIGN_FLOW_ANALYSIS": {"status": "ELIGIBLE_QUALIFIED_CHAIN_COHORT_ONLY", "reason_codes": ["DNSE_RETROSPECTIVE_VALUE_ONLY", "FIXED_WATCHLIST_NOT_MARKET_SAMPLE"]},
    "REPRESENTATIVE_TICKER_SELECTION": {"status": ELIGIBLE, "reason_codes": ["DETERMINISTIC_RULES_NOT_RECOMMENDATIONS"]},
    "LIQUIDITY_AND_SIZING": {"status": "BLOCKED", "reason_codes": ["ABSOLUTE_VOLUME_VALUE_UNIT_UNQUALIFIED"]},
    "FUNDAMENTAL_VALUATION_CONTEXT": {"status": "CURRENT_OVERLAY_ONLY_NOT_ATTACHED", "reason_codes": ["TARGET_SESSION_FINANCIAL_KNOWLEDGE_STATE_NOT_RECONSTRUCTABLE"]},
    "CORPORATE_EVENT_CONTEXT": {"status": "BLOCKED_FOR_TARGET_SESSION_PIT", "reason_codes": ["EVENT_KNOWLEDGE_TIME_NOT_RECONSTRUCTED"]},
    "RESEARCH_ACTION_POSTURE": {"status": "BLOCKED_FOR_TARGET_SESSION_PIT", "reason_codes": ["REQUIRES_PIT_DECISION_INPUTS"]},
    "INTEGRATED_INVESTMENT_DECISION": {"status": "BLOCKED_FOR_TARGET_SESSION_PIT", "reason_codes": ["REQUIRED_FRIDAY_KNOWLEDGE_STATE_UNAVAILABLE"]},
    "AI_RESEARCH_HANDOFF": {"status": "LOCAL_RETROSPECTIVE_ONLY", "reason_codes": ["NO_CONSUMER_DELIVERY", "NOT_ORDINARY_DAILY_HANDOFF"]},
    "DASHBOARD": {"status": "LOCAL_SESSION_PAYLOAD_ONLY", "reason_codes": ["NO_PUBLICATION", "NO_LATEST_POINTER"]},
    "M1_LIVE_ACCEPTANCE": {"status": "NOT_ELIGIBLE", "reason_codes": ["ONLY_ORDINARY_DAILY_QUALIFIES"]},
}


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"NOT_AN_OBJECT:{path.name}")
    return value


def identified(prefix: str, body: Mapping[str, Any]) -> dict[str, Any]:
    sha = digest(body)
    return {**body, "artifact_sha256": sha, "artifact_identity": f"{prefix}:{sha}"}


def write_stable(path: Path, value: Mapping[str, Any] | str) -> None:
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8") if isinstance(value, Mapping) else value.encode("utf-8")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"IMMUTABLE_BACKFILL_CONFLICT:{path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def qualify(analysis: Mapping[str, Any], manifest: Mapping[str, Any], recovery: Mapping[str, Any], quality: Mapping[str, Any]) -> None:
    session = analysis.get("target_session")
    if not isinstance(session, str) or not session:
        raise ValueError("TARGET_SESSION_MISSING")
    temporal = analysis.get("temporal") or {}
    required = (
        analysis.get("analysis_contract") == ANALYSIS_CONTRACT
        and analysis.get("operating_mode") == HISTORICAL_BACKFILL
        and analysis.get("source_mode") == "RECOVERY_REPLAY"
        and analysis.get("temporal_claim") == "SESSION_RECONSTRUCTED_NOT_PIT_QUALIFIED"
        and "NOT_PIT_QUALIFIED" in (analysis.get("session_status") or [])
        and temporal.get("target_session") == session
        and temporal.get("known_on_target_session") is False
        and temporal.get("pit_status") == "NOT_PIT_QUALIFIED"
        and analysis.get("m1_live_acceptance_eligible") is False
        and analysis.get("pit_friday_decision_reconstruction") is False
        and analysis.get("is_actionable") is False
        and analysis.get("publication") == "LOCAL_SESSION_ARTIFACTS_ONLY"
        and manifest.get("manifest_identity") == analysis.get("input_manifest_identity")
        and manifest.get("target_session") == session
        and manifest.get("execution_mode") == HISTORICAL_BACKFILL
        and manifest.get("provider_calls") == 0
        and manifest.get("qualification_boundary") == "ALL_RECOVERY_RAW_AND_JOURNALS_REVERIFIED_BEFORE_ANALYSIS"
        and manifest.get("reconstruction_identity") == analysis.get("reconstruction_identity") == recovery.get("artifact_identity")
        and recovery.get("target_session") == session
        and recovery.get("operating_mode") == "RECOVERY_REPLAY"
        and recovery.get("publication") == "FORBIDDEN"
        and recovery.get("reconstruction_complete") is True
        and recovery.get("quality_identity") == manifest.get("quality_identity") == quality.get("artifact_identity")
        and quality.get("target_session", session) == session
        and analysis.get("canonical_content_sha256") == digest(analysis.get("content"))
    )
    if not required:
        raise ValueError("HISTORICAL_BACKFILL_QUALIFICATION_FAILED")
    manifest_body = {k: v for k, v in manifest.items() if k not in {"generated_at", "manifest_content_sha256", "manifest_identity", "volatile_fields_excluded_from_identity"}}
    if digest(manifest_body) != manifest.get("manifest_content_sha256"):
        raise ValueError("ANALYSIS_MANIFEST_IDENTITY_MISMATCH")


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:+.2f}%"


def _num(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def _share(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def session_findings(content: Mapping[str, Any]) -> dict[str, Any]:
    """Mechanical session character from the verified content; every label is rule-derived."""
    b = content["breadth_and_returns"]["breadth"]
    d = content["breadth_and_returns"]["distribution"]
    regime = content.get("market_regime_breadth") or {}
    ind = content["group_overlay"]["industry"]
    if b["declining"] > b["advancing"]:
        direction = "NET_DECLINING"
    elif b["advancing"] > b["declining"]:
        direction = "NET_ADVANCING"
    else:
        direction = "BALANCED"
    return {
        "session_direction": direction,
        "session_direction_rule": "advancing vs declining over RETURN_COMPARABLE_COHORT",
        "median_return": d["median"], "mean_return": d["mean"],
        "return_breadth_descriptor": (regime.get("session_return_breadth") or {}).get("descriptor"),
        "trend_breadth_descriptor": (regime.get("trend_breadth") or {}).get("descriptor"),
        "momentum_breadth_descriptor": (regime.get("momentum_breadth") or {}).get("descriptor"),
        "trend_participation": (regime.get("trend_participation") or {}).get("descriptor"),
        "group_negative_breadth_pattern": ind["negative_breadth_pattern"],
        "group_positive_breadth_pattern": ind["positive_breadth_pattern"],
        "strongest_groups_descriptive": ind["strongest_groups_descriptive"],
        "weakest_groups_descriptive": ind["weakest_groups_descriptive"],
        "rule_basis": "DETERMINISTIC_LABELS_FROM_ANALYSIS_CONTENT_NOT_FORECAST",
    }


def research_summary(session: str, analysis: Mapping[str, Any], quality: Mapping[str, Any], findings: Mapping[str, Any]) -> str:
    c = analysis["content"]
    t = analysis["temporal"]
    b = c["breadth_and_returns"]["breadth"]
    d = c["breadth_and_returns"]["distribution"]
    adj = c["breadth_and_returns"]["adjacent_subcohort"]["breadth"]
    thr = c["breadth_and_returns"]["threshold_counts"]
    rv = c["relative_volume"]
    tech = c["technical"]
    ff = c["foreign_flow"]
    fp = c["price_foreign_flow"]
    reps = c["representative_tickers"]["categories"]
    ind = c["group_overlay"]["industry"]
    L = [
        f"# Stock Lookup session research summary — {session}",
        "",
        "**HISTORICAL_BACKFILL · SESSION_RECONSTRUCTED · NOT_PIT_QUALIFIED.** Reconstructed from DNSE evidence acquired after the session "
        f"({t['acquired_at_min']} .. {t['acquired_at_max']}); executed {t['executed_at']}. Not an Ordinary Daily run; not published; not M1 evidence.",
        "",
        "## Coverage",
        f"- Exact-session bars for {quality['exact_session_count']:,} of {quality['candidate_count']:,} attempted candidates "
        f"(prior-session-only {quality['prior_session_only_count']:,}, provider-rejected {quality['provider_rejected_count']:,}, "
        f"no-history {quality['no_history_count']:,}; transport/rate-limit/unknown "
        f"{quality['transport_failure_count'] + quality['rate_limit_count'] + quality['unknown_count']}). "
        "The candidate list is not an official universe (ACTIVE_UNIVERSE unknown).",
        "",
        "## Breadth and session character",
        f"- {b['advancing']} advanced / {b['declining']} declined / {b['unchanged']} unchanged "
        f"(A/D {_num(b['advance_decline_ratio'])}; positive breadth {_share(b['positive_breadth_share'])}) over the recovered comparable cohort "
        f"(n={b['denominator']}); adjacent-prior-session sub-cohort {adj['advancing']}/{adj['declining']}/{adj['unchanged']}.",
        f"- Median return {_pct(d['median'])}, mean {_pct(d['mean'])}, P10 {_pct(d['p10'])}, P90 {_pct(d['p90'])}; "
        f">+3%: {thr['gt_plus_3pct']['count']}, <−3%: {thr['lt_minus_3pct']['count']}.",
        f"- Session character (rule-derived): `{findings['session_direction']}`, return breadth `{findings['return_breadth_descriptor']}` — "
        "more decliners than advancers but a flat median: a mildly negative, low-conviction session rather than a broad selloff."
        if findings["session_direction"] == "NET_DECLINING" and d["median"] == 0 else
        f"- Session character (rule-derived): `{findings['session_direction']}`, return breadth `{findings['return_breadth_descriptor']}`.",
        "",
        "## Participation",
        f"- Relative volume (n={rv['distribution']['n']}): median {_num(rv['distribution'].get('median'))}x; "
        f">1.0x {_share(rv['levels']['gt_1.0x']['share'])}, ≥1.5x {_share(rv['levels']['ge_1.5x']['share'])}, "
        f"≥2.0x {_share(rv['levels']['ge_2.0x']['share'])}"
        + (" → participation was narrow (most names traded below their own 20-session average)."
           if (rv['distribution'].get('median') or 0) < 1.0 and rv['distribution']['n'] else "."),
        f"- Price×RVOL: up & >1.0x {rv['price_direction_x_rvol']['counts']['price_up__rvol_gt_1.0x']}, "
        f"down & >1.0x {rv['price_direction_x_rvol']['counts']['price_down__rvol_gt_1.0x']}, "
        f"down & ≤1.0x {rv['price_direction_x_rvol']['counts']['price_down__rvol_le_1.0x']}.",
        "",
        "## Technical distribution (adjusted/retrospective basis)",
        f"- Above MA20: {tech['ma20']['above']}/{tech['ma20']['denominator']}; 20-session momentum positive "
        f"{tech['momentum_20d']['positive']}/{tech['momentum_20d']['denominator']} (median {_pct(tech['momentum_20d']['distribution']['median'])}).",
        f"- Existing-rule descriptors: trend `{findings['trend_breadth_descriptor']}`, momentum `{findings['momentum_breadth_descriptor']}`, "
        f"participation `{findings['trend_participation']}`.",
        f"- V3 structure: {', '.join(f'{k} {v}' for k, v in tech['market_structure_state_v3'].items())}.",
        "",
        "## Leadership and weakness (current overlays, not PIT; not sector indices)",
        f"- Groups: negative breadth `{ind['negative_breadth_pattern']}`; positive breadth `{ind['positive_breadth_pattern']}`.",
        f"- Relatively stronger groups: {', '.join(ind['strongest_groups_descriptive'])}. Weaker: {', '.join(ind['weakest_groups_descriptive'])}.",
        f"- Strong price with participation: {', '.join(reps['STRONGEST_PRICE_WITH_PARTICIPATION']['selected']) or '—'}; "
        f"weak price with participation: {', '.join(reps['WEAKEST_PRICE_WITH_PARTICIPATION']['selected']) or '—'} "
        "(mostly thinly traded names; see the analysis for metrics).",
        "",
        "## Foreign flow (11-name owner watchlist; DNSE retrospective VALUE only)",
        f"- Net {ff['totals_vnd']['net'] / 1e9:+,.2f} bn VND (buy {ff['totals_vnd']['buy'] / 1e9:,.2f} / sell {ff['totals_vnd']['sell'] / 1e9:,.2f}); "
        f"{ff['net_buy_count']} net buy, {ff['net_sell_count']} net sell; ranking by net (desc): {', '.join(ff['ranking_net_desc'])}.",
        f"- Price×flow: {', '.join(f'{k} {v}' for k, v in fp['combinations'].items())}. Association only; not a market-wide flow estimate.",
        "",
        "## What cannot be claimed",
        "- Not what Stock Lookup knew or would have decided on the target session (no PIT knowledge state; known_on_target_session = false).",
        f"- Not official VN market breadth or index behavior; {_share(1 - quality['exact_session_count'] / quality['candidate_count'])} of attempted candidates lack an exact-session bar."
        if quality["candidate_count"] and (1 - quality["exact_session_count"] / quality["candidate_count"]) > 0.4 else
        "- Not official VN market breadth or index behavior.",
        "- No Integrated Investment Decision, research action posture, valuation or corporate-event context, liquidity/sizing, probability or target price.",
        "- Sector/exchange labels are later overlays; prices are DNSE adjusted/retrospective, raw-as-traded not promoted.",
        "",
    ]
    return "\n".join(L)


def build_outputs(analysis: Mapping[str, Any], manifest: Mapping[str, Any], recovery: Mapping[str, Any], quality: Mapping[str, Any]) -> dict[str, Any]:
    qualify(analysis, manifest, recovery, quality)
    session = analysis["target_session"]
    content = analysis["content"]
    breadth = content["breadth_and_returns"]["breadth"]
    flow = content["foreign_flow"]
    acquired = recovery["acquisition_time_semantics"]
    context = ExecutionContext(
        mode=HISTORICAL_BACKFILL, target_session=session,
        executed_at=analysis["temporal"]["executed_at"], acquired_at=acquired["acquired_at_max"],
        knowledge_available_at=acquired["acquired_at_max"], pit_status="NOT_PIT_QUALIFIED",
        publication_policy="LOCAL_SESSION_ARTIFACTS_ONLY",
    )
    temporal = {
        "observation_time": session,
        "target_session": session,
        "execution_at": context.executed_at,
        "acquired_at_min": acquired["acquired_at_min"],
        "acquired_at_max": acquired["acquired_at_max"],
        "knowledge_available_at": context.knowledge_available_at,
        "knowledge_rule": "NO_EARLIER_THAN_EACH_SOURCE_ACQUIRED_AT",
        "known_on_target_session": False,
        "source_provenance": "DNSE_RETAINED_RAW_RECOVERY_REPLAY_VERIFIED",
        "pit_status": "NOT_PIT_QUALIFIED",
        "price_basis": recovery["price_basis"],
        "raw_as_traded": "NOT_PROMOTED",
    }
    lineage = {
        "source_recovery_identity": recovery["artifact_identity"],
        "source_quality_identity": quality["artifact_identity"],
        "analysis_identity": analysis["canonical_content_sha256"],
        "analysis_manifest_identity": manifest["manifest_identity"],
    }
    gap = {
        "candidate_count": quality["candidate_count"],
        "exact_session_count": quality["exact_session_count"],
        "prior_session_only_count": quality["prior_session_only_count"],
        "provider_rejected_count": quality["provider_rejected_count"],
        "no_history_count": quality["no_history_count"],
        "coverage_denominator": "ACQUISITION_ATTEMPT_COHORT_NOT_OFFICIAL_UNIVERSE",
        "missing_surfaces": [
            "OFFICIAL_FULL_MARKET_BREADTH", "HISTORICAL_PIT_KNOWLEDGE", "RAW_AS_TRADED_PRICES",
            "ABSOLUTE_LIQUIDITY_AND_SIZING", "PIT_FUNDAMENTALS_VALUATION_AND_CATALYSTS",
            "ACTIONABLE_INTEGRATED_DECISION", "ORDINARY_DAILY_LIVE_ACCEPTANCE",
        ],
    }
    findings = session_findings(content)
    packet = identified("historical_backfill_evidence_packet", {
        "contract_version": "historical_backfill_evidence_packet/v1", "operating_mode": HISTORICAL_BACKFILL,
        "execution_mode": HISTORICAL_BACKFILL, "session_status": analysis["session_status"],
        "target_session": session, "generated_at": context.executed_at, "temporal": temporal, "lineage": lineage,
        "coverage": gap, "surface_fitness": SURFACE_FITNESS, "session_findings": findings,
        "market_regime_breadth": content.get("market_regime_breadth"),
        "market_state_evidence_table": content["market_state_evidence_table"],
        "representative_tickers": content["representative_tickers"],
        "limitations": content["missingness_and_limitations"]["limitations"],
        "provider_calls_in_backfill": 0, "m1_live_acceptance_eligible": context.m1_live_acceptance_eligible,
    })
    posture = identified("historical_backfill_research_posture", {
        "contract_version": "historical_backfill_research_posture/v1", "operating_mode": HISTORICAL_BACKFILL,
        "target_session": session, "evidence_packet_identity": packet["artifact_identity"],
        "research_stance": "RECOVERED_COHORT_BREADTH_NEGATIVE" if breadth["declining"] > breadth["advancing"] else ("RECOVERED_COHORT_BREADTH_POSITIVE" if breadth["advancing"] > breadth["declining"] else "RECOVERED_COHORT_BREADTH_BALANCED"),
        "stance_scope": "DESCRIPTIVE_RECOVERED_COHORT_ONLY",
        "research_action_posture": "NOT_ISSUED_NOT_PIT_QUALIFIED",
        "market_regime": {"status": "DESCRIPTORS_ONLY_EXISTING_RULE", "trend": findings["trend_breadth_descriptor"],
                          "momentum": findings["momentum_breadth_descriptor"], "participation": findings["trend_participation"]},
        "opportunity_surface": "DESCRIPTIVE_REPRESENTATIVES_ONLY_NO_RANKED_ACTIONS",
        "risk_surface": "EVIDENCE_AND_COVERAGE_LIMITATIONS_IN_PACKET",
        "integrated_investment_decision": "NOT_EMITTED_REQUIRED_PIT_AND_AUTHORITY_INPUTS_UNAVAILABLE",
        "is_actionable": False, "m1_live_acceptance_eligible": False,
    })
    handoff = identified("historical_backfill_ai_research_handoff", {
        "contract_version": "historical_backfill_ai_research_handoff/v1", "operating_mode": HISTORICAL_BACKFILL,
        "target_session": session, "evidence_packet_identity": packet["artifact_identity"],
        "research_posture_identity": posture["artifact_identity"],
        "permitted_use": "RETROSPECTIVE_EXPLANATION_AND_RESEARCH_QUESTIONS_ONLY",
        "forbidden_use": ["FRIDAY_PIT_DECISION", "TRADE_RECOMMENDATION", "ORDINARY_DAILY_HANDOFF"],
        "temporal": temporal, "publication": "LOCAL_ONLY", "consumer_delivery": "NOT_ATTEMPTED",
    })
    ticker_rows = {t: {
        "session_return": row.get("session_return"), "rvol20": row.get("rvol20"),
        "technical_alignment": row.get("technical_alignment"),
        "exchange_overlay": row.get("exchange_overlay"), "industry_overlay": row.get("industry_overlay"),
        "observation_time": session, "target_session": session,
        "acquired_at": recovery["per_ticker"][t]["acquired_at"],
        "knowledge_available_at": recovery["per_ticker"][t]["acquired_at"],
        "source_provenance": "DNSE_RETAINED_RAW_RECOVERY_REPLAY_VERIFIED",
        "pit_status": "NOT_PIT_QUALIFIED",
    } for t, row in content["per_ticker"].items()}
    dashboard = identified("historical_backfill_dashboard_session", {
        "contract_version": "historical_backfill_dashboard_session/v1", "operating_mode": HISTORICAL_BACKFILL,
        "is_ordinary_daily": False, "session": session, "execution_date": context.executed_at[:10],
        "badge": "Historical backfill · reconstructed after session · not PIT qualified",
        "session_status": analysis["session_status"],
        "temporal": temporal, "lineage": lineage, "publication": "LOCAL_ONLY_NOT_DEPLOYED",
        "latest_pointer": "NOT_UPDATED", "production_runtime": "NOT_WRITTEN",
        "m1_live_acceptance_eligible": False, "is_actionable": False,
        "surface_fitness": SURFACE_FITNESS, "session_findings": findings,
        "breadth": breadth, "foreign_flow_watchlist": {
            "denominator": flow["denominator"], "totals_vnd": flow["totals_vnd"],
            "net_buy_count": flow["net_buy_count"], "net_sell_count": flow["net_sell_count"],
        }, "market_state_evidence_table": content["market_state_evidence_table"],
        "research_posture_identity": posture["artifact_identity"], "tickers": ticker_rows,
    })
    summary = research_summary(session, analysis, quality, findings)
    return {"evidence_packet.json": packet, "research_posture.json": posture,
            "ai_research_handoff.json": handoff, "dashboard_session.json": dashboard,
            "session_research_summary.md": summary}


def deliver(analysis_root: Path, recovery_root: Path, out: Path) -> dict[str, Any]:
    analysis = read(analysis_root / "deterministic_market_analysis.json")
    manifest = read(analysis_root / "analysis_input_manifest.json")
    recovery = read(recovery_root / "output" / "recovery_session_market_reconstruction.json")
    quality = read(recovery_root / "output" / "recovery_acquisition_quality.json")
    outputs = build_outputs(analysis, manifest, recovery, quality)
    for name, value in outputs.items():
        write_stable(out / name, value)
    return {"status": "OK", "session": analysis["target_session"],
            "artifacts": {k: v.get("artifact_identity") for k, v in outputs.items() if isinstance(v, Mapping)}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--analysis-root", type=Path, required=True)
    parser.add_argument("--recovery-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(deliver(args.analysis_root, args.recovery_root, args.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
