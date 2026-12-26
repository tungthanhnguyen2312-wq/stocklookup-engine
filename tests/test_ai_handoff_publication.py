from __future__ import annotations
import atexit, hashlib, json, shutil, subprocess, tempfile
from pathlib import Path
import stocklookup_core.research.ai_handoff_publication as handoff
import pytest
from stocklookup_core.research.ai_handoff_publication import HandoffPublicationError, build_package, publish, verify_remote_publication

_TEMPLATE_DIR: Path | None = None
_TEMPLATE_REPO: Path | None = None
_TEMPLATE_REMOTE_PAIR: tuple[Path, Path] | None = None
_TEMPLATE_REMOTE_UNAVAILABLE = False


def _ensure_template_dir() -> Path:
    global _TEMPLATE_DIR
    if _TEMPLATE_DIR is None:
        _TEMPLATE_DIR = Path(tempfile.mkdtemp(prefix="sl_handoff_tpl_"))
        atexit.register(shutil.rmtree, _TEMPLATE_DIR, True)
    return _TEMPLATE_DIR


def _template_repo() -> Path:
    global _TEMPLATE_REPO
    if _TEMPLATE_REPO is None:
        tpl = _ensure_template_dir() / "repo"
        tpl.mkdir()
        git(tpl, "init", "-q")
        git(tpl, "config", "user.email", "test@example.com")
        git(tpl, "config", "user.name", "Test")
        (tpl / "README.md").write_text("x\n")
        git(tpl, "add", "README.md")
        git(tpl, "commit", "-qm", "init")
        _TEMPLATE_REPO = tpl
    return _TEMPLATE_REPO


def _template_remote_pair() -> tuple[Path, Path] | None:
    global _TEMPLATE_REMOTE_PAIR, _TEMPLATE_REMOTE_UNAVAILABLE
    if _TEMPLATE_REMOTE_UNAVAILABLE:
        return None
    if _TEMPLATE_REMOTE_PAIR is None:
        base = _ensure_template_dir() / "remote_pair"
        base.mkdir()
        tpl_repo = base / "repo"
        shutil.copytree(_template_repo(), tpl_repo)
        tpl_remote = base / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(tpl_remote)], check=True, capture_output=True)
        git(tpl_repo, "branch", "-M", "main")
        git(tpl_repo, "remote", "add", "origin", str(tpl_remote))
        push = subprocess.run(["git", "-C", str(tpl_repo), "push", "-u", "origin", "main"], capture_output=True)
        if push.returncode != 0:
            _TEMPLATE_REMOTE_UNAVAILABLE = True
            return None
        _TEMPLATE_REMOTE_PAIR = (tpl_repo, tpl_remote)
    return _TEMPLATE_REMOTE_PAIR


def git(path,*args): subprocess.run(["git","-C",str(path),*args],check=True,capture_output=True)
def source(path, *, version="one"):
    path.mkdir()
    (path/"ai_research_session_bundle.json").write_text(json.dumps({"artifact_identity":"bundle:"+version}),encoding="utf-8")
    (path/"daily_opportunity_decision_queue_artifact.json").write_text(json.dumps({"artifact_identity":"queue:"+version}),encoding="utf-8")
    (path/"ai_research_bundle_manifest.json").write_text(json.dumps({"artifact_identity":"manifest:"+version,"producer_head":"producer:"+version,"operation_identity":"operation:"+version,"daily_product_identity":"product:"+version}),encoding="utf-8")
def repo(path):
    # Each test gets its own isolated copy of the template repository.
    shutil.copytree(_template_repo(), path)
def legacy(path):
    old=path/"sessions"/"2026-08-28"; old.mkdir(parents=True)
    for name in ("ai_research_session_bundle.json","daily_opportunity_decision_queue_artifact.json","ai_research_bundle_manifest.json"):
        (old/name).write_text(json.dumps({"legacy":name}),encoding="utf-8")
    (old/"HANDOFF.md").write_text("legacy\n",encoding="utf-8")
    git(path,"add","sessions"); git(path,"commit","-qm","legacy session")
    return {p.name:p.read_bytes() for p in old.iterdir()}
def prior(path):
    bundle=path/"2026-08-27"/"prior-build"/"ai_research_session_bundle.json"; bundle.parent.mkdir(parents=True); bundle.write_text(json.dumps({"session":"2026-08-27"}),encoding="utf-8"); return bundle


def test_previous_bundle_released_after_validation_with_identical_package(tmp_path, monkeypatch):
    import gc
    import weakref

    s = tmp_path / "source"
    source(s)
    previous = prior(tmp_path / "prior")
    previous.write_text(json.dumps({"session": "2026-08-27", "previous_probe": True,
        "records": [{"label": "retained", "nested": [None, False, -0.0, 1e-9]}] * 100}), encoding="utf-8")
    brief = tmp_path / "brief.json"
    brief.write_text(json.dumps({"artifact_identity": "brief:one",
        "comparison_metadata": {"comparison_session": "2026-08-27"}}), encoding="utf-8")
    integrated = tmp_path / "integrated.json"
    integrated.write_text(json.dumps({"artifact_identity": "integrated:one",
        "previous_qualified_session": "2026-08-27"}), encoding="utf-8")
    paths = [s / name for name in handoff.REQUIRED] + [previous, brief, integrated]
    original_bytes = {path: path.read_bytes() for path in paths}
    loads = handoff.json.loads
    manifest_lineage = handoff._manifest_lineage
    previous_ref = None
    released_before_next_parse = False

    class PreviousGraph(dict):
        pass

    def probe_loads(text):
        nonlocal previous_ref, released_before_next_parse
        if previous_ref is not None:
            gc.collect()
            assert previous_ref() is None, "previous graph retained into the next parse"
            released_before_next_parse = True
        parsed = loads(text)
        if isinstance(parsed, dict) and parsed.get("previous_probe"):
            parsed = PreviousGraph(parsed)
            previous_ref = weakref.ref(parsed)
        return parsed

    def probe_lineage(manifest, checkpoint):
        gc.collect()
        assert previous_ref is not None and previous_ref() is None
        return manifest_lineage(manifest, checkpoint)

    monkeypatch.setattr(handoff.json, "loads", probe_loads)
    monkeypatch.setattr(handoff, "_manifest_lineage", probe_lineage)
    files, payload = build_package(s, "2026-08-28", previous=previous, producer_checkpoint="abc",
        decision_brief=brief, daily_integrated_decision_brief=integrated)
    assert released_before_next_parse
    assert {path: path.read_bytes() for path in paths} == original_bytes
    assert {name: entry.read_bytes() for name, entry in files.items()} == {
        **{name: original_bytes[s / name] for name in handoff.REQUIRED},
        "previous_session_bundle_2026-08-27.json": original_bytes[previous],
        "next_session_decision_brief.json": original_bytes[brief],
        "daily_integrated_decision_brief.json": original_bytes[integrated],
    }
    assert payload["files"] == {name: hashlib.sha256(entry.read_bytes()).hexdigest()
                                for name, entry in files.items()}
    # Captured from the pre-release builder: covers package/build hashes and all lineage.
    assert hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == \
        "facbc8290330eb407fdc5a0952fdd6cfb281c02b4e6fdfc9bf3fa3aa8f3305f9"


def test_previous_bundle_still_rejects_unsafe_pointers(tmp_path):
    s = tmp_path / "source"
    source(s)
    previous = prior(tmp_path / "prior")
    previous.write_text(json.dumps({"nested": [{"path": "C:/private/bundle"}]}), encoding="utf-8")
    with pytest.raises(HandoffPublicationError, match="HANDOFF_ABSOLUTE_PATH_FORBIDDEN:previous_session_bundle_"):
        build_package(s, "2026-08-28", previous=previous)

