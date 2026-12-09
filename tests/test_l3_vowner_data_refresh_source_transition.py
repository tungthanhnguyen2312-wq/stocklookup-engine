"""L3 V-OWNER data refresh decoupling capacity successor: exact predecessor conservation and source pins."""
import hashlib
import json
from pathlib import Path

from _capacity_receipt_chain import STANDARD_SUCCESSORS, peel_one, receipt_bytes
from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
from tools import check_owner_daily_host_preflight as preflight
from tools.refresh_vietstock_owner_snapshot import run_cli

ROOT = Path(__file__).resolve().parents[1]
NAME = "l3_vowner_data_refresh_corrective"
ARCHIVE = ROOT / "tests/fixtures/l3_vowner_data_refresh_v1_sources"
CHANGED = [
    "canonical_daily_financial_v2_materialization.py",
    "config/vietstock_owner_research_snapshot.json",
    "stocklookup_core/decision/private_local_valuation_index.py",
    "stocklookup_core/decision/private_owner_surface.py",
    "stocklookup_core/valuation/provider_research_valuation.py",
    "tools/replay_provider_research_valuation.py",
]
ADDED = [
    "stocklookup_core/financial/vietstock_owner_snapshot_store.py",
    "tools/refresh_vietstock_owner_snapshot.py",
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def test_corrective_conserves_predecessor_and_all_bounds():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    names = list(receipt)
    index = names.index(NAME)
    assert names[index + 1:] == list(STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(NAME) + 1:])[:len(names) - index - 1]
    for later in reversed(names[index + 1:]):
        receipt = peel_one(receipt, later)
    correction = receipt[NAME]
    assert correction["predecessor_corrective"] == "l2_current_share_basis_corrective"
    assert correction["changed_source_paths"] == CHANGED
    assert correction["added_source_paths"] == ADDED
    prior = peel_one(receipt, NAME)
    before = (ARCHIVE / "owner_daily_capacity_qualification.json.txt").read_bytes().replace(b"\r\n", b"\n")
    assert receipt_bytes(prior) == before
    for name, digest in correction["prior_source_sha256_lf"].items():
        assert sha((ARCHIVE / (name.replace("/", "__") + ".txt")).read_bytes()) == digest
        assert prior["source_sha256"][name] == digest
    for name, digest in {**correction["active_source_sha256_lf"], **correction["added_source_sha256_lf"]}.items():
        assert receipt["source_sha256"][name] == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
    for key in ("iid_max_bytes", "qualified_iid", "measurement_basis"):
        assert prior[key] == receipt[key]


def test_live_sources_match_active_and_added_pins_when_last():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    if list(receipt)[-1] != NAME:
        return
    pins = {**receipt[NAME]["active_source_sha256_lf"], **receipt[NAME]["added_source_sha256_lf"]}
    for name, digest in pins.items():
        assert sha((ROOT / name).read_bytes()) == digest
    assert preflight.capacity_qualification(ROOT)["source_matches"] is True


def test_activating_distinct_snapshot_preserves_capacity_source_pins(tmp_path):
    import test_vietstock_owner_export_import as base

    before_qual = preflight.capacity_qualification(ROOT)
    assert before_qual["source_matches"] is True
    policy_before = (ROOT / owner_store.POLICY_RELATIVE_PATH).read_bytes()

    landing = tmp_path / "landing"
    landing.mkdir()
    base.workbook(landing / "aaa.xlsx", ["Năm/2025", "9 tháng/2026", "9 tháng/2025"], [1000, 620, 480], tickers=["AAA"] * 3)
    retained = tmp_path / "retained"
    result = run_cli([str(landing), "--retained-root", str(retained)], repo_root=ROOT)
    assert result["status"] == "ACTIVATED"

    after_qual = preflight.capacity_qualification(ROOT)
    assert after_qual == before_qual
    assert (ROOT / owner_store.POLICY_RELATIVE_PATH).read_bytes() == policy_before
