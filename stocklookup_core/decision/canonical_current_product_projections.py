"""canonical_current_product_projections/v1: session-parametric materialization of the two
recurring current-session product surfaces that sit between current-research decision inputs
and Dashboard release -- Investment Decision Workspace and Screener Master Projection.

Why this exists: ``investment_decision_workspace_projection.py`` and
``screener_master_projection.py`` were each materialized exactly once, by a hand-run,
milestone-dated tool (``tools/run_investment_decision_workspace_projection.py``,
``tools/run_screener_master_projection.py``) hardcoding a specific historical session and a
list of specific dated ``operations-review/...`` search paths. Neither tool is called by
``canonical_daily_operation.py``/``daily_producer_pipeline.py``, so both products have been
frozen at their original ``as_of_session`` (2026-08-28) ever since, while the Dashboard release
session moved on -- see ``docs/dashboard_current_session_surface_coherence_20260912.md`` in the
Dashboard repository.

This module is the clean, session-parametric materialization boundary the historical tools were
never designed to be. It performs ZERO search: every input is either passed in already-loaded
(the same ``daily_research_session_input_registry.json``-resolved values
``daily_producer_pipeline.run_daily_producer`` already has in scope for the current session) or
resolved via one explicit, deterministic path formula per axis
(``resolve_supplementary_inputs``) -- never a glob, a latest-mtime search, or a historical
dated fallback. A supplementary axis with no file at its one deterministic path resolves to
``None`` (a legitimately unavailable optional axis, exactly the same "missing enrichment
degrades an individual field, never the whole product" semantics
``current_valuation_opportunity_integration.py``/``investment_decision_workspace_projection.py``
already implement) -- never silently substituted for a different session's file.

``feature_store`` (``market_wide_fundamental_feature_store/v1``) and ``tactical_behavior``
(``tactical_behavior_context/v1``) are, as of
CANONICAL_RECURRING_DECISION_CONTEXT_MATERIALIZATION_V1, materialized fresh here every run --
never read from either module's own dated default or the detached 2026-08-31 feature worktrees
that produced the original one-off snapshots (see ``materialize_current_fundamental_feature_
store_context`` / ``materialize_current_tactical_behavior_context`` below). Financial evidence is
periodic, not daily: the fundamental feature context is rebuilt from
``financial_v2_current_input_authority``'s pinned, versioned structured-period-semantics chain
(the same evidence Financial V2 itself already consumes every session) and is NOT session-bound
-- its identity changes only when that authority itself advances. Tactical behavior IS exact
same-session -- it is rebuilt from the registry's own ``watchlist_tactical_entry_classifier``
plus ``technical_structure_context``/``tactical_setup_tags``, both now retained per-session by
``canonical_post_close_pipeline.py`` (the first genuinely current-session, non-historical source
either axis has ever had). Either axis missing its mandatory current-session input is an explicit
unavailable status, never a historical fallback.

``thesis_cases`` (catalyst/downside-invalidation cases) is, as of
CANONICAL_EVIDENCE_BOUND_THESIS_CASES_DECISION_INPUT_V1, materialized fresh here every run by
``current_thesis_case_context.build_artifact`` over exactly the Daily ticker denominator
(watchlist union valuation) -- see ``materialize_current_thesis_case_context`` below. It is built
from ``financial_analysis_product_context`` and the registry's own ``event_context``, the same
two upstream, already-governed current-session artifacts the opportunity builder already accepts
independently; it never reads ``current_research_scenario_context``/``current_evidence_bound_
scenario`` (traced by the prior milestone to be presentation/research-condition artifacts, not
this decision input) and never reads security_decision_context, Investment Decision Workspace,
or portfolio output. A missing mandatory input is an explicit ``UNAVAILABLE`` status -- ``None``
at the existing integration boundary -- never a historical fallback.

``portfolio`` (explicit portfolio-risk research) remains deliberately unavailable to this
canonical runtime: ``portfolio_aware_decision/v1`` is a private-local, post-security-decision
capability with no canonical Daily opt-in, and this milestone does not change that. It stays
``None`` at its existing integration boundary; the top-level materialization result makes its
reason code explicit. This is not a hidden fallback or an invitation to promote portfolio context
upstream of the security decision. The opportunity/decision builders already degrade this absent
axis without blocking the Workspace/Screener product.

Never raises out of the top-level entry point (``materialize_and_write_current_product_projections``):
a failure here must never block core Daily / the decision cockpit / AI handoff, exactly like
``canonical_daily_operation.py``'s own macro-refresh step. It returns an explicit
status dict instead.
"""
from __future__ import annotations

import gzip
import csv
import hashlib
import json
import gc
import os
import tempfile
from pathlib import Path
from typing import Any, Mapping

from stocklookup_core.acquisition.artifact_io import atomic_write_file, atomic_write_json
from stocklookup_core.research import canonical_daily_financial_v2_materialization
from stocklookup_core.evidence import current_official_market_universe
from stocklookup_core.evidence.current_official_market_universe import (
    CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_RELATIVE, CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_EXPECTED_IDENTITY,
)
from stocklookup_core.evidence import current_research_official_universe_scope
import stocklookup_core.decision.current_thesis_case_context as current_thesis_case_context
import stocklookup_core.valuation.current_valuation_opportunity_integration as current_valuation_opportunity_integration
from stocklookup_core.decision import dashboard_home_summary
import stocklookup_core.financial.financial_v2_current_input_authority as financial_v2_current_input_authority
from stocklookup_core.evidence import dnse_foreign_flow_store
from stocklookup_core.research import flow_price_divergence_shadow
import stocklookup_core.decision.investment_decision_workspace_projection as investment_decision_workspace_projection
from stocklookup_core.financial import market_wide_fundamental_feature_store
from stocklookup_core.decision import screener_master_projection
import stocklookup_core.tactical.tactical_behavior_context as tactical_behavior_context
from stocklookup_core.decision import velocity_flow_price_presentation_projection
from stocklookup_core.research.owner_research_focus import load_owner_research_focus
from stocklookup_core.evidence.runtime_paths import runtime_root

CONTRACT_VERSION = "canonical_current_product_projections/v1"
MILESTONE = "CANONICAL_CURRENT_PRODUCT_PROJECTIONS_AND_DASHBOARD_BINDING_V1"

#: Session-neutral reference data (VCI industry labels rarely change; not a market-session
#: fact). Reuses the exact same retained snapshot ``sector_relative_research_context.py``
#: already treats as the current authoritative industry-label source -- not a one-off pick.
VCI_INDUSTRY_SNAPSHOT_RELATIVE = "registry_snapshots/metadata/vnstock_metadata_snapshot_20260728T122548Z_16fe54ee3497.jsonl"

WORKSPACE_ARTIFACT_FILENAME = "investment_decision_workspace_projection.json"
SCREENER_MASTER_JSON_FILENAME = "screener_master_projection.json"
SCREENER_MASTER_JS_FILENAME = "screener_master_projection.js"
HOME_SUMMARY_JSON_FILENAME = "dashboard_home_summary.json"
HOME_SUMMARY_JS_FILENAME = "dashboard_home_summary.js"
FEATURE_STORE_ARTIFACT_FILENAME = "market_wide_fundamental_feature_store_artifact.json"
FEATURE_STORE_RECORDS_FILENAME = "market_wide_fundamental_feature_store_records.jsonl.gz"
TACTICAL_BEHAVIOR_ARTIFACT_FILENAME = "tactical_behavior_context_artifact.json"
THESIS_CASE_CONTEXT_ARTIFACT_FILENAME = "current_thesis_case_context_artifact.json"

