"""L7 valuation basis integrity: parent-equity P/B pairing and the earnings-quality screen gate."""
from __future__ import annotations

import copy
import json

import pytest

import test_private_local_valuation_index as l1_base
import test_vowner_fundamental_trends as l4_base
from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.decision import vowner_fundamental_trends as vft
from stocklookup_core.decision import vowner_research_screen as vrs
from stocklookup_core.valuation import provider_research_valuation as d3

ROOT = l4_base.ROOT
GATE = d3.PB_PARENT_EQUITY_ALTERNATIVE_FROM_SESSION


def _owner_pb(value=0.742):
    return {"method_id": "P/B", "status": "RESEARCH_USABLE", "value": value, "tier": d3.TIER,
            "provider": "VietstockOwner", "reporting_period": "2026-Q3", "period_end": "2026-09-30",
            "period_basis": "2026-Q3", "equity_definition": "PARENT_EQUITY_EXCLUDES_NCI",
            "calculation_basis": "current_market_cap / reported_equity", "share_basis": "provider_lagged",
            "share_basis_date": "2026-08-14", "rights_grant_ids": ["G_LOCAL_OK"]}


def _legacy_pb():
    # FY2024 official consolidated equity (total, NCI-inclusive), tierless engine method.
    return {"status": "RESEARCH_USABLE", "value": 0.465, "period_basis": "2024",
            "formula": "market_cap / shareholders_equity"}


def test_engine_keeps_headline_pb_but_exposes_parent_equity_alternative(monkeypatch):
    monkeypatch.setattr(d3, "evaluate", lambda **kwargs: {"P/B": _owner_pb()})
    for session, expected in (("2026-12-10", False), (GATE, True)):
        headline = _legacy_pb()
        methods = {"P/B": headline}
        d3.apply(methods, rows=[], session=session, entity="corporate")
        assert methods["P/B"] is headline and headline["value"] == 0.465   # tier precedence unchanged
        assert ("basis_alternatives" in headline) is expected                 # older sessions replay unchanged
    alt = headline["basis_alternatives"][0]
    assert alt["equity_definition"] == "PARENT_EQUITY_EXCLUDES_NCI" and alt["value"] == 0.742
    assert headline["precedence_note"] == "TIER_PRECEDENCE_PRESERVED_PARENT_EQUITY_BASIS_ALTERNATIVE"
    # A headline P/B already on parent equity gets no alternative.
    parent = {**_owner_pb(0.8), "provider": "VCI"}
    methods = {"P/B": parent}
    d3.apply(methods, rows=[], session=GATE, entity="corporate")
    assert "basis_alternatives" not in parent
    # Public projection never carries the provider alternative.
    public = d3.public_method(headline, "P/B", rights={"grants": []})
    assert "basis_alternatives" not in public and "precedence_note" not in public


def _record(pb_methods):
    return {"entity_class": "corporate", "share_status": "PROVIDER_REPORTED_LAGGED",
            "methods": {**pb_methods, "BVPS": l1_base._method(22176.0, equity_definition="PARENT_EQUITY_EXCLUDES_NCI")}}


def test_index_pairs_pb_with_parent_equity_over_newer_total_equity():
    vci_total = l1_base._method(0.428, provider="VCI", period_end="2026-03-31", reporting_period="2026-Q1",
                                equity_definition="TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT")
    legacy = {**_legacy_pb(), "basis_alternatives": [_owner_pb()]}
    row = lvi.index_record("PAN", _record({"P/B": legacy, "P/B_CURRENT_RESEARCH": vci_total}), rights=l1_base.RIGHTS)
    pb = row["metrics"]["pb"]
    assert pb["value"] == 0.742 and pb["equity_basis"] == lvi.PB_BASIS_PARENT
    assert pb["provider"] == "VietstockOwner" and pb["reporting_period"] == "2026-Q3"
    assert pb["screen_eligible"] is True
    # Without a parent-equity candidate the newest P/B stays, labeled with its equity basis.
    row = lvi.index_record("XYZ", _record({"P/B": _legacy_pb(), "P/B_CURRENT_RESEARCH": vci_total}), rights=l1_base.RIGHTS)
    assert row["metrics"]["pb"]["value"] == 0.428
    assert row["metrics"]["pb"]["equity_basis"] == lvi.PB_BASIS_TOTAL
    # A parent-equity P/B wins even when it is older than a total-equity P/B.
    older_parent = {**_owner_pb(0.9), "period_end": "2025-12-31", "reporting_period": "2025-Q4"}
    newer_total = {**vci_total, "period_end": "2026-09-30", "reporting_period": "2026-Q3"}
    row = lvi.index_record("OLD", _record({"P/B": older_parent, "P/B_CURRENT_RESEARCH": newer_total}), rights=l1_base.RIGHTS)
    assert row["metrics"]["pb"]["value"] == 0.9


