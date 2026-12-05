"""Rights isolation and usable modern handoff regression controls."""
import hashlib
import json

import pytest

from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT, contains_raw_export
from stocklookup_core.research import ai_handoff_publication as handoff


def metric():
    return {"method_id": "P/E_TTM", "value": 7, "formula": "market_cap/parent_profit_ttm",
            "tier": "PROVIDER_RESEARCH", "provider": "VietstockOwner",
            "rights_grant_ids": [OWNER_GRANT], "source_fact_refs": [{"fact_id": "synthetic:one"}]}


def source(path):
    path.mkdir()
    bundle = {"schema_version": "ai_research_session_bundle/v1", "session": "2026-12-04",
              "producer_head": "a" * 40, "operation_identity": "daily_research_session_operation:one"}
    raw = json.dumps(bundle).encode()
    manifest = {"schema_version": "ai_research_bundle_manifest/v1", "session": "2026-12-04",
                "producer_head": bundle["producer_head"], "operation_identity": bundle["operation_identity"],
                "files": {"ai_research_session_bundle.json": {"sha256": hashlib.sha256(raw).hexdigest()}}}
    (path / "ai_research_session_bundle.json").write_bytes(raw)
    (path / "ai_research_bundle_manifest.json").write_text(json.dumps(manifest))
    (path / handoff.OPPORTUNITY_QUEUE).write_text('{"artifact_identity":"queue:synthetic"}')
    return manifest


def test_independent_metadata_is_not_a_raw_provider_export():
    payload = {"valuation_methods": {"P/E_TTM": metric()},
               "momentum_context": {"reference_window": {"observations": 20}}}
    assert contains_raw_export(payload)  # The global source/public prohibition is unchanged.
    assert handoff.owner_private_research_allowed(payload)
    assert not handoff.owner_private_research_allowed({**payload, "raw_rows": [{"secret": 42}]})
    assert not handoff.owner_private_research_allowed({**payload, "observations": [{"secret": 42}]})


def test_summary_requires_granted_known_shape_and_matching_local_method():
    item = metric()
    basis = {k: item[k] for k in ("tier", "provider", "rights_grant_ids", "formula", "source_fact_refs")}
    basis.update(method="P/E_TTM", claim="CURRENT_RESEARCH_TTM_MULTIPLE")
    payload = {"valuation_methods": {"P/E_TTM": item}, "valuation": {"pe_basis": basis}}
    assert handoff.owner_private_research_allowed(payload)
    assert not handoff.owner_private_research_allowed({**basis, "unreviewed_body": "secret"})
    bad = {**basis, "source_fact_refs": [{"fact_id": "different"}]}
    assert not handoff.owner_private_research_allowed({**payload, "valuation": {"pe_basis": bad}})
    assert not handoff.owner_private_research_allowed({**basis, "rights_grant_ids": []})


@pytest.mark.parametrize("mutation", ["placeholder", "unknown_schema", "hash", "session", "lineage", "empty"])
def test_required_unusable_core_is_never_ready_and_cannot_mutate_git(tmp_path, mutation):
    directory = tmp_path / "source"
    source(directory)
    path = directory / "ai_research_session_bundle.json"
    item = json.loads(path.read_text())
    if mutation == "placeholder":
        item = {"availability": "UNAVAILABLE"}
    elif mutation == "unknown_schema":
        item["schema_version"] = "unsupported/v99"
    elif mutation == "hash":
        item["injected"] = 1
    elif mutation == "session":
        item["session"] = "2026-12-03"
    elif mutation == "lineage":
        item["operation_identity"] = "different"
    else:
        item = {}
    path.write_text(json.dumps(item))
    _, package = handoff.build_package(directory, "2026-12-04")
    assert package["status"] == "NOT_READY_FOR_AI"
    assert package["usability_errors"]
    target = tmp_path / "must-not-exist"
    with pytest.raises(handoff.HandoffPublicationError, match="REQUIRED_ARTIFACT_NOT_USABLE"):
        handoff.publish(target, directory, "2026-12-04", local_only=True)
    assert not target.exists()


def test_missing_declared_brief_cannot_be_ready(tmp_path):
    directory = tmp_path / "source"
    manifest = source(directory)
    manifest["daily_integrated_decision_brief_identity"] = "brief:declared"
    (directory / "ai_research_bundle_manifest.json").write_text(json.dumps(manifest))
    _, package = handoff.build_package(directory, "2026-12-04")
    assert package["status"] == "NOT_READY_FOR_AI"
    assert "DECLARED_DAILY_BRIEF_MISSING" in package["usability_errors"]


def test_required_nonobject_and_malformed_json_fail_closed(tmp_path):
    directory = tmp_path / "source"
    source(directory)
    path = directory / "ai_research_session_bundle.json"
    path.write_text("[]")
    with pytest.raises(handoff.HandoffPublicationError, match="REQUIRED_ARTIFACT_SCHEMA"):
        handoff.build_package(directory, "2026-12-04")

    path.write_text("{")
    with pytest.raises(json.JSONDecodeError):
        handoff.build_package(directory, "2026-12-04")


