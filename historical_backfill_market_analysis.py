"""Deterministic session-market analysis over qualified RECOVERY_REPLAY evidence.

Read-only over retained recovery evidence and the working code checkout. No provider calls, no production
reads beyond git metadata, no writes outside ``--out``. Every metric exposes its own denominator.

Usage:
    python deterministic_market_analysis.py --code-root <worktree at frozen HEAD> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

sys.dont_write_bytecode = True

ANALYSIS_CONTRACT = "historical_backfill_session_market_analysis/v1"
ANALYSIS_KIND = "HISTORICAL_BACKFILL_SESSION_MARKET_ANALYSIS"
EXECUTION_MODE = "HISTORICAL_BACKFILL"
SOURCE_MODE = "RECOVERY_REPLAY"
TEMPORAL_CLAIM = "SESSION_RECONSTRUCTED_NOT_PIT_QUALIFIED"
PUBLICATION_POLICY = "LOCAL_SESSION_ARTIFACTS_ONLY"

# ---- Analysis-contract parameters (declared, not technical thresholds) -----------------------------
RETURN_BUCKETS = (0.01, 0.02, 0.03)          # strict > +x and strict < -x
FLOAT_GUARD = 1e-12                          # guards float representation at exact bucket edges
RVOL_LEVELS = (1.0, 1.5, 2.0)                # ">1.0" strict; ">=1.5", ">=2.0"
CLV_UPPER_QUARTILE = 0.75                    # close location >= 0.75 of own high-low range
CLV_LOWER_QUARTILE = 0.25                    # close location <= 0.25 of own high-low range
WIDE_RANGE_RULE = "RANGE_OVER_PRIOR_CLOSE_AT_OR_ABOVE_COHORT_P75"
SMALL_SAMPLE_MIN_COMPARABLE = 10             # group overlay small-sample flag
BREADTH_PATTERN_BROAD_SHARE = 2 / 3          # share of adequate groups for BROAD
BREADTH_PATTERN_CONCENTRATED_SHARE = 1 / 3   # share of adequate groups for CONCENTRATED
QUANTILE_METHOD = "LINEAR_INTERPOLATION_INCLUSIVE_(n-1)*q"
DISPERSION_METHOD = "POPULATION_STANDARD_DEVIATION_PSTDEV"
SELECTION_LIMITS = {"STRONGEST_PRICE_WITH_PARTICIPATION": 4, "WEAKEST_PRICE_WITH_PARTICIPATION": 4,
                    "STRONG_PRICE_WEAK_PARTICIPATION": 3, "UNUSUAL_VOLUME_WITH_MUTED_PRICE": 3}

VN_TZ = timezone(timedelta(hours=7))


class EvidenceIntegrityError(RuntimeError):
    """Retained evidence does not reconcile -> BLOCKED_EVIDENCE_INTEGRITY."""


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, code: str) -> None:
    if not condition:
        raise EvidenceIntegrityError(code)


def artifact_digest(payload: Mapping[str, Any], exclude: Iterable[str] = ()) -> str:
    body = {k: v for k, v in payload.items() if k not in {"artifact_sha256", "artifact_identity", *exclude}}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


# ---- Statistics ------------------------------------------------------------------------------------

def quantile(sorted_values: Sequence[float], q: float) -> float | None:
    if not sorted_values:
        return None
    pos = (len(sorted_values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def distribution(values: Sequence[float]) -> dict[str, Any]:
    v = sorted(values)
    if not v:
        return {"n": 0}
    q1, q3 = quantile(v, 0.25), quantile(v, 0.75)
    return {
        "n": len(v), "min": v[0], "p10": quantile(v, 0.10), "q1": q1, "median": quantile(v, 0.50),
        "mean": statistics.fmean(v), "q3": q3, "p90": quantile(v, 0.90), "max": v[-1],
        "iqr": q3 - q1, "pstdev": statistics.pstdev(v) if len(v) > 1 else 0.0,
        "quantile_method": QUANTILE_METHOD, "dispersion_method": DISPERSION_METHOD,
    }


def share(n: int, d: int) -> float | None:
    return (n / d) if d else None


def sign(x: float | None) -> str | None:
    if x is None:
        return None
    return "UP" if x > 0 else ("DOWN" if x < 0 else "FLAT")


# ---- Phase 1: evidence verification ----------------------------------------------------------------

def git(code_root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(code_root), *args], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.strip()


def verify_evidence(code_root: Path, recovery_root: Path, target_session: str) -> dict[str, Any]:
    """Qualification boundary: every retained recovery byte, journal, chain and identity is
    re-verified (and the recovery artifacts rebuilt byte-identically) before any analysis."""
    import recovery_replay as rr

    TARGET_SESSION, RECOVERY_ROOT = target_session, Path(recovery_root)
    head = git(code_root, "rev-parse", "HEAD")
    require(bool(TARGET_SESSION) and RECOVERY_ROOT.is_dir(), "EXECUTION_CONTEXT_MISSING")

    layout = rr.RecoveryLayout(output_root=RECOVERY_ROOT / "output", runtime_root=RECOVERY_ROOT / "runtime",
                               state_root=RECOVERY_ROOT / "state")
    paths = {"plan": layout.plan_path, "run_state": layout.run_state_path, "quality": layout.quality_path,
             "reconstruction": layout.reconstruction_path, "foreign_flow": layout.foreign_flow_path}
    files = {k: {"path": str(p), "sha256": sha256_file(p), "bytes": p.stat().st_size} for k, p in paths.items()}
    plan, run_state = load_json(paths["plan"]), load_json(paths["run_state"])
    quality, recon, ff = load_json(paths["quality"]), load_json(paths["reconstruction"]), load_json(paths["foreign_flow"])
    FF_COHORT = list((plan.get("foreign_flow") or {}).get("cohort") or [])

    # Artifact self-identities (recovery_replay._identity algorithm)
    require(artifact_digest(plan, exclude=("created_at",)) == plan["artifact_sha256"], "PLAN_IDENTITY_MISMATCH")
    for name, art in (("quality", quality), ("reconstruction", recon), ("foreign_flow", ff)):
        require(artifact_digest(art) == art["artifact_sha256"], f"{name.upper()}_IDENTITY_MISMATCH")
        require(art["artifact_identity"].endswith(":" + art["artifact_sha256"]), f"{name.upper()}_IDENTITY_FORMAT")
    require(run_state["output_identity"] == recon["artifact_identity"], "RUN_STATE_OUTPUT_IDENTITY_MISMATCH")
    require(run_state["plan_identity"] == plan["artifact_identity"] == quality["plan_identity"]
            == recon["recovery_replay"]["plan_identity"], "PLAN_IDENTITY_LINEAGE_MISMATCH")
    require(recon["quality_identity"] == quality["artifact_identity"], "QUALITY_IDENTITY_LINEAGE_MISMATCH")
    require(recon["foreign_flow"]["artifact_identity"] == ff["artifact_identity"], "FF_IDENTITY_LINEAGE_MISMATCH")

    # Candidate cohort
    cohort = plan["acquisition_attempt_cohort"]
    tickers = cohort["tickers"]
    require(rr.sha256_text(rr.canonical_json(tickers)) == cohort["candidate_sha256"], "CANDIDATE_HASH_RECOMPUTE_MISMATCH")
    require(tickers == sorted(set(tickers)) and len(tickers) == cohort["candidate_count"], "CANDIDATE_LIST_INVALID")

    # Target session + temporal guards
    for name, art in (("plan", plan), ("quality", quality), ("reconstruction", recon), ("foreign_flow", ff)):
        require(art["target_session"] == TARGET_SESSION, f"{name.upper()}_TARGET_SESSION_MISMATCH")
        require(art["operating_mode"] == "RECOVERY_REPLAY", f"{name.upper()}_MODE")
        require(art["pit_friday_decision_reconstruction"] is False, f"{name.upper()}_PIT_CLAIM")
        require(art["m1_live_acceptance_eligible"] is False, f"{name.upper()}_M1_CLAIM")
        require(art["publication"] == "FORBIDDEN", f"{name.upper()}_PUBLICATION_CLAIM")
        require(art["is_actionable"] is False, f"{name.upper()}_ACTIONABLE_CLAIM")
        require(art["ordinary_daily_reuse"] == "FORBIDDEN", f"{name.upper()}_DAILY_REUSE")
    require(recon["temporal_claim"] == "SESSION_MARKET_RECONSTRUCTION_ONLY", "RECON_TEMPORAL_CLAIM")
    require(recon["reconstruction_complete"] is True and recon["contract_version"] == rr.RECONSTRUCTION_CONTRACT, "RECON_NOT_COMPLETE")
    require(recon["overlays"]["known_as_of_target_session_claims"] == [], "RECON_KNOWN_AS_OF_CLAIM")
    rr.assert_no_forbidden_products(recon)
    require(run_state["acquisition_status"] == "COMPLETE" and run_state["complete"] is True, "RUN_NOT_COMPLETE")
    require(run_state["target_session"] == TARGET_SESSION, "RUN_STATE_TARGET")

    # Disposition reconciliation
    require(quality["candidate_count"] == len(tickers), "QUALITY_CANDIDATE_COUNT_MISMATCH")
    require(quality["attempted_count"] == len(tickers), "QUALITY_ATTEMPTED_COUNT_MISMATCH")
    require(sum(len(v) for v in quality["disposition_tickers"].values()) == len(tickers), "QUALITY_PARTITION_COUNT_MISMATCH")
    require(quality["raw_payload_conflicts"] == [], "RAW_PAYLOAD_CONFLICTS_PRESENT")
    disp = quality["disposition_tickers"]
    union = sorted(t for v in disp.values() for t in v)
    require(union == tickers, "DISPOSITION_PARTITION_NOT_EQUAL_CANDIDATES")

    journals: dict[str, dict[str, Any]] = {}
    journal_hashes: dict[str, str] = {}
    for t in tickers:
        p = layout.journal_path(t)
        journal_hashes[t] = sha256_file(p)
        j = load_json(p)
        err = rr.journal_integrity_error(layout, j, t, TARGET_SESSION)
        require(err is None, f"JOURNAL_INTEGRITY:{t}:{err}")
        require(j["state"] == rr.TICKER_CLASSIFIED, f"JOURNAL_NOT_CLASSIFIED:{t}")
        require(t in disp[j["disposition"]], f"JOURNAL_DISPOSITION_MISMATCH:{t}")
        journals[t] = j
    ohlc_calls = sum(1 for j in journals.values() for a in j["attempts"] if a.get("network_call"))

    # Rebuild quality + reconstruction with the working code and compare identities byte-for-byte
    rebuilt_quality = rr.build_quality_report(plan, journals, recon["run_status"])
    require(rebuilt_quality["artifact_sha256"] == quality["artifact_sha256"], "QUALITY_REBUILD_IDENTITY_MISMATCH")
    rebuilt_recon = rr.build_reconstruction(plan=plan, layout=layout, journals=journals, quality=quality,
                                            foreign_flow=ff, run_status=recon["run_status"])
    require(rebuilt_recon["artifact_sha256"] == recon["artifact_sha256"], "RECONSTRUCTION_REBUILD_IDENTITY_MISMATCH")

    # Foreign-flow chains
    from current_foreign_flow_retention import normalize_exact_raw_sequence
    require(ff["cohort"] == FF_COHORT == plan["foreign_flow"]["cohort"], "FF_COHORT_MISMATCH")
    require(ff["complete_count"] == len(FF_COHORT) and ff["authority"] == "DNSE_RETROSPECTIVE_VALUE_ONLY", "FF_NOT_COMPLETE")
    chains = rr.load_chains(plan, layout)
    ff_verification: dict[str, Any] = {}
    ff_pages = 0
    for t in FF_COHORT:
        chain = chains[t]
        verified = rr.verify_chain(layout, chain)
        require(chain["state"] == rr.FF_COMPLETE and chain["terminal_cursor_reached"] is True, f"FF_CHAIN_NOT_TERMINAL:{t}")
        rec = ff["records"][t]
        require(rec["status"] == "COMPLETE_CHAIN_VALUE_NORMALIZED", f"FF_RECORD_STATUS:{t}")
        require(rec["chain_identity"] == chain["chain_identity"], f"FF_CHAIN_IDENTITY_MISMATCH:{t}")
        pages = [{"instrument": t, "source_event_time": TARGET_SESSION, "raw_payload": parsed,
                  "provenance": {"endpoint": env.get("endpoint"), "page_index": env.get("page_index"),
                                 "page_cursor": env.get("page_cursor"),
                                 "request_parameters": (env.get("requested_range") or {}).get("query")}}
                 for env, parsed in verified]
        obs = normalize_exact_raw_sequence(ticker=t, reference_session=TARGET_SESSION, pages=pages)
        for k in ("foreign_buy_value", "foreign_sell_value", "foreign_net_value", "session_date", "value_unit"):
            require(obs.get(k) == rec.get(k), f"FF_RENORMALIZATION_MISMATCH:{t}:{k}")
        store_path = RECOVERY_ROOT / "runtime" / "data" / "dnse-foreign-flow" / "observations" / f"{t}.json"
        store = load_json(store_path)
        store_obs = [o for o in store["observations"] if o.get("session_date") == TARGET_SESSION]
        require(len(store_obs) == 1 and len(store["observations"]) == 1, f"FF_STORE_OBSERVATION_COUNT:{t}")
        for k in ("foreign_buy_value", "foreign_sell_value", "foreign_net_value"):
            require(store_obs[0][k] == rec[k], f"FF_STORE_VALUE_MISMATCH:{t}:{k}")
        require(rec["foreign_buy_value"] - rec["foreign_sell_value"] == rec["foreign_net_value"], f"FF_NET_ARITHMETIC:{t}")
        ff_pages += len(chain["pages"])
        ff_verification[t] = {"chain_sha256": chain["chain_identity"]["chain_sha256"], "pages": len(chain["pages"]),
                              "store_file_sha256": sha256_file(store_path),
                              "store_observed_at": store_obs[0].get("observed_at"),
                              "store_qualification_status": store_obs[0].get("qualification_status")}
    require(run_state["counters"]["calls"] == ohlc_calls, "RUN_STATE_OHLC_CALL_COUNT")
    require(run_state["counters"]["foreign_flow_calls"] == ff_pages, "RUN_STATE_FF_CALL_COUNT")

    raw_files = sorted(p for p in (RECOVERY_ROOT / "state" / "raw").rglob("*") if p.is_file())
    raw_digest = sha256_bytes(canonical_json({p.relative_to(RECOVERY_ROOT).as_posix(): sha256_file(p) for p in raw_files}).encode())

    modules = ["recovery_replay.py", "session_bar_integrity.py", "tactical_reference_window.py", "mva_exact_session_snapshot.py",
               "technical_structure_context.py", "tactical_momentum_context.py", "price_structure_breakout_context.py",
               "current_foreign_flow_retention.py", "dnse_foreign_flow_store.py"]
    module_sha256 = {m: sha256_file(code_root / m) for m in modules}

    return {
        "layout": layout, "plan": plan, "quality": quality, "recon": recon, "ff": ff, "journals": journals,
        "target_session": TARGET_SESSION, "ff_cohort": FF_COHORT, "recovery_root": RECOVERY_ROOT,
        "manifest_inputs": {
            "code_base_head": head, "code_root": str(code_root), "code_module_sha256": module_sha256,
            "files": files,
            "plan_identity": plan["artifact_identity"], "quality_identity": quality["artifact_identity"],
            "reconstruction_identity": recon["artifact_identity"], "foreign_flow_identity": ff["artifact_identity"],
            "candidate_sha256": cohort["candidate_sha256"],
            "journal_file_digest": sha256_bytes(canonical_json(journal_hashes).encode()),
            "journal_count": len(journal_hashes),
            "raw_file_digest": raw_digest, "raw_file_count": len(raw_files),
            "foreign_flow_chains": ff_verification,
            "metadata_overlay_sha256": sha256_bytes(canonical_json(plan["metadata_overlay"]).encode()),
        },
        "verification": {
            "status": "VERIFIED",
            "checks": [
                "ARTIFACT_SELF_IDENTITIES_RECOMPUTED",
                "RUN_STATE_PLAN_QUALITY_RECON_FF_LINEAGE", "CANDIDATE_SHA256_RECOMPUTED",
                "TARGET_SESSION_ALL_ARTIFACTS", "TEMPORAL_GUARDS_PIT_FALSE_M1_FALSE_PUBLICATION_FORBIDDEN_NOT_ACTIONABLE",
                "DISPOSITION_COUNTS_AND_PARTITION", "ALL_JOURNALS_AND_RAW_ATTEMPTS_REVERIFIED",
                "QUALITY_REPORT_REBUILT_IDENTICAL", "RECONSTRUCTION_REBUILT_IDENTICAL",
                "FF_CHAINS_REVERIFIED_RENORMALIZED_AND_STORE_EQUAL", "RUN_STATE_CALL_COUNTERS",
            ],
            "ohlc_network_calls_recorded": ohlc_calls, "ff_pages_recorded": ff_pages,
            "rebuilt_quality_sha256": rebuilt_quality["artifact_sha256"],
            "rebuilt_reconstruction_sha256": rebuilt_recon["artifact_sha256"],
        },
    }


# ---- Per-ticker computation -------------------------------------------------------------------------

def per_ticker_metrics(ev: Mapping[str, Any]) -> tuple[dict[str, dict[str, Any]], str]:
    import recovery_replay as rr
    import session_bar_integrity as sbi
    import technical_structure_context as tsc
    import tactical_momentum_context as tmc

    layout, journals, recon = ev["layout"], ev["journals"], ev["recon"]
    TARGET_SESSION = ev["target_session"]
    overlay = ev["plan"]["metadata_overlay"]["records"]
    exact = sorted(ev["quality"]["disposition_tickers"]["EXACT_SESSION_OBSERVED"])
    require(exact == sorted(recon["per_ticker"]), "EXACT_COHORT_NOT_EQUAL_RECON_PER_TICKER")
    cohort_prev = max(d["prior_session"] for d in recon["per_ticker"].values() if d.get("prior_session"))
    out: dict[str, dict[str, Any]] = {}
    for t in exact:
        j = journals[t]
        env, body = rr.verify_journal_attempt(layout, j, j["attempts"][-1], final=True)
        rows = rr._parse_rows(env, body, TARGET_SESSION)
        integ = sbi.resolve_session_bars(rows, as_of_session=TARGET_SESSION)
        require(integ["status"] == sbi.UNIQUE, f"SESSION_BAR_NOT_UNIQUE:{t}")
        obs = sorted((r for r in integ["observations"] if r["session"] <= TARGET_SESSION), key=lambda r: r["session"])
        bar, prev = obs[-1], (obs[-2] if len(obs) > 1 else None)
        require(bar["session"] == TARGET_SESSION, f"TARGET_BAR_MISSING:{t}")
        rec = recon["per_ticker"][t]
        o, h, l, c, v = (bar[k] for k in ("open", "high", "low", "close", "volume"))
        require({"open": o, "high": h, "low": l, "close": c, "volume": v} == rec["session_bar"], f"BAR_MISMATCH:{t}")
        pc = prev["close"] if prev else None
        ret = (c / pc - 1) if pc else None
        require(ret == rec["session_return"], f"RETURN_MISMATCH:{t}")
        tech = rec["technical_context_latest_20"]
        rvol = rec["relative_volume_20"]
        m: dict[str, Any] = {
            "exchange_overlay": (overlay.get(t) or {}).get("exchange"),
            "industry_overlay": (overlay.get(t) or {}).get("industry"),
            "prior_session": rec["prior_session"],
            "prior_session_class": ("ADJACENT_COHORT_PREVIOUS_SESSION" if rec["prior_session"] == cohort_prev
                                    else ("NON_ADJACENT_LAST_AVAILABLE_CLOSE" if rec["prior_session"] else None)),
            "session_bar": dict(rec["session_bar"]), "prior_close": pc, "session_return": ret,
            "rvol20": rvol["value"] if rvol["status"] == "AVAILABLE" else None, "rvol20_status": rvol["status"],
            "bar_ohlc_consistent": (l <= min(o, c) and max(o, c) <= h and l <= h),
        }
        # Session bar structure
        m["intraday_return"] = (c / o - 1) if o else None
        m["gap_from_prior_close"] = (o / pc - 1) if (pc and o) else None
        m["range_over_prior_close"] = ((h - l) / pc) if pc else None
        m["close_location_value"] = ((c - l) / (h - l)) if h > l else None
        # Technical (recovery contract values + existing helpers over the same resolved series)
        m["ma20_status"] = tech["status"]
        m["close_vs_ma20"] = tech.get("close_vs_ma20")
        m["momentum_20d"] = tech.get("momentum_20d") if tech["status"] == "AVAILABLE" else None
        closes = [float(r["close"]) for r in obs][-tsc.MAX_LOOKBACK_SESSIONS:]
        sessions = [r["session"] for r in obs][-tsc.MAX_LOOKBACK_SESSIONS:]
        m["close_history_depth"] = len(closes)
        st: dict[str, Any] = {}
        if len(closes) >= tsc.MIN_STRUCTURE_LOOKBACK:
            w = closes[-tsc.MIN_STRUCTURE_LOOKBACK:]
            s = tsc._structure(w)
            st["structure_status"] = s["structure_status"]
            st["range_state"] = tsc._range_state(w)
            st["self_relative_volatility_state"] = tsc._self_relative_volatility(closes).get("self_relative_volatility_state", "NOT_AVAILABLE")
            v1 = s
        else:
            st.update(structure_status="NOT_AVAILABLE_INSUFFICIENT_HISTORY", range_state="NOT_AVAILABLE_INSUFFICIENT_HISTORY",
                      self_relative_volatility_state="NOT_AVAILABLE_INSUFFICIENT_HISTORY")
            v1 = {}
        st["ma20_slope_state"] = tsc._ma20_slope(closes).get("slope_state", "NOT_AVAILABLE")
        st["breakout_event"] = tsc._breakout_event(closes).get("event", "NOT_AVAILABLE")
        swing = tsc._swing_structure_context(tsc._confirm_swings(closes, sessions))
        bos = tsc._bos_v3(closes, sessions, swing)
        st["market_structure_state"] = swing.get("market_structure_state", "NOT_AVAILABLE")
        st["bos_state"] = bos.get("bos_state", "NOT_AVAILABLE")
        st["choch_state"] = tsc._choch_v3(swing, bos).get("choch_state", "NOT_AVAILABLE")
        st["breakout_state_v3"] = tsc._breakout_state_v3(closes, tsc._pivot_v3(closes, v1, swing)).get("breakout_state", "NOT_AVAILABLE")
        rsi, _series = tmc._rsi_context(closes, sessions)
        st["rsi14_zone"] = rsi.get("zone") if rsi.get("status") == "AVAILABLE" else "NOT_AVAILABLE"
        st["rsi14_value"] = rsi.get("value") if rsi.get("status") == "AVAILABLE" else None
        ordering = tmc._ma_ordering(tmc._moving_average_context(closes))
        st["ma_ordering_20_50_100_200"] = ordering.get("ma_ordering") if ordering.get("status") == "AVAILABLE" else "NOT_AVAILABLE"
        macd = tmc._macd_context(closes, sessions)
        st["macd_sign"] = macd.get("sign") if macd.get("status") == "AVAILABLE" else "NOT_AVAILABLE"
        m["structure"] = st
        if m["close_vs_ma20"] and m["momentum_20d"] is not None:
            if m["close_vs_ma20"] == "ABOVE" and m["momentum_20d"] > 0:
                m["technical_alignment"] = "POSITIVE_ALIGNED_ABOVE_MA20_AND_MOMENTUM20_POSITIVE"
            elif m["close_vs_ma20"] == "BELOW" and m["momentum_20d"] < 0:
                m["technical_alignment"] = "NEGATIVE_ALIGNED_BELOW_MA20_AND_MOMENTUM20_NEGATIVE"
            else:
                m["technical_alignment"] = "MIXED"
        else:
            m["technical_alignment"] = None
        out[t] = m
    return out, cohort_prev


# ---- Phases 3-13 ------------------------------------------------------------------------------------

def bucket_counts(returns: Sequence[float]) -> dict[str, Any]:
    n = len(returns)
    res = {}
    for x in RETURN_BUCKETS:
        up = sum(1 for r in returns if r > x + FLOAT_GUARD)
        dn = sum(1 for r in returns if r < -x - FLOAT_GUARD)
        res[f"gt_plus_{int(x*100)}pct"] = {"count": up, "share": share(up, n)}
        res[f"lt_minus_{int(x*100)}pct"] = {"count": dn, "share": share(dn, n)}
    return res


def breadth(returns: Sequence[float]) -> dict[str, Any]:
    adv = sum(1 for r in returns if r > 0)
    dec = sum(1 for r in returns if r < 0)
    unc = len(returns) - adv - dec
    return {"denominator": len(returns), "advancing": adv, "declining": dec, "unchanged": unc,
            "advance_decline_ratio": (adv / dec) if dec else None,
            "positive_breadth_share": share(adv, len(returns)), "negative_breadth_share": share(dec, len(returns)),
            "unchanged_share": share(unc, len(returns))}


def cohort_block(name: str, members: Sequence[str], definition: str, **extra: Any) -> dict[str, Any]:
    members = sorted(members)
    return {"cohort": name, "count": len(members), "definition": definition,
            "members_sha256": sha256_bytes(canonical_json(members).encode()), "members": members, **extra}


def group_table(pt: Mapping[str, Mapping[str, Any]], comparable: Sequence[str], key: str) -> dict[str, Any]:
    groups: dict[str, list[str]] = {}
    for t in sorted(pt):
        groups.setdefault(pt[t][key] or "UNLABELLED", []).append(t)
    comp = set(comparable)
    rows = {}
    for g, members in sorted(groups.items()):
        cm = [t for t in members if t in comp]
        rets = [pt[t]["session_return"] for t in cm]
        rv = sorted(pt[t]["rvol20"] for t in members if pt[t]["rvol20"] is not None)
        ma = [t for t in members if pt[t]["close_vs_ma20"]]
        above = sum(1 for t in ma if pt[t]["close_vs_ma20"] == "ABOVE")
        b = breadth(rets)
        rows[g] = {
            "observed_ticker_count": len(members), "return_comparable_count": len(cm),
            "median_return": quantile(sorted(rets), 0.5), "mean_return": statistics.fmean(rets) if rets else None,
            "advancing": b["advancing"], "declining": b["declining"], "unchanged": b["unchanged"],
            "positive_breadth_share": b["positive_breadth_share"],
            "net_breadth": ("NET_POSITIVE" if b["advancing"] > b["declining"] else
                            ("NET_NEGATIVE" if b["declining"] > b["advancing"] else "BALANCED")),
            "rvol_denominator": len(rv), "median_rvol20": quantile(rv, 0.5),
            "ma20_denominator": len(ma), "above_ma20_share": share(above, len(ma)),
            "small_sample": len(cm) < SMALL_SAMPLE_MIN_COMPARABLE,
        }
    adequate = {g: r for g, r in rows.items() if not r["small_sample"] and g != "UNLABELLED"}
    ranked = sorted(adequate, key=lambda g: (-adequate[g]["median_return"], -adequate[g]["mean_return"], g))
    n = len(adequate)
    npos = sum(1 for r in adequate.values() if r["net_breadth"] == "NET_POSITIVE")
    nneg = sum(1 for r in adequate.values() if r["net_breadth"] == "NET_NEGATIVE")

    def pattern(k: int, label: str) -> str:
        if n == 0:
            return "NOT_EVALUABLE"
        if k == 0:
            return f"{label}_ABSENT_IN_ALL_ADEQUATE_GROUPS"
        if k / n >= BREADTH_PATTERN_BROAD_SHARE:
            return f"{label}_BROAD_ACROSS_GROUPS"
        if k / n <= BREADTH_PATTERN_CONCENTRATED_SHARE:
            return f"{label}_CONCENTRATED_IN_FEW_GROUPS"
        return f"{label}_MIXED_ACROSS_GROUPS"

    tot_adv = sum(r["advancing"] for r in adequate.values())
    tot_dec = sum(r["declining"] for r in adequate.values())
    top_adv = sorted(adequate, key=lambda g: (-adequate[g]["advancing"], g))[:3]
    top_dec = sorted(adequate, key=lambda g: (-adequate[g]["declining"], g))[:3]
    tot_comp = sum(r["return_comparable_count"] for r in adequate.values())
    return {
        "temporal_claim": "CURRENT_RESEARCH_OVERLAY_ACQUIRED_OR_RETAINED_LATER",
        "known_as_of_target_session": False,
        "not_official_exchange_sector_index_returns": True,
        "small_sample_rule": f"return_comparable_count < {SMALL_SAMPLE_MIN_COMPARABLE}",
        "groups": rows,
        "adequate_group_count": n,
        "descriptive_ranking_by_median_return": ranked,
        "strongest_groups_descriptive": ranked[:3], "weakest_groups_descriptive": list(reversed(ranked[-3:])),
        "net_positive_group_count": npos, "net_negative_group_count": nneg, "balanced_group_count": n - npos - nneg,
        "positive_breadth_pattern": pattern(npos, "POSITIVE_BREADTH"),
        "negative_breadth_pattern": pattern(nneg, "NEGATIVE_BREADTH"),
        "pattern_rule": (f"share of adequate groups that are NET_POSITIVE (resp. NET_NEGATIVE): >= {BREADTH_PATTERN_BROAD_SHARE:.4f} BROAD; "
                         f"<= {BREADTH_PATTERN_CONCENTRATED_SHARE:.4f} CONCENTRATED; 0 ABSENT; otherwise MIXED"),
        "top3_groups_by_advancers": top_adv,
        "top3_share_of_advancers": share(sum(adequate[g]["advancing"] for g in top_adv), tot_adv),
        "top3_groups_by_decliners": top_dec,
        "top3_share_of_decliners": share(sum(adequate[g]["declining"] for g in top_dec), tot_dec),
        "top3_adv_groups_share_of_comparable": share(sum(adequate[g]["return_comparable_count"] for g in top_adv), tot_comp),
        "top3_dec_groups_share_of_comparable": share(sum(adequate[g]["return_comparable_count"] for g in top_dec), tot_comp),
    }


def select_representatives(pt: Mapping[str, Mapping[str, Any]], ff: Mapping[str, Any], ret_p90: float,
                           abs_ret_median: float, FF_COHORT: Sequence[str]) -> dict[str, Any]:
    def key_metrics(t: str) -> dict[str, Any]:
        m = pt[t]
        return {"session_return": m["session_return"], "rvol20": m["rvol20"], "prior_session": m["prior_session"],
                "close_vs_ma20": m["close_vs_ma20"], "momentum_20d": m["momentum_20d"],
                "close_location_value": m["close_location_value"], "exchange_overlay": m["exchange_overlay"],
                "industry_overlay": m["industry_overlay"],
                "foreign_net_value_vnd": (ff["records"].get(t) or {}).get("foreign_net_value")}

    adj = [t for t in sorted(pt) if pt[t]["prior_session_class"] == "ADJACENT_COHORT_PREVIOUS_SESSION"
           and pt[t]["session_return"] is not None and pt[t]["rvol20"] is not None]
    cats: dict[str, dict[str, Any]] = {}
    c = sorted((t for t in adj if pt[t]["session_return"] > 0 and pt[t]["rvol20"] >= 1.5),
               key=lambda t: (-pt[t]["session_return"], -pt[t]["rvol20"], t))
    cats["STRONGEST_PRICE_WITH_PARTICIPATION"] = {
        "rule": "adjacent prior close; return > 0; RVOL20 >= 1.5; sort return desc, RVOL desc, ticker asc",
        "eligible_count": len(c), "selected": c[:SELECTION_LIMITS["STRONGEST_PRICE_WITH_PARTICIPATION"]]}
    c = sorted((t for t in adj if pt[t]["session_return"] < 0 and pt[t]["rvol20"] >= 1.5),
               key=lambda t: (pt[t]["session_return"], -pt[t]["rvol20"], t))
    cats["WEAKEST_PRICE_WITH_PARTICIPATION"] = {
        "rule": "adjacent prior close; return < 0; RVOL20 >= 1.5; sort return asc, RVOL desc, ticker asc",
        "eligible_count": len(c), "selected": c[:SELECTION_LIMITS["WEAKEST_PRICE_WITH_PARTICIPATION"]]}
    c = sorted((t for t in adj if pt[t]["session_return"] > ret_p90 and pt[t]["rvol20"] <= 1.0),
               key=lambda t: (-pt[t]["session_return"], pt[t]["rvol20"], t))
    cats["STRONG_PRICE_WEAK_PARTICIPATION"] = {
        "rule": "adjacent prior close; return > comparable-cohort P90; RVOL20 <= 1.0; sort return desc, RVOL asc, ticker asc",
        "eligible_count": len(c), "selected": c[:SELECTION_LIMITS["STRONG_PRICE_WEAK_PARTICIPATION"]]}
    c = sorted((t for t in adj if abs(pt[t]["session_return"]) <= abs_ret_median and pt[t]["rvol20"] >= 2.0),
               key=lambda t: (-pt[t]["rvol20"], t))
    cats["UNUSUAL_VOLUME_WITH_MUTED_PRICE"] = {
        "rule": "adjacent prior close; |return| <= comparable-cohort median |return|; RVOL20 >= 2.0; sort RVOL desc, ticker asc",
        "eligible_count": len(c), "selected": c[:SELECTION_LIMITS["UNUSUAL_VOLUME_WITH_MUTED_PRICE"]]}
    ffr = ff["records"]
    c = sorted((t for t in FF_COHORT if pt.get(t) and pt[t]["session_return"] is not None
                and pt[t]["session_return"] < 0 and ffr[t]["foreign_net_value"] > 0),
               key=lambda t: (-ffr[t]["foreign_net_value"], t))
    cats["WEAK_PRICE_DESPITE_FOREIGN_NET_BUY"] = {
        "rule": "FF cohort; return < 0; foreign_net_value > 0; sort net desc", "eligible_count": len(c), "selected": c}
    c = sorted((t for t in FF_COHORT if pt.get(t) and pt[t]["session_return"] is not None
                and pt[t]["session_return"] > 0 and ffr[t]["foreign_net_value"] < 0),
               key=lambda t: (ffr[t]["foreign_net_value"], t))
    cats["STRONG_PRICE_DESPITE_FOREIGN_NET_SELL"] = {
        "rule": "FF cohort; return > 0; foreign_net_value < 0; sort net asc", "eligible_count": len(c), "selected": c}
    cats["OWNER_FOREIGN_FLOW_WATCHLIST"] = {
        "rule": "all 11 verified foreign-flow chain tickers (owner broader watchlist)", "eligible_count": 11,
        "selected": list(FF_COHORT)}
    reasons: dict[str, list[str]] = {}
    for name, cat in cats.items():
        for t in cat["selected"]:
            reasons.setdefault(t, []).append(name)
    return {
        "selection_is_evidence_structure_not_recommendation": True,
        "categories": cats,
        "selected_count_after_dedup": len(reasons),
        "tickers": {t: {"reason_codes": reasons[t], "key_metrics": key_metrics(t)} for t in sorted(reasons)},
    }


def analyse(ev: Mapping[str, Any]) -> dict[str, Any]:
    quality, recon, ff = ev["quality"], ev["recon"], ev["ff"]
    TARGET_SESSION, FF_COHORT = ev["target_session"], ev["ff_cohort"]
    pt, cohort_prev = per_ticker_metrics(ev)
    exact = sorted(pt)
    comparable = [t for t in exact if pt[t]["session_return"] is not None]
    adjacent = [t for t in comparable if pt[t]["prior_session_class"] == "ADJACENT_COHORT_PREVIOUS_SESSION"]
    rvol_c = [t for t in exact if pt[t]["rvol20"] is not None]
    tech_c = [t for t in exact if pt[t]["ma20_status"] == "AVAILABLE"]
    sector_c = [t for t in exact if pt[t]["industry_overlay"]]
    ff_c = [t for t in FF_COHORT if ff["records"][t]["status"] == "COMPLETE_CHAIN_VALUE_NORMALIZED"]
    require(len(comparable) == recon["cohorts"]["DESCRIPTIVE_ANALYSIS_COHORT"]["count"], "COMPARABLE_COUNT_MISMATCH")
    n_cand = len(ev["plan"]["acquisition_attempt_cohort"]["tickers"])

    cohorts = {
        "ACQUISITION_ATTEMPT_COHORT": cohort_block("ACQUISITION_ATTEMPT_COHORT", ev["plan"]["acquisition_attempt_cohort"]["tickers"],
            "Frozen candidate list read from governed runtime metadata at recovery time; NOT an official market universe",
            is_market_denominator=False, candidate_sha256=ev["plan"]["acquisition_attempt_cohort"]["candidate_sha256"]),
        "EXACT_SESSION_OBSERVED_COHORT": cohort_block("EXACT_SESSION_OBSERVED_COHORT", exact,
            f"Disposition EXACT_SESSION_OBSERVED with verified retained raw DNSE bar dated {TARGET_SESSION}"),
        "RETURN_COMPARABLE_COHORT": cohort_block("RETURN_COMPARABLE_COHORT", comparable,
            "Exact-session observed with a retained prior DNSE close in the same response (recovery_session_market_reconstruction/v1 DESCRIPTIVE_ANALYSIS_COHORT semantics: last retained prior session, not necessarily adjacent)",
            prior_session_distribution=dict(sorted(Counter(pt[t]["prior_session"] for t in comparable).items()))),
        "RETURN_COMPARABLE_ADJACENT_SUBCOHORT": cohort_block("RETURN_COMPARABLE_ADJACENT_SUBCOHORT", adjacent,
            f"Return-comparable names whose retained prior close is the cohort previous session {cohort_prev} (sensitivity sub-cohort)",
            cohort_previous_session=cohort_prev),
        "RELATIVE_VOLUME_COHORT": cohort_block("RELATIVE_VOLUME_COHORT", rvol_c,
            "Exact-session observed with recovery relative_volume_20 status AVAILABLE: target DNSE native v / arithmetic mean of the 20 most recent prior retained DNSE v (dimensionless, same-provider)"),
        "TECHNICAL_HISTORY_COHORT": cohort_block("TECHNICAL_HISTORY_COHORT", tech_c,
            "Exact-session observed with tactical_reference_window LATEST_20 window AVAILABLE through the target session (MA20, momentum_20d); structure/V3/RSI/MACD sub-features carry their own denominators"),
        "SECTOR_OVERLAY_COHORT": cohort_block("SECTOR_OVERLAY_COHORT", sector_c,
            "Exact-session observed with a non-null industry label in the plan metadata overlay (CURRENT_RESEARCH_OVERLAY_ACQUIRED_OR_RETAINED_LATER)"),
        "FOREIGN_FLOW_COHORT": cohort_block("FOREIGN_FLOW_COHORT", ff_c,
            "Verified isolated recovery foreign-flow chains with COMPLETE_CHAIN_VALUE_NORMALIZED (DNSE_RETROSPECTIVE_VALUE_ONLY)"),
    }

    # Phase 3
    rets = [pt[t]["session_return"] for t in comparable]
    adj_rets = [pt[t]["session_return"] for t in adjacent]
    sd = sorted(rets)
    top = sorted(comparable, key=lambda t: (-pt[t]["session_return"], t))[:10]
    bottom = sorted(comparable, key=lambda t: (pt[t]["session_return"], t))[:10]
    phase3 = {
        "language": "breadth over the recovered exact-session comparable cohort; NOT official VN market breadth",
        "return_definition": "close / retained prior close - 1 (DNSE adjusted/retrospective basis)",
        "denominator_cohort": "RETURN_COMPARABLE_COHORT",
        "breadth": breadth(rets), "distribution": distribution(rets), "threshold_counts": bucket_counts(rets),
        "threshold_rule": f"strict inequality with {FLOAT_GUARD} float guard",
        "adjacent_subcohort": {"denominator_cohort": "RETURN_COMPARABLE_ADJACENT_SUBCOHORT", "breadth": breadth(adj_rets),
                               "distribution": distribution(adj_rets), "threshold_counts": bucket_counts(adj_rets)},
        "non_adjacent_count": len(comparable) - len(adjacent),
        "missing_or_non_comparable": {
            "acquisition_attempt_not_exact": len(ev["plan"]["acquisition_attempt_cohort"]["tickers"]) - len(exact),
            "exact_without_prior_close": len(exact) - len(comparable),
            "by_disposition": {k: quality[k] for k in ("prior_session_only_count", "provider_rejected_count", "no_history_count",
                                                       "transport_failure_count", "rate_limit_count", "unknown_count")},
        },
        "top10_returns": [{"ticker": t, "session_return": pt[t]["session_return"], "prior_session": pt[t]["prior_session"]} for t in top],
        "bottom10_returns": [{"ticker": t, "session_return": pt[t]["session_return"], "prior_session": pt[t]["prior_session"]} for t in bottom],
    }

    # Phase 4
    ohlc_bad = [t for t in exact if not pt[t]["bar_ohlc_consistent"]]
    clv_c = [t for t in exact if pt[t]["close_location_value"] is not None]
    zero_range = [t for t in exact if pt[t]["session_bar"]["high"] == pt[t]["session_bar"]["low"]]
    gap_c = [t for t in comparable if pt[t]["gap_from_prior_close"] is not None]
    rng_c = [t for t in comparable if pt[t]["range_over_prior_close"] is not None]
    rng_p75 = quantile(sorted(pt[t]["range_over_prior_close"] for t in rng_c), 0.75)
    wide = [t for t in rng_c if pt[t]["range_over_prior_close"] >= rng_p75]
    intr = [pt[t]["intraday_return"] for t in exact if pt[t]["intraday_return"] is not None]
    phase4 = {
        "bar_ohlc_consistency": {"denominator": len(exact), "inconsistent_count": len(ohlc_bad), "inconsistent": ohlc_bad},
        "close_vs_open": {"denominator": len(intr), "close_above_open": sum(1 for x in intr if x > 0),
                          "close_below_open": sum(1 for x in intr if x < 0), "close_equal_open": sum(1 for x in intr if x == 0)},
        "intraday_return_close_over_open": distribution(intr),
        "gap_from_prior_close": {"denominator": len(gap_c), "gap_up": sum(1 for t in gap_c if pt[t]["gap_from_prior_close"] > 0),
                                 "gap_down": sum(1 for t in gap_c if pt[t]["gap_from_prior_close"] < 0),
                                 "no_gap": sum(1 for t in gap_c if pt[t]["gap_from_prior_close"] == 0),
                                 "distribution": distribution([pt[t]["gap_from_prior_close"] for t in gap_c])},
        "range_over_prior_close": {"denominator": len(rng_c), "distribution": distribution([pt[t]["range_over_prior_close"] for t in rng_c])},
        "close_location_value": {
            "definition": "(close - low) / (high - low); undefined when high == low",
            "denominator": len(clv_c), "zero_range_bars_excluded": len(zero_range),
            "distribution": distribution([pt[t]["close_location_value"] for t in clv_c]),
            "upper_quartile_close_count": sum(1 for t in clv_c if pt[t]["close_location_value"] >= CLV_UPPER_QUARTILE),
            "lower_quartile_close_count": sum(1 for t in clv_c if pt[t]["close_location_value"] <= CLV_LOWER_QUARTILE),
        },
        "gap_up_close_below_open": {"denominator": len(gap_c), "count": sum(1 for t in gap_c if pt[t]["gap_from_prior_close"] > 0 and pt[t]["intraday_return"] < 0)},
        "gap_down_close_above_open": {"denominator": len(gap_c), "count": sum(1 for t in gap_c if pt[t]["gap_from_prior_close"] < 0 and pt[t]["intraday_return"] > 0)},
        "wide_range": {"rule": WIDE_RANGE_RULE, "cohort_p75_range_over_prior_close": rng_p75, "denominator": len(rng_c),
                       "wide_range_count": len(wide),
                       "wide_range_positive_close": sum(1 for t in wide if pt[t]["session_return"] > 0),
                       "wide_range_negative_close": sum(1 for t in wide if pt[t]["session_return"] < 0),
                       "wide_range_unchanged_close": sum(1 for t in wide if pt[t]["session_return"] == 0)},
        "interpretation_boundary": "MEASURABLE_PRICE_STRUCTURE_ONLY_NO_ACCUMULATION_DISTRIBUTION_OR_INSTITUTIONAL_INFERENCE",
    }
    c = phase4["close_location_value"]
    c["upper_quartile_close_share"] = share(c["upper_quartile_close_count"], c["denominator"])
    c["lower_quartile_close_share"] = share(c["lower_quartile_close_count"], c["denominator"])

    # Phase 5
    rv = [pt[t]["rvol20"] for t in rvol_c]
    lv = {}
    for x in RVOL_LEVELS:
        n = sum(1 for r in rv if (r > x if x == 1.0 else r >= x))
        lv[("gt_" if x == 1.0 else "ge_") + f"{x:.1f}x"] = {"count": n, "share": share(n, len(rv))}
    both = [t for t in rvol_c if t in set(comparable)]
    cross = {}
    for label, pred in (("gt_1.0x", lambda r: r > 1.0), ("le_1.0x", lambda r: r <= 1.0), ("ge_1.5x", lambda r: r >= 1.5), ("ge_2.0x", lambda r: r >= 2.0)):
        for d in ("UP", "DOWN", "FLAT"):
            cross[f"price_{d.lower()}__rvol_{label}"] = sum(1 for t in both if sign(pt[t]["session_return"]) == d and pred(pt[t]["rvol20"]))
    phase5 = {
        "methodology": "recovery_session_market_reconstruction/v1 relative_volume_20 (retained): DNSE native v on target / mean of prior 20 retained DNSE v; SAME_PROVIDER_DIMENSIONLESS_RATIO_NO_ABSOLUTE_LIQUIDITY_AUTHORITY",
        "denominator_cohort": "RELATIVE_VOLUME_COHORT", "distribution": distribution(rv), "levels": lv,
        "level_rule": "gt_1.0x strict; ge_1.5x and ge_2.0x inclusive",
        "insufficient_baseline_count": len(exact) - len(rvol_c),
        "zero_volume_target_bars": sum(1 for t in exact if pt[t]["session_bar"]["volume"] == 0),
        "price_direction_x_rvol": {"denominator": len(both), "denominator_definition": "RELATIVE_VOLUME_COHORT ∩ RETURN_COMPARABLE_COHORT", "counts": cross},
        "forbidden_conversions": ["shares", "lots", "traded_monetary_value", "liquidity_capacity", "sizing", "execution"],
    }

    # Phase 6
    ma_known = [t for t in tech_c if pt[t]["close_vs_ma20"]]
    mom = [pt[t]["momentum_20d"] for t in tech_c if pt[t]["momentum_20d"] is not None]
    def counts(field: str) -> dict[str, int]:
        return dict(sorted(Counter(pt[t]["structure"][field] for t in exact).items()))
    phase6 = {
        "price_basis": "historical DNSE price basis = adjusted/retrospective; historical PIT = NOT QUALIFIED",
        "ma20": {"denominator": len(ma_known), "above": sum(1 for t in ma_known if pt[t]["close_vs_ma20"] == "ABOVE"),
                 "below": sum(1 for t in ma_known if pt[t]["close_vs_ma20"] == "BELOW"),
                 "at": sum(1 for t in ma_known if pt[t]["close_vs_ma20"] == "AT"),
                 "unavailable": len(exact) - len(ma_known), "source": "recovery reconstruction technical_context_latest_20 (tactical_reference_window)"},
        "momentum_20d": {"denominator": len(mom), "positive": sum(1 for x in mom if x > 0), "negative": sum(1 for x in mom if x < 0),
                         "zero": sum(1 for x in mom if x == 0), "distribution": distribution(mom),
                         "convention": "CLOSE_LAST_OVER_CLOSE_FIRST_OF_WINDOW_MINUS_ONE_19_INTERVALS"},
        "technical_alignment": {"denominator": sum(1 for t in exact if pt[t]["technical_alignment"]),
                                "counts": dict(sorted(Counter(pt[t]["technical_alignment"] for t in exact if pt[t]["technical_alignment"]).items())),
                                "rule": "sign-only combination of close_vs_ma20 and momentum_20d; no new thresholds"},
        "existing_helper_state_counts_denominator_exact_cohort": len(exact),
        "structure_status_20_session_close_only": counts("structure_status"),
        "breakout_event": counts("breakout_event"),
        "range_state": counts("range_state"),
        "self_relative_volatility_state": counts("self_relative_volatility_state"),
        "ma20_slope_state": counts("ma20_slope_state"),
        "market_structure_state_v3": counts("market_structure_state"),
        "bos_state_v3": counts("bos_state"),
        "choch_state_v3": counts("choch_state"),
        "breakout_state_v3": counts("breakout_state_v3"),
        "rsi14_zone": counts("rsi14_zone"),
        "ma_ordering_20_50_100_200": counts("ma_ordering_20_50_100_200"),
        "macd_sign": counts("macd_sign"),
        "close_history_depth": distribution([pt[t]["close_history_depth"] for t in exact]),
        "vcp": "NOT_EMITTED_BY_ANY_EXISTING_DETERMINISTIC_CAPABILITY_NOT_COMPUTED",
        "watchlist_tactical_entry_classifier": "NOT_APPLIED_REQUIRES_CURRENT_RESEARCH_DESCRIPTIVE_SCREENING_FUNDAMENTAL_INPUTS_AND_EMITS_ACTION_STATES_FORBIDDEN_IN_RECOVERY",
        "method_note": ("technical_structure_context (v2/V3) and tactical_momentum_context pure helper functions at frozen HEAD applied to the "
                        "session_bar_integrity-resolved retained DNSE close series (cap 250); close-only; high/low geometry not used; "
                        "not a technical_structure_context artifact and no eligibility gate from current-research descriptive inputs"),
        "authority_boundary": "BOS/CHoCH/breakout are close-based rule inference, not institutional activity; measurement not buy/sell signals",
        "kbs_vci_fallback": "NOT_USED",
    }

    # Phase 7
    pm_c = [t for t in comparable]
    def rv_bucket(t: str) -> str:
        r = pt[t]["rvol20"]
        return "RVOL_NA" if r is None else ("RVOL_ABOVE_1.0" if r > 1.0 else "RVOL_AT_OR_BELOW_1.0")
    def ta_bucket(t: str) -> str:
        a = pt[t]["technical_alignment"]
        return {"POSITIVE_ALIGNED_ABOVE_MA20_AND_MOMENTUM20_POSITIVE": "TECH_POSITIVE_ALIGNED",
                "NEGATIVE_ALIGNED_BELOW_MA20_AND_MOMENTUM20_NEGATIVE": "TECH_NEGATIVE_ALIGNED", "MIXED": "TECH_MIXED"}.get(a, "TECH_NA")
    matrix_rv = Counter(f"PRICE_{sign(pt[t]['session_return'])}|{rv_bucket(t)}" for t in pm_c)
    matrix_ta = Counter(f"PRICE_{sign(pt[t]['session_return'])}|{ta_bucket(t)}" for t in pm_c)
    matrix_3 = Counter(f"PRICE_{sign(pt[t]['session_return'])}|{rv_bucket(t)}|{ta_bucket(t)}" for t in pm_c)
    named = {
        "positive_return_above_baseline_rvol": matrix_rv.get("PRICE_UP|RVOL_ABOVE_1.0", 0),
        "negative_return_above_baseline_rvol": matrix_rv.get("PRICE_DOWN|RVOL_ABOVE_1.0", 0),
        "positive_return_weak_volume_rvol_le_1": matrix_rv.get("PRICE_UP|RVOL_AT_OR_BELOW_1.0", 0),
        "negative_return_weak_volume_rvol_le_1": matrix_rv.get("PRICE_DOWN|RVOL_AT_OR_BELOW_1.0", 0),
        "positive_return_positive_aligned_technicals": matrix_ta.get("PRICE_UP|TECH_POSITIVE_ALIGNED", 0),
        "negative_return_negative_aligned_technicals": matrix_ta.get("PRICE_DOWN|TECH_NEGATIVE_ALIGNED", 0),
        "positive_return_negative_aligned_technicals": matrix_ta.get("PRICE_UP|TECH_NEGATIVE_ALIGNED", 0),
        "negative_return_positive_aligned_technicals": matrix_ta.get("PRICE_DOWN|TECH_POSITIVE_ALIGNED", 0),
    }
    phase7 = {"denominator_cohort": "RETURN_COMPARABLE_COHORT", "denominator": len(pm_c),
              "named_cells": named, "price_x_rvol": dict(sorted(matrix_rv.items())),
              "price_x_technical_alignment": dict(sorted(matrix_ta.items())),
              "price_x_rvol_x_technical_alignment": dict(sorted(matrix_3.items())),
              "labels_are_evidence_structure_not_buy_sell_watch": True}

    # Phase 8
    phase8 = {"industry": group_table(pt, comparable, "industry_overlay"),
              "exchange": group_table(pt, comparable, "exchange_overlay")}

    # Phase 9 + 10
    ffr = ff["records"]
    rows9 = {}
    for t in FF_COHORT:
        r = ffr[t]
        rows9[t] = {"foreign_buy_value_vnd": r["foreign_buy_value"], "foreign_sell_value_vnd": r["foreign_sell_value"],
                    "foreign_net_value_vnd": r["foreign_net_value"], "value_unit": r["value_unit"],
                    "session_date": r["session_date"], "target_session_aligned": r["session_date"] == TARGET_SESSION,
                    "chain_sha256": r["chain_identity"]["chain_sha256"], "pages": r["pages"],
                    "session_return": pt[t]["session_return"] if t in pt else None,
                    "rvol20": pt[t]["rvol20"] if t in pt else None}
    by_net = sorted(FF_COHORT, key=lambda t: (-ffr[t]["foreign_net_value"], t))
    for i, t in enumerate(by_net, 1):
        rows9[t]["rank_net_desc"] = i
    for i, t in enumerate(sorted(FF_COHORT, key=lambda t: (-ffr[t]["foreign_buy_value"], t)), 1):
        rows9[t]["rank_buy_desc"] = i
    for i, t in enumerate(sorted(FF_COHORT, key=lambda t: (-ffr[t]["foreign_sell_value"], t)), 1):
        rows9[t]["rank_sell_desc"] = i
    phase9 = {
        "authority": "DNSE_RETROSPECTIVE_VALUE_ONLY", "denominator": len(ff_c), "records": rows9,
        "totals_vnd": {"buy": sum(ffr[t]["foreign_buy_value"] for t in FF_COHORT),
                       "sell": sum(ffr[t]["foreign_sell_value"] for t in FF_COHORT),
                       "net": sum(ffr[t]["foreign_net_value"] for t in FF_COHORT)},
        "net_buy_count": sum(1 for t in FF_COHORT if ffr[t]["foreign_net_value"] > 0),
        "net_sell_count": sum(1 for t in FF_COHORT if ffr[t]["foreign_net_value"] < 0),
        "net_flat_count": sum(1 for t in FF_COHORT if ffr[t]["foreign_net_value"] == 0),
        "ranking_net_desc": by_net,
        "not_used": ["foreign_volume_as_absolute_shares", "foreign_room_as_authority", "institutional_intent"],
        "cohort_is_owner_watchlist_not_market_sample": True,
    }
    obs = recon["flow_price_observer"]["records"]
    combo = Counter(f"PRICE_{obs[t]['price_sign']}|{obs[t]['flow_sign']}" for t in FF_COHORT if obs[t]["status"] == "DESCRIBED")
    phase10 = {
        "logic": "recovery_session_market_reconstruction/v1 flow_price_observer (existing deterministic recovery observer, reused as retained)",
        "semantics": recon["flow_price_observer"]["semantics"], "denominator": sum(1 for t in FF_COHORT if obs[t]["status"] == "DESCRIBED"),
        "combinations": dict(sorted(combo.items())),
        "records": {t: {**obs[t], "session_return": rows9[t]["session_return"], "foreign_net_value_vnd": rows9[t]["foreign_net_value_vnd"]} for t in FF_COHORT},
        "flow_price_divergence_shadow": "NOT_APPLIED_MULTI_SESSION_PRODUCTION_INPUTS_NOT_AVAILABLE_IN_ISOLATED_RECOVERY",
        "causality": "NONE_CLAIMED",
    }

    # Phase 11
    abs_med = quantile(sorted(abs(r) for r in rets), 0.5)
    phase11 = select_representatives(pt, ff, phase3["distribution"]["p90"], abs_med, FF_COHORT)
    phase11["parameters"] = {"comparable_cohort_return_p90": phase3["distribution"]["p90"], "comparable_cohort_median_abs_return": abs_med,
                             "limits": SELECTION_LIMITS}

    # Market regime descriptors: the existing market_regime_breadth_context/v1 rule (_descriptor,
    # THRESHOLD) applied to the recovered cohort's temporally valid observations. No new threshold.
    import market_regime_breadth_context as mrb
    above_n = phase6["ma20"]["above"]
    at_or_below_n = phase6["ma20"]["below"] + phase6["ma20"]["at"]
    trend_den = above_n + at_or_below_n
    trend_desc = mrb._descriptor(above_n, at_or_below_n, trend_den, prefix="BREADTH")
    mom_desc = mrb._descriptor(phase6["momentum_20d"]["positive"], phase6["momentum_20d"]["negative"],
                               phase6["momentum_20d"]["denominator"], prefix="MOMENTUM_BREADTH")
    ret_desc = mrb._descriptor(phase3["breadth"]["advancing"], phase3["breadth"]["declining"],
                               phase3["breadth"]["denominator"], prefix="SESSION_RETURN_BREADTH")
    above_share = share(above_n, trend_den)
    participation = "EMPIRICAL_COHORT_TREND_PARTICIPATION_MIXED"
    if above_share is not None and above_share >= mrb.THRESHOLD:
        participation = "EMPIRICAL_COHORT_TREND_PARTICIPATION_BROAD"
    elif above_share is not None and above_share <= 1 - mrb.THRESHOLD:
        participation = "EMPIRICAL_COHORT_TREND_PARTICIPATION_NARROW"
    regime = {
        "rule_identity": mrb.METHOD, "threshold": mrb.THRESHOLD,
        "application": "EXISTING_RULE_APPLIED_TO_RECOVERED_EXACT_SESSION_COHORT_NOT_A_market_regime_breadth_context_ARTIFACT",
        "trend_breadth": trend_desc, "momentum_breadth": mom_desc, "session_return_breadth": ret_desc,
        "trend_participation": {"descriptor": participation, "above_ma20_share": above_share, "eligible_count": trend_den},
        "authority_boundary": "CONTEMPORANEOUS_RECOVERED_COHORT_DESCRIPTOR_NOT_FORECAST_NOT_TIMING_NOT_OFFICIAL_MARKET",
    }

    # Phase 12
    b, d = phase3["breadth"], phase3["distribution"]
    ind = phase8["industry"]
    table = [
        {"axis": "MARKET_REGIME_BREADTH_DESCRIPTORS", "measured": {"trend": trend_desc["descriptor"], "momentum": mom_desc["descriptor"],
                                                                   "session_return": ret_desc["descriptor"], "participation": participation},
         "denominator": f"TECHNICAL_HISTORY_COHORT n={trend_den} / RETURN_COMPARABLE_COHORT n={phase3['breadth']['denominator']}",
         "status": "MEASURED_EXISTING_RULE", "limitation": "market_regime_breadth_context/v1 threshold 0.60 on the recovered cohort; not an official regime or forecast"},
        {"axis": "RECOVERED_BREADTH", "measured": {k: b[k] for k in ("advancing", "declining", "unchanged", "advance_decline_ratio", "positive_breadth_share", "negative_breadth_share")},
         "denominator": "RETURN_COMPARABLE_COHORT n=%d" % b["denominator"], "status": "MEASURED",
         "limitation": f"Recovered exact-session comparable cohort only; not official VN market breadth; {n_cand - len(exact):,} of {n_cand:,} candidates not exact-session observed"},
        {"axis": "ADJACENT_SUBCOHORT_BREADTH", "measured": {k: phase3["adjacent_subcohort"]["breadth"][k] for k in ("advancing", "declining", "unchanged", "positive_breadth_share")},
         "denominator": "RETURN_COMPARABLE_ADJACENT_SUBCOHORT n=%d" % len(adjacent), "status": "MEASURED_SENSITIVITY",
         "limitation": "Excludes names whose last retained close predates the cohort previous session"},
        {"axis": "RETURN_DISTRIBUTION", "measured": {k: d[k] for k in ("median", "mean", "p10", "q1", "q3", "p90")},
         "denominator": "RETURN_COMPARABLE_COHORT n=%d" % d["n"], "status": "MEASURED",
         "limitation": "Adjusted/retrospective DNSE basis; non-adjacent prior closes span multiple sessions"},
        {"axis": "DISPERSION", "measured": {"pstdev": d["pstdev"], "iqr": d["iqr"]},
         "denominator": "RETURN_COMPARABLE_COHORT n=%d" % d["n"], "status": "MEASURED",
         "limitation": "Population SD sensitive to illiquid/non-adjacent tails"},
        {"axis": "SESSION_BAR_STRUCTURE", "measured": {"upper_quartile_close_share": c["upper_quartile_close_share"], "lower_quartile_close_share": c["lower_quartile_close_share"],
                                                        "close_above_open": phase4["close_vs_open"]["close_above_open"], "close_below_open": phase4["close_vs_open"]["close_below_open"]},
         "denominator": "EXACT_SESSION_OBSERVED with high>low n=%d" % c["denominator"], "status": "MEASURED",
         "limitation": "Price structure only; no behavioral inference"},
        {"axis": "RELATIVE_VOLUME_PARTICIPATION", "measured": {"median_rvol20": phase5["distribution"]["median"], **{k: v["share"] for k, v in lv.items()}},
         "denominator": "RELATIVE_VOLUME_COHORT n=%d" % len(rv), "status": "MEASURED",
         "limitation": "Dimensionless same-provider ratio; no shares/lots/value/liquidity authority"},
        {"axis": "TECHNICAL_PARTICIPATION", "measured": {"above_ma20_share": share(phase6["ma20"]["above"], phase6["ma20"]["denominator"]),
                                                          "momentum20_positive_share": share(phase6["momentum_20d"]["positive"], phase6["momentum_20d"]["denominator"]),
                                                          "market_structure_v3": phase6["market_structure_state_v3"]},
         "denominator": "TECHNICAL_HISTORY_COHORT n=%d (MA20) / EXACT n=%d (V3 states)" % (len(ma_known), len(exact)), "status": "MEASURED",
         "limitation": "Adjusted/retrospective history; historical PIT not qualified; close-only structure"},
        {"axis": "GROUP_CONCENTRATION", "measured": {"positive_breadth_pattern": ind["positive_breadth_pattern"], "negative_breadth_pattern": ind["negative_breadth_pattern"],
                                                      "net_negative_groups": ind["net_negative_group_count"], "net_positive_groups": ind["net_positive_group_count"],
                                                      "adequate_groups": ind["adequate_group_count"]},
         "denominator": "SECTOR_OVERLAY_COHORT adequate industry groups n=%d" % ind["adequate_group_count"], "status": "MEASURED_OVERLAY",
         "limitation": "CURRENT_RESEARCH_OVERLAY_ACQUIRED_OR_RETAINED_LATER labels; not exchange sector indices"},
        {"axis": "FOREIGN_FLOW_WATCHLIST", "measured": {"net_total_vnd": phase9["totals_vnd"]["net"], "net_buy_count": phase9["net_buy_count"], "net_sell_count": phase9["net_sell_count"],
                                                         "price_flow_combinations": phase10["combinations"]},
         "denominator": "FOREIGN_FLOW_COHORT n=11 (owner watchlist, not a market sample)", "status": "MEASURED_SMALL_FIXED_COHORT",
         "limitation": "DNSE retrospective VALUE only; association not causation; not official exchange foreign-flow"},
    ]

    # Phase 13
    limitations = [
        f"{n_cand:,} = frozen ACQUISITION_ATTEMPT_COHORT from current runtime metadata; not an official or PIT market universe",
        (f"{quality['exact_session_count']:,} = EXACT_SESSION_OBSERVED; {quality['prior_session_only_count']:,} PRIOR_SESSION_ONLY; "
         f"{quality['provider_rejected_count']:,} PROVIDER_REJECTED; {quality['no_history_count']:,} NO_HISTORY; "
         f"{quality['transport_failure_count'] + quality['rate_limit_count'] + quality['unknown_count']} transport/rate-limit/unknown"),
        "ACTIVE_UNIVERSE authority unavailable (UNKNOWN_NOT_PROMOTED); no official-universe denominator",
        "Denominators differ by feature; every metric names its cohort",
        f"Return-comparable cohort uses last retained prior close; {len(comparable) - len(adjacent)} names compare against a close older than {cohort_prev}",
        "Historical DNSE price series is adjusted/retrospective (DNSE_REST_DAILY_ADJUSTED_RETROSPECTIVE_DESCRIPTIVE_RAW_AS_TRADED_NOT_PROMOTED); raw-as-traded not promoted",
        f"Historical PIT NOT QUALIFIED; recovery is not what Stock Lookup would have known or decided on {TARGET_SESSION}",
        (f"All data acquired retrospectively {recon['acquisition_time_semantics']['acquired_at_min']} .. "
         f"{recon['acquisition_time_semantics']['acquired_at_max']}; knowledge_available_at is never earlier than acquired_at"),
        "Exchange/industry classifications are CURRENT_RESEARCH_OVERLAY_ACQUIRED_OR_RETAINED_LATER, never KNOWN_AS_OF_2026_09_25",
        "Fundamentals/valuation/catalysts NOT attached; current evidence would be a later overlay, never target-session PIT",
        "Foreign flow = DNSE_RETROSPECTIVE_VALUE_ONLY for 11 owner-watchlist names; no volume/room/intent authority; association not causation",
        "Relative volume is a dimensionless same-provider ratio (mean-of-prior-20 baseline in the recovery contract; market_wide_relative_volume_research uses a median-of-prior-20 baseline) - no liquidity/sizing authority",
        "Price unit SOURCE_PRICE_UNIT_UNDOCUMENTED; only ratios are reported",
        "No imputation; missing values are excluded and counted",
        "No BUY/SELL/WATCH, score, probability or overall market verdict is emitted",
    ]

    compact = {t: {k: pt[t][k] for k in ("exchange_overlay", "industry_overlay", "prior_session", "prior_session_class", "session_return",
                                          "rvol20", "intraday_return", "gap_from_prior_close", "range_over_prior_close",
                                          "close_location_value", "close_vs_ma20", "momentum_20d", "technical_alignment",
                                          "close_history_depth")} | {"structure": pt[t]["structure"]} for t in exact}

    return {
        "evidence_verification": ev["verification"],
        "cohorts": cohorts,
        "breadth_and_returns": phase3,
        "session_bar_structure": phase4,
        "relative_volume": phase5,
        "technical": phase6,
        "participation_matrix": phase7,
        "group_overlay": phase8,
        "foreign_flow": phase9,
        "price_foreign_flow": phase10,
        "representative_tickers": phase11,
        "market_regime_breadth": regime,
        "market_state_evidence_table": table,
        "missingness_and_limitations": {"limitations": limitations, "imputation": "NONE",
                                        "analysis_contract_parameters": {
                                            "return_buckets": RETURN_BUCKETS, "float_guard": FLOAT_GUARD, "rvol_levels": RVOL_LEVELS,
                                            "clv_upper": CLV_UPPER_QUARTILE, "clv_lower": CLV_LOWER_QUARTILE, "wide_range_rule": WIDE_RANGE_RULE,
                                            "small_sample_min_comparable": SMALL_SAMPLE_MIN_COMPARABLE,
                                            "breadth_pattern_broad_share": BREADTH_PATTERN_BROAD_SHARE,
                                            "breadth_pattern_concentrated_share": BREADTH_PATTERN_CONCENTRATED_SHARE,
                                            "quantile_method": QUANTILE_METHOD, "dispersion_method": DISPERSION_METHOD}},
        "per_ticker": compact,
    }


# ---- Markdown ----------------------------------------------------------------------------------------

def pct(x: float | None, nd: int = 2) -> str:
    return "n/a" if x is None else f"{x*100:+.{nd}f}%"


def pl(x: float | None, nd: int = 1) -> str:
    return "n/a" if x is None else f"{x*100:.{nd}f}%"


def num(x: float | None, nd: int = 3) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


def vnd(x: int) -> str:
    return f"{x/1e9:+,.2f} bn" if x < 0 or x > 0 else "0"


def render_md(result: Mapping[str, Any]) -> str:
    c = result["content"]
    TARGET_SESSION = result["target_session"]
    co, p3, p4, p5, p6, p7, p8, p9, p10, p11 = (c[k] for k in ("cohorts", "breadth_and_returns", "session_bar_structure", "relative_volume",
                                                              "technical", "participation_matrix", "group_overlay", "foreign_flow",
                                                              "price_foreign_flow", "representative_tickers"))
    L: list[str] = []
    a = L.append
    a(f"# Deterministic market analysis — {TARGET_SESSION} (historical backfill)")
    a("")
    a(f"- Contract: `{ANALYSIS_CONTRACT}` · kind `{ANALYSIS_KIND}`")
    a(f"- Code base HEAD: `{result['code_base_head']}` (actual module hashes in manifest)")
    a(f"- Reconstruction: `{result['reconstruction_identity']}`")
    a(f"- Canonical content SHA-256: `{result['canonical_content_sha256']}`")
    a(f"- Generated: {result['generated_at']}")
    tp = result["temporal"]
    a(f"- Execution mode: **`{result['operating_mode']}`** (source `{result['source_mode']}`) · target session `{tp['target_session']}` · executed at `{tp['executed_at']}`")
    a(f"- Acquired `{tp['acquired_at_min']}` .. `{tp['acquired_at_max']}` · knowledge available no earlier than `{tp['knowledge_available_at']}`")
    a(f"- Status: `SESSION_RECONSTRUCTED` · `HISTORICAL_BACKFILL` · `{tp['pit_status']}` · publication `{result['publication']}` · M1 eligible **false** · actionable **false**")
    a("")
    a("> Retrospective, evidence-bound description of the recovered exact-session cohort. Not official VN market breadth, not a PIT reconstruction, not a recommendation. No BUY/SELL/WATCH, score, probability or overall verdict.")
    a("")
    a("## 1. Coverage and cohorts")
    a("")
    a("| Cohort | Count | Definition |")
    a("|---|---:|---|")
    for k, v in co.items():
        a(f"| {k} | {v['count']:,} | {v['definition']} |")
    a("")
    mc = p3["missing_or_non_comparable"]
    a(f"Missingness from {co['ACQUISITION_ATTEMPT_COHORT']['count']:,}: not exact-session {mc['acquisition_attempt_not_exact']} (prior-session-only {mc['by_disposition']['prior_session_only_count']}, provider-rejected {mc['by_disposition']['provider_rejected_count']}, no-history {mc['by_disposition']['no_history_count']}, transport {mc['by_disposition']['transport_failure_count']}, rate-limited {mc['by_disposition']['rate_limit_count']}, unknown {mc['by_disposition']['unknown_count']}); exact without prior close {mc['exact_without_prior_close']}; non-adjacent prior close {p3['non_adjacent_count']}.")
    a("")
    a("## 2. Breadth and return distribution")
    a("")
    a("Breadth over the recovered exact-session comparable cohort (not official VN market breadth).")
    a("")
    a("| Measure | Comparable (n=%d) | Adjacent sub-cohort (n=%d) |" % (p3["breadth"]["denominator"], p3["adjacent_subcohort"]["breadth"]["denominator"]))
    a("|---|---:|---:|")
    b, ba = p3["breadth"], p3["adjacent_subcohort"]["breadth"]
    d, da = p3["distribution"], p3["adjacent_subcohort"]["distribution"]
    for label, x, y in (("Advancing", b["advancing"], ba["advancing"]), ("Declining", b["declining"], ba["declining"]), ("Unchanged", b["unchanged"], ba["unchanged"])):
        a(f"| {label} | {x} | {y} |")
    a(f"| A/D ratio | {num(b['advance_decline_ratio'])} | {num(ba['advance_decline_ratio'])} |")
    a(f"| Positive breadth | {pl(b['positive_breadth_share'])} | {pl(ba['positive_breadth_share'])} |")
    a(f"| Negative breadth | {pl(b['negative_breadth_share'])} | {pl(ba['negative_breadth_share'])} |")
    for k, lab in (("median", "Median"), ("mean", "Mean"), ("p10", "P10"), ("q1", "Q1"), ("q3", "Q3"), ("p90", "P90")):
        a(f"| {lab} return | {pct(d[k])} | {pct(da[k])} |")
    for k, lab in (("pstdev", "Cross-sectional SD (population)"), ("iqr", "IQR")):
        a(f"| {lab} of returns | {pl(d[k], 2)} | {pl(da[k], 2)} |")
    tc, tca = p3["threshold_counts"], p3["adjacent_subcohort"]["threshold_counts"]
    for k in ("gt_plus_1pct", "gt_plus_2pct", "gt_plus_3pct", "lt_minus_1pct", "lt_minus_2pct", "lt_minus_3pct"):
        a(f"| {k} | {tc[k]['count']} ({pl(tc[k]['share'])}) | {tca[k]['count']} ({pl(tca[k]['share'])}) |")
    a("")
    a("## 3. Session bar structure")
    a("")
    clv = p4["close_location_value"]
    a("| Measure | Value | Denominator |")
    a("|---|---:|---:|")
    cvo = p4["close_vs_open"]
    a(f"| Close > open / < open / = open | {cvo['close_above_open']} / {cvo['close_below_open']} / {cvo['close_equal_open']} | {cvo['denominator']} |")
    a(f"| Median intraday return (close/open) | {pct(p4['intraday_return_close_over_open']['median'])} | {p4['intraday_return_close_over_open']['n']} |")
    g = p4["gap_from_prior_close"]
    a(f"| Gap up / down / none vs prior close | {g['gap_up']} / {g['gap_down']} / {g['no_gap']} | {g['denominator']} |")
    a(f"| Median gap | {pct(g['distribution']['median'])} | {g['denominator']} |")
    a(f"| Median high-low range / prior close | {pl(p4['range_over_prior_close']['distribution']['median'], 2)} | {p4['range_over_prior_close']['denominator']} |")
    a(f"| Median close location in range | {num(clv['distribution']['median'])} | {clv['denominator']} (zero-range excluded: {clv['zero_range_bars_excluded']}) |")
    a(f"| Close in upper quartile of range | {clv['upper_quartile_close_count']} ({pl(clv['upper_quartile_close_share'])}) | {clv['denominator']} |")
    a(f"| Close in lower quartile of range | {clv['lower_quartile_close_count']} ({pl(clv['lower_quartile_close_share'])}) | {clv['denominator']} |")
    a(f"| Gap-up but close < open | {p4['gap_up_close_below_open']['count']} | {p4['gap_up_close_below_open']['denominator']} |")
    a(f"| Gap-down but close > open | {p4['gap_down_close_above_open']['count']} | {p4['gap_down_close_above_open']['denominator']} |")
    w = p4["wide_range"]
    a(f"| Wide-range (≥ cohort P75 range {pl(w['cohort_p75_range_over_prior_close'], 2)}): positive / negative / unchanged close | {w['wide_range_positive_close']} / {w['wide_range_negative_close']} / {w['wide_range_unchanged_close']} | {w['wide_range_count']} of {w['denominator']} |")
    a(f"| OHLC-inconsistent bars | {p4['bar_ohlc_consistency']['inconsistent_count']} | {p4['bar_ohlc_consistency']['denominator']} |")
    a("")
    a("Measurable price structure only; no accumulation/distribution/institutional inference.")
    a("")
    a("## 4. Relative volume (DNSE provider-scoped, dimensionless)")
    a("")
    rd = p5["distribution"]
    a(f"Cohort n={rd['n']} (insufficient prior-20 baseline: {p5['insufficient_baseline_count']}). Median {num(rd['median'],2)}x · mean {num(rd['mean'],2)}x · Q1 {num(rd['q1'],2)}x · Q3 {num(rd['q3'],2)}x · P90 {num(rd['p90'],2)}x · max {num(rd['max'],2)}x.")
    a("")
    a("The mean is dominated by a few names with near-zero prior-20 baselines (thin trading); the median is the robust central value.")
    a("")
    a("| Level | Count | Share |")
    a("|---|---:|---:|")
    for k, v in p5["levels"].items():
        a(f"| RVOL {k} | {v['count']} | {pl(v['share'])} |")
    a("")
    a("| Price × RVOL (n=%d) | >1.0x | ≤1.0x | ≥1.5x | ≥2.0x |" % p5["price_direction_x_rvol"]["denominator"])
    a("|---|---:|---:|---:|---:|")
    cx = p5["price_direction_x_rvol"]["counts"]
    for dname in ("up", "down", "flat"):
        a(f"| Price {dname} | {cx[f'price_{dname}__rvol_gt_1.0x']} | {cx[f'price_{dname}__rvol_le_1.0x']} | {cx[f'price_{dname}__rvol_ge_1.5x']} | {cx[f'price_{dname}__rvol_ge_2.0x']} |")
    a("")
    a("No conversion to shares, lots, traded value, liquidity capacity, sizing or execution.")
    a("")
    a("## 5. Technical state (adjusted/retrospective basis; historical PIT not qualified)")
    a("")
    m = p6["ma20"]
    mo = p6["momentum_20d"]
    a(f"- Close vs MA20: above {m['above']} · below {m['below']} · at {m['at']} of {m['denominator']} (unavailable {m['unavailable']}) → above share {pl(share(m['above'], m['denominator']))}")
    a(f"- 20-session momentum: positive {mo['positive']} · negative {mo['negative']} · zero {mo['zero']} of {mo['denominator']}; median {pct(mo['distribution']['median'])}")
    ta = p6["technical_alignment"]
    a(f"- Sign alignment (n={ta['denominator']}): " + " · ".join(f"{k} {v}" for k, v in ta["counts"].items()))
    a("")
    a(f"Existing-helper state counts (denominator = exact cohort {p6['existing_helper_state_counts_denominator_exact_cohort']}):")
    a("")
    a("| Feature | Counts |")
    a("|---|---|")
    for k in ("structure_status_20_session_close_only", "breakout_event", "market_structure_state_v3", "bos_state_v3", "choch_state_v3",
              "breakout_state_v3", "range_state", "self_relative_volatility_state", "ma20_slope_state", "rsi14_zone", "ma_ordering_20_50_100_200", "macd_sign"):
        a(f"| {k} | " + ", ".join(f"{s} {n}" for s, n in p6[k].items()) + " |")
    a(f"| VCP | {p6['vcp']} |")
    a("")
    a("BOS/CHoCH/breakout = close-based rule measurement, not institutional activity and not buy/sell signals.")
    a("")
    a("## 6. Participation matrix (evidence structure, not labels)")
    a("")
    a(f"Denominator: return-comparable cohort n={p7['denominator']}.")
    a("")
    a("| Cell | Count |")
    a("|---|---:|")
    for k, v in p7["named_cells"].items():
        a(f"| {k} | {v} |")
    a("")
    a("## 7. Industry / exchange overlay")
    a("")
    a(f"Labels: `CURRENT_RESEARCH_OVERLAY_ACQUIRED_OR_RETAINED_LATER` (never known as of {TARGET_SESSION}). Not exchange sector-index returns.")
    a("")
    ind = p8["industry"]
    a("| Industry (overlay) | Obs | Comp | Median ret | Mean ret | Adv/Dec/Unch | Pos breadth | Median RVOL | Above MA20 | Flag |")
    a("|---|---:|---:|---:|---:|---|---:|---:|---:|---|")
    order = ind["descriptive_ranking_by_median_return"] + sorted(g for g in ind["groups"] if g not in ind["descriptive_ranking_by_median_return"])
    for gname in order:
        r = ind["groups"][gname]
        a(f"| {gname} | {r['observed_ticker_count']} | {r['return_comparable_count']} | {pct(r['median_return'])} | {pct(r['mean_return'])} | {r['advancing']}/{r['declining']}/{r['unchanged']} | {pl(r['positive_breadth_share'])} | {num(r['median_rvol20'],2)} | {pl(r['above_ma20_share'])} | {'SMALL_SAMPLE' if r['small_sample'] else ''} |")
    a("")
    a(f"- Descriptive strongest (median): {', '.join(ind['strongest_groups_descriptive'])}; weakest: {', '.join(ind['weakest_groups_descriptive'])}")
    a(f"- Adequate groups {ind['adequate_group_count']}: net-negative {ind['net_negative_group_count']}, net-positive {ind['net_positive_group_count']}, balanced {ind['balanced_group_count']} → `{ind['negative_breadth_pattern']}`, `{ind['positive_breadth_pattern']}`")
    a(f"- Top-3 groups hold {pl(ind['top3_share_of_advancers'])} of advancers (vs {pl(ind['top3_adv_groups_share_of_comparable'])} of comparable names) and {pl(ind['top3_share_of_decliners'])} of decliners (vs {pl(ind['top3_dec_groups_share_of_comparable'])})")
    a("")
    ex = p8["exchange"]
    a("| Exchange (overlay) | Comp | Median ret | Adv/Dec/Unch | Pos breadth | Median RVOL | Above MA20 |")
    a("|---|---:|---:|---|---:|---:|---:|")
    for gname, r in ex["groups"].items():
        a(f"| {gname} | {r['return_comparable_count']} | {pct(r['median_return'])} | {r['advancing']}/{r['declining']}/{r['unchanged']} | {pl(r['positive_breadth_share'])} | {num(r['median_rvol20'],2)} | {pl(r['above_ma20_share'])} |")
    a("")
    a("## 8. Foreign flow (DNSE retrospective VALUE only, 11 owner-watchlist names)")
    a("")
    a("| Ticker | Buy (VND bn) | Sell (VND bn) | Net (VND bn) | Net rank | Price ret | Aligned | Chain SHA-256 (prefix) |")
    a("|---|---:|---:|---:|---:|---:|---|---|")
    for t in p9["ranking_net_desc"]:
        r = p9["records"][t]
        a(f"| {t} | {r['foreign_buy_value_vnd']/1e9:,.2f} | {r['foreign_sell_value_vnd']/1e9:,.2f} | {r['foreign_net_value_vnd']/1e9:+,.2f} | {r['rank_net_desc']} | {pct(r['session_return'])} | {r['target_session_aligned']} | `{r['chain_sha256'][:16]}` |")
    tv = p9["totals_vnd"]
    a(f"| **Total** | {tv['buy']/1e9:,.2f} | {tv['sell']/1e9:,.2f} | {tv['net']/1e9:+,.2f} | | | | |")
    a("")
    a(f"Net buy {p9['net_buy_count']} · net sell {p9['net_sell_count']} · flat {p9['net_flat_count']}. Price × flow (n={p10['denominator']}): " + ", ".join(f"{k} {v}" for k, v in p10["combinations"].items()) + ". Association only; no causal claim.")
    a("")
    a("## 9. Representative tickers (deterministic selection for later qualitative research)")
    a("")
    a("| Category | Rule | Eligible | Selected |")
    a("|---|---|---:|---|")
    for k, v in p11["categories"].items():
        a(f"| {k} | {v['rule']} | {v['eligible_count']} | {', '.join(v['selected']) or '—'} |")
    a("")
    a("| Ticker | Reasons | Return | RVOL20 | vs MA20 | Mom20 | CLV | Exch | Industry (overlay) | FF net (VND bn) |")
    a("|---|---|---:|---:|---|---:|---:|---|---|---:|")
    for t, r in p11["tickers"].items():
        k = r["key_metrics"]
        ffn = "" if k["foreign_net_value_vnd"] is None else f"{k['foreign_net_value_vnd']/1e9:+,.2f}"
        a(f"| {t} | {', '.join(r['reason_codes'])} | {pct(k['session_return'])} | {num(k['rvol20'],2)} | {k['close_vs_ma20'] or 'n/a'} | {pct(k['momentum_20d'])} | {num(k['close_location_value'],2)} | {k['exchange_overlay']} | {k['industry_overlay']} | {ffn} |")
    a("")
    a(f"Selected after dedup: {p11['selected_count_after_dedup']}. Selection is evidence structure, not a recommendation.")
    a("")
    rg = c["market_regime_breadth"]
    a("## 10. Market regime breadth descriptors (existing rule, recovered cohort)")
    a("")
    a(f"Rule `{rg['rule_identity']}` threshold {rg['threshold']}: trend `{rg['trend_breadth']['descriptor']}` · momentum `{rg['momentum_breadth']['descriptor']}` · session return `{rg['session_return_breadth']['descriptor']}` · participation `{rg['trend_participation']['descriptor']}` (above-MA20 share {pl(rg['trend_participation']['above_ma20_share'])} of {rg['trend_participation']['eligible_count']}). Contemporaneous cohort descriptor; not a forecast, timing signal or official market regime.")
    a("")
    a("## 11. Evidence-bound market-state table")
    a("")
    a("| Axis | Measured | Denominator | Status | Limitation |")
    a("|---|---|---|---|---|")
    for row in c["market_state_evidence_table"]:
        meas = "; ".join(f"{k}={(f'{v:.4g}' if isinstance(v, float) else v)}" for k, v in row["measured"].items())
        a(f"| {row['axis']} | {meas} | {row['denominator']} | {row['status']} | {row['limitation']} |")
    a("")
    a("No overall BULLISH/BEARISH/BUY/SELL, market score or probability is emitted; interpretation belongs to the subsequent AI research stage.")
    a("")
    a("## 12. Limitations")
    a("")
    for x in c["missingness_and_limitations"]["limitations"]:
        a(f"- {x}")
    a("")
    return "\n".join(L) + "\n"


# ---- Build / write (idempotent) ----------------------------------------------------------------------

class ImmutableBackfillConflict(RuntimeError):
    """A retained backfill artifact exists with different canonical content -> fail closed."""


def build_analysis(*, code_root: Path, recovery_root: Path, target_session: str, generated_at: str | None = None) -> dict[str, Any]:
    """Verify the retained recovery evidence, then analyse it. Never calls a provider."""
    from execution_context import ExecutionContext, HISTORICAL_BACKFILL

    session = datetime.fromisoformat(target_session).date().isoformat()
    code_root, recovery_root = Path(code_root).resolve(), Path(recovery_root).resolve()
    if str(code_root) not in sys.path:
        sys.path.insert(0, str(code_root))
    ev = verify_evidence(code_root, recovery_root, session)
    content = analyse(ev)
    content_sha = sha256_bytes(canonical_json(content).encode("utf-8"))
    generated_at = generated_at or datetime.now(VN_TZ).isoformat()
    acquired = ev["recon"]["acquisition_time_semantics"]
    ff_times = [c.get("store_observed_at") for c in ev["manifest_inputs"]["foreign_flow_chains"].values()]
    context = ExecutionContext(mode=HISTORICAL_BACKFILL, target_session=session, executed_at=generated_at,
                               acquired_at=acquired["acquired_at_max"], knowledge_available_at=acquired["acquired_at_max"],
                               pit_status="NOT_PIT_QUALIFIED", publication_policy=PUBLICATION_POLICY)
    temporal = {
        "target_session": session, "observation_time": session, "executed_at": context.executed_at,
        "execution_date": datetime.fromisoformat(context.executed_at).date().isoformat(),
        "acquired_at_min": acquired["acquired_at_min"], "acquired_at_max": acquired["acquired_at_max"],
        "knowledge_available_at": context.knowledge_available_at,
        "knowledge_rule": "PER_OBSERVATION_KNOWLEDGE_AVAILABLE_AT_EQUALS_ITS_OWN_RETROSPECTIVE_ACQUIRED_AT",
        "known_on_target_session": False,
        "provider_source_event_times_foreign_flow": sorted(t for t in ff_times if t),
        "source_provenance": "DNSE_RETAINED_RAW_RECOVERY_REPLAY_VERIFIED",
        "pit_status": context.pit_status, "price_basis": ev["recon"]["price_basis"], "raw_as_traded": "NOT_PROMOTED",
    }
    module_sha = sha256_file(Path(__file__).resolve())
    manifest_body = {
        "schema_version": "1.0.0", "analysis_contract": ANALYSIS_CONTRACT, "analysis_kind": ANALYSIS_KIND,
        "target_session": session, "temporal_claim": TEMPORAL_CLAIM,
        "analysis_temporal_claim": "RETROSPECTIVE_SESSION_MARKET_ANALYSIS_NOT_PIT",
        "execution_mode": EXECUTION_MODE, "source_mode": SOURCE_MODE,
        "qualification_boundary": "ALL_RECOVERY_RAW_AND_JOURNALS_REVERIFIED_BEFORE_ANALYSIS",
        "analysis_module_sha256": module_sha,
        **ev["manifest_inputs"],
        "provider_calls": 0,
    }
    manifest_sha = sha256_bytes(canonical_json(manifest_body).encode("utf-8"))
    manifest = {**manifest_body, "generated_at": generated_at, "manifest_content_sha256": manifest_sha,
                "manifest_identity": f"{ANALYSIS_CONTRACT}:input_manifest:{manifest_sha}",
                "volatile_fields_excluded_from_identity": ["generated_at", "manifest_content_sha256", "manifest_identity"]}
    result = {
        "schema_version": "1.0.0", "analysis_contract": ANALYSIS_CONTRACT, "analysis_kind": ANALYSIS_KIND,
        "target_session": session, "code_base_head": ev["manifest_inputs"]["code_base_head"],
        "reconstruction_identity": ev["recon"]["artifact_identity"], "input_manifest_identity": manifest["manifest_identity"],
        "operating_mode": EXECUTION_MODE, "source_mode": SOURCE_MODE, "temporal_claim": TEMPORAL_CLAIM,
        "session_status": ["SESSION_RECONSTRUCTED", "HISTORICAL_BACKFILL", "NOT_PIT_QUALIFIED"],
        "temporal": temporal,
        "pit_friday_decision_reconstruction": False, "m1_live_acceptance_eligible": context.m1_live_acceptance_eligible,
        "publication": PUBLICATION_POLICY, "is_actionable": False, "overall_verdict": "NOT_EMITTED_BY_CONTRACT",
        "generated_at": generated_at,
        "volatile_fields_excluded_from_identity": ["generated_at", "temporal.executed_at", "temporal.execution_date"],
        "canonical_content_sha256": content_sha, "content": content,
    }
    return {"manifest": manifest, "result": result}


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def write_outputs(out: Path, built: Mapping[str, Any]) -> dict[str, Any]:
    """Write once. A rerun with identical canonical content keeps the retained files byte-for-byte
    (including their original generated_at); different content fails closed."""
    out = Path(out)
    analysis_path, manifest_path = out / "deterministic_market_analysis.json", out / "analysis_input_manifest.json"
    md_path = out / "deterministic_market_analysis.md"
    manifest, result = built["manifest"], built["result"]
    if analysis_path.exists() or manifest_path.exists() or md_path.exists():
        try:
            old_result, old_manifest = load_json(analysis_path), load_json(manifest_path)
        except (OSError, ValueError) as exc:
            raise ImmutableBackfillConflict(f"RETAINED_ANALYSIS_UNREADABLE:{out}") from exc
        if (old_result.get("canonical_content_sha256") != result["canonical_content_sha256"]
                or old_manifest.get("manifest_content_sha256") != manifest["manifest_content_sha256"]):
            raise ImmutableBackfillConflict(f"IMMUTABLE_BACKFILL_CONFLICT:{out}")
        if not md_path.exists() or md_path.read_text(encoding="utf-8") != render_md(old_result):
            raise ImmutableBackfillConflict(f"RETAINED_ANALYSIS_MARKDOWN_MISMATCH:{out}")
        return {"status": "UNCHANGED_IDEMPOTENT_RERUN", "manifest": old_manifest, "result": old_result}
    out.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(_dump(manifest), encoding="utf-8")
    analysis_path.write_text(_dump(result), encoding="utf-8")
    # Render from the key-normalized (retained) form so a rerun can re-derive the identical Markdown.
    md_path.write_text(render_md(json.loads(_dump(result))), encoding="utf-8")
    return {"status": "WRITTEN", "manifest": manifest, "result": result}


# ---- Main --------------------------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code-root", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--recovery-root", required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    try:
        built = build_analysis(code_root=Path(args.code_root), recovery_root=Path(args.recovery_root), target_session=args.session)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"status": "BLOCKED_EVIDENCE_INTEGRITY", "reason": f"{type(exc).__name__}:{exc}"}))
        return 2
    written = write_outputs(Path(args.out), built)
    print(json.dumps({"status": written["status"], "canonical_content_sha256": written["result"]["canonical_content_sha256"],
                      "manifest_content_sha256": written["manifest"]["manifest_content_sha256"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
