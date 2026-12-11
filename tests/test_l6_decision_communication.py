"""L6 decision-communication truthfulness. Synthetic inputs only; no retained Daily reads.

Covers: complete tactical wording (unknown states fail loudly), decision card as the single source
of the communicated trigger / invalidation / posture, degenerate trigger == invalidation flag,
extended-after-trigger retest reference, and trigger-before-tier opportunity ordering with the
near-trigger / triggered-extended what-changed lists.
"""
import copy

import pytest

import stocklookup_core.decision.current_daily_decision_research_product as product
import stocklookup_core.decision.daily_integrated_decision_brief as brief
import stocklookup_core.tactical.watchlist_tactical_entry_classifier as classifier
from _integrated_decision_fixture import integrated_decision
from test_research_posture_v2_policy import FIRED, policy_case, tactical

SESSION = "2026-08-28"


# ── 1. Tactical wording table is complete and never silently degrades ─────────────────────────

def test_language_covers_every_classifier_entry_state_exactly():
    assert set(product.LANGUAGE) == set(classifier.ENTRY_STATES)
    for state in classifier.ENTRY_STATES:
        assert product.human_use_language(state) != product.NO_TACTICAL_CLASSIFICATION_LANGUAGE


def test_selling_pressure_easing_is_not_technical_evidence_unavailable():
    text = product.human_use_language("SELLING_PRESSURE_EASING")
    assert "unavailable" not in text and "easing" in text


def test_no_classification_and_unknown_state():
    assert product.human_use_language(None) == product.NO_TACTICAL_CLASSIFICATION_LANGUAGE
    with pytest.raises(product.UnmappedTacticalEntryStateError):
        product.human_use_language("SOME_NEW_STATE")


# ── 2. Decision card boundaries: single source of truth ────────────────────────────────────────

def _record(**changes):
    artifact = integrated_decision(SESSION, ["SYN"], tactical_records={"SYN": tactical(**changes)},
                                   currency_by_ticker={"SYN": "CURRENT_SESSION"})
    return artifact["records"]["SYN"]


def _approaching():
    return _record(market_structure_state="UPTREND", breakout_state_v3="TESTING_PIVOT", trigger_state="APPROACHING",
                   trigger_type="PIVOT_BREAKOUT_TRIGGER", trigger_level=15.45, distance_to_trigger_pct=-0.0032,
                   invalidation_level=15.05, distance_to_invalidation_pct=0.023)


def test_boundaries_restate_the_decision_card_verbatim():
    record = _approaching()
    b = product.decision_card_boundaries(record)
    assert b["posture"] == record["research_action_posture"]
    assert b["trigger"]["trigger_level"] == record["trigger"]["trigger_level"] == 15.45
    assert b["invalidation"]["invalidation_level"] == record["invalidation"]["invalidation_level"]
    assert b["boundary_integrity"] == "DISTINCT_BOUNDARIES"
    assert b["retest_boundary"] is None and b["is_actionable"] is False
    assert "15.45" in product.decision_card_trigger_text(b)


def test_trigger_equal_to_invalidation_is_flagged_not_presented_as_entry_invalidation():
    record = _approaching()
    record["invalidation"]["invalidation_level"] = record["trigger"]["trigger_level"]
    b = product.decision_card_boundaries(record)
    assert b["boundary_integrity"] == "DEGENERATE_TRIGGER_EQUALS_INVALIDATION"
    assert "no separate entry invalidation" in product.decision_card_invalidation_text(b)
    record = _approaching()
    record["invalidation"]["shared_level_status"] = "SHARED_BOUNDARY"
    assert product.decision_card_boundaries(record)["boundary_integrity"] == "DEGENERATE_TRIGGER_EQUALS_INVALIDATION"


