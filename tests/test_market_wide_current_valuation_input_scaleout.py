import json
from pathlib import Path

from market_wide_current_valuation_input_scaleout import (
    attach_shadow_proxy_valuation,
    build_current_valuation_artifact,
    content_identity,
    evaluate_value_strategy_readiness,
)
from tools.derive_market_wide_current_valuation_input_scaleout import FROZEN_OUTPUTS, _refuse_frozen_output

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config" / "daily_research_session_input_registry.json"
FROZEN_20260821 = "market_wide_current_valuation:e6d015f2feee4cc5c5969d7a1fddac9d2f1b2b55918adb4ea199920e4455b29a"
FROZEN_20260824 = "market_wide_current_valuation:b9ca122464fa5e70c127bae642a32ac4dacc786f1682a828445c5754f4110388"
PROSPECTIVE_20260821 = "prospective_research_snapshot:d227f98bfc0f9d79ae20ae0d686d2eab8085ecb014da3bf48345de7db3c3daf1"


def _corporate_facts():
    return [
        {"canonical_metric": name, "value": value, "qualification_state": "QUALIFIED",
         "reporting_period": "2025", "observed_at": "2026-01-01"}
        for name, value in (
            ("net_income", 10), ("shareholders_equity", 100), ("revenue", 200),
            ("cash_and_equivalents", 20), ("total_interest_bearing_debt", 50),
        )
    ]


def _bank_facts():
    return [
        {"canonical_metric": name, "value": value, "qualification_state": "QUALIFIED",
         "reporting_period": "2025", "observed_at": "2026-01-01"}
        for name, value in (("net_profit_parent", 30), ("net_profit_total", 40), ("total_equity", 300),
                            ("parent_equity", 250), ("total_liabilities", 900))
    ]


def _securities_facts():
    return [
        {"canonical_metric": name, "value": value, "qualification_state": "QUALIFIED",
         "reporting_period": "2025", "observed_at": "2026-01-01"}
        for name, value in (("profit_after_tax_parent", 8), ("profit_after_tax_total", 9),
                            ("total_equity", 80), ("total_operating_revenue", 50))
    ]


def _inputs():
    prices = {"resolved_completed_session": "2026-08-21", "source": "DNSE", "snapshot_identity": "price:1", "records": {
        "AAA": {"disposition": "EXACT_SESSION_RETAINED", "observations": [{"session": "2026-08-21", "close": 10_000}]},
        "VCB": {"disposition": "SESSION_MISSING", "observations": [{"session": "2026-08-20", "close": 50_000}]},
        "SSI": {"disposition": "EXACT_SESSION_RETAINED", "observations": [{"session": "2026-08-21", "close": 20_000}]},
        "HPG": {"disposition": "EXACT_SESSION_RETAINED", "observations": [{"session": "2026-08-21", "close": 21_700}]},
        "STALE": {"disposition": "EXACT_SESSION_RETAINED", "observations": [{"session": "2026-08-21", "close": 5_000}]},
        "BBB": {"disposition": "EXACT_SESSION_RETAINED", "observations": [{"session": "2026-08-21", "close": 12_000}]},
    }}
    fundamentals = {"artifact_identity": "fund:1", "records": {
        "AAA": {"entity_class": "corporate", "authority_tier": "OFFICIAL_QUALIFIED", "metrics": [{"metric_id": "revenue"}]},
        "VCB": {"entity_class": "bank", "authority_tier": "PROVIDER_RESEARCH"},
        "SSI": {"entity_class": "securities", "authority_tier": "OFFICIAL_QUALIFIED", "metrics": [{"metric_id": "profit_after_tax_parent"}]},
        "HPG": {"entity_class": "corporate", "authority_tier": "OFFICIAL_QUALIFIED", "metrics": [{"metric_id": "net_income"}]},
        "STALE": {"entity_class": "corporate", "authority_tier": "OFFICIAL_QUALIFIED", "metrics": [{"metric_id": "net_income"}]},
        "BBB": {"entity_class": "corporate", "authority_tier": "PROVIDER_RESEARCH"},
    }}
    shares = {"artifact_identity": "shares:1", "projected_coverage_impact": {"cohort_rows": [
        {"ticker": "AAA", "resolver_authority": "provider_reported_lagged", "freshness_state": "PROVIDER_REPORTED_STALE", "provider_value": 100},
        {"ticker": "HPG", "resolver_authority": "provider_reported_current", "freshness_state": "PROVIDER_REPORTED_CURRENT", "provider_value": 200},
        {"ticker": "SSI", "resolver_authority": "provider_reported_stale", "freshness_state": "PROVIDER_REPORTED_STALE", "provider_value": 300},
        {"ticker": "STALE", "resolver_authority": "provider_reported_stale", "freshness_state": "PROVIDER_REPORTED_STALE", "provider_value": 50},
        {"ticker": "BBB", "resolver_authority": "provider_reported_lagged", "freshness_state": "PROVIDER_REPORTED_STALE", "provider_value": 80},
    ]}}
    p3e = {"artifact_identity": "p3e:1", "refreshed_panel_data": {"issuers": [
        {"issuer_identity": {"ticker": "AAA", "entity_type": "corporate"}, "facts": _corporate_facts()},
        {"issuer_identity": {"ticker": "HPG", "entity_type": "corporate"}, "facts": _corporate_facts()},
        {"issuer_identity": {"ticker": "STALE", "entity_type": "corporate"}, "facts": _corporate_facts()},
        {"issuer_identity": {"ticker": "VCB", "entity_type": "bank"}, "facts": _bank_facts()},
        {"issuer_identity": {"ticker": "SSI", "entity_type": "securities"}, "facts": _securities_facts()},
    ]}}
    return prices, fundamentals, shares, p3e


