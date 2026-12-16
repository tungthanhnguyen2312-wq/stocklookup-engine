from __future__ import annotations

import json
import pytest
from pathlib import Path

import stocklookup_core.research.multi_session_signal_velocity as velocity
import stocklookup_core.evidence.prospective_decision_retention as retention
from canonical_post_close_pipeline import run_multi_session_signal_velocity_shadow
from tools.run_multi_session_signal_velocity import run


def test_streamed_axes_equal_full_t0_consumer_and_release_unused_fields(tmp_path, monkeypatch):
    _fixture(tmp_path, [("2026-01-02", _decision("2026-01-02")),
                        ("2026-01-03", _decision("2026-01-03", price="UPTREND"))])
    full = velocity.discover_retained_snapshots(tmp_path)
    oracle = velocity.build_artifact(qualified_snapshots=full['qualified_snapshots'],source_inventory=full['inventory'])
    original = velocity._load
    def reject_whole_t0(path):
        if path.name == 'prospective_decision_snapshot.json':
            pytest.fail('whole T0 loader called')
        return original(path)
    monkeypatch.setattr(velocity, '_load', reject_whole_t0)
    compact = velocity.discover_retained_snapshots(tmp_path, project_axes=True)
    assert compact['inventory'] == full['inventory']
    assert 'integrated_decision_at_t0' not in compact['qualified_snapshots'][0]['snapshot']['records']['FPT']
    assert velocity.build_from_retained_root(tmp_path) == oracle


@pytest.mark.parametrize('defect', ['record_identity','ticker','snapshot_identity','contract'])
def test_projected_reader_rejects_invalid_immutable_content(tmp_path, defect):
    snapshot = _snapshot('2026-01-02', _decision('2026-01-02'))
    if defect == 'record_identity': snapshot['records']['FPT']['prospective_snapshot_record_identity'] = 'wrong'
    if defect == 'ticker': snapshot['records']['FPT']['ticker'] = 'OTHER'
    if defect == 'contract': snapshot['contract_version'] = 'wrong'
    if defect != 'snapshot_identity':
        snapshot.pop('snapshot_identity')
        retention._identity(snapshot, retention.SNAPSHOT_PREFIX, 'snapshot_identity')
    else: snapshot['snapshot_identity'] = 'wrong'
    path = tmp_path/'snapshot.json'; _write(path,snapshot)
    _, valid = velocity._project_snapshot(path)
    assert not valid


@pytest.mark.parametrize("event", ["missing", "receipt-tamper", "schema", "verifier", "edit", "replace",
                                   "restore", "uncertain", "interrupted"])
def test_velocity_projection_receipt_fails_closed_and_falls_back(tmp_path, monkeypatch, event):
    import os

    session = "2026-01-02"
    body = _snapshot(session, _decision(session))
    identity = body["snapshot_identity"]
    source = tmp_path / "snapshot.json"
    receipt_root = tmp_path / "derived" / "receipts"
    _write(source, body)
    original = source.read_bytes()
    mtime = source.stat().st_mtime_ns
    verify = velocity._project_snapshot
    calls = []

    def track(path, **kwargs):
        calls.append(path)
        return verify(path, **kwargs)

    monkeypatch.setattr(velocity, "_project_snapshot", track)
    def read():
        return velocity._cached_projection(source, identity, session, receipt_root)

    baseline = read()
    assert baseline[1]
    assert read() == baseline and calls == [source]
    receipt = next(receipt_root.iterdir())
    if event == "missing":
        receipt.unlink()
    elif event == "receipt-tamper":
        value = json.loads(receipt.read_bytes())
        value["projection"]["records"].clear()
        receipt.write_text(json.dumps(value), encoding="utf-8")
    elif event == "schema":
        value = json.loads(receipt.read_bytes())
        value.pop("receipt_sha256")
        value["projection"]["contract_version"] = "unsupported"
        value["receipt_sha256"] = velocity.hashlib.sha256(velocity._canon(value).encode("utf-8")).hexdigest()
        receipt.write_text(json.dumps(value), encoding="utf-8")
    elif event == "verifier":
        monkeypatch.setattr(velocity, "_projection_verifier_sha", lambda: "updated")
    elif event == "edit":
        source.write_bytes(original.replace(b'"FPT"', b'"FPA"', 1))
        os.utime(source, ns=(mtime, mtime))
    elif event in {"replace", "restore"}:
        staged = tmp_path / "restored.json"
        staged.write_bytes(original if event == "restore" else original.replace(b'"FPT"', b'"FPA"', 1))
        os.utime(staged, ns=(mtime, mtime))
        os.replace(staged, source)
    elif event == "uncertain":
        monkeypatch.setattr(velocity, "_projection_fingerprint", lambda path: None)
    else:
        receipt.unlink()
        def interrupted(*_args, **_kwargs):
            raise OSError("staged receipt publication interrupted")
        monkeypatch.setattr(velocity, "_atomic_write_json", interrupted)

    result = read()
    assert calls == [source, source]
    if event in {"edit", "replace"}:
        assert not result[1]
    else:
        assert result == baseline
    if event == "interrupted":
        assert not receipt.exists()