def test_near_trigger_markdown_does_not_print_shared_trigger_as_separate_invalidation():
    record = _approaching()
    record["invalidation"]["invalidation_level"] = record["trigger"]["trigger_level"]
    record["participation"] = {"status": "AVAILABLE"}
    record["participation_support"] = ["VOLUME_ACCELERATION_HIGH_1.5X"]
    before = copy.deepcopy(record)
    text = product.markdown(_markdown_artifact(_tactical_card()), integrated_records={"SYN": record})
    line = next(row for row in text.splitlines() if row.startswith("  - SYN:"))
    assert "close > 15.45" in line
    assert "no separate invalidation (DEGENERATE_TRIGGER_EQUALS_INVALIDATION)" in line
    assert "invalidation 15.45" not in line
    assert record == before  # no trigger, decision, threshold or policy mutation


def _tactical_card():
    return product._card("SYN", {"entry_state": "SELLING_PRESSURE_EASING", "entry_action": "WAIT",
                                 "confirmation_trigger": "price reclaiming the 20-day moving average",
                                 "invalidation": "renewed bottom-quartile drop", "evidence_for": [], "evidence_against": []},
                         None, None, None, None)


def test_card_trigger_and_invalidation_come_from_decision_card_tactical_kept_as_lens():
    card, record = _tactical_card(), _approaching()
    out = product.reconcile_card_decision_boundaries(card, record)
    assert "15.45" in out["trigger"] and "20-day" not in out["trigger"]
    assert out["tactical_lens"] == {"role": product.TACTICAL_LENS_ROLE,
                                    "confirmation_trigger": card["trigger"], "invalidation": card["invalidation"]}
    assert out["decision_card_boundaries"]["posture"] == record["research_action_posture"]
    assert product.reconcile_card_decision_boundaries(out, record) == out  # idempotent
    assert product.reconcile_card_decision_boundaries(card, None) == card  # no record: unchanged
    assert card["trigger"] == "price reclaiming the 20-day moving average"  # input not mutated


def _markdown_artifact(card):
    return {"session": SESSION, "market_brief": {"breadth_state": "B", "momentum_state": "M", "coverage": {
                "same_session_technical_feature_available_count": 1, "current_active_equity_denominator": 1},
                "data_quality_limitations": ["X"]},
            "research_cohorts": {}, "high_priority_full_universe_review_set": {"count": 0, "outside_watchlist": [], "tickers": []},
            "owner_focus": {"tickers": ["SYN"], "cards_available": 1, "missing": []}, "watchlist": {"tickers": ["SYN"]},
            "detailed_research_cards": {"SYN": card}, "risk_data_gap_panel": {"technical_unavailable": 0, "peer_context_unavailable": 0},
            "what_to_verify_next": []}


def test_markdown_card_uses_decision_card_trigger_and_names_the_lens():
    card, record = _tactical_card(), _approaching()
    before = product.markdown(_markdown_artifact(card))
    after = product.markdown(_markdown_artifact(card), integrated_records={"SYN": record})
    assert "technical evidence unavailable" not in before
    assert "- Trigger: price reclaiming the 20-day moving average" in before
    assert "- Trigger: close > 15.45" in after and "- Decision card: " in after
    assert "Tactical 20-day lens (not the decision boundary)" in after


# ── 3. Extended-after-trigger keeps a retest reference ─────────────────────────────────────────

def test_extended_record_boundaries_carry_retest_and_same_session_flag():
    record = _record(**{**FIRED, "breakout_state_v3": "EXTENDED_AFTER_BREAKOUT", "distance_to_pivot_pct": .065})
    assert record["posture_condition_class"] == "EXTENDED_NO_CHASE"
    record["contextual_technical_context"] = {"projection": {"timeframes": {"1D": {"features": {"structure": {"values": {
        "breakout": {"prior_close_above_pivot": False}}}}}}}}
    b = product.decision_card_boundaries(record)
    assert b["retest_boundary"]["reference_level"] == record["trigger"]["trigger_level"]
    assert b["retest_boundary"]["triggered_same_session"] is True
    assert "do not chase" in product.decision_card_trigger_text(b)


# ── 4/5. What-changed visibility (communication layer; Brief and IID are E4-bound and unchanged) ──