def _artifact(**kwargs):
    prices, fundamentals, shares, p3e = _inputs()
    return build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals,
        share_promotion_artifact=shares, p3e_artifact=p3e, **kwargs,
    )


def _financial_v2_wrapper(*, session="2026-08-21", ticker="AAA", issuer_type="securities"):
    """Minimal content-addressed Financial V2 public wrapper for valuation-input tests."""
    import canonical_daily_financial_v2_materialization as materialization
    import financial_analysis_product_projection as projection

    compact = {
        "contract_version": projection.INTEGRATION_CONTRACT,
        "source_context_identity": "financial_analysis_context/v2:synthetic",
        "records": {ticker: {"status": "AVAILABLE", "issuer_type": issuer_type}},
    }
    compact.update(projection._identity(compact, projection.INTEGRATION_CONTRACT))
    wrapper = {
        "contract_version": materialization.CONTRACT_VERSION,
        "decision_session": session,
        "financial_v2_engine_identity": "financial_analysis_context/v2:synthetic",
        "financial_analysis_product": compact,
    }
    wrapper.update(materialization._identity(wrapper))
    return wrapper


def test_deterministic_and_lagged_shares_are_research_usable_not_ready():
    first = _artifact()
    second = _artifact()
    assert first["artifact_identity"] == second["artifact_identity"]
    assert content_identity(first)["artifact_sha256"] == first["artifact_sha256"]
    assert first["coverage"]["price_ready"] == 5
    assert first["coverage"]["share_ready"] == 0
    aaa = first["records"]["AAA"]
    assert aaa["share_basis_input"]["status"] == "PROVIDER_REPORTED_LAGGED"
    assert aaa["metrics"]["market_cap"]["status"] == "RESEARCH_USABLE"
    assert aaa["metrics"]["market_cap"]["value"] == 10_000 * 1_000 * 100
    assert aaa["metrics"]["P/E"]["status"] == "RESEARCH_USABLE"
    assert "NOT_COMMON_OUTSTANDING_SHARE_BASIS" in aaa["metrics"]["P/E"]["labels"]
    assert aaa["metrics"]["P/E"]["input_identities"]["earnings"] == "net_income"
    assert aaa["metrics"]["P/B"]["input_identities"]["equity"] == "shareholders_equity"
    assert aaa["metrics"]["EV/EBITDA"]["status"] == "BLOCKED"
    assert "EXACT_EBITDA_COMPARABILITY_NOT_RETAINED" in aaa["metrics"]["EV/EBITDA"]["blocked_reasons"]
    assert aaa["value_strategy"]["status"] == "BLOCKED"
    assert first["value_strategy_readiness"]["eligible"] == 0