def test_versioned_build_preserves_legacy_updates_latest_and_is_idempotent(tmp_path):
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r); old=legacy(r); previous=prior(tmp_path/"prior")
    first=publish(r,s,"2026-08-28",previous=previous,producer_checkpoint="abc",push=False)
    build=first["package"]["handoff_build_id"]; target=r/first["immutable_session_path"]
    assert target.is_dir() and build in target.as_posix()
    assert {p.name:p.read_bytes() for p in (r/"sessions"/"2026-08-28").iterdir() if p.is_file()} == old
    latest=json.loads((r/"LATEST.json").read_text())
    assert latest["handoff_build_id"] == build
    assert latest["immutable_session_path"] == first["immutable_session_path"]
    assert latest["handoff_commit"] == first["immutable_handoff_commit"]
    assert latest["previous_session"] == "2026-08-27"
    assert publish(r,s,"2026-08-28",previous=previous,producer_checkpoint="abc",push=False)["status"] == "NO_OP_ALREADY_PUBLISHED"

def test_same_build_with_mutated_bytes_fails_closed(tmp_path):
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    first=publish(r,s,"2026-08-28",producer_checkpoint="abc",push=False)
    target=r/first["immutable_session_path"]/"ai_research_session_bundle.json"; target.write_text('{"mutated":true}',encoding="utf-8")
    with pytest.raises(HandoffPublicationError,match="HANDOFF_BUILD_CONFLICT"):
        publish(r,s,"2026-08-28",producer_checkpoint="abc",push=False)

def test_second_legitimate_build_for_same_session_is_separate_and_deterministic(tmp_path):
    one,two,r=tmp_path/"one",tmp_path/"two",tmp_path/"repo"; source(one,version="one"); source(two,version="two"); repo(r)
    assert build_package(one,"2026-08-28",producer_checkpoint="abc")[1]["handoff_build_id"] == build_package(one,"2026-08-28",producer_checkpoint="abc")[1]["handoff_build_id"]
    first=publish(r,one,"2026-08-28",producer_checkpoint="abc",push=False)
    first_bytes={p.name:p.read_bytes() for p in (r/first["immutable_session_path"]).iterdir()}
    second=publish(r,two,"2026-08-28",producer_checkpoint="def",push=False)
    assert first["immutable_session_path"] != second["immutable_session_path"]
    assert {p.name:p.read_bytes() for p in (r/first["immutable_session_path"]).iterdir()} == first_bytes
    assert json.loads((r/"LATEST.json").read_text())["handoff_build_id"] == second["package"]["handoff_build_id"]

def test_absolute_paths_are_rejected(tmp_path):
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    (s/"ai_research_session_bundle.json").write_text(json.dumps({"path":"D:\\private\\bundle"}),encoding="utf-8")
    with pytest.raises(HandoffPublicationError,match="ABSOLUTE_PATH"):
        publish(r,s,"2026-08-28",push=False)

def test_compact_financial_identity_chain_is_validated_without_full_engine_dump(tmp_path):
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    identity="financial_analysis_context/v2:abc"
    (s/"ai_research_session_bundle.json").write_text(json.dumps({"financial_analysis":{"source_context_identity":identity,"market_summary":{"source_context_identity":identity},"ticker_index":{"AAA":{"status":"AVAILABLE"}}}}),encoding="utf-8")
    (s/"ai_research_bundle_manifest.json").write_text(json.dumps({"producer_head":"p","operation_identity":"o","daily_product_identity":"d","financial_analysis_source_context_identity":identity}),encoding="utf-8")
    _, payload=build_package(s,"2026-08-28",producer_checkpoint="abc")
    assert payload["lineage"]["financial_analysis_source_context_identity"] == identity
    (s/"ai_research_bundle_manifest.json").write_text(json.dumps({"financial_analysis_source_context_identity":"other"}),encoding="utf-8")
    with pytest.raises(HandoffPublicationError,match="FINANCIAL_ANALYSIS_IDENTITY_CHAIN"):
        build_package(s,"2026-08-28",producer_checkpoint="abc")

def test_decision_brief_is_optional_and_additive(tmp_path):
    """A caller that never passes decision_brief sees byte-identical behavior (opt-in only)."""
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    without=build_package(s,"2026-08-28",producer_checkpoint="abc")
    assert "next_session_decision_brief.json" not in without[0]
    assert "next_session_decision_brief.json" not in without[1]["files"]

def test_decision_brief_included_when_supplied(tmp_path):
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    brief=tmp_path/"next_session_decision_brief.json"; brief.write_text(json.dumps({"artifact_identity":"next_session_decision_brief:abc123"}),encoding="utf-8")
    result=publish(r,s,"2026-08-28",producer_checkpoint="abc",push=False,decision_brief=brief)
    assert (r/result["immutable_session_path"]/"next_session_decision_brief.json").is_file()
    assert result["package"]["lineage"]["next_session_decision_brief_identity"]=="next_session_decision_brief:abc123"
    latest=json.loads((r/"LATEST.json").read_text())
    assert latest["decision_brief_sha256"]==result["package"]["files"]["next_session_decision_brief.json"]

def test_comparison_metadata_propagates_into_lineage_and_latest_json(tmp_path):
    """SESSION_REGISTRY_PROMOTION_AND_COMPARISON_SEMANTICS_CORRECTIVE_V1: whatever
    comparison_metadata next_session_decision_brief.json carries must survive, additively,
    into both the handoff package's lineage and the published LATEST.json pointer."""
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    comparison_metadata={"comparison_session":"2026-08-26","comparison_session_role":"DISTANT_PREVIOUS_GOVERNED_SESSION","session_gap_trading_sessions":5,"is_immediate_previous_completed_session":False,"comparison_fitness":"DEGRADED_MULTI_SESSION_GAP","comparison_reason_codes":["PREVIOUS_SESSION_REGISTRY_GAP"],"skipped_known_sessions":["2026-08-27","2026-08-28","2026-09-03","2026-09-04","2026-09-10"],"notice":"..."}
    brief=tmp_path/"next_session_decision_brief.json"
    brief.write_text(json.dumps({"artifact_identity":"next_session_decision_brief:abc123","comparison_metadata":comparison_metadata}),encoding="utf-8")
    result=publish(r,s,"2026-09-11",producer_checkpoint="abc",push=False,decision_brief=brief)
    assert result["package"]["lineage"]["comparison_metadata"]==comparison_metadata
    latest=json.loads((r/"LATEST.json").read_text())
    assert latest["comparison_metadata"]==comparison_metadata

def test_daily_integrated_decision_brief_is_optional_and_additive(tmp_path):
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    without=build_package(s,"2026-08-28",producer_checkpoint="abc")
    assert "daily_integrated_decision_brief.json" not in without[0]
    assert "daily_integrated_decision_brief.json" not in without[1]["files"]
    assert "daily_integrated_decision_brief_identity" not in without[1]["lineage"]

def test_daily_integrated_decision_brief_included_when_supplied(tmp_path):
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    brief=tmp_path/"daily_integrated_decision_brief.json"
    brief.write_text(json.dumps({"artifact_identity":"daily_integrated_decision_brief/v1:abc123","previous_qualified_session":"2026-08-27"}),encoding="utf-8")
    result=publish(r,s,"2026-08-28",producer_checkpoint="abc",push=False,daily_integrated_decision_brief=brief)
    assert (r/result["immutable_session_path"]/"daily_integrated_decision_brief.json").is_file()
    assert result["package"]["lineage"]["daily_integrated_decision_brief_identity"]=="daily_integrated_decision_brief/v1:abc123"
    assert result["package"]["lineage"]["daily_integrated_decision_brief_previous_qualified_session"]=="2026-08-27"
    latest=json.loads((r/"LATEST.json").read_text())
    assert latest["daily_integrated_decision_brief_sha256"]==result["package"]["files"]["daily_integrated_decision_brief.json"]

def test_local_only_makes_zero_git_mutation(tmp_path):
    """The exact defect this parameter exists to close: push=False alone still leaves two real
    commits in the handoff repo (see test_versioned_build... below); local_only=True must leave
    the repository's HEAD, working tree, and sessions/ directory completely untouched."""
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    head_before = subprocess.run(["git","-C",str(r),"rev-parse","HEAD"],capture_output=True,text=True,check=True).stdout.strip()
    status_before = subprocess.run(["git","-C",str(r),"status","--porcelain"],capture_output=True,text=True,check=True).stdout
    result = publish(r,s,"2026-08-28",producer_checkpoint="abc",local_only=True)
    assert result["status"] == "LOCAL_VALIDATED_NO_GIT_MUTATION"
    head_after = subprocess.run(["git","-C",str(r),"rev-parse","HEAD"],capture_output=True,text=True,check=True).stdout.strip()
    status_after = subprocess.run(["git","-C",str(r),"status","--porcelain"],capture_output=True,text=True,check=True).stdout
    assert head_after == head_before
    assert status_after == status_before
    assert not (r/"sessions").exists()
    assert not (r/"LATEST.json").exists()