def _series(pat, rev, *, prior=None, ttm=None):
    labels = ["2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3"]
    pat_periods = {lbl: {"value": v} for lbl, v in zip(labels, pat)}
    for lbl, v in (prior or {}).items():
        pat_periods[lbl] = {"value": v}
    return {"parent_profit_after_tax": {"periods": pat_periods,
                                        "ttm": {"current": {"value": sum(pat) if ttm is None else ttm}}},
            "net_revenue": {"periods": {lbl: {"value": v} for lbl, v in zip(labels, rev)}}}


LATEST = 2026 * 4 + 2  # 2026-Q3


def test_single_quarter_profit_spike_is_generic_and_revenue_aware():
    thresholds = vft._DEFAULT_THRESHOLDS
    # PAN-like: 2026-Q1 profit 585 vs ~200 run-rate and 108 a year earlier; sales flat.
    pan = vft._profit_spike_metric(_series([269, 585, 210, 196], [4303, 3767, 3620, 4058], prior={"2025-Q1": 108}),
                                   LATEST, thresholds)
    assert pan["spike_detected"] is True and pan["max_quarter"] == "2026-Q1"
    assert pan["value"] == pytest.approx(585 / 1260, abs=1e-6)
    assert pan["parent_pat_ttm_normalized"] == pytest.approx(1260 - 585 + 210)
    # Lumpy recognition explained by sales (real-estate handover): not a spike.
    handover = vft._profit_spike_metric(_series([50, 400, 60, 55], [500, 4000, 600, 550], prior={"2025-Q1": 40}),
                                        LATEST, thresholds)
    assert handover["spike_detected"] is False and handover["parent_pat_ttm_normalized"] == 565
    # Seasonal peak that repeats every year: not a spike.
    seasonal = vft._profit_spike_metric(_series([300, 100, 110, 120], [1000, 900, 950, 980], prior={"2024-Q4": 280}),
                                        LATEST, thresholds)
    assert seasonal["spike_detected"] is False
    # Missing quarter or non-positive TTM: no claim either way.
    assert vft._profit_spike_metric(_series([None, 1, 2, 3], [1, 1, 1, 1], ttm=6), LATEST, thresholds)["status"] == "INSUFFICIENT_HISTORY"
    assert vft._profit_spike_metric(_series([-5, 1, 1, 1], [1, 1, 1, 1]), LATEST, thresholds)["status"] == "NOT_MEANINGFUL"


def test_cash_backing_resting_on_one_quarter_triggers_existing_warning(tmp_path):
    # TTM 2025-Q4..2026-Q3 OCF: Q4/25 = 1000-80 = 920; 2026: Q1 -50, Q2 -50, Q3 +10 -> TTM 830 vs PAT 100.
    obs = l4_base._corp_fixture_rows("HPG", ocf_25_fy=1000, ocf_25_9m=80, ocf_26_q1=-50, ocf_26_6m=-100, ocf_26_9m=-90)
    pin = l4_base._write_snapshot(tmp_path, obs)
    payload = vft.build_vowner_fundamental_trends(tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
                                                  entity_profiles={"HPG": "corporate"})
    check = payload["rows"][0]["warning_checks"]["EARNINGS_NOT_BACKED_BY_CASH"]
    assert check["observed"] == pytest.approx(8.3, abs=1e-6)               # the TTM ratio alone passes
    assert check["status"] == "TRIGGERED" and check["reason"] == "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER"
    assert check["ocf_ttm_ex_best_quarter"] == -90
    # Broad cash backing stays CLEAR.
    obs = l4_base._corp_fixture_rows("HPG", ocf_25_fy=200, ocf_25_9m=80, ocf_26_q1=40, ocf_26_6m=80, ocf_26_9m=120)
    pin = l4_base._write_snapshot(tmp_path / "b", obs)
    payload = vft.build_vowner_fundamental_trends(tmp_path / "b", "2026-12-09", repo_root=ROOT, session_pin=pin,
                                                  entity_profiles={"HPG": "corporate"})
    assert payload["rows"][0]["warning_checks"]["EARNINGS_NOT_BACKED_BY_CASH"]["status"] == "CLEAR"


