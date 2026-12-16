"""Feature-specific input fitness registry (CORE_OPERATING_SPINE_PROVIDER_RESILIENCE_FEATURE_FITNESS_AND_PUBLICATION_V1).

WHY THIS MODULE EXISTS
    A resolved exact-session bar is not universally valid for every downstream feature. This
    repository already enforces that fact correctly in several independent places --
    ``technical_structure_context.resolve_target_session_observations`` (exact-session-close
    compatibility for technical/tactical/momentum history),
    ``market_wide_relative_volume_research``'s strict native-DNSE-volume row check (participation/
    relative-volume), ``multi_source_market_evidence_contract.resolve_ticker`` (per-source price
    resolution), ``monetary_basis_contract.compatible`` (currency/scale compatibility for
    valuation), and ``financial_entity_applicability.metric_applicability`` (entity-class
    applicability for corporate-only metrics) -- but each answers only its own narrow question.
    Nothing previously let a caller ask, in one place: "can THIS evidence support THIS
    feature/use?" This module is that catalog and thin router. It answers the general question by
    naming, for each governed use-case family, the exact existing authority that already governs
    it -- it does not re-implement any of them.

WHAT IT ADDS ON TOP
    :data:`USE_CASE_FAMILIES` names the governed families explicitly.  :data:`FAMILY_REGISTRY`
    records, per family, the required fitness dimensions (source/provider, session, price/volume
    representation and basis, historical-series identity, currency/scale/share basis, period,
    freshness, PIT status, entity-class applicability), the fitness-tier vocabulary the
    authoritative mechanism actually reports, and the module/function that owns the verdict.
    :func:`describe` returns one family's registry entry. Where an existing PUBLIC, pure function
    already answers the per-ticker question cheaply, a thin ``evaluate_*`` wrapper below calls it
    directly (never re-deriving its logic); where the authoritative check lives inside another
    module's private per-row loop or is inherently market-wide rather than per-ticker, the
    registry entry names the authority and the wrapper is intentionally omitted rather than
    reimplemented.  :func:`snapshot` returns the whole registry for the
    ``feature_input_fitness_matrix.json`` operations-review artifact.

WHAT IT DOES NOT DO
    It never assigns a fitness tier by its own independent judgment, never widens a verdict an
    authoritative module already narrowed (AI_RULES.md: "Consumers pass through Producer
    verdicts... may narrow... never widen"), never infers price/volume representation from
    magnitude, and never promotes a blocked capability (see :data:`_STANDING_BLOCKED_FAMILIES`,
    which mirrors ``docs/ROADMAP_STATE.json``'s ``blocked_capabilities`` verbatim -- this module
    does not re-litigate those verdicts, only reflects them). It does not change any existing
    consumer's wiring: every module named here already independently enforces its own gate;
    nothing in this repository is required to import this module for its own gate to remain
    correct. This is a consolidation/catalog layer, not a new authority.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import stocklookup_core.financial.financial_entity_applicability as financial_entity_applicability
from stocklookup_core.financial import monetary_basis_contract
from stocklookup_core.evidence import multi_source_market_evidence_contract
from stocklookup_core.evidence import price_basis_feature_fitness
import stocklookup_core.tactical.technical_structure_context as technical_structure_context

CONTRACT_VERSION = "feature_input_fitness_contract/v1"

FITNESS_TIERS = ("READY", "RESEARCH_PROXY", "BLOCKED", "NOT_APPLICABLE", "UNKNOWN")

# ---------------------------------------------------------------------------
# Use-case family names (Section 7 of the owner's operating-spine directive).
# ---------------------------------------------------------------------------
CURRENT_SESSION_PRICE = "CURRENT_SESSION_PRICE"
CURRENT_SESSION_RETURN = "CURRENT_SESSION_RETURN"
MARKET_BREADTH = "MARKET_BREADTH"
CURRENT_SESSION_VOLUME = "CURRENT_SESSION_VOLUME"
RELATIVE_VOLUME = "RELATIVE_VOLUME"
TECHNICAL_CLOSE_HISTORY = "TECHNICAL_CLOSE_HISTORY"
TECHNICAL_VOLUME_HISTORY = "TECHNICAL_VOLUME_HISTORY"
OHLC_GEOMETRY = "OHLC_GEOMETRY"
PRICE_DERIVED_BASIS_FITNESS = "PRICE_DERIVED_BASIS_FITNESS"
VALUATION_PRICE = "VALUATION_PRICE"
MARKET_CAP = "MARKET_CAP"
P_E = "P_E"
P_B = "P_B"
P_S = "P_S"
EV_EBITDA = "EV_EBITDA"
FUNDAMENTAL_RATIO = "FUNDAMENTAL_RATIO"
FINANCIAL_REVENUE_GROWTH = "FINANCIAL_REVENUE_GROWTH"
FINANCIAL_EARNINGS_GROWTH = "FINANCIAL_EARNINGS_GROWTH"
FINANCIAL_MARGIN = "FINANCIAL_MARGIN"
FINANCIAL_ROE_ROA = "FINANCIAL_ROE_ROA"
FINANCIAL_LEVERAGE_LIQUIDITY = "FINANCIAL_LEVERAGE_LIQUIDITY"
FINANCIAL_CASH_FLOW_QUALITY = "FINANCIAL_CASH_FLOW_QUALITY"
FINANCIAL_FREE_CASH_FLOW_PROXY = "FINANCIAL_FREE_CASH_FLOW_PROXY"
ENTERPRISE_VALUE = "ENTERPRISE_VALUE"
EV_SALES = "EV_SALES"
FUNDAMENTAL_PEER_RELATIVE = "FUNDAMENTAL_PEER_RELATIVE"
FUNDAMENTAL_OWN_HISTORY = "FUNDAMENTAL_OWN_HISTORY"
FINANCIAL_POINT_IN_TIME_BACKTEST = "FINANCIAL_POINT_IN_TIME_BACKTEST"
TACTICAL_STRUCTURE = "TACTICAL_STRUCTURE"
MOMENTUM = "MOMENTUM"
PARTICIPATION = "PARTICIPATION"
EXECUTION_LIQUIDITY = "EXECUTION_LIQUIDITY"
CURRENT_SESSION_EXECUTION_CAPACITY_RESEARCH = "CURRENT_SESSION_EXECUTION_CAPACITY_RESEARCH"
CURRENT_SESSION_RISK_SIZE_RESEARCH = "CURRENT_SESSION_RISK_SIZE_RESEARCH"
LIVE_POSITION_SIZING = "LIVE_POSITION_SIZING"
PORTFOLIO_CAPITAL_ALLOCATION = "PORTFOLIO_CAPITAL_ALLOCATION"
HISTORICAL_PIT_SIZE_REPLAY = "HISTORICAL_PIT_SIZE_REPLAY"
PIT_BACKTEST = "PIT_BACKTEST"
EXECUTION_REPLAY = "EXECUTION_REPLAY"

USE_CASE_FAMILIES: tuple[str, ...] = (
    CURRENT_SESSION_PRICE, CURRENT_SESSION_RETURN, MARKET_BREADTH, CURRENT_SESSION_VOLUME,
    RELATIVE_VOLUME, TECHNICAL_CLOSE_HISTORY, TECHNICAL_VOLUME_HISTORY, OHLC_GEOMETRY,
    PRICE_DERIVED_BASIS_FITNESS,
    VALUATION_PRICE, MARKET_CAP, P_E, P_B, P_S, EV_EBITDA, FUNDAMENTAL_RATIO,
    FINANCIAL_REVENUE_GROWTH, FINANCIAL_EARNINGS_GROWTH, FINANCIAL_MARGIN,
    FINANCIAL_ROE_ROA, FINANCIAL_LEVERAGE_LIQUIDITY, FINANCIAL_CASH_FLOW_QUALITY,
    FINANCIAL_FREE_CASH_FLOW_PROXY, ENTERPRISE_VALUE, EV_SALES,
    FUNDAMENTAL_PEER_RELATIVE, FUNDAMENTAL_OWN_HISTORY, FINANCIAL_POINT_IN_TIME_BACKTEST,
    TACTICAL_STRUCTURE, MOMENTUM, PARTICIPATION, EXECUTION_LIQUIDITY,
    CURRENT_SESSION_EXECUTION_CAPACITY_RESEARCH, CURRENT_SESSION_RISK_SIZE_RESEARCH,
    LIVE_POSITION_SIZING, PORTFOLIO_CAPITAL_ALLOCATION, HISTORICAL_PIT_SIZE_REPLAY,
    PIT_BACKTEST, EXECUTION_REPLAY,
)

#: Standing, market-wide blockers this module reflects but never re-derives -- see
#: docs/ROADMAP_STATE.json's own ``blocked_capabilities``. A family listed here is BLOCKED for
#: every ticker/session until an explicit owner-approved reopening changes that upstream record;
#: this module does not itself decide when that happens.
_STANDING_BLOCKED_FAMILIES: dict[str, str] = {
    family: "Stronger live/historical authority remains blocked; current-session research envelopes do not widen it."
    for family in (LIVE_POSITION_SIZING, PORTFOLIO_CAPITAL_ALLOCATION, HISTORICAL_PIT_SIZE_REPLAY,
                   PIT_BACKTEST, EXECUTION_REPLAY)
}


class FeatureInputFitnessError(ValueError):
    """An unknown family was requested, or a registry invariant was violated."""


def _entry(
    *, description: str, required_dimensions: tuple[str, ...], fitness_tiers: tuple[str, ...],
    authoritative_module: str, authoritative_functions: tuple[str, ...],
    known_blockers: tuple[str, ...] = (), notes: str = "",
) -> dict[str, Any]:
    return {
        "description": description,
        "required_dimensions": required_dimensions,
        "fitness_tiers": fitness_tiers,
        "authoritative_module": authoritative_module,
        "authoritative_functions": authoritative_functions,
        "known_blockers": known_blockers,
        "notes": notes,
        "standing_block_reason": _STANDING_BLOCKED_FAMILIES.get(authoritative_module, None),
    }


#: The full catalog. Each entry names the ONE existing module/function this repository already
#: uses to answer that family's fitness question -- adding a family here never means adding new
#: enforcement logic; it means pointing at where enforcement already lives.
FAMILY_REGISTRY: dict[str, dict[str, Any]] = {
    CURRENT_SESSION_PRICE: _entry(
        description="Whether a ticker's resolved close/price for the target session is usable at all for Current Research.",
        required_dimensions=("source", "provider_family", "session", "exact_session_identity", "price_representation", "cross_source_conflict"),
        fitness_tiers=("RESOLVED_CORROBORATED", "RESOLVED_CORROBORATED_NON_DNSE_CURRENT_RESEARCH", "RESOLVED_SINGLE_SOURCE_RESEARCH", "SOURCE_CONFLICT", "SESSION_MISSING_ALL_SOURCES"),
        authoritative_module="multi_source_market_evidence_contract",
        authoritative_functions=("resolve_ticker", "resolve_ticker_degraded_dnse"),
        notes="SOURCE_CONFLICT and SESSION_MISSING_ALL_SOURCES both leave resolved_source=None -- neither is usable for any dependent feature.",
    ),
    CURRENT_SESSION_RETURN: _entry(
        description="A same-session price change (today vs. prior close), which additionally requires the prior session's own resolution to be compatible with today's.",
        required_dimensions=("source", "session", "exact_session_identity", "prior_session_identity", "price_representation", "adjustment_basis_agreement"),
        fitness_tiers=FITNESS_TIERS,
        authoritative_module="multi_source_market_evidence_contract",
        authoritative_functions=("resolve_ticker",),
        notes=(
            "No dedicated engine computes a standalone 'current session return' feature in this "
            "repository today; a caller must independently resolve CURRENT_SESSION_PRICE at both "
            "the target and prior session via the same authority and must not assume comparability "
            "across a source change between the two sessions. Documented here as a placeholder "
            "family so a future consumer does not invent an ad hoc comparison."
        ),
    ),
    MARKET_BREADTH: _entry(
        description="Market-wide up/down/unchanged counts and current-equity-universe denominators.",
        required_dimensions=("session", "membership_status", "instrument_class", "exchange"),
        fitness_tiers=FITNESS_TIERS,
        authoritative_module="daily_recovery_eligibility_projection",
        authoritative_functions=("current_market_universe_breadth_foundation (consumer)",),
        notes="Inherently market-wide, not per-ticker; no per-ticker evaluate_* wrapper is provided here.",
    ),
    CURRENT_SESSION_VOLUME: _entry(
        description="Whether a ticker's target-session volume observation is a genuine, correctly-attributed provider-native value.",
        required_dimensions=("provider", "field_identity", "field_representation", "session"),
        fitness_tiers=("READY", "UNAVAILABLE", "PARTIAL", "BLOCKED"),
        authoritative_module='stocklookup_core.tactical.market_wide_relative_volume_research',
        authoritative_functions=("resolve_records_with_recovery", "build_artifact"),
        notes="Every row (current AND historical) is independently re-verified provider=='DNSE' before being trusted -- a defense-in-depth check, not just a caller contract.",
    ),
    RELATIVE_VOLUME: _entry(
        description="Whether a ticker has both a usable current-session volume AND a compatible 20-session same-provider baseline for a dimensionless acceleration/percentile comparison.",
        required_dimensions=("provider", "field_identity", "field_representation", "session", "historical_series_identity", "target_close_compatibility"),
        fitness_tiers=("READY", "PARTIAL", "UNAVAILABLE", "BLOCKED"),
        authoritative_module='stocklookup_core.tactical.market_wide_relative_volume_research',
        authoritative_functions=("resolve_records_with_recovery", "build_artifact"),
        known_blockers=("UNAVAILABLE_INSUFFICIENT_HISTORY", "UNAVAILABLE_ZERO_BASELINE", "CURRENT_VOLUME_UNAVAILABLE", "PROVIDER_MISMATCH", "REPRESENTATION_MISMATCH"),
        notes=(
            "A CURRENT_SESSION_PRICE=RESOLVED_SINGLE_SOURCE_RESEARCH verdict from a non-DNSE source "
            "(e.g. a KBS-only degraded day) does NOT imply RELATIVE_VOLUME fitness -- this is the "
            "exact confusion Section 9 of the owner directive warns against. The two families are "
            "governed by different authorities and must never be inferred from one another."
        ),
    ),
    TECHNICAL_CLOSE_HISTORY: _entry(
        description="Whether a provider-native retained close series is safe for close-only technical/tactical use.",
        required_dimensions=("session", "historical_series_identity", "current_session_observation_identity", "target_close_compatibility", "provider", "price_representation"),
        fitness_tiers=("READY", "RETAINED_TECHNICAL_HISTORY_RECOVERY", "RECOVERY_REJECTED_TARGET_SESSION_CLOSE_MISMATCH", "RECOVERY_REJECTED_SESSION_BAR_CONFLICT", "P3F9B_EXACT_SESSION_RECORD", "SESSION_BAR_CONFLICT_REFUSED", "BLOCKED"),
        authoritative_module="historical_series_failover",
        authoritative_functions=("select_feature_safe_series", "build_provider_series"),
        notes="One provider series is selected only after strict target-session-close compatibility with the resolved snapshot. DNSE remains primary; KBS/VCI can be Current-Research close-history fallbacks, never blended fragments or PIT facts.",
    ),
    TECHNICAL_VOLUME_HISTORY: _entry(
        description="Whether a ticker's retained volume series across the technical lookback window has qualified provider-family semantics.",
        required_dimensions=("provider", "session", "historical_series_identity", "field_identity"),
        fitness_tiers=("READY", "UNAVAILABLE", "BLOCKED"),
        authoritative_module="historical_series_failover",
        authoritative_functions=("build_provider_series",),
        notes="DNSE-native recovery volume can remain ready. KBS/VCI history may be close-feature-safe but is deliberately BLOCKED here because cross-family volume semantics are not established.",
    ),
    OHLC_GEOMETRY: _entry(
        description="Whether high/low/open are usable for wick-based, true-range, or gap-geometry features.",
        required_dimensions=("price_basis", "provider", "historical_series_identity"),
        fitness_tiers=("BLOCKED",),
        authoritative_module='technical_structure_context',
        authoritative_functions=("HIGH_LOW_BLOCKED_FEATURES",),
        known_blockers=("HIGH_LOW_BASIS_NOT_COMPATIBLE",),
        notes="Standing BLOCKED: the retained high/low basis is ADJUSTED_RETROSPECTIVE_RAW_AS_TRADED_NOT_PROMOTED with no wick-geometry compatibility proof (TACTICAL_MARKET_STRUCTURE_AND_BREAKOUT_V3, unchanged since). FVG/Order Block/liquidity-sweep remain DEFERRED_INPUT_BASIS_NOT_QUALIFIED for this reason.",
    ),
    PRICE_DERIVED_BASIS_FITNESS: _entry(
        description="Shadow-only compatibility query for MA20/50/200, RSI, momentum/return, local price action, PIT/backtest, and execution/raw replay before a consumer combines current and historical price contexts.",
        required_dimensions=("provider_or_source_identity", "session_or_date_range", "observed_basis", "basis_provenance", "adjustment_knowledge_cutoff", "qualified_factor_chain_identity"),
        fitness_tiers=("BASIS_COMPATIBLE", "BASIS_COMPATIBLE_RESEARCH_ONLY", "BASIS_UNVERIFIED", "BASIS_INCOMPATIBLE", "POINT_IN_TIME_SEMANTICS_UNQUALIFIED"),
        authoritative_module="price_basis_feature_fitness",
        authoritative_functions=("evaluate_feature_fitness",),
        known_blockers=("RAW_AS_TRADED_NOT_PROMOTED", "RECORD_DATE_DOES_NOT_ESTABLISH_EX_DATE"),
        notes="Query/report boundary only. It does not modify Current Research classifications or grant RAW_AS_TRADED, PIT, execution, liquidity, or sizing authority; numeric divergence is explicitly diagnostic-only.",
    ),
    VALUATION_PRICE: _entry(
        description="Whether the current-session price is currency/scale-known enough to enter any valuation ratio.",
        required_dimensions=("currency", "scale", "price_representation_contract_id", "basis_status"),
        fitness_tiers=(monetary_basis_contract.QUALIFIED, monetary_basis_contract.RESEARCH_CONTRACT_QUALIFIED, monetary_basis_contract.UNKNOWN),
        authoritative_module="monetary_basis_contract",
        authoritative_functions=("build_basis", "compatible", "known"),
    ),
    MARKET_CAP: _entry(
        description="Market capitalization fitness for use as a valuation denominator.",
        required_dimensions=("currency", "scale", "share_basis", "freshness"),
        fitness_tiers=("ready", "blocked"),
        authoritative_module="market_wide_calculation_readiness",
        authoritative_functions=("evaluate_ticker",),
        notes="provider_reported status only -- price basis is not independently verified market-wide; never silently promoted to qualified.",
    ),
    P_E: _entry(
        description="Price/Earnings ratio fitness -- requires MARKET_CAP and TTM/period earnings on a compatible monetary basis and non-meaningless (positive) denominator.",
        required_dimensions=("currency", "scale", "period", "share_basis", "monetary_basis_status"),
        fitness_tiers=("ready", "research_usable", "blocked"),
        authoritative_module="stocklookup_core.valuation.current_research_valuation_context",
        authoritative_functions=("evaluate_ticker_valuation",),
        known_blockers=("PE_NOT_MEANINGFUL", "TTM_MARKET_CAP_MONETARY_BASIS_INCOMPATIBLE"),
    ),
    P_B: _entry(
        description="Price/Book ratio fitness -- requires MARKET_CAP and a compatible book-equity figure.",
        required_dimensions=("currency", "scale", "period", "share_basis"),
        fitness_tiers=("ready", "research_usable", "blocked"),
        authoritative_module="stocklookup_core.valuation.current_research_valuation_context",
        authoritative_functions=("evaluate_ticker_valuation",),
    ),
    P_S: _entry(
        description="Price/Sales ratio fitness -- requires MARKET_CAP and compatible TTM/period revenue.",
        required_dimensions=("currency", "scale", "period", "share_basis", "monetary_basis_status"),
        fitness_tiers=("ready", "research_usable", "blocked"),
        authoritative_module="stocklookup_core.valuation.current_research_valuation_context",
        authoritative_functions=("evaluate_ticker_valuation",),
        known_blockers=("TTM_MARKET_CAP_MONETARY_BASIS_INCOMPATIBLE",),
    ),
    EV_EBITDA: _entry(
        description="Enterprise Value / EBITDA fitness -- corporate-only, requires MARKET_CAP, debt, cash, and a positive EBITDA denominator.",
        required_dimensions=("currency", "scale", "period", "entity_class_applicability"),
        fitness_tiers=("ready", "blocked", "not_applicable"),
        authoritative_module="market_wide_calculation_readiness",
        authoritative_functions=("evaluate_ev_ebitda",),
        known_blockers=("negative_or_zero_ebitda_denominator", "EXACT_EBITDA_COMPARABILITY_NOT_RETAINED"),
        notes="financial_entity_applicability.CORPORATE_ONLY_METRICS=('ebitda','ev_ebitda') makes bank/securities/insurance/finance_company issuers NOT_APPLICABLE, never blocked-by-evidence.",
    ),
    FUNDAMENTAL_RATIO: _entry(
        description="Generic financial-statement ratio fitness (margins, ROE/ROA, leverage, liquidity) -- entity-class-gated and same-provider/same-period-gated.",
        required_dimensions=("provider", "period", "entity_class_applicability", "same_provider_pair"),
        fitness_tiers=("READY", "RESEARCH_PROXY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context", "build_artifact"),
    ),
    FINANCIAL_REVENUE_GROWTH: _entry(
        description="Revenue growth fitness for standalone-quarter QoQ/same-quarter YoY, YTD, or TTM only when Financial V2 emits the declared growth basis.",
        required_dimensions=("provider", "period", "period_semantics", "statement_scope", "same_provider_series"),
        fitness_tiers=("READY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
        known_blockers=("UNKNOWN_DURATION", "CROSS_PROVIDER_UNRESOLVED_SCALE"),
    ),
    FINANCIAL_EARNINGS_GROWTH: _entry(
        description="Net-income/profit growth fitness with the same safe standalone-quarter, YTD, or TTM semantics gate as Financial V2.",
        required_dimensions=("provider", "period", "period_semantics", "statement_scope", "same_provider_series"),
        fitness_tiers=("READY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
        known_blockers=("UNKNOWN_DURATION", "SIGN_CROSSING_REQUIRES_DECLARED_STATE"),
    ),
    FINANCIAL_MARGIN: _entry(
        description="Gross, operating/PBT, and net-margin fitness; a margin direction is usable only with Financial V2's declared compatible numerator/denominator pair.",
        required_dimensions=("provider", "period", "period_semantics", "statement_scope", "numerator_denominator_pair"),
        fitness_tiers=("READY", "RESEARCH_PROXY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
    ),
    FINANCIAL_ROE_ROA: _entry(
        description="ROE/ROA fitness distinguishes same-provider average-balance exact features from explicit EOP and mixed-provider research proxies.",
        required_dimensions=("provider", "period", "period_semantics", "same_provider_consecutive_balances", "entity_class_applicability"),
        fitness_tiers=("READY", "RESEARCH_PROXY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
        known_blockers=("MISSING_SAME_PROVIDER_CONSECUTIVE_PERIOD_BOUNDARY_BALANCES",),
    ),
    FINANCIAL_LEVERAGE_LIQUIDITY: _entry(
        description="Explicit debt/equity, debt/assets, working-capital, and current-ratio fitness; total liabilities are never substituted for debt.",
        required_dimensions=("provider", "period", "point_in_time_balance_semantics", "explicit_debt_identity", "entity_class_applicability"),
        fitness_tiers=("READY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
        known_blockers=("TOTAL_LIABILITIES_NOT_DEBT",),
    ),
    FINANCIAL_CASH_FLOW_QUALITY: _entry(
        description="Operating-cash-flow direction and CFO-to-earnings fitness, preserving native cash-flow period semantics and sign.",
        required_dimensions=("provider", "period", "period_semantics", "statement_scope", "cash_flow_sign"),
        fitness_tiers=("READY", "RESEARCH_PROXY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
        known_blockers=("UNKNOWN_DURATION",),
    ),
    FINANCIAL_FREE_CASH_FLOW_PROXY: _entry(
        description="Provider-native signed OCF plus CapEx research proxy fitness; it is never promoted to authoritative free cash flow.",
        required_dimensions=("provider", "period", "period_semantics", "native_capex_sign", "entity_class_applicability"),
        fitness_tiers=("READY", "BLOCKED_BY_EVIDENCE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
        known_blockers=("PROXY_NOT_AUTHORITATIVE_FREE_CASH_FLOW",),
    ),
    ENTERPRISE_VALUE: _entry(
        description="Enterprise-value fitness, preserving the calculation-readiness engine's price/share/freshness and debt/cash gates.",
        required_dimensions=("currency", "scale", "price_representation", "share_basis", "freshness", "explicit_debt_identity"),
        fitness_tiers=("ready", "blocked", "not_applicable"),
        authoritative_module="market_wide_calculation_readiness",
        authoritative_functions=("evaluate_ticker",),
    ),
    EV_SALES: _entry(
        description="EV/Sales method fitness, preserving Current Research valuation's entity applicability, monetary basis, and period identity rather than inferring EV from another method.",
        required_dimensions=("currency", "scale", "period", "share_basis", "entity_class_applicability", "monetary_basis_status"),
        fitness_tiers=("RESEARCH_USABLE", "INPUT_BLOCKED", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.valuation.current_research_valuation_context",
        authoritative_functions=("evaluate_ticker_valuation",),
    ),
    FUNDAMENTAL_PEER_RELATIVE: _entry(
        description="Financial and valuation peer-relative fitness; only same method, provider/basis, scope, entity class, and period identity cohorts meet the existing compatibility gate.",
        required_dimensions=("feature_or_method_identity", "provider", "period", "scope", "entity_class", "share_basis", "cohort_size"),
        fitness_tiers=("READY_RESEARCH_ONLY", "NOT_COMPARABLE", "UNAVAILABLE"),
        authoritative_module="stocklookup_core.valuation.current_research_valuation_context",
        authoritative_functions=("attach_peer_relative", "attach_engine_fundamental_peers"),
        known_blockers=("PEER_COHORT_BELOW_MINIMUM", "METHOD_OR_BASIS_MISMATCH"),
    ),
    FUNDAMENTAL_OWN_HISTORY: _entry(
        description="Retrospective own-financial-history context for the Financial V2 ratios, explicitly Current Research only and never a point-in-time historical claim.",
        required_dimensions=("feature_identity", "same_source_key", "period", "minimum_history", "pit_authority"),
        fitness_tiers=("AVAILABLE", "UNAVAILABLE", "NOT_APPLICABLE"),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_ticker_context",),
        known_blockers=("CURRENT_RESEARCH_RETROSPECTIVE_ONLY_NOT_PIT_HISTORICAL_CLAIM",),
    ),
    FINANCIAL_POINT_IN_TIME_BACKTEST: _entry(
        description="Historical financial/valuation use requires source publication or observation time no later than the target session; the current retained Financial V2 engine does not grant this authority.",
        required_dimensions=("target_session", "published_at_or_observed_at", "fact_lineage", "share_basis_as_of_target", "period_semantics"),
        fitness_tiers=("BLOCKED",),
        authoritative_module="stocklookup_core.financial.financial_analysis_engine_v2",
        authoritative_functions=("build_artifact",),
        known_blockers=("PIT_AUTHORITY_NOT_GRANTED", "FACT_PUBLISHED_AFTER_TARGET_SESSION", "CURRENT_SHARE_USED_FOR_HISTORICAL_SESSION"),
        notes="This catalog entry documents the fail-closed boundary. It does not transform current-known evidence into an as-of historical fact set.",
    ),
    TACTICAL_STRUCTURE: _entry(
        description="Swing/BOS/CHoCH/breakout structure fitness -- close-only, requires the same target-session-close-compatible history as TECHNICAL_CLOSE_HISTORY.",
        required_dimensions=("historical_series_identity", "target_close_compatibility", "session"),
        fitness_tiers=("STRUCTURE_READY", "INSUFFICIENT_HISTORY"),
        authoritative_module='technical_structure_context',
        authoritative_functions=("resolve_target_session_observations", "build_artifact"),
    ),
    MOMENTUM: _entry(
        description="RSI/MA/MACD/divergence fitness -- close-only, requires the identical history authority as TACTICAL_STRUCTURE (shared function, not a diverging copy).",
        required_dimensions=("historical_series_identity", "target_close_compatibility", "session"),
        fitness_tiers=("ELIGIBLE", "NOT_ELIGIBLE"),
        authoritative_module='stocklookup_core.tactical.tactical_momentum_context',
        authoritative_functions=("build_artifact",),
    ),
    PARTICIPATION: _entry(
        description="Volume-based confirmation input for tactical_confirmation_context -- same authority and guard as RELATIVE_VOLUME.",
        required_dimensions=("provider", "field_identity", "session", "historical_series_identity", "target_close_compatibility"),
        fitness_tiers=("READY", "INSUFFICIENT_EVIDENCE"),
        authoritative_module='stocklookup_core.tactical.market_wide_relative_volume_research',
        authoritative_functions=("resolve_records_with_recovery", "build_artifact"),
        notes="tactical_confirmation_context.participation_state() only ever reads acceleration_status=='READY'; every other RELATIVE_VOLUME status becomes INSUFFICIENT_EVIDENCE for this family, never a fabricated neutral reading.",
    ),
    EXECUTION_LIQUIDITY: _entry(
        description="Legacy alias for use-specific current-session execution-capacity research fitness.",
        required_dimensions=("adv_window_completeness", "matched_traded_value_authority"),
        fitness_tiers=("ELIGIBLE_CURRENT_RESEARCH_ENVELOPE", "PARTIAL_CURRENT_RESEARCH", "BLOCKED"),
        authoritative_module='stocklookup_core.portfolio.execution_capacity_research',
        authoritative_functions=("build_envelope", "use_specific_authority"),
        notes="Current-session research only. Live execution, allocation, PIT backtest and execution replay stay separately blocked.",
    ),
    CURRENT_SESSION_EXECUTION_CAPACITY_RESEARCH: _entry(
        description="Policy-bounded Level-1 current-session capacity research from exact official ADTV20.",
        required_dimensions=("adtv20_exact_window", "execution_capacity_policy", "knowledge_time"),
        fitness_tiers=("ELIGIBLE_CURRENT_RESEARCH_ENVELOPE", "PARTIAL_CURRENT_RESEARCH", "BLOCKED"),
        authoritative_module='stocklookup_core.portfolio.execution_capacity_research',
        authoritative_functions=("build_envelope",),
    ),
    CURRENT_SESSION_RISK_SIZE_RESEARCH: _entry(
        description="Private current-session research size envelope over existing risk, concentration and liquidity caps.",
        required_dimensions=("private_nav", "risk_policy", "explicit_invalidation", "execution_capacity_envelope"),
        fitness_tiers=("ELIGIBLE_CURRENT_RESEARCH_ENVELOPE", "PARTIAL_CURRENT_RESEARCH", "BLOCKED"),
        authoritative_module='stocklookup_core.portfolio.portfolio_aware_decision',
        authoritative_functions=("build_ticker_portfolio_aware_decision",),
    ),
    **{
        family: _entry(
            description=f"Fail-closed stronger authority: {family}.",
            required_dimensions=("point_in_time_authority", "execution_model", "explicit_owner_authority"),
            fitness_tiers=("BLOCKED",),
            authoritative_module='stocklookup_core.portfolio.execution_capacity_research',
            authoritative_functions=("use_specific_authority",),
            known_blockers=("PIT_OR_LIVE_EXECUTION_AUTHORITY_NOT_ESTABLISHED",),
        )
        for family in (LIVE_POSITION_SIZING, PORTFOLIO_CAPITAL_ALLOCATION, HISTORICAL_PIT_SIZE_REPLAY,
                       PIT_BACKTEST, EXECUTION_REPLAY)
    },
}


def describe(family: str) -> dict[str, Any]:
    """Return one family's registry entry. Fails closed on an unknown family name."""
    if family not in FAMILY_REGISTRY:
        raise FeatureInputFitnessError(f"UNKNOWN_USE_CASE_FAMILY:{family}")
    return dict(FAMILY_REGISTRY[family])


