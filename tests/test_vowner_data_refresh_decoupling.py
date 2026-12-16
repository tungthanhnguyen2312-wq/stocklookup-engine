"""L3 V-OWNER data refresh decoupling, resource safeguards, rollback, and consumer E2E."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import openpyxl
import pytest

import stocklookup_core.research.canonical_daily_financial_v2_materialization as materialization
import stocklookup_core.financial.financial_v2_current_input_authority as fin_auth
from stocklookup_core.acquisition.feedback_publication_lock import publication_lock
from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT
from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
from stocklookup_core.financial.vietstock_owner_export_import import import_exports
from stocklookup_core.valuation import provider_research_valuation as d3
from tools.refresh_vietstock_owner_snapshot import resolve_retained_root, run_cli

import test_private_owner_surface as pos_base
import test_vietstock_owner_export_import as vowner_base

ROOT = Path(__file__).resolve().parents[1]
SESSION = pos_base.SESSION


def _sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_manifest(landing: Path, *, source_class: str = "V-OWNER", rights: str = OWNER_GRANT) -> None:
    lines = []
    for xlsx in sorted(landing.glob("*.xlsx")):
        lines.append(json.dumps({
            "file": xlsx.name,
            "sha256": _sha_file(xlsx),
            "source_class": source_class,
            "rights": rights,
        }, ensure_ascii=False))
    (landing / "MANIFEST.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _make_valid_export(path: Path, *, ticker: str = "HPG", pat_values: tuple[int, int, int] = (1000, 620, 480),
                       equity: int = 5000, disclosure_date: str = "01-11-2026") -> Path:
    book = openpyxl.Workbook()
    is_sheet = book.active
    is_sheet.title = "KẾT QUẢ KINH DOANH"
    periods = ["Năm/2025", "9 tháng/2026", "9 tháng/2025"]
    n = len(periods)
    for row in [
        ["BÁO CÁO TÀI CHÍNH"],
        ["Ngày cập nhật: 01/12/2026", "Đơn vị tính: 1 VND"],
        ["Mã CK", None, *([ticker] * n)],
        ["Kỳ/năm", None, *periods],
        ["Trạng thái hợp nhất", None, *(["Hợp nhất"] * n)],
        ["Trạng thái kiểm toán", None, "Kiểm toán", "Chưa kiểm toán", "Chưa kiểm toán"],
        ["Công ty kiểm toán", None, *(["Auditor"] * n)],
        ["Ý kiến kiểm toán", None, *(["Chấp nhận toàn phần"] * n)],
        ["Ngày công bố báo cáo", None, *([disclosure_date] * n)],
        ["Ngày ký kiểm toán", None, *([None] * n)],
        ["KẾT QUẢ KINH DOANH", "MS"],
        [vowner_base.REVENUE, "10", *[v * 10 for v in pat_values]],
        [vowner_base.PAT, None, *list(pat_values)],
    ]:
        is_sheet.append(row)

    bs_sheet = book.create_sheet("TÌNH HÌNH TÀI CHÍNH")
    for row in [
        ["BÁO CÁO TÀI CHÍNH"],
        ["Ngày cập nhật: 01/12/2026", "Đơn vị tính: 1 VND"],
        ["Mã CK", None, ticker],
        ["Kỳ/năm", None, "9 tháng/2026"],
        ["Trạng thái hợp nhất", None, "Hợp nhất"],
        ["Trạng thái kiểm toán", None, "Chưa kiểm toán"],
        ["Công ty kiểm toán", None, "Auditor"],
        ["Ý kiến kiểm toán", None, "Chấp nhận toàn phần"],
        ["Ngày công bố báo cáo", None, disclosure_date],
        ["Ngày ký kiểm toán", None, None],
        ["TÌNH HÌNH TÀI CHÍNH", "MS"],
        ["D. VỐN CHỦ SỞ HỮU", "400", equity],
        ["I. Vốn chủ sở hữu", "410", equity],
        ["TỔNG CỘNG TÀI SẢN", "270", equity * 2],
    ]:
        bs_sheet.append(row)

    book.save(path)
    book.close()
    return path


def _test_policy(rows_sha: str, facts_sha: str, *, limits: dict | None = None) -> dict:
    policy = owner_store.load_policy(ROOT)
    policy.update({
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "relative_path": f"{owner_store.STORE_RELATIVE_ROOT}/{rows_sha}",
    })
    if limits is not None:
        policy["resource_limits"] = limits
    return policy


def test_seed_fallback_when_active_pointer_absent_including_3file_layout(tmp_path):
    landing = tmp_path / "seed"
    landing.mkdir()
    xlsx = _make_valid_export(landing / "seed.xlsx", pat_values=(1000, 620, 480))
    manifest = import_exports([xlsx], tmp_path / "norm")[0]
    norm_dir = tmp_path / "norm" / manifest["snapshot_sha256"]
    retained = tmp_path / "retained"
    seed_dir = retained / owner_store.STORE_RELATIVE_ROOT / manifest["rows_sha256"]
    seed_dir.mkdir(parents=True)
    # Existing retained snapshots (e.g., 31-ticker Production) omit conflicts.jsonl.
    for fname in ("manifest.json", "observations.jsonl", "research_facts.jsonl"):
        (seed_dir / fname).write_bytes((norm_dir / fname).read_bytes())

    pin = _test_policy(manifest["rows_sha256"], manifest["facts_sha256"])
    rows, meta = d3.load_owner_snapshot(retained_root=retained, pin=pin)
    assert len(rows) > 0
    assert meta is not None
    assert meta["rows_sha256"] == manifest["rows_sha256"]
    assert meta["facts_sha256"] == manifest["facts_sha256"]
    assert meta["snapshot_identity"] == owner_store.snapshot_identity(manifest["rows_sha256"], manifest["facts_sha256"])
    assert meta["selection_source"] == "EXPLICIT_PIN"

    # When ACTIVE_SNAPSHOT.json is absent, resolve_active_snapshot uses TRACKED_POLICY_FALLBACK.
    resolved_default = owner_store.resolve_active_snapshot(retained_root=retained, repo_root=ROOT)
    assert resolved_default is not None
    assert resolved_default["selection_source"] == "TRACKED_POLICY_FALLBACK"


def test_refresh_cli_dry_run_activate_idempotent_status_and_rollback(tmp_path):
    retained = tmp_path / "retained"
    landing_a = tmp_path / "landing_a"
    landing_a.mkdir()
    _make_valid_export(landing_a / "a.xlsx", pat_values=(1000, 620, 480))
    _write_manifest(landing_a)

    # --dry-run validates without writing into retained_root.
    dry = subprocess.run(
        [sys.executable, str(ROOT / "tools/refresh_vietstock_owner_snapshot.py"),
         str(landing_a), "--retained-root", str(retained), "--dry-run", "--require-manifest"],
        capture_output=True, text=True, check=False,
    )
    assert dry.returncode == 0, dry.stderr
    dry_payload = json.loads(dry.stdout)
    assert dry_payload["status"] == "VALIDATED_DRY_RUN"
    assert not (retained / owner_store.STORE_RELATIVE_ROOT).exists()

    # Activate Snapshot A via CLI subprocess.
    act_a = subprocess.run(
        [sys.executable, str(ROOT / "tools/refresh_vietstock_owner_snapshot.py"),
         str(landing_a), "--retained-root", str(retained), "--require-manifest"],
        capture_output=True, text=True, check=False,
    )
    assert act_a.returncode == 0, act_a.stderr
    res_a = json.loads(act_a.stdout)
    assert res_a["status"] == "ACTIVATED"
    snap_a_sha = res_a["active_snapshot"]["rows_sha256"]
    snap_a_bytes = (retained / owner_store.STORE_RELATIVE_ROOT / snap_a_sha / "observations.jsonl").read_bytes()

    # Idempotent re-run reports ALREADY_ACTIVE.
    rerun_a = run_cli([str(landing_a), "--retained-root", str(retained)], repo_root=ROOT)
    assert rerun_a["status"] == "ALREADY_ACTIVE"

    # Activate distinct Snapshot B; Snapshot A stays untouched and becomes previous_snapshot.
    landing_b = tmp_path / "landing_b"
    landing_b.mkdir()
    _make_valid_export(landing_b / "b.xlsx", pat_values=(2000, 700, 500), equity=8000)
    _write_manifest(landing_b)
    res_b = run_cli([str(landing_b), "--retained-root", str(retained), "--require-manifest"], repo_root=ROOT)
    assert res_b["status"] == "ACTIVATED"
    snap_b_sha = res_b["active_snapshot"]["rows_sha256"]
    assert snap_b_sha != snap_a_sha
    assert res_b["previous_snapshot"]["rows_sha256"] == snap_a_sha
    assert (retained / owner_store.STORE_RELATIVE_ROOT / snap_a_sha / "observations.jsonl").read_bytes() == snap_a_bytes

    # --status reports Snapshot B verified=True.
    status_res = run_cli(["--status", "--retained-root", str(retained)], repo_root=ROOT)
    assert status_res["status"] == "ACTIVE" and status_res["verified"] is True
    assert status_res["active_snapshot"]["rows_sha256"] == snap_b_sha
    assert status_res["active_snapshot"]["selection_source"] == "ACTIVE_SNAPSHOT_POINTER"

    # --rollback restores Snapshot A atomically.
    rb_res = run_cli(["--rollback", "--retained-root", str(retained)], repo_root=ROOT)
    assert rb_res["status"] == "ROLLED_BACK"
    assert rb_res["active_snapshot"]["rows_sha256"] == snap_a_sha

    # --activate can re-activate Snapshot B directly from retained store.
    react_b = run_cli(["--activate", snap_b_sha, "--retained-root", str(retained)], repo_root=ROOT)
    assert react_b["status"] == "ACTIVATED"
    assert react_b["active_snapshot"]["rows_sha256"] == snap_b_sha


def test_dev_worktree_refuses_implicit_retained_root(monkeypatch, tmp_path):
    monkeypatch.delenv("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT", raising=False)
    monkeypatch.delenv("STOCK_LOOKUP_WORKSPACE_PROFILE", raising=False)
    with pytest.raises(ValueError, match="RETAINED_EVIDENCE_ROOT_REQUIRED"):
        resolve_retained_root(None, repo_root=tmp_path / "worktrees" / "l3-test")


def test_corrupt_pointer_fails_closed_without_falling_back_to_seed(tmp_path):
    retained = tmp_path / "retained"
    landing = tmp_path / "landing"
    landing.mkdir()
    _make_valid_export(landing / "a.xlsx", pat_values=(1000, 620, 480))
    res = run_cli([str(landing), "--retained-root", str(retained)], repo_root=ROOT)
    assert res["status"] == "ACTIVATED"
    pointer = owner_store.active_pointer_path(retained)
    pointer.write_text("{corrupt-json", encoding="utf-8")

    rows, meta = d3.load_owner_snapshot(retained_root=retained, repo_root=ROOT)
    assert rows == [] and meta is None
    assert d3.resolve_owner_snapshot_metadata(retained_root=retained, repo_root=ROOT) is None
    status = run_cli(["--status", "--retained-root", str(retained)], repo_root=ROOT)
    assert status["status"] == "INVALID" and status["verified"] is False


def test_rejects_malformed_conflicting_incomplete_unauthorized_and_locked_without_corrupting_active(tmp_path):
    retained = tmp_path / "retained"
    good = tmp_path / "good"
    good.mkdir()
    _make_valid_export(good / "good.xlsx", pat_values=(1000, 620, 480))
    res = run_cli([str(good), "--retained-root", str(retained)], repo_root=ROOT)
    assert res["status"] == "ACTIVATED"
    pointer_path = owner_store.active_pointer_path(retained)
    pointer_before = pointer_path.read_bytes()

    # 1. Malformed XLSX (non-zip bytes)
    bad_zip = tmp_path / "bad_zip"
    bad_zip.mkdir()
    (bad_zip / "bad.xlsx").write_bytes(b"not-a-zip")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools/refresh_vietstock_owner_snapshot.py"),
         str(bad_zip), "--retained-root", str(retained)],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 1 and "V_OWNER_INPUT_MALFORMED_XLSX" in proc.stderr
    assert pointer_path.read_bytes() == pointer_before

    # 2. Conflicting restatement across files
    conflict_dir = tmp_path / "conflict"
    conflict_dir.mkdir()
    _make_valid_export(conflict_dir / "c1.xlsx", pat_values=(1000, 620, 480))
    _make_valid_export(conflict_dir / "c2.xlsx", pat_values=(1000, 600, 480))
    with pytest.raises(ValueError, match="V_OWNER_SNAPSHOT_CONFLICTS_PRESENT"):
        run_cli([str(conflict_dir), "--retained-root", str(retained)], repo_root=ROOT)
    assert pointer_path.read_bytes() == pointer_before

    # 3. Incomplete export with 0 usable facts (missing YTD/quarter operands)
    incomplete_dir = tmp_path / "incomplete"
    incomplete_dir.mkdir()
    vowner_base.workbook(incomplete_dir / "gap.xlsx", ["Quý 1/2026"], [100])
    with pytest.raises(ValueError, match="V_OWNER_SNAPSHOT_INCOMPLETE_NO_USABLE_FACTS"):
        run_cli([str(incomplete_dir), "--retained-root", str(retained)], repo_root=ROOT)
    assert pointer_path.read_bytes() == pointer_before

    # 4. Unauthorized MANIFEST.jsonl (V-AUTO) & tampered hash
    unauth = tmp_path / "unauth"
    unauth.mkdir()
    _make_valid_export(unauth / "u.xlsx", pat_values=(1000, 620, 480))
    _write_manifest(unauth, source_class="V-AUTO")
    with pytest.raises(ValueError, match="V_OWNER_MANIFEST_UNAUTHORIZED"):
        run_cli([str(unauth), "--retained-root", str(retained)], repo_root=ROOT)
    _write_manifest(unauth, source_class="V-OWNER", rights="UNKNOWN_GRANT")
    with pytest.raises(ValueError, match="V_OWNER_MANIFEST_UNAUTHORIZED"):
        run_cli([str(unauth), "--retained-root", str(retained)], repo_root=ROOT)
    _write_manifest(unauth, source_class="V-OWNER", rights=OWNER_GRANT)
    text = (unauth / "MANIFEST.jsonl").read_text(encoding="utf-8").replace('"sha256": "', '"sha256": "0', 1)
    # Keep 64-hex length by replacing first two chars of sha256
    entry = json.loads((unauth / "MANIFEST.jsonl").read_text(encoding="utf-8").splitlines()[0])
    entry["sha256"] = ("0" if entry["sha256"][0] != "0" else "1") + entry["sha256"][1:]
    (unauth / "MANIFEST.jsonl").write_text(json.dumps(entry) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="V_OWNER_MANIFEST_HASH_MISMATCH"):
        run_cli([str(unauth), "--retained-root", str(retained)], repo_root=ROOT)
    assert pointer_path.read_bytes() == pointer_before

    # 5. Unauthorized rights registry
    with pytest.raises(ValueError, match="V_OWNER_RIGHTS_UNAUTHORIZED"):
        owner_store.verify_owner_rights(ROOT, rights={"schema": "provider_research_valuation_rights/v1", "grants": []})

    # 6. Cross-process lock contention refuses without mutating ACTIVE_SNAPSHOT.json
    lock_target = owner_store.store_root(retained) / ".vowner-refresh.lock"
    with publication_lock(lock_target, blocking=False):
        locked_proc = subprocess.run(
            [sys.executable, str(ROOT / "tools/refresh_vietstock_owner_snapshot.py"),
             str(good), "--retained-root", str(retained)],
            capture_output=True, text=True, check=False,
        )
        assert locked_proc.returncode == 1 and "FEEDBACK_PUBLICATION_BUSY" in locked_proc.stderr
    assert pointer_path.read_bytes() == pointer_before


def test_resource_limits_enforced_at_refresh_and_runtime_load(tmp_path):
    retained = tmp_path / "retained"
    good = tmp_path / "good"
    good.mkdir()
    _make_valid_export(good / "good.xlsx", pat_values=(1000, 620, 480))
    res = run_cli([str(good), "--retained-root", str(retained)], repo_root=ROOT)
    assert res["status"] == "ACTIVATED"
    pointer_path = owner_store.active_pointer_path(retained)
    pointer_before = pointer_path.read_bytes()

    # Zip-bomb guard (uncompressed size > max_xlsx_uncompressed_bytes)
    bomb_dir = tmp_path / "bomb"
    bomb_dir.mkdir()
    _make_valid_export(bomb_dir / "bomb.xlsx", pat_values=(1000, 620, 480))
    tight_limits = {**owner_store.DEFAULT_RESOURCE_LIMITS, "max_xlsx_uncompressed_bytes": 100}
    with pytest.raises(ValueError, match="V_OWNER_INPUT_OVERSIZED:uncompressed_bytes"):
        owner_store.validate_xlsx_inputs([bomb_dir / "bomb.xlsx"], limits=tight_limits)

    # Too many files / file bytes / total bytes
    with pytest.raises(ValueError, match="V_OWNER_INPUT_OVERSIZED:xlsx_file_count"):
        owner_store.validate_xlsx_inputs(
            [bomb_dir / "bomb.xlsx", good / "good.xlsx"],
            limits={**owner_store.DEFAULT_RESOURCE_LIMITS, "max_xlsx_files": 1},
        )
    with pytest.raises(ValueError, match="V_OWNER_INPUT_OVERSIZED:file_bytes"):
        owner_store.validate_xlsx_inputs(
            [bomb_dir / "bomb.xlsx"],
            limits={**owner_store.DEFAULT_RESOURCE_LIMITS, "max_xlsx_file_bytes": 10},
        )

    # Snapshot-level limits enforced at both refresh AND runtime load
    two_dir = tmp_path / "two_tickers"
    two_dir.mkdir()
    _make_valid_export(two_dir / "hpg.xlsx", ticker="HPG", pat_values=(1000, 620, 480))
    _make_valid_export(two_dir / "ssi.xlsx", ticker="FPT", pat_values=(1200, 700, 500))
    res_two = run_cli([str(two_dir), "--retained-root", str(retained)], repo_root=ROOT)
    pointer_two_before = pointer_path.read_bytes()
    snap_dir = retained / res_two["active_snapshot"]["relative_path"]
    manifest = json.loads((snap_dir / "manifest.json").read_bytes())
    base_pin = _test_policy(manifest["rows_sha256"], manifest["facts_sha256"])
    for limit_key, err_part in (
        ("max_observations_bytes", "observations.jsonl"),
        ("max_facts_bytes", "research_facts.jsonl"),
        ("max_observation_count", "observation_count"),
        ("max_fact_count", "fact_count"),
        ("max_usable_facts", "usable_fact_count"),
        ("max_ticker_count", "ticker_count"),
    ):
        pin_over = {**base_pin, "resource_limits": {**owner_store.DEFAULT_RESOURCE_LIMITS, limit_key: 1}}
        with pytest.raises(ValueError, match=f"V_OWNER_SNAPSHOT_OVERSIZED:{err_part}"):
            owner_store.verify_snapshot_dir(snap_dir, pin_over)
        # Runtime loader fails closed (returns []) when resource bound is exceeded.
        rows, meta = d3.load_owner_snapshot(retained_root=retained, pin=pin_over)
        assert rows == [] and meta is None
    assert pointer_path.read_bytes() == pointer_two_before


def test_end_to_end_consumers_switch_snapshots_without_code_or_pin_changes(tmp_path, monkeypatch):
    """Financial Engine, Valuation, and Private Dashboard all receive active snapshot identity."""
    retained = tmp_path / "retained"
    authority = fin_auth.resolve(ROOT)
    engine_artifact = {"artifact_identity": "financial_analysis_context/v2:test", "records": {}, "coverage": {"ticker_denominator": 1}}
    monkeypatch.setattr(materialization, "build_compact_product", lambda **_: {
        "artifact_identity": "financial_analysis_product_integration/v1:test",
        "records": {"HPG": {"status": "AVAILABLE"}},
        "financial_analysis_market_summary": {"compact_coverage": 1, "absent_coverage": 0},
        "coverage": {"zero_silent_ticker_drops": True},
    })
    monkeypatch.setattr(materialization, "build_peer_context", lambda **_: {})
    monkeypatch.setattr(materialization, "_official_equity_overlay", lambda _: [])
    monkeypatch.setattr(materialization, "_load_dual_reader_ttm_research_overlay", lambda **_: {"state": "OFF"})

    raw_val = {
        "artifact_identity": "market_wide_current_valuation/v1:test",
        "valuation_session": SESSION,
        "records": {
            "HPG": {
                "entity_class": "corporate",
                "share_basis_input": {
                    "value": 100,
                    "research_proxy_eligible": True,
                    "retained_evidence": {"unit": "shares"},
                    "observation_date": SESSION,
                    "authority": "OFFICIAL_REGISTERED_SHARES",
                    "status": "OFFICIAL_REGISTERED_SHARES",
                },
                "metrics": {
                    "market_cap": {
                        "value": 20000,
                        "status": "RESEARCH_USABLE",
                        "monetary_basis": {
                            "currency": "VND",
                            "basis_status": "RESEARCH_CONTRACT_QUALIFIED",
                            "multiplier_to_vnd": 1,
                        },
                    },
                },
            },
        },
    }
    applicability = {"artifact_identity": "entity:test", "records": {"HPG": {"applicability_status": "RESOLVED", "entity_class": "corporate"}}}

    # Activate Snapshot A (PAT TTM = 1140)
    landing_a = tmp_path / "landing_a"
    landing_a.mkdir()
    _make_valid_export(landing_a / "hpg_a.xlsx", ticker="HPG", pat_values=(1000, 620, 480), equity=5000, disclosure_date="01-11-2026")
    _write_manifest(landing_a)
    res_a = run_cli([str(landing_a), "--retained-root", str(retained), "--require-manifest"], repo_root=ROOT)
    snap_a_id = res_a["active_snapshot"]["snapshot_identity"]

    session_a = materialization.build_session_artifact(
        root=retained, decision_session=SESSION, product_tickers=["HPG"],
        requested_at=f"{SESSION}T15:00:00+07:00", authority=authority, engine_artifact=engine_artifact,
    )
    assert session_a["vietstock_owner_snapshot"]["snapshot_identity"] == snap_a_id
    val_a = materialization.build_evaluated_valuation_artifact(
        engine_artifact=engine_artifact, raw_valuation_artifact=raw_val,
        product_tickers=["HPG"], requested_at=f"{SESSION}T15:00:00+07:00",
        entity_applicability_artifact=applicability, semantic_rows=[],
        decision_session=SESSION, vietstock_owner_retained_root=retained,
        official_financial_facts=[],
    )
    assert val_a["vietstock_owner_snapshot"]["snapshot_identity"] == snap_a_id
    pe_a = val_a["records"]["HPG"]["methods"]["P/E_TTM"]
    assert pe_a["provider"] == "VietstockOwner"
    assert pe_a["value"] == pytest.approx(20000 / 1140)
    assert pe_a["source_fact_refs"][0]["snapshot_identity"] == snap_a_id
    # Public Dashboard still denies V-OWNER numbers.
    pub_a = d3.project_surface({"valuation": {"method_diagnostics": val_a["records"]["HPG"]["methods"]}}, surface="PUBLIC_DASHBOARD")
    assert pub_a["valuation"]["method_diagnostics"]["P/E_TTM"]["distribution_status"] == "DENY"
    assert pub_a["valuation"]["method_diagnostics"]["P/E_TTM"]["value"] is None

    # Write evaluated artifact into retained root and materialize Private Dashboard.
    eval_path = lvi.source_path(retained, SESSION)
    eval_path.parent.mkdir(parents=True, exist_ok=True)
    eval_path.write_text(json.dumps(val_a, ensure_ascii=False), encoding="utf-8")
    runtime, web, output, op_dir = pos_base._make_runtime_fixture(tmp_path / "dash_a")
    (web / lvi.MOUNT_PAGE).write_text(
        '<!DOCTYPE html><html><head></head><body><main>' + lvi.MOUNT_ANCHOR + '</div></main></body></html>\n',
        encoding="utf-8",
    )
    dash_a = pos_base._materialize(
        session=SESSION, runtime_root=runtime, web_dir=web, output_dir=output,
        operation_dir=op_dir, retained_evidence_root=retained,
        explicit_held_tickers=["HPG"], ensure_runtime=False, run_dashboard_tools=False,
    )
    assert dash_a["local_valuation_index"]["vietstock_owner_snapshot"]["snapshot_identity"] == snap_a_id
    idx_a = json.loads((output / "data/local_valuation_index.json").read_text(encoding="utf-8"))
    assert idx_a["source"]["vietstock_owner_snapshot"]["snapshot_identity"] == snap_a_id
    assert idx_a["rows"][0]["metrics"]["pe_ttm"]["value"] == pytest.approx(20000 / 1140)

    # Activate Snapshot B (PAT TTM = 2000 + 700 - 500 = 2200) WITHOUT changing repo HEAD or pins.
    landing_b = tmp_path / "landing_b"
    landing_b.mkdir()
    _make_valid_export(landing_b / "hpg_b.xlsx", ticker="HPG", pat_values=(2000, 700, 500), equity=8000, disclosure_date="04-12-2026")
    _write_manifest(landing_b)
    res_b = run_cli([str(landing_b), "--retained-root", str(retained), "--require-manifest"], repo_root=ROOT)
    snap_b_id = res_b["active_snapshot"]["snapshot_identity"]
    assert snap_b_id != snap_a_id

    session_b = materialization.build_session_artifact(
        root=retained, decision_session=SESSION, product_tickers=["HPG"],
        requested_at=f"{SESSION}T15:00:00+07:00", authority=authority, engine_artifact=engine_artifact,
    )
    assert session_b["vietstock_owner_snapshot"]["snapshot_identity"] == snap_b_id
    assert session_b["financial_v2_engine_identity"] == session_a["financial_v2_engine_identity"]

    val_b = materialization.build_evaluated_valuation_artifact(
        engine_artifact=engine_artifact, raw_valuation_artifact=raw_val,
        product_tickers=["HPG"], requested_at=f"{SESSION}T15:00:00+07:00",
        entity_applicability_artifact=applicability, semantic_rows=[],
        decision_session=SESSION, vietstock_owner_retained_root=retained,
        official_financial_facts=[],
    )
    assert val_b["vietstock_owner_snapshot"]["snapshot_identity"] == snap_b_id
    pe_b = val_b["records"]["HPG"]["methods"]["P/E_TTM"]
    assert pe_b["value"] == pytest.approx(20000 / 2200)
    assert pe_b["source_fact_refs"][0]["snapshot_identity"] == snap_b_id

    eval_path.write_text(json.dumps(val_b, ensure_ascii=False), encoding="utf-8")
    runtime_b, web_b, output_b, op_dir_b = pos_base._make_runtime_fixture(tmp_path / "dash_b")
    (web_b / lvi.MOUNT_PAGE).write_text(
        '<!DOCTYPE html><html><head></head><body><main>' + lvi.MOUNT_ANCHOR + '</div></main></body></html>\n',
        encoding="utf-8",
    )
    dash_b = pos_base._materialize(
        session=SESSION, runtime_root=runtime_b, web_dir=web_b, output_dir=output_b,
        operation_dir=op_dir_b, retained_evidence_root=retained,
        explicit_held_tickers=["HPG"], ensure_runtime=False, run_dashboard_tools=False,
    )
    assert dash_b["local_valuation_index"]["vietstock_owner_snapshot"]["snapshot_identity"] == snap_b_id
    build_info_b = json.loads((output_b / "data/build_info.json").read_text(encoding="utf-8"))
    assert build_info_b["local_valuation_index"]["vietstock_owner_snapshot"]["snapshot_identity"] == snap_b_id


def test_partial_export_blocks_coverage_loss_while_superset_and_replace_all_succeed(tmp_path):
    """Normal refresh requires preserving active ticker coverage; --replace-all permits intentional drops."""
    retained = tmp_path / "retained"
    two_dir = tmp_path / "two_tickers"
    two_dir.mkdir()
    _make_valid_export(two_dir / "hpg.xlsx", ticker="HPG", pat_values=(1000, 620, 480))
    _make_valid_export(two_dir / "fpt.xlsx", ticker="FPT", pat_values=(1200, 700, 500))
    _write_manifest(two_dir)

    res_two = run_cli([str(two_dir), "--retained-root", str(retained), "--require-manifest"], repo_root=ROOT)
    assert res_two["status"] == "ACTIVATED"
    assert res_two["refresh_mode"] == "COVERAGE_PRESERVING_FULL_SET"
    assert res_two["coverage_delta"]["candidate_usable_ticker_count"] == 2
    snap_two_sha = res_two["active_snapshot"]["rows_sha256"]
    pointer_path = owner_store.active_pointer_path(retained)
    pointer_before = pointer_path.read_bytes()
    store_dir = owner_store.store_root(retained)
    dirs_before = {p.name for p in store_dir.iterdir() if p.is_dir()}

    # Partial 1-ticker export (only HPG, dropping FPT) fails closed in both --dry-run and live refresh.
    partial_dir = tmp_path / "partial_one"
    partial_dir.mkdir()
    _make_valid_export(partial_dir / "hpg_new.xlsx", ticker="HPG", pat_values=(1500, 750, 500))
    _write_manifest(partial_dir)
    for extra in (["--dry-run"], []):
        with pytest.raises(ValueError, match="V_OWNER_COVERAGE_LOSS_BLOCKED:existing_usable=2:candidate_usable=1:dropped_count=1:dropped=FPT"):
            run_cli([str(partial_dir), "--retained-root", str(retained), "--require-manifest", *extra], repo_root=ROOT)
    assert pointer_path.read_bytes() == pointer_before
    assert {p.name for p in store_dir.iterdir() if p.is_dir()} == dirs_before

    # Superset 3-ticker export (HPG + FPT + VNM) succeeds without --replace-all.
    three_dir = tmp_path / "three_tickers"
    three_dir.mkdir()
    _make_valid_export(three_dir / "hpg.xlsx", ticker="HPG", pat_values=(1500, 750, 500))
    _make_valid_export(three_dir / "fpt.xlsx", ticker="FPT", pat_values=(1200, 700, 500))
    _make_valid_export(three_dir / "vnm.xlsx", ticker="VNM", pat_values=(1800, 900, 600))
    _write_manifest(three_dir)
    res_three = run_cli([str(three_dir), "--retained-root", str(retained), "--require-manifest"], repo_root=ROOT)
    assert res_three["status"] == "ACTIVATED"
    assert res_three["refresh_mode"] == "COVERAGE_PRESERVING_FULL_SET"
    assert res_three["coverage_delta"]["added_tickers"] == ["VNM"]
    assert res_three["coverage_delta"]["dropped_tickers"] == []
    snap_three_sha = res_three["active_snapshot"]["rows_sha256"]

    # Explicit --replace-all allows intentional full replacement with fewer tickers in dry-run and live.
    dry_replace = run_cli(
        [str(partial_dir), "--retained-root", str(retained), "--dry-run", "--replace-all"],
        repo_root=ROOT,
    )
    assert dry_replace["status"] == "VALIDATED_DRY_RUN"
    assert dry_replace["refresh_mode"] == "EXPLICIT_FULL_REPLACEMENT"
    assert dry_replace["coverage_delta"]["dropped_usable_tickers"] == ["FPT", "VNM"]

    act_replace = run_cli(
        [str(partial_dir), "--retained-root", str(retained), "--replace-all"],
        repo_root=ROOT,
    )
    assert act_replace["status"] == "ACTIVATED"
    assert act_replace["refresh_mode"] == "EXPLICIT_FULL_REPLACEMENT"
    assert act_replace["previous_snapshot"]["rows_sha256"] == snap_three_sha

    # --rollback restores the prior 3-ticker snapshot even though it adds back previously dropped tickers,
    # and rolling back from 3-ticker to 2-ticker also succeeds unconditionally.
    rb_three = run_cli(["--rollback", "--retained-root", str(retained)], repo_root=ROOT)
    assert rb_three["status"] == "ROLLED_BACK"
    assert rb_three["active_snapshot"]["rows_sha256"] == snap_three_sha

    act_three_to_two = run_cli(
        ["--activate", snap_two_sha, "--retained-root", str(retained), "--replace-all"],
        repo_root=ROOT,
    )
    assert act_three_to_two["status"] == "ACTIVATED"
    rb_from_two = run_cli(["--rollback", "--retained-root", str(retained)], repo_root=ROOT)
    assert rb_from_two["status"] == "ROLLED_BACK"
    assert rb_from_two["active_snapshot"]["rows_sha256"] == snap_three_sha


def test_partial_export_blocks_coverage_loss_over_seeded_policy_fallback(tmp_path):
    """Coverage preservation also protects an on-disk TRACKED_POLICY_FALLBACK snapshot when ACTIVE_SNAPSHOT.json is absent."""
    retained = tmp_path / "retained"
    seed_src = tmp_path / "seed_src"
    seed_src.mkdir()
    _make_valid_export(seed_src / "hpg.xlsx", ticker="HPG", pat_values=(1000, 620, 480))
    _make_valid_export(seed_src / "fpt.xlsx", ticker="FPT", pat_values=(1200, 700, 500))
    manifests = import_exports(sorted(seed_src.glob("*.xlsx")), tmp_path / "norm")
    combined = next(m for m in manifests if m["snapshot_kind"] == "SOURCE_SET")

    policy = owner_store.load_policy(ROOT)
    src_dir = tmp_path / "norm" / combined["snapshot_sha256"]
    rows_sha = combined["rows_sha256"]
    facts_sha = combined["facts_sha256"]
    real_seed = owner_store.snapshot_folder(retained, rows_sha, policy)
    real_seed.mkdir(parents=True)
    for fname in ("manifest.json", "observations.jsonl", "research_facts.jsonl"):
        (real_seed / fname).write_bytes((src_dir / fname).read_bytes())
    patched_policy = {
        **policy,
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "relative_path": f"{owner_store.STORE_RELATIVE_ROOT}/{rows_sha}",
    }
    orig_load_policy = owner_store.load_policy
    try:
        owner_store.load_policy = lambda repo_root=None: dict(patched_policy)
        partial_dir = tmp_path / "partial"
        partial_dir.mkdir()
        _make_valid_export(partial_dir / "hpg.xlsx", ticker="HPG", pat_values=(1500, 700, 450))
        with pytest.raises(ValueError, match="V_OWNER_COVERAGE_LOSS_BLOCKED:existing_usable=2:candidate_usable=1:dropped_count=1:dropped=FPT"):
            owner_store.refresh_from_exports([partial_dir], retained, repo_root=ROOT)
        assert not owner_store.active_pointer_path(retained).exists()
    finally:
        owner_store.load_policy = orig_load_policy


def test_session_freezes_active_snapshot_and_retained_replay_stays_immutable(tmp_path, monkeypatch):
    """If ACTIVE_SNAPSHOT.json flips mid-session, Valuation/Dashboard keep session-frozen Snapshot A, and replay stays pinned."""
    retained = tmp_path / "retained"
    authority = fin_auth.resolve(ROOT)
    engine_artifact = {"artifact_identity": "financial_analysis_context/v2:test", "records": {}, "coverage": {"ticker_denominator": 1}}
    monkeypatch.setattr(materialization, "build_compact_product", lambda **_: {
        "artifact_identity": "financial_analysis_product_integration/v1:test",
        "records": {"HPG": {"status": "AVAILABLE"}},
        "financial_analysis_market_summary": {"compact_coverage": 1, "absent_coverage": 0},
        "coverage": {"zero_silent_ticker_drops": True},
    })
    monkeypatch.setattr(materialization, "build_peer_context", lambda **_: {})
    monkeypatch.setattr(materialization, "_official_equity_overlay", lambda _: [])
    monkeypatch.setattr(materialization, "_load_dual_reader_ttm_research_overlay", lambda **_: {"state": "OFF"})

    raw_val = {
        "artifact_identity": "market_wide_current_valuation/v1:test",
        "valuation_session": SESSION,
        "records": {
            "HPG": {
                "entity_class": "corporate",
                "share_basis_input": {
                    "value": 100,
                    "research_proxy_eligible": True,
                    "retained_evidence": {"unit": "shares"},
                    "observation_date": SESSION,
                    "authority": "OFFICIAL_REGISTERED_SHARES",
                    "status": "OFFICIAL_REGISTERED_SHARES",
                },
                "metrics": {
                    "market_cap": {
                        "value": 20000,
                        "status": "RESEARCH_USABLE",
                        "monetary_basis": {
                            "currency": "VND",
                            "basis_status": "RESEARCH_CONTRACT_QUALIFIED",
                            "multiplier_to_vnd": 1,
                        },
                    },
                },
            },
        },
    }
    applicability = {"artifact_identity": "entity:test", "records": {"HPG": {"applicability_status": "RESOLVED", "entity_class": "corporate"}}}

    landing_a = tmp_path / "landing_a"
    landing_a.mkdir()
    _make_valid_export(landing_a / "hpg_a.xlsx", ticker="HPG", pat_values=(1000, 620, 480), equity=5000, disclosure_date="01-11-2026")
    res_a = run_cli([str(landing_a), "--retained-root", str(retained)], repo_root=ROOT)
    snap_a_id = res_a["active_snapshot"]["snapshot_identity"]
    snap_a_dir = retained / res_a["active_snapshot"]["relative_path"]

    # Step 1 of Daily freezes Snapshot A inside financial_session_artifact.
    session_a = materialization.build_session_artifact(
        root=retained, decision_session=SESSION, product_tickers=["HPG"],
        requested_at=f"{SESSION}T15:00:00+07:00", authority=authority, engine_artifact=engine_artifact,
    )
    assert session_a["vietstock_owner_snapshot"]["snapshot_identity"] == snap_a_id

    # Flip ACTIVE_SNAPSHOT.json to Snapshot B BEFORE Valuation builds in the same Daily session.
    landing_b = tmp_path / "landing_b"
    landing_b.mkdir()
    _make_valid_export(landing_b / "hpg_b.xlsx", ticker="HPG", pat_values=(2000, 700, 500), equity=8000, disclosure_date="04-12-2026")
    res_b = run_cli([str(landing_b), "--retained-root", str(retained)], repo_root=ROOT)
    assert res_b["active_snapshot"]["snapshot_identity"] != snap_a_id

    val_frozen = materialization.build_evaluated_valuation_artifact(
        engine_artifact=engine_artifact, raw_valuation_artifact=raw_val,
        product_tickers=["HPG"], requested_at=f"{SESSION}T15:00:00+07:00",
        entity_applicability_artifact=applicability, semantic_rows=[],
        decision_session=SESSION, vietstock_owner_retained_root=retained,
        official_financial_facts=[],
        divergence_financial_materialization=session_a,
    )
    assert val_frozen["vietstock_owner_snapshot"]["snapshot_identity"] == snap_a_id
    assert val_frozen["vietstock_owner_snapshot"]["session_frozen"] is True
    assert val_frozen["records"]["HPG"]["methods"]["P/E_TTM"]["value"] == pytest.approx(20000 / 1140)

    # Retained replay using Snapshot A's directory & manifest still reproduces Snapshot A even while B is active.
    manifest_a = json.loads((snap_a_dir / "manifest.json").read_bytes())
    replay_pin = owner_store._pin_from_manifest(manifest_a, owner_store.load_policy(ROOT))
    assert replay_pin["snapshot_identity"] == snap_a_id
    replay_rows, replay_meta = d3.load_owner_snapshot(snapshot_dir=snap_a_dir, pin=replay_pin)
    assert len(replay_rows) > 0
    assert replay_meta["snapshot_identity"] == snap_a_id
    assert replay_meta["selection_source"] == "EXPLICIT_PIN"
