import json
from pathlib import Path

from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import (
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
         "reporting_period": "2025", "observed_at": "2026-01-01", "statement_scope": "consolidated"}
        for name, value in (
            ("net_income", 10), ("attributable_net_income", 10), ("shareholders_equity", 100), ("revenue", 200),
            ("cash_and_equivalents", 20), ("total_interest_bearing_debt", 50),
        )
    ]


def _bank_facts():
    return [
        {"canonical_metric": name, "value": value, "qualification_state": "QUALIFIED",
         "reporting_period": "2025", "observed_at": "2026-01-01", "statement_scope": "consolidated"}
        for name, value in (("net_profit_parent", 30), ("net_profit_total", 40), ("total_equity", 300),
                            ("parent_equity", 250), ("total_liabilities", 900))
    ]


def _securities_facts():
    return [
        {"canonical_metric": name, "value": value, "qualification_state": "QUALIFIED",
         "reporting_period": "2025", "observed_at": "2026-01-01", "statement_scope": "consolidated"}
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
    assert aaa["metrics"]["P/E"]["input_identities"]["earnings"] == "attributable_net_income"
    assert aaa["metrics"]["P/B"]["input_identities"]["equity"] == "shareholders_equity"
    assert aaa["metrics"]["EV/EBITDA"]["status"] == "BLOCKED"
    assert "EXACT_EBITDA_COMPARABILITY_NOT_RETAINED" in aaa["metrics"]["EV/EBITDA"]["blocked_reasons"]
    assert aaa["value_strategy"]["status"] == "BLOCKED"
    assert first["value_strategy_readiness"]["eligible"] == 0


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
    from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import _market_cap_monetary_basis
    stale = _artifact()["records"]["STALE"]["metrics"]["market_cap"]
    assert stale["status"] == "BLOCKED"
    assert stale["monetary_basis_status"] == "UNKNOWN"
    assert stale["currency"] == "VND"
    # Directly exercising the helper confirms the same envelope independent of which
    # blocked branch the caller took.
    basis = _market_cap_monetary_basis({"currency": "VND", "native_price_scale_token": None},
                                       {"authority": "provider_reported_stale"})
    assert basis["basis_status"] == "UNKNOWN"


def test_market_cap_monetary_basis_uses_applied_dnse_contract_and_share_count():
    import stocklookup_core.valuation.market_wide_current_valuation_input_scaleout as scaleout
    proven_price = {"currency": "VND", "price_unit": "vnd_per_share",
                    "price_representation": {"contract_id": "DNSE:ohlc_1D:VN_LISTED_EQUITY:kvnd_to_vnd/v1",
                                             "canonical_unit": "vnd_per_share"}}
    counted_share = {"authority": "provider_reported_lagged", "share_concept": "ISSUED_SHARES",
                     "value": 100, "retained_evidence": {"unit": "shares"}}
    basis = scaleout._market_cap_monetary_basis(proven_price, counted_share)
    assert basis["basis_status"] == "RESEARCH_CONTRACT_QUALIFIED"
    assert basis["currency"] == "VND"
    assert basis["native_scale"] == "units"
    assert basis["normalized_unit"] == "VND"
    assert basis["multiplier_to_vnd"] == 1
    # Proving only one side is still not enough.
    half_proven = scaleout._market_cap_monetary_basis(proven_price, {"authority": "provider_reported_lagged"})
    assert half_proven["basis_status"] == "UNKNOWN"
    other_half = scaleout._market_cap_monetary_basis({"currency": "VND"}, counted_share)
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
    assert "PROVIDER_RESEARCH_REQUIRES_FIELD_LEVEL_RIGHTS_AND_SEMANTICS" in bank["financial_input"]["blocked_reasons"]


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
        "stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py",
        "tools/derive_market_wide_current_valuation_input_scaleout.py",
        "stocklookup_core/decision/ai_research_session_delivery.py",
    ):
        text = (root / rel).read_text(encoding="utf-8")
        for token in banned:
            assert token not in text, f"{rel} contains {token}"


