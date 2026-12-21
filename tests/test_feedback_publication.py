"""Feedback publication parity, integrity and crash recovery."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from stocklookup_core.evidence import feedback_publication as pub
from test_prospective_feedback_streaming import _corpus, _legacy_artifact, _build, _add_modern


def publish(path, artifact, store, parent=None, **kwargs):
    return pub.publish_feedback(path, rows=lambda: iter(artifact['feedback_records']),
        sections={k: v for k, v in artifact.items() if k not in pub.ARRAYS | {'artifact_identity'}},
        store_root=store, parent=parent, **kwargs)


@pytest.fixture
def full(tmp_path):
    root = tmp_path / 'evidence'
    _corpus(root)
    return _legacy_artifact(root)


def test_parity_and_exact_retry(tmp_path, full):
    output, store = tmp_path / 'session' / 'feedback.json', tmp_path / pub.STORE
    completion = publish(output, full, store)
    reader = pub.open_feedback(output)
    assert reader.metadata()['artifact_identity'] == full['artifact_identity']
    assert list(reader.iter_feedback_records()) == full['feedback_records']
    assert b''.join(reader.iter_canonical_bytes()) == pub.canonical(full)
    assert completion['logical_size'] == len(pub.canonical(full))
    assert reader.verify()['scope'] == 'full'
    before = {p: p.stat().st_mtime_ns for p in tmp_path.rglob('*') if p.is_file()}
    assert publish(output, full, store) == completion
    assert before == {p: p.stat().st_mtime_ns for p in tmp_path.rglob('*') if p.is_file()}


def test_strict_decoder_rejects_duplicate_nested_member():
    with pytest.raises(ValueError, match='FEEDBACK_DUPLICATE_KEY'):
        pub._load(b'{"row":{"ticker":"AAA","ticker":"BBB"}}')


@pytest.mark.parametrize('pretty', [False, True])
def test_legacy_and_mixed_chain_old_changes_removals(tmp_path, full, pretty):
    legacy = tmp_path / 'old.json'
    legacy.write_text(json.dumps(full, ensure_ascii=False, sort_keys=True, indent=2 if pretty else None), encoding='utf-8')
    saved = legacy.read_bytes()
    legacy.with_name(legacy.name + '.complete.json').write_bytes(pub.canonical({
        'contract_version': 'prospective_feedback_completion/v1', 'artifact_size': len(saved),
        'artifact_raw_sha256': hashlib.sha256(saved).hexdigest()}))
    assert list(pub.open_feedback(legacy).iter_feedback_records()) == full['feedback_records']
    assert b''.join(pub.open_feedback(legacy).iter_canonical_bytes()) == pub.canonical(full)
    store = tmp_path / pub.STORE
    updated = copy.deepcopy(full)
    updated['feedback_records'][0]['old_row_changed'] = 'UNKNOWN'
    updated['feedback_records'].pop(-1)
    updated['trigger_invalidation_outcomes'] = [r['trigger_invalidation_outcome'] | {'feedback_identity': r['feedback_identity'], 'ticker': r['ticker']} for r in updated['feedback_records']]
    output = tmp_path / 'next' / 'f.json'
    publish(output, updated, store, legacy)
    reader = pub.open_feedback(output)
    delta = reader.store.get(reader.manifest['delta'])
    assert [op['operation'] for op in delta['operations']] == ['upsert', 'remove']
    assert list(reader.iter_feedback_records()) == updated['feedback_records']
    assert reader.verify()['scope'] == 'full'
    newer = tmp_path / 'newer' / 'f.json'
    publish(newer, updated, store, output)
    assert list(pub.open_feedback(newer).iter_feedback_records()) == updated['feedback_records']
    assert legacy.read_bytes() == saved


@pytest.mark.parametrize('boundary', ['objects', 'manifest', 'completion'])
def test_crash_boundaries(tmp_path, full, boundary):
    output, store = tmp_path / 'out' / 'f.json', tmp_path / pub.STORE
    def crash(at):
        if at == boundary:
            raise RuntimeError('injected')
    with pytest.raises(RuntimeError):
        publish(output, full, store, boundary_hook=crash)
    assert output.with_name(output.name + '.complete.json').exists() == (boundary == 'completion')
    completion = publish(output, full, store)
    assert pub.open_feedback(output).verify()['scope'] == 'full'
    assert completion['artifact_identity'] == full['artifact_identity']


@pytest.mark.parametrize('damage', ['missing', 'corrupt', 'parent'])
def test_integrity(tmp_path, full, damage):
    output, store = tmp_path / 'out' / 'f.json', tmp_path / pub.STORE
    publish(output, full, store)
    reader = pub.open_feedback(output)
    if damage == 'parent':
        newer = tmp_path / 'newer' / 'f.json'
        publish(newer, full, store, output)
        output.write_bytes(output.read_bytes() + b' ')
        with pytest.raises(ValueError, match='PARENT_INTEGRITY'):
            pub.open_feedback(newer)
    else:
        path = reader.store.object_path(reader.manifest['index_pages'][0]['sha256'])
        if damage == 'missing':
            path.unlink()
        else:
            path.write_bytes(b'corrupt')
        with pytest.raises((ValueError, OSError)):
            pub.open_feedback(output).verify()


def test_calibration_and_retained_entry_point(tmp_path, full):
    from stocklookup_core.decision.decision_outcome_calibration_review import iter_feedback_records, review_feedback_artifact
    legacy, output, store = tmp_path / 'old.json', tmp_path / 'new.json', tmp_path / pub.STORE
    legacy.write_bytes(pub.canonical(full))
    publish(output, full, store)
    assert list(iter_feedback_records(output)) == list(iter_feedback_records(legacy))
    left, right = review_feedback_artifact(output), review_feedback_artifact(legacy)
    left.pop('source_name'); right.pop('source_name')
    assert left == right


def test_streaming_seam_full_builder_parity_and_cache_eviction(tmp_path):
    import shutil
    root, state = tmp_path / 'evidence', tmp_path / 'derived'
    _corpus(root)
    family = root / 'operations-review' / 'prospective-decision-outcome-feedback-post-handoff-v1'
    legacy = family / '2026-12-04' / 'prospective_decision_feedback_artifact.json'
    _build(root, legacy, state)
    _add_modern(root, '2026-01-10', 8)
    expected = _legacy_artifact(root)
    output = family / '2026-12-07' / legacy.name
    result = _build(root, output, state, incremental_publication=True)
    assert result['artifact_identity'] == expected['artifact_identity']
    assert b''.join(pub.open_feedback(output).iter_canonical_bytes()) == pub.canonical(expected)
    objects = {p: p.stat().st_mtime_ns for p in (root / 'operations-review' / pub.STORE).rglob('*') if p.is_file()}
    _build(root, output, state, incremental_publication=True)
    assert objects == {p: p.stat().st_mtime_ns for p in (root / 'operations-review' / pub.STORE).rglob('*') if p.is_file()}
    shutil.rmtree(state)
    assert list(pub.open_feedback(output).iter_feedback_records()) == expected['feedback_records']


def test_retained_closure_parity(tmp_path, full, monkeypatch):
    import stocklookup_core.decision.decision_intelligence_coverage_calibration as closure
    monkeypatch.setattr(closure, 'load_retained_coverage', lambda *a, **k: {'rows': [], 'summary': {}, 'index_identity': 'same'})
    monkeypatch.setattr(closure.panel, 'index_retained_root', lambda *a, **k: {'rows': []})
    monkeypatch.setattr(closure.panel, 'enrich_panel', lambda *a, **k: {'rows': []})
    monkeypatch.setattr(closure, 'panel_field_census', lambda *a, **k: {})
    monkeypatch.setattr(closure, 'focus_reports', lambda *a, **k: {})
    legacy_root, new_root = tmp_path / 'legacy', tmp_path / 'incremental'
    relative = Path('prospective-decision-outcome-feedback-post-handoff-v1/2026-12-07/prospective_decision_feedback_artifact.json')
    legacy = legacy_root / relative
    legacy.parent.mkdir(parents=True)
    legacy.write_bytes(pub.canonical(full))
    publish(new_root / relative, full, tmp_path / pub.STORE)
    left = closure.retained_closure(legacy_root, session='2026-12-07')
    right = closure.retained_closure(new_root, session='2026-12-07')
    left.pop('peak_traced_bytes'); right.pop('peak_traced_bytes')
    assert left == right


def test_completion_required_and_transitive_change_during_iteration(tmp_path, full):
    output, store = tmp_path / 'out' / 'f.json', tmp_path / pub.STORE
    publish(output, full, store)
    reader = pub.open_feedback(output)
    records = reader.iter_feedback_records()
    next(records)
    object_path = reader.store.object_path(reader.entries()[0][2]['object']['sha256'])
    object_path.write_bytes(object_path.read_bytes() + b' ')
    with pytest.raises(ValueError, match='INTEGRITY'):
        list(records)
    completion = output.with_name(output.name + '.complete.json')
    completion.unlink()
    with pytest.raises(OSError):
        pub.open_feedback(output)


def test_crlf_unicode_base_offsets_cross_refill_boundaries(tmp_path):
    rows = [{'source_artifact': {'identity': 'source'}, 'decision_session': '2026-09-18',
             'ticker': 'AAA', 'decision_identity': str(i), 'feedback_identity': str(i),
             'trigger_invalidation_outcome': {'status': 'UNKNOWN'}, 'note': 'đ\r\n'} for i in range(300)]
    sections = {'contract_version': pub.SEMANTIC}
    full = {**sections, 'feedback_records': rows,
            'trigger_invalidation_outcomes': [r['trigger_invalidation_outcome'] | {'feedback_identity': r['feedback_identity'], 'ticker': r['ticker']} for r in rows]}
    full['artifact_identity'] = pub.PREFIX + hashlib.sha256(pub.canonical(full)).hexdigest()
    legacy = tmp_path / 'legacy.json'
    legacy.write_text(json.dumps(full, sort_keys=True, ensure_ascii=False, indent=2), encoding='utf-8', newline='\r\n')
    legacy.with_name(legacy.name + '.complete.json').write_bytes(pub.canonical({
        'contract_version': 'prospective_feedback_completion/v1', 'artifact_size': legacy.stat().st_size,
        'artifact_raw_sha256': hashlib.sha256(legacy.read_bytes()).hexdigest()}))
    output = tmp_path / 'new.json'
    publish(output, full, tmp_path / pub.STORE, legacy)
    assert b''.join(pub.open_feedback(output).iter_canonical_bytes()) == pub.canonical(full)


def test_equal_segment_hashes_skip_row_comparison(tmp_path, full):
    store, first, second = tmp_path / pub.STORE, tmp_path / 'one.json', tmp_path / 'two.json'
    proof = {'session': 'fixture', 'rows': {'sha256': 'rows'}, 'trigger': {'sha256': 'triggers'},
             'row_count': len(full['feedback_records'])}
    publish(first, full, store, segment_proofs=[proof])
    def forbidden():
        raise AssertionError('byte-identical selected segment was evaluated')
    pub.publish_feedback(second, rows=forbidden,
        sections={k: v for k, v in full.items() if k not in pub.ARRAYS | {'artifact_identity'}},
        store_root=store, parent=first, segment_proofs=[proof], row_partitions=[(proof, forbidden)])
    assert pub.open_feedback(second).manifest['operation_counts'] == {}
    assert b''.join(pub.open_feedback(second).iter_canonical_bytes()) == pub.canonical(full)