def test_velocity_receipt_reports_ntfs_change_time_even_with_same_mtime(tmp_path, monkeypatch):
    session = "2026-01-02"
    body = _snapshot(session, _decision(session))
    source = tmp_path / "snapshot.json"
    _write(source, body)
    identity = body["snapshot_identity"]
    directory = tmp_path / "derived"
    before = velocity._projection_fingerprint(source)
    assert before
    assert velocity._cached_projection(source, identity, session, directory)[1]
    verify = velocity._project_snapshot
    monkeypatch.setattr(velocity, "_projection_fingerprint", lambda _: dict(before, change=before["change"]+1))
    calls = []
    def track(*args, **kwargs):
        calls.append(args[0])
        return verify(*args, **kwargs)
    monkeypatch.setattr(velocity, "_project_snapshot", track)
    assert velocity._cached_projection(source, identity, session, directory)[1]
    assert calls == [source]


def test_snapshot_warmup_is_refused_when_the_file_exceeds_available_memory():
    assert velocity._should_warm_snapshot(32 * 1024 * 1024, 32 * 1024 * 1024 + 512 * 1024 * 1024)
    assert not velocity._should_warm_snapshot(32 * 1024 * 1024 - 1, 2 * 1024 ** 3)
    assert not velocity._should_warm_snapshot(2 * 1024 ** 3, 2 * 1024 ** 3)
    assert not velocity._should_warm_snapshot(64 * 1024 * 1024, None)


def test_snapshot_warmup_reads_sequentially_and_preserves_projection(tmp_path, monkeypatch):
    snapshot = _snapshot('2026-01-02', _decision('2026-01-02'))
    path = tmp_path / 'snapshot.json'
    _write(path, snapshot)
    baseline, valid = velocity._project_snapshot(path)
    assert valid
    binary = []
    original = Path.open

    def tracking(self, mode='r', buffering=-1, encoding=None, errors=None, newline=None):
        if encoding is None and 'b' in str(mode) and self == path:
            binary.append(mode)
        return original(self, mode, buffering, encoding, errors, newline)

    monkeypatch.setattr(Path, 'open', tracking)
    monkeypatch.setattr(velocity, '_should_warm_snapshot', lambda size, available: True)
    again, again_valid = velocity._project_snapshot(path)
    assert again_valid and again == baseline and binary == ['rb']


@pytest.mark.parametrize('content', ['{"records":{"B":{},"A":{}}}',
                                    '{"records":{"A":{},"A":{}}}',
                                    '{"records":{}} trailing', '{"records":'])
def test_projected_reader_fails_closed_on_unordered_duplicate_or_broken_json(tmp_path, content):
    path = tmp_path/'snapshot.json'; path.write_text(content,encoding='utf-8')
    assert velocity._project_snapshot(path) == (None, False)