def test_old_config_without_spike_thresholds_keeps_defaults(tmp_path):
    data = json.loads((ROOT / vft.CONFIG_RELATIVE_PATH).read_text(encoding="utf-8"))
    for key in vft._OPTIONAL_THRESHOLDS:
        data["thresholds"].pop(key)
    path = tmp_path / "cfg.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    loaded = vft.load_trends_config(config_path=path)
    assert loaded["thresholds"]["profit_spike_quarter_to_median_min_ratio"] == 2.0


PIN = {"rows_sha256": "a" * 64}


def _index_and_trends():
    pe = {**l1_base._method(3.34), "screen_eligible": True, "screen_ineligible_reasons": [],
          "calculation_basis": "current_market_cap / retained_TTM_parent_profit",
          "earnings_attribution": "PARENT_ATTRIBUTABLE", "statement_scope": "consolidated"}
    roe = {**l1_base._method(0.22), "screen_eligible": True, "screen_ineligible_reasons": []}
    pb = {**l1_base._method(0.74), "screen_eligible": True, "screen_ineligible_reasons": []}
    index = {"contract_version": lvi.CONTRACT_VERSION, "session": "2026-12-10", "status": "AVAILABLE",
             "source": {"vietstock_owner_snapshot": PIN},
             "rows": [{"ticker": "PAN", "metrics": {"pe_ttm": pe, "roe_ttm": roe, "pb": pb}},
                      {"ticker": "GOOD", "metrics": {"pe_ttm": copy.deepcopy(pe)}}]}
    spike = {"max_quarter": "2026-Q1", "value": 0.47, "parent_pat_ttm": 1232.9, "parent_pat_ttm_normalized": 858.1}
    trends = {"status": "AVAILABLE", "session": "2026-12-10", "artifact_identity": "vowner_fundamental_trends/v1:x",
              "source": {"vietstock_owner_snapshot": PIN},
              "rows": [{"ticker": "PAN", "latest_period": "2026-Q3", "statement_scope": "consolidated", "warning_checks": {
                  "NON_RECURRING_RESEARCH_LEAD": {"status": "TRIGGERED", "detected_profit_spike": spike},
                  "EARNINGS_NOT_BACKED_BY_CASH": {"status": "TRIGGERED", "reason": "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER"}}},
                  {"ticker": "GOOD", "latest_period": "2026-Q3", "warning_checks": {
                      "NON_RECURRING_RESEARCH_LEAD": {"status": "CLEAR", "detected_profit_spike": None},
                      "EARNINGS_NOT_BACKED_BY_CASH": {"status": "CLEAR"}}}]}
    return index, trends


def test_earnings_quality_overlay_makes_trap_earnings_observe_only():
    index, trends = _index_and_trends()
    out = lvi.apply_earnings_quality(index, trends)
    pan = {r["ticker"]: r for r in out["rows"]}["PAN"]["metrics"]
    assert pan["pe_ttm"]["value"] == 3.34 and pan["pe_ttm"]["screen_eligible"] is False   # visible, not hidden
    assert pan["pe_ttm"]["screen_ineligible_reasons"] == [lvi.EQ_SPIKE, lvi.EQ_CASH]
    assert pan["pe_ttm"]["normalized_value"] == pytest.approx(3.34 * 1232.9 / 858.1)
    assert pan["roe_ttm"]["screen_ineligible_reasons"] == [lvi.EQ_SPIKE]
    assert pan["pb"]["screen_eligible"] is True                                            # book value untouched
    good = {r["ticker"]: r for r in out["rows"]}["GOOD"]
    assert good["metrics"]["pe_ttm"]["screen_eligible"] is True and "earnings_quality" not in good
    assert out["earnings_quality_overlay"]["status"] == "APPLIED"
    assert out["screen_eligible_coverage"]["pe_ttm"] == 1
    assert out["artifact_identity"].startswith(lvi.CONTRACT_VERSION + ":")
    assert index["rows"][0]["metrics"]["pe_ttm"]["screen_eligible"] is True               # input not mutated