def test_local_only_still_computes_the_real_publishable_identity(tmp_path):
    """local_only is genuine validation, not a stub: it must compute the exact same
    handoff_build_id/package hashes a real publish would, proving the package is actually
    publish-ready without ever publishing it."""
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    _files, direct_payload = build_package(s,"2026-08-28",producer_checkpoint="abc")
    local_result = publish(r,s,"2026-08-28",producer_checkpoint="abc",local_only=True)
    assert local_result["package"] == direct_payload
    real_result = publish(r,s,"2026-08-28",producer_checkpoint="abc",push=False)
    assert local_result["package"]["handoff_build_id"] == real_result["package"]["handoff_build_id"]
    assert local_result["immutable_session_path"] == real_result["immutable_session_path"]

def test_local_only_wins_even_when_push_defaults_true(tmp_path):
    """push defaults to True; a caller must not need to remember push=False on top of
    local_only=True for this to be genuinely zero-Git-mutation -- local_only alone is enough."""
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    head_before = subprocess.run(["git","-C",str(r),"rev-parse","HEAD"],capture_output=True,text=True,check=True).stdout.strip()
    result = publish(r,s,"2026-08-28",producer_checkpoint="abc",local_only=True,push=True)
    assert result["status"] == "LOCAL_VALIDATED_NO_GIT_MUTATION"
    head_after = subprocess.run(["git","-C",str(r),"rev-parse","HEAD"],capture_output=True,text=True,check=True).stdout.strip()
    assert head_after == head_before

def test_local_only_still_fails_closed_on_invalid_package(tmp_path):
    """local_only skips Git, never validation -- a genuinely broken source package must still
    raise, not be silently reported as LOCAL_VALIDATED."""
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    (s/"ai_research_session_bundle.json").write_text(json.dumps({"path":"D:\\private\\bundle"}),encoding="utf-8")
    with pytest.raises(HandoffPublicationError,match="ABSOLUTE_PATH"):
        publish(r,s,"2026-08-28",local_only=True)

def test_daily_integrated_decision_brief_alongside_decision_brief(tmp_path):
    """Both optional artifacts can be published together; each is independently identified."""
    s,r=tmp_path/"source",tmp_path/"repo"; source(s); repo(r)
    decision_brief=tmp_path/"next_session_decision_brief.json"; decision_brief.write_text(json.dumps({"artifact_identity":"next_session_decision_brief:abc"}),encoding="utf-8")
    daily_brief=tmp_path/"daily_integrated_decision_brief.json"; daily_brief.write_text(json.dumps({"artifact_identity":"daily_integrated_decision_brief/v1:xyz"}),encoding="utf-8")
    result=publish(r,s,"2026-08-28",producer_checkpoint="abc",push=False,decision_brief=decision_brief,daily_integrated_decision_brief=daily_brief)
    assert result["package"]["lineage"]["next_session_decision_brief_identity"]=="next_session_decision_brief:abc"
    assert result["package"]["lineage"]["daily_integrated_decision_brief_identity"]=="daily_integrated_decision_brief/v1:xyz"

def test_remote_verification_binds_latest_pointer_session_hashes_and_lineage(tmp_path):
    s = tmp_path/"source"; source(s); r = _remote_repo(tmp_path)
    result=publish(r,s,"2026-08-28",producer_checkpoint="abc",push=True)
    verified=verify_remote_publication(r,result)
    assert verified["status"]=="READY_FOR_AI"
    assert verified["latest_session"]=="2026-08-28"
    assert verified["remote_sha"]==result["handoff_commit"]


# =====================================================================================
# CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1 section 3 / section 10 item
# E: the AI handoff additively consumes the dedicated post-handoff presentation attestation --
# never mutating the sealed Producer `source` directory -- and exposes its identities/statuses.
# =====================================================================================

def _attestation(*, bound=True):
    projection = (
        {"status": "COLLECTED", "session": "2026-08-28", "lineage_status": "VERIFIED_AGAINST_SEALED_PRODUCER_WORKSPACE",
         "workspace_artifact_identity": "workspace:enriched"}
        if bound else {"status": "UNAVAILABLE", "session": "2026-08-28", "reason": "TEST"}
    )
    return {
        "contract_version": "post_handoff_presentation_attestation/v1", "session": "2026-08-28",
        "presentation_projection": projection,
        "sealed_producer_workspace_artifact_identity": "workspace:sealed",
        "signal_velocity": {"status": "COLLECTED", "artifact_identity": "velocity:1"},
        "current_foreign_flow_enrichment": {
            "status": "COMPLETE", "complete_count": 11, "requested_count": 11, "network_calls_made": 11,
        },
        "flow_price_divergence_shadow": {"status": "COLLECTED", "artifact_identity": "flow_price:1"},
        "post_handoff_prospective_decision_feedback": {"status": "COLLECTED", "artifact_identity": "feedback:1"},
    }


def test_build_package_is_unaffected_when_no_presentation_attestation_supplied(tmp_path):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    files, payload = build_package(s, "2026-08-28", producer_checkpoint="abc")
    assert "post_handoff_presentation_state.json" not in files
    assert "post_handoff_presentation_state" not in payload["lineage"]


def test_build_package_adds_additive_presentation_state_without_touching_sealed_source(tmp_path):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    before = {p.name: p.read_bytes() for p in s.iterdir()}
    files, payload = build_package(s, "2026-08-28", producer_checkpoint="abc", post_handoff_presentation=_attestation())
    assert {p.name: p.read_bytes() for p in s.iterdir()} == before  # sealed source untouched
    assert "post_handoff_presentation_state.json" in files
    assert isinstance(files["post_handoff_presentation_state.json"], (bytes, bytearray))
    lineage = payload["lineage"]["post_handoff_presentation_state"]
    assert lineage["status"] == "COLLECTED"
    assert lineage["workspace_artifact_identity"] == "workspace:enriched"
    assert lineage["sealed_producer_workspace_artifact_identity"] == "workspace:sealed"
    assert lineage["signal_velocity_status"] == "COLLECTED"
    assert lineage["current_foreign_flow_enrichment_status"] == "COMPLETE"
    assert lineage["flow_price_divergence_shadow_status"] == "COLLECTED"
    presentation = json.loads(files["post_handoff_presentation_state.json"].decode("utf-8"))
    assert presentation["current_foreign_flow_enrichment"]["status"] == "COMPLETE"
    assert presentation["current_foreign_flow_enrichment"]["complete_count"] == 11
    assert lineage["post_handoff_prospective_decision_feedback_status"] == "COLLECTED"


def test_build_package_publishes_legitimate_unavailable_presentation_state_not_fabricated(tmp_path):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    _files, payload = build_package(s, "2026-08-28", producer_checkpoint="abc", post_handoff_presentation=_attestation(bound=False))
    assert payload["lineage"]["post_handoff_presentation_state"]["status"] == "UNAVAILABLE"
    assert payload["lineage"]["post_handoff_presentation_state"]["workspace_artifact_identity"] is None


def test_publish_writes_presentation_state_file_and_sealed_source_stays_unchanged(tmp_path):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    before = {p.name: p.read_bytes() for p in s.iterdir()}
    result = publish(r, s, "2026-08-28", producer_checkpoint="abc", push=False, post_handoff_presentation=_attestation())
    target = r / result["immutable_session_path"]
    written = json.loads((target / "post_handoff_presentation_state.json").read_text(encoding="utf-8"))
    assert written["authority_boundary"] == "PRESENTATION_RESEARCH_OBSERVER_STATE_NOT_ANALYTICAL_DECISION_AUTHORITY"
    assert written["sealed_producer_workspace_artifact_identity"] == "workspace:sealed"
    assert written["post_handoff_presentation_workspace_artifact_identity"] == "workspace:enriched"
    assert written["signal_velocity"] == {"status": "COLLECTED", "identity": "velocity:1"}
    assert {p.name: p.read_bytes() for p in s.iterdir()} == before