#: Explicit, deterministic path template per supplementary axis (session -> one path, never a
#: search). Each entry: (directory-slug, filename). ``{session}`` is replaced with the session
#: string with dashes removed (matching this repository's own established
#: ``operations-review/<capability>-v1-<YYYYMMDD>/`` per-session artifact directory
#: convention -- see e.g. ``config/daily_research_session_input_registry.json``'s own dated
#: entries for 2026-09-11). ``technical_structure``/``tactical_setup_tags``/``tactical_boundaries``
#: reuse ``daily_session_level2_package.session_artifact_paths()``'s own
#: ``integrated-investment-decision-product-v1-{session}`` directory -- the same one
#: ``canonical_post_close_pipeline.py`` already retains ``tactical_confirmation_invalidation_
#: boundaries_artifact.json`` under, and now also retains ``technical_structure_context``/
#: ``tactical_setup_tags`` under, for exactly this axis.
SUPPLEMENTARY_INPUT_TEMPLATES: dict[str, tuple[str, str]] = {
    "liquidity": ("market-wide-current-liquidity-research-v1-{session}", "market_wide_current_liquidity_research_artifact.json"),
    "leadership": ("current-market-sector-leadership-context-v1-{session}", "current_market_sector_leadership_context_artifact.json"),
    "financial_analysis_product_v2": ("financial-analysis-product-v2-{session}", "financial_analysis_product_artifact.json"),
    "technical_structure": ("integrated-investment-decision-product-v1-{session}", "technical_structure_context_artifact.json"),
    "tactical_setup_tags": ("integrated-investment-decision-product-v1-{session}", "tactical_setup_tags_artifact.json"),
    "tactical_boundaries": ("integrated-investment-decision-product-v1-{session}", "tactical_confirmation_invalidation_boundaries_artifact.json"),
}


class CanonicalCurrentProductProjectionsError(ValueError):
    """A required input or invariant of this materialization boundary is violated."""


def unavailable_recurring_context_axes() -> dict[str, dict[str, str]]:
    """Declare the optional axis that still has no canonical current source: portfolio.

    This is deliberately an orchestration status rather than a synthetic artifact: the existing
    opportunity/security-decision contract accepts ``None`` for this input and its native
    missingness behavior is the only truthful representation until an upstream contract is
    explicitly made eligible. In particular, never read a private portfolio root here.

    ``thesis_cases`` is no longer declared here as of
    CANONICAL_EVIDENCE_BOUND_THESIS_CASES_DECISION_INPUT_V1 -- its actual per-run status is now
    reported dynamically alongside ``fundamental_feature_store``/``tactical_behavior_context`` in
    ``materialize_and_write_current_product_projections``'s return value, since it can genuinely
    materialize.
    """
    return {
        "portfolio": {
            "status": "NOT_EVALUATED",
            "reason_code": "NO_PORTFOLIO_RESEARCH_CONTEXT_SUPPLIED",
        },
    }


def _session_compact(session: str) -> str:
    return session.replace("-", "")


def _load_json(path: Path) -> dict[str, Any]:
    if path.stat().st_size > 16 * 1024**2:
        from stocklookup_core.evidence.record_artifact_loading import load_record_artifact
        return load_record_artifact(path)
    return json.loads(path.read_text(encoding="utf-8"))


def _write_pretty_json(path: Path, payload: Mapping[str, Any]) -> None:
    """Write indent=2 JSON byte-identically to JSONEncoder.iterencode, encoding one record at a time."""
    encoder = json.JSONEncoder(ensure_ascii=False, indent=2, allow_nan=False)
    encode = encoder.encode

    def _write_map(handle, mapping: dict[str, Any], level: int, stream_members: bool) -> None:
        pad = "  " * level
        inner = "  " * (level + 1)
        keys = list(mapping)
        handle.write("{\n")
        for idx, key in enumerate(keys):
            val = mapping[key]
            handle.write(inner + encode(key) + ": ")
            if not stream_members and type(val) is dict and val and all(type(k) is str for k in val):
                if key in {"records", "cards"}:
                    _write_map(handle, val, level + 1, True)
                elif "records" in val or "cards" in val:
                    _write_map(handle, val, level + 1, False)
                else:
                    handle.write(encode(val).replace("\n", "\n" + inner))
            else:
                handle.write(encode(val).replace("\n", "\n" + inner))
            handle.write(",\n" if idx + 1 < len(keys) else "\n")
        handle.write(pad + "}")

    with path.open("w", encoding="utf-8", newline="\n") as handle:
        if type(payload) is dict and payload and all(type(k) is str for k in payload):
            _write_map(handle, payload, 0, False)
        else:
            handle.writelines(encoder.iterencode(payload))
        handle.write("\n")


def _write_workspace_json(path: Path, workspace: Mapping[str, Any], *, validation_record_tickers=None) -> None:
    """Native JSON bytes without the full pretty Unicode string; atomic promotion.

    Use the opt-in bounded atomic copy with the original validation/events,
    avoiding whole-file Unicode and UTF-8 buffers alongside resident graphs.
    An evaluated copy can discard parsed validation records: every row is still
    checked, and the emitted bytes always contain the full original graph.
    """
    from stocklookup_core.evidence.record_artifact_loading import load_record_artifact
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".workspace-json-") as staging:
        prepared = Path(staging) / "workspace.json"
        _write_pretty_json(prepared, workspace)
        tickers = () if validation_record_tickers is None else validation_record_tickers
        validator = lambda candidate: load_record_artifact(candidate, record_tickers=tickers, retain_cards=False)  # noqa: E731
        from stocklookup_core.acquisition.artifact_io import atomic_copy_file_bounded
        atomic_copy_file_bounded(prepared, path, validator=validator)


#: Phase 0-D: the evaluated valuation context is the same ~0.5 GiB graph in three operation
#: directories per session (Financial V2 primary, Daily Research Session Operation, current
#: corporate presentation projection). The copies keep their exact paths and bytes; when the
#: encoded copy is byte-identical to the primary on the same volume it becomes a hardlink.
EVALUATED_VALUATION_PRIMARY_DIR = "financial-analysis-product-v2-{session}"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _evaluated_valuation_primary(root: Path, session: str) -> Path:
    name = current_valuation_opportunity_integration.EVALUATED_VALUATION_PRODUCT_COPY
    return _first_governed_path(
        root, Path("operations-review") / EVALUATED_VALUATION_PRIMARY_DIR.format(session=_session_compact(session)) / name)


def _write_evaluated_valuation_copy(path: Path, evaluated_valuation: Mapping[str, Any], *, primary: Path | None) -> str:
    """Write the evaluated valuation copy; share the primary's file when the bytes are identical.

    The copy is encoded and validated exactly as before. Only when the primary exists on the same
    volume, the target does not exist yet, and size and SHA-256 of the encoded bytes equal the
    primary's, the target is created as a hardlink of the primary and re-verified (same file id,
    same digest). Any other case, or any failure, publishes the encoded bytes as an independent file
    -- the previous behaviour. Readers see the same path and the same bytes either way.
    """
    from stocklookup_core.evidence.record_artifact_loading import load_record_artifact
    from stocklookup_core.acquisition.artifact_io import atomic_copy_file_bounded
    path = Path(path)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".workspace-json-") as staging:
        prepared = Path(staging) / "workspace.json"
        _write_pretty_json(prepared, evaluated_valuation)
        validator = lambda candidate: load_record_artifact(candidate, record_tickers=(), retain_cards=False)  # noqa: E731
        try:
            shared = _share_identical_primary(prepared, path, primary)
        except OSError:
            shared = False
        if shared:
            validator(path)
            return "SHARED_IDENTICAL_PRIMARY"
        atomic_copy_file_bounded(prepared, path, validator=validator)
        return "WRITTEN_INDEPENDENT"


def _share_identical_primary(prepared: Path, target: Path, primary: Path | None) -> bool:
    if primary is None or not primary.is_file() or primary.is_symlink() or target.exists() or target.is_symlink():
        return False
    if primary.resolve() == target.resolve():
        return False
    size = prepared.stat().st_size
    before = primary.stat()
    if before.st_size != size or before.st_dev != target.parent.stat().st_dev:
        return False
    expected = _sha256_file(prepared)
    if _sha256_file(primary) != expected:
        return False
    os.link(primary, target)
    try:
        after, linked = primary.stat(), target.stat()
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                or (after.st_dev, after.st_ino) != (linked.st_dev, linked.st_ino)
                or _sha256_file(target) != expected):
            raise OSError("EVALUATED_VALUATION_SHARED_IDENTITY_MISMATCH")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return True


def resolve_supplementary_inputs(root: Path, session: str) -> dict[str, dict[str, Any] | None]:
    """Explicit, deterministic per-session resolution for axes not already covered by
    ``daily_research_session_input_registry.json``. No glob, no latest-mtime search, no
    historical dated fallback. A missing file at its one deterministic path is a legitimately
    unavailable axis (``None``), never an error and never a different session's file."""
    root = Path(root)
    resolved: dict[str, dict[str, Any] | None] = {}
    session_compact = _session_compact(session)
    for name, (dir_template, filename) in SUPPLEMENTARY_INPUT_TEMPLATES.items():
        path = _first_governed_path(root, Path("operations-review") / dir_template.format(session=session_compact) / filename)
        resolved[name] = _load_json(path) if path.is_file() else None
    return resolved