def test_required_queue_placeholder_is_not_ready(tmp_path):
    directory = tmp_path / "source"
    source(directory)
    (directory / handoff.OPPORTUNITY_QUEUE).write_text('{"availability":"UNAVAILABLE"}')
    _, package = handoff.build_package(directory, "2026-12-04")
    assert package["status"] == "NOT_READY_FOR_AI"


def test_current_session_cannot_downgrade_to_preschema_transport(tmp_path):
    directory = tmp_path / "source"
    directory.mkdir()
    for name in handoff.REQUIRED:
        (directory / name).write_text(json.dumps({"artifact_identity": "legacy:test"}))
    _, package = handoff.build_package(directory, "2026-12-04")
    assert package["status"] == "NOT_READY_FOR_AI"
    assert "MODERN_REQUIRED_SCHEMA_MISSING" in package["usability_errors"]


def test_legacy_false_ready_receipt_is_rejected_before_network(tmp_path, monkeypatch):
    monkeypatch.setattr(handoff, "_git", lambda *args: pytest.fail("network/Git must not run"))
    published = {"package": {"status": "READY_FOR_AI", "lineage": {
        "restricted_source_status": {"withheld_files": ["ai_research_session_bundle.json"]}}}}
    with pytest.raises(handoff.HandoffPublicationError, match="REQUIRED_ARTIFACT_NOT_USABLE"):
        handoff.verify_remote_publication(tmp_path, published)


def test_unproven_compact_copy_is_isolated_with_new_transport_hashes(tmp_path):
    directory = tmp_path / "source"
    manifest = source(directory)
    bundle_path = directory / "ai_research_session_bundle.json"
    bundle = json.loads(bundle_path.read_bytes())
    full = metric()
    compact = {k: full[k] for k in ("method_id", "value", "tier", "provider")}
    unproven = {**compact, "method_id": "EPS", "value": 999}
    bundle["owner_focus_research_contexts"] = [{"ticker": "ZZZ", "integrated_decision_v1": {
        "valuation_methods": {"P/E_TTM": compact, "EPS": unproven},
        "valuation_context_summary": {"research_metrics": {"P/E_TTM": full}},
    }}]
    raw = json.dumps(bundle).encode()
    bundle_path.write_bytes(raw)
    original_hash = hashlib.sha256(raw).hexdigest()
    manifest["files"]["ai_research_session_bundle.json"]["sha256"] = original_hash
    manifest_path = directory / "ai_research_bundle_manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    original_manifest = manifest_path.read_bytes()
    files, package = handoff.build_package(directory, "2026-12-04")
    assert package["status"] == "READY_FOR_AI"
    projected = json.loads(files["ai_research_session_bundle.json"])
    methods = projected["owner_focus_research_contexts"][0]["integrated_decision_v1"]["valuation_methods"]
    assert methods["P/E_TTM"] == compact
    assert methods["EPS"]["status"] == "UNAVAILABLE" and "value" not in methods["EPS"]
    proof = projected["private_transport_projection"]
    assert proof["source_bundle_sha256"] == original_hash
    assert proof["withheld_method_pointers"] == [
        "#/owner_focus_research_contexts/0/integrated_decision_v1/valuation_methods/EPS"]
    new_hash = hashlib.sha256(files["ai_research_session_bundle.json"]).hexdigest()
    projected_manifest = json.loads(files["ai_research_bundle_manifest.json"])
    assert projected_manifest["files"]["ai_research_session_bundle.json"]["sha256"] == new_hash
    assert new_hash == package["files"]["ai_research_session_bundle.json"] != original_hash
    assert bundle_path.read_bytes() == raw and manifest_path.read_bytes() == original_manifest


def test_current_iid_excess_does_not_inherit_old_tree_profile():
    from tools import check_owner_daily_host_preflight as host
    from test_daily_immediate_resource_recovery import observation
    supplied = observation()
    supplied["retained"]["iid"]["file_bytes"] = 2475560867
    supplied["available_physical_bytes"] = int(9.813 * 1024**3)
    result = host.evaluate(supplied)
    assert result["dimensions"]["physical"]["capacity_basis"] == "LEGACY_IID_MODEL"
    assert result["classification"] != "READY"
    assert result["capacity_admission"]["qualified_current_scale"] is False
    assert result["dimensions"]["physical"]["green_min_bytes"] > int(9.813 * 1024**3)