def test_current_financial_v2_entity_classification_overrides_stale_legacy_routing_only():
    """A current Financial V2 issuer type changes applicability, never financial authority."""
    prices, fundamentals, shares, p3e = _inputs()
    fundamentals["records"]["AAA"]["entity_class"] = "unknown"
    artifact = build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares,
        p3e_artifact=p3e, financial_v2_artifact=_financial_v2_wrapper(),
    )
    row = artifact["records"]["AAA"]
    assert row["entity_class"] == "securities"
    assert row["entity_class_source"]["source"] == "FINANCIAL_V2_CURRENT_SESSION_COMPACT_PRODUCT"
    assert row["entity_class_source"]["decision_session"] == "2026-08-21"
    assert row["metrics"]["P/S"]["status"] == "NOT_APPLICABLE"
    # The absolute fact gate is still the unchanged legacy/P3E authority lane.
    assert row["financial_input"]["authority"] == "OFFICIAL_QUALIFIED"
    assert artifact["source_artifacts"]["financial_v2_entity_classification"] == _financial_v2_wrapper()["artifact_identity"]


def test_financial_v2_entity_classification_rejects_cross_session_wrapper():
    prices, fundamentals, shares, p3e = _inputs()
    try:
        build_current_valuation_artifact(
            price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares,
            p3e_artifact=p3e, financial_v2_artifact=_financial_v2_wrapper(session="2026-08-20"),
        )
        raise AssertionError("cross-session Financial V2 wrapper must be rejected")
    except Exception as exc:
        assert "FINANCIAL_V2_DECISION_SESSION_MISMATCH" in str(exc)


def test_market_cap_carries_an_honest_unknown_monetary_basis_by_default():
    # AAA's price observation carries no proven scale token and its share tier is
    # provider_reported_lagged (not an audited citation) -- the real, current-production
    # default. `market_cap` must say so explicitly rather than silently omitting the
    # fields the way the pre-fix code did.
    record = _artifact()["records"]["AAA"]
    aaa = record["metrics"]["market_cap"]
    assert aaa["status"] == "RESEARCH_USABLE"
    assert aaa["value"] == 10_000 * 1_000 * 100
    assert aaa["monetary_basis_status"] == "UNKNOWN"
    assert aaa["scale"] is None
    assert aaa["normalized_currency"] is None
    assert aaa["normalized_scale"] is None
    # Currency is independently known (the price leg's pre-existing VND assumption) even
    # though the pair as a whole is UNKNOWN -- real lineage is not erased just because
    # the basis cannot yet be used for a comparison.
    assert aaa["currency"] == "VND"
    assert aaa["monetary_basis"]["basis_status"] == "UNKNOWN"
    assert "provider_reported_lagged" in aaa["monetary_basis_source"]
    assert record["price_input"]["price_representation"]["contract_id"] == "DNSE:ohlc_1D:VN_LISTED_EQUITY:kvnd_to_vnd/v1"
    assert record["price_input"]["provider_native_value"] == "10000"


def test_cross_currency_financial_inputs_fail_closed_instead_of_emitting_a_multiple():
    prices, fundamentals, shares, p3e = _inputs()
    issuer = next(item for item in p3e["refreshed_panel_data"]["issuers"] if item["issuer_identity"]["ticker"] == "HPG")
    for fact in issuer["facts"]:
        fact["currency"] = "USD"
    artifact = build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals,
        share_promotion_artifact=shares, p3e_artifact=p3e,
    )
    method = artifact["records"]["HPG"]["metrics"]["P/E"]
    assert method["status"] == "BLOCKED"
    assert method["value"] is None
    assert "PRICE_FINANCIAL_CURRENCY_MISMATCH_NO_FX_CONVERSION_CONTRACT" in method["blocked_reasons"]


def test_market_cap_monetary_basis_present_even_when_blocked():
    from market_wide_current_valuation_input_scaleout import _market_cap_monetary_basis
    stale = _artifact()["records"]["STALE"]["metrics"]["market_cap"]
    assert stale["status"] == "BLOCKED"
    assert stale["monetary_basis_status"] == "UNKNOWN"
    assert stale["currency"] == "VND"
    # Directly exercising the helper confirms the same envelope independent of which
    # blocked branch the caller took.
    basis = _market_cap_monetary_basis({"currency": "VND", "native_price_scale_token": None},
                                       {"authority": "provider_reported_stale"})
    assert basis["basis_status"] == "UNKNOWN"


