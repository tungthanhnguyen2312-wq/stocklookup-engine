"""Structure-based base / near-pivot setup watch (L8 SETUP DISCOVERY, 2026-12-10).

Why this exists: every technical strategy lane is keyed to the 20-day tactical classifier's
``entry_state`` (``polymorphic_current_strategy_classification``), and the queue tier re-checks the
same state (``current_opportunity_prioritization._lane_tier``). A ticker sitting in a tight
multi-week base just under its pivot therefore gets no strategy, tier ``MONITOR`` and lands deep in
``EARLY_SETUPS`` (PAN 09/12: 211/295). The structure engine that could see the base runs only in
post-close, after Level 2 has fixed the tier, so a strategy lane cannot consume it without a
pipeline reorder.

This module is the smallest additive path instead: a pure, deterministic read of the exact-session
DNSE OHLCV window that the Daily brief already decodes, emitting a capped review list
(``opportunity_sets.structure_base_setups``). It changes no posture, tier, strategy, ordering or
partition. Every listed name carries its own trigger (close above the base pivot), failure
(close back below the pivot after firing) and invalidation (close below the base low).

Thresholds are fixed ex ante and were measured, not fitted, universe-wide
(``claude-reports/hl-tasks/HL-20261210-WAVE1/L8/REPORT.md``): every one of 36 neighbouring
parameter variants kept a positive median 20-session excess return and roughly half the
baseline's -10% tail. No probability, target, score, size or execution authority is implied.
"""
from __future__ import annotations

import math
from statistics import fmean
from typing import Any, Callable, Mapping, Sequence

CONTRACT_VERSION = "structure_base_setup_watch/v1"

BASE_SESSIONS = 20             # pivot / base low window: the 20 completed sessions before T0
MIN_HISTORY = 120              # minimum completed sessions before T0 (as measured)
MAX_BASE_WIDTH = 0.15          # pivot / base_low - 1
CONTRACTION_MAX = 0.90         # mean range of last 10 vs sessions -60..-11
DRY_UP_MAX = 0.80              # mean volume of last 10 vs last 60
NEAR_PIVOT_MIN = -0.04         # close within 4 % below the pivot
FIRED_MAX_EXTENSION = 0.05     # same-session fire at most 5 % past the pivot (extension rule)
FIRE_VOLUME_RATIO = 1.5        # session volume vs 20-session mean on a fire
ACTIVITY_FLOOR = 1_000_000.0   # mean(close*volume) over 20 sessions, provider price units (~1bn VND)
MAX_LISTED = 10                # flooding cap
RETAINED_BARS = MIN_HISTORY + 1
SURFACED_ELSEWHERE = frozenset({"INITIATE_ON_BREAKOUT", "ACCUMULATE_ON_RETEST", "HOLD_DO_NOT_ADD"})

RULE = {
    "base": f"20-session base (sessions T-20..T-1): pivot/base_low-1 <= {MAX_BASE_WIDTH}; higher low "
            "(min low T-9..T > min low T-20..T-11; T-10 excluded, original evaluated rule); range contraction <= "
            f"{CONTRACTION_MAX} OR volume dry-up <= {DRY_UP_MAX}",
    "near_pivot": f"{NEAR_PIVOT_MIN:+.0%} <= close/pivot-1 <= 0",
    "just_fired": f"0 < close/pivot-1 <= {FIRED_MAX_EXTENSION:.0%} AND volume >= {FIRE_VOLUME_RATIO}x 20-session mean",
    "trigger": "a later close above the pivot",
    "failure": "after firing, a close back at or below the pivot (about half of historical fires did this within 5 sessions)",
    "invalidation": "a close below the base low",
    "activity_floor": "mean(close*volume) over 20 sessions >= 1e6 provider units; descriptive activity floor, NOT liquidity authority",
    "excluded": "postures already surfaced elsewhere: " + ", ".join(sorted(SURFACED_ELSEWHERE)),
    "order_and_cap": f"|distance to pivot| ascending, then base width ascending, then ticker; at most {MAX_LISTED}",
}


def _finite_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def compact_bars(row: Mapping[str, Any] | None) -> list[tuple[str, float, float, float, float]]:
    """Session-ordered (session, high, low, close, volume) tail of a p3f9b record; tiny and pure."""
    if not isinstance(row, Mapping):
        return []
    observations = row.get("observations")
    if not isinstance(observations, (list, tuple)):
        return []
    bars = []
    sessions = set()
    for obs in observations:
        if not isinstance(obs, Mapping):
            return []
        values = tuple(obs.get(k) for k in ("high", "low", "close", "volume"))
        session = obs.get("session")
        if (not isinstance(session, str) or not session or session in sessions
                or not all(_finite_number(v) for v in values)):
            return []
        high, low, close, volume = values
        if not (high >= close >= low > 0 and volume >= 0):
            return []
        sessions.add(session)
        bars.append((session, *map(float, values)))
    bars.sort(key=lambda bar: bar[0])
    return bars[-RETAINED_BARS:]


def collector() -> tuple[dict[str, list], Callable[[str, Any], None]]:
    """A record sink for ``load_record_artifact`` keeping only the compact bar tail per ticker."""
    store: dict[str, list] = {}

    def sink(ticker: str, row: Any) -> None:
        if isinstance(row, Mapping):
            store[ticker] = compact_bars(row)
    return store, sink