@pytest.mark.parametrize("mutate,reason", [
    (lambda t: t.update(status="UNAVAILABLE"), "VOWNER_TRENDS_UNAVAILABLE"),
    (lambda t: t.update(session="2026-12-09"), "VOWNER_TRENDS_SESSION_MISMATCH"),
    (lambda t: t.update(source={"vietstock_owner_snapshot": {"rows_sha256": "z" * 64}}), "VOWNER_SNAPSHOT_MISMATCH"),
])
def test_overlay_never_applies_across_sessions_or_snapshots(mutate, reason):
    index, trends = _index_and_trends()
    mutate(trends)
    out = lvi.apply_earnings_quality(index, trends)
    assert out["earnings_quality_overlay"]["reason"] == reason
    assert all(r["metrics"]["pe_ttm"]["screen_eligible"] is True for r in out["rows"])


def test_overlay_skips_cells_from_a_different_ttm_window():
    index, trends = _index_and_trends()
    index["rows"][0]["metrics"]["pe_ttm"]["reporting_period"] = "2026-Q2"
    out = lvi.apply_earnings_quality(index, trends)
    assert out["rows"][0]["metrics"]["pe_ttm"]["screen_eligible"] is True
    assert out["earnings_quality_overlay"]["window_mismatch"] == 1


def test_value_trap_review_preset_still_sees_earnings_quality_gated_values():
    presets = vrs.load_presets_config(ROOT)
    cheap = next(p for p in presets["presets"] if p["id"] == "CHEAP_BUT_FLAGGED")
    qarp = next(p for p in presets["presets"] if p["id"] == "QUALITY_AT_REASONABLE_PRICE")
    gated = {"valuation": {"pe_ttm": {"value": 3.34, "status": "RESEARCH_USABLE", "screen_eligible": False,
                                      "screen_ineligible_reasons": [lvi.EQ_SPIKE]}}}
    assert vrs._evaluate_metric_criterion(gated, cheap["any_of_criteria"][0])["outcome"] == "PASS"
    assert vrs._evaluate_metric_criterion(gated, qarp["criteria"][1])["outcome"] == "INSUFFICIENT_DATA"
    other = {"valuation": {"pe_ttm": {**gated["valuation"]["pe_ttm"],
                                      "screen_ineligible_reasons": [lvi.EQ_SPIKE, "WARNING:x"]}}}
    assert vrs._evaluate_metric_criterion(other, cheap["any_of_criteria"][0])["outcome"] == "INSUFFICIENT_DATA"
    with pytest.raises(ValueError):
        vrs._validate_criterion({"metric": "trends.roe_ttm", "op": ">", "threshold": 0,
                                 "allow_earnings_quality_observe_only": True}, preset_id="X", idx=0)


@pytest.mark.parametrize("pin", [None, {}, {"rows_sha256": ""}, {"rows_sha256": "x" * 64}, {"rows_sha256": []}])
def test_equal_missing_or_invalid_pins_never_authorize_overlay(pin):
    index, trends = _index_and_trends()
    index["source"] = trends["source"] = {"vietstock_owner_snapshot": pin}
    out = lvi.apply_earnings_quality(index, trends)
    assert out["earnings_quality_overlay"]["status"] == "UNAVAILABLE"
    assert out["rows"][0]["metrics"]["pe_ttm"]["screen_eligible"] is True