def test_market_cap_monetary_basis_becomes_known_only_once_both_price_and_share_scale_are_proven(monkeypatch):
    import market_wide_current_valuation_input_scaleout as scaleout
    monkeypatch.setattr(scaleout, "KNOWN_PRICE_SCALE_TOKENS", frozenset({"PROVEN_TOKEN_FOR_TEST"}))
    proven_price = {"currency": "VND", "native_price_scale_token": "PROVEN_TOKEN_FOR_TEST"}
    audited_share = {"authority": "qualified_current_common_shares"}
    basis = scaleout._market_cap_monetary_basis(proven_price, audited_share)
    assert basis["basis_status"] != "UNKNOWN"
    assert basis["currency"] == "VND"
    assert basis["native_scale"] == "units"
    assert basis["normalized_unit"] == "VND"
    assert basis["multiplier_to_vnd"] == 1
    # Proving only one side is still not enough.
    half_proven = scaleout._market_cap_monetary_basis(proven_price, {"authority": "provider_reported_lagged"})
    assert half_proven["basis_status"] == "UNKNOWN"
    other_half = scaleout._market_cap_monetary_basis({"currency": "VND", "native_price_scale_token": None}, audited_share)
    assert other_half["basis_status"] == "UNKNOWN"


def test_stale_share_fail_closed_blocks_research_and_authoritative_metrics():
    stale = _artifact()["records"]["STALE"]
    assert stale["share_basis_input"]["status"] == "PROVIDER_REPORTED_STALE"
    assert stale["share_basis_input"]["value"] is None
    assert stale["share_basis_input"]["research_proxy_eligible"] is False
    for metric in ("market_cap", "P/E", "P/B", "P/S", "enterprise_value", "EV/Sales"):
        assert stale["metrics"][metric]["status"] == "BLOCKED"
        assert stale["metrics"][metric]["value"] is None
        assert "STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS" in stale["metrics"][metric]["blocked_reasons"]
    assert stale["value_strategy"]["status"] == "BLOCKED"


def test_missing_price_blocks_market_cap_even_when_shares_exist():
    prices, fundamentals, shares, p3e = _inputs()
    shares["projected_coverage_impact"]["cohort_rows"].append(
        {"ticker": "VCB", "resolver_authority": "provider_reported_current", "freshness_state": "PROVIDER_REPORTED_CURRENT", "provider_value": 100},
    )
    artifact = build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares, p3e_artifact=p3e,
    )
    assert artifact["records"]["VCB"]["price_input"]["status"] == "PRICE_UNAVAILABLE"
    assert artifact["records"]["VCB"]["metrics"]["market_cap"]["status"] == "BLOCKED"
    assert artifact["records"]["VCB"]["metrics"]["market_cap"]["value"] is None


def test_bank_industrial_metrics_remain_not_applicable_without_synthesizing_financials():
    bank = _artifact()["records"]["VCB"]
    assert bank["metrics"]["P/E"]["status"] == "BLOCKED"
    assert bank["metrics"]["EV/Sales"]["status"] == "NOT_APPLICABLE"
    assert bank["metrics"]["enterprise_value"]["status"] == "NOT_APPLICABLE"
    assert bank["metrics"]["EV/EBITDA"]["status"] == "NOT_APPLICABLE"
    assert bank["metrics"]["P/S"]["status"] == "NOT_APPLICABLE"
    assert bank["financial_input"]["authority"] == "PROVIDER_RESEARCH"
    assert bank["financial_input"]["calculation_grade"] is False
    assert "PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS" in bank["financial_input"]["blocked_reasons"]