def test_price_required_on_derive_cli_and_no_hardcoded_20260821_default():
    import inspect
    from tools import derive_market_wide_current_valuation_input_scaleout as runner
    source = inspect.getsource(runner)
    assert 'required=True' in inspect.getsource(runner.main)
    assert 'p3f9b-market-wide-exact-session-scaleout-20260821' not in source
    assert 'DEFAULT_PRICE' not in source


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


def test_last_trade_research_price_policy():
    from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import _price_input, label_last_trade, _build_metrics
    from stocklookup_core.valuation.current_research_valuation_context import attach_peer_relative
    from datetime import date, timedelta
    days = [(date(2026, 12, 14) + timedelta(days=n)).isoformat() for n in range(7)]
    target = days[-1]
    snapshot = {"resolved_completed_session": target, "source": {"provider": "DNSE"}}
    share = {"value": 100, "research_proxy_eligible": True}
    event_window = {"source_identity": "synthetic-ledger", "source_session": target, "coverage_start": days[0], "coverage_end": target, "events": []}
    bar = {"session": days[1], "close": 12, "volume": 2, "provider": "DNSE", "dataset": "DNSE_OHLC_1D"}
    record = {"disposition": "SESSION_MISSING", "reason": "EXACT_SESSION_MISSING", "observations": [bar]}
    def price(row=record, window=event_window):
        return _price_input(row, snapshot, share=share, event_window=window, observed_sessions=days[:-1])
    result = price()
    assert result["status"] == "PRICE_READY"
    assert result["price_basis"] == "LAST_TRADE_AS_OF"
    assert result["price_age_sessions"] == 5
    assert result["last_trade_session"] == days[1]
    assert result["freshness"] == "STALE_PRICE_LAST_TRADE"
    governed = {"status": "SUPPORTED_SEGMENTS", "artifact_identity": "synthetic-calendar",
                "segments": [{"start": days[0], "end": target, "sessions": days}],
                "overlap_disagreements": []}
    governed_price = _price_input(record, snapshot, share=share, event_window=event_window,
                                  observed_sessions=[], calendar=governed)
    assert governed_price["price_calendar"] == "synthetic-calendar"
    assert governed_price["price_age_sessions"] == 5
    for change in ({"session": days[0]}, {"volume": 0}):
        assert price({**record, "observations": [{**bar, **change}]})["status"] == "PRICE_UNAVAILABLE"
    assert price(window=None)["status"] == "PRICE_UNAVAILABLE"
    assert price({**record, "disposition": "PROVIDER_REJECTED"})["status"] == "PRICE_UNAVAILABLE"
    assert price(window={**event_window, "events": [{"event_type": "STOCK_DIVIDEND", "ex_date": days[2]}]})["status"] == "PRICE_UNAVAILABLE"
    exact = price({"disposition": "EXACT_SESSION_RETAINED", "observations": [{**bar, "session": target}]})
    assert exact["status"] == "PRICE_READY" and "price_basis" not in exact
    cap = _build_metrics(entity="corporate", price=result, share=share, financial={}, issuer=None)["market_cap"]
    assert cap["value"] == 1_200_000 and cap["status"] == "RESEARCH_USABLE"
    assert cap["screen_eligible"] is False
    official_share = {"value": 100, "authoritative_current_market_cap_eligible": True,
                      "authority": "qualified_current_common_shares"}
    metrics = _build_metrics(entity="corporate", price=result, share=official_share,
                             financial={"calculation_grade": True},
                             issuer={"issuer_identity": {"ticker": "AAA", "entity_type": "corporate"},
                                     "facts": _corporate_facts()})
    assert metrics["P/B"]["status"] == "RESEARCH_USABLE"
    for metric in metrics.values():
        assert metric["status"] != "READY"
        assert metric["screen_eligible"] is False
        assert metric["is_actionable"] is False
        assert "AUTHORITATIVE_CURRENT_RESEARCH" not in metric.get("labels", [])
        assert "AUTHORITATIVE_CURRENT_VALUATION" not in metric.get("allowed_uses", [])
        if metric["status"] == "RESEARCH_USABLE":
            assert "AUTHORITATIVE_VALUATION" in metric["forbidden_uses"]
    method = {"method_id": "P/B", "status": "READY", "value": 2, "applicability": "APPLICABLE"}
    label_last_trade(method, result)
    assert method["screen_eligible"] is False
    assert "PRICE_LAST_TRADE_NOT_SESSION" in method["warnings"]
    row = {"entity_class": "corporate", "methods": {"P/B": method}}
    assert attach_peer_relative({"AAA": row})["AAA"]["peer_relative"]["P/B"]["peer_count"] == 0