@pytest.mark.parametrize("trends", [None, [], ["corrupt"], True, "corrupt"])
def test_malformed_trends_degrade_with_valid_index_identity(trends):
    index, _ = _index_and_trends()
    out = lvi.apply_earnings_quality(index, trends)
    assert out["earnings_quality_overlay"]["reason"] == "VOWNER_TRENDS_UNAVAILABLE"
    assert out["artifact_identity"] == lvi._identity(copy.deepcopy(out))["artifact_identity"]


@pytest.mark.parametrize("window", [None, "", "2026", "unknown"])
def test_equal_missing_or_nonquarter_windows_do_not_gate_or_increment_flags(window):
    index, trends = _index_and_trends()
    for cell in index["rows"][0]["metrics"].values():
        cell["reporting_period"] = window
    trends["rows"][0]["latest_period"] = window
    out = lvi.apply_earnings_quality(index, trends)
    assert out["rows"][0]["metrics"]["pe_ttm"]["screen_eligible"] is True
    assert out["earnings_quality_overlay"]["spike_flagged"] == out["earnings_quality_overlay"]["cash_flagged"] == 0
    assert "earnings_quality" not in out["rows"][0]


@pytest.mark.parametrize("changed", [{"provider": "VCI"}, {"provider": None}, {"earnings_attribution": "TOTAL_INCLUDING_NCI"},
                                     {"calculation_basis": "market_cap / total_pat"}, {"statement_scope": "standalone"},
                                     {"statement_scope": None}])
def test_normalized_pe_requires_same_provider_parent_basis_and_statement_scope(changed):
    index, trends = _index_and_trends()
    index["rows"][0]["metrics"]["pe_ttm"].update(changed)
    out = lvi.apply_earnings_quality(index, trends)
    pe = out["rows"][0]["metrics"]["pe_ttm"]
    assert pe["screen_eligible"] is False  # both existing quality gates remain active
    assert "normalized_value" not in pe


def test_overlay_repetition_is_idempotent_and_preserves_normalized_basis_metadata():
    index, trends = _index_and_trends()
    first = lvi.apply_earnings_quality(index, trends)
    assert lvi.apply_earnings_quality(first, trends) == first
    method = l1_base._method(4, earnings_attribution="PARENT_ATTRIBUTABLE", statement_scope="consolidated")
    cell = lvi._cell("P/E_TTM", method)
    assert cell["earnings_attribution"] == "PARENT_ATTRIBUTABLE" and cell["statement_scope"] == "consolidated"


def test_missing_prior_year_seasonality_is_insufficient_not_spike():
    out = vft._profit_spike_metric(_series([300, 100, 110, 120], [1000, 900, 950, 980]), LATEST, vft._DEFAULT_THRESHOLDS)
    assert out["status"] == "INSUFFICIENT_HISTORY" and out["spike_detected"] is False
    assert out["reason"] == "SAME_QUARTER_PRIOR_YEAR_PAT_UNAVAILABLE"


@pytest.mark.parametrize("rows", [None, 7, "corrupt", {}])
def test_malformed_trend_rows_fail_soft(rows):
    index, trends = _index_and_trends()
    trends["rows"] = rows
    out = lvi.apply_earnings_quality(index, trends)
    assert out["earnings_quality_overlay"]["reason"] == "VOWNER_TRENDS_ROWS_INVALID"
    assert out["rows"][0]["metrics"]["pe_ttm"]["screen_eligible"] is True


def test_private_surface_overlay_exception_recomputes_written_identity(tmp_path, monkeypatch):
    import test_private_owner_surface as base
    runtime, web, output, op_dir = base._make_runtime_fixture(tmp_path)
    def fail(*args, **kwargs):
        raise RuntimeError("synthetic overlay failure")
    monkeypatch.setattr(lvi, "apply_earnings_quality", fail)
    base._materialize(session=base.SESSION, runtime_root=runtime, web_dir=web, output_dir=output,
                      operation_dir=op_dir, ensure_runtime=False, run_dashboard_tools=False)
    written = json.loads((output / "data/local_valuation_index.json").read_text(encoding="utf-8"))
    assert written["earnings_quality_overlay"]["status"] == "UNAVAILABLE"
    assert written["artifact_identity"] == lvi._identity(copy.deepcopy(written))["artifact_identity"]