def _first_governed_path(root: Path, relative: Path) -> Path:
    """The same one deterministic relative path, under the first governed evidence root that has
    it (checkout first). Split code/evidence roots (2026-10-19 T: cutover) seal these per-session
    artifacts under the operation-output root; searching only the checkout silently turned every
    supplementary axis (Financial V2, tactical boundaries, ...) UNAVAILABLE."""
    from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
    return next((base / relative for base in governed_evidence_roots(root) if (base / relative).is_file()), Path(root) / relative)


#: Signal Velocity / Flow-Price Divergence use each engine's own established retained-artifact
#: directory convention (``operations-review/<capability-slug>/<session-with-dashes>/<filename>``)
#: -- not the ``<slug>-<session_compact>`` convention above -- so they are resolved separately,
#: with the same fail-closed contract (missing file -> None, never an error, never a substitute
#: session).
VELOCITY_FLOW_PRICE_INPUT_PATHS: dict[str, tuple[str, str]] = {
    "signal_velocity": ("multi-session-signal-velocity-v1.2", "multi_session_signal_velocity_artifact.json"),
    "flow_price": ("flow-price-divergence-shadow-v1", "flow_price_divergence_shadow_artifact.json"),
}


def resolve_velocity_and_flow_price_inputs(root: Path, session: str) -> dict[str, dict[str, Any] | None]:
    """Resolve the two already-retained SIGNAL_VELOCITY_AND_FLOW_PRICE_DECISION_PRESENTATION_V1
    research artifacts for ``session``, or ``None`` for each that is not yet retained. No network,
    no recomputation -- these engines are run and retained independently of this projection."""
    root = Path(root)
    resolved: dict[str, dict[str, Any] | None] = {}
    for name, (dir_slug, filename) in VELOCITY_FLOW_PRICE_INPUT_PATHS.items():
        path = _first_governed_path(root, Path("operations-review") / dir_slug / session / filename)
        if name == "signal_velocity" and path.is_file():
            from stocklookup_core.research.observer_stream import read_velocity
            resolved[name] = read_velocity(path, session)
        else:
            resolved[name] = _load_json(path) if path.is_file() else None
    return resolved


def materialize_current_flow_price_divergence_shadow(
    *, root: Path, session: str, velocity_artifact: Mapping[str, Any] | None,
    flow_cohort_tickers: frozenset[str], runtime_root_override: Path | None = None,
) -> dict[str, Any] | None:
    """Rebuild ``flow_price_divergence_shadow/v1`` fresh, in-process, from the current-session
    VALUE store -- never by resolving a static dated artifact file.

    FLOW_PRICE_CANONICAL_SOURCE_BACKFILL_AND_PRESENTATION_CORRECTIVE_V1 root cause: this
    contract's own ``write_immutable`` treats one dated ``operations-review/flow-price-
    divergence-shadow-v1/<session>/`` path as permanent -- a byte-for-byte conflict is a hard
    error, by design (SIGNAL_VELOCITY_AND_FLOW_PRICE_DECISION_PRESENTATION_V1's own tests require
    this). That is exactly right for a retained historical snapshot, but it means a corrected or
    later-arriving live enrichment result can never overwrite an earlier snapshot at that same
    path -- so a presentation layer that resolves "the artifact at the known dated path" can read
    genuinely stale, pre-live evidence even after the real acquisition has completed and been
    independently verified. ``multi_session_signal_velocity/v1.2`` does not have this problem
    (it is materialized once per session, with no separate "live enrichment" step that can lag
    it), so only Flow-Price needs this dynamic path.

    Each cohort ticker's current-session VALUE observation is independently re-verified here via
    ``dnse_foreign_flow_store.verify_current_series`` (the same check the
    enrichment operation itself performs) -- never trusted from a stale prior manifest. A ticker
    that fails verification (or was never enriched) is simply excluded from ``flow_series``;
    ``flow_price_divergence_shadow.build_artifact`` already reports an excluded/absent ticker as
    ``FLOW_UNAVAILABLE``, never a fabricated relationship.

    Returns ``None`` (never raises) when Velocity is absent/wrong-contract, or when no cohort
    ticker currently verifies -- an absent Flow-Price axis must never block the Workspace.

    M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: the VALUE store is runtime data, so it is read from the
    runtime root the caller explicitly selected for this release whenever one is supplied. The
    2026-09-24 re-join silently resolved the Producer-local store (last session 2026-09-18) while
    the release runtime already held all 11 exact-session observations, publishing 11/11
    ``FLOW_UNAVAILABLE``. ``runtime_root(root)`` remains only the no-override legacy default.
    """
    if not isinstance(velocity_artifact, Mapping):
        return None
    try:
        flow_price_divergence_shadow.accept_velocity_for_flow(velocity_artifact, reference_session=session)
    except Exception:  # noqa: BLE001 - invalid evidence keeps this non-voting axis unavailable
        return None
    runtime = Path(runtime_root_override).resolve() if runtime_root_override is not None else runtime_root(root)
    series: dict[str, Any] = {}
    for ticker in sorted(flow_cohort_tickers):
        try:
            # Publish exactly the series whose identity, arithmetic and freshness we checked.
            candidate = dnse_foreign_flow_store.build_series(runtime, ticker, reference_session_date=session)
            verification = dnse_foreign_flow_store.verify_current_series(candidate, ticker, session)
        except Exception:  # noqa: BLE001 - one ticker's verification failure must not block the rest
            continue
        if verification.get("status") != "CURRENT":
            continue
        series[ticker] = candidate
    if not series:
        return None
    try:
        artifact = flow_price_divergence_shadow.build_artifact(
            reference_session=session, flow_series=series, velocity_artifact=velocity_artifact,
        )
    except Exception:  # noqa: BLE001 - this axis must never block core Daily / current products
        return None
    _persist_current_flow_price_divergence_shadow(root=root, session=session, artifact=artifact)
    return artifact


def _persist_current_flow_price_divergence_shadow(*, root: Path, session: str, artifact: Mapping[str, Any]) -> None:
    """Durably record this rebuild under an operation-linked path distinct from the historical
    dated snapshot -- never overwriting it, per PHASE 6's immutability/rebuild policy. The path
    includes the enrichment operation's own identity so a later corrective re-run (e.g. after a
    pagination fix) naturally gets its own new path instead of an ``IMMUTABLE_ARTIFACT_CONFLICT``
    against an earlier, now-superseded rebuild. Best-effort only: a write failure here must never
    block presentation, since the caller already has the artifact in hand.
    """
    try:
        operation_path = root / "operations-review" / "current-foreign-flow-enrichment-v1" / session / "current_foreign_flow_enrichment_operation.json"
        operation = _load_json(operation_path) if operation_path.is_file() else {}
        operation_identity = str(operation.get("operation_identity") or "unverified-operation").split(":")[-1]
        destination = (
            root / "operations-review" / "flow-price-divergence-shadow-v1" / session
            / f"current-operation-{operation_identity}" / "flow_price_divergence_shadow_artifact.json"
        )
        flow_price_divergence_shadow.write_immutable(destination, artifact)
    except Exception:  # noqa: BLE001 - persistence is best-effort, never blocking
        pass


def resolve_flow_research_cohort_tickers() -> frozenset[str]:
    """The configured current-foreign-flow research cohort (``owner_research_focus.json``'s
    ``broader_watchlist``) -- a static, pre-flow-configured scope, never a live-observed set.
    Returns an empty set (never raises) if owner focus cannot be loaded."""
    try:
        return velocity_flow_price_presentation_projection.cohort_tickers_from_owner_focus(
            load_owner_research_focus(),
        )
    except Exception:  # noqa: BLE001 - this axis must never block core Daily / current products
        return frozenset()


