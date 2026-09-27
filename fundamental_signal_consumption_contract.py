"""Fundamental Signal Consumption Contract (INTEGRATED_FUNDAMENTAL_STATE_CONSUMPTION_RECONCILIATION_V1).

The one deterministic adapter between the fundamental producers and the Integrated Decision.
The Integrated Decision's fundamental reader was written against a hypothesised vocabulary
(SAFE/STRESSED leverage, EXPANDING growth, a bare ``TURNAROUND``, un-prefixed trajectories) that
the Financial V2 engine never emitted, so most computed states never reached ``fundamental_state``.
This module replaces those scattered string comparisons with one explicit mapping from each
producer's own vocabulary to five separate semantic axes:

- LEVEL -- an absolute condition, asserted only where a producer itself classifies one;
- DIRECTION -- change, never quality (an improving debt/equity ratio says nothing about whether
  the debt level is safe);
- TRANSITION -- a negative-base earnings sign transition, never ordinary percentage growth;
- APPLICABILITY -- the producer's own entity gating (corporate, bank, securities, unresolved);
- FITNESS -- qualification, source feature, period, freshness and basis, carried unchanged.

It computes no ratio, no threshold and no score, and it promotes no authority: a proxy stays a
proxy, a stale period stays labelled stale, and a period after the decision session never enters
the synthesis. ``fundamental_state`` is derived from explicit dimension votes by the unchanged
Integrated Decision fundamental policy; the components stay alongside it.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Mapping, Sequence

from operational_fundamental_context_integration import MAX_COMPLETED_QUARTER_LAG
from opportunity_axis_freshness import CURRENT, STALE_BUT_RESEARCH_USABLE, classify_financial_period_freshness

CONTRACT_VERSION = "fundamental_signal_consumption/v1"
DERIVATION_RULE = "integrated_fundamental_direction_policy_over_dimension_votes/v1"

DIALECT_FINANCIAL_V2 = "financial_analysis_compact/v1"
DIALECT_OPERATIONAL_BRIDGE = "entity_aware_operational_fundamental_context_integration/v1"

# ── fundamental_state vocabulary (unchanged; owned here, aliased by the Integrated Decision) ──
FUNDAMENTAL_IMPROVING = "IMPROVING"
FUNDAMENTAL_STABLE = "STABLE"
FUNDAMENTAL_MIXED = "MIXED"
FUNDAMENTAL_DETERIORATING = "DETERIORATING"
FUNDAMENTAL_TURNAROUND = "TURNAROUND"
FUNDAMENTAL_INSUFFICIENT = "INSUFFICIENT"

# ── Axes ─────────────────────────────────────────────────────────────────────────────────────
LEVEL = "LEVEL"
DIRECTION = "DIRECTION"
TRANSITION = "TRANSITION"
COMPOSITION = "COMPOSITION"

HEALTHY = "HEALTHY"
STRESSED = "STRESSED"
DESCRIPTIVE_ONLY = "DESCRIPTIVE_ONLY"
IMPROVING = "IMPROVING"
STABLE = "STABLE"
WORSENING = "WORSENING"
MIXED = "MIXED"
RISING = "RISING"
FALLING = "FALLING"
UNAVAILABLE = "UNAVAILABLE"
UNKNOWN = "UNKNOWN"

LOSS_TO_PROFIT = "LOSS_TO_PROFIT"
PROFIT_TO_LOSS = "PROFIT_TO_LOSS"
LOSS_NARROWED = "LOSS_NARROWED"
LOSS_WIDENED = "LOSS_WIDENED"
ZERO_BASE = "ZERO_BASE"
ADVERSE_SIGN_TRANSITION_UNRESOLVED = "ADVERSE_SIGN_TRANSITION_UNRESOLVED"
NONE_OBSERVED = "NONE_OBSERVED"

APPLICABLE = "APPLICABLE"
NON_APPLICABLE = "NON_APPLICABLE"
UNRESOLVED = "UNRESOLVED"

DECISION = "DECISION"
EVIDENCE_ONLY = "EVIDENCE_ONLY"

FAVORABLE = "FAVORABLE"
ADVERSE = "ADVERSE"
NEUTRAL = "NEUTRAL"

NOT_EVALUATED = "NOT_EVALUATED_NO_DECISION_SESSION"

#: A transition on a seasonally comparable basis. A sequential (QoQ) sign flip is a transition
#: vote but never the TURNAROUND override -- mirroring the engine's own TURNAROUND_CONTEXT,
#: which it asserts from the same-quarter YoY transition only.
TURNAROUND_BASES = frozenset({"SAME_QUARTER_YOY", "TTM"})
#: TURNAROUND asserts a current event. A transition from a stale period stays a labelled vote;
#: it never becomes the current TURNAROUND state.
TURNAROUND_FRESHNESS = frozenset({CURRENT, NOT_EVALUATED})

_INDUSTRIAL = "INDUSTRIAL_FINANCIAL_ANALYSIS"
_GENERIC = "UNCLASSIFIED_GENERIC_FINANCIAL_ANALYSIS"
_USABLE_FEATURE_FITNESS = frozenset({"READY", "RESEARCH_PROXY"})
_NI_TRANSITION_FEATURES = ("net_income_qoq", "net_income_same_quarter_yoy", "net_income_ttm_yoy")
_GROWTH_CONSENSUS_FEATURES = ("revenue_qoq", "revenue_same_quarter_yoy", "net_income_qoq", "net_income_same_quarter_yoy")

# Applicability families: which entity a producer computes the signal for.
_CORPORATE = "CORPORATE"
_GENERIC_PRIMITIVE = "GENERIC_PRIMITIVE"  # corporate, or an unresolved entity the producer explicitly allows
_BANK = "BANK"
_SECURITIES = "SECURITIES"

# ── The contract: one row per consumed producer signal ────────────────────────────────────────
# ``values`` maps the producer's own vocabulary to the contract value; any other producer value
# is UNKNOWN and never guessed. ``codes`` are the decision reason codes per polarity.
SIGNALS: dict[str, dict[str, Any]] = {
    "profitability_level": {
        "producer_field": "profitability_state", "dimension": "PROFITABILITY", "axis": LEVEL,
        "family": _GENERIC_PRIMITIVE, "role": DECISION,
        "values": {"PROFITABLE": HEALTHY, "LOSS_MAKING": STRESSED},
        "codes": {FAVORABLE: "PROFITABLE_CORE_OPERATIONS", ADVERSE: "OBSERVED_LOSS_MAKING"},
        "semantic": "Sign of the latest compatible standalone-quarter net income (a level).",
    },
    "earnings_transition": {
        "producer_field": "earnings_turnaround_state", "dimension": "PROFITABILITY", "axis": TRANSITION,
        "family": _CORPORATE, "role": DECISION,
        "values": {LOSS_TO_PROFIT: LOSS_TO_PROFIT, PROFIT_TO_LOSS: PROFIT_TO_LOSS, LOSS_NARROWED: LOSS_NARROWED,
                   LOSS_WIDENED: LOSS_WIDENED, ZERO_BASE: ZERO_BASE},
        "codes": {},  # basis-specific, see _transition_code
        "semantic": "Negative-base net-income sign transition (qoq, same-quarter yoy, ttm); never growth.",
    },
    "growth_direction": {
        "producer_field": "growth_state", "dimension": "GROWTH", "axis": DIRECTION,
        "family": _CORPORATE, "role": DECISION,
        "values": {"GROWING": IMPROVING, "CONTRACTING": WORSENING, "STABLE": STABLE},
        "codes": {FAVORABLE: "REVENUE_GROWTH_EXPANDING", ADVERSE: "REVENUE_CONTRACTION"},
        "semantic": "Engine consensus of positive-base revenue/net-income qoq and same-quarter yoy growth.",
    },
    "net_margin_direction": {
        "producer_field": "margin_state", "dimension": "MARGINS", "axis": DIRECTION,
        "family": _CORPORATE, "role": DECISION,
        "values": {"MARGIN_EXPANDING": IMPROVING, "MARGIN_COMPRESSING": WORSENING, "MARGIN_STABLE": STABLE},
        "codes": {FAVORABLE: "MARGIN_EXPANSION", ADVERSE: "MARGIN_COMPRESSION"},
        "semantic": "Consecutive-quarter change of the same-provider net margin (a direction, not a level).",
    },
    "gross_margin_direction": {
        "producer_field": "gross_margin_trajectory_state", "dimension": "MARGINS", "axis": DIRECTION,
        "family": _CORPORATE, "role": DECISION,
        "values": {"GROSS_MARGIN_IMPROVING": IMPROVING, "GROSS_MARGIN_WORSENING": WORSENING, "GROSS_MARGIN_STABLE": STABLE},
        "codes": {FAVORABLE: "GROSS_MARGIN_EXPANSION", ADVERSE: "GROSS_MARGIN_COMPRESSION"},
        "semantic": "Same-quarter prior-year change of the same-provider gross margin (a direction).",
    },
    "cash_conversion_level": {
        "producer_field": "cash_conversion_state", "dimension": "CASH_QUALITY", "axis": LEVEL,
        "family": _CORPORATE, "role": DECISION,
        "values": {"HEALTHY": HEALTHY, "WEAK": STRESSED},
        "codes": {FAVORABLE: "POSITIVE_CASH_CONVERSION_PROXY", ADVERSE: "WEAK_CASH_CONVERSION_PROXY"},
        "semantic": ("Sign of CFO / net income. The sign means cash quality only over positive same-period "
                     "earnings; otherwise the level is not asserted."),
    },
    "free_cash_flow_proxy_direction": {
        "producer_field": "free_cash_flow_proxy_direction_state", "dimension": "CASH_QUALITY", "axis": DIRECTION,
        "family": _CORPORATE, "role": EVIDENCE_ONLY,
        "values": {"IMPROVING": IMPROVING, "WORSENING": WORSENING, "STABLE": STABLE},
        "codes": {},
        "semantic": "Same-quarter YoY change of OCF + signed capex; the engine declares it never affects decisions.",
    },
    "equity_to_assets_direction": {
        "producer_field": "balance_sheet_state", "dimension": "CAPITAL_STRUCTURE", "axis": DIRECTION,
        "family": _GENERIC_PRIMITIVE, "role": DECISION,
        "values": {"STRENGTHENING": IMPROVING, "DETERIORATING": WORSENING, "STABLE": STABLE},
        "codes": {FAVORABLE: "BALANCE_SHEET_STRENGTHENING", ADVERSE: "BALANCE_SHEET_DETERIORATING"},
        "semantic": ("Equity/assets same-quarter YoY direction; where the engine has no ratio, its feature-store "
                     "fallback (shareholders' equity YoY trajectory, research proxy) with the same labels."),
    },
    "debt_to_equity_direction": {
        "producer_field": "leverage_state", "dimension": "CAPITAL_STRUCTURE", "axis": DIRECTION,
        "family": _CORPORATE, "role": DECISION,
        "values": {"IMPROVING": IMPROVING, "WORSENING": WORSENING, "STABLE": STABLE},
        "codes": {FAVORABLE: "DEBT_TO_EQUITY_DECREASING", ADVERSE: "DEBT_TO_EQUITY_INCREASING"},
        "semantic": ("Explicit interest-bearing debt / equity same-quarter YoY direction. A direction only: "
                     "an improving ratio never implies a safe debt level."),
    },
    "net_working_capital_direction": {
        "producer_field": "working_capital_trajectory_state", "dimension": "LIQUIDITY", "axis": DIRECTION,
        "family": _CORPORATE, "role": DECISION,
        "values": {"WORKING_CAPITAL_IMPROVING": IMPROVING, "WORKING_CAPITAL_WORSENING": WORSENING,
                   "WORKING_CAPITAL_STABLE": STABLE},
        "codes": {FAVORABLE: "WORKING_CAPITAL_IMPROVING", ADVERSE: "WORKING_CAPITAL_WORSENING"},
        "semantic": "Same-quarter YoY change of current assets minus current liabilities (a direction).",
    },
    "current_ratio_direction": {
        "producer_field": "current_ratio_trajectory_state", "dimension": "LIQUIDITY", "axis": DIRECTION,
        "family": _CORPORATE, "role": DECISION,
        "values": {"CURRENT_RATIO_IMPROVING": IMPROVING, "CURRENT_RATIO_WORSENING": WORSENING,
                   "CURRENT_RATIO_STABLE": STABLE},
        "codes": {FAVORABLE: "CURRENT_RATIO_IMPROVING", ADVERSE: "CURRENT_RATIO_WORSENING"},
        "semantic": "Same-quarter YoY change of current assets / current liabilities (same inputs as NWC).",
    },
    "net_working_capital_level": {
        "producer_field": "working_capital_state", "dimension": "LIQUIDITY", "axis": LEVEL,
        "family": _CORPORATE, "role": EVIDENCE_ONLY,
        "values": {"POSITIVE_NET_WORKING_CAPITAL": DESCRIPTIVE_ONLY, "NEGATIVE_NET_WORKING_CAPITAL": DESCRIPTIVE_ONLY,
                   "ZERO_NET_WORKING_CAPITAL": DESCRIPTIVE_ONLY},
        "codes": {},
        "semantic": "Sign of net working capital; the engine declares it descriptive, never a healthy/avoid verdict.",
    },
    "resilience_level": {
        "producer_field": "resilience_state", "dimension": "RESILIENCE", "axis": LEVEL,
        "family": _CORPORATE, "role": EVIDENCE_ONLY,
        "values": {"RESILIENT": HEALTHY, "STRESSED": STRESSED},
        "codes": {},
        "semantic": "Engine composite of profitability, margin, cash and balance states; counting it would double-count them.",
    },
    "bank_asset_quality_direction": {
        "producer_field": "bank_asset_quality_state", "dimension": "BANK_ASSET_QUALITY", "axis": DIRECTION,
        "family": _BANK, "role": DECISION,
        "values": {"IMPROVING": IMPROVING, "WORSENING": WORSENING, "STABLE": STABLE},
        "codes": {FAVORABLE: "BANK_ASSET_QUALITY_IMPROVING", ADVERSE: "BANK_ASSET_QUALITY_WORSENING"},
        "semantic": "NPL / customer loans same-quarter YoY direction; falling is improving (engine polarity).",
    },
    "bank_funding_direction": {
        "producer_field": "bank_funding_state", "dimension": "BANK_FUNDING", "axis": DIRECTION,
        "family": _BANK, "role": DECISION,
        "values": {"IMPROVING": IMPROVING, "WORSENING": WORSENING, "STABLE": STABLE},
        "codes": {FAVORABLE: "BANK_FUNDING_IMPROVING", ADVERSE: "BANK_FUNDING_WORSENING"},
        "semantic": "Loans / deposits same-quarter YoY direction; falling is improving (engine polarity).",
    },
    "bank_efficiency_direction": {
        "producer_field": "bank_efficiency_state", "dimension": "BANK_EFFICIENCY", "axis": DIRECTION,
        "family": _BANK, "role": DECISION,
        "values": {"IMPROVING": IMPROVING, "WORSENING": WORSENING, "STABLE": STABLE},
        "codes": {FAVORABLE: "BANK_EFFICIENCY_IMPROVING", ADVERSE: "BANK_EFFICIENCY_WORSENING"},
        "semantic": "Cost / income same-quarter YoY direction; falling is improving (engine polarity).",
    },
    "securities_fvtpl_intensity": {
        "producer_field": "fvtpl_asset_intensity_trajectory_state", "dimension": "SECURITIES_COMPOSITION",
        "axis": COMPOSITION, "family": _SECURITIES, "role": EVIDENCE_ONLY,
        "values": {"FVTPL_ASSET_INTENSITY_RISING": RISING, "FVTPL_ASSET_INTENSITY_FALLING": FALLING,
                   "FVTPL_ASSET_INTENSITY_STABLE": STABLE},
        "codes": {},
        "semantic": "Composition trajectory; the engine asserts no polarity.",
    },
    "securities_margin_lending_intensity": {
        "producer_field": "margin_lending_intensity_trajectory_state", "dimension": "SECURITIES_COMPOSITION",
        "axis": COMPOSITION, "family": _SECURITIES, "role": EVIDENCE_ONLY,
        "values": {"MARGIN_LENDING_INTENSITY_RISING": RISING, "MARGIN_LENDING_INTENSITY_FALLING": FALLING,
                   "MARGIN_LENDING_INTENSITY_STABLE": STABLE},
        "codes": {},
        "semantic": "Composition trajectory; the engine asserts no polarity.",
    },
    "securities_brokerage_mix": {
        "producer_field": "brokerage_mix_trajectory_state", "dimension": "SECURITIES_COMPOSITION",
        "axis": COMPOSITION, "family": _SECURITIES, "role": EVIDENCE_ONLY,
        "values": {"BROKERAGE_MIX_RISING": RISING, "BROKERAGE_MIX_FALLING": FALLING, "BROKERAGE_MIX_STABLE": STABLE},
        "codes": {},
        "semantic": "Composition trajectory; the engine asserts no polarity.",
    },
}

#: Levels a consumer might expect but no producer classifies. They stay UNAVAILABLE, never
#: inferred from a direction or from an unclassified numeric value.
UNCLASSIFIED_LEVELS = {
    "CAPITAL_STRUCTURE": "NO_PRODUCER_LEVERAGE_LEVEL_CLASSIFICATION",
    "MARGINS": "NO_PRODUCER_MARGIN_LEVEL_CLASSIFICATION",
}
#: Producer states deliberately not consumed, with the reason (the artifact reports them).
NOT_CONSUMED = {
    "capital_efficiency_state": "PRODUCER_NEVER_STATE_READY_CROSS_PROVIDER_PROXIES",
}

_POLARITY = {HEALTHY: FAVORABLE, STRESSED: ADVERSE, IMPROVING: FAVORABLE, WORSENING: ADVERSE,
             LOSS_TO_PROFIT: FAVORABLE, LOSS_NARROWED: FAVORABLE, LOSS_WIDENED: ADVERSE, PROFIT_TO_LOSS: ADVERSE,
             ADVERSE_SIGN_TRANSITION_UNRESOLVED: ADVERSE}
DIMENSION_ORDER = ("PROFITABILITY", "GROWTH", "MARGINS", "CASH_QUALITY", "CAPITAL_STRUCTURE", "LIQUIDITY",
                   "RESILIENCE", "BANK_ASSET_QUALITY", "BANK_FUNDING", "BANK_EFFICIENCY", "SECURITIES_COMPOSITION")


def polarity(value: Any) -> str:
    return _POLARITY.get(value, NEUTRAL)


def _transition_code(value: str, basis: str | None) -> str | None:
    if value == LOSS_TO_PROFIT:
        return "EARNINGS_TURNAROUND_DETECTED" if basis in TURNAROUND_BASES else "EARNINGS_LOSS_TO_PROFIT_SEQUENTIAL"
    return {LOSS_NARROWED: "EARNINGS_LOSS_NARROWING", LOSS_WIDENED: "EARNINGS_LOSS_WIDENING",
            PROFIT_TO_LOSS: "EARNINGS_TURNED_TO_LOSS",
            ADVERSE_SIGN_TRANSITION_UNRESOLVED: "EARNINGS_ADVERSE_SIGN_TRANSITION"}.get(value)


def _freshness(period: Any, session: str | None) -> tuple[str, list[str], int | None]:
    if session is None:
        return NOT_EVALUATED, [], None
    envelope = classify_financial_period_freshness(source_period=period, decision_session=session,
                                                   maximum_completed_quarter_lag=MAX_COMPLETED_QUARTER_LAG)
    return envelope["freshness_status"], list(envelope["reason_codes"]), envelope["completed_quarter_lag"]


def _applicability(family: str, analysis_family: Any, issuer_type: Any) -> str:
    issuer = str(issuer_type or "unknown").lower()
    if family == _BANK:
        return APPLICABLE if issuer == "bank" else UNRESOLVED if issuer == "unknown" else NON_APPLICABLE
    if family == _SECURITIES:
        return APPLICABLE if issuer == "securities" else UNRESOLVED if issuer == "unknown" else NON_APPLICABLE
    if analysis_family == _INDUSTRIAL:
        return APPLICABLE
    if analysis_family == _GENERIC or issuer == "unknown":
        return UNRESOLVED
    return NON_APPLICABLE


def _signal(signal_id: str, *, producer_value: Any, value: str, applicability: str, qualification: Any,
            source_features: Sequence[str], period: Any, session: str | None, basis: str | None = None,
            role: str | None = None, exclusion: str | None = None, observed: Any = None,
            eligible_when_unresolved: bool = False) -> dict[str, Any]:
    spec = SIGNALS[signal_id]
    freshness, freshness_reasons, lag = _freshness(period, session)
    role = role or spec["role"]
    reasons: list[str] = list(freshness_reasons)
    if exclusion is None:
        if applicability == NON_APPLICABLE:
            exclusion = "ENTITY_NOT_APPLICABLE"
        elif applicability == UNRESOLVED and not eligible_when_unresolved:
            exclusion = "ENTITY_UNRESOLVED"
        elif value == NONE_OBSERVED:
            exclusion = "NO_TRANSITION_OBSERVED"
        elif value == UNKNOWN:
            exclusion = "PRODUCER_VALUE_OUTSIDE_CONTRACT_VOCABULARY"
        elif value == UNAVAILABLE:
            exclusion = "PRODUCER_STATE_UNAVAILABLE"
        elif freshness not in (CURRENT, STALE_BUT_RESEARCH_USABLE, NOT_EVALUATED):
            exclusion = "FINANCIAL_PERIOD_UNAVAILABLE_FOR_DECISION"
    if exclusion:
        reasons.append(exclusion)
    pol = polarity(value)
    code = None
    if pol != NEUTRAL:
        code = _transition_code(value, basis) if spec["axis"] == TRANSITION else spec["codes"].get(pol)
    return {
        "signal_id": signal_id,
        "dimension": spec["dimension"],
        "axis": spec["axis"],
        "producer_field": spec["producer_field"],
        "producer_value": producer_value,
        "value": value,
        **({"observed": observed} if observed is not None else {}),
        "polarity": pol,
        "role": role,
        "applicability": applicability,
        "fitness": {
            "qualification": qualification,
            "source_features": list(source_features),
            "as_of_period": period,
            "basis": basis,
            "freshness": freshness,
            "completed_quarter_lag": lag,
        },
        "decision_eligible": role == DECISION and exclusion is None,
        "exclusion": exclusion,
        "reason_code": code,
        "reason_codes": sorted(set(reasons)),
    }


def _ff(record: Mapping[str, Any], feature: str) -> Mapping[str, Any]:
    fitness = record.get("feature_fitness") if isinstance(record.get("feature_fitness"), Mapping) else {}
    return fitness.get(feature) or {}


def _usable(record: Mapping[str, Any], feature: str) -> bool:
    return _ff(record, feature).get("fitness") in _USABLE_FEATURE_FITNESS


def _map(signal_id: str, producer_value: Any) -> str:
    if producer_value in (None, "UNAVAILABLE", "WORKING_CAPITAL_UNAVAILABLE", "NOT_APPLICABLE"):
        return UNAVAILABLE
    return SIGNALS[signal_id]["values"].get(producer_value, UNKNOWN)


def _latest(periods: Sequence[Any]) -> Any:
    concrete = sorted(str(period) for period in periods if period)
    return concrete[-1] if concrete else None


def financial_v2_signals(record: Mapping[str, Any], *, decision_session: str | None) -> list[dict[str, Any]]:
    """Every consumed Financial V2 compact state as an explicit signal (see ``SIGNALS``)."""
    family, issuer = record.get("analysis_family"), record.get("issuer_type")
    out: list[dict[str, Any]] = []

    def simple(signal_id: str, source: str, *, period_source: str | None = None, **extra: Any) -> None:
        spec = SIGNALS[signal_id]
        producer_value = record.get(spec["producer_field"])
        out.append(_signal(signal_id, producer_value=producer_value, value=_map(signal_id, producer_value),
                           applicability=_applicability(spec["family"], family, issuer),
                           qualification=_ff(record, source).get("fitness"), source_features=[source],
                           period=_ff(record, period_source or source).get("as_of_period"),
                           session=decision_session, **extra))

    # PROFITABILITY level. TURNAROUND_CONTEXT is the engine's transition flag in this field: the
    # level is then not asserted and the transition is read below.
    producer_value = record.get("profitability_state")
    out.append(_signal(
        "profitability_level", producer_value=producer_value,
        value=UNAVAILABLE if producer_value == "TURNAROUND_CONTEXT" else _map("profitability_level", producer_value),
        applicability=_applicability(_GENERIC_PRIMITIVE, family, issuer),
        qualification=_ff(record, "net_income_sign").get("fitness"), source_features=["net_income_sign"],
        period=_ff(record, "net_income_sign").get("as_of_period"), session=decision_session,
        exclusion="PROFITABILITY_STATE_IS_TURNAROUND_TRANSITION_CONTEXT" if producer_value == "TURNAROUND_CONTEXT" else None,
        eligible_when_unresolved=True))
    profitability_value = out[-1]["value"]
    profitability_period = out[-1]["fitness"]["as_of_period"]

    # PROFITABILITY transition: basis and source come from the feature that carries the same
    # engine-classified sign transition; negative-base transitions never become growth.
    transition = record.get("earnings_turnaround_state")
    if producer_value == "TURNAROUND_CONTEXT" and transition in (None, "UNAVAILABLE"):
        transition = LOSS_TO_PROFIT
    source = next((feature for feature in _NI_TRANSITION_FEATURES
                   if transition and _ff(record, feature).get("semantic_transition") == transition), None)
    if producer_value == "TURNAROUND_CONTEXT" and source is None:
        source = "net_income_same_quarter_yoy"
    value = _map("earnings_transition", transition)
    if value == UNAVAILABLE and any(_usable(record, feature) for feature in _NI_TRANSITION_FEATURES):
        value = NONE_OBSERVED
    basis = (_ff(record, source).get("growth_basis") or ("SAME_QUARTER_YOY" if source == "net_income_same_quarter_yoy" else None)
             ) if source else ("UNRESOLVED" if value not in (UNAVAILABLE, NONE_OBSERVED, UNKNOWN) else None)
    out.append(_signal("earnings_transition", producer_value=record.get("earnings_turnaround_state"), value=value,
                       applicability=_applicability(_CORPORATE, family, issuer),
                       qualification=_ff(record, source).get("fitness") if source else None,
                       source_features=[source] if source else list(_NI_TRANSITION_FEATURES),
                       period=_ff(record, source).get("as_of_period") if source else None,
                       session=decision_session, basis=basis))

    # GROWTH: the engine's consensus over positive-base growth features only.
    growth_sources = [feature for feature in _GROWTH_CONSENSUS_FEATURES
                      if _ff(record, feature).get("fitness") == "READY" and not _ff(record, feature).get("semantic_transition")]
    growth_value = _map("growth_direction", record.get("growth_state"))
    out.append(_signal("growth_direction", producer_value=record.get("growth_state"), value=growth_value,
                       applicability=_applicability(_CORPORATE, family, issuer),
                       qualification="READY" if growth_sources else None,
                       source_features=growth_sources or list(_GROWTH_CONSENSUS_FEATURES),
                       period=_latest([_ff(record, feature).get("as_of_period") for feature in growth_sources]),
                       session=decision_session,
                       exclusion=("ENGINE_GROWTH_SOURCES_WITHOUT_CONSENSUS"
                                  if growth_value == UNAVAILABLE and len(growth_sources) > 1 else None)))

    # MARGINS: the net-margin direction carries no period of its own; it is the change into the
    # current net-margin observation, whose period it takes.
    simple("net_margin_direction", "net_margin_direction", period_source="net_margin")
    simple("gross_margin_direction", "gross_margin_direction")

    # CASH_QUALITY level: CFO/NI sign means cash quality only over positive same-period earnings.
    cash_source = "cfo_to_net_income_ttm" if _ff(record, "cfo_to_net_income_ttm").get("fitness") == "READY" else "cfo_to_net_income"
    cash_value = _map("cash_conversion_level", record.get("cash_conversion_state"))
    cash_period = _ff(record, cash_source).get("as_of_period")
    cash_exclusion = None
    if cash_value in (HEALTHY, STRESSED):
        if cash_source == "cfo_to_net_income_ttm":
            cash_exclusion = "CASH_CONVERSION_TTM_EARNINGS_SIGN_NOT_EXPOSED"
        elif not (profitability_value == HEALTHY and cash_period and cash_period == profitability_period):
            cash_exclusion = "CASH_CONVERSION_SIGN_UNDEFINED_WITHOUT_POSITIVE_SAME_PERIOD_EARNINGS"
    out.append(_signal("cash_conversion_level", producer_value=record.get("cash_conversion_state"), value=cash_value,
                       applicability=_applicability(_CORPORATE, family, issuer),
                       qualification=_ff(record, cash_source).get("fitness"), source_features=[cash_source],
                       period=cash_period, session=decision_session, exclusion=cash_exclusion))
    simple("free_cash_flow_proxy_direction", "free_cash_flow_proxy_direction")

    # CAPITAL_STRUCTURE: equity/assets (or its feature-store equity fallback) and explicit D/E.
    balance_value = _map("equity_to_assets_direction", record.get("balance_sheet_state"))
    if _ff(record, "equity_to_assets_direction").get("fitness") == "READY":
        balance_source, balance_role, balance_exclusion = "equity_to_assets_direction", None, None
    elif _ff(record, "equity_yoy").get("fitness") == "RESEARCH_PROXY" and _ff(record, "equity_yoy").get("semantic_transition"):
        balance_source, balance_role, balance_exclusion = "equity_yoy", None, None
    elif balance_value != UNAVAILABLE and _ff(record, "assets_yoy").get("fitness") == "RESEARCH_PROXY":
        # Total-asset growth is balance-sheet size, never balance-sheet strength.
        balance_source, balance_role, balance_exclusion = "assets_yoy", EVIDENCE_ONLY, "ASSET_BASE_GROWTH_IS_NOT_BALANCE_SHEET_STRENGTH"
    else:
        balance_source, balance_role, balance_exclusion = "equity_to_assets_direction", None, None
    out.append(_signal("equity_to_assets_direction", producer_value=record.get("balance_sheet_state"), value=balance_value,
                       applicability=_applicability(_GENERIC_PRIMITIVE, family, issuer),
                       qualification=_ff(record, balance_source).get("fitness"), source_features=[balance_source],
                       period=_ff(record, balance_source).get("as_of_period"), session=decision_session,
                       role=balance_role, exclusion=balance_exclusion, eligible_when_unresolved=True))
    leverage_value = _map("debt_to_equity_direction", record.get("leverage_state"))
    if _ff(record, "debt_to_equity_direction").get("fitness") == "READY" or leverage_value == UNAVAILABLE:
        simple("debt_to_equity_direction", "debt_to_equity_direction")
    else:
        # The engine's fallback re-reads equity/assets: the same measurement, never a second one.
        out.append(_signal("debt_to_equity_direction", producer_value=record.get("leverage_state"), value=leverage_value,
                           applicability=_applicability(_CORPORATE, family, issuer),
                           qualification=_ff(record, "equity_to_assets_direction").get("fitness"),
                           source_features=["equity_to_assets_direction"],
                           period=_ff(record, "equity_to_assets_direction").get("as_of_period"), session=decision_session,
                           role=EVIDENCE_ONLY, exclusion="LEVERAGE_STATE_IS_EQUITY_TO_ASSETS_FALLBACK_DUPLICATE"))

    # LIQUIDITY
    simple("net_working_capital_direction", "net_working_capital_direction")
    simple("current_ratio_direction", "current_ratio_direction")
    simple("net_working_capital_level", "net_working_capital", observed=record.get("working_capital_state"))

    # Composite and specialist families.
    simple("resilience_level", "net_income_sign")
    for signal_id, source in (("bank_asset_quality_direction", "bank_npl_ratio"), ("bank_funding_direction", "bank_ldr"),
                              ("bank_efficiency_direction", "bank_cir")):
        producer_value = record.get(SIGNALS[signal_id]["producer_field"])
        out.append(_signal(signal_id, producer_value=producer_value,
                           value=UNKNOWN if producer_value == "AVAILABLE" else _map(signal_id, producer_value),
                           applicability=_applicability(_BANK, family, issuer),
                           qualification=_ff(record, source).get("fitness"), source_features=[source],
                           period=_ff(record, source).get("as_of_period"), session=decision_session,
                           exclusion="SINGLE_PERIOD_NO_TRAJECTORY" if producer_value == "AVAILABLE" else None))
    for signal_id, source in (("securities_fvtpl_intensity", "fvtpl_asset_intensity"),
                              ("securities_margin_lending_intensity", "margin_lending_asset_intensity"),
                              ("securities_brokerage_mix", "brokerage_revenue_mix")):
        simple(signal_id, source)
    return out


def operational_bridge_signals(record: Mapping[str, Any], *, decision_session: str | None) -> list[dict[str, Any]]:
    """The operational bridge's governed ``financial_context`` as explicit signals.

    The bridge reports a loss->profit same-quarter transition as ``TURNAROUND`` and a
    turned-to-loss / loss-widened transition as growth ``CONTRACTING``; both are transitions here,
    resolved from the bridge's own preserved source feature where it is present.
    """
    context = record.get("financial_context") if isinstance(record.get("financial_context"), Mapping) else record
    usable = record.get("usable_features") if isinstance(record.get("usable_features"), Mapping) else {}
    profit, earnings = usable.get("profit_state") or {}, usable.get("net_income_same_period_yoy") or {}
    qualification = context.get("fitness") or "OPERATIONAL_PROVIDER_RESEARCH_ONLY"
    level_value = _map("profitability_level", context.get("profitability_state"))
    out = [_signal("profitability_level", producer_value=context.get("profitability_state"), value=level_value,
                   applicability=APPLICABLE, qualification=qualification, source_features=["profit_state"],
                   period=_latest(profit.get("input_periods") or []), session=decision_session)]
    categorical = earnings.get("categorical_state")
    if context.get("earnings_turnaround_state") == "TURNAROUND":
        transition = LOSS_TO_PROFIT
    elif context.get("growth_state") == "CONTRACTING":
        transition = {"TURNED_TO_LOSS": PROFIT_TO_LOSS, "LOSS_WIDENED": LOSS_WIDENED}.get(categorical, ADVERSE_SIGN_TRANSITION_UNRESOLVED)
    else:
        transition = UNAVAILABLE
    out.append(_signal("earnings_transition",
                       producer_value={"earnings_turnaround_state": context.get("earnings_turnaround_state"),
                                       "growth_state": context.get("growth_state")},
                       value=transition, applicability=APPLICABLE, qualification=qualification,
                       source_features=["net_income_same_period_yoy"],
                       period=_latest(earnings.get("input_periods") or []) or _latest(profit.get("input_periods") or []),
                       session=decision_session, basis="SAME_QUARTER_YOY" if transition != UNAVAILABLE else None))
    return out


def _resolve(signals: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """One dimension/axis: current evidence supersedes stale; disagreement is shown, never voted."""
    eligible = [signal for signal in signals if signal["decision_eligible"]]
    current = [signal for signal in eligible if signal["fitness"]["freshness"] in (CURRENT, NOT_EVALUATED)]
    used = current or eligible
    superseded = sorted(signal["signal_id"] for signal in eligible if signal not in used)
    polarities = {signal["polarity"] for signal in used} - {NEUTRAL}
    if not used:
        value, vote = None, None
    elif not polarities:
        value, vote = used[0]["value"] if len({signal["value"] for signal in used}) == 1 else STABLE, None
    elif len(polarities) == 1:
        vote = next(iter(polarities))
        value = next(signal["value"] for signal in used if signal["polarity"] == vote)
    else:
        value, vote = MIXED, None
    return {"value": value, "vote": vote, "used": sorted(signal["signal_id"] for signal in used),
            "superseded_by_current": superseded,
            "stale_vote": vote is not None and all(signal["fitness"]["freshness"] == STALE_BUT_RESEARCH_USABLE
                                                  for signal in used if signal["polarity"] == vote)}


def synthesize(signals: Sequence[Mapping[str, Any]], *, dialect: str | None,
               decision_session: str | None, status: Any) -> dict[str, Any]:
    """Multi-dimensional fundamental synthesis plus the compatible ``fundamental_state``."""
    by_key: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for signal in signals:
        by_key.setdefault((signal["dimension"], signal["axis"]), []).append(signal)
    resolved = {key: _resolve(group) for key, group in by_key.items()}

    def axis_value(dimension: str, axis: str) -> Any:
        return (resolved.get((dimension, axis)) or {}).get("value")

    favorable = sorted(f"{d}.{a}" for (d, a), r in resolved.items() if r["vote"] == FAVORABLE)
    adverse = sorted(f"{d}.{a}" for (d, a), r in resolved.items() if r["vote"] == ADVERSE)
    transition = next((s for s in by_key.get(("PROFITABILITY", TRANSITION), []) if s["decision_eligible"]), None)
    turnaround = bool(transition and transition["value"] == LOSS_TO_PROFIT and transition["fitness"]["basis"] in TURNAROUND_BASES
                      and transition["fitness"]["freshness"] in TURNAROUND_FRESHNESS)
    gate = [label for label, hit in (
        ("PROFITABILITY.LEVEL=STRESSED", axis_value("PROFITABILITY", LEVEL) == STRESSED),
        ("GROWTH.DIRECTION=WORSENING", axis_value("GROWTH", DIRECTION) == WORSENING),
        ("CAPITAL_STRUCTURE.DIRECTION=WORSENING", axis_value("CAPITAL_STRUCTURE", DIRECTION) == WORSENING),
    ) if hit]
    drivers = [label for label, hit in (
        ("GROWTH.DIRECTION=IMPROVING", axis_value("GROWTH", DIRECTION) == IMPROVING),
        ("MARGINS.DIRECTION=IMPROVING", axis_value("MARGINS", DIRECTION) == IMPROVING),
        ("LIQUIDITY.DIRECTION=IMPROVING", axis_value("LIQUIDITY", DIRECTION) == IMPROVING),
    ) if hit]
    # The standing Integrated Decision fundamental policy, unchanged, over dimension votes.
    if turnaround:
        state = FUNDAMENTAL_TURNAROUND
    elif len(adverse) > len(favorable) and gate:
        state = FUNDAMENTAL_DETERIORATING
    elif favorable and not adverse:
        state = FUNDAMENTAL_IMPROVING if drivers else FUNDAMENTAL_STABLE
    elif favorable and adverse:
        state = FUNDAMENTAL_MIXED
    elif axis_value("PROFITABILITY", LEVEL) == HEALTHY:
        state = FUNDAMENTAL_STABLE
    else:
        state = FUNDAMENTAL_INSUFFICIENT

    counted = [s for s in signals if s["decision_eligible"]
               and s["signal_id"] in resolved[(s["dimension"], s["axis"])]["used"] and s["reason_code"]]
    supports = list(dict.fromkeys(s["reason_code"] for s in counted if s["polarity"] == FAVORABLE))
    counters = list(dict.fromkeys(s["reason_code"] for s in counted if s["polarity"] == ADVERSE))
    present = [s for s in signals if s["value"] not in (UNAVAILABLE, NONE_OBSERVED)]

    def ids(predicate: Any) -> list[str]:
        return sorted(s["signal_id"] for s in signals if predicate(s))

    dimensions: dict[str, Any] = {}
    for dimension in DIMENSION_ORDER:
        members = [s for s in signals if s["dimension"] == dimension]
        if not members or all(s["applicability"] == NON_APPLICABLE for s in members):
            continue
        entry: dict[str, Any] = {}
        for axis in (LEVEL, DIRECTION, TRANSITION, COMPOSITION):
            group = by_key.get((dimension, axis)) or []
            if not group or all(s["role"] == EVIDENCE_ONLY for s in group):
                continue
            r = resolved[(dimension, axis)]
            value = r["value"]
            if value is None:
                value = NONE_OBSERVED if any(s["value"] == NONE_OBSERVED for s in group) else UNAVAILABLE
            entry[axis.lower()] = value
            if value == MIXED:
                entry.setdefault("conflicting_axes", []).append(axis)
            if r["superseded_by_current"]:
                entry.setdefault("superseded_stale_signals", []).extend(r["superseded_by_current"])
        if dimension in UNCLASSIFIED_LEVELS:
            entry.setdefault("level", UNAVAILABLE)
            entry["level_reason"] = UNCLASSIFIED_LEVELS[dimension]
        context = {s["signal_id"]: s.get("observed") or s["value"] for s in present
                   if s["dimension"] == dimension and s["role"] == EVIDENCE_ONLY and s["applicability"] != NON_APPLICABLE}
        if context:
            entry["context_only"] = dict(sorted(context.items()))
        if entry:
            dimensions[dimension] = entry
    eligible = [s for s in signals if s["decision_eligible"]]
    return {
        "contract_version": CONTRACT_VERSION,
        "source_dialect": dialect,
        "source_status": status,
        "decision_session": decision_session,
        "fundamental_state": state,
        "derivation": {
            "rule": DERIVATION_RULE,
            "favorable_votes": favorable, "adverse_votes": adverse,
            "deterioration_gate": gate, "improving_drivers": drivers,
            "turnaround": {"triggered": turnaround,
                           "transition": transition["value"] if transition else None,
                           "basis": transition["fitness"]["basis"] if transition else None,
                           "freshness": transition["fitness"]["freshness"] if transition else None,
                           "required_bases": sorted(TURNAROUND_BASES),
                           "required_freshness": sorted(TURNAROUND_FRESHNESS)},
            "stale_votes": sorted(f"{d}.{a}" for (d, a), r in resolved.items() if r["stale_vote"]),
        },
        "dimensions": dimensions,
        "strengths": ids(lambda s: s["decision_eligible"] and s["axis"] == LEVEL and s["polarity"] == FAVORABLE),
        "weaknesses": ids(lambda s: s["decision_eligible"] and s["axis"] == LEVEL and s["polarity"] == ADVERSE),
        "improving": ids(lambda s: s["decision_eligible"] and s["axis"] == DIRECTION and s["polarity"] == FAVORABLE),
        "deteriorating": ids(lambda s: s["decision_eligible"] and s["axis"] == DIRECTION and s["polarity"] == ADVERSE),
        "transitions": [{"signal_id": s["signal_id"], "value": s["value"], "basis": s["fitness"]["basis"],
                         "decision_eligible": s["decision_eligible"]}
                        for s in present if s["axis"] == TRANSITION],
        "context_only": ids(lambda s: s["role"] == EVIDENCE_ONLY and s["value"] not in (UNAVAILABLE, UNKNOWN)
                            and s["applicability"] == APPLICABLE),
        "stale": ids(lambda s: s["decision_eligible"] and s["fitness"]["freshness"] == STALE_BUT_RESEARCH_USABLE),
        "excluded": {s["signal_id"]: s["reason_codes"] for s in sorted(present, key=lambda s: s["signal_id"])
                     if not s["decision_eligible"] and s["role"] == DECISION and s["applicability"] != NON_APPLICABLE},
        "missing": ids(lambda s: s["applicability"] == APPLICABLE and s["exclusion"] == "PRODUCER_STATE_UNAVAILABLE"),
        "non_applicable": ids(lambda s: s["applicability"] == NON_APPLICABLE),
        "unresolved_applicability": ids(lambda s: s["applicability"] == UNRESOLVED),
        "decision_signal_freshness": dict(sorted(Counter(s["fitness"]["freshness"] for s in eligible).items())),
        "supporting_reason_codes": supports,
        "contradicting_reason_codes": counters,
        "signals": [dict(s) for s in present],
        "is_actionable": False,
    }


def evaluate(record: Mapping[str, Any] | None, *, decision_session: str | None = None,
             dialect: str | None = None) -> dict[str, Any]:
    """Synthesis for one producer record; ``dialect`` defaults from the record's own contract."""
    if not isinstance(record, Mapping) or (dialect != DIALECT_OPERATIONAL_BRIDGE
                                           and record.get("status") in (None, "ABSENT", "NOT_SUPPLIED")):
        result = synthesize([], dialect=None, decision_session=decision_session,
                            status=(record or {}).get("status") if isinstance(record, Mapping) else None)
        result["contradicting_reason_codes"] = ["FUNDAMENTAL_CONTEXT_ABSENT"]
        return result
    if dialect is None:
        bridge = record.get("source") == DIALECT_OPERATIONAL_BRIDGE or (
            isinstance(record.get("financial_context"), Mapping) and "usable_features" in record)
        dialect = DIALECT_OPERATIONAL_BRIDGE if bridge else DIALECT_FINANCIAL_V2
    if dialect == DIALECT_OPERATIONAL_BRIDGE:
        signals = operational_bridge_signals(record, decision_session=decision_session)
    else:
        signals = financial_v2_signals(record, decision_session=decision_session)
    return synthesize(signals, dialect=dialect, decision_session=decision_session, status=record.get("status"))


