"""Canonical daily Financial V2 materialization.

Builds the current, best-legitimately-known Financial V2 research context for a decision
session from the pinned ``financial_v2_current_input_authority`` evidence chain, and projects
it over the Daily Product's OWN ticker denominator -- never the engine's own, narrower
cohort. Missing a Financial V2 record for a Daily Product ticker never removes that ticker;
it gets an explicit ABSENT compact record (``financial_analysis_product_projection``'s own
zero-silent-drop contract).

Financial evidence is PERIODIC. "Daily materialization" here means "the latest financial
evidence legitimately known/retained as of this decision session" -- it never fabricates a
same-session financial fact. The same evidence is expected to, and should, repeat with an
IDENTICAL ``financial_v2_engine_identity`` across many consecutive trading sessions between
real financial reports; only ``decision_session`` changes daily by construction.

This module recomputes nothing that Financial V2 already owns: it is orchestration glue over
``market_wide_financial_analysis_v2_scaleout.build_scaleout`` (the engine),
``financial_analysis_product_projection.build_product_projection`` (the compact product),
and ``current_research_valuation_context`` (peer context and valuation evaluation) -- the
same three already-governed builders ``tools/run_core_fundamental_valuation_peer_context_
replay.py`` and ``tools/run_integrated_investment_decision_replay.py`` already prove correct
end to end.
"""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import stocklookup_core.valuation.current_research_valuation_context as valuation_context
import stocklookup_core.evidence.entity_classification_contract as entity_classification
from stocklookup_core.evidence import exchange_industry_classification as industry_classification
import stocklookup_core.financial.financial_analysis_product_projection as product_projection
import stocklookup_core.financial.financial_v2_current_input_authority as input_authority
import stocklookup_core.financial.market_wide_financial_analysis_v2_scaleout as scaleout

CONTRACT_VERSION = "canonical_daily_financial_v2_materialization/v1"
MILESTONE = "CANONICAL_DAILY_FINANCIAL_V2_AND_CURRENT_RESEARCH_ENRICHMENT_V1"
_ADMITTED_ENTITY_TYPES = frozenset({"corporate", "bank", "securities", "insurance", "finance_company"})


class CanonicalFinancialV2MaterializationError(ValueError):
    pass


def _document_parse_cache_root() -> Path | None:
    """Parse cache under the existing mutable runtime role, never a sealed session."""
    import os
    from stocklookup_core.evidence.runtime_paths import RUNTIME_ROOT_ENV, workspace_profile
    from stocklookup_core.evidence.document_parse_cache import CACHE_DIRECTORY

    profile = workspace_profile()
    if profile:
        runtime = Path(profile["paths"]["runtime"])
    else:
        configured = os.environ.get(RUNTIME_ROOT_ENV, "").strip()
        if not configured:
            return None
        runtime = Path(configured).expanduser().resolve()
    return runtime / "evidence-cache" / CACHE_DIRECTORY