def test_publish_no_op_replay_still_matches_with_presentation_state_present(tmp_path):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    first = publish(r, s, "2026-08-28", producer_checkpoint="abc", push=False, post_handoff_presentation=_attestation())
    second = publish(r, s, "2026-08-28", producer_checkpoint="abc", push=False, post_handoff_presentation=_attestation())
    assert second["status"] == "NO_OP_ALREADY_PUBLISHED"
    assert second["package"]["handoff_build_id"] == first["package"]["handoff_build_id"]


def _incident_brief(path):
    """Minimal retained-wrapper reproduction of the October 13 PNJ/QNS failure.

    The method identifiers, list indexes, source descriptor and wrapper structure are
    retained from the incident. Fixture identities describe these reduced test bytes.
    """
    descriptor = {
        "provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "/price/ohlc",
        "observed_at": "2026-10-13T21:01:56.488698+07:00", "target_session": "2026-10-13",
        "request_contract": {"from": 1760288400, "resolution": "1D", "to": 1791910799, "type": "STOCK"},
        "no_older_session_substitution": True, "intraday_observations_used": False,
    }
    records = [{"ticker": f"T{index:02d}", "valuation_methods": {}} for index in range(11)]
    for index, ticker, methods in (
        (5, "PNJ", ("P/E_REPORTED_PERIOD", "P/S_REPORTED_PERIOD")),
        (8, "QNS", ("P/B_OFFICIAL_RESEARCH",)),
    ):
        records[index] = {
            "ticker": ticker,
            "valuation_methods": {
                method: {"status": "RESEARCH_USABLE", "numerator_price_input": {
                    "source": json.loads(json.dumps(descriptor)), "source_snapshot_identity": "retained-snapshot:test",
                }} for method in methods
            },
        }
    payload = {
        "schema_version": "1.0.0", "contract_version": "daily_session_integrated_decision_brief_artifact/v1",
        "session": "2026-10-13", "daily_operation_identity": "retained-operation:test",
        "daily_integrated_decision_brief": {"watchlist": {"records": records}},
        "source_frozen_input_identities": {"valuation_context": "retained-valuation:test"},
    }
    manifest_path = path.parent / "ai_research_bundle_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    brief = payload["daily_integrated_decision_brief"]
    brief.update(contract_version="daily_integrated_decision_brief/v1", session="2026-10-13")
    identity = handoff.stable_id(brief)
    brief.update(artifact_sha256=identity, artifact_identity="daily_integrated_decision_brief/v1:" + identity)
    payload["daily_operation_identity"] = manifest["operation_identity"]
    payload["integrated_investment_decision_product_identity"] = "integrated_investment_decision_product/v1:test"
    manifest.update(daily_integrated_decision_brief_identity=brief["artifact_identity"],
                    integrated_investment_decision_product_identity=payload["integrated_investment_decision_product_identity"])
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    identity = handoff.stable_id(payload)
    payload.update(artifact_identity="daily_session_integrated_decision_brief_artifact:" + identity,
                   artifact_sha256=identity)
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return payload


def test_algolab_numbers_never_reach_the_handoff_brief(tmp_path):
    """23/12: the brief carried Algolab EV/EBITDA, and the reconciliation an unlabelled copy."""
    s = tmp_path / "source"
    source(s)
    path = s / "daily_integrated_decision_brief_artifact.json"
    payload = _incident_brief(path)
    brief = payload["daily_integrated_decision_brief"]
    row = brief["watchlist"]["records"][0]
    row["valuation_methods"] = {
        "EV/EBITDA": {"provider": "AlgolabOwner", "status": "RESEARCH_USABLE", "value": 7.478287875},
        "P/E_TTM": {"provider": "OFFICIAL", "status": "RESEARCH_USABLE", "value": 9.25,
                    "algolab_cross_source_diagnostic": {"relative_difference": 0.0123}}}
    row["valuation_method_reconciliation"] = {
        "EV/EBITDA": {"current_research_method_id": "EV/EBITDA", "current_research_value": 7.478287875},
        "P/E_TTM": {"current_research_method_id": "P/E_TTM", "current_research_value": 9.25}}
    digest = handoff.stable_id({k: v for k, v in brief.items() if k not in {"artifact_sha256", "artifact_identity"}})
    brief.update(artifact_sha256=digest, artifact_identity="daily_integrated_decision_brief/v1:" + digest)
    digest = handoff.stable_id({k: v for k, v in payload.items() if k not in {"artifact_sha256", "artifact_identity"}})
    payload.update(artifact_sha256=digest, artifact_identity="daily_session_integrated_decision_brief_artifact:" + digest)
    path.write_text(json.dumps(payload), encoding="utf-8")
    manifest_path = s / "ai_research_bundle_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["daily_integrated_decision_brief_identity"] = brief["artifact_identity"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    before = path.read_bytes()

    files, package = build_package(s, "2026-10-13", daily_integrated_decision_brief=path)
    delivered = files["daily_integrated_decision_brief.json"]
    text = delivered.decode("utf-8")
    assert package["status"] == "READY_FOR_AI"
    assert "7.478287875" not in text and "0.0123" not in text and "AlgolabOwner" not in text
    out = json.loads(text)["daily_integrated_decision_brief"]["watchlist"]["records"][0]
    assert out["valuation_methods"]["P/E_TTM"]["value"] == 9.25
    assert out["valuation_method_reconciliation"]["P/E_TTM"]["current_research_value"] == 9.25
    assert package["files"]["daily_integrated_decision_brief.json"] == hashlib.sha256(delivered).hexdigest()
    projection = package["lineage"]["daily_integrated_decision_brief_transport_projection"]
    assert projection["source_brief_identity"] == brief["artifact_identity"]
    assert path.read_bytes() == before

    # A manifest that declares another brief is still refused.
    manifest["daily_integrated_decision_brief_identity"] = "daily_integrated_decision_brief/v1:" + "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert build_package(s, "2026-10-13", daily_integrated_decision_brief=path)[1]["status"] == "NOT_READY_FOR_AI"


def test_algolab_reconciliation_copy_in_bundle_is_withheld():
    record = {"ticker": "AAA", "valuation_methods": {"ROE": {"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"},
                                                     "P/B": {"provider": "OFFICIAL", "value": 1.5}},
              "valuation_method_reconciliation": {"ROE": {"current_research_value": 0.044},
                                                  "P/B": {"current_research_value": 1.5}}}
    pointers = handoff._withhold_algolab_reconciliation({"ticker_research_contexts": {"AAA": record}})
    assert pointers == ["#/ticker_research_contexts/AAA/valuation_method_reconciliation/ROE"]
    assert record["valuation_method_reconciliation"]["ROE"] == {"status": "UNAVAILABLE", "reason": "ALGOLAB_NOT_SHARED"}
    assert record["valuation_method_reconciliation"]["P/B"]["current_research_value"] == 1.5


def test_algolab_in_any_other_file_blocks_publication(tmp_path):
    s = tmp_path / "source"
    source(s)
    path = s / handoff.OPPORTUNITY_QUEUE
    payload = json.loads(path.read_text())
    payload["extra"] = {"provider": "AlgolabOwner", "value": 1.0}
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(handoff.HandoffPublicationError, match="HANDOFF_ALGOLAB_RESTRICTED"):
        build_package(s, "2026-10-13")