def features(bars: Sequence[tuple[str, float, float, float, float]], session: str) -> dict[str, Any] | None:
    """Structure features at T0 == ``session`` from bars up to and including T0 only."""
    if len(bars) < RETAINED_BARS or bars[-1][0] != session:
        return None
    previous = None
    for day, high, low, close, volume in bars:
        if (not isinstance(day, str) or (previous is not None and day <= previous)
                or not all(_finite_number(v) for v in (high, low, close, volume))
                or not (high >= close >= low > 0 and volume >= 0)):
            return None
        previous = day
    high = [b[1] for b in bars]; low = [b[2] for b in bars]; close = [b[3] for b in bars]; volume = [b[4] for b in bars]
    i = len(bars) - 1
    pivot, base_low = max(high[i - BASE_SESSIONS:i]), min(low[i - BASE_SESSIONS:i])
    if base_low <= 0 or close[i] <= 0 or any(c <= 0 for c in close[i - 60:i + 1]):
        return None
    def mean_range(a: int, b: int) -> float:
        return fmean((high[k] - low[k]) / close[k] for k in range(a, b))
    v60, v20 = fmean(volume[i - 60:i]), fmean(volume[i - 20:i])
    return {
        "close": close[i], "pivot": pivot, "base_low": base_low,
        "base_width": pivot / base_low - 1,
        "distance_to_pivot": close[i] / pivot - 1,
        "higher_low": min(low[i - 9:i + 1]) > min(low[i - 20:i - 10]),
        "range_contraction": mean_range(i - 10, i) / max(mean_range(i - 60, i - 10), 1e-12),
        "volume_dry_up": (fmean(volume[i - 10:i]) / v60) if v60 > 0 else None,
        "session_volume_ratio": (volume[i] / v20) if v20 > 0 else None,
        "activity": fmean(close[k] * volume[k] for k in range(i - 20, i)),
    }


def classify(f: Mapping[str, Any] | None) -> str | None:
    """``NEAR_PIVOT`` / ``JUST_FIRED`` / None. Pure function of the T0 features."""
    if not f or f["activity"] < ACTIVITY_FLOOR:
        return None
    dry = f["volume_dry_up"]
    base = (f["base_width"] <= MAX_BASE_WIDTH and f["higher_low"]
            and (f["range_contraction"] <= CONTRACTION_MAX or (dry is not None and dry <= DRY_UP_MAX)))
    if not base:
        return None
    d = f["distance_to_pivot"]
    if NEAR_PIVOT_MIN <= d <= 0:
        return "NEAR_PIVOT"
    ratio = f["session_volume_ratio"]
    if 0 < d <= FIRED_MAX_EXTENSION and ratio is not None and ratio >= FIRE_VOLUME_RATIO:
        return "JUST_FIRED"
    return None


def build(*, session: str, bars_by_ticker: Mapping[str, Sequence], current_records: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Capped, additive review list. ``current_records`` = Integrated Decision records (same session)."""
    candidates = []
    eligible_count = 0
    for ticker in sorted(bars_by_ticker):
        record = current_records.get(ticker)
        if not isinstance(record, Mapping):
            continue
        try:
            f = features(bars_by_ticker[ticker], session)
        except (ArithmeticError, IndexError, KeyError, TypeError, ValueError):
            # A corrupt ticker cannot hide valid setups elsewhere in the universe.
            continue
        if f is None:
            continue
        eligible_count += 1
        status = classify(f)
        if status is None or record.get("research_action_posture") in SURFACED_ELSEWHERE:
            continue
        r = lambda v: round(v, 6)
        candidates.append({
            "ticker": ticker, "setup_status": status,
            "pivot": f["pivot"], "base_low": f["base_low"], "close": f["close"],
            "distance_to_pivot_pct": r(f["distance_to_pivot"]), "base_width_pct": r(f["base_width"]),
            "range_contraction_ratio": r(f["range_contraction"]),
            "volume_dry_up_ratio": None if f["volume_dry_up"] is None else r(f["volume_dry_up"]),
            "session_volume_ratio": None if f["session_volume_ratio"] is None else r(f["session_volume_ratio"]),
            "trigger": {"operator": ">", "reference_field": "close", "reference_level": f["pivot"],
                        "state": "FIRED_THIS_SESSION" if status == "JUST_FIRED" else "NOT_FIRED"},
            "failure": {"operator": "<=", "reference_field": "close", "reference_level": f["pivot"], "applies": "AFTER_TRIGGER_FIRES"},
            "invalidation": {"operator": "<", "reference_field": "close", "reference_level": f["base_low"]},
            "research_action_posture": record.get("research_action_posture"),
            "tactical_phase": record.get("tactical_phase"),
            "decision_identity": record.get("decision_identity"),
        })
    candidates.sort(key=lambda c: (abs(c["distance_to_pivot_pct"]), c["base_width_pct"], c["ticker"]))
    listed = candidates[:MAX_LISTED]
    return {
        "contract_version": CONTRACT_VERSION, "session": session, "status": "AVAILABLE",
        "rule": RULE, "evaluated_count": eligible_count,
        "qualifying_count": len(candidates), "listed_count": len(listed), "cap": MAX_LISTED,
        "overflow_tickers": [c["ticker"] for c in candidates[MAX_LISTED:]],
        "setups": listed,
        "authority_boundary": {
            "review_visibility_only": True, "does_not_change_posture_tier_strategy_or_ordering": True,
            "no_probability_target_score_or_size": True, "price_basis": "DNSE_EXACT_SESSION_RESEARCH_PRICES_NOT_PIT_AUTHORITY",
            "activity_floor_is_not_liquidity_authority": True, "is_actionable": False,
        },
    }


def unavailable(session: str, reason: str) -> dict[str, Any]:
    """Same result schema for an absent/unreadable optional input."""
    result = build(session=session, bars_by_ticker={}, current_records={})
    result.update(status="UNAVAILABLE", reason=reason)
    return result