def _load_dual_reader_ttm_research_overlay(*, repo_root: Path, decision_session: str | None,
        product_tickers: Sequence[str], official_financial_facts: Sequence[Mapping[str, Any]] | None,
        evidence_root: Path | None = None, config: Mapping[str, Any] | None = None,
        document_parse_cache_enabled: bool = True,
        document_parse_cache_root: Path | None = None,
        document_parse_cache_metrics: dict[str, int] | None = None) -> dict[str, Any]:
    """Composition-root-only retained replay. Explicit evidence_root is for offline replay."""
    import os
    from stocklookup_core.evidence import dual_reader_transcription as dual
    state = {"state": "OFF", "features_by_ticker": {}, "caveats_by_ticker": {}, "integrity_blocked": False}
    try:
        config = config if config is not None else dual.load_dual_reader_ttm_research_config(repo_root)
    except dual.DualReaderTtmConfigCorruptError as exc:
        state.update(state="CORRUPT_BLOCKED", reason=str(exc), integrity_blocked=True)
        return state
    if config["enabled"] is False:
        return state
    tickers = set(product_tickers)
    entries = [e for e in config["evidence_subdirs"] if e["enabled"] and e["ticker"] in tickers]
    state.update(state="ON", config=config, tickers=sorted({e["ticker"] for e in entries}))
    try:
        if not decision_session:
            raise dual.DualReaderTtmIntegrityError("DECISION_SESSION_REQUIRED")
        cutoff = f"{decision_session}T15:00:00+07:00"
        stamp = dual.research_timestamp(cutoff)
        state["cutoff"] = cutoff
        if dual.research_timestamp(config["approved_at"]) > stamp:
            state.update(state="PRE_APPROVAL_CUTOFF", reason="APPROVAL_AFTER_KNOWLEDGE_CUTOFF", integrity_blocked=True)
            return state
        after = [e["subdir"] for e in entries if dual.research_timestamp(e["approved_at"]) > stamp]
        if after:
            state.update(excluded_subdirs=after, excluded_tickers=sorted({e["ticker"] for e in entries if e["subdir"] in after}))
            entries = [e for e in entries if e["subdir"] not in after]
        # Runtime root and retained role are distinct. Neither may resolve via a legacy fallback.
        if evidence_root is None:
            if not os.environ.get("STOCK_LOOKUP_RUNTIME_ROOT", "").strip():
                raise dual.DualReaderTtmIntegrityError("RUNTIME_ROOT_UNSET")
            from stocklookup_core.evidence.runtime_paths import workspace_profile
            if workspace_profile() is None:
                raise dual.DualReaderTtmIntegrityError("RETAINED_WORKSPACE_PROFILE_UNSET")
            from stocklookup_core.evidence.official_document_qualification import official_landing_root
            evidence_root = official_landing_root()
        if not Path(evidence_root).is_dir():
            raise dual.DualReaderTtmIntegrityError("LANDING_ROOT_MISSING")
        from stocklookup_core.evidence.official_document_qualification import (
            admit_retained_financial_fact,
            load_retained_document_parse_pages,
            load_retained_native_verification_projections,
            retained_document_parse_page_context,
        )
        from stocklookup_core.financial import official_financial_ocr_table_evidence  # noqa: F401 - composition-root native builder
        from stocklookup_core.financial.financial_analysis_engine_v2 import official_h1_ttm_features
        retained = dual.load_admitted_rows(evidence_root, entries)
        cached_pages: dict[str, dict[int, str]] = {}
        native_projections: dict[str, dict[str, Any]] = {}
        if document_parse_cache_enabled:
            try:
                if document_parse_cache_root is None:
                    document_parse_cache_root = _document_parse_cache_root()
                config_digest = hashlib.sha256(_canonical(config).encode("utf-8")).hexdigest()
                cached_pages = load_retained_document_parse_pages(
                    retained, evidence_root=evidence_root, cache_root=document_parse_cache_root,
                    relevant_config_digest=config_digest,
                    cache_metrics=document_parse_cache_metrics)
                native_projections = load_retained_native_verification_projections(
                    retained, evidence_root=evidence_root, cache_root=document_parse_cache_root,
                    relevant_config_digest=config_digest,
                    cache_metrics=document_parse_cache_metrics)
            except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
                # A cache failure is never an admission result; replay through the original parser.
                cached_pages = {}
                native_projections = {}
        with retained_document_parse_page_context(cached_pages, native_projections):
            for row in retained:
                result = admit_retained_financial_fact(
                    row, evidence_root=evidence_root, cutoff=cutoff,
                    document_pages=cached_pages.get(str(row.get("document_sha256"))))
                if result["state"] != "ADMITTED":
                    raise dual.DualReaderTtmIntegrityError("OPERAND_REJECTED:" + ",".join(result["reason_codes"]))
            # No partially verified result survives an integrity failure anywhere in this branch.
            features, caveats, admitted = {}, {}, {}
            for ticker in state["tickers"]:
                ticker_rows = [r for r in retained if r["ticker"] == ticker]
                admitted[ticker] = ticker_rows
                features[ticker] = official_h1_ttm_features(rows=ticker_rows, ticker=ticker,
                    cutoff=cutoff, evidence_root=evidence_root, current_year=int(decision_session[:4]))
                for feature in features[ticker].values():
                    provenance = [{"reporting_period": p["reporting_period"],
                        "document_sha256": p["source_sha256"],
                        "proof_sha256": next(r["dual_reader_transcription"]["proof_sha256"] for r in ticker_rows
                            if r["document_sha256"] == p["source_sha256"]),
                        "knowledge_available_at": p["knowledge_available_at"]}
                        for p in feature.get("provider_source_provenance") or []]
                    bound = dual.bind_sha_caveats(ticker=ticker, operands=provenance, config=config, cutoff=cutoff)
                    expected = [c for c in config["research_caveats"] if c["ticker"] == ticker
                        and c["document_sha256"] is not None and any(
                            (p["reporting_period"], p["document_sha256"]) == (c["reporting_period"], c["document_sha256"])
                            for p in provenance)]
                    if len(bound) != len(expected):
                        raise dual.DualReaderTtmIntegrityError("CAVEAT_AFTER_KNOWLEDGE_CUTOFF")
                    feature.update(evidence_tier=dual.EVIDENCE_TIER, ttm_operand_provenance=provenance,
                        research_caveats=bound, compatibility_class=dual.RESEARCH_ONLY_COMPATIBILITY_CLASS)
                caveats[ticker] = dual.bind_sha_caveats(ticker=ticker, operands=ticker_rows,
                                                        config=config, cutoff=cutoff)
            state.update(features_by_ticker=features, caveats_by_ticker=caveats,
                         admitted_rows_by_ticker=admitted)
            return state
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        state.update(state="INTEGRITY_BLOCKED", reason="DUAL_READER_TTM_RESEARCH_INTEGRITY_BLOCKED:" + str(exc),
                     integrity_blocked=True, features_by_ticker={}, caveats_by_ticker={})
        return state