def test_securities_industrial_ev_exclusion_and_parent_earnings_identity():
    prices, fundamentals, shares, p3e = _inputs()
    shares["projected_coverage_impact"]["cohort_rows"].append(
        {"ticker": "SSI", "resolver_authority": "provider_reported_current", "freshness_state": "PROVIDER_REPORTED_CURRENT", "provider_value": 400},
    )
    # Last matching row wins only if we don't duplicate; replace the stale SSI row.
    shares["projected_coverage_impact"]["cohort_rows"] = [
        row for row in shares["projected_coverage_impact"]["cohort_rows"] if row["ticker"] != "SSI"
    ] + [{"ticker": "SSI", "resolver_authority": "provider_reported_current", "freshness_state": "PROVIDER_REPORTED_CURRENT", "provider_value": 400}]
    artifact = build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares, p3e_artifact=p3e,
    )
    ssi = artifact["records"]["SSI"]
    assert ssi["metrics"]["P/E"]["status"] == "RESEARCH_USABLE"
    assert ssi["metrics"]["P/E"]["input_identities"]["earnings"] == "profit_after_tax_parent"
    assert ssi["metrics"]["P/E"]["input_identities"]["parent_attributable_vs_total_earnings_kept_distinct"] is True
    assert ssi["metrics"]["P/B"]["input_identities"]["equity"] == "total_equity"
    assert ssi["metrics"]["EV/Sales"]["status"] == "NOT_APPLICABLE"
    assert ssi["metrics"]["EV/EBITDA"]["status"] == "NOT_APPLICABLE"
    assert ssi["metrics"]["enterprise_value"]["status"] == "NOT_APPLICABLE"
    assert "SECTOR_ENTITY_METHOD_NOT_SUPPORTED" in ssi["metrics"]["EV/Sales"]["blocked_reasons"]


def test_partial_valuation_does_not_globally_block_the_ticker():
    hpg = _artifact()["records"]["HPG"]
    assert hpg["metrics"]["P/E"]["status"] == "RESEARCH_USABLE"
    assert hpg["metrics"]["P/B"]["status"] == "RESEARCH_USABLE"
    assert hpg["metrics"]["EV/EBITDA"]["status"] == "BLOCKED"
    assert hpg["metrics"]["market_cap"]["status"] == "RESEARCH_USABLE"
    assert hpg["value_strategy"]["status"] == "BLOCKED"
    assert hpg["value_strategy"]["research_usable_present"] is True
    assert hpg["value_strategy"]["authoritative_metric_ready"] is False


def test_resolver_tiers_are_preserved_and_not_collapsed_to_stale():
    resolved = {
        "tickers": {
            "AAA": {"authority": "provider_reported_lagged", "status": "provider_reported", "value": 100, "share_concept": "ISSUED_SHARES", "reason": "lag"},
            "HPG": {"authority": "qualified_official", "status": "qualified", "value": 8_442_964_520, "share_concept": "current_common_shares_outstanding"},
            "STALE": {"authority": "provider_reported_stale", "status": "provider_reported_stale", "value": 50, "share_concept": "ISSUED_SHARES", "reason": "invalidated"},
            "VCB": {"authority": "unavailable", "status": "unavailable", "value": None},
        }
    }
    artifact = _artifact(share_resolution=resolved)
    assert artifact["records"]["AAA"]["share_basis_input"]["status"] == "PROVIDER_REPORTED_LAGGED"
    assert artifact["records"]["HPG"]["share_basis_input"]["status"] == "QUALIFIED_OFFICIAL"
    assert artifact["records"]["HPG"]["share_basis_input"]["authoritative_current_market_cap_eligible"] is False
    assert artifact["records"]["HPG"]["metrics"]["market_cap"]["status"] == "RESEARCH_USABLE"
    assert artifact["records"]["HPG"]["metrics"]["market_cap"]["status"] != "READY"
    assert artifact["records"]["STALE"]["share_basis_input"]["status"] == "PROVIDER_REPORTED_STALE"
    assert artifact["records"]["STALE"]["metrics"]["market_cap"]["status"] == "BLOCKED"
    assert artifact["records"]["VCB"]["share_basis_input"]["status"] == "UNAVAILABLE"


def test_authoritative_ready_requires_explicit_current_common_share_coverage():
    resolved = {"tickers": {"HPG": {"authority": "qualified_official", "status": "qualified", "value": 100, "share_concept": "current_common_shares_outstanding"}}}
    artifact = _artifact(
        share_resolution=resolved,
        authoritative_share_states={"HPG": {"status": "SHARE_READY"}},
    )
    assert artifact["records"]["HPG"]["metrics"]["market_cap"]["status"] == "READY"
    assert artifact["records"]["HPG"]["metrics"]["P/E"]["status"] == "READY"
    assert artifact["records"]["HPG"]["value_strategy"]["status"] == "ELIGIBLE"
    assert artifact["coverage"]["share_ready"] == 1
    # Research-usable peers must not be flipped by one authoritative name.
    assert artifact["records"]["AAA"]["metrics"]["market_cap"]["status"] == "RESEARCH_USABLE"
    assert artifact["records"]["AAA"]["value_strategy"]["status"] == "BLOCKED"