def test_incident_provider_routes_preserve_sealed_wrapper_and_package_identity(tmp_path, monkeypatch):
    s, r = tmp_path / "source", tmp_path / "repo"
    source(s); repo(r)
    brief = s / "daily_integrated_decision_brief_artifact.json"
    original = _incident_brief(brief)
    source_before = {p.name: p.read_bytes() for p in s.iterdir()}
    head_before = handoff._git(r, "rev-parse", "HEAD")
    status_before = handoff._git(r, "status", "--porcelain")
    direct = build_package(s, "2026-10-13", producer_checkpoint="released:test",
                           daily_integrated_decision_brief=brief)[1]
    # local_only must not call Git, including for path/order checks in the destination.
    with monkeypatch.context() as bounded:
        bounded.setattr(handoff, "_git", lambda *a, **k: pytest.fail("local_only called Git"))
        bounded.setattr(handoff, "_git_bytes", lambda *a, **k: pytest.fail("local_only read Git"))
        local = publish(r, s, "2026-10-13", producer_checkpoint="released:test",
                        daily_integrated_decision_brief=brief, local_only=True)
    repeated = build_package(s, "2026-10-13", producer_checkpoint="released:test",
                             daily_integrated_decision_brief=brief)[1]
    assert local["package"] == direct == repeated
    assert direct["files"]["daily_integrated_decision_brief.json"] == hashlib.sha256(source_before[brief.name]).hexdigest()
    assert direct["lineage"]["daily_integrated_decision_brief_identity"] == original["artifact_identity"]
    assert {p.name: p.read_bytes() for p in s.iterdir()} == source_before
    assert handoff._git(r, "rev-parse", "HEAD") == head_before
    assert handoff._git(r, "status", "--porcelain") == status_before
    assert not (r / "sessions").exists()
    assert not (r / "LATEST.json").exists()
    published = publish(r, s, "2026-10-13", producer_checkpoint="released:test",
                        daily_integrated_decision_brief=brief, push=False)
    delivered = r / published["immutable_session_path"] / "daily_integrated_decision_brief.json"
    assert delivered.read_bytes() == source_before[brief.name]
    assert json.loads(delivered.read_text(encoding="utf-8"))["artifact_identity"] == original["artifact_identity"]
    assert published["package"] == direct
    assert {p.name: p.read_bytes() for p in s.iterdir()} == source_before


@pytest.mark.parametrize("descriptor, key", [
    ({"provider": "FHSC", "dataset": "DNSE_OHLC_1D", "endpoint": "/price/ohlc"}, "endpoint"),
    ({"dataset": "DNSE_OHLC_1D", "endpoint": "/price/ohlc"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "other", "endpoint": "/price/ohlc"}, "endpoint"),
    ({"provider": "DNSE", "endpoint": "/price/ohlc"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "path": "/price/ohlc"}, "path"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "/price/ohlc/private"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "/price/ohlc?file=private"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "/price/ohlc/../../private"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "//price/ohlc"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "C:\\private\\secret.json"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "C:/private/secret.json"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "\\\\private-server\\share\\secret.json"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "/private/secret.json"}, "endpoint"),
    ({"provider": "DNSE", "dataset": "DNSE_OHLC_1D", "endpoint": "/price/ohlc", "private_path": "/private/secret.json"}, "private_path"),
])
def test_provider_route_exception_rejects_unsafe_context_and_siblings(tmp_path, descriptor, key):
    s = tmp_path / "source"; source(s)
    brief = s / "daily_integrated_decision_brief_artifact.json"
    fixture = _incident_brief(brief)
    fixture["daily_integrated_decision_brief"]["watchlist"]["records"][5]["valuation_methods"]["P/E_REPORTED_PERIOD"]["numerator_price_input"]["source"] = descriptor
    brief.write_text(json.dumps(fixture), encoding="utf-8")
    before = brief.read_bytes()
    with pytest.raises(HandoffPublicationError, match="HANDOFF_ABSOLUTE_PATH_FORBIDDEN") as raised:
        publish(tmp_path / "untouched", s, "2026-10-13", local_only=True,
                daily_integrated_decision_brief=brief)
    message = str(raised.value)
    assert "/daily_integrated_decision_brief/watchlist/records/5/valuation_methods/P~1E_REPORTED_PERIOD/numerator_price_input/source/" + key in message
    assert descriptor[key] not in message
    assert brief.read_bytes() == before
    assert not (tmp_path / "untouched").exists()


@pytest.mark.parametrize("private_key", ["C:\\private\\key", "\\\\private-server\\share\\key", "/private/key"])
def test_absolute_dictionary_keys_are_rejected_without_disclosing_them(tmp_path, private_key):
    s = tmp_path / "source"; source(s)
    (s / "ai_research_session_bundle.json").write_text(json.dumps({"nested": [{private_key: "otherwise-safe"}]}), encoding="utf-8")
    with pytest.raises(HandoffPublicationError, match="HANDOFF_ABSOLUTE_PATH_FORBIDDEN") as raised:
        publish(tmp_path / "untouched", s, "2026-10-13", local_only=True)
    assert "/nested/0" in str(raised.value)
    assert private_key not in str(raised.value)
    assert not (tmp_path / "untouched").exists()


def _remote_repo(tmp_path):
    pair = _template_remote_pair()
    r = tmp_path / "repo"
    remote = tmp_path / "remote.git"
    if pair is not None:
        tpl_repo, tpl_remote = pair
        shutil.copytree(tpl_repo, r)
        shutil.copytree(tpl_remote, remote)
        git(r, "remote", "set-url", "origin", str(remote))
        actual = subprocess.run(["git", "-C", str(r), "remote", "get-url", "origin"], check=True, capture_output=True, text=True).stdout.strip()
        assert Path(actual) == remote
        return r
    repo(r)
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True, capture_output=True)
    git(r, "branch", "-M", "main"); git(r, "remote", "add", "origin", str(remote)); git(r, "push", "-u", "origin", "main")
    return r


def test_real_remote_identical_replay_reports_pointer_head_and_verifies(tmp_path):
    import stocklookup_core.acquisition.owner_daily_journal as journal

    s = tmp_path / "source"; source(s)
    r = _remote_repo(tmp_path)
    first = publish(r, s, "2026-10-13", producer_checkpoint="released:test")
    verified = verify_remote_publication(r, first)
    assert verified["remote_sha"] == first["handoff_commit"]
    assert verified["handoff_build_id"] == first["package"]["handoff_build_id"]
    assert verified["handoff_build_id"]
    owner_root = tmp_path / "owner"
    run_id = journal.start_run(owner_root, intended_session="2026-10-13")["run_id"]
    journal.advance(owner_root, run_id, journal.LOCAL_COMPLETE, resolved_session="2026-10-13")
    complete = journal.advance(owner_root, run_id, journal.COMPLETE, detail={
        "ai_handoff": {"session": "2026-10-13", "remote_sha": verified["remote_sha"],
                       "handoff_build_id": verified.get("handoff_build_id")},
    })
    assert complete["attestation"]["ai_handoff"]["handoff_build_id"] == first["package"]["handoff_build_id"]
    head_before = handoff._git(r, "rev-parse", "HEAD")
    repeated = publish(r, s, "2026-10-13", producer_checkpoint="released:test")
    assert repeated["status"] == "NO_OP_ALREADY_PUBLISHED"
    assert repeated["handoff_commit"] == first["handoff_commit"] == head_before
    assert repeated["immutable_handoff_commit"] == first["immutable_handoff_commit"]
    assert repeated["immutable_handoff_commit"] != repeated["handoff_commit"]
    repeated_verified = verify_remote_publication(r, repeated)
    assert repeated_verified["remote_sha"] == head_before
    assert repeated_verified == verified
    assert handoff._git(r, "rev-parse", "HEAD") == head_before


@pytest.mark.parametrize("older_build_exists", [False, True])
def test_newer_latest_blocks_older_publication_before_any_write(tmp_path, older_build_exists):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    if older_build_exists:
        publish(r, s, "2026-10-13", producer_checkpoint="released:test", push=False)
    publish(r, s, "2026-10-14", producer_checkpoint="released:test", push=False)
    before = {p.relative_to(r).as_posix(): p.read_bytes() for p in r.rglob("*") if p.is_file() and ".git" not in p.relative_to(r).parts}
    head_before = handoff._git(r, "rev-parse", "HEAD")
    with pytest.raises(HandoffPublicationError, match="NEWER|ORDER|REGRESSION"):
        publish(r, s, "2026-10-13", producer_checkpoint="released:test", push=False)
    assert handoff._git(r, "rev-parse", "HEAD") == head_before
    assert handoff._git(r, "status", "--porcelain") == ""
    assert {p.relative_to(r).as_posix(): p.read_bytes() for p in r.rglob("*") if p.is_file() and ".git" not in p.relative_to(r).parts} == before