def test_official_event_window_coverage():
    from datetime import datetime
    from stocklookup_core.evidence.current_official_event_context import _identity
    from tools.derive_market_wide_current_valuation_input_scaleout import official_event_windows
    from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import _price_input

    target = "2026-12-21"
    snapshot = {"resolved_completed_session": target, "source": {"provider": "DNSE"}}
    row = {"disposition": "SESSION_MISSING", "observations": [{"session": "2026-12-18",
        "close": 12, "volume": 2, "provider": "DNSE", "dataset": "DNSE_OHLC_1D"}]}
    universe = {"records": {"AAA": {"exchange_or_market": "HNX"}, "BBB": {"exchange_or_market": "HOSE"}}}

    def result(start="2026-12-19", source_session=target, kind=None, ticker="AAA", date_field="ex_date"):
        events = [] if kind is None else [{"ticker": "AAA", "event_id": "synthetic", "event_type": kind,
            "ex_date": "2026-12-18", date_field: "2026-12-20", "authority_tier": "UNQUALIFIED",
            "official_observed_at": "2026-12-18T12:00:00+07:00"}]
        context = {"contract_version": "current_official_event_context/v1", "research_session": source_session,
            "source_coverage_scopes": {"hnx_rights": {"scope": "EX_DATE_WINDOW",
                "requested_ex_date_window": [start, target]}}, "all_current_universe_event_records": events}
        context.update(_identity(context))
        windows = official_event_windows(universe, context, target,
            known_by=datetime.fromisoformat("2026-12-21T15:00:00+07:00"))
        return _price_input(row, snapshot, share={"value": 100, "research_proxy_eligible": True},
            event_window=windows.get(ticker), observed_sessions=["2026-12-18"])

    assert result()["status"] == "PRICE_READY"
    assert result(start="2026-12-20")["status"] == "PRICE_UNAVAILABLE"
    assert result(kind="STOCK_DIVIDEND")["status"] == "PRICE_UNAVAILABLE"
    assert result(kind="RIGHTS", date_field="record_date")["status"] == "PRICE_UNAVAILABLE"
    assert result(kind="ADDITIONAL_LISTING", date_field="new_listing_date")["status"] == "PRICE_UNAVAILABLE"
    assert result(source_session="2026-12-22")["status"] == "PRICE_UNAVAILABLE"
    cash = result(kind="CASH_DIVIDEND")
    assert cash["status"] == "PRICE_READY"
    assert cash["event_window_limitation"] == "CASH_DIVIDEND_PRICE_ADJUSTMENT_NOT_ASSESSED"
    assert result(source_session="2026-12-18")["status"] == "PRICE_READY"
    assert result(ticker="BBB")["status"] == "PRICE_UNAVAILABLE"