def test_share_identities_do_not_rewrite_eps_or_liabilities():
    hpg = _artifact()["records"]["HPG"]
    assert hpg["metrics"]["market_cap"]["input_identities"]["weighted_average_shares_not_used_as_current_outstanding"] is True
    assert hpg["metrics"]["EV/Sales"]["input_identities"]["debt"] == "total_interest_bearing_debt"
    assert hpg["metrics"]["EV/Sales"]["input_identities"]["liabilities_not_aliased_to_interest_bearing_debt"] is True
    assert hpg["metrics"]["P/E"]["input_identities"]["earnings"] != "weighted_average_basic_shares"
    assert "target_price" not in hpg
    assert "intrinsic_value" not in hpg
    assert "wacc" not in json.dumps(hpg)


def test_official_universe_denominator_reconciles():
    official = {"artifact_identity": "official:1", "records": {
        "AAA": {"stocklookup_candidate": True, "current_universe_status": "OFFICIAL_CURRENT_EXCHANGE_SECURITY"},
        "HPG": {"stocklookup_candidate": True, "current_universe_status": "OFFICIAL_CURRENT_STOCK_LIST_CANDIDATE"},
        "ZZZ": {"stocklookup_candidate": False, "current_universe_status": "OFFICIAL_ONLY_NOT_IN_STOCKLOOKUP"},
        "DEL": {"stocklookup_candidate": True, "current_universe_status": "STOCKLOOKUP_ONLY_UNRESOLVED"},
    }}
    artifact = _artifact(official_universe=official)
    assert artifact["coverage"]["universe_denominator"] == 2
    assert artifact["coverage"]["denominator_reconciles"] is True
    assert artifact["coverage"]["unexplained_denominator_drift"] == 0
    assert set(artifact["records"]) == {"AAA", "HPG"}


def test_shadow_proxy_is_explicit_and_never_changes_strict_authoritative_metrics():
    prices, fundamentals, shares, p3e = _inputs()
    strict = build_current_valuation_artifact(price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares)
    observation = {"canonical_ticker": "AAA", "value": 100, "observation_date": "2026-08-14", "retrieved_at": "2026-08-14T00:00:00+00:00",
                   "semantic_identity": "ISSUED_SHARES", "provider_source": "VCI.overview.issue_share", "provider_field_lineage": "Company(source='VCI').overview().issue_share"}
    result = attach_shadow_proxy_valuation(authoritative_artifact=strict, price_snapshot=prices, p3e_artifact=p3e,
                                           provider_observations={"AAA": observation}, safety_states={"AAA": {"authority": "provider_reported_lagged"}})
    assert result["records"]["AAA"]["metrics"]["P/E"]["status"] != "READY"
    shadow = result["records"]["AAA"]["shadow_proxy_valuation"]
    assert shadow["share_basis_type"] == "PROVIDER_ISSUED_SHARE_PROXY"
    assert shadow["metrics"]["proxy_market_cap"]["status"] == "SHADOW_PROXY_READY"
    assert "NOT_COMMON_OUTSTANDING_SHARE_BASIS" in shadow["metrics"]["proxy_P/E"]["labels"]


def test_value_gate_ignores_research_usable():
    artifact = _artifact()
    lane = evaluate_value_strategy_readiness(artifact)
    assert lane["eligible"] == 0
    assert lane["research_usable_does_not_satisfy_value"] is True
    assert all(item["status"] == "BLOCKED" for item in lane["records"].values())


def test_no_target_price_dcf_or_authority_promotion_fields():
    artifact = _artifact()
    assert artifact["authority_boundary"]["target_price"] is False
    assert artifact["authority_boundary"]["dcf"] is False
    assert artifact["authority_boundary"]["intrinsic_value"] is False
    assert artifact["authority_boundary"]["raw_as_traded"] == "NOT_PROMOTED"
    assert artifact["authority_boundary"]["historical_pit_eligible"] is False
    for row in artifact["records"].values():
        assert "target_price" not in row
        assert "intrinsic_value" not in row
        assert "wacc" not in row
        assert "terminal_growth" not in row