@pytest.mark.parametrize("crash_boundary", ["pointer_write", "pointer_commit"])
def test_replay_recovers_committed_build_after_pointer_crash_without_rewriting(tmp_path, monkeypatch, crash_boundary):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    actual_git, actual_write = handoff._git, Path.write_text
    with monkeypatch.context() as interrupted:
        if crash_boundary == "pointer_write":
            def fail_pointer_write(path, *args, **kwargs):
                if path == r / "LATEST.json":
                    raise OSError("simulated pointer write interruption")
                return actual_write(path, *args, **kwargs)
            interrupted.setattr(Path, "write_text", fail_pointer_write)
        else:
            def fail_pointer_commit(path, *args):
                if args[0] == "commit" and " latest " in args[-1]:
                    raise HandoffPublicationError("simulated pointer commit interruption")
                return actual_git(path, *args)
            interrupted.setattr(handoff, "_git", fail_pointer_commit)
        with pytest.raises((OSError, HandoffPublicationError), match="simulated pointer"):
            publish(r, s, "2026-10-13", producer_checkpoint="released:test", push=False)
    immutable_commit = actual_git(r, "rev-parse", "HEAD")
    target = next((r / "sessions" / "2026-10-13" / "builds").iterdir())
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in target.iterdir()}
    with monkeypatch.context() as resumed:
        resumed.setattr(handoff, "_copy_verified", lambda *a, **k: pytest.fail("replay rewrote sealed build"))
        result = publish(r, s, "2026-10-13", producer_checkpoint="released:test", push=False)
    assert result["immutable_handoff_commit"] == immutable_commit
    assert result["handoff_commit"] == actual_git(r, "rev-parse", "HEAD")
    assert result["handoff_commit"] != immutable_commit
    latest = json.loads((r / "LATEST.json").read_text(encoding="utf-8"))
    assert latest["handoff_commit"] == immutable_commit
    assert latest["immutable_session_path"] == result["immutable_session_path"]
    assert latest["handoff_build_id"] == result["package"]["handoff_build_id"]
    assert {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in target.iterdir()} == before
    assert actual_git(r, "status", "--porcelain") == ""


def test_existing_uncommitted_build_is_not_accepted_as_published(tmp_path, monkeypatch):
    s, r = tmp_path / "source", tmp_path / "repo"; source(s); repo(r)
    actual_git = handoff._git
    with monkeypatch.context() as interrupted:
        def fail_build_commit(path, *args):
            if args[0] == "commit" and " build " in args[-1]:
                raise HandoffPublicationError("simulated immutable commit interruption")
            return actual_git(path, *args)
        interrupted.setattr(handoff, "_git", fail_build_commit)
        with pytest.raises(HandoffPublicationError, match="simulated immutable"):
            publish(r, s, "2026-10-13", producer_checkpoint="released:test", push=False)
    head_before = actual_git(r, "rev-parse", "HEAD")
    status_before = actual_git(r, "status", "--porcelain")
    with pytest.raises(HandoffPublicationError):
        publish(r, s, "2026-10-13", producer_checkpoint="released:test", push=False)
    assert actual_git(r, "rev-parse", "HEAD") == head_before
    assert actual_git(r, "status", "--porcelain") == status_before
    assert not (r / "LATEST.json").exists()


def test_push_interruption_retry_publishes_committed_pointer_without_extra_commits(tmp_path, monkeypatch):
    s = tmp_path / "source"; source(s)
    r = _remote_repo(tmp_path)
    actual_git = handoff._git
    with monkeypatch.context() as interrupted:
        def fail_push(path, *args):
            if args[0] == "push":
                raise HandoffPublicationError("simulated remote push interruption")
            return actual_git(path, *args)
        interrupted.setattr(handoff, "_git", fail_push)
        with pytest.raises(HandoffPublicationError, match="simulated remote push"):
            publish(r, s, "2026-10-13", producer_checkpoint="released:test")
    pointer_head = actual_git(r, "rev-parse", "HEAD")
    assert actual_git(r, "rev-parse", "origin/main") != pointer_head
    result = publish(r, s, "2026-10-13", producer_checkpoint="released:test")
    assert result["handoff_commit"] == pointer_head
    assert actual_git(r, "rev-parse", "HEAD") == pointer_head
    assert verify_remote_publication(r, result)["remote_sha"] == pointer_head
    assert actual_git(r, "status", "--porcelain") == ""


@pytest.mark.parametrize("field, artifact_name", [
    ("session_bundle_sha256", "ai_research_session_bundle.json"),
    ("opportunity_artifact_sha256", "daily_opportunity_decision_queue_artifact.json"),
    ("manifest_sha256", "ai_research_bundle_manifest.json"),
    ("decision_brief_sha256", "next_session_decision_brief.json"),
    ("daily_integrated_decision_brief_sha256", "daily_integrated_decision_brief.json"),
])
def test_remote_verifier_rejects_committed_latest_hash_tampering(tmp_path, field, artifact_name):
    s = tmp_path / "source"; source(s)
    r = _remote_repo(tmp_path)
    decision = s / "next_session_decision_brief.json"
    decision.write_text(json.dumps({"artifact_identity": "next_session_decision_brief:fixture"}), encoding="utf-8")
    daily = s / "daily_integrated_decision_brief_artifact.json"; _incident_brief(daily)
    published = publish(r, s, "2026-10-13", producer_checkpoint="released:test",
                        decision_brief=decision, daily_integrated_decision_brief=daily)
    verify_remote_publication(r, published)
    latest_path = r / "LATEST.json"
    latest = json.loads(latest_path.read_text(encoding="utf-8"))
    assert latest[field] == published["package"]["files"][artifact_name]
    latest[field] = "0" * 64
    latest_path.write_text(json.dumps(latest), encoding="utf-8")
    git(r, "add", "LATEST.json"); git(r, "commit", "-qm", "test: corrupt advertised artifact hash"); git(r, "push")
    # Match the remote HEAD deliberately, so rejection must prove semantic integrity.
    tampered_receipt = {**published, "handoff_commit": handoff._git(r, "rev-parse", "HEAD")}
    with pytest.raises(HandoffPublicationError) as raised:
        verify_remote_publication(r, tampered_receipt)
    assert str(raised.value) == "REMOTE_LATEST_HASH_MISMATCH:" + artifact_name


def test_remote_verifier_rejects_committed_immutable_commit_tampering(tmp_path):
    s = tmp_path / "source"; source(s)
    r = _remote_repo(tmp_path)
    published = publish(r, s, "2026-10-13", producer_checkpoint="released:test")
    verify_remote_publication(r, published)
    latest_path = r / "LATEST.json"
    latest = json.loads(latest_path.read_text(encoding="utf-8"))
    assert latest["handoff_commit"] == published["immutable_handoff_commit"]
    # A valid Git object that is the pointer commit still cannot replace the build commit.
    latest["handoff_commit"] = published["handoff_commit"]
    latest_path.write_text(json.dumps(latest), encoding="utf-8")
    git(r, "add", "LATEST.json"); git(r, "commit", "-qm", "test: corrupt immutable commit reference"); git(r, "push")
    tampered_receipt = {**published, "handoff_commit": handoff._git(r, "rev-parse", "HEAD")}
    with pytest.raises(HandoffPublicationError) as raised:
        verify_remote_publication(r, tampered_receipt)
    assert str(raised.value) == "REMOTE_IMMUTABLE_COMMIT_MISMATCH"