def _extended(ticker="EXT", prior_close_above_pivot=False):
    ext = _record(**{**FIRED, "breakout_state_v3": "EXTENDED_AFTER_BREAKOUT", "distance_to_pivot_pct": .065})
    ext["ticker"] = ticker
    ext["contextual_technical_context"] = {"projection": {"timeframes": {"1D": {"features": {"structure": {"values": {
        "breakout": {"prior_close_above_pivot": prior_close_above_pivot}}}}}}}}
    return ext


@pytest.mark.parametrize("currency", ["STALE", "UNKNOWN", None])
def test_stale_extended_setup_is_never_communicated_as_triggered_today(currency):
    record = _extended()
    record["evidence_currency"] = currency
    boundaries = product.decision_card_boundaries(record)
    assert boundaries["retest_boundary"]["reference_level"] == record["trigger"]["trigger_level"]
    assert boundaries["retest_boundary"]["triggered_same_session"] is False
    assert product.build_setup_visibility({"EXT": record})["triggered_extended_today"]["count"] == 0


def test_e4_bound_brief_and_decision_modules_are_untouched():
    from pathlib import Path
    from tools import qualify_e4_infrastructure as e4
    root = Path(__file__).resolve().parents[1]
    assert not hasattr(brief, "build_setup_visibility")
    # L6 must leave E4 V1 feedback sources unchanged; L8 updates brief under its own E4 V2 transition.
    assert e4.source_identity(root, version="v1")["code_digest"] == "292137b7606de962273aaf1d266eee03bb68647fe9e70ffc21ee55a4217002c2"
    v2_sources = e4.source_identity(root, version="v2")["sources"]
    assert v2_sources["stocklookup_core/decision/integrated_investment_decision_product.py"]["source_sha256_lf"] == (
        "640595f4a233dcf90040448f497e4f6371c57e186aaf3b360fcc9638058c14af"
    )


def test_setup_visibility_lists_near_trigger_and_triggered_extended_same_session():
    near = copy.deepcopy(_approaching())
    near["ticker"] = "NEAR"
    near["participation"] = {"status": "AVAILABLE"}
    near["participation_support"] = ["RELATIVE_VOLUME_UPPER_QUARTILE_PCTL_0.90"]
    ext, older = _extended("EXT", False), _extended("OLD", True)
    out = product.build_setup_visibility({"NEAR": near, "EXT": ext, "OLD": older})
    assert [r["ticker"] for r in out["near_trigger_setups"]["rows"]] == ["NEAR"]
    assert out["near_trigger_setups"]["rows"][0]["boundary_integrity"] == "DISTINCT_BOUNDARIES"
    rows = out["triggered_extended_today"]["rows"]
    # Extended on an earlier session (prior close already above the pivot) is not "triggered today".
    assert [r["ticker"] for r in rows] == ["EXT"] and rows[0]["retest_reference_level"] == ext["trigger"]["trigger_level"]
    assert out["is_actionable"] is False
    assert product.build_setup_visibility({}) is None and product.build_setup_visibility(None) is None
    text = product.markdown(_markdown_artifact(_tactical_card()), integrated_records={"SYN": _approaching(), "EXT": ext})
    assert "## Setups near trigger / triggered today (decision cards)" in text and "retest reference" in text
    assert "Setups near trigger" not in product.markdown(_markdown_artifact(_tactical_card()))


def test_near_trigger_requires_confirmed_participation_and_caps_rows():
    records = {}
    for index in range(product.NEAR_TRIGGER_MAX_ROWS + 3):
        record = copy.deepcopy(_approaching())
        record["ticker"] = f"T{index:02d}"
        record["participation"] = {"status": "AVAILABLE"}
        record["participation_support"] = ["VOLUME_ACCELERATION_HIGH_1.5X"]
        records[record["ticker"]] = record
    records["T00"]["participation_support"] = []
    out = product.build_setup_visibility(records)["near_trigger_setups"]
    assert out["count"] == product.NEAR_TRIGGER_MAX_ROWS + 2
    assert len(out["rows"]) == product.NEAR_TRIGGER_MAX_ROWS and out["omitted_count"] == 2
    assert "T00" not in [r["ticker"] for r in out["rows"]]
