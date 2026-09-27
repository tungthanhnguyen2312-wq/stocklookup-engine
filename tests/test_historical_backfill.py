"""HISTORICAL_BACKFILL execution mode: hermetic tests.

A synthetic RECOVERY_REPLAY is produced with the recovery test harness (scripted fake DNSE, no
network), then analysed through the qualification boundary. The target session is a parameter;
nothing here touches retained production evidence.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

import canonical_daily_operation as cdo
import execution_context as ec
import historical_backfill_market_analysis as hbma
import recovery_replay as rr
from canonical_daily_operation import m1_live_acceptance_eligible
from execution_context import ExecutionContext, HISTORICAL_BACKFILL, ORDINARY_DAILY, RECOVERY_REPLAY
from historical_backfill_delivery import SURFACE_FITNESS, build_outputs, digest, write_stable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import run_historical_backfill as backfill_runner  # noqa: E402
import run_recovery_replay as recovery_runner  # noqa: E402
import test_recovery_replay as harness  # noqa: E402

TARGET = harness.TARGET
EXECUTED_AT = "2026-09-27T10:00:00+07:00"


# ---------------------------------------------------------------------------------------------
# Execution-mode contract
# ---------------------------------------------------------------------------------------------


def _ctx(mode, publication, **kw):
    base = dict(mode=mode, target_session=TARGET, executed_at=EXECUTED_AT,
                acquired_at="2026-09-27T08:49:00+07:00", knowledge_available_at="2026-09-27T08:49:00+07:00",
                pit_status="NOT_PIT_QUALIFIED", publication_policy=publication)
    base.update(kw)
    return ExecutionContext(**base)


def test_three_explicit_modes_and_ordinary_daily_regression():
    assert (ec.ORDINARY_DAILY, ec.HISTORICAL_BACKFILL, ec.RECOVERY_REPLAY) == ("ORDINARY_DAILY", "HISTORICAL_BACKFILL", "RECOVERY_REPLAY")
    # The canonical Daily operation still runs only ordinary/diagnostic modes; recovery keeps its value.
    assert cdo.OPERATING_MODE_ORDINARY_DAILY == "ORDINARY_DAILY"
    assert cdo.CANONICAL_OPERATION_MODES == frozenset({"ORDINARY_DAILY", "DIAGNOSTIC_OVERRIDE"})
    assert HISTORICAL_BACKFILL not in cdo.CANONICAL_OPERATION_MODES and RECOVERY_REPLAY not in cdo.CANONICAL_OPERATION_MODES
    assert rr.OPERATING_MODE == "RECOVERY_REPLAY"
    ordinary = _ctx(ORDINARY_DAILY, "ORDINARY_DAILY_GATED", target_session="2026-09-27", pit_status="LIVE")
    assert ordinary.m1_live_acceptance_eligible is True


def test_execution_modes_keep_recovery_and_backfill_out_of_m1():
    for mode, publication in ((RECOVERY_REPLAY, "FORBIDDEN"), (HISTORICAL_BACKFILL, "LOCAL_SESSION_ARTIFACTS_ONLY")):
        ctx = _ctx(mode, publication)
        assert ctx.m1_live_acceptance_eligible is False
        assert ctx.known_on_target_session is False
        assert m1_live_acceptance_eligible({"daily_operation_state": "LOCAL_COMPLETE", "operating_mode": mode}) is False
    with pytest.raises(ValueError, match="RECOVERY_PUBLICATION_FORBIDDEN"):
        _ctx(RECOVERY_REPLAY, "LOCAL_SESSION_ARTIFACTS_ONLY")


def test_backfill_target_session_differs_from_execution_date_and_times_are_validated():
    ctx = _ctx(HISTORICAL_BACKFILL, "LOCAL_SESSION_ARTIFACTS_ONLY")
    assert ctx.target_session == TARGET and ctx.executed_at[:10] == "2026-09-27" != ctx.target_session
    with pytest.raises(ValueError, match="INVALID_EXECUTION_TIME_OR_TARGET_SESSION"):
        _ctx(HISTORICAL_BACKFILL, "LOCAL_SESSION_ARTIFACTS_ONLY", target_session="2026-09-28")
    with pytest.raises(ValueError, match="BACKFILL_REQUIRES_ACQUIRED_AND_KNOWLEDGE_TIMES"):
        _ctx(HISTORICAL_BACKFILL, "LOCAL_SESSION_ARTIFACTS_ONLY", acquired_at=None)
    with pytest.raises(ValueError, match="KNOWLEDGE_BEFORE_ACQUISITION"):
        _ctx(HISTORICAL_BACKFILL, "LOCAL_SESSION_ARTIFACTS_ONLY", knowledge_available_at="2026-09-27T08:00:00+07:00")
    with pytest.raises(ValueError, match="BACKFILL_PIT_REQUIRES_SEPARATE_QUALIFICATION"):
        _ctx(HISTORICAL_BACKFILL, "LOCAL_SESSION_ARTIFACTS_ONLY", pit_status="PIT_QUALIFIED")
    with pytest.raises(ValueError, match="BACKFILL_PUBLICATION_LOCAL_ONLY"):
        _ctx(HISTORICAL_BACKFILL, "PUBLISH")


# ---------------------------------------------------------------------------------------------
# Delivery qualification (synthetic analysis)
# ---------------------------------------------------------------------------------------------


def fixture():
    recovery = {
        "artifact_identity": "recovery_session_market_reconstruction:abc", "quality_identity": "quality:def",
        "target_session": TARGET, "operating_mode": RECOVERY_REPLAY,
        "publication": "FORBIDDEN", "reconstruction_complete": True,
        "acquisition_time_semantics": {"acquired_at_min": "2026-09-27T08:21:00+07:00",
                                        "acquired_at_max": "2026-09-27T08:49:00+07:00"},
        "price_basis": "DNSE_ADJUSTED_RETROSPECTIVE",
        "per_ticker": {"AAA": {"acquired_at": "2026-09-27T08:22:00+07:00"}},
    }
    quality = {"artifact_identity": "quality:def", "target_session": TARGET, "candidate_count": 2,
               "exact_session_count": 1, "prior_session_only_count": 1, "provider_rejected_count": 0,
               "no_history_count": 0, "transport_failure_count": 0, "rate_limit_count": 0, "unknown_count": 0}
    dist = {"n": 1, "median": -0.01, "mean": -0.01, "p10": -0.01, "p90": -0.01}
    content = {
        "breadth_and_returns": {
            "breadth": {"advancing": 0, "declining": 1, "unchanged": 0, "denominator": 1,
                        "advance_decline_ratio": 0.0, "positive_breadth_share": 0.0},
            "distribution": dist, "adjacent_subcohort": {"breadth": {"advancing": 0, "declining": 1, "unchanged": 0}},
            "threshold_counts": {"gt_plus_3pct": {"count": 0}, "lt_minus_3pct": {"count": 0}},
        },
        "relative_volume": {"distribution": {"n": 1, "median": 0.8},
                            "levels": {"gt_1.0x": {"share": 0.0}, "ge_1.5x": {"share": 0.0}, "ge_2.0x": {"share": 0.0}},
                            "price_direction_x_rvol": {"counts": {"price_up__rvol_gt_1.0x": 0, "price_down__rvol_gt_1.0x": 0,
                                                                  "price_down__rvol_le_1.0x": 1}}},
        "technical": {"ma20": {"above": 0, "denominator": 1}, "momentum_20d": {"positive": 0, "denominator": 1, "distribution": dist},
                      "market_structure_state_v3": {"DOWNTREND": 1}},
        "group_overlay": {"industry": {"negative_breadth_pattern": "NOT_EVALUABLE", "positive_breadth_pattern": "NOT_EVALUABLE",
                                       "strongest_groups_descriptive": [], "weakest_groups_descriptive": []}},
        "foreign_flow": {"denominator": 1, "totals_vnd": {"net": -10, "buy": 0, "sell": 10},
                         "net_buy_count": 0, "net_sell_count": 1, "ranking_net_desc": ["AAA"]},
        "price_foreign_flow": {"combinations": {"PRICE_DOWN|NET_SELL": 1}},
        "representative_tickers": {"tickers": ["AAA"], "categories": {
            "STRONGEST_PRICE_WITH_PARTICIPATION": {"selected": []}, "WEAKEST_PRICE_WITH_PARTICIPATION": {"selected": []}}},
        "market_state_evidence_table": [{"axis": "RECOVERED_BREADTH", "status": "MEASURED"}],
        "missingness_and_limitations": {"limitations": ["Historical PIT not qualified"]},
        "per_ticker": {"AAA": {"session_return": -0.01, "rvol20": 0.8, "technical_alignment": "MIXED",
                               "exchange_overlay": "HOSE", "industry_overlay": "TEST"}},
    }
    manifest_body = {"target_session": TARGET, "provider_calls": 0, "execution_mode": HISTORICAL_BACKFILL,
                     "qualification_boundary": "ALL_RECOVERY_RAW_AND_JOURNALS_REVERIFIED_BEFORE_ANALYSIS",
                     "reconstruction_identity": recovery["artifact_identity"],
                     "quality_identity": quality["artifact_identity"]}
    manifest_sha = digest(manifest_body)
    manifest = {**manifest_body, "manifest_content_sha256": manifest_sha,
                "manifest_identity": f"historical_backfill_session_market_analysis/v1:input_manifest:{manifest_sha}"}
    analysis = {"analysis_contract": "historical_backfill_session_market_analysis/v1",
                "operating_mode": HISTORICAL_BACKFILL, "source_mode": RECOVERY_REPLAY,
                "target_session": TARGET, "generated_at": EXECUTED_AT,
                "session_status": ["SESSION_RECONSTRUCTED", "HISTORICAL_BACKFILL", "NOT_PIT_QUALIFIED"],
                "temporal": {"target_session": TARGET, "executed_at": EXECUTED_AT, "known_on_target_session": False,
                             "pit_status": "NOT_PIT_QUALIFIED", "acquired_at_min": "2026-09-27T08:21:00+07:00",
                             "acquired_at_max": "2026-09-27T08:49:00+07:00"},
                "temporal_claim": "SESSION_RECONSTRUCTED_NOT_PIT_QUALIFIED",
                "m1_live_acceptance_eligible": False, "pit_friday_decision_reconstruction": False,
                "is_actionable": False, "publication": "LOCAL_SESSION_ARTIFACTS_ONLY",
                "input_manifest_identity": manifest["manifest_identity"],
                "reconstruction_identity": recovery["artifact_identity"],
                "canonical_content_sha256": digest(content), "content": content}
    return analysis, manifest, recovery, quality


def test_backfill_preserves_temporal_truth_and_dashboard_mode():
    outputs = build_outputs(*fixture())
    dash = outputs["dashboard_session.json"]
    assert dash["session"] == TARGET and dash["execution_date"] == "2026-09-27"
    assert dash["operating_mode"] == HISTORICAL_BACKFILL and dash["is_ordinary_daily"] is False
    assert dash["publication"] == "LOCAL_ONLY_NOT_DEPLOYED" and dash["latest_pointer"] == "NOT_UPDATED"
    assert dash["tickers"]["AAA"]["acquired_at"] == dash["tickers"]["AAA"]["knowledge_available_at"] == "2026-09-27T08:22:00+07:00"
    assert dash["temporal"]["pit_status"] == "NOT_PIT_QUALIFIED" and dash["temporal"]["known_on_target_session"] is False
    assert "HISTORICAL_BACKFILL" in dash["badge"].upper().replace(" ", "_") or "Historical backfill" in dash["badge"]
    assert outputs["research_posture.json"]["integrated_investment_decision"].startswith("NOT_EMITTED")
    assert outputs["ai_research_handoff.json"]["consumer_delivery"] == "NOT_ATTEMPTED"
    assert "NOT_PIT_QUALIFIED" in outputs["session_research_summary.md"]


def test_surface_fitness_narrows_dependent_uses_without_erasing_session_analysis():
    packet = build_outputs(*fixture())["evidence_packet.json"]
    fit = packet["surface_fitness"]
    assert fit == SURFACE_FITNESS
    assert fit["MARKET_SESSION_ANALYSIS"]["status"].startswith("ELIGIBLE")
    assert fit["TECHNICAL_SESSION_ANALYSIS"]["status"].startswith("ELIGIBLE")
    assert fit["FOREIGN_FLOW_ANALYSIS"]["status"] == "ELIGIBLE_QUALIFIED_CHAIN_COHORT_ONLY"
    assert fit["INTEGRATED_INVESTMENT_DECISION"]["status"] == "BLOCKED_FOR_TARGET_SESSION_PIT"
    assert fit["M1_LIVE_ACCEPTANCE"]["status"] == "NOT_ELIGIBLE"
    assert packet["m1_live_acceptance_eligible"] is False


def test_recovery_qualification_refuses_identity_and_pit_relabel():
    source = fixture()
    for mutate in (
        lambda a: a[2].__setitem__("artifact_identity", "recovery_session_market_reconstruction:other"),
        lambda a: a[0].__setitem__("temporal_claim", "KNOWN_AS_OF_TARGET_SESSION"),
        lambda a: a[0]["temporal"].__setitem__("known_on_target_session", True),
        lambda a: a[0].__setitem__("operating_mode", ORDINARY_DAILY),
        lambda a: a[2].__setitem__("publication", "ALLOWED"),
        lambda a: a[0]["content"]["breadth_and_returns"]["breadth"].__setitem__("advancing", 5),
    ):
        tampered = copy.deepcopy(source)
        mutate(tampered)
        with pytest.raises(ValueError, match="QUALIFICATION_FAILED"):
            build_outputs(*tampered)


def test_local_rerun_is_idempotent_and_conflicts_fail_closed(tmp_path):
    packet = build_outputs(*fixture())["evidence_packet.json"]
    path = tmp_path / "packet.json"
    write_stable(path, packet)
    before = path.read_bytes()
    write_stable(path, packet)
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match="IMMUTABLE_BACKFILL_CONFLICT"):
        write_stable(path, {"changed": True})


# ---------------------------------------------------------------------------------------------
# End to end: synthetic recovery -> qualification boundary -> backfill artifacts
# ---------------------------------------------------------------------------------------------


def _tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture()
def recovered(tmp_path, monkeypatch):
    monkeypatch.setattr(recovery_runner, "_foreign_flow_cohort", lambda enabled: list(harness.FF_COHORT) if enabled else [])
    env = harness.Env(tmp_path, ["FPT", "HPG", "PRI", "NOH", "REJ"])
    code, summary = env.run(harness.FakeDnse(harness._standard_ohlc(), harness._standard_ff()))
    assert code == 0 and summary["status"] == rr.RUN_COMPLETE

    def no_network(*_a, **_k):
        raise AssertionError("HISTORICAL_BACKFILL_MUST_NOT_CALL_A_PROVIDER")

    import dnse_bulk_market_data

    # Any provider path the backfill could reach is armed to fail the test.
    monkeypatch.setattr(rr, "governed_recovery_fetcher", no_network)
    monkeypatch.setattr(dnse_bulk_market_data, "fetch_capability_raw", no_network)
    return env


def _run(env, out: Path, now: str = EXECUTED_AT) -> tuple[int, dict]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = backfill_runner.main(["--target-session", TARGET, "--recovery-root", str(env.output.parent), "--out-root", str(out)],
                                    production_roots=[env.producer], now_iso=lambda: now)
    return code, json.loads(buf.getvalue())


def test_backfill_consumes_retained_recovery_without_reacquisition(recovered, tmp_path):
    env = recovered
    before = _tree(env.output.parent)
    out = tmp_path / "backfill" / TARGET
    code, summary = _run(env, out)
    assert code == 0, summary
    assert summary["provider_calls"] == 0 and summary["m1_live_acceptance_eligible"] is False
    assert _tree(env.output.parent) == before  # retained recovery evidence untouched
    assert list(env.producer.iterdir()) == []  # no producer/current/latest write

    result = json.loads((out / "analysis" / "deterministic_market_analysis.json").read_text(encoding="utf-8"))
    assert result["operating_mode"] == HISTORICAL_BACKFILL and result["source_mode"] == RECOVERY_REPLAY
    assert result["target_session"] == TARGET and result["temporal"]["execution_date"] == "2026-09-27"
    assert result["temporal"]["known_on_target_session"] is False and result["temporal"]["pit_status"] == "NOT_PIT_QUALIFIED"
    recon = env.output_json("recovery_session_market_reconstruction.json")
    assert result["temporal"]["acquired_at_max"] == recon["acquisition_time_semantics"]["acquired_at_max"]
    assert result["temporal"]["knowledge_available_at"] >= result["temporal"]["acquired_at_max"]
    assert result["content"]["cohorts"]["EXACT_SESSION_OBSERVED_COHORT"]["members"] == ["FPT", "HPG"]
    b = result["content"]["breadth_and_returns"]["breadth"]
    assert (b["advancing"], b["declining"], b["denominator"]) == (1, 1, 2)
    assert result["content"]["market_regime_breadth"]["rule_identity"] == "market_regime_breadth_context/v1"

    dash = json.loads((out / "session" / "dashboard_session.json").read_text(encoding="utf-8"))
    assert dash["operating_mode"] == HISTORICAL_BACKFILL and dash["is_ordinary_daily"] is False
    for t in ("FPT", "HPG"):
        assert dash["tickers"][t]["acquired_at"] == env.journal(t)["attempts"][-1]["acquired_at"]
        assert dash["tickers"][t]["knowledge_available_at"] == dash["tickers"][t]["acquired_at"]
        assert dash["tickers"][t]["target_session"] == TARGET


def test_historical_rerun_is_idempotent(recovered, tmp_path):
    out = tmp_path / "backfill" / TARGET
    assert _run(recovered, out)[0] == 0
    first = _tree(out)
    code, summary = _run(recovered, out, now="2026-09-28T09:00:00+07:00")
    assert code == 0 and summary["analysis_status"] == "UNCHANGED_IDEMPOTENT_RERUN"
    assert _tree(out) == first  # original generated_at and every byte retained


def test_changed_retained_backfill_content_fails_closed(recovered, tmp_path):
    out = tmp_path / "backfill" / TARGET
    assert _run(recovered, out)[0] == 0
    path = out / "analysis" / "deterministic_market_analysis.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["canonical_content_sha256"] = "0" * 64
    path.write_text(json.dumps(doc), encoding="utf-8")
    code, summary = _run(recovered, out)
    assert code == 2 and "IMMUTABLE_BACKFILL_CONFLICT" in summary["reason"]


def test_malformed_raw_recovery_evidence_fails_closed(recovered, tmp_path):
    env = recovered
    stem = harness._stem(env, "FPT")
    body = rr.body_path(stem)
    data = bytearray(body.read_bytes())
    data[len(data) // 2] ^= 0x01
    body.write_bytes(bytes(data))
    out = tmp_path / "backfill" / TARGET
    code, summary = _run(env, out)
    assert code == 2 and summary["status"] == "REFUSED"
    assert "JOURNAL_INTEGRITY:FPT" in summary["reason"]
    assert not (out / "session").exists()


def test_tampered_reconstruction_identity_fails_closed(recovered, tmp_path):
    env = recovered
    path = env.output / "recovery_session_market_reconstruction.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["descriptive_breadth"]["advancers"] += 1
    path.write_text(json.dumps(doc), encoding="utf-8")
    code, summary = _run(env, tmp_path / "backfill" / TARGET)
    assert code == 2 and "RECONSTRUCTION_IDENTITY_MISMATCH" in summary["reason"]


def test_wrong_target_session_is_refused(recovered, tmp_path):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = backfill_runner.main(["--target-session", "2026-09-24", "--recovery-root", str(recovered.output.parent),
                                     "--out-root", str(tmp_path / "bf")], production_roots=[recovered.producer])
    assert code == 2 and "TARGET_SESSION_MISMATCH" in json.loads(buf.getvalue())["reason"]


def test_backfill_root_inside_production_or_recovery_evidence_is_refused(recovered, tmp_path):
    for bad in (recovered.producer / "bf", recovered.output.parent / "bf"):
        code, summary = _run(recovered, bad)
        assert code == 2 and summary["reason"].startswith("RecoveryIsolationError")
    assert list(recovered.producer.iterdir()) == []


def test_recovery_replay_itself_stays_publication_forbidden(recovered):
    for name in ("recovery_session_market_reconstruction.json", "recovery_acquisition_quality.json", "recovery_foreign_flow_value.json"):
        doc = recovered.output_json(name)
        assert doc["publication"] == "FORBIDDEN" and doc["m1_live_acceptance_eligible"] is False
        assert doc["operating_mode"] == RECOVERY_REPLAY


def test_analysis_module_has_no_session_or_cohort_globals():
    for name in ("TARGET_SESSION", "FF_COHORT", "RECOVERY_ROOT", "EXPECTED_HEAD"):
        assert not hasattr(hbma, name)