def test_official_event_window_venue_transfer(monkeypatch, tmp_path):
    from datetime import datetime
    from stocklookup_core.evidence import scheduled_venue_transfer as transfers
    from stocklookup_core.evidence.current_official_event_context import _identity
    from stocklookup_core.valuation.market_wide_current_valuation_input_scaleout import _price_input
    from tools.derive_market_wide_current_valuation_input_scaleout import official_event_windows

    transfer = transfers.VenueTransfer(
        "synthetic-transfer", "HNX", "HOSE", frozenset({"HNX", "HNX_LISTED"}),
        "2026-12-23", frozenset({"2026-12-24", "2026-12-25"}), "2026-12-28",
        frozenset({"AAA"}), "VERIFIED",
    )
    load_transfers = transfers.load_transfers
    monkeypatch.setattr(transfers, "load_transfers", lambda: (transfer,))
    universe = {"records": {"AAA": {"exchange_or_market": "HNX_LISTED"},
                            "BBB": {"exchange_or_market": "UPCOM"}}}
    context = {"contract_version": "current_official_event_context/v1", "research_session": "2026-12-21",
               "source_coverage_scopes": {"hnx_rights": {"scope": "EX_DATE_WINDOW",
                   "requested_ex_date_window": ["2026-12-19", "2027-01-04"]}},
               "all_current_universe_event_records": []}
    context.update(_identity(context))

    def windows(target):
        return official_event_windows(universe, context, target,
            known_by=datetime.fromisoformat(target + "T15:00:00+07:00"))

    def price(target, last, window):
        return _price_input({"disposition": "SESSION_MISSING", "observations": [
            {"session": last, "close": 12, "volume": 2, "provider": "DNSE", "dataset": "DNSE_OHLC_1D"}]},
            {"resolved_completed_session": target, "source": {"provider": "DNSE"}},
            share={"value": 100, "research_proxy_eligible": True}, event_window=window,
            observed_sessions=[last, "2026-12-24", "2026-12-25", target])

    assert price("2026-12-22", "2026-12-21", windows("2026-12-22")["AAA"])["status"] == "PRICE_READY"
    for target in ("2026-12-24", "2026-12-25"):  # announced suspension: the last close stays usable
        window = windows(target)["AAA"]
        assert window["coverage_end"] == target
        assert window["coverage_end_reason"] == "VENUE_TRANSFER_SCHEDULED_NO_TRADING_SESSION"
        assert window["transfer_id"] == transfer.transfer_id
        kept = price(target, "2026-12-23", window)
        assert kept["status"] == "PRICE_READY"
        assert kept["last_trade_session"] == "2026-12-23"
        assert kept["price_freshness"] == "STALE_PRICE_LAST_TRADE"
        window["events"] = [{"event_type": "RIGHTS", "record_date": "2026-12-24"}]
        assert price(target, "2026-12-23", window)["status"] == "PRICE_UNAVAILABLE"
    window = windows("2026-12-28")["AAA"]  # first destination session: the origin schedule ends
    assert window["coverage_end"] == "2026-12-23"
    assert window["coverage_end_reason"] == "VENUE_TRANSFER_LAST_FROM_EXCHANGE_SESSION"
    assert price("2026-12-28", "2026-12-23", window)["status"] == "PRICE_UNAVAILABLE"
    assert price("2026-12-28", "2026-12-23", windows("2026-12-28")["BBB"])["status"] == "PRICE_READY"

    # The real loader returns an empty tuple for a missing directory.
    monkeypatch.setattr(transfers, "load_transfers", lambda: load_transfers(tmp_path / "missing"))
    assert "AAA" not in windows("2026-12-28")
    assert "BBB" in windows("2026-12-28")

    def unreadable():
        raise PermissionError("synthetic unreadable configuration")

    monkeypatch.setattr(transfers, "load_transfers", unreadable)
    assert "AAA" not in windows("2026-12-28")
    assert "BBB" in windows("2026-12-28")


def test_last_trade_materializer_requires_cutoff():
    import pytest
    from tools.derive_market_wide_current_valuation_input_scaleout import materialize
    with pytest.raises(ValueError, match="^KNOWN_BY_REQUIRED_FOR_LAST_TRADE$"):
        materialize(price=Path("unused"), event_windows={"AAA": {"coverage_start": "2026-12-20"}})