def evaluate_current_session_price(ticker: str, observations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Delegate to the real CURRENT_SESSION_PRICE authority. Never re-derives its policy."""
    return multi_source_market_evidence_contract.resolve_ticker(ticker, observations)


def evaluate_technical_close_history(
    *, pf_record: Mapping[str, Any] | None, recovery_override: Mapping[str, Any] | None, target_session: str,
) -> dict[str, Any]:
    """Delegate to the shared TECHNICAL_CLOSE_HISTORY / TACTICAL_STRUCTURE / MOMENTUM authority.

    Returns ``{"winning_record": ..., "source": ...}`` -- ``source`` is one of
    ``RETAINED_TECHNICAL_HISTORY_RECOVERY`` (fit for use), ``P3F9B_EXACT_SESSION_RECORD`` (fit for
    use, just not recovery-extended), or ``RECOVERY_REJECTED_TARGET_SESSION_CLOSE_MISMATCH`` (the
    recovery series was rejected; the plain snapshot record is returned instead, which may itself
    still be too shallow for a given feature's own minimum-history requirement),
    ``RECOVERY_REJECTED_SESSION_BAR_CONFLICT`` (same, because the recovery series carried
    conflicting duplicate bars) or ``SESSION_BAR_CONFLICT_REFUSED`` (the snapshot record carries
    conflicting duplicate bars; not fit for use -- see ``session_bar_integrity``)."""
    winning_record, source = technical_structure_context.resolve_target_session_observations(
        pf_record=pf_record, recovery_override=recovery_override, target_session=target_session,
    )
    return {"winning_record": winning_record, "source": source}


def evaluate_price_derived_basis_fitness(
    *, feature: str, current_context: Mapping[str, Any], history_context: Mapping[str, Any] | None = None,
    decision_as_of: str | None = None, observed_price_divergence_pct: float | None = None,
) -> dict[str, Any]:
    """Delegate price-basis fitness to the dedicated shadow contract.

    This is intentionally a query path only: callers receive explicit semantic fitness and
    reason codes, while the established technical/current-research producers retain their own
    classifications and output identities unchanged.
    """
    return price_basis_feature_fitness.evaluate_feature_fitness(
        feature=feature,
        current_context=current_context,
        history_context=history_context,
        decision_as_of=decision_as_of,
        observed_price_divergence_pct=observed_price_divergence_pct,
    )


def evaluate_historical_provider_series(series: Mapping[str, Any], feature_family: str) -> dict[str, Any]:
    """Read a retained provider-series verdict without re-deriving or widening it."""
    from stocklookup_core.acquisition import historical_series_failover

    identity = historical_series_failover.content_identity(series)
    if series.get("series_sha256") != identity["series_sha256"]:
        raise FeatureInputFitnessError("HISTORICAL_PROVIDER_SERIES_IDENTITY_MISMATCH")
    verdict = (series.get("fitness") or {}).get(feature_family)
    if verdict is None:
        raise FeatureInputFitnessError(f"HISTORICAL_FEATURE_FAMILY_UNKNOWN:{feature_family}")
    return {"provider": series.get("provider"), "feature_family": feature_family, "fitness": verdict}


def evaluate_valuation_monetary_basis(
    basis_a: Mapping[str, Any] | None, basis_b: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Delegate to the real VALUATION_PRICE/MARKET_CAP/P_E/P_B/P_S/EV_EBITDA monetary-compatibility
    authority. Returns ``{"compatible": bool, "reason": str | None}``."""
    compatible, reason = monetary_basis_contract.compatible(basis_a, basis_b)
    return {"compatible": compatible, "reason": reason}


def evaluate_entity_class_applicability(archetype: Mapping[str, Any], metric: str) -> dict[str, Any]:
    """Delegate to the real entity-class applicability authority for a corporate-only metric
    (e.g. EV_EBITDA). Never widens NOT_APPLICABLE to APPLICABLE by inference."""
    return financial_entity_applicability.metric_applicability(archetype, metric)


def is_standing_blocked(family: str) -> tuple[bool, str | None]:
    """True, reason for a family this repository blocks market-wide today regardless of
    per-ticker evidence (see :data:`_STANDING_BLOCKED_FAMILIES`)."""
    if family not in FAMILY_REGISTRY:
        raise FeatureInputFitnessError(f"UNKNOWN_USE_CASE_FAMILY:{family}")
    reason = _STANDING_BLOCKED_FAMILIES.get(family)
    return reason is not None, reason


def snapshot() -> dict[str, Any]:
    """The full registry, for the operations-review feature_input_fitness_matrix.json artifact."""
    return {
        "contract_version": CONTRACT_VERSION,
        "use_case_families": list(USE_CASE_FAMILIES),
        "registry": {family: FAMILY_REGISTRY[family] for family in USE_CASE_FAMILIES},
        "standing_blocked_families": dict(_STANDING_BLOCKED_FAMILIES),
        "authority_effect": "NONE",
    }