def _official_equity_overlay(root: Path) -> list[dict[str, Any]]:
    from stocklookup_core.financial.financial_evidence_currency_refresh import (
        OfficialOverlayArtifactError,
        load_public_official_fact_rows,
    )
    try:
        rows = load_public_official_fact_rows(root)
    except OfficialOverlayArtifactError as exc:
        raise CanonicalFinancialV2MaterializationError(
            f"OFFICIAL_OVERLAY_MALFORMED:{exc}"
        ) from exc
    return [row for row in rows
            if row.get("qualification_state") == "QUALIFIED"
            and row.get("canonical_metric") in {"shareholders_equity", "total_equity"}]


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _identity(payload: Mapping[str, Any]) -> dict[str, str]:
    excluded = {"artifact_sha256", "artifact_identity", "requested_at"}
    hasher = hashlib.sha256()
    encoder = json.JSONEncoder(ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    for chunk in encoder.iterencode({k: v for k, v in payload.items() if k not in excluded}):
        hasher.update(chunk.encode("utf-8"))
    digest = hasher.hexdigest()
    return {"artifact_sha256": digest, "artifact_identity": f"{CONTRACT_VERSION}:{digest}"}


def load_semantic_rows(authority: input_authority.FinancialV2InputAuthority) -> tuple[list[dict], dict]:
    artifact = json.loads(authority.semantics_artifact_path.read_text(encoding="utf-8"))
    input_authority.verify_identity(
        label="semantics", observed=artifact.get("artifact_identity"),
        expected=authority.expected_semantics_identity,
    )
    from stocklookup_core.evidence.record_artifact_loading import shared_string_decoder
    decoder = shared_string_decoder()
    with gzip.open(authority.semantics_facts_path, "rt", encoding="utf-8") as handle:
        rows = [decoder.decode(line) for line in handle if line.strip()]
    del decoder
    # KBS_QUARTERLY_INCOME_PERIOD_ALIGNMENT_CORRECTIVE_V1: retained facts stay unchanged;
    # consumers never treat a misaligned KBS payload's flow labels as standalone quarters.
    rows, _summary = scaleout.qualified_flow.gate_kbs_period_alignment(rows)
    return rows, artifact


def load_classification_diagnostics(authority: input_authority.FinancialV2InputAuthority) -> dict:
    diagnostics = json.loads(authority.classification_diagnostics_path.read_text(encoding="utf-8"))
    input_authority.verify_identity(
        label="classification_diagnostics", observed=diagnostics.get("diagnostics_identity"),
        expected=authority.expected_classification_diagnostics_identity,
    )
    return diagnostics


def load_industry_by_ticker(authority: input_authority.FinancialV2InputAuthority) -> dict[str, str]:
    """ticker -> retained ICB level-2 sector label. Optional: an absent/malformed snapshot
    degrades peer cohorts to the entity-class fallback, never blocks materialization."""
    if not authority.industry_snapshot_path.is_file():
        return {}
    snapshot = industry_classification.load_snapshot(authority.industry_snapshot_path)
    index = industry_classification.industry_index(snapshot)
    return {
        ticker: record["icb_level_2_label"] for ticker, record in index.items()
        if isinstance(record.get("icb_level_2_label"), str) and record["icb_level_2_label"].strip()
    }


def build_engine_artifact(
    *, root: Path, requested_at: str, authority: input_authority.FinancialV2InputAuthority | None = None,
    semantic_rows_out: list[dict] | None = None,
) -> dict[str, Any]:
    """Build the raw ``financial_analysis_context/v2`` engine artifact from the pinned
    Financial V2 input authority.

    Internal input only -- never expose this raw artifact to the normal Daily/AI product;
    use ``build_compact_product`` for that. Content identity is independent of
    ``requested_at`` and of ``root``'s specific checkout path, so the SAME underlying
    retained evidence reproduces a byte-identical ``artifact_identity`` across sessions.
    """
    authority = authority or input_authority.resolve(root)
    rows, semantics_artifact = load_semantic_rows(authority)
    if semantic_rows_out is not None:
        semantic_rows_out.extend(rows)
    classification = load_classification_diagnostics(authority)
    records, feature_store_artifact = scaleout.load_feature_store(
        authority.feature_store_artifact_path, authority.feature_store_records_path,
    )
    input_authority.verify_identity(
        label="feature_store", observed=feature_store_artifact.get("artifact_identity"),
        expected=authority.expected_feature_store_identity,
    )
    records_with_types = {ticker: dict(record) for ticker, record in records.items()}
    for row in classification.get("rows") or []:
        ticker = str(row.get("ticker") or "").upper()
        outcome = str(row.get("outcome") or "")
        if ticker in records_with_types and outcome in _ADMITTED_ENTITY_TYPES:
            records_with_types[ticker]["entity_type"] = outcome
    # The frozen classification-scaleout diagnostics snapshot above predates any later
    # classification-tier fix. Layer the CURRENT tracked entity_classification_contract
    # authority over it -- a pure tracked-config read, no DB/network -- so a real later
    # classification correction is never silently masked by this dated snapshot.
    for ticker, entity_type in entity_classification.load_layered_entity_profiles().items():
        if ticker in records_with_types:
            records_with_types[ticker]["entity_type"] = entity_type
    qualified_flow_artifact = scaleout.build_qualified_flow_artifact(
        semantic_rows=rows, feature_records=records_with_types, requested_at=requested_at,
    )
    return scaleout.build_scaleout(
        semantic_rows=rows, feature_records=records_with_types, feature_store_artifact=feature_store_artifact,
        period_semantics_identity=semantics_artifact["artifact_identity"], requested_at=requested_at,
        classification_diagnostics_identity=classification.get("diagnostics_identity"),
        qualified_flow_artifact=qualified_flow_artifact,
        # The pinned semantics artifact's own retained time: every period label in it was known then.
        period_semantics_knowledge_time=semantics_artifact.get("requested_at"),
    )


def build_compact_product(
    *, engine_artifact: Mapping[str, Any], product_tickers: Sequence[str], requested_at: str,
) -> dict[str, Any]:
    """The ``financial_analysis_product_integration/v1`` compact product, projected over the
    Daily Product's OWN ticker denominator (not the engine's narrower cohort) -- every
    ``product_tickers`` entry gets an explicit AVAILABLE or ABSENT record; zero silent drops.
    """
    product = product_projection.build_product_projection(
        financial_context=engine_artifact, product_tickers=product_tickers, requested_at=requested_at,
    )
    from stocklookup_core.research import external_research_observations as external
    try:
        context = external.load_context(as_of=requested_at[:10])
        # Reported bank KPIs live alongside feature_fitness/values, never inside them.
        external.attach_private_context(product["records"], {**context,
            "forward_valuation": {**context["forward_valuation"], "records": [], "blocked": []}})
        product.update(product_projection._identity(product))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return product


def build_peer_context(
    *, engine_artifact: Mapping[str, Any], authority: input_authority.FinancialV2InputAuthority,
) -> dict[str, dict[str, Any]]:
    """Sector/industry (entity-class fallback) peer median/percentile context per ticker for
    the curated already-READY-capable headline ratios. Additive alongside, never merged into,
    the compact product's own contract -- this milestone reuses ``current_research_valuation_
    context.attach_engine_fundamental_peers`` unmodified rather than reimplementing it."""
    industry_by_ticker = load_industry_by_ticker(authority)
    return valuation_context.attach_engine_fundamental_peers(
        engine_artifact.get("records") or {}, industry_by_ticker=industry_by_ticker,
    )


def build_calculation_readiness_context(
    *, runtime_root: Path, decision_session: str, raw_valuation_artifact: Mapping[str, Any] | None,
    product_tickers: Sequence[str], requested_at: str,
) -> dict[str, Any]:
    """Project the existing readiness engine into the Current-Research valuation path.

    ``canonical_financial_bundle_section`` already owns the governed, read-only bridge
    from canonical facts to ``market_wide_calculation_readiness``.  This wrapper merely
    supplies the exact retained native close for the decision session and projects one
    explicit context record for every Daily ticker; it does not reproduce a formula or
    create a valuation lane.
    """
    from stocklookup_core.financial.canonical_financial_bundle_section import SECTION_KEY, attach

    raw_records = (raw_valuation_artifact or {}).get("records") or {}
    entries: dict[str, dict[str, Any]] = {}
    for ticker in product_tickers:
        price = (raw_records.get(ticker) or {}).get("price_input") or {}
        native_close = price.get("provider_native_value")
        entries[ticker] = {"close": native_close} if price.get("status") == "PRICE_READY" and native_close is not None else {}
    attach(entries, runtime_root, include=True, session_date=decision_session, price_basis_verified=False)

    records: dict[str, dict[str, Any]] = {}
    for ticker in product_tickers:
        section = entries[ticker].get(SECTION_KEY)
        if not isinstance(section, Mapping):
            records[ticker] = {
                "status": "UNAVAILABLE", "reason": "CANONICAL_FACTS_OR_EXACT_NATIVE_CLOSE_UNAVAILABLE",
                "calculation_readiness": [],
            }
            continue
        records[ticker] = {
            "status": "AVAILABLE",
            "latest_reporting_period": section.get("latest_reporting_period"),
            "calculation_readiness": list(section.get("calculation_readiness") or []),
            "still_blocked_by_price_basis": list(section.get("still_blocked_by_price_basis") or []),
            "limitations": list(section.get("limitations") or []),
            "readiness_policy_version": section.get("readiness_policy_version"),
            "fact_store_state_fingerprint": section.get("fact_store_state_fingerprint"),
        }
    payload: dict[str, Any] = {
        "contract_version": "canonical_daily_calculation_readiness_context/v1",
        "requested_at": requested_at,
        "decision_session": decision_session,
        "source_raw_valuation_identity": (raw_valuation_artifact or {}).get("artifact_identity"),
        "coverage": {
            "decision_denominator": len(product_tickers),
            "available": sum(record["status"] == "AVAILABLE" for record in records.values()),
            "unavailable": sum(record["status"] != "AVAILABLE" for record in records.values()),
            "zero_silent_ticker_drops": len(records) == len(product_tickers),
        },
        "records": records,
        "authority_boundary": {
            "calculation_engine_reused_without_formula_changes": True,
            "provider_reported_remains_current_research_only": True,
            "price_basis_verified": False,
            "no_authority_promotion": True,
        },
    }
    payload.update(_identity(payload))
    return payload


def _evaluated_valuation_counts(records: Mapping[str, Mapping[str, Any]], session: str) -> dict[str, Any]:
    by_method = {}
    for record in records.values():
        for name, method in record["methods"].items():
            tier = method.get("evidence_tier") or method.get("tier") or "UNSPECIFIED"
            by_tier = by_method.setdefault(name, {}).setdefault(method["status"], {})
            by_tier[tier] = by_tier.get(tier, 0) + 1
    return {"session": session, "denominator": len(records), "by_method": by_method}


def _frozen_owner_snapshot_pin(
    divergence_financial_materialization: Mapping[str, Any] | None,
) -> tuple[dict[str, Any], Mapping[str, Any]] | None:
    if not isinstance(divergence_financial_materialization, Mapping):
        return None
    frozen = divergence_financial_materialization.get("vietstock_owner_snapshot")
    if not isinstance(frozen, Mapping):
        return None
    required = (
        "rows_sha256",
        "facts_sha256",
        "extractor_version",
        "source_class",
        "knowledge_clock",
        "rights_grant_id",
        "relative_path",
    )
    if any(not frozen.get(key) for key in required):
        raise CanonicalFinancialV2MaterializationError("V_OWNER_SESSION_SNAPSHOT_DRIFT")
    pin = {key: frozen[key] for key in required}
    pin["enabled"] = True
    return pin, frozen


def build_evaluated_valuation_artifact(
    *, engine_artifact: Mapping[str, Any], raw_valuation_artifact: Mapping[str, Any] | None,
    product_tickers: Sequence[str], requested_at: str,
    calculation_readiness_context: Mapping[str, Any] | None = None,
    entity_applicability_artifact: Mapping[str, Any] | None = None,
    semantic_rows: Sequence[Mapping[str, Any]] | None = None,
    decision_session: str | None = None,
    vietstock_owner_retained_root: Path | None = None,
    official_financial_facts: Sequence[Mapping[str, Any]] | None = None,
    official_evidence_root: Path | None = None,
    include_metric_research: bool = False,
    divergence_financial_materialization: Mapping[str, Any] | None = None,
    divergence_industry_by_ticker: Mapping[str, str] | None = None,
    divergence_industry_authority: input_authority.FinancialV2InputAuthority | None = None,
) -> dict[str, Any]:
    """Evaluate the raw ``market_wide_current_valuation_input_scaleout`` per-ticker records
    into the ``current_research_valuation_context/v1`` shape (``methods``, ``peer_relative_
    context``, ...) that ``integrated_investment_decision_product.evaluate_valuation_context``
    actually reads, joined against this session's Financial V2 engine TTM features.

    Mirrors the one proven-correct wiring in ``tools/run_integrated_investment_decision_
    replay.py``'s ``load_inputs()`` -- the raw price/EPS/BVPS-shaped valuation artifact
    ``derive_market_wide_current_valuation_input_scaleout.py`` produces each session is NOT
    itself the shape the decision engine needs; it must first pass through
    ``evaluate_ticker_valuation``/``attach_peer_relative``.

    ``entity_applicability_artifact`` is the governed current-state entity applicability
    (``entity_classification_contract.resolve_current_research_entity_applicability``). The raw
    valuation lane derives its own class from a much narrower issuer panel; without the governed
    record a classified issuer's methods stay entity-``unknown`` and never reach a peer cohort.
    """
    engine_records = engine_artifact.get("records") or {}
    valuation_records = (raw_valuation_artifact or {}).get("records") or {}
    applicability_records = (entity_applicability_artifact or {}).get("records") or {}
    from collections import defaultdict
    from stocklookup_core.financial import provider_financial_monetary_basis_verdict as monetary_verdict
    from stocklookup_core.valuation import provider_research_valuation as provider_valuation
    equity_by_ticker: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    provider_rows_by_ticker: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    owner_snapshot: Mapping[str, Any] | None = None
    if provider_valuation.load_owner_rows is provider_valuation._DEFAULT_LOAD_OWNER_ROWS:
        frozen_pair = _frozen_owner_snapshot_pin(divergence_financial_materialization)
        if frozen_pair is not None:
            frozen_pin, frozen_meta = frozen_pair
            owner_rows, owner_snapshot = provider_valuation.load_owner_snapshot(
                retained_root=vietstock_owner_retained_root,
                pin=frozen_pin,
            )
            if owner_snapshot is None or owner_snapshot.get("snapshot_identity") != frozen_meta.get("snapshot_identity"):
                raise CanonicalFinancialV2MaterializationError("V_OWNER_SESSION_SNAPSHOT_DRIFT")
            owner_snapshot = {
                **owner_snapshot,
                "selection_source": frozen_meta.get("selection_source") or owner_snapshot.get("selection_source"),
                "session_frozen": True,
            }
        else:
            owner_rows, owner_snapshot = provider_valuation.load_owner_snapshot(
                retained_root=vietstock_owner_retained_root,
            )
    else:
        owner_rows = provider_valuation.load_owner_rows(retained_root=vietstock_owner_retained_root)
    from stocklookup_core.financial import algolab_owner_snapshot as algolab
    import os
    repo_root = Path(__file__).resolve().parents[2]
    algolab_root = vietstock_owner_retained_root or os.environ.get("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT") or repo_root
    frozen_session = divergence_financial_materialization or {}
    frozen = frozen_session.get("algolab_owner_snapshot")
    algolab_cutoff = (frozen_session.get("algolab_knowledge_cutoff")
                      or frozen_session.get("requested_at") or requested_at)
    algolab_rows, algolab_snapshot = [], frozen
    if frozen and frozen.get("snapshot_identity") and frozen.get("status") != "UNAVAILABLE":
        algolab_rows, verified = algolab.load(algolab_root, repo_root=repo_root, pin=frozen)
        if verified != frozen:
            algolab_rows = []
            algolab_snapshot = {**frozen, "status": "UNAVAILABLE",
                                "reason": "ALGOLAB_OWNER_SESSION_SNAPSHOT_DRIFT"}
        else:
            algolab_rows = [row for row in algolab_rows
                            if provider_valuation.observed_by_cutoff(row, algolab_cutoff)]
    for row in [*(semantic_rows or ()), *owner_rows, *algolab_rows]:
        if provider_valuation.retain_candidate(row):
            provider_rows_by_ticker[str(row.get("ticker"))].append(row)
        if (row.get("canonical_metric") == "shareholders_equity"
                and (row.get("source_lineage") or {}).get("provider") == "VCI"
                and row.get("period_semantic_state") == "POINT_IN_TIME_BALANCE_SHEET"):
            equity_by_ticker[str(row.get("ticker"))].append(row)
    try:
        verdict = monetary_verdict.resolve(Path(__file__).resolve().parents[2])
    except monetary_verdict.MonetaryBasisVerdictUnavailable:
        verdict = None  # component-local fail-closed; the decision still builds
    official_overlay_eligibility = None
    if official_financial_facts is None:
        from stocklookup_core.financial.financial_evidence_currency_refresh import load_public_official_fact_rows, OfficialOverlayArtifactError
        try:
            official_financial_facts = load_public_official_fact_rows(Path(__file__).resolve().parents[2])
        except OfficialOverlayArtifactError:
            official_financial_facts = []
            official_overlay_eligibility = "OFFICIAL_OVERLAY_MALFORMED_INELIGIBLE"
    try:
        official_equity_facts = _official_equity_overlay(Path(__file__).resolve().parents[2])
    except CanonicalFinancialV2MaterializationError as exc:
        if "OFFICIAL_OVERLAY_MALFORMED" not in str(exc):
            raise
        official_equity_facts = []
        official_overlay_eligibility = "OFFICIAL_OVERLAY_MALFORMED_INELIGIBLE"
    research = _load_dual_reader_ttm_research_overlay(repo_root=Path(__file__).resolve().parents[2],
        decision_session=decision_session or (calculation_readiness_context or {}).get("decision_session"),
        product_tickers=product_tickers, official_financial_facts=official_financial_facts,
        **({"evidence_root": official_evidence_root} if official_evidence_root is not None else {}))
    if research["state"] != "OFF":
        import logging
        logging.getLogger(__name__).warning("dual_reader_ttm_research state=%s reason=%s",
            research["state"], research.get("reason", ""))
    # Copy only the valuation-local feature maps; never inject research into the engine artifact.
    if research["state"] == "ON":
        engine_records = dict(engine_records)
        for ticker, features in research["features_by_ticker"].items():
            record = dict(engine_records.get(ticker) or {})
            merged = dict(record.get("features") or {})
            for key, feature in features.items():
                if (merged.get(key) or {}).get("fitness") != "READY":
                    merged[key] = feature
            engine_records[ticker] = {**record, "features": merged}
    from stocklookup_core.valuation import provider_research_valuation as provider_valuation
    provider_rights = provider_valuation.load_rights()
    from stocklookup_core.financial.reviewed_interim_canonical_ingress import earnings_component_is_admitted
    rows = {
        ticker: valuation_context.evaluate_ticker_valuation(
            ticker=ticker, feature_record=None,
            valuation_record=valuation_records.get(ticker),
            financial_analysis_record=engine_records.get(ticker),
            financial_analysis_context_identity=engine_artifact.get("artifact_identity"),
            calculation_readiness_record=((calculation_readiness_context or {}).get("records") or {}).get(ticker),
            entity_applicability=applicability_records.get(ticker),
            # The readiness context names its own decision session; a denominator period stale
            # against it is never a current valuation input.
            decision_session=decision_session or (calculation_readiness_context or {}).get("decision_session"),
            book_equity_rows=equity_by_ticker.get(ticker), monetary_basis_verdict=verdict,
            official_equity_facts=official_equity_facts,
            official_financial_facts=official_financial_facts,
            provider_financial_rows=provider_rows_by_ticker.get(ticker, ()),
            provider_valuation_rights=provider_rights,
            include_pe_ttm_context=True, official_quality_evidence_root=official_evidence_root,
            official_quality_component_admitter=earnings_component_is_admitted,
            **({"dual_reader_research_state": research} if research["state"] != "OFF" else {}),
        )
        for ticker in product_tickers
    }
    rows = valuation_context.attach_peer_relative(rows)
    # Separate private research family: never enters TTM selection, peers or feature engines.
    from stocklookup_core.research import external_research_observations as external
    external_context = None
    external_session = decision_session or (calculation_readiness_context or {}).get("decision_session")
    if external_session:
        prices = external.prices_from_valuation_records(valuation_records, session=external_session)
        try:
            external_context = external.load_context(as_of=requested_at[:10], prices=prices,
                                                      price_session=external_session)
            external.attach_private_context(rows, external_context)
        except (OSError, ValueError, KeyError, TypeError):
            # Missing/corrupt optional research never invalidates the analytical product.
            external_context = None
    # R5 reuses the canonical semantic input chain and the governed entity resolution.
    # Missing assumptions remain component-local; no relative verdict or policy is replaced.
    import stocklookup_core.valuation.intrinsic_valuation as intrinsic
    model_session = decision_session or (calculation_readiness_context or {}).get("decision_session")
    if model_session is not None:
        assumptions, config_identity = intrinsic.load_governed_assumption_config(
            Path(__file__).resolve().parents[2] / "config/current_research_valuation_assumptions.json")
        intrinsic_inputs = intrinsic.inputs_from_semantic_rows(
            semantic_rows or (), tickers=set(product_tickers), session=model_session,
            entities=applicability_records, assumptions=assumptions)
        for ticker, data in intrinsic_inputs.items():
            price = (valuation_records.get(ticker) or {}).get("price_input")
            if isinstance(price, Mapping):
                # Pass declared unit/share basis only; missing declarations never get defaults.
                data["price_input"] = {**price, "fitness": "READY" if price.get("status") == "PRICE_READY" else "BLOCKED",
                                       "source_identity": price.get("source_snapshot_identity")}
        rows = valuation_context.attach_intrinsic_scenario_valuation(rows, intrinsic_inputs,
                                                                     assumption_config_identity=config_identity)
    payload: dict[str, Any] = {
        "contract_version": valuation_context.CONTRACT_VERSION,
        "requested_at": requested_at,
        "source_valuation_identity": (raw_valuation_artifact or {}).get("artifact_identity"),
        "source_financial_v2_identity": engine_artifact.get("artifact_identity"),
        "source_calculation_readiness_identity": (calculation_readiness_context or {}).get("artifact_identity"),
        "records": rows,
    }
    if model_session is not None:
        payload["summary"] = {"current_research_valuation_counts": _evaluated_valuation_counts(rows, model_session)}
    if entity_applicability_artifact is not None:
        payload["source_entity_applicability_identity"] = entity_applicability_artifact.get("artifact_identity")
    if external_context is not None:
        payload["external_research_context"] = external_context
    if research["state"] != "OFF":
        payload["dual_reader_ttm_research"] = {key: research[key] for key in
            ("state", "reason", "tickers", "excluded_subdirs") if key in research}
    if official_overlay_eligibility is not None:
        payload["official_overlay_eligibility"] = official_overlay_eligibility
    if owner_snapshot is not None:
        payload["vietstock_owner_snapshot"] = dict(owner_snapshot)
    if algolab_snapshot is not None:
        payload["algolab_owner_snapshot"] = algolab_snapshot
        payload["algolab_knowledge_cutoff"] = algolab_cutoff
    if include_metric_research:
        if not decision_session:
            raise CanonicalFinancialV2MaterializationError("METRIC_RESEARCH_DECISION_SESSION_REQUIRED")
        payload["metric_research_context"] = valuation_context.build_metric_research_context(
            rows=rows, engine_artifact=engine_artifact, decision_session=decision_session,
            source_valuation_identity=_identity(payload)["artifact_identity"],
            raw_valuation_records=valuation_records)
    if divergence_financial_materialization is not None:
        try:
            # Loaded inside the optional leg: an unusable industry snapshot fails this member closed.
            industry = (divergence_industry_by_ticker if divergence_industry_by_ticker is not None else
                        load_industry_by_ticker(divergence_industry_authority) if divergence_industry_authority is not None else {})
            attach_balance_sheet_divergence(payload, financial_materialization=divergence_financial_materialization,
                industry_by_ticker=industry, decision_session=decision_session,
                raw_valuation_artifact=raw_valuation_artifact)
        except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
            # A missing/mismatched optional valuation leg cannot erase otherwise
            # legitimate financial Current Research. Consumers fail this member closed.
            payload[valuation_context.DIVERGENCE_MEMBER] = {"status": "UNKNOWN",
                "reason_codes": ["DIVERGENCE_INPUT_BINDING_UNAVAILABLE", type(exc).__name__]}
    payload.update(_identity(payload))
    return payload


def attach_balance_sheet_divergence(payload, *, financial_materialization, industry_by_ticker,
                                   decision_session, raw_valuation_artifact):
    """Attach research to existing evaluated values; no method is recomputed here."""
    if (not decision_session or (raw_valuation_artifact or {}).get("valuation_session") != decision_session
            or payload.get("source_valuation_identity") != raw_valuation_artifact.get("artifact_identity")
            or payload.get("source_financial_v2_identity") != financial_materialization.get("financial_v2_engine_identity")):
        raise ValueError("DIVERGENCE_VALUATION_FINANCIAL_SESSION_BINDING_INVALID")
    product = financial_materialization["financial_analysis_product"]
    peers = product_projection.financial_peer_contexts(materialization=financial_materialization,
        product=product, session=decision_session)
    payload[valuation_context.DIVERGENCE_MEMBER] = valuation_context.build_balance_sheet_divergence_context(
        rows=payload["records"], financial_product=product, financial_peers=peers,
        industry_by_ticker=industry_by_ticker, decision_session=decision_session,
        source_valuation_identity=payload["source_valuation_identity"],
        source_evaluated_valuation_identity=_identity(payload)["artifact_identity"])
    payload.update(_identity(payload))
    return payload


def _observed_period_range(engine_artifact: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """Lexical range of retained source labels, never a publication/calendar cutoff."""
    periods: set[str] = set()
    for record in (engine_artifact.get("records") or {}).values():
        for feature in (record.get("features") or {}).values():
            if isinstance(feature, Mapping):
                periods.update(str(p) for p in (feature.get("period_identity") or []) if p)
    if not periods:
        return None, None
    ordered = sorted(periods)
    return ordered[0], ordered[-1]


def observed_period_label_context(engine_artifact: Mapping[str, Any], *, decision_session: str,
                                  latest_period: str | None) -> dict[str, Any]:
    """Explain the wrapper label using the existing per-record fiscal semantics rule.

    This display metadata does not qualify a period or change engine feature fitness.
    Publication time and calendar resolution cannot be inferred from a largest label.
    """
    from stocklookup_core.financial.fundamental_signal_consumption_contract import evidence_known_at, fiscal_period_semantics
    observations = []
    for ticker, record in sorted((engine_artifact.get("records") or {}).items()):
        for name, feature in sorted((record.get("features") or {}).items()):
            if isinstance(feature, Mapping) and latest_period and latest_period in (feature.get("period_identity") or []):
                observations.append({"ticker": ticker, "feature": name,
                                     **fiscal_period_semantics(latest_period, decision_session, evidence_known_at(record))})
    return {"semantics": "LATEST_LEXICOGRAPHIC_RETAINED_FEATURE_PERIOD_LABEL",
            "is_publication_cutoff": False, "is_reporting_calendar_context": False,
            "published_calendar_evidence_as_of_period": None,
            "observations": observations}


def _retained_top_level_keys(path: Path, keys: Sequence[str]) -> dict[str, Any]:
    """Read only the named top-level keys of a retained session artifact, without parsing it whole.

    The artifact is written by ``_write_json`` as ``json.dumps(..., indent=2, sort_keys=True)``, so a
    top-level key is exactly ``\\n  "<key>": `` (nested keys are indented deeper). The file is about
    200 MB; a memory map keeps a Daily resume or restage from materializing it in RAM.
    """
    import mmap
    decoder = json.JSONDecoder()
    found: dict[str, Any] = {}
    with path.open("rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as view:
        for key in keys:
            marker = b'\n  "' + key.encode("ascii") + b'": '
            at = view.find(marker)
            if at < 0:
                continue
            start = at + len(marker)
            text = view[start:start + (1 << 20)].decode("utf-8", errors="ignore")
            found[key], _ = decoder.raw_decode(text)
    if "decision_session" in keys and "decision_session" not in found:
        # Not the canonical indent=2/sort_keys layout: fall back to a full parse (rare, non-Daily writers).
        with path.open(encoding="utf-8-sig") as handle:
            whole = json.load(handle)
        if not isinstance(whole, Mapping):
            raise ValueError("ALGOLAB_RETAINED_SESSION_INVALID")
        found = {key: whole[key] for key in keys if key in whole}
    return found


def build_session_artifact(
    *, root: Path, decision_session: str, product_tickers: Sequence[str], requested_at: str,
    authority: input_authority.FinancialV2InputAuthority | None = None,
    engine_artifact: Mapping[str, Any] | None = None,
    vietstock_owner_snapshot: Mapping[str, Any] | None = None,
    retained_session_artifact: Mapping[str, Any] | None = None,
    bind_active_algolab: bool = True,
) -> dict[str, Any]:
    """Build the full canonical session-delivery artifact.

    This is a SESSION DELIVERY artifact binding a decision run to the financial evidence it
    legitimately used -- never a claim that the underlying financial facts are session-dated.
    Its identity is expected to change every ``decision_session`` (a decision-run binding),
    while ``financial_v2_engine_identity`` and ``financial_analysis_product``'s own identity
    stay byte-identical across sessions whenever the underlying retained evidence is
    unchanged -- exactly the distinction between "current-known financial evidence" and
    "financial facts happened on this market session."

    ``engine_artifact``, when supplied, is reused as-is instead of rebuilding the ~1,500-
    ticker engine a second time -- a caller (such as the canonical post-close pipeline) that
    also needs the raw engine artifact for a sibling computation (e.g. valuation TTM) should
    build it once via ``build_engine_artifact`` and pass it to both call sites.
    """
    if retained_session_artifact is None:
        from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths
        retained_path = fixed_session_artifact_paths(root, decision_session)["financial_analysis_product"]
        if retained_path.is_file():
            try:
                retained = _retained_top_level_keys(
                    retained_path, ("algolab_owner_snapshot", "algolab_knowledge_cutoff", "decision_session",
                                    "requested_at"))
                if retained.get("decision_session") != decision_session:
                    raise ValueError("ALGOLAB_RETAINED_SESSION_INVALID")
                retained_session_artifact = {key: retained[key] for key in
                                             ("algolab_owner_snapshot", "algolab_knowledge_cutoff", "requested_at")
                                             if key in retained}
            except (OSError, ValueError):
                retained_session_artifact = {"algolab_owner_snapshot": {
                    "status": "UNAVAILABLE", "reason": "ALGOLAB_RETAINED_SESSION_UNREADABLE"}}
    authority = authority or input_authority.resolve(root)
    if vietstock_owner_snapshot is None:
        from stocklookup_core.valuation import provider_research_valuation as provider_valuation
        vietstock_owner_snapshot = provider_valuation.resolve_owner_snapshot_metadata(retained_root=root)
    engine_artifact = engine_artifact if engine_artifact is not None else build_engine_artifact(
        root=root, requested_at=requested_at, authority=authority,
    )
    compact_product = build_compact_product(
        engine_artifact=engine_artifact, product_tickers=product_tickers, requested_at=requested_at,
    )
    peer_context = build_peer_context(engine_artifact=engine_artifact, authority=authority)
    earliest_period, latest_period = _observed_period_range(engine_artifact)
    engine_coverage = engine_artifact.get("coverage") or {}
    product_summary = compact_product.get("financial_analysis_market_summary") or {}
    payload: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "schema_version": "1.0.0",
        "milestone": MILESTONE,
        "requested_at": requested_at,
        "decision_session": decision_session,
        "financial_evidence_as_of_period": latest_period,
        # Legacy alias retained for readers; explicit label/context removes its ambiguous as-of claim.
        "latest_observed_financial_period_label": latest_period,
        "financial_evidence_period_label_context": observed_period_label_context(
            engine_artifact, decision_session=decision_session, latest_period=latest_period),
        "financial_evidence_period_range": {
            "earliest_observed_period_identity": earliest_period,
            "latest_observed_period_identity": latest_period,
        },
        "financial_input_authority": authority.to_manifest(),
        "financial_source_identity": engine_artifact.get("artifact_identity"),
        "financial_v2_engine_identity": engine_artifact.get("artifact_identity"),
        "financial_analysis_product": compact_product,
        "financial_content_identity": compact_product.get("artifact_identity"),
        "engine_fundamental_peer_context": peer_context,
        "coverage": {
            "decision_denominator": len(product_tickers),
            "financial_engine_denominator": engine_coverage.get("ticker_denominator"),
            "financial_product_available": product_summary.get("compact_coverage"),
            "financial_product_absent": product_summary.get("absent_coverage"),
            "zero_silent_ticker_drops": (compact_product.get("coverage") or {}).get("zero_silent_ticker_drops"),
        },
        "temporal_semantics": {
            "financial_evidence_is_periodic": True,
            "note": (
                "Financial evidence identity is expected to repeat identically across many "
                "consecutive decision sessions between real financial reports; only "
                "decision_session changes daily by construction. This artifact never "
                "manufactures a same-session financial update. financial_evidence_as_of_period "
                "is a legacy alias for latest_observed_financial_period_label, the lexical maximum "
                "retained feature label, not a published financial evidence cutoff or reporting "
                "calendar context. Fiscal/calendar resolution and knowledge time are per record."
            ),
        },
        "authority_boundary": {
            "is_actionable": False, "research_only": True, "no_score": True,
            "no_target_price": True, "no_probability": True, "proxies_never_promoted_to_ready": True,
        },
    }
    if vietstock_owner_snapshot is not None:
        payload["vietstock_owner_snapshot"] = dict(vietstock_owner_snapshot)
    from stocklookup_core.financial import algolab_owner_snapshot as algolab
    if retained_session_artifact is not None:
        if "algolab_owner_snapshot" in retained_session_artifact:
            payload["algolab_owner_snapshot"] = retained_session_artifact["algolab_owner_snapshot"]
            payload["algolab_knowledge_cutoff"] = (retained_session_artifact.get("algolab_knowledge_cutoff")
                                                   or retained_session_artifact.get("requested_at") or requested_at)
    elif bind_active_algolab:
        _, algolab_snapshot = algolab.load(root, repo_root=Path(__file__).resolve().parents[2])
        payload["algolab_owner_snapshot"] = algolab_snapshot or {"status": "UNAVAILABLE"}
        payload["algolab_knowledge_cutoff"] = requested_at
    payload.update(_identity(payload))
    return payload