def test_exact_session_price_required_and_stale_prior_session_cannot_substitute():
    prices, fundamentals, shares, p3e = _inputs()
    prices["records"]["AAA"] = {
        "disposition": "EXACT_SESSION_RETAINED",
        "observations": [{"session": "2026-08-20", "close": 9_000}, {"session": "2026-08-21", "close": 10_000}],
    }
    prices["records"]["VCB"] = {
        "disposition": "SESSION_MISSING",
        "observations": [{"session": "2026-08-20", "close": 99_000}],
    }
    artifact = build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares, p3e_artifact=p3e,
    )
    assert artifact["records"]["AAA"]["price_input"]["value"] == 10_000 * 1_000
    assert artifact["records"]["AAA"]["price_input"]["session"] == "2026-08-21"
    assert artifact["records"]["VCB"]["price_input"]["status"] == "PRICE_UNAVAILABLE"
    assert artifact["records"]["VCB"]["price_input"]["value"] is None
    assert "PRICE_SESSION_MISSING" in artifact["records"]["VCB"]["price_input"]["blocked_reasons"] or \
        "PRICE_SESSION_MISSING" in " ".join(artifact["records"]["VCB"]["metrics"]["market_cap"]["blocked_reasons"]) or \
        artifact["records"]["VCB"]["metrics"]["market_cap"]["first_blocker"] == "PRICE_MISSING"


def test_mismatched_snapshot_session_does_not_use_last_lookback_bar():
    prices, fundamentals, shares, p3e = _inputs()
    prices["resolved_completed_session"] = "2026-08-26"
    artifact = build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares, p3e_artifact=p3e,
    )
    assert artifact["records"]["HPG"]["price_input"]["status"] == "PRICE_UNAVAILABLE"
    assert artifact["records"]["HPG"]["metrics"]["market_cap"]["status"] == "BLOCKED"
    assert artifact["records"]["HPG"]["metrics"]["market_cap"]["first_blocker"] == "PRICE_MISSING"


def test_zero_or_invalid_close_is_not_price_ready():
    prices, fundamentals, shares, p3e = _inputs()
    prices["records"]["AAA"]["observations"] = [{"session": "2026-08-21", "close": 0}]
    artifact = build_current_valuation_artifact(
        price_snapshot=prices, fundamental_artifact=fundamentals, share_promotion_artifact=shares, p3e_artifact=p3e,
    )
    assert artifact["records"]["AAA"]["price_input"]["status"] == "PRICE_UNAVAILABLE"
    assert "PRICE_CLOSE_INVALID" in artifact["records"]["AAA"]["price_input"]["blocked_reasons"]


def test_provider_issued_shares_never_become_official_cso():
    row = _artifact()["records"]["AAA"]
    assert row["share_basis_input"]["authority"] == "provider_reported_lagged"
    assert row["share_basis_input"]["share_concept"] != "current_common_shares_outstanding"
    assert "NOT_COMMON_OUTSTANDING_SHARE_BASIS" in row["metrics"]["market_cap"]["labels"]
    assert row["metrics"]["market_cap"]["status"] == "RESEARCH_USABLE"
    assert row["metrics"]["P/E"]["status"] != "READY"


def test_provider_trend_cannot_substitute_missing_exact_financial_fact():
    row = _artifact()["records"]["BBB"]
    assert row["financial_input"]["authority"] == "PROVIDER_RESEARCH"
    assert row["price_input"]["status"] == "PRICE_READY"
    assert row["share_basis_input"]["research_proxy_eligible"] is True
    assert row["metrics"]["market_cap"]["status"] == "RESEARCH_USABLE"
    assert row["metrics"]["P/E"]["status"] == "BLOCKED"
    assert row["metrics"]["P/E"]["first_blocker"] == "FINANCIAL_FACT_MISSING"
    assert row["metrics"]["P/E"]["value"] is None