def test_velocity_identity_does_not_canonicalize_whole_record_list(monkeypatch):
    monkeypatch.setattr(velocity, '_canon', lambda value: pytest.fail('whole artifact canonicalization'))
    artifact = {'records':[{'ticker':'ĐỒNG','state':-0.0}, {'ticker':'😀','x':1e-30}], 'z':None}
    import hashlib
    expected = hashlib.sha256(json.dumps(artifact,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    assert velocity._identity(artifact)['artifact_sha256'] == expected


def test_streamed_writer_has_exact_native_bytes_and_immutable_concurrent_reuse(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    artifact = {'records':[{'ticker':'ĐỒNG 😀','nested':{'n':-0.0}}], 'z':True}
    oracle = tmp_path/'oracle.json'
    oracle.write_text(json.dumps(artifact,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    path = tmp_path/'result.json'
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert all(p == path for p in pool.map(lambda _:velocity.write_immutable(path,artifact),range(2)))
    assert path.read_bytes() == oracle.read_bytes()
    modified = {**artifact,'z':False}
    with pytest.raises(ValueError,match='IMMUTABLE_ARTIFACT_CONFLICT'):
        velocity.write_immutable(path,modified)
    assert path.read_bytes() == oracle.read_bytes()
    assert not list(tmp_path.glob('.velocity-*'))


def test_streamed_writer_cleans_partial_file_without_publishing(tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        yield b'partial'
        raise RuntimeError('diagnostic interruption')
    monkeypatch.setattr(retention,'_json_bytes',broken)
    with pytest.raises(RuntimeError,match='interruption'):
        velocity.write_immutable(tmp_path/'result.json',{'records':[]})
    assert not (tmp_path/'result.json').exists()
    assert not list(tmp_path.glob('.velocity-*'))


def test_immutable_row_cannot_spoof_private_axis_projection():
    snapshot = _snapshot('2026-01-02',_decision('2026-01-02'))
    row = snapshot['records']['FPT']
    normal = velocity.build_artifact(qualified_snapshots=[{'snapshot':snapshot,'inventory':{}}])
    row['velocity_axes'] = {'malicious':'must not be consumed'}
    assert velocity.build_artifact(qualified_snapshots=[{'snapshot':snapshot,'inventory':{}}]) == normal


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")


def _decision(session: str, *, price: str = "DOWNTREND", participation: str = "WEAKENING", setup: str = "BASE_BUILDING", structural: str = "WEAKENING", support: str = "ADVERSE") -> dict:
    return {
        "ticker": "FPT", "as_of_session": session, "decision_identity": f"decision:FPT:{session}",
        "market_structure_state": structural, "fundamental_state": "INSUFFICIENT",
        "momentum_context": {"price_direction_1d": "UP" if price == "UPTREND" else "DOWN"},
        "breakout_state_v3": setup,
        "current_decision_state": {"entry_state": setup},
        "participation": {"status": participation},
        "market_sector_context": {"market_regime": support},
        "evidence_axes": {
            "TACTICAL_STRUCTURE": {"state": structural, "context": {"market_structure_state": structural, "breakout_state_v3": setup}, "lineage": {"source_artifact_identity": "technical:" + session}},
            "MOMENTUM": {"state": "ELIGIBLE", "lineage": {"source_artifact_identity": "momentum:" + session}},
            "PARTICIPATION_CONFIRMATION": {"state": participation, "context": {"participation_detail": {"participation_state": participation}}, "lineage": {"participation_artifact_identity": "participation:" + session}},
            "FUNDAMENTAL": {"state": "INSUFFICIENT", "lineage": {"source_artifact_identity": "fundamental:" + session}},
            "MARKET_SECTOR": {"state": support, "context": {"market_regime": support, "sector_leadership": support}, "lineage": {"source_artifact_identity": "market:" + session}},
        },
    }


def _snapshot(session: str, decision: dict, *, operation: str | None = None) -> dict:
    operation = operation or f"operation:{session}"
    sealed = {
        "ticker": "FPT", "decision_session": session, "integrated_decision_identity": decision["decision_identity"],
        "t0_close_observation": {"session": session, "close": 100.0},
        "evidence_axis_snapshot": {"status": "COMPLETE", "complete": True},
        "integrated_decision_at_t0": decision,
    }
    sealed = retention._identity(sealed, retention.RECORD_PREFIX, "prospective_snapshot_record_identity")
    return retention._identity({
        "schema_version": "1.0.0", "contract_version": "prospective_decision_snapshot/v1", "session": session,
        "daily_session_operation_identity": operation, "daily_producer_run_identity": f"run:{session}",
        "source_integrated_decision_artifact": {"artifact_identity": f"integrated:{session}", "session": session},
        "t0_price_snapshot": {"snapshot_identity": f"price:{session}", "resolved_completed_session": session},
        "decision_count": 1, "records": {"FPT": sealed}, "authority_boundary": {"immutable_t0_only": True},
    }, retention.SNAPSHOT_PREFIX, "snapshot_identity")


def _fixture(root: Path, sessions: list[tuple[str, dict]], *, invalid_handoff: bool = False) -> None:
    _write(root / "config" / "daily_research_session_input_registry.json", {
        "contract_version": "daily_research_session_input_registry/v1",
        "completed_sessions": {session: {"status": "COMPLETED_RETAINED_EVIDENCE"} for session, _ in sessions},
    })
    for session, decision in sessions:
        snapshot = _snapshot(session, decision)
        _write(root / "operations-review" / "prospective-decision-retention-v1" / session / snapshot["snapshot_identity"].split(":", 1)[1] / "prospective_decision_snapshot.json", snapshot)
        _write(root / "operations-review" / "daily-research-session-operations-v1" / session / "run" / "run_manifest.json", {
            "market_session": session, "operation_identity": snapshot["daily_session_operation_identity"],
            "generation_context": "DAILY_PRODUCER_RETAINED_COMPLETED_SESSION",
        })
        _write(root / "operations-review" / "canonical-post-close-v1" / session / "session_handoff_bundle.json", {
            "session": session, "daily_session_operation_identity": snapshot["daily_session_operation_identity"],
            "integrated_investment_decision_product_identity": "wrong" if invalid_handoff else f"integrated:{session}",
            "prospective_decision_snapshot": {"identity": snapshot["snapshot_identity"], "status": "RETAINED"},
        })


def test_exact_session_discovery_rejects_bad_handoff_and_never_substitutes(tmp_path: Path):
    _fixture(tmp_path, [("2026-01-02", _decision("2026-01-02"))], invalid_handoff=True)
    discovery = velocity.discover_retained_snapshots(tmp_path)
    assert discovery["qualified_snapshots"] == []
    assert discovery["inventory"][0]["classification"] == "EXCLUDED"
    assert "HANDOFF_SOURCE_DECISION_IDENTITY_MISMATCH" in discovery["inventory"][0]["reason_codes"]


def test_categorical_early_transition_and_source_identity_are_deterministic(tmp_path: Path):
    _fixture(tmp_path, [
        ("2026-01-02", _decision("2026-01-02")),
        ("2026-01-03", _decision("2026-01-03", price="UPTREND", participation="IMPROVING", setup="EARLY_REVERSAL_CANDIDATE", structural="REPAIRING", support="SUPPORTIVE")),
    ])
    first = velocity.build_from_retained_root(tmp_path)
    second = velocity.build_from_retained_root(tmp_path)
    assert first == second
    row = [item for item in first["records"] if item["session"] == "2026-01-03"][0]
    assert row["overall_transition_state"] == "MIXED_TRANSITION"
    assert row["axes"]["setup_maturation"]["trajectory"]["latest_transition"] == "IMPROVING"
    assert row["source_paths"]["snapshot"].endswith("prospective_decision_snapshot.json")
    assert row["axes"]["structural_repair"]["trajectory"]["valid_observation_count"] == 2
    assert not {"score", "probability", "recommendation", "target_price"}.intersection(row)


def test_missing_axes_are_explicit_and_never_imputed(tmp_path: Path):
    decision = _decision("2026-01-02")
    decision["evidence_axes"] = {}
    decision["participation"] = {}
    _fixture(tmp_path, [("2026-01-02", decision)])
    artifact = velocity.build_from_retained_root(tmp_path)
    row = artifact["records"][0]
    assert row["axes"]["participation_confirmation"]["state"] == "UNAVAILABLE"
    assert row["evidence_quality"]["state"] == "PARTIAL_RETAINED_EVIDENCE"
    assert row["overall_transition_state"] == "STABLE"


def test_no_future_data_can_change_an_earlier_session_record(tmp_path: Path):
    base = [("2026-01-02", _decision("2026-01-02")), ("2026-01-03", _decision("2026-01-03", price="UPTREND"))]
    _fixture(tmp_path, base)
    before = velocity.build_from_retained_root(tmp_path)
    _fixture(tmp_path, base + [("2026-01-04", _decision("2026-01-04", price="DOWNTREND", setup="DOWNTREND"))])
    after = velocity.build_from_retained_root(tmp_path)
    assert [row for row in before["records"] if row["session"] != "2026-01-04"] == [row for row in after["records"] if row["session"] != "2026-01-04"]


def test_setup_failure_and_divergence_stay_categorical(tmp_path: Path):
    _fixture(tmp_path, [
        ("2026-01-02", _decision("2026-01-02", price="UPTREND", participation="IMPROVING", setup="EARLY_REVERSAL_CANDIDATE", support="SUPPORTIVE")),
        ("2026-01-03", _decision("2026-01-03", price="DOWNTREND", participation="WEAKENING", setup="DOWNTREND", structural="REPAIRING", support="SUPPORTIVE")),
    ])
    row = velocity.build_from_retained_root(tmp_path)["records"][-1]
    assert row["axes"]["setup_maturation"]["state"] == "INVALID"
    assert row["overall_transition_state"] == "DETERIORATING"


def test_runner_writes_idempotent_immutable_artifact(tmp_path: Path):
    _fixture(tmp_path, [("2026-01-02", _decision("2026-01-02"))])
    destination = tmp_path / "out" / "velocity.json"
    first = run(root=tmp_path, output=destination)
    second = run(root=tmp_path, output=destination)
    assert first["artifact_identity"] == second["artifact_identity"]
    assert json.loads(destination.read_text(encoding="utf-8"))["artifact_identity"] == first["artifact_identity"]


def test_no_qualified_input_returns_explicit_empty_validation(tmp_path: Path):
    artifact = velocity.build_from_retained_root(tmp_path)
    assert artifact["validation"]["retained_session_count"] == 0
    assert artifact["validation"]["lead_time_diagnostic"]["status"] == "NOT_EVALUABLE_NO_FORWARD_OUTCOME_CONTRACT"


def test_optional_daily_shadow_collector_is_nonblocking_and_idempotent(tmp_path: Path):
    _fixture(tmp_path, [("2026-01-02", _decision("2026-01-02"))])
    first = run_multi_session_signal_velocity_shadow(tmp_path, "2026-01-02")
    second = run_multi_session_signal_velocity_shadow(tmp_path, "2026-01-02")
    assert first["status"] == second["status"] == "COLLECTED"
    assert first["artifact_identity"] == second["artifact_identity"]
    assert (tmp_path / first["path"]).is_file()


def test_structural_repair_never_reads_fundamental_and_fundamental_is_explicit():
    decision = _decision("2026-01-02", structural="BREAKDOWN")
    decision["evidence_axes"]["FUNDAMENTAL"]["state"] = "IMPROVING"
    structural = velocity._axis(decision, "structural_repair")
    fundamental = velocity._axis(decision, "fundamental_trajectory")
    assert structural["state"] == "ADVERSE"
    assert structural["source_field"].startswith("TACTICAL_STRUCTURE")
    assert fundamental["state"] == "IMPROVING"


def test_technical_axes_share_identity_but_cannot_be_independent_support():
    axes = {name: {"state": "CONSTRUCTIVE", "source_identity": "same-technical", "trajectory": {"persistence": "IMPROVEMENT_PERSISTENT", "acceleration_state": "ACCELERATING", "latest_transition": "IMPROVING"}} for name in velocity.AXES}
    axes["setup_maturation"]["state"] = "CONFIRMED"
    result, supporting, _ = velocity._overall(axes, "COMPLETE_RETAINED_EVIDENCE")
    assert result == "EARLY_IMPROVEMENT"
    assert len({axes[name]["source_identity"] for name in supporting}) == 1


def test_two_observations_never_claim_persistence_or_acceleration():
    history = [{"state": "ADVERSE"}, {"state": "REPAIRING"}]
    state = velocity._trajectory("structural_repair", history)
    assert state["persistence"] == "INSUFFICIENT_HISTORY"
    assert state["acceleration_state"] == "NOT_EVALUABLE_CATEGORICAL_ONLY"


def test_three_and_five_session_categorical_trajectory_states():
    three = velocity._trajectory("structural_repair", [{"state": "ADVERSE"}, {"state": "REPAIRING"}, {"state": "CONSTRUCTIVE"}])
    five = velocity._trajectory("structural_repair", [{"state": "ADVERSE"}, {"state": "REPAIRING"}, {"state": "CONSTRUCTIVE"}, {"state": "CONSTRUCTIVE"}, {"state": "CONSTRUCTIVE"}])
    assert three["persistence"] == "IMPROVEMENT_PERSISTENT"
    assert five["window_5_state"] in {"IMPROVEMENT_PERSISTENT", "NO_CLEAR_DIRECTION"}


def test_noisy_reversal_and_missing_observation_remain_explicit():
    noisy = velocity._trajectory("price_momentum", [{"state": "DETERIORATING"}, {"state": "IMPROVING"}, {"state": "DETERIORATING"}])
    missing = velocity._trajectory("price_momentum", [{"state": "DETERIORATING"}, {"state": "UNAVAILABLE"}, {"state": "IMPROVING"}])
    assert noisy["persistence"] == "MIXED"
    assert missing["valid_observation_count"] == 2
    assert missing["continuity_state"] == "GAPS_OR_UNAVAILABLE_OBSERVATIONS"


def test_critical_structure_or_setup_veto_blocks_constructive_overall():
    axes = {name: {"state": "NEUTRAL", "source_identity": name, "trajectory": {"persistence": "NO_CLEAR_DIRECTION", "acceleration_state": "STABLE", "latest_transition": "UNCHANGED"}} for name in velocity.AXES}
    axes["structural_repair"]["state"] = "ADVERSE"
    result, _, veto = velocity._overall(axes, "PARTIAL_RETAINED_EVIDENCE")
    assert result == "DETERIORATING" and veto == ["structural_repair"]


def test_repeated_categorical_improvement_is_persistent_not_accelerating():
    state = velocity._trajectory("structural_repair", [{"state": "ADVERSE", "session": "1"}, {"state": "REPAIRING", "session": "2"}, {"state": "CONSTRUCTIVE", "session": "3"}, {"state": "CONSTRUCTIVE", "session": "4"}])
    assert state["trajectory_pattern"] == "CONTINUING_IMPROVEMENT"
    assert state["acceleration_state"] == "NOT_EVALUABLE_CATEGORICAL_ONLY"


def test_repeated_categorical_deterioration_never_claims_acceleration():
    state = velocity._trajectory("structural_repair", [{"state": "CONSTRUCTIVE", "session": "1"}, {"state": "REPAIRING", "session": "2"}, {"state": "ADVERSE", "session": "3"}, {"state": "ADVERSE", "session": "4"}])
    assert state["trajectory_pattern"] == "CONTINUING_DETERIORATION"
    assert state["acceleration_state"] == "NOT_EVALUABLE_CATEGORICAL_ONLY"


def test_public_overall_vocabulary_has_no_accelerating_state():
    axes = {name: {"state": "CONSTRUCTIVE", "source_identity": name, "trajectory": {"persistence": "IMPROVEMENT_PERSISTENT", "acceleration_state": "NOT_EVALUABLE_CATEGORICAL_ONLY", "latest_transition": "IMPROVING"}} for name in velocity.AXES}
    result, _, _ = velocity._overall(axes, "COMPLETE_RETAINED_EVIDENCE")
    assert result == "PERSISTENT_IMPROVEMENT"



def test_retained_session_counter_preserves_streaming_identity(tmp_path):
    _fixture(tmp_path, [("2026-01-02", _decision("2026-01-02")), ("2026-01-03", _decision("2026-01-03"))])
    baseline = velocity.build_from_retained_root(tmp_path)
    events = []
    assert velocity.build_from_retained_root(tmp_path, progress_callback=events.append) == baseline
    assert [e["completed"] for e in events] == [0, 1, 2, 2]
    assert {e["total"] for e in events} == {2}
    def broken(_):
        raise ValueError("telemetry")
    assert velocity.build_from_retained_root(tmp_path, progress_callback=broken) == baseline


@pytest.mark.parametrize('newline', ['\n', '\r\n'])
@pytest.mark.parametrize('resign_record', [True, False])
def test_projected_reader_checks_both_original_domains_with_unconsumed_unicode(tmp_path, newline, resign_record):
    snapshot = _snapshot('2026-01-02', _decision('2026-01-02'))
    row = snapshot['records']['FPT']
    row['z_unconsumed_evidence'] = {'unicode': 'Việt Nam\n' * 8192,
                                  'types': [None, False, -0.0, 1e-9], 'quoted': '\"\\'}
    if resign_record:
        row.pop('prospective_snapshot_record_identity')
        retention._identity(row, retention.RECORD_PREFIX, 'prospective_snapshot_record_identity')
    snapshot.pop('snapshot_identity')
    retention._identity(snapshot, retention.SNAPSHOT_PREFIX, 'snapshot_identity')
    path = tmp_path/'snapshot.json'
    with path.open('w', encoding='utf-8', newline=newline) as handle:
        json.dump(snapshot, handle, ensure_ascii=False, sort_keys=True, indent=2)
    projected, valid = velocity._project_snapshot(path)
    assert valid is resign_record
    assert valid == retention.validate_snapshot(snapshot)
    assert projected['snapshot_identity'] == snapshot['snapshot_identity']
    assert 'z_unconsumed_evidence' not in projected['records']['FPT']
    assert projected['records']['FPT']['velocity_axes'] == {
        name: velocity._axis(snapshot['records']['FPT']['integrated_decision_at_t0'], name)
        for name in velocity.AXES}