def resolve_current_research_official_universe_scope(root: Path, session: str) -> dict[str, Any] | None:
    """Resolve the current official research-universe scope for ``session`` from the pinned,
    versioned, git-tracked evidence at ``CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_RELATIVE`` -- never a
    glob, never an acquisition, never a different worktree. Returns ``None`` (never a fabricated
    scope, never raised out to the caller) when the pinned evidence is absent, malformed, fails
    its own self-hash, carries an unexpected ``contract_version``, or does not match
    ``CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_EXPECTED_IDENTITY`` -- fail-closed applies equally to a
    missing file and to tracked-but-corrupted/mismatched bytes. The temporal-eligibility gate
    itself is handled inside ``current_research_official_universe_scope.resolve_scope`` -- a
    session before the evidence's own observation date still resolves here (to an
    explicitly-ineligible scope result), it just never narrows or admits anything downstream.
    """
    path = Path(root) / CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_RELATIVE
    if not path.is_file():
        return None
    try:
        official_artifact = _load_json(path)
        current_official_market_universe.verify_retained_artifact(
            official_artifact,
            label="CURRENT_OFFICIAL_UNIVERSE_EVIDENCE",
            expected_identity=CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_EXPECTED_IDENTITY,
        )
        return current_research_official_universe_scope.resolve_scope(
            official_artifact=official_artifact, research_session=session,
        )
    except Exception:  # noqa: BLE001 - this axis must never block core Daily / current products
        return None


def _financial_analysis_product_context(supplementary: Mapping[str, Any]) -> dict[str, Any] | None:
    """Unwrap the nested ``financial_analysis_product_integration/v1`` payload from the
    canonical daily Financial V2 materialization wrapper, if present and exact-session."""
    wrapper = supplementary.get("financial_analysis_product_v2")
    if not isinstance(wrapper, Mapping):
        return None
    nested = wrapper.get("financial_analysis_product")
    if isinstance(nested, Mapping) and nested.get("contract_version") == "financial_analysis_product_integration/v1":
        return dict(nested)
    return None


def _project_to_daily_tickers(artifact: Mapping[str, Any] | None, daily_tickers: set[str]) -> dict[str, Any] | None:
    """Restrict ``artifact["records"]`` to ``daily_tickers`` for a transient join-time view --
    never fabricates a record for a Daily ticker the axis doesn't cover, never mutates the
    artifact's own identity (the identity describes the ORIGINAL, unprojected content; this is
    a view, not a new artifact). ``None`` in, ``None`` out."""
    if artifact is None:
        return None
    records = artifact.get("records") or {}
    projected = dict(artifact)
    projected["records"] = {ticker: records[ticker] for ticker in daily_tickers if ticker in records}
    return projected


def materialize_current_fundamental_feature_store_context(
    *, root: Path, requested_at: str,
    authority: financial_v2_current_input_authority.FinancialV2InputAuthority | None = None,
    semantic_rows: Any | None = None, semantics_identity: str | None = None,
) -> dict[str, Any]:
    """Build the current ``market_wide_fundamental_feature_store/v1`` research context fresh
    from ``financial_v2_current_input_authority``'s pinned, versioned structured-period-semantics
    chain -- the same evidence Financial V2 itself already reads and identity-verifies every
    session. Never uses ``market_wide_fundamental_feature_store.DEFAULT_SEMANTICS`` (the module's
    own frozen 2026-08-31 constant) and never reads the frozen 2026-08-31
    ``market_wide_fundamental_feature_store_artifact.json`` snapshot the authority separately
    pins for Financial V2's OWN internal entity-type join -- this axis independently rebuilds a
    fresh feature-store artifact from the current semantics rows instead.

    Financial evidence is periodic, not daily: this axis is deliberately NOT checked against the
    Daily ``session`` the way ``tactical_behavior`` is -- its content identity is expected to
    repeat unchanged across many consecutive sessions and only changes when the pinned authority
    itself is deliberately advanced to a newer retained semantics snapshot.

    Never raises: a missing/drifted authority input is an explicit ``UNAVAILABLE`` status.
    """
    try:
        authority = authority or financial_v2_current_input_authority.resolve(Path(root))
        if semantic_rows is not None and semantics_identity is not None:
            financial_v2_current_input_authority.verify_identity(
                label="semantics", observed=semantics_identity,
                expected=authority.expected_semantics_identity,
            )
            semantics_artifact = {"artifact_identity": semantics_identity}
        else:
            semantic_rows, semantics_artifact = canonical_daily_financial_v2_materialization.load_semantic_rows(authority)
    except financial_v2_current_input_authority.FinancialV2InputAuthorityError as exc:
        return {"status": "UNAVAILABLE", "reason_code": "FUNDAMENTAL_FEATURE_SEMANTICS_SOURCE_UNAVAILABLE", "detail": str(exc)}
    except Exception as exc:  # noqa: BLE001 - axis-local failure must stay non-blocking
        return {"status": "UNAVAILABLE", "reason_code": type(exc).__name__, "detail": str(exc)}
    artifact = market_wide_fundamental_feature_store.build_artifact(
        semantic_rows=semantic_rows, period_semantics_identity=semantics_artifact["artifact_identity"],
        requested_at=requested_at,
    )
    return {
        "status": "MATERIALIZED",
        "artifact": artifact,
        "source_semantics_identity": semantics_artifact["artifact_identity"],
        "financial_input_authority": authority.to_manifest(),
    }


def materialize_current_tactical_behavior_context(
    *,
    session: str,
    registry_inputs: Mapping[str, Any],
    supplementary: Mapping[str, Any],
    requested_at: str,
) -> dict[str, Any]:
    """Build the current-session ``tactical_behavior_context/v1`` from already-governed,
    exact-session inputs only: the registry's own ``watchlist_tactical_entry_classifier``
    (``registry_inputs["tactical"]``) plus ``technical_structure_context``/``tactical_setup_tags``,
    both now retained per-session by ``canonical_post_close_pipeline.py`` (rebuilt there, once,
    from the same session's already-qualified descriptive/snapshot/recovery evidence -- no
    duplicate computation happens in this module). Boundaries and leadership are optional,
    exactly as ``tactical_behavior_context.build_artifact`` already degrades them.

    A mandatory-input gap or a session mismatch against the requested Daily ``session`` is an
    explicit ``UNAVAILABLE`` status -- never a historical fallback, never raised out to the
    caller.
    """
    tactical = registry_inputs.get("tactical")
    technical_structure = supplementary.get("technical_structure")
    setup_tags = supplementary.get("tactical_setup_tags")
    if not isinstance(tactical, Mapping) or not isinstance(technical_structure, Mapping) or not isinstance(setup_tags, Mapping):
        return {
            "status": "UNAVAILABLE",
            "reason_code": "TACTICAL_BEHAVIOR_MANDATORY_INPUT_MISSING",
            "detail": {
                "tactical_available": isinstance(tactical, Mapping),
                "technical_structure_available": isinstance(technical_structure, Mapping),
                "tactical_setup_tags_available": isinstance(setup_tags, Mapping),
            },
        }
    if tactical.get("session") != session:
        return {
            "status": "UNAVAILABLE", "reason_code": "TACTICAL_SESSION_MISMATCH",
            "detail": {"expected": session, "observed": tactical.get("session")},
        }
    try:
        artifact = tactical_behavior_context.build_artifact(
            tactical=tactical, technical_structure=technical_structure, tactical_setup_tags=setup_tags,
            confirmation_invalidation_boundaries=supplementary.get("tactical_boundaries"),
            current_leadership=supplementary.get("leadership"),
            requested_at=requested_at,
        )
    except tactical_behavior_context.TacticalBehaviorContextError as exc:
        return {"status": "UNAVAILABLE", "reason_code": str(exc), "detail": None}
    except Exception as exc:  # noqa: BLE001 - axis-local failure must stay non-blocking
        return {"status": "UNAVAILABLE", "reason_code": type(exc).__name__, "detail": str(exc)}
    return {"status": "MATERIALIZED", "artifact": artifact}