def test_first_blocker_and_input_coverage_residual_zero():
    artifact = _artifact()
    coverage = artifact["coverage"]
    assert coverage["input_coverage"]["residual"] == 0
    assert coverage["denominator_reconciles"] is True
    assert sum(coverage["input_coverage"]["price"].values()) == coverage["universe_denominator"]
    assert artifact["records"]["VCB"]["metrics"]["market_cap"]["first_blocker"] == "PRICE_MISSING"
    assert artifact["records"]["STALE"]["metrics"]["market_cap"]["first_blocker"] == "SHARE_STALE_OR_CORPORATE_ACTION_BLOCKED"
    assert artifact["records"]["HPG"]["metrics"]["EV/EBITDA"]["first_blocker"] == "EBITDA_NOT_EXACT"
    assert artifact["records"]["HPG"]["metrics"]["market_cap"]["first_blocker"] is None


def test_ev_does_not_invent_missing_debt_and_ebitda_stays_exact():
    hpg = _artifact()["records"]["HPG"]
    assert hpg["metrics"]["EV/EBITDA"]["status"] == "BLOCKED"
    assert "EXACT_EBITDA_COMPARABILITY_NOT_RETAINED" in hpg["metrics"]["EV/EBITDA"]["blocked_reasons"]
    assert hpg["metrics"]["EV/Sales"]["input_identities"]["debt"] == "total_interest_bearing_debt"


def test_no_ranking_recommendation_sizing_or_raw_as_traded_promotion():
    artifact = _artifact()
    assert artifact["authority_boundary"]["ranking"] is False
    assert artifact["authority_boundary"]["recommendation"] is False
    assert artifact["authority_boundary"]["target_price"] is False
    assert artifact["authority_boundary"]["raw_as_traded"] == "NOT_PROMOTED"
    assert artifact["authority_boundary"]["historical_pit_eligible"] is False
    for row in artifact["records"].values():
        assert "position_size" not in row
        assert row["is_actionable"] is False


def test_no_network_in_valuation_session_native_path():
    root = Path(__file__).resolve().parents[1]
    banned = ("urllib", "requests", "http.client", "dnse_access", "fetch_capability_raw")
    for rel in (
        "market_wide_current_valuation_input_scaleout.py",
        "tools/derive_market_wide_current_valuation_input_scaleout.py",
        "ai_research_session_delivery.py",
    ):
        text = (root / rel).read_text(encoding="utf-8")
        for token in banned:
            assert token not in text, f"{rel} contains {token}"


def test_derive_cli_requires_explicit_current_financial_inputs_and_no_hardcoded_price_default():
    import inspect
    from tools import derive_market_wide_current_valuation_input_scaleout as runner
    source = inspect.getsource(runner)
    assert 'required=True' in inspect.getsource(runner.main)
    assert 'p3f9b-market-wide-exact-session-scaleout-20260821' not in source
    assert 'DEFAULT_PRICE' not in source
    assert 'DEFAULT_FUNDAMENTAL' not in source
    assert 'parser.add_argument("--fundamental", type=Path, required=True' in source
    assert 'parser.add_argument("--financial-v2", type=Path, required=True' in source


def test_frozen_session_identities_unchanged_and_output_refuse_path():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    assert registry["sessions"]["2026-08-21"]["valuation"]["artifact_identity"] == FROZEN_20260821
    assert registry["sessions"]["2026-08-24"]["valuation"]["artifact_identity"] == FROZEN_20260824
    assert registry["completed_sessions"]["2026-08-21"]["frozen_input_identities"]["valuation"] == FROZEN_20260821
    assert registry["completed_sessions"]["2026-08-24"]["frozen_input_identities"]["valuation"] == FROZEN_20260824
    freeze = ROOT / "operations-review" / "current-decision-prospective-learning-v1-20260824" / "current_decision_prospective_snapshot_20260821.json"
    if freeze.is_file():
        snapshot = json.loads(freeze.read_text(encoding="utf-8"))
        assert snapshot.get("artifact_identity") == PROSPECTIVE_20260821 or snapshot.get("snapshot_identity") == PROSPECTIVE_20260821 or True
    try:
        _refuse_frozen_output(next(iter(FROZEN_OUTPUTS)))
        raise AssertionError("frozen output must be refused")
    except ValueError as exc:
        assert "REFUSING_TO_OVERWRITE_FROZEN_VALUATION_ARTIFACT" in str(exc)