def test_p0_capacity_recovery_qualifies_20261204_scale_under_seven_gib_and_fails_closed():
    from tools import check_owner_daily_host_preflight as host
    from test_daily_immediate_resource_recovery import observation

    gib = 1024**3
    qual = host.capacity_qualification(host.ROOT)
    assert qual["source_matches"] is True
    assert qual["tree_ceiling_iid_max_bytes"] == 2475560867
    assert qual["tree_ceiling_profile"] == host.P0_RECOVERY_TREE_STATUS
    assert qual["tree_ceiling_bytes"] == 7 * gib

    supplied = observation()
    supplied["retained"]["iid"]["file_bytes"] = 2475560867
    supplied["available_physical_bytes"] = int(8.25 * gib)
    supplied["available_commit_bytes"] = int(10.25 * gib)
    supplied["capacity_qualification"].update(qual)
    ready = host.evaluate(supplied)
    assert ready["classification"] == "READY"
    assert ready["runtime_capacity_guard_required"] is True
    assert ready["dimensions"]["physical"]["capacity_basis"] == "QUALIFIED_GUARDED_TREE_CEILING"
    assert ready["dimensions"]["physical"]["green_min_bytes"] == int(8.25 * gib)
    assert ready["dimensions"]["commit"]["green_min_bytes"] == int(10.25 * gib)
    assert ready["capacity_admission"]["child_tree_commit_ceiling_bytes"] == 7 * gib
    assert ready["capacity_admission"]["child_process_commit_ceiling_bytes"] == 7 * gib
    assert ready["capacity_admission"]["qualified_iid_max_bytes"] == 2475560867
    assert ready["capacity_admission"]["tree_ceiling_qualified_iid_max_bytes"] == 2475560867

    oversize = observation()
    oversize["retained"]["iid"]["file_bytes"] = 2475560868
    oversize["available_physical_bytes"] = int(9.813 * gib)
    oversize["capacity_qualification"].update(qual)
    res_oversize = host.evaluate(oversize)
    assert res_oversize["dimensions"]["physical"]["capacity_basis"] == "LEGACY_IID_MODEL"
    assert res_oversize["capacity_admission"]["qualified_current_scale"] is False

    for bad_key, bad_val in (
        ("source_matches", False),
        ("tree_ceiling_profile", "UNQUALIFIED_PROFILE"),
        ("tree_ceiling_bytes", 8 * gib),
        ("tree_ceiling_bytes", 6 * gib),
        ("tree_ceiling_bytes", True),
    ):
        tampered = observation()
        tampered["retained"]["iid"]["file_bytes"] = 2475560867
        tampered["available_physical_bytes"] = int(8.25 * gib)
        tampered["capacity_qualification"].update(qual)
        tampered["capacity_qualification"][bad_key] = bad_val
        res_bad = host.evaluate(tampered)
        assert res_bad["dimensions"]["physical"]["capacity_basis"] == "LEGACY_IID_MODEL"
        assert res_bad["capacity_admission"]["qualified_current_scale"] is False


def test_p0_source_transition_conserves_prior_bytes_and_refuses_tampering(tmp_path):
    import hashlib
    import json
    import shutil
    import subprocess
    import pytest
    from tools import verify_retention_reader_transition as transition

    spec = transition._p0_handoff_capacity_spec(transition.ROOT if hasattr(transition, "ROOT") else __import__("pathlib").Path(__file__).resolve().parents[1])
    root = __import__("pathlib").Path(__file__).resolve().parents[1]
    assert spec is not None
    manifest_target = tmp_path / transition.P0_HANDOFF_CAPACITY_MANIFEST
    manifest_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / transition.P0_HANDOFF_CAPACITY_MANIFEST, manifest_target)
    for relative, row in spec["sources"].items():
        archive_target = tmp_path / row["archive"]
        archive_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / row["archive"], archive_target)
        prior = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{relative}"], cwd=root).replace(b"\r\n", b"\n")
        live = transition._phase0_storage_survival_prior_bytes(
            root, relative, (root / relative).read_bytes().replace(b"\r\n", b"\n"))
        assert hashlib.sha256(prior).hexdigest() == row["prior_sha256_lf"]
        assert hashlib.sha256(live).hexdigest() == row["active_sha256_lf"]
        assert transition._p0_handoff_capacity_prior_bytes(tmp_path, relative, live) == prior
        assert transition._p0_handoff_capacity_prior_bytes(tmp_path, relative, prior) == prior
        with pytest.raises(ValueError, match="P0_HANDOFF_CAPACITY_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._p0_handoff_capacity_prior_bytes(tmp_path, relative, live + b"# tampered\n")
        archive_target.write_bytes(prior + b"# tampered\n")
        with pytest.raises(ValueError, match="P0_HANDOFF_CAPACITY_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._p0_handoff_capacity_prior_bytes(tmp_path, relative, live)
        shutil.copyfile(root / row["archive"], archive_target)
    bad_spec = dict(spec, scope="UNBOUNDED")
    manifest_target.write_text(json.dumps(bad_spec), encoding="utf-8")
    with pytest.raises(ValueError, match="P0_HANDOFF_CAPACITY_SOURCE_TRANSITION_SCOPE_INVALID"):
        transition._p0_handoff_capacity_spec(tmp_path)