def materialize_current_thesis_case_context(
    *,
    session: str,
    daily_tickers: set[str],
    financial_analysis_product_context: Mapping[str, Any] | None,
    events: Mapping[str, Any] | None,
    requested_at: str,
) -> dict[str, Any]:
    """Build the current-session ``current_thesis_case_context/v1`` over exactly
    ``daily_tickers``. Both inputs are already-resolved, already-governed current-session
    artifacts the caller has in scope (``financial_analysis_product_context`` from
    ``_financial_analysis_product_context(supplementary)``, ``events`` from
    ``registry_inputs['event_context']``) -- no additional resolution happens here. Neither
    input being present is a hard requirement: an absent axis degrades individual tickers'
    evidence, never blocks the whole context (mirrors every other optional axis here).

    Never raises out to the caller: a build-time failure is an explicit ``UNAVAILABLE`` status.
    """
    if not daily_tickers:
        return {"status": "UNAVAILABLE", "reason_code": "EMPTY_DAILY_TICKER_DENOMINATOR", "detail": None}
    try:
        artifact = current_thesis_case_context.build_artifact(
            as_of_session=session, requested_at=requested_at, daily_tickers=daily_tickers,
            financial_analysis_product_context=financial_analysis_product_context, events=events,
        )
    except current_thesis_case_context.ThesisCaseContextError as exc:
        return {"status": "UNAVAILABLE", "reason_code": str(exc), "detail": None}
    except Exception as exc:  # noqa: BLE001 - axis-local failure must stay non-blocking
        return {"status": "UNAVAILABLE", "reason_code": type(exc).__name__, "detail": str(exc)}
    return {"status": "MATERIALIZED", "artifact": artifact}


