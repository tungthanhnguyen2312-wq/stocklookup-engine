"""Verify the released capacity chain, including real source retirements."""
import pytest

import hashlib
import json
from pathlib import Path

from _capacity_receipt_chain import (
    _verified_peel_chain,
    archived_receipt_bytes,
    archived_source_bytes,
    peel_one,
    peel_standard_successors,
    receipt_bytes,
)
from tools import check_owner_daily_host_preflight as preflight

_VERIFIED_RECEIPT_CACHE: dict[tuple[str, int, int], tuple[dict, dict[str | None, bytes]]] = {}


def _live_receipt_and_chain(root: Path) -> tuple[dict, dict[str | None, bytes]]:
    path = root / "config/owner_daily_capacity_qualification.json"
    st = path.stat()
    key = (str(path.resolve()), st.st_size, st.st_mtime_ns)
    cached = _VERIFIED_RECEIPT_CACHE.get(key)
    if cached is None:
        _VERIFIED_RECEIPT_CACHE.clear()
        live = json.loads(path.read_bytes())
        chain = _verified_peel_chain(live)
        cached = (live, chain)
        _VERIFIED_RECEIPT_CACHE[key] = cached
    return cached

@pytest.mark.parametrize("name,predecessor", [
    ("research_suite_valuation_integration_corrective", "private_dashboard_research_corrective"),
    ("wave_20261215_consolidation_research_corrective", "research_suite_valuation_integration_corrective"),
    ("major_consolidation_20261215_corrective", "wave_20261215_consolidation_research_corrective"),
    ("major_consolidation_v11_20261215_corrective", "major_consolidation_20261215_corrective"),
    ("major_consolidation_v12_20261215_corrective", "major_consolidation_v11_20261215_corrective"),
    ("major_consolidation_v13_pit_ca_20261215_corrective", "major_consolidation_v12_20261215_corrective"),
    ("macro_a_historical_name_resolution_corrective", "major_consolidation_v13_pit_ca_20261215_corrective"),
    ("macro_b_domain_package_consolidation_corrective", "macro_a_historical_name_resolution_corrective"),
    ("liquidity_rotation_planner_corrective", "valuation_period_label_corrective"),
    ("local_valuation_reasons_presentation_corrective", "liquidity_rotation_planner_corrective"),
    ("canonical_json_c_stream_corrective", "local_valuation_reasons_presentation_corrective"),
    ("last_trade_research_price_corrective", "canonical_json_c_stream_corrective"),
    ("sector_rotation_private_surface_corrective", "last_trade_research_price_corrective"),
    ("event_calendar_private_surface_corrective", "sector_rotation_private_surface_corrective"),
    ("dnse_connection_reuse_corrective", "event_calendar_private_surface_corrective"),
    ("foreign_flow_private_surface_corrective", "dnse_connection_reuse_corrective"),
    ("foreign_flow_enrichment_keepalive_corrective", "foreign_flow_private_surface_corrective"),
    ("board_composition_private_surface_corrective", "foreign_flow_enrichment_keepalive_corrective"),
    ("decision_track_record_private_surface_corrective", "board_composition_private_surface_corrective"),
    ("private_surface_labels_corrective", "decision_track_record_private_surface_corrective"),
    ("private_surface_enum_labels_corrective", "private_surface_labels_corrective"),
    ("catalyst_axis_alignment_corrective", "private_surface_enum_labels_corrective"),
    ("ticker_liquidity_display_corrective", "catalyst_axis_alignment_corrective"),
    ("algolab_owner_provider_corrective", "ticker_liquidity_display_corrective"),
    ("owner_surface_readability_corrective", "algolab_owner_provider_corrective"),
    ("operating_context_card_corrective", "owner_surface_readability_corrective"),
    ("share_exdate_guard_corrective", "operating_context_card_corrective"),
    ("one_off_earnings_corrective", "share_exdate_guard_corrective"),
    ("pending_rights_registration_corrective", "one_off_earnings_corrective"),
    ("profit_mix_hint_corrective", "pending_rights_registration_corrective"),
    ("research_inputs_corrective", "profit_mix_hint_corrective"),
    ("bank_cost_company_debt_corrective", "research_inputs_corrective"),
    ("auditor_exchange_notice_corrective", "bank_cost_company_debt_corrective"),
    ("company_debt_batch2_corrective", "auditor_exchange_notice_corrective"),
    ("hose_status_debt_batch3_corrective", "company_debt_batch2_corrective"),
    ("filing_warnings_corrective", "hose_status_debt_batch3_corrective"),
    ("explore_readability_corrective", "filing_warnings_corrective"),
    ("holdings_exchange_status", "explore_readability_corrective"),
    ("upcoming_rights_calendar", "holdings_exchange_status"),
    ("rights_debt_batch2", "upcoming_rights_calendar"),
    ("annual_plan_card", "rights_debt_batch2"),
    ("bond_watch_card", "annual_plan_card"),
    ("plan_debt_ttm_batch3", "bond_watch_card"),
    ("ttm_audit_batch4", "plan_debt_ttm_batch3"),
    ("oneoff_audit_batch5", "ttm_audit_batch4"),
    ("ttm_plan_batch6", "oneoff_audit_batch5"),
    ("ttm_confirmed_batch7", "ttm_plan_batch6"),
    ("ttm_confirmed_batch8", "ttm_confirmed_batch7"),
    ("ttm_confirmed_batch9", "ttm_confirmed_batch8"),
    ("ttm_confirmed_batch10", "ttm_confirmed_batch9"),
    ("ttm_confirmed_batch11", "ttm_confirmed_batch10"),
    ("structured_warning_merge_corrective", "ttm_confirmed_batch11"),
    ("handoff_algolab_withholding_corrective", "structured_warning_merge_corrective"),
    ("algolab_insurance_form_corrective", "handoff_algolab_withholding_corrective"),
    ("venue_suspension_label_corrective", "algolab_insurance_form_corrective"),
    ("debt_outlook_batch13", "venue_suspension_label_corrective"),
    ("cash_dividends_batch14", "debt_outlook_batch13"),
    ("fiscal_years_batch15", "cash_dividends_batch14"),
    ("reviewed_shares_batch16", "fiscal_years_batch15"),
    ("reviewed_data_batch17", "reviewed_shares_batch16"),
    ("reviewed_data_batch18", "reviewed_data_batch17"),
    ("reviewed_data_batch19", "reviewed_data_batch18"),
    ("reviewed_data_batch20", "reviewed_data_batch19"),
    ("reviewed_data_batch21", "reviewed_data_batch20"),
    ("reviewed_data_batch22", "reviewed_data_batch21"),
    ("reviewed_data_batch23", "reviewed_data_batch22"),
    ("reviewed_data_batch24", "reviewed_data_batch23"),
    ("reviewed_data_batch25", "reviewed_data_batch24"),
    ("reviewed_data_batch26", "reviewed_data_batch25"),
    ("reviewed_data_batch27", "reviewed_data_batch26"),
    ("reviewed_data_batch28", "reviewed_data_batch27"),
    ("reviewed_data_batch29", "reviewed_data_batch28"),
    ("reviewed_data_batch30", "reviewed_data_batch29"),
    ("reviewed_data_batch31", "reviewed_data_batch30"),
    ("reviewed_data_batch32", "reviewed_data_batch31"),
    ("reviewed_data_batch33", "reviewed_data_batch32"),
    ("reviewed_data_batch34", "reviewed_data_batch33"),
    ("reviewed_data_batch36", "reviewed_data_batch35"),
    ("reviewed_data_batch37", "reviewed_data_batch36"),
    ("reviewed_data_batch38", "reviewed_data_batch37"),
    ("reviewed_data_batch39", "reviewed_data_batch38"),
    ("reviewed_data_batch40", "reviewed_data_batch39"),
    ("reviewed_data_batch41", "reviewed_data_batch40"),
    ("reviewed_data_batch42", "reviewed_data_batch41"),
    ("reviewed_data_batch43", "reviewed_data_batch42"),
    ("reviewed_data_batch44", "reviewed_data_batch43"),
    ("reviewed_data_batch45", "reviewed_data_batch44"),
    ("reviewed_data_batch46", "reviewed_data_batch45"),
    ("reviewed_data_batch47", "reviewed_data_batch46"),
    ("reviewed_data_batch48", "reviewed_data_batch47"),
    ("reviewed_data_batch49", "reviewed_data_batch48"),
    ("reviewed_data_batch50", "reviewed_data_batch49"),
    ("reviewed_data_batch51", "reviewed_data_batch50"),
    ("reviewed_data_batch52", "reviewed_data_batch51"),
    ("reviewed_data_batch53", "reviewed_data_batch52"),
    ("reviewed_data_batch54", "reviewed_data_batch53"),
    ("reviewed_data_batch55", "reviewed_data_batch54"),
    ("reviewed_data_batch56", "reviewed_data_batch55"),
    ("reviewed_data_batch57", "reviewed_data_batch56"),
    ("reviewed_data_batch58", "reviewed_data_batch57"),
    ("reviewed_data_batch59", "reviewed_data_batch58"),
    ("reviewed_data_batch60", "reviewed_data_batch59"),
    ("reviewed_data_batch61", "reviewed_data_batch60"),
    ("reviewed_data_batch62", "reviewed_data_batch61"),
    ("reviewed_data_batch63", "reviewed_data_batch62"),
    ("reviewed_data_batch64", "reviewed_data_batch63"),
    ("reviewed_data_batch65", "reviewed_data_batch64"),
    ("reviewed_data_batch66", "reviewed_data_batch65"),
    ("reviewed_data_batch67", "reviewed_data_batch66"),
    ("reviewed_data_batch68", "reviewed_data_batch67"),
    ("reviewed_data_batch69", "reviewed_data_batch68"),
    ("reviewed_data_batch70", "reviewed_data_batch69"),
    ("reviewed_data_batch71", "reviewed_data_batch70"),
    ("reviewed_data_batch72", "reviewed_data_batch71"),
    ("reviewed_data_batch73", "reviewed_data_batch72"),
    ("reviewed_data_batch74", "reviewed_data_batch73"),
    ("lean_daily_v3", "lean_daily_v2"),
    ("release_stack_20261229_v1", "owner_statement_v2"),
    ("owner_statement_v2", "owner_statement_v1"),
    ("owner_statement_v1", "lean_daily_v4"),
    ("lean_daily_v4", "lean_daily_v3"),
    ("lean_daily_v2", "lean_daily_v1"),
    ("lean_daily_v1", "host_check_encoded_v1"),
    ("host_check_encoded_v1", "reviewed_data_batch74"),
    ("reviewed_data_batch35", "reviewed_data_batch34"),
    ("valuation_period_label_corrective", "public_path_hygiene_corrective"),
    ("public_path_hygiene_corrective", "venue_transfer_corrective"),
    ("venue_transfer_corrective", "observer_bounds_corrective"),
    ("observer_bounds_corrective", "macro_b5_session_corrective"),
    ("macro_b5_session_corrective", "macro_b4_domain_corrective"),
    ("macro_b4_domain_corrective", "macro_b3_feedback_corrective"),
    ("macro_b3_feedback_corrective", "macro_b2_foundation_corrective"),
    ("macro_b2_foundation_corrective", "macro_b_domain_package_consolidation_corrective"),
])
def test_exact_capacity_predecessor(name, predecessor):
    root = Path(__file__).resolve().parents[1]
    live_receipt, peel_chain = _live_receipt_and_chain(root)
    receipt = json.loads(peel_chain[name]) if name in peel_chain else peel_standard_successors(live_receipt, keep=(name,))
    correction = receipt[name]
    assert correction["predecessor_corrective"] == predecessor
    prior = peel_one(receipt, name)
    assert receipt_bytes(prior) == archived_receipt_bytes(root, name, receipt=receipt)
    for path, digest in correction["prior_source_sha256_lf"].items():
        blob = archived_source_bytes(root, name, path, receipt=live_receipt)
        assert hashlib.sha256(blob).hexdigest() == digest
    for path, digest in correction.get("removed_source_sha256_lf", {}).items():
        blob = archived_source_bytes(root, name, path, receipt=live_receipt)
        assert hashlib.sha256(blob).hexdigest() == digest
        assert path not in receipt["source_sha256"]
    for path, digest in {**correction["active_source_sha256_lf"], **correction["added_source_sha256_lf"]}.items():
        assert receipt["source_sha256"][path] == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
    assert correction.get("removed_source_positions", {}) == {
        path: i for i, path in enumerate(prior["source_sha256"]) if path not in receipt["source_sha256"]
    }
    for key in ("iid_max_bytes", "qualified_iid", "measurement_basis"):
        assert prior[key] == receipt[key]


def test_live_capacity_matches_checkout():
    assert preflight.capacity_qualification(Path(__file__).resolve().parents[1])["source_matches"] is True