def test_remote_verifier_rejects_committed_immutable_artifact_tampering(tmp_path):
    s = tmp_path / "source"; source(s)
    r = _remote_repo(tmp_path)
    published = publish(r, s, "2026-10-13", producer_checkpoint="released:test")
    verify_remote_publication(r, published)
    relative = published["immutable_session_path"] + "/ai_research_session_bundle.json"
    (r / relative).write_text(json.dumps({"artifact_identity": "tampered-after-publication"}), encoding="utf-8")
    git(r, "add", relative); git(r, "commit", "-qm", "test: corrupt immutable artifact bytes"); git(r, "push")
    tampered_receipt = {**published, "handoff_commit": handoff._git(r, "rev-parse", "HEAD")}
    with pytest.raises(HandoffPublicationError) as raised:
        verify_remote_publication(r, tampered_receipt)
    assert str(raised.value) == "REMOTE_FILE_HASH_MISMATCH:ai_research_session_bundle.json"


def test_publication_preserves_crlf_sealed_bytes_under_host_and_repository_text_conversion(tmp_path):
    s = tmp_path / "source"; source(s)
    r = _remote_repo(tmp_path)
    git(r, "config", "core.autocrlf", "true")
    (r / ".gitattributes").write_bytes(b"*.json text eol=lf\n")
    git(r, "add", ".gitattributes"); git(r, "commit", "-qm", "test: enforce repository JSON normalization"); git(r, "push")
    brief = s / "daily_integrated_decision_brief_artifact.json"; _incident_brief(brief)
    original = brief.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    brief.write_bytes(original)
    assert original.count(b"\r\n") > 1
    source_before = {p.name: p.read_bytes() for p in s.iterdir()}
    published = publish(r, s, "2026-10-13", producer_checkpoint="released:test",
                        daily_integrated_decision_brief=brief)
    copied = r / published["immutable_session_path"] / "daily_integrated_decision_brief.json"
    assert copied.read_bytes() == original
    assert published["package"]["files"]["daily_integrated_decision_brief.json"] == hashlib.sha256(original).hexdigest()
    assert verify_remote_publication(r, published)["remote_sha"] == published["handoff_commit"]
    remote_name = published["immutable_session_path"] + "/daily_integrated_decision_brief.json"
    fields = handoff._git(r, "ls-tree", "origin/main", "--", remote_name).split("\t", 1)[0].split()
    assert handoff._git_bytes(r, "cat-file", "blob", fields[2]) == original
    assert {p.name: p.read_bytes() for p in s.iterdir()} == source_before


def test_publish_refuses_changed_source_before_any_git_commit(tmp_path, monkeypatch):
    s, r = tmp_path / "source", tmp_path / "repo"
    source(s)
    repo(r)
    original_build = handoff.build_package
    head = handoff._git(r, "rev-parse", "HEAD")

    def build_then_change(*args, **kwargs):
        files, package = original_build(*args, **kwargs)
        (s / "ai_research_session_bundle.json").write_text("{}", encoding="utf-8")
        return files, package

    monkeypatch.setattr(handoff, "build_package", build_then_change)
    with pytest.raises(HandoffPublicationError, match="HANDOFF_SOURCE_CHANGED_DURING_COPY"):
        publish(r, s, "2026-10-13", push=False)
    assert handoff._git(r, "rev-parse", "HEAD") == head
    assert not (r / "LATEST.json").exists()


def _financial_context():
    from stocklookup_core.evidence.field_identity import stable_id
    body = {
        "availability": "AVAILABLE",
        "attachment_role": "POST_SESSION_CURRENT_RESEARCH",
        "contract_version": "structured_financial_daily_context/v1",
        "execution_eligible": False,
        "financial_v2_authority_unchanged": "2026-09-05.1",
        "first_eligible_session": "2026-11-19",
        "historical_pit": "UNKNOWN",
        "input_sha256": "a" * 64,
        "is_actionable": False,
        "issuers": [{"analysis_family": "INDUSTRIAL_STATEMENT", "ticker": "AAA"}],
        "official_fact_admitted": False,
        "research_identity": "structured_financial_research:" + ("b" * 64),
        "providers": ["EXAMPLE_EXPORT"],
        "sealed_session_evidence": False,
        "valuation_use": "CLOSED",
    }
    body["context_sha256"] = stable_id(body)
    return body


def test_structured_financial_context_is_absent_for_an_older_session_and_optional(tmp_path):
    session = tmp_path / "2026-08-28" / "operation"
    session.parent.mkdir(parents=True)
    source(session)
    plain = build_package(session, "2026-08-28", producer_checkpoint="abc")
    assert handoff.STRUCTURED_FINANCIAL_CONTEXT not in plain[0]
    (tmp_path / handoff.STRUCTURED_FINANCIAL_CONTEXT).write_text(
        json.dumps(_financial_context()), encoding="utf-8")
    older = build_package(session, "2026-08-28", producer_checkpoint="abc")
    assert older[1]["handoff_build_id"] == plain[1]["handoff_build_id"]
    assert handoff.STRUCTURED_FINANCIAL_CONTEXT not in older[0]
    current = build_package(session, "2026-11-19", producer_checkpoint="abc")
    name = handoff.STRUCTURED_FINANCIAL_CONTEXT
    assert name in current[0]
    parsed = json.loads(current[0][name])
    assert parsed["official_fact_admitted"] is False
    assert parsed["historical_pit"] == "UNKNOWN"
    assert parsed["availability"] == "AVAILABLE"
    assert current[1]["lineage"]["structured_financial_research"]["official_fact_admitted"] is False
    assert current[1]["handoff_build_id"] != plain[1]["handoff_build_id"]


def test_unqualified_structured_financial_context_fails_soft_for_an_eligible_session(tmp_path):
    session = tmp_path / "2026-11-19" / "operation"
    session.parent.mkdir(parents=True)
    source(session)
    bad = _financial_context()
    bad["official_fact_admitted"] = True
    (tmp_path / handoff.STRUCTURED_FINANCIAL_CONTEXT).write_text(json.dumps(bad), encoding="utf-8")
    _files, payload = build_package(session, "2026-11-19", producer_checkpoint="abc")
    parsed = json.loads(_files[handoff.STRUCTURED_FINANCIAL_CONTEXT])
    assert parsed["availability"] == "UNAVAILABLE"
    assert parsed["official_fact_admitted"] is False
    assert "STRUCTURED_FINANCIAL_CONTEXT_AUTHORITY" in parsed["reason_codes"]
    assert payload["lineage"]["structured_financial_research"]["availability"] == "UNAVAILABLE"
    (tmp_path / handoff.STRUCTURED_FINANCIAL_CONTEXT).write_text("{", encoding="utf-8")
    untouched = build_package(session, "2026-11-19", producer_checkpoint="abc")
    assert handoff.STRUCTURED_FINANCIAL_CONTEXT not in untouched[0]


# --- Daily 2026-11-27 GH001 corrective: oversize package files are stored as gzip ---------

def _oversize_remote_repo(tmp_path):
    s = tmp_path/"source"; source(s); r = _remote_repo(tmp_path)
    return s, r


