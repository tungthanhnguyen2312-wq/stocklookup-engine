"""Check live owners and numerical behavior independently of the relocation map."""
import json
from pathlib import Path
import subprocess
import sys

from _flow_velocity import velocity

ROOT = Path(__file__).resolve().parents[1]


def test_tactical_cold_runner_and_offline_cards_do_not_load_replay_or_excel(tmp_path):
    program = """
import sys
sys.path.insert(0, sys.argv[1])
from tools import run_tactical_reversal_prospective_shadow_collection
from stocklookup_core.decision import company_research_cards
assert not any(m.startswith("tools.replay.tactical") for m in sys.modules)
assert "stocklookup_core.tactical.watchlist_tactical_entry_classifier" not in sys.modules
assert "stocklookup_core.decision.vowner_fundamental_trends" not in sys.modules
assert "openpyxl" not in sys.modules
"""
    subprocess.run([sys.executable, "-B", "-c", program, str(ROOT)], cwd=tmp_path, check=True)


def test_six_retired_names_share_the_capacity_archive():
    layout = json.loads((ROOT / "config/repository_layout.json").read_bytes())
    wave = layout["root_consolidation_v10"]
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    transition = receipt["major_consolidation_20261215_corrective"]
    assert wave["source_sha256_lf"] == transition["removed_source_sha256_lf"]
    assert wave["base_commit"] == transition["base_commit"]
    assert wave["relocations"].keys() == wave["source_sha256_lf"].keys()
    assert len(wave["relocations"]) == 6 and not wave["retained_historical_interfaces"]
    for old, new in wave["relocations"].items():
        assert not (ROOT / old).exists() and old not in layout["grandfathered_root_python"]
        assert layout["relocations"][old] == new and new in transition["added_source_paths"]


def test_flow_projects_the_verified_snapshot_once(tmp_path, monkeypatch):
    import stocklookup_core.decision.canonical_current_product_projections as projections
    import stocklookup_core.evidence.dnse_foreign_flow_store as store

    session = "2026-09-23"
    observation = dict(ticker="HPG", session_date=session, observed_at=session + " 15:00:00.000",
                       foreign_buy_value=100, foreign_sell_value=40, provenance={})
    reads = []

    def read(root, ticker):
        reads.append(ticker)
        return [observation]

    monkeypatch.setattr(store, "read_observations", read)
    result = projections.materialize_current_flow_price_divergence_shadow(
        root=tmp_path, runtime_root_override=tmp_path, session=session,
        velocity_artifact=velocity(session), flow_cohort_tickers=frozenset({"HPG"}))
    assert reads == ["HPG"]
    assert result["records"][0]["flow"]["state"] == "NET_FOREIGN_BUY"
    monkeypatch.setattr(store, "read_observations", lambda *_: [observation, observation])
    duplicate = store.build_series(tmp_path, "HPG", reference_session_date=session)
    refusal = store.verify_current_series(duplicate, "HPG", session)
    assert "no_conflicting_same_session_observation" in refusal["failing_checks"]


def test_replay_and_research_use_the_same_feature_calculation():
    from stocklookup_core.research import market_analysis_artifact as owner
    from tools.replay.market_data_recovery import cross_sectional_export as replay
    assert replay.compute_vectorized_market_features is owner.compute_vectorized_features
    assert replay._sanitize is owner._sanitize


def test_v11_shared_valuation_helper():
    from stocklookup_core.valuation import financial_institution_valuation as fi
    from stocklookup_core.valuation import long_term_earnings_productivity as lt
    assert fi._num is lt._num


def test_v12_retired_entrypoints():
    layout = json.loads((ROOT / "config/repository_layout.json").read_bytes())
    wave = layout["root_consolidation_v12"]
    assert len(wave["relocations"]) == 3
    for old, new in wave["relocations"].items():
        assert not (ROOT / old).exists() and old not in layout["grandfathered_root_python"]
        assert (ROOT / new).is_file() and ((ROOT / new).parent / "__init__.py").is_file()
    for removed in ("official_document_acquisition.py", "build_frontend.bat", "sync_and_push.bat"):
        assert not (ROOT / removed).exists() and removed not in layout["grandfathered_root_python"]
    assert "official_document_acquisition.py" not in layout["compatibility_entrypoints"]


def test_v13_relocated_pit_ca_and_risk_family():
    layout = json.loads((ROOT / "config/repository_layout.json").read_bytes())
    wave = layout["root_consolidation_v13"]
    assert len(wave["relocations"]) == 10
    for old, new in wave["relocations"].items():
        assert not (ROOT / old).exists() and old not in layout["grandfathered_root_python"]
        assert layout["relocations"][old] == new and (ROOT / new).is_file()