def coverage(syntheses: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Market-wide consumption counts over one set of syntheses (no scoring)."""
    present: Counter[str] = Counter()
    eligible: Counter[str] = Counter()
    exclusions: dict[str, Counter[str]] = {}
    freshness: Counter[str] = Counter()
    votes: Counter[str] = Counter()
    for synthesis in syntheses:
        for signal in synthesis.get("signals") or []:
            present[signal["signal_id"]] += 1
            if signal["decision_eligible"]:
                eligible[signal["signal_id"]] += 1
                freshness[signal["fitness"]["freshness"]] += 1
            elif signal.get("exclusion"):
                exclusions.setdefault(signal["signal_id"], Counter())[signal["exclusion"]] += 1
        derivation = synthesis.get("derivation") or {}
        votes.update(f"{label}:{FAVORABLE}" for label in derivation.get("favorable_votes") or [])
        votes.update(f"{label}:{ADVERSE}" for label in derivation.get("adverse_votes") or [])
    return {
        "contract_version": CONTRACT_VERSION,
        "denominator": len(syntheses),
        "source_dialect_distribution": dict(sorted(Counter(str(s.get("source_dialect")) for s in syntheses).items())),
        "signal_present": dict(sorted(present.items())),
        "signal_decision_eligible": dict(sorted(eligible.items())),
        "signal_exclusions": {key: dict(sorted(value.items())) for key, value in sorted(exclusions.items())},
        "decision_signal_freshness": dict(sorted(freshness.items())),
        "dimension_votes": dict(sorted(votes.items())),
        "turnaround_triggered": sum(bool(((s.get("derivation") or {}).get("turnaround") or {}).get("triggered")) for s in syntheses),
        "records_with_stale_votes": sum(bool((s.get("derivation") or {}).get("stale_votes")) for s in syntheses),
    }


def compact_components(synthesis: Mapping[str, Any]) -> dict[str, Any]:
    """The small, stable restatement other surfaces carry (no signal detail)."""
    return {
        "contract_version": CONTRACT_VERSION,
        "dimensions": synthesis.get("dimensions") or {},
        "strengths": synthesis.get("strengths") or [],
        "weaknesses": synthesis.get("weaknesses") or [],
        "improving": synthesis.get("improving") or [],
        "deteriorating": synthesis.get("deteriorating") or [],
        "transitions": [item["value"] for item in synthesis.get("transitions") or [] if item.get("decision_eligible")],
        "stale_decision_signals": synthesis.get("stale") or [],
        "excluded_unavailable_period": sorted(key for key, codes in (synthesis.get("excluded") or {}).items()
                                              if "FINANCIAL_PERIOD_UNAVAILABLE_FOR_DECISION" in codes),
    }