def _big_bundle(s, size):
    body = json.dumps({"artifact_identity": "bundle:big", "pad": "ấ" * (size // 3)}, ensure_ascii=False)
    (s/"ai_research_session_bundle.json").write_text(body, encoding="utf-8")
    return hashlib.sha256((s/"ai_research_session_bundle.json").read_bytes()).hexdigest()


def test_oversize_file_is_stored_gzip_with_original_identity_and_verifies_remotely(tmp_path, monkeypatch):
    import gzip
    s, r = _oversize_remote_repo(tmp_path)
    original_sha = _big_bundle(s, 300_000)
    baseline = build_package(s, "2026-11-27", producer_checkpoint="abc")[1]
    monkeypatch.setattr(handoff, "GIT_STORED_FILE_LIMIT_BYTES", 100_000)
    result = publish(r, s, "2026-11-27", producer_checkpoint="abc", push=True)
    # Storage never changes package identity: same files hashes and build id as unencoded.
    assert result["package"] == baseline
    assert result["package"]["files"]["ai_research_session_bundle.json"] == original_sha
    target = r/result["immutable_session_path"]
    assert not (target/"ai_research_session_bundle.json").exists()
    stored = target/"ai_research_session_bundle.json.gz"
    assert stored.is_file() and stored.stat().st_size < 100_000
    assert hashlib.sha256(gzip.decompress(stored.read_bytes())).hexdigest() == original_sha
    sidecar = json.loads((target/handoff.STORAGE_SIDECAR).read_text(encoding="utf-8"))
    record = sidecar["files"]["ai_research_session_bundle.json"]
    # The bounded private external-research sidecar (<=512 KB) may also exceed the patched 100 KB limit.
    assert sidecar["schema_version"] == handoff.STORAGE_CONTRACT
    assert {"ai_research_session_bundle.json"} <= set(sidecar["files"]) <= {
        "ai_research_session_bundle.json", "external_research_context.json"}
    assert record["original_sha256"] == original_sha and record["stored_name"] == stored.name
    assert record["stored_sha256"] == hashlib.sha256(stored.read_bytes()).hexdigest()
    # Small files are unchanged and stored raw.
    assert (target/"ai_research_bundle_manifest.json").is_file()
    verified = verify_remote_publication(r, result)
    assert verified["status"] == "READY_FOR_AI" and verified["remote_sha"] == result["handoff_commit"]
    # Resume over the committed gzip build is an idempotent no-op.
    again = publish(r, s, "2026-11-27", producer_checkpoint="abc", push=True)
    assert again["status"] == "NO_OP_ALREADY_PUBLISHED" and again["package"] == baseline


def test_gzip_storage_is_deterministic_across_builds(tmp_path, monkeypatch):
    monkeypatch.setattr(handoff, "GIT_STORED_FILE_LIMIT_BYTES", 100_000)
    digests = []
    for name in ("a", "b"):
        base = tmp_path/name; base.mkdir()
        s, r = base/"source", base/"repo"; source(s); repo(r); _big_bundle(s, 300_000)
        result = publish(r, s, "2026-11-27", producer_checkpoint="abc", push=False)
        digests.append(hashlib.sha256((r/result["immutable_session_path"]/"ai_research_session_bundle.json.gz").read_bytes()).hexdigest())
    assert digests[0] == digests[1]


def test_tampered_gzip_or_sidecar_fails_closed_on_resume(tmp_path, monkeypatch):
    import gzip
    monkeypatch.setattr(handoff, "GIT_STORED_FILE_LIMIT_BYTES", 100_000)
    s, r = tmp_path/"source", tmp_path/"repo"; source(s); repo(r); _big_bundle(s, 300_000)
    first = publish(r, s, "2026-11-27", producer_checkpoint="abc", push=False)
    stored = r/first["immutable_session_path"]/"ai_research_session_bundle.json.gz"
    stored.write_bytes(gzip.compress(b'{"mutated":true}', mtime=0))
    with pytest.raises(HandoffPublicationError, match="HANDOFF_STORED_FILE_HASH_MISMATCH"):
        publish(r, s, "2026-11-27", producer_checkpoint="abc", push=False)
    sidecar = r/first["immutable_session_path"]/handoff.STORAGE_SIDECAR
    sidecar.write_text('{"schema_version":"other","files":{}}', encoding="utf-8")
    with pytest.raises(HandoffPublicationError, match="HANDOFF_STORAGE_SIDECAR_INVALID"):
        publish(r, s, "2026-11-27", producer_checkpoint="abc", push=False)


def test_remote_stored_blob_tamper_fails_closed(tmp_path, monkeypatch):
    import gzip
    s, r = _oversize_remote_repo(tmp_path); _big_bundle(s, 300_000)
    monkeypatch.setattr(handoff, "GIT_STORED_FILE_LIMIT_BYTES", 100_000)
    result = publish(r, s, "2026-11-27", producer_checkpoint="abc", push=True)
    stored = r/result["immutable_session_path"]/"ai_research_session_bundle.json.gz"
    stored.write_bytes(gzip.compress(b'{"mutated":true}', mtime=0))
    git(r, "add", "-A"); git(r, "commit", "-qm", "tamper"); git(r, "push")
    tampered = dict(result, handoff_commit=subprocess.run(["git","-C",str(r),"rev-parse","HEAD"],capture_output=True,text=True,check=True).stdout.strip())
    with pytest.raises(HandoffPublicationError, match="REMOTE_STORED_FILE_INVALID"):
        verify_remote_publication(r, tampered)


def test_files_at_or_below_the_real_limit_stay_raw_and_byte_identical(tmp_path):
    s, r = tmp_path/"source", tmp_path/"repo"; source(s); repo(r)
    result = publish(r, s, "2026-11-27", producer_checkpoint="abc", push=False)
    target = r/result["immutable_session_path"]
    assert not (target/handoff.STORAGE_SIDECAR).exists()
    assert not any(p.suffix == ".gz" for p in target.iterdir())
    assert (target/"HANDOFF.md").read_text(encoding="utf-8").endswith("Status: READY_FOR_AI\n")
    assert handoff.GIT_STORED_FILE_LIMIT_BYTES == 95 * 1024 * 1024


def test_real_limit_file_above_95_mib_is_gzip_stored(tmp_path):
    s, r = tmp_path/"source", tmp_path/"repo"; source(s); repo(r)
    pad = b'{"artifact_identity":"bundle:huge","pad":"' + b"x" * (96 * 1024 * 1024) + b'"}'
    (s/"ai_research_session_bundle.json").write_bytes(pad)
    del pad
    result = publish(r, s, "2026-11-27", producer_checkpoint="abc", push=False)
    target = r/result["immutable_session_path"]
    stored = target/"ai_research_session_bundle.json.gz"
    assert stored.is_file() and stored.stat().st_size < 1024 * 1024
    assert not (target/"ai_research_session_bundle.json").exists()


@pytest.mark.parametrize("bulk_key", ["observations", "raw_files", "bulk_statement_tables"])
def test_owner_finance_private_context_never_exports_raw_or_bulk(tmp_path, bulk_key):
    from stocklookup_core.evidence.field_identity import stable_id
    context = _financial_context()
    context["providers"] = ["VIETSTOCK_FINANCE_STANDARD"]
    context[bulk_key] = [{"retained_value": 987654321}]
    context["context_sha256"] = stable_id({k: v for k, v in context.items() if k != "context_sha256"})
    session = tmp_path / "source"
    source(session)
    sidecar = session / handoff.STRUCTURED_FINANCIAL_CONTEXT
    sidecar.write_text(json.dumps(context), encoding="utf-8")
    original = sidecar.read_bytes()
    files, _ = build_package(session, "2026-11-29")
    published = json.loads(files[handoff.STRUCTURED_FINANCIAL_CONTEXT])
    assert published["availability"] == "UNAVAILABLE"
    assert "987654321" not in json.dumps(published)
    assert sidecar.read_bytes() == original


def test_older_valid_owner_context_is_privately_labeled_with_new_identity(tmp_path):
    from stocklookup_core.evidence.field_identity import stable_id
    from stocklookup_core.acquisition.vietstock_policy import OWNER_ATTRIBUTION
    context = _financial_context()
    context["providers"] = ["VIETSTOCK_FINANCE_STANDARD"]
    context["selected_measures"] = [{"metric": "net_revenue", "value": 987654321}]
    context["context_sha256"] = stable_id({k: v for k, v in context.items() if k != "context_sha256"})
    session = tmp_path / "source"
    source(session)
    sidecar = session / handoff.STRUCTURED_FINANCIAL_CONTEXT
    sidecar.write_text(json.dumps(context), encoding="utf-8")
    original = sidecar.read_bytes()
    files, package = build_package(session, "2026-11-29")
    published = json.loads(files[handoff.STRUCTURED_FINANCIAL_CONTEXT])
    assert published["availability"] == "AVAILABLE"
    assert published["selected_measures"] == context["selected_measures"]
    assert published["tier"] == "PROVIDER_RESEARCH" and published["attribution"] == OWNER_ATTRIBUTION
    assert published["context_sha256"] != context["context_sha256"]
    assert package["files"][handoff.STRUCTURED_FINANCIAL_CONTEXT] == hashlib.sha256(files[handoff.STRUCTURED_FINANCIAL_CONTEXT]).hexdigest()
    assert sidecar.read_bytes() == original