def materialize_current_investment_decision_workspace(
    *,
    session: str,
    registry_inputs: Mapping[str, Any],
    supplementary: Mapping[str, Any],
    requested_at: str,
    feature_store: Mapping[str, Any] | None = None,
    tactical_behavior: Mapping[str, Any] | None = None,
    current_research_scope: Mapping[str, Any] | None = None,
    root: Path | None = None,
    integrated_investment_decision_product: Mapping[str, Any] | None = None,
    runtime_root_override: Path | None = None,
    evaluated_valuation: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the current-session Investment Decision Workspace from already-resolved inputs.

    ``integrated_investment_decision_product`` (CURRENT_DECISION_SURFACE_CONVERGENCE_V1) is the
    exact Integrated Decision artifact the AI/current-decision delivery uses. It is the Workspace's
    single action-decision authority; without it the Workspace fails closed rather than presenting
    the legacy ``research_stance`` as an action decision.

    ``registry_inputs`` is the same dict ``daily_research_session_operations.resolve_inputs()``
    already produced for the current session (reused here, not re-read): its ``tactical`` entry
    is the exact-session ``watchlist_tactical_entry_classifier`` artifact and its ``valuation``
    entry is the exact-session ``market_wide_current_valuation`` artifact -- both required,
    both already validated against the session registry. Its optional ``event_context`` entry
    (``current_official_event_context/v1``) is preferred over the older, more stale
    ``current_corporate_event_context/v1`` file the original one-off tool used, since it is
    already the authoritative, already-loaded corporate-event input the current cockpit
    pipeline itself accepts for this same conceptual axis.

    ``feature_store``/``tactical_behavior``, when supplied, are the already-materialized
    ``market_wide_fundamental_feature_store/v1``/``tactical_behavior_context/v1`` artifacts
    (see ``materialize_current_fundamental_feature_store_context``/``materialize_current_
    tactical_behavior_context``); ``None`` means that axis is genuinely unavailable this run,
    exactly the same optional, gracefully-degrading semantics every other axis here already has.

    Raises ``CanonicalCurrentProductProjectionsError`` if the two required registry inputs are
    absent -- there is no fallback path for these; a Daily run without them has no valid
    Workspace denominator to build from.
    """
    watchlist = registry_inputs.get("tactical")
    valuation = registry_inputs.get("valuation")
    if not isinstance(watchlist, Mapping) or not isinstance(valuation, Mapping):
        raise CanonicalCurrentProductProjectionsError("WORKSPACE_REQUIRED_REGISTRY_INPUT_MISSING")

    # market_wide_fundamental_feature_store/v1's own ticker universe (drawn from the structured
    # financial-semantics corpus) need not equal -- and today does not equal -- the Daily
    # Product's own denominator (watchlist/valuation). Left unprojected, an extra feature-store
    # ticker would widen current_valuation_opportunity_integration's ticker union past what
    # financial_analysis_product_context (itself already Daily-denominator-complete) covers,
    # tripping its own zero-silent-drop invariant. Mirrors canonical_daily_financial_v2_
    # materialization.build_compact_product's established pattern: project the axis's own
    # narrower/wider engine cohort onto the Daily Product's OWN ticker denominator, never the
    # other way around. The retained on-disk Feature Store artifact keeps its full, unprojected
    # records and its own real identity -- only this transient join-time view is restricted.
    daily_tickers = set((watchlist.get("records") or {})) | set((valuation.get("records") or {}))
    projected_feature_store = _project_to_daily_tickers(feature_store, daily_tickers)
    event_context = registry_inputs.get("event_context")
    financial_analysis_product_context = _financial_analysis_product_context(supplementary)
    thesis_case_result = materialize_current_thesis_case_context(
        session=session, daily_tickers=daily_tickers,
        financial_analysis_product_context=financial_analysis_product_context, events=event_context,
        requested_at=requested_at,
    )
    thesis_case_artifact = thesis_case_result.get("artifact") if thesis_case_result.get("status") == "MATERIALIZED" else None

    opportunity_and_decision = current_valuation_opportunity_integration.build_artifacts(
        as_of_session=session,
        feature_store=projected_feature_store,
        tactical_behavior=tactical_behavior,
        watchlist=watchlist,
        valuation=valuation,
        liquidity=supplementary.get("liquidity"),
        events=event_context,
        thesis_cases=thesis_case_artifact,
        leadership=supplementary.get("leadership"),
        portfolio=None,
        financial_analysis_product_context=financial_analysis_product_context,
        financial_analysis_context=None,
        evaluated_valuation=evaluated_valuation,
        requested_at=requested_at,
    )
    del projected_feature_store
    flow_research_cohort_tickers = resolve_flow_research_cohort_tickers()
    signal_velocity_artifact = supplementary.get("signal_velocity")
    # FLOW_PRICE_CANONICAL_SOURCE_BACKFILL_AND_PRESENTATION_CORRECTIVE_V1: Flow-Price is
    # rebuilt fresh here, never resolved from the static dated artifact
    # ``supplementary.get("flow_price")`` used to point at -- see
    # ``materialize_current_flow_price_divergence_shadow``'s docstring for why that path can go
    # stale even after a live enrichment has completed and verified. ``root`` is optional only to
    # preserve existing callers/tests that build a Workspace without a filesystem root; when
    # absent, Flow-Price is simply unavailable for this call, exactly like any other optional
    # axis degrading gracefully.
    flow_price_artifact = (
        materialize_current_flow_price_divergence_shadow(
            root=Path(root), session=session, velocity_artifact=signal_velocity_artifact,
            flow_cohort_tickers=flow_research_cohort_tickers, runtime_root_override=runtime_root_override,
        )
        if root is not None else None
    )
    scenario_binding = None
    if isinstance(integrated_investment_decision_product, Mapping) and isinstance(integrated_investment_decision_product.get("records"), Mapping):
        requested = sorted(set(integrated_investment_decision_product["records"]) & set(daily_tickers))
        if requested:
            try:
                from stocklookup_core.decision.current_evidence_bound_scenario import IntegratedScenarioBindingError, bind_integrated_scenarios
                scenario_binding = bind_integrated_scenarios(
                    session=session,
                    integrated_decision=integrated_investment_decision_product,
                    tickers=requested,
                )
            except (IntegratedScenarioBindingError, ValueError, TypeError, KeyError):
                scenario_binding = None
    workspace = investment_decision_workspace_projection.build_artifacts(
        opportunity_artifact=opportunity_and_decision["opportunity_context"],
        decision_artifact=opportunity_and_decision["security_decision_context"],
        leadership=supplementary.get("leadership"),
        portfolio_research=None,
        prospective_lifecycle=None,
        requested_at=requested_at,
        current_research_scope=current_research_scope,
        signal_velocity_artifact=signal_velocity_artifact,
        flow_price_artifact=flow_price_artifact,
        flow_research_cohort_tickers=flow_research_cohort_tickers,
        integrated_decision_artifact=integrated_investment_decision_product,
        integrated_scenario_binding=scenario_binding,
    )
    del scenario_binding
    return {
        "opportunity_context": opportunity_and_decision["opportunity_context"],
        "security_decision_context": opportunity_and_decision["security_decision_context"],
        "thesis_case_context": thesis_case_result,
        "workspace": workspace,
    }


SCREEN_SNAPSHOT_RUNTIME_CURRENT = "RUNTIME_SCREEN_SNAPSHOT_PRICES_SESSION"
SCREEN_SNAPSHOT_EXACT_SESSION_RETAINED = "EXACT_SESSION_RETAINED_INPUTS"
SCREEN_SNAPSHOT_RUNTIME_STALE_FALLBACK = "RUNTIME_SCREEN_SNAPSHOT_STALE_FALLBACK"


def _snapshot_rows_session(rows: list[dict[str, Any]]) -> str | None:
    dates = {_snapshot_row_date(row) for row in rows if _snapshot_row_priced(row)}
    return next(iter(dates)) if len(dates) == 1 and "" not in dates else None


def _snapshot_row_date(row: Mapping[str, Any]) -> str:
    return screener_master_projection.price_session(_snapshot_row_raw_date(row)) or ""


def _snapshot_row_raw_date(row: Mapping[str, Any]) -> str:
    return str(row.get("date") or "").strip() or str(row.get("latest_price_date") or "").strip()


def _nonblank_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _snapshot_row_priced(row: Mapping[str, Any]) -> bool:
    import math
    if isinstance(row.get("close"), bool):
        return False
    try:
        return math.isfinite(float(row.get("close")))
    except (ValueError, TypeError, OverflowError):
        return False


def _snapshot_rows_identity(session: str, rows: list[dict[str, Any]]) -> str:
    # Identical CSV rows carry identical provenance across pre/post-runtime joins.
    by_ticker = screener_master_projection.snapshot_rows_by_ticker(rows)
    if any(None in row for row in rows):
        raise ValueError("SCREEN_SNAPSHOT_CSV_EXTRA_FIELDS")
    normalized = [{str(k): "" if v is None else str(v) for k, v in by_ticker[ticker].items()}
                  for ticker in sorted(by_ticker)]
    payload = json.dumps({"session": session, "rows": normalized}, sort_keys=True, separators=(",", ":"))
    return "canonical_screen_snapshot:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def resolve_current_screen_snapshot_rows(
    *, root: Path, session: str, snapshot_path: Path, registry_inputs: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], str, dict[str, Any]]:
    """Screen-snapshot rows that price ``session`` (L9 one-session-lag corrective).

    Daily Producer runs before the runtime release writes this session's
    ``screen_snapshot.csv``, so the runtime file still holds the previous session and the
    sealed Screener used to show the D-1 close for every ticker.  Order:

    1. the runtime file, when it already prices ``session`` (post-handoff re-join, replays);
    2. the same derivation the runtime release uses
       (``canonical_dashboard_runtime_release.exact_session_snapshot_rows``) over this
       session's registry inputs and a bounded read of the exact-session snapshot --
       byte-identical to the CSV the release writes moments later;
    3. the stale runtime file (fail-soft): rows keep their own dates, so cards are marked
       ``STALE_BUT_RESEARCH_USABLE`` and ``price_freshness`` reports the lag.
    """
    runtime_rows: list[dict[str, Any]] = []
    runtime_identity = None
    if Path(snapshot_path).is_file():
        try:
            runtime_rows = screener_master_projection.load_screen_snapshot_rows(Path(snapshot_path))
            runtime_identity = _snapshot_rows_identity(session, runtime_rows)
        except (OSError, ValueError, csv.Error):
            runtime_rows = []
    runtime_session = _snapshot_rows_session(runtime_rows) if runtime_rows else None
    runtime_date_fields = [str(row.get(key) or "").strip() for row in runtime_rows
                           for key in ("date", "latest_price_date", "reference_market_date")
                           if str(row.get(key) or "").strip()]
    invalid_or_future = any(not screener_master_projection.price_session(value)
                            or screener_master_projection.price_session(value) > session
                            for value in runtime_date_fields)
    if runtime_rows and runtime_session == session and not invalid_or_future:
        return runtime_rows, runtime_identity, {"status": SCREEN_SNAPSHOT_RUNTIME_CURRENT, "snapshot_session": runtime_session}
    try:
        import stocklookup_core.decision.canonical_dashboard_runtime_release as runtime_release
        from stocklookup_core.evidence.session_registry import load_registry

        entries = ((load_registry(root).get("sessions") or {}).get(session) or {})
        entry = entries.get("descriptive") or {}
        descriptive, tactical, official = (registry_inputs.get(name) for name in ("descriptive", "tactical", "official_universe"))
        if not _nonblank_string(entry.get("path")) or not all(isinstance(value, Mapping) for value in (descriptive, tactical, official)):
            raise ValueError("EXACT_SESSION_SNAPSHOT_INPUTS_UNAVAILABLE")
        for name, source in (("descriptive", descriptive), ("tactical", tactical), ("official_universe", official)):
            expected = (entries.get(name) or {}).get("artifact_identity")
            if not _nonblank_string(expected) or not _nonblank_string(source.get("artifact_identity")) or source.get("artifact_identity") != expected or (
                    name != "official_universe" and source.get("session") != session):
                raise ValueError(f"EXACT_SESSION_SNAPSHOT_{name.upper()}_BINDING_MISMATCH")
        exact = runtime_release.resolve_exact_session_observations(root, session, Path(root) / entry["path"])
        if not _nonblank_string(exact.get("snapshot_identity")):
            raise ValueError("EXACT_SESSION_SNAPSHOT_IDENTITY_MISSING")
        rows, live_rows = runtime_release.exact_session_snapshot_rows(
            session, descriptive=descriptive, tactical=tactical, official_universe=official, exact_snapshot=exact,
            destination_listing=runtime_release.scheduled_destination_listing(Path(root), session),
        )
        if not live_rows:
            raise ValueError("NO_EXACT_SESSION_RUNTIME_ROWS")
        csv_rows = runtime_release.exact_session_snapshot_csv_rows(rows)
        return (csv_rows, _snapshot_rows_identity(session, csv_rows),
                {"status": SCREEN_SNAPSHOT_EXACT_SESSION_RETAINED, "snapshot_session": session,
                 "previous_runtime_snapshot_session": runtime_session})
    except Exception as exc:  # noqa: BLE001 - fail-soft: stale rows stay explicitly labelled
        # A future/invalid-dated file cannot provide an earlier universe subset.
        # Preserve the whole eligible snapshot denominator; undated prices become
        # explicitly unavailable in _price_view instead of silently dropping rows.
        priced_dates = [_snapshot_row_date(row) for row in runtime_rows
                        if _snapshot_row_priced(row) and _snapshot_row_date(row)]
        if invalid_or_future or not priced_dates:
            raise ValueError("NO_TEMPORALLY_ELIGIBLE_SCREEN_SNAPSHOT") from exc
        runtime_session = max(priced_dates)
        print(f"[current-product-projections] WARNING screener price snapshot lags session {session}: "
              f"runtime screen_snapshot.csv prices {runtime_session}; exact-session rebuild unavailable "
              f"({type(exc).__name__}: {exc})", flush=True)
        return runtime_rows, _snapshot_rows_identity(session, runtime_rows), {
            "status": SCREEN_SNAPSHOT_RUNTIME_STALE_FALLBACK, "snapshot_session": runtime_session,
            "reason": f"{type(exc).__name__}:{exc}",
        }


def materialize_current_screener_master_projection(
    *,
    session: str,
    root: Path,
    snapshot_path: Path,
    workspace: Mapping[str, Any],
    registry_inputs: Mapping[str, Any],
    supplementary: Mapping[str, Any],
    requested_at: str,
    current_research_scope: Mapping[str, Any] | None = None,
    snapshot_rows: list[dict[str, Any]] | None = None,
    snapshot_identity: str | None = None,
) -> dict[str, Any]:
    """Build the current-session Screener Master Projection from the canonical exact-session
    screen snapshot plus the current Workspace just materialized. ``as_of_session`` is always
    passed explicitly (never derived from the snapshot's own rows); a snapshot that does not
    price that session is kept, but every such row is marked ``STALE_BUT_RESEARCH_USABLE`` and
    the artifact's top-level ``price_freshness`` reports the lag (L9 freshness assertion).
    ``snapshot_rows`` (from :func:`resolve_current_screen_snapshot_rows`) overrides the file."""
    if snapshot_rows is None:
        snapshot_rows = screener_master_projection.load_screen_snapshot_rows(snapshot_path)
        snapshot_identity = None
    industry_path = root / VCI_INDUSTRY_SNAPSHOT_RELATIVE
    industry_by_ticker = (
        screener_master_projection.load_vci_industry_labels(industry_path) if industry_path.is_file() else {}
    )
    return screener_master_projection.build_projection(
        snapshot_rows=snapshot_rows,
        requested_at=requested_at,
        as_of_session=session,
        snapshot_identity=snapshot_identity or f"canonical_screen_snapshot:{snapshot_path.name}",
        workspace=workspace,
        financial_v2=_financial_analysis_product_context(supplementary),
        industry_by_ticker=industry_by_ticker,
        official_universe=registry_inputs.get("official_universe"),
        current_research_scope=current_research_scope,
    )


def materialize_and_write_current_product_projections(
    *,
    root: Path,
    session: str,
    operation_dir: Path,
    registry_inputs: Mapping[str, Any],
    requested_at: str,
    runtime_root_override: Path | None = None,
    integrated_investment_decision_product: Mapping[str, Any] | None = None,
    current_corporate_knowledge_overlay: Mapping[str, Any] | None = None,
    evaluated_valuation: Mapping[str, Any] | None = None,
    market_close_intelligence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Top-level entry point: materialize both current products and write them into
    ``operation_dir`` (the same Daily Research Session Operation directory
    ``dashboard_release_publisher.py`` already reads ``current_decision_cockpit_projection.json``
    from), alongside a small manifest recording what happened.

    Never raises. A missing required input, an inconsistent lineage, or any other failure is
    reported as ``status: SKIPPED`` with a reason code -- core Daily, the decision cockpit, and
    AI handoff must never be blocked by this optional current-product step, exactly like
    ``canonical_daily_operation.py``'s own macro-refresh step.

    ``runtime_root_override`` is the release's explicitly selected runtime root; when supplied it
    governs EVERY runtime-data read here (the exact-session screen snapshot and the foreign-flow
    VALUE store), never a Producer-local fallback (M1_LIVE_ACCEPTANCE_CORRECTIVE_V1).
    """
    root = Path(root)
    operation_dir = Path(operation_dir)
    try:
        # Periodic semantics loading is independent of Daily supplementary
        # universes. Finish and release its source rows before loading those.
        feature_store_result = materialize_current_fundamental_feature_store_context(
            root=root, requested_at=requested_at,
        )
        supplementary = resolve_supplementary_inputs(root, session)
        supplementary.update(resolve_velocity_and_flow_price_inputs(root, session))
        current_research_scope = resolve_current_research_official_universe_scope(root, session)
        tactical_behavior_result = materialize_current_tactical_behavior_context(
            session=session, registry_inputs=registry_inputs, supplementary=supplementary,
            requested_at=requested_at,
        )
        feature_store_artifact = (
            feature_store_result.get("artifact") if feature_store_result.get("status") == "MATERIALIZED" else None
        )
        tactical_behavior_artifact = (
            tactical_behavior_result.get("artifact") if tactical_behavior_result.get("status") == "MATERIALIZED" else None
        )
        workspace_bundle = materialize_current_investment_decision_workspace(
            session=session, registry_inputs=registry_inputs, supplementary=supplementary,
            requested_at=requested_at, feature_store=feature_store_artifact,
            tactical_behavior=tactical_behavior_artifact, current_research_scope=current_research_scope,
            root=root, integrated_investment_decision_product=integrated_investment_decision_product,
            runtime_root_override=runtime_root_override,
            evaluated_valuation=evaluated_valuation,
        )
        workspace = workspace_bundle.pop("workspace")
        if current_corporate_knowledge_overlay is not None:
            from stocklookup_core.decision.corporate_currency_rollforward import current_product_projection
            workspace = current_product_projection(workspace, current_corporate_knowledge_overlay, copy_product=False)
        snapshot_root = Path(runtime_root_override) if runtime_root_override is not None else runtime_root(root)
        snapshot_path = snapshot_root / "screen_snapshot.csv"
        snapshot_rows = None
        try:
            snapshot_rows, snapshot_identity, snapshot_resolution = resolve_current_screen_snapshot_rows(
                root=root, session=session, snapshot_path=snapshot_path, registry_inputs=registry_inputs,
            )
            screener_master = materialize_current_screener_master_projection(
                session=session, root=root, snapshot_path=snapshot_path, workspace=workspace,
                registry_inputs=registry_inputs, supplementary=supplementary, requested_at=requested_at,
                current_research_scope=current_research_scope,
                snapshot_rows=snapshot_rows, snapshot_identity=snapshot_identity,
            )
            del snapshot_rows
        except Exception as exc:  # noqa: BLE001 - preserve the independently built Workspace
            screener_master = None
            snapshot_resolution = {"status": "SKIPPED", "reason_code": type(exc).__name__, "detail": str(exc)}
        finally:
            snapshot_rows = None
    except Exception as exc:  # noqa: BLE001 - this step must never block core Daily
        return {
            "status": "SKIPPED",
            "reason_code": type(exc).__name__,
            "detail": str(exc),
            "contract_version": CONTRACT_VERSION,
        }

    # Projection consumers have finished. Retain only the small availability
    # summary and the optional case artifact, not supplementary universes or
    # intermediate opportunity/decision graphs while serializing the Workspace.
    supplementary_available = {name: value is not None for name, value in supplementary.items()}
    thesis_case_result = workspace_bundle.get("thesis_case_context") or {}
    del supplementary, workspace_bundle
    if screener_master is None:
        existing_optional = [str(operation_dir / name) for name in (
            SCREENER_MASTER_JSON_FILENAME, SCREENER_MASTER_JS_FILENAME,
            HOME_SUMMARY_JSON_FILENAME, HOME_SUMMARY_JS_FILENAME,
        ) if (operation_dir / name).exists() or (operation_dir / name).is_symlink()]
        if existing_optional:
            # Operation artifacts may already be bound by a sealed Producer run.
            # Never delete or mix them with a newly written independent Workspace.
            # The caller records this refusal in its Producer projection manifest;
            # release requires MATERIALIZED and cannot adopt these preserved files.
            return {
                "status": "SKIPPED", "contract_version": CONTRACT_VERSION, "session": session,
                "reason_code": "CURRENT_PRODUCT_EXISTING_OPTIONAL_OUTPUT_CONFLICT",
                "preserved_existing_paths": existing_optional,
                "workspace": {"status": "NOT_WRITTEN", "reason_code": "EXISTING_OPERATION_OUTPUTS_PRESERVED"},
                "screener_master_projection": snapshot_resolution,
                "dashboard_home_summary": {"status": "SKIPPED", "reason_code": "CURRENT_SCREENER_UNAVAILABLE"},
            }
    operation_dir.mkdir(parents=True, exist_ok=True)
    evaluated_valuation_copy = None
    if evaluated_valuation is not None:
        evaluated_valuation_copy = _write_evaluated_valuation_copy(
            operation_dir / current_valuation_opportunity_integration.EVALUATED_VALUATION_PRODUCT_COPY,
            evaluated_valuation,
            primary=_evaluated_valuation_primary(root, session),
        )
    workspace_path = operation_dir / WORKSPACE_ARTIFACT_FILENAME
    screener_json_path = operation_dir / SCREENER_MASTER_JSON_FILENAME
    screener_js_path = operation_dir / SCREENER_MASTER_JS_FILENAME
    _write_workspace_json(workspace_path, workspace)
    if screener_master is not None:
        atomic_write_json(screener_json_path, screener_master)
        atomic_write_file(screener_js_path, screener_master_projection.js_fallback(screener_master), encoding="utf-8", newline="\n")

    # Presentation-only Home summary, derived purely from the Screener Master Projection
    # just written above -- a small aggregate re-derivation, no new analytical authority
    # (see dashboard_home_summary.py). Its own try/except keeps a bug in this newer,
    # additive step from invalidating the already-written, already-working Workspace/
    # Screener artifacts above -- same "never block core Daily" posture as feature_store/
    # tactical_behavior/thesis_cases below, just scoped to this one additive axis instead
    # of the whole current-product-projections step.
    home_summary_status: dict[str, Any]
    try:
        if screener_master is None:
            raise ValueError("CURRENT_SCREENER_UNAVAILABLE")
        home_summary = dashboard_home_summary.build_home_summary(screener_master, requested_at=requested_at)
        try:
            from stocklookup_core.decision.workspace_public_read_model import build_public_read_model
            workspace_index, _ = build_public_read_model(workspace)
            home_summary = dashboard_home_summary.with_notable_cards(home_summary, workspace_index)
        except (ValueError, TypeError, KeyError):
            # The optional card shortcut must not suppress the existing Home summary.
            pass
        try:
            if market_close_intelligence is not None:
                home_summary = dashboard_home_summary.with_market_close(home_summary, market_close_intelligence)
        except (ValueError, TypeError, KeyError):
            # The optional close brief must not suppress the existing Home summary.
            pass
        home_summary_json_path = operation_dir / HOME_SUMMARY_JSON_FILENAME
        home_summary_js_path = operation_dir / HOME_SUMMARY_JS_FILENAME
        atomic_write_json(home_summary_json_path, home_summary)
        atomic_write_file(
            home_summary_js_path, dashboard_home_summary.js_fallback(home_summary),
            encoding="utf-8", newline="\n",
        )
        home_summary_status = {
            "status": "MATERIALIZED",
            "json_path": str(home_summary_json_path),
            "js_path": str(home_summary_js_path),
            "as_of_session": home_summary.get("as_of_session"),
            "artifact_identity": home_summary.get("artifact_identity"),
            "source_artifact_identity": home_summary.get("source_artifact_identity"),
            "denominator": home_summary.get("denominator"),
        }
    except Exception as exc:  # noqa: BLE001 - additive/optional axis, must never block core Daily
        home_summary_status = {
            "status": "SKIPPED",
            "reason_code": type(exc).__name__,
            "detail": str(exc),
            "preserved_existing_paths": [str(operation_dir / name) for name in (
                HOME_SUMMARY_JSON_FILENAME, HOME_SUMMARY_JS_FILENAME,
            ) if (operation_dir / name).exists()],
        }

    workspace_summary_meta = {
        "path": str(workspace_path),
        "as_of_session": workspace.get("as_of_session"),
        "artifact_identity": workspace.get("artifact_identity"),
        "ticker_denominator": (workspace.get("coverage") or {}).get("ticker_denominator"),
        "source_artifacts": dict(workspace.get("source_artifacts") or {}),
    }
    screener_summary_meta = {
        "json_path": str(screener_json_path),
        "js_path": str(screener_js_path),
        "as_of_session": screener_master.get("as_of_session"),
        "artifact_identity": screener_master.get("artifact_identity"),
        "denominator": screener_master.get("denominator"),
        "price_freshness": screener_master.get("price_freshness"),
        "screen_snapshot_resolution": snapshot_resolution,
    } if screener_master is not None else snapshot_resolution
    del workspace, screener_master
    gc.collect()

    fundamental_feature_store_status: dict[str, Any] = {"status": feature_store_result.get("status")}
    if feature_store_artifact is not None:
        # Preserve the Feature Store's own scalable summary/records-payload representation
        # (mirrors tools/run_market_wide_fundamental_feature_store_v1.py) rather than writing one
        # enormous inline JSON file -- the in-memory ``feature_store_artifact`` used above for the
        # opportunity/decision join keeps its own full ``records``-inclusive identity untouched.
        summary = dict(feature_store_artifact)
        records = summary.pop("records")
        records_path = operation_dir / FEATURE_STORE_RECORDS_FILENAME
        digest = hashlib.sha256()
        with gzip.open(records_path, "wt", encoding="utf-8", newline="\n") as handle:
            for ticker in sorted(records):
                line = json.dumps(records[ticker], ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
                digest.update(line.encode("utf-8"))
                handle.write(line)
        summary["records_payload"] = {
            "path": FEATURE_STORE_RECORDS_FILENAME, "record_count": len(records),
            "canonical_jsonl_sha256": digest.hexdigest(),
        }
        summary.update(market_wide_fundamental_feature_store.content_identity(summary))
        atomic_write_json(operation_dir / FEATURE_STORE_ARTIFACT_FILENAME, summary)
        fundamental_feature_store_status.update({
            "artifact_identity": feature_store_artifact.get("artifact_identity"),
            "retained_summary_identity": summary.get("artifact_identity"),
            "input_period_semantics_identity": feature_store_artifact.get("input_period_semantics_identity"),
            "ticker_denominator": (feature_store_artifact.get("coverage") or {}).get("ticker_denominator"),
        })
    else:
        fundamental_feature_store_status["reason_code"] = feature_store_result.get("reason_code")

    tactical_behavior_status: dict[str, Any] = {"status": tactical_behavior_result.get("status")}
    if tactical_behavior_artifact is not None:
        atomic_write_json(operation_dir / TACTICAL_BEHAVIOR_ARTIFACT_FILENAME, tactical_behavior_artifact)
        tactical_behavior_status.update({
            "artifact_identity": tactical_behavior_artifact.get("artifact_identity"),
            "session": tactical_behavior_artifact.get("session"),
            "candidate_count": (tactical_behavior_artifact.get("coverage") or {}).get("candidate_count"),
        })
    else:
        tactical_behavior_status["reason_code"] = tactical_behavior_result.get("reason_code")

    thesis_case_artifact = thesis_case_result.get("artifact") if thesis_case_result.get("status") == "MATERIALIZED" else None
    thesis_case_status: dict[str, Any] = {"status": thesis_case_result.get("status")}
    if thesis_case_artifact is not None:
        atomic_write_json(operation_dir / THESIS_CASE_CONTEXT_ARTIFACT_FILENAME, thesis_case_artifact)
        thesis_case_status.update({
            "artifact_identity": thesis_case_artifact.get("artifact_identity"),
            "as_of_session": thesis_case_artifact.get("as_of_session"),
            "ticker_denominator": thesis_case_artifact.get("denominator"),
            "tickers_with_ge_1_eligible_case": (thesis_case_artifact.get("coverage") or {}).get("tickers_with_ge_1_eligible_case"),
        })
    else:
        thesis_case_status["reason_code"] = thesis_case_result.get("reason_code")

    current_research_official_universe_scope_status: dict[str, Any] = (
        {
            "status": "RESOLVED",
            "disposition": current_research_scope.get("disposition"),
            "temporally_eligible": current_research_scope.get("temporally_eligible"),
            "source_reference_ticker_count": current_research_scope.get("source_reference_ticker_count"),
            "current_research_scope_ticker_count": current_research_scope.get("current_research_scope_ticker_count"),
            "official_snapshot_observed_at": current_research_scope.get("official_snapshot_observed_at"),
        }
        if current_research_scope is not None
        else {"status": "UNAVAILABLE", "reason_code": "PINNED_OFFICIAL_UNIVERSE_EVIDENCE_ABSENT_OR_UNRESOLVABLE"}
    )

    context_axis_status = unavailable_recurring_context_axes()
    unavailable_optional_axes = list(context_axis_status)
    if feature_store_artifact is None:
        unavailable_optional_axes.append("feature_store")
    if tactical_behavior_artifact is None:
        unavailable_optional_axes.append("tactical_behavior")
    if thesis_case_artifact is None:
        unavailable_optional_axes.append("thesis_cases")
    if home_summary_status.get("status") != "MATERIALIZED":
        unavailable_optional_axes.append("dashboard_home_summary")
    if screener_summary_meta.get("status") == "SKIPPED":
        unavailable_optional_axes.append("screener_master_projection")

    return {
        "status": "MATERIALIZED",
        "contract_version": CONTRACT_VERSION,
        "session": session,
        "workspace": workspace_summary_meta,
        "screener_master_projection": screener_summary_meta,
        "dashboard_home_summary": home_summary_status,
        "fundamental_feature_store": fundamental_feature_store_status,
        "tactical_behavior_context": tactical_behavior_status,
        "thesis_case_context": thesis_case_status,
        "current_research_official_universe_scope": current_research_official_universe_scope_status,
        "context_axes": context_axis_status,
        "supplementary_inputs_available": supplementary_available,
        "unavailable_optional_axes": sorted(unavailable_optional_axes),
        "evaluated_valuation_copy": evaluated_valuation_copy,
    }
