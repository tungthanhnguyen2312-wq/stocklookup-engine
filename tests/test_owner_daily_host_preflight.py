from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys

import pytest

from _capacity_receipt_chain import pinned_bytes, peel_standard_source

from tools import check_owner_daily_host_preflight as preflight
from tools import run_owner_daily as owner

GIB = preflight.GIB


def _before_daily_immediate_resource(receipt):
    if "earnings_quality_corrective" in receipt:
        receipt, _ = _before_earnings_quality(receipt)
    prior = copy.deepcopy(receipt)
    corrective = prior.pop("daily_immediate_resource_corrective", None)
    if corrective:
        prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    return prior


def _before_daily_immediate_resource_raw(raw):
    raw = _before_earnings_quality_raw(raw)
    receipt = json.loads(raw)
    if "daily_immediate_resource_corrective" not in receipt:
        return raw
    corrective = receipt["daily_immediate_resource_corrective"]
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "daily_immediate_resource_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        assert peeled.count(active) == 1
        peeled = peeled.replace(active, eol + f'    "{path}": "{digest}"'.encode("ascii"), 1)
    assert json.loads(peeled) == _before_daily_immediate_resource(receipt)
    return peeled


def _bytes_before_immediate(root, path):
    from tools.verify_retention_reader_transition import _daily_immediate_resource_prior_bytes
    active = _before_governed_previous_bytes(root, path, (root / path).read_bytes().replace(b"\r\n", b"\n"))
    return _daily_immediate_resource_prior_bytes(root, path, _bytes_before_hose(root, path, _before_research_bytes(root, path, active)))



def _e4_before_phase0b(root):
    """E4 v2 digest of the sources with the Phase 0-B sparse IID successor peeled (older correctives bind it)."""
    from tools.qualify_e4_infrastructure import source_identity
    from tools import verify_retention_reader_transition as transition
    identity = source_identity(root, version="v2")
    digest = hashlib.sha256(b"e4_infrastructure_source/v2\0")
    # Bind the pre-relocation inventory before peeling its historical successors.
    from tools.qualify_e4_infrastructure import V1_SOURCES
    from _capacity_receipt_chain import pinned_bytes
    paths = dict(V1_SOURCES)
    for label, row in identity["sources"].items():
        row["path"] = paths.get(label, row["path"])
        content = pinned_bytes(root / row["path"]).replace(b"\r\n", b"\n")
        content = transition._phase0b_sparse_iid_prior_bytes(root, row["path"], content)
        digest.update(label.encode() + b"\0" + hashlib.sha256(content).digest())
    return digest.hexdigest()

def _before_phase0c_receipt(receipt):
    from _capacity_receipt_chain import peel_standard_successors
    prior = copy.deepcopy(peel_standard_successors(receipt))
    corrective = prior.pop('phase0c_feedback_publication_corrective', None)
    if corrective:
        prior['source_sha256'].update(corrective['prior_source_sha256_lf'])
        for path in corrective['added_source_paths']:
            del prior['source_sha256'][path]
    return prior


def _before_phase0b_receipt(receipt):
    prior = _before_phase0c_receipt(receipt)
    corrective = prior.pop('phase0b_sparse_iid_corrective', None)
    if corrective:
        prior['source_sha256'].update(corrective['prior_source_sha256_lf'])
        for path in corrective['added_source_paths']:
            del prior['source_sha256'][path]
    return prior


def _before_phase0b_raw(raw):
    from _capacity_receipt_chain import peel_standard_successors, receipt_bytes
    receipt = json.loads(raw)
    peeled_standard = peel_standard_successors(receipt)
    if peeled_standard is not receipt:
        receipt, raw = peeled_standard, receipt_bytes(peeled_standard)
    phase0c = receipt.get('phase0c_feedback_publication_corrective')
    if phase0c:
        receipt = _before_phase0c_receipt(receipt)
        raw = (json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode()
        assert hashlib.sha256(raw).hexdigest() == phase0c['predecessor_receipt_sha256_lf']
    corrective = receipt.get('phase0b_sparse_iid_corrective')
    if corrective is None:
        return raw
    prior = _before_phase0b_receipt(receipt)
    peeled = (json.dumps(prior, indent=2, ensure_ascii=False) + "\n").encode()
    assert hashlib.sha256(peeled).hexdigest() == corrective['predecessor_receipt_sha256_lf']
    return peeled


def _before_phase0_storage_receipt(receipt):
    receipt = _before_phase0b_receipt(receipt)
    prior = copy.deepcopy(receipt)
    corrective = prior.pop('phase0_storage_survival_corrective', None)
    if corrective:
        prior['source_sha256'].update(corrective['prior_source_sha256_lf'])
        for path in corrective['added_source_paths']:
            del prior['source_sha256'][path]
    return prior


def _before_phase0_storage_raw(raw):
    raw = _before_phase0b_raw(raw)
    receipt = json.loads(raw)
    corrective = receipt.get('phase0_storage_survival_corrective')
    if corrective is None:
        return raw
    eol = b'\r\n' if b'\r\n' in raw else b'\n'
    marker = b',' + eol + b'  "phase0_storage_survival_corrective": '
    assert raw.count(marker) == 1
    assert list(receipt)[-1] == 'phase0_storage_survival_corrective'
    peeled = raw[:raw.index(marker)] + eol + b'}' + eol
    for path, digest in corrective['prior_source_sha256_lf'].items():
        active = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode()
        assert peeled.count(active) == 1
        peeled = peeled.replace(active, eol + f'    "{path}": "{digest}"'.encode(), 1)
    for path, digest in corrective['added_source_sha256_lf'].items():
        line = eol + f'    "{path}": "{digest}",'.encode()
        assert peeled.count(line) == 1
        peeled = peeled.replace(line, b'', 1)
    assert json.loads(peeled) == _before_phase0_storage_receipt(receipt)
    assert hashlib.sha256(peeled.replace(b'\r\n', b'\n')).hexdigest() == corrective['predecessor_receipt_sha256_lf']
    return peeled


def _before_phase0_storage_bytes(root, path, active):
    from tools.verify_retention_reader_transition import _phase0_storage_survival_prior_bytes
    return _phase0_storage_survival_prior_bytes(root, path, active.replace(b'\r\n', b'\n'))


def _before_p0_handoff_capacity_receipt(receipt):
    receipt = _before_phase0_storage_receipt(receipt)
    prior = copy.deepcopy(receipt)
    corrective = prior.pop('p0_handoff_capacity_recovery_corrective', None)
    if corrective:
        prior['source_sha256'].update(corrective['prior_source_sha256_lf'])
    return prior


def _before_p0_handoff_capacity_raw(raw):
    raw = _before_phase0_storage_raw(raw)
    receipt = json.loads(raw)
    corrective = receipt.get('p0_handoff_capacity_recovery_corrective')
    if corrective is None:
        return raw
    eol = b'\r\n' if b'\r\n' in raw else b'\n'
    marker = b',' + eol + b'  "p0_handoff_capacity_recovery_corrective": '
    assert raw.count(marker) == 1
    assert list(receipt)[-1] == 'p0_handoff_capacity_recovery_corrective'
    peeled = raw[:raw.index(marker)] + eol + b'}' + eol
    for path, digest in corrective['prior_source_sha256_lf'].items():
        active = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode()
        assert peeled.count(active) == 1
        peeled = peeled.replace(active, eol + f'    "{path}": "{digest}"'.encode(), 1)
    assert json.loads(peeled) == _before_p0_handoff_capacity_receipt(receipt)
    assert hashlib.sha256(peeled.replace(b'\r\n', b'\n')).hexdigest() == corrective['predecessor_receipt_sha256_lf']
    return peeled


def _before_p0_handoff_capacity_bytes(root, path, active):
    active = _before_phase0_storage_bytes(root, path, active)
    receipt = json.loads((root / 'config/owner_daily_capacity_qualification.json').read_bytes())
    corrective = receipt.get('p0_handoff_capacity_recovery_corrective', {})
    if path not in corrective.get('changed_source_paths', []):
        return active
    if hashlib.sha256(active.replace(b'\r\n', b'\n')).hexdigest() != corrective['active_source_sha256_lf'][path]:
        return active
    prior = (root / 'tests/fixtures/p0_handoff_capacity_v1_sources' / (path.replace('/', '__') + '.txt')).read_bytes().replace(b'\r\n', b'\n')
    assert hashlib.sha256(prior).hexdigest() == corrective['prior_source_sha256_lf'][path]
    return prior


def _before_governed_previous_receipt(receipt):
    receipt = _before_p0_handoff_capacity_receipt(receipt)
    prior = copy.deepcopy(receipt)
    corrective = prior.pop('governed_previous_valuation_context_corrective', None)
    if corrective:
        prior['source_sha256'].update(corrective['prior_source_sha256_lf'])
    return prior


def _before_governed_previous_raw(raw):
    raw = _before_p0_handoff_capacity_raw(raw)
    receipt = json.loads(raw)
    corrective = receipt.get('governed_previous_valuation_context_corrective')
    if corrective is None:
        return raw
    eol = b'\r\n' if b'\r\n' in raw else b'\n'
    marker = b',' + eol + b'  "governed_previous_valuation_context_corrective": '
    assert raw.count(marker) == 1
    assert list(receipt)[-1] == 'governed_previous_valuation_context_corrective'
    peeled = raw[:raw.index(marker)] + eol + b'}' + eol
    for path, digest in corrective['prior_source_sha256_lf'].items():
        active = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode()
        assert peeled.count(active) == 1
        peeled = peeled.replace(active, eol + f'    "{path}": "{digest}"'.encode(), 1)
    assert json.loads(peeled) == _before_governed_previous_receipt(receipt)
    assert hashlib.sha256(peeled.replace(b'\r\n', b'\n')).hexdigest() == corrective['predecessor_receipt_sha256_lf']
    return peeled


def _before_governed_previous_bytes(root, path, active):
    active = _before_p0_handoff_capacity_bytes(root, path, active)
    receipt = json.loads((root / 'config/owner_daily_capacity_qualification.json').read_bytes())
    corrective = receipt.get('governed_previous_valuation_context_corrective', {})
    if path not in corrective.get('changed_source_paths', []):
        return active
    assert hashlib.sha256(active.replace(b'\r\n', b'\n')).hexdigest() == corrective['active_source_sha256_lf'][path]
    prior = subprocess.check_output(['git', 'show', f'{corrective["base_commit"]}:{path}'], cwd=root).replace(b'\r\n', b'\n')
    assert hashlib.sha256(prior).hexdigest() == corrective['prior_source_sha256_lf'][path]
    return prior


def test_governed_previous_valuation_context_capacity_successor_preserves_predecessor(tmp_path, monkeypatch):
    root = preflight.ROOT
    raw = (root / 'config/owner_daily_capacity_qualification.json').read_bytes()
    receipt = json.loads(raw)
    corrective = receipt['governed_previous_valuation_context_corrective']
    expected = subprocess.check_output(
        ['git', 'show', f'{corrective["base_commit"]}:config/owner_daily_capacity_qualification.json'],
        cwd=root,
    )
    assert _before_governed_previous_raw(raw).replace(b'\r\n', b'\n') == expected.replace(b'\r\n', b'\n')
    assert preflight.capacity_qualification(root)['source_matches'] is True
    assert corrective['new_capacity_measurement'] is corrective['whole_daily_requalification'] is False
    assert corrective['release_authority'] == 'NOT_GRANTED'
    from tools.qualify_e4_infrastructure import source_identity
    assert corrective['e4_v2_code_digest'] == _e4_before_phase0b(root)
    assert corrective['changed_source_paths'] == [
        'governed_previous_operation.py',
        'personal_investment_decision_action_center.py',
    ]
    for path in corrective['changed_source_paths']:
        previous = subprocess.check_output(['git', 'show', f'{corrective["base_commit"]}:{path}'], cwd=root)
        current = pinned_bytes(root / path).replace(b'\r\n', b'\n')
        # Later standard successors (import-only migration) are peeled to the bytes this corrective left.
        live = peel_standard_source(root, path, current)
        assert hashlib.sha256(previous.replace(b'\r\n', b'\n')).hexdigest() == corrective['prior_source_sha256_lf'][path]
        assert hashlib.sha256(live).hexdigest() == corrective['active_source_sha256_lf'][path]
        active = json.loads((root / "config/repository_layout.json").read_bytes())["relocations"].get(path, path)
        active_bytes = (root / active).read_bytes().replace(b'\r\n', b'\n')
        assert hashlib.sha256(active_bytes).hexdigest() == receipt['source_sha256'][active]
    (tmp_path / 'config').mkdir()
    bounded_receipt = copy.deepcopy(receipt)
    bounded_receipt['source_sha256'] = corrective['active_source_sha256_lf']
    (tmp_path / 'config/owner_daily_capacity_qualification.json').write_text(json.dumps(bounded_receipt), encoding='utf-8')
    monkeypatch.setattr(preflight, 'capacity_source_paths', lambda root: corrective['changed_source_paths'])
    for path in corrective['changed_source_paths']:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(peel_standard_source(root, path, pinned_bytes(root / path).replace(b'\r\n', b'\n')))
    assert preflight.capacity_qualification(tmp_path)['source_matches'] is True
    (tmp_path / 'governed_previous_operation.py').write_bytes(b'# tamper')
    assert preflight.capacity_qualification(tmp_path)['source_matches'] is False


def _before_research_receipt(receipt):
    receipt = _before_governed_previous_receipt(receipt)
    prior = copy.deepcopy(receipt)
    corrective = prior.pop('external_research_integration_corrective', None)
    if corrective:
        prior['source_sha256'].update(corrective['prior_source_sha256_lf'])
        for path in corrective['added_source_paths']:
            del prior['source_sha256'][path]
    return prior


def _before_research_raw(raw):
    raw = _before_governed_previous_raw(raw)
    receipt = json.loads(raw)
    corrective = receipt.get('external_research_integration_corrective')
    if corrective is None:
        return raw
    eol = b'\r\n' if b'\r\n' in raw else b'\n'
    marker = b',' + eol + b'  "external_research_integration_corrective": '
    assert raw.count(marker) == 1
    assert list(receipt)[-1] == 'external_research_integration_corrective'
    peeled = raw[:raw.index(marker)] + eol + b'}' + eol
    for path, digest in corrective['prior_source_sha256_lf'].items():
        active = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode()
        assert peeled.count(active) == 1
        peeled = peeled.replace(active, eol + f'    "{path}": "{digest}"'.encode(), 1)
    for path in corrective['added_source_paths']:
        pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode()
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b'', 1)
    assert json.loads(peeled) == _before_research_receipt(receipt)
    assert hashlib.sha256(peeled.replace(b'\r\n', b'\n')).hexdigest() == corrective['predecessor_receipt_sha256_lf']
    return peeled


def _before_research_bytes(root, path, active):
    receipt = json.loads((root / 'config/owner_daily_capacity_qualification.json').read_bytes())
    corrective = receipt.get('external_research_integration_corrective', {})
    if path not in corrective.get('changed_source_paths', []):
        return active
    assert hashlib.sha256(active.replace(b'\r\n',b'\n')).hexdigest() == corrective['active_source_sha256_lf'][path]
    prior = subprocess.check_output(['git','show',f'{corrective["base_commit"]}:{path}'],cwd=root).replace(b'\r\n',b'\n')
    assert hashlib.sha256(prior).hexdigest() == corrective['prior_source_sha256_lf'][path]
    return prior


def _standard_added_paths(receipt):
    from _capacity_receipt_chain import standard_added_paths
    return standard_added_paths(receipt)


def _paths_before_research(root):
    receipt = json.loads((root / 'config/owner_daily_capacity_qualification.json').read_bytes())
    from _capacity_receipt_chain import STANDARD_SUCCESSORS
    restored = {path for name in STANDARD_SUCCESSORS
                for path in receipt.get(name, {}).get("removed_source_positions", {})}
    return ((set(preflight.capacity_source_paths(root)) | restored)
            - set(receipt.get('external_research_integration_corrective',{}).get('added_source_paths',[]))
            - set(receipt.get('phase0_storage_survival_corrective',{}).get('added_source_paths',[]))
            - set(receipt.get('phase0b_sparse_iid_corrective',{}).get('added_source_paths',[]))
            - set(receipt.get('phase0c_feedback_publication_corrective',{}).get('added_source_paths',[]))
            - _standard_added_paths(receipt))


def test_research_capacity_preserves_exact_predecessor_receipt_and_e4():
    root = preflight.ROOT
    raw = _before_governed_previous_raw((root / 'config/owner_daily_capacity_qualification.json').read_bytes())
    receipt = json.loads(raw)
    corrective = receipt['external_research_integration_corrective']
    expected = subprocess.check_output(['git','show',f'{corrective["base_commit"]}:config/owner_daily_capacity_qualification.json'],cwd=root)
    assert _before_research_raw(raw).replace(b'\r\n',b'\n') == expected.replace(b'\r\n',b'\n')
    assert preflight.capacity_qualification(root)['source_matches'] is True
    assert corrective['new_capacity_measurement'] is corrective['whole_daily_requalification'] is False
    assert corrective['release_authority'] == 'NOT_GRANTED'
    from tools.qualify_e4_infrastructure import source_identity
    assert corrective['e4_v2_code_digest'] == _e4_before_phase0b(root)
    for path in corrective['changed_source_paths'] + corrective['added_source_paths']:
        assert hashlib.sha256((root/path).read_bytes().replace(b'\r\n',b'\n')).hexdigest() == corrective['active_source_sha256_lf'][path] == receipt['source_sha256'][path]


def _bytes_before_hose(root, path, active):
    receipt = json.loads((root / 'config/owner_daily_capacity_qualification.json').read_bytes())
    corrective = receipt.get('hose_disclosure_recovery_corrective', {})
    if path not in corrective.get('changed_source_paths', []):
        return active
    assert hashlib.sha256(active.replace(b'\r\n', b'\n')).hexdigest() == corrective['active_source_sha256_lf'][path]
    prior = subprocess.check_output(['git', 'show', f'{corrective["base_commit"]}:{path}'], cwd=root).replace(b'\r\n', b'\n')
    assert hashlib.sha256(prior).hexdigest() == corrective['prior_source_sha256_lf'][path]
    return prior



def _before_daily_resource_recovery(receipt):
    receipt = _before_daily_immediate_resource(receipt)
    prior = copy.deepcopy(receipt)
    corrective = prior.pop("daily_resource_recovery_corrective", None)
    if corrective:
        prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    return prior


def tree_ceiling_observation():
    observation = safe_observation()
    observation.update(available_physical_bytes=10153132032, available_commit_bytes=31764877312,
        capacity_qualification={"source_matches": True, "profile": "PR195_CURRENT_SCALE_BOUNDED_V1",
            "iid_max_bytes": preflight.LIVE_REQUALIFICATION_MAX_IID_BYTES,
            "tree_ceiling_iid_max_bytes": preflight.TREE_QUALIFIED_IID_BYTES})
    observation["retained"]["iid"]["file_bytes"] = 2468596284
    return observation


def test_december01_exact_scale_uses_conservative_tree_ceiling_not_old_measured_peak():
    observation = tree_ceiling_observation()
    result = preflight.evaluate(observation)
    assert result["classification"] == "READY"
    assert result["runtime_capacity_guard_required"] is True
    assert result["dimensions"]["physical"]["legacy_green_min_bytes"] == 10685495343
    assert result["dimensions"]["physical"]["green_min_bytes"] == 8*GIB + GIB//4 + GIB == 9932111872
    assert result["dimensions"]["physical"]["capacity_basis"] == "QUALIFIED_GUARDED_TREE_CEILING"
    assert result["dimensions"]["commit"]["green_min_bytes"] == 11005853696
    assert result["capacity_admission"]["qualified_iid_max_bytes"] == 2468596284
    assert preflight.QUALIFIED_PHYSICAL_BYTES == 8807153664
    assert preflight.LIVE_REQUALIFICATION_MAX_IID_BYTES == 2418715772
    observation["available_physical_bytes"] = 9932111871
    assert preflight.evaluate(observation)["classification"] == "AMBER"
    observation["available_physical_bytes"] += 1
    assert preflight.evaluate(observation)["classification"] == "READY"


@pytest.mark.parametrize("cause", ["larger", "source", "missing", "forged", "boolean", "commit", "writer", "disk", "provenance"])
def test_tree_ceiling_scope_and_every_other_gate_fail_closed(cause):
    observation = tree_ceiling_observation()
    if cause == "larger":
        observation["retained"]["iid"]["file_bytes"] += 1
    elif cause == "source":
        observation["capacity_qualification"]["source_matches"] = False
    elif cause == "missing":
        del observation["capacity_qualification"]["tree_ceiling_iid_max_bytes"]
    elif cause in {"forged", "boolean"}:
        observation["capacity_qualification"]["tree_ceiling_iid_max_bytes"] = True if cause == "boolean" else 2468596285
    elif cause == "commit":
        observation["available_commit_bytes"] = preflight.QUALIFIED_COMMIT_BYTES-1
    elif cause == "writer":
        observation["active_writers"] = [{"pid":123}]
    elif cause == "disk":
        observation["c_free_bytes"] = 24*GIB
    else:
        observation["repository"]["head_sha"] = "other"
    result = preflight.evaluate(observation)
    assert result["classification"] != "READY"
    if cause in {"larger", "source", "missing", "forged", "boolean"}:
        assert result["dimensions"]["physical"]["capacity_basis"] == "LEGACY_IID_MODEL"


def test_tree_recovery_exact_history_and_source_binding(tmp_path):
    from tools import verify_retention_reader_transition as transition
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_daily_immediate_resource_raw((root/relative).read_bytes())
    receipt = json.loads(raw)
    correction = receipt["daily_resource_recovery_corrective"]
    base = subprocess.check_output(["git", "show", f"{correction['base_commit']}:{relative}"], cwd=root)
    assert _before_daily_resource_recovery(receipt) == json.loads(base)
    for eol in (b"\n", b"\r\n"):
        assert _before_daily_resource_recovery_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", eol)) == base.replace(b"\r\n", b"\n").replace(b"\n", eol)
    assert correction["iid_bytes"] == 2468596284
    assert preflight.capacity_qualification(root)["tree_ceiling_iid_max_bytes"] == preflight.P0_RECOVERY_TREE_QUALIFIED_IID_BYTES
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    spec_path = "tests/fixtures/daily_resource_recovery_source_transition_v1.json"
    spec = json.loads((root/spec_path).read_bytes())
    (tmp_path/spec_path).parent.mkdir(parents=True)
    (tmp_path/spec_path).write_text(json.dumps(spec))
    for path, row in spec["sources"].items():
        live = _bytes_before_immediate(root, path)
        old = subprocess.check_output(["git", "show", f"{correction['base_commit']}:{path}"], cwd=root).replace(b"\r\n", b"\n")
        assert hashlib.sha256(live).hexdigest() == row["active_sha256_lf"] == receipt["source_sha256"][path]
        target = tmp_path/row["archive"]
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(old)
        assert transition._daily_resource_recovery_prior_bytes(tmp_path,path,live) == old
        with pytest.raises(ValueError,match="DAILY_RESOURCE_RECOVERY_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._daily_resource_recovery_prior_bytes(tmp_path,path,live+b" ")


def _before_daily_resource_recovery_raw(raw):
    raw = _before_daily_immediate_resource_raw(raw)
    receipt = json.loads(raw)
    if "daily_resource_recovery_corrective" not in receipt:
        return raw
    corrective = receipt["daily_resource_recovery_corrective"]
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "daily_resource_recovery_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        assert peeled.count(active) == 1
        peeled = peeled.replace(active, eol + f'    "{path}": "{digest}"'.encode("ascii"), 1)
    assert json.loads(peeled) == _before_daily_resource_recovery(receipt)
    return peeled

def _before_hose_disclosure_recovery(receipt):
    prior = copy.deepcopy(receipt)
    corrective = prior.pop('hose_disclosure_recovery_corrective', None)
    if corrective:
        prior['source_sha256'].update(corrective['prior_source_sha256_lf'])
    return prior



def _before_hose_disclosure_recovery_raw(raw):
    receipt = json.loads(raw)
    corrective = receipt.get('hose_disclosure_recovery_corrective')
    if corrective is None:
        return raw
    eol = b'\r\n' if b'\r\n' in raw else b'\n'
    marker = b',' + eol + b'  "hose_disclosure_recovery_corrective": '
    assert list(receipt)[-1] == 'hose_disclosure_recovery_corrective'
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b'}' + eol
    for path, digest in corrective['prior_source_sha256_lf'].items():
        active = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode()
        assert peeled.count(active) == 1
        peeled = peeled.replace(active, eol + f'    "{path}": "{digest}"'.encode(), 1)
    assert json.loads(peeled) == _before_hose_disclosure_recovery(receipt)
    assert hashlib.sha256(peeled.replace(b'\r\n', b'\n')).hexdigest() == corrective['predecessor_receipt_sha256_lf']
    return peeled



def test_hose_capacity_successor_preserves_exact_predecessor_and_bounds(tmp_path, monkeypatch):
    root = preflight.ROOT
    raw = _before_research_raw((root / 'config/owner_daily_capacity_qualification.json').read_bytes())
    receipt = json.loads(raw)
    corrective = receipt['hose_disclosure_recovery_corrective']
    old = subprocess.check_output(['git', 'show', f'{corrective["base_commit"]}:config/owner_daily_capacity_qualification.json'], cwd=root)
    assert _before_hose_disclosure_recovery_raw(raw).replace(b'\r\n', b'\n') == old.replace(b'\r\n', b'\n')
    assert corrective['new_capacity_measurement'] is corrective['whole_daily_requalification'] is False
    assert corrective['release_authority'] == 'NOT_GRANTED'
    before = json.loads(old)
    for key in ('daily_immediate_resource_corrective', 'daily_resource_recovery_corrective', 'earnings_quality_corrective'):
        assert receipt[key] == before[key]
    assert corrective['e4_v2_code_digest'] == before['earnings_quality_corrective']['e4_v2_code_digest']
    assert corrective['changed_source_paths'] == ['hose_public_xhr_and_periodic_series_recon.py', 'stocklookup_core/acquisition/official_acquisition_budget.py']
    assert preflight.capacity_qualification(root)['source_matches'] is True
    for path in corrective['changed_source_paths']:
        previous = subprocess.check_output(['git','show',f'{corrective["base_commit"]}:{path}'],cwd=root)
        # Standard successors (e.g. Macro A import migration) are peeled to the bytes this corrective left.
        live = peel_standard_source(root, path, pinned_bytes(root / path).replace(b'\r\n', b'\n'))
        assert hashlib.sha256(previous.replace(b'\r\n',b'\n')).hexdigest() == corrective['prior_source_sha256_lf'][path]
        assert hashlib.sha256(live).hexdigest() == corrective['active_source_sha256_lf'][path] == receipt['source_sha256'][path]
    (tmp_path / 'config').mkdir()
    bounded_receipt = copy.deepcopy(receipt)
    bounded_receipt['source_sha256'] = corrective['active_source_sha256_lf']
    (tmp_path / 'config/owner_daily_capacity_qualification.json').write_text(json.dumps(bounded_receipt), encoding='utf-8')
    monkeypatch.setattr(preflight, 'capacity_source_paths', lambda root: corrective['changed_source_paths'])
    for path in corrective['changed_source_paths']:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(peel_standard_source(root, path, pinned_bytes(root / path).replace(b'\r\n', b'\n')))
    assert preflight.capacity_qualification(tmp_path)['source_matches'] is True
    # Even a single unreviewed byte fails the complete-source equality gate.
    (tmp_path / corrective['changed_source_paths'][0]).write_bytes(b'# tamper')
    assert preflight.capacity_qualification(tmp_path)['source_matches'] is False



def _before_earnings_quality(receipt):
    receipt = _before_hose_disclosure_recovery(_before_research_receipt(receipt))
    prior = copy.deepcopy(receipt)
    corrective = prior.pop("earnings_quality_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    return prior, corrective


def _before_earnings_quality_raw(raw):
    raw = _before_hose_disclosure_recovery_raw(_before_research_raw(raw))
    receipt = json.loads(raw)
    if "earnings_quality_corrective" not in receipt:
        return raw
    prior, corrective = _before_earnings_quality(receipt)
    assert list(receipt)[-1] == "earnings_quality_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "earnings_quality_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    assert json.loads(peeled) == prior
    return peeled


def test_earnings_quality_capacity_preserves_exact_predecessor_and_rejects_tamper(tmp_path):
    from tools import verify_retention_reader_transition as transition

    root = preflight.ROOT
    raw = _before_p0_handoff_capacity_raw((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    prior_bytes = subprocess.check_output([
        "git", "show", "707ec26f:config/owner_daily_capacity_qualification.json"], cwd=root)
    assert _before_earnings_quality_raw(raw).replace(b"\r\n", b"\n") == prior_bytes.replace(b"\r\n", b"\n")
    receipt = json.loads(raw)
    corrective = receipt["earnings_quality_corrective"]
    spec = transition._earnings_quality_spec(root)
    assert corrective["predecessor_corrective"] == "daily_immediate_resource_corrective"
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert preflight.capacity_qualification(root)["source_matches"] is True
    target = tmp_path / transition.EARNINGS_QUALITY_MANIFEST
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(spec), encoding="utf-8")
    for path in transition.EARNINGS_QUALITY_SOURCES:
        row = spec["sources"][path]
        old = subprocess.check_output(["git", "show", f"707ec26f:{path}"], cwd=root).replace(b"\r\n", b"\n")
        live = transition._p0_handoff_capacity_prior_bytes(root, path, transition._live_source_bytes(root, path).replace(b"\r\n", b"\n"))
        assert receipt["source_sha256"][path] == hashlib.sha256(live).hexdigest() == row["active_sha256_lf"]
        assert corrective["prior_source_sha256_lf"][path] == hashlib.sha256(old).hexdigest() == row["prior_sha256_lf"]
        archive = tmp_path / row["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(old)
        assert transition._earnings_quality_prior_bytes(tmp_path, path, live) == old
        with pytest.raises(ValueError, match="EARNINGS_QUALITY_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._earnings_quality_prior_bytes(tmp_path, path, live + b"# tamper")
        archive.write_bytes(old + b"# tamper")
        with pytest.raises(ValueError, match="EARNINGS_QUALITY_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._earnings_quality_prior_bytes(tmp_path, path, live)


def _before_valuation_b_pdf_runtime(receipt):
    receipt = _before_daily_resource_recovery(receipt)
    prior = copy.deepcopy(receipt)
    if "earnings_quality_corrective" in prior:
        prior, _ = _before_earnings_quality(prior)
    corrective = prior.pop("valuation_b_pdf_runtime_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for path in corrective["added_source_paths"]:
        del prior["source_sha256"][path]
    return prior, corrective


def _before_valuation_b_pdf_runtime_raw(raw):
    raw = _before_daily_resource_recovery_raw(_before_earnings_quality_raw(raw))
    receipt = json.loads(raw)
    if "valuation_b_pdf_runtime_corrective" not in receipt:
        return raw
    prior, corrective = _before_valuation_b_pdf_runtime(receipt)
    assert list(receipt)[-1] == "valuation_b_pdf_runtime_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "valuation_b_pdf_runtime_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    assert json.loads(peeled) == prior
    return peeled


def _before_external_research_store(receipt):
    prior = copy.deepcopy(receipt)
    if "valuation_b_pdf_runtime_corrective" in prior:
        prior, _ = _before_valuation_b_pdf_runtime(prior)
    corrective = prior.pop("external_research_store_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for path in corrective["added_source_paths"]:
        del prior["source_sha256"][path]
    return prior, corrective


def _before_external_research_store_raw(raw):
    raw = _before_valuation_b_pdf_runtime_raw(raw)
    receipt = json.loads(raw)
    if "external_research_store_corrective" not in receipt:
        return raw
    prior, corrective = _before_external_research_store(receipt)
    assert list(receipt)[-1] == "external_research_store_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "external_research_store_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b"", 1)
    assert json.loads(peeled) == prior
    return peeled


def _before_vowner_d3_wiring(receipt):
    prior = copy.deepcopy(receipt)
    if "external_research_store_corrective" in prior:
        prior, _ = _before_external_research_store(prior)
    corrective = prior.pop("vowner_d3_wiring_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for path in corrective["added_source_paths"]:
        del prior["source_sha256"][path]
    return prior, corrective


def _before_vowner_d3_wiring_raw(raw):
    raw = _before_external_research_store_raw(raw)
    receipt = json.loads(raw)
    if "vowner_d3_wiring_corrective" not in receipt:
        return raw
    prior, corrective = _before_vowner_d3_wiring(receipt)
    assert list(receipt)[-1] == "vowner_d3_wiring_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "vowner_d3_wiring_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b"", 1)
    assert json.loads(peeled) == prior
    return peeled



def _external_corrective(root):
    return json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())["external_research_store_corrective"]


def _source_bytes_before_external(root, path):
    from tools import verify_retention_reader_transition as transition
    live = peel_standard_source(root, path, pinned_bytes(root / path).replace(b"\r\n", b"\n"))
    live = transition._p0_handoff_capacity_prior_bytes(root, path, live)
    live = transition._earnings_quality_prior_bytes(root, path, live)
    active = transition._valuation_b_pdf_runtime_prior_bytes(root, path, live)
    active = _bytes_before_hose(root, path, _before_research_bytes(root, path, _before_governed_previous_bytes(root, path, active)))
    return transition._external_research_store_prior_bytes(root, path, active)


def _source_bytes_before_vowner(root, path):
    from tools import verify_retention_reader_transition as transition
    return transition._vowner_d3_wiring_prior_bytes(root, path, _source_bytes_before_external(root, path))


def _vowner_corrective(root):
    return json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())["vowner_d3_wiring_corrective"]


def _before_vietstock_collection_stop(receipt):
    prior = copy.deepcopy(receipt)
    if "vowner_d3_wiring_corrective" in prior:
        prior, _ = _before_vowner_d3_wiring(prior)
    corrective = prior.pop("vietstock_collection_stop_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for path in corrective["added_source_paths"]:
        del prior["source_sha256"][path]
    return prior, corrective


def _before_vietstock_collection_stop_raw(raw):
    raw = _before_vowner_d3_wiring_raw(raw)
    receipt = json.loads(raw)
    if "vietstock_collection_stop_corrective" not in receipt:
        return raw
    prior, corrective = _before_vietstock_collection_stop(receipt)
    assert list(receipt)[-1] == "vietstock_collection_stop_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "vietstock_collection_stop_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b"", 1)
    assert json.loads(peeled) == prior
    return peeled


def test_vietstock_collection_stop_capacity_exact_chain_and_history():
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_vowner_d3_wiring_raw((root / relative).read_bytes())
    receipt = json.loads(raw)
    prior, corrective = _before_vietstock_collection_stop(receipt)
    assert list(receipt)[-3:] == ["d3_provider_rights_corrective", "pe_unblock_provider_ttm_corrective", "vietstock_collection_stop_corrective"]
    assert corrective["base_commit"] == "d2089f9399c89ec30ba2f4d38625b7aa6713d61c"
    assert corrective["predecessor_corrective"] == "pe_unblock_provider_ttm_corrective"
    assert list(corrective) == list(prior["pe_unblock_provider_ttm_corrective"])
    assert corrective["scope"] == "VIETSTOCK_COLLECTION_STOP_COMPATIBILITY_PIN_UPDATE_ONLY"
    changed = [
        "ai_analyzer.py", "config/provider_research_valuation_rights.json",
        "dashboard_release_publisher.py", "export_ai_bundle.py", "news_sync.py",
        "news_ticker_mapping.py", "publish_dashboard.py", "semantic_evidence_bridge.py", "stock_analyzer.py",
        "stocklookup_core/evidence/approved_issuer_ir_financial_evidence.py",
        "stocklookup_core/evidence/bounded_official_route_evidence_enrichment.py",
        "stocklookup_core/evidence/hnx_financial_filing_scaleout.py",
        "stocklookup_core/evidence/hnx_official_issuer_profile_multi_gate.py",
        "stocklookup_core/evidence/hose_source_surface_authority_qualification.py",
        "stocklookup_core/evidence/official_document_acquisition.py",
        "stocklookup_core/evidence/official_source_registry.py",
        "stocklookup_core/evidence/official_source_route_coverage.py",
        "stocklookup_core/research/ai_handoff_publication.py",
        "stocklookup_core/valuation/provider_research_valuation.py",
        "tools/run_liquidity_authority_closure.py", "tools/run_official_issuer_disclosure_acquisition.py",
        "tools/verify_retention_reader_transition.py",
    ]
    added = ["config/vietstock_collection.json", "stocklookup_core/acquisition/vietstock_policy.py"]
    assert corrective["changed_source_paths"] == changed
    assert corrective["added_source_paths"] == added
    assert set(corrective["prior_source_sha256_lf"]) == set(changed)
    assert set(corrective["active_source_sha256_lf"]) == set(changed + added)
    assert corrective["source_transition"] == "tests/fixtures/vietstock_collection_stop_source_transition_v1.json"
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["compatibility"] == (
        "COMPATIBILITY pin update only. No new capacity measurement was performed. "
        "Prior measured values, IID bounds, physical/commit limits, runtime safeguards, financial registry "
        "selectors and E4 source identity are unchanged. V-AUTO collection stays OFF; V-OWNER Owner-account "
        "structured imports and labeled derived research are allowed privately, with no raw-file/bulk-table "
        "export or public values. Retained evidence is preserved. "
        "No Daily launch or release authority is granted.")
    base = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(base)
    assert _before_vietstock_collection_stop_raw(raw) == base
    for eol in (b"\n", b"\r\n"):
        assert _before_vietstock_collection_stop_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", eol)) == (
            base.replace(b"\r\n", b"\n").replace(b"\n", eol))
    assert _before_vietstock_collection_stop_raw(base) == base
    changed_names = set(subprocess.check_output(
        ["git", "diff", "--name-only", corrective["base_commit"], _vowner_corrective(root)["base_commit"]], cwd=root, text=True).splitlines())
    assert changed_names.intersection(prior["source_sha256"]) == set(changed)
    for path in changed:
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == (
            corrective["prior_source_sha256_lf"][path]) == prior["source_sha256"][path]
        assert corrective["prior_source_sha256_lf"][path] != corrective["active_source_sha256_lf"][path]
    for path in changed + added:
        assert hashlib.sha256(_source_bytes_before_vowner(root, path).replace(b"\r\n", b"\n")).hexdigest() == (
            corrective["active_source_sha256_lf"][path]) == receipt["source_sha256"][path]
    assert not set(added).intersection(prior["source_sha256"])
    assert (_paths_before_research(root) - set(_external_corrective(root)["added_source_paths"])
            - set(_vowner_corrective(root)["added_source_paths"])) == set(prior["source_sha256"]) | set(added)
    assert receipt["financial_registry_inputs"] == prior["financial_registry_inputs"]
    identity = source_identity(root, version="v2")
    assert corrective["e4_v2_code_digest"] == prior["pe_unblock_provider_ttm_corrective"]["e4_v2_code_digest"]
    assert corrective["e4_v2_code_digest"] == _e4_before_phase0b(root)
    frozen = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())
    protected = set(frozen["source_sha256_lf"])
    # A relocation alone is not a frozen identity; only relocate actual hash pins.
    protected.update(frozen["relocations"].get(path, path) for path in list(protected))
    protected.update(source["path"] for source in identity["sources"].values())
    assert not protected.intersection(changed + added + [relative, "tests/test_owner_daily_host_preflight.py"])
    assert preflight.capacity_qualification(root)["source_matches"] is True


def _source_bytes_before_vietstock(root, path):
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    corrective = receipt["vietstock_collection_stop_corrective"]
    active = _source_bytes_before_vowner(root, path)
    if path not in corrective["prior_source_sha256_lf"]:
        return active
    from tools import verify_retention_reader_transition as transition
    return transition._vietstock_collection_stop_prior_bytes(root, path, active.replace(b"\r\n", b"\n"))


def _capacity_paths_before_vietstock(root):
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    return (_paths_before_research(root) - set(receipt.get("external_research_store_corrective", {}).get("added_source_paths", [])) - set(_vowner_corrective(root)["added_source_paths"])
            - set(receipt["vietstock_collection_stop_corrective"]["added_source_paths"]))


def _pe_predecessor_bytes(root, path):
    from tools import verify_retention_reader_transition as transition
    active = _source_bytes_before_vietstock(root, path).replace(b"\r\n", b"\n")
    return transition._pe_unblock_provider_ttm_prior_bytes(root, path, active)


def _e4_identity_before_pe(root):
    return _e4_identity_before_d3(root, peel_d3=False)


def _e4_identity_before_d3(root, peel_d3=True):
    from tools.qualify_e4_infrastructure import source_identity
    from tools import verify_retention_reader_transition as transition

    identity = source_identity(root, version="v2")
    digest = hashlib.sha256(b"e4_infrastructure_source/v2\0")
    # Bind the pre-relocation inventory before peeling its historical successors.
    from tools.qualify_e4_infrastructure import V1_SOURCES
    from _capacity_receipt_chain import pinned_bytes
    paths = dict(V1_SOURCES)
    for label, row in identity["sources"].items():
        row["path"] = paths.get(label, row["path"])
        content = pinned_bytes(root / row["path"]).replace(b"\r\n", b"\n")
        content = transition._vowner_d3_wiring_prior_bytes(root, row["path"], content)
        content = transition._vietstock_collection_stop_prior_bytes(root, row["path"], content)
        content = transition._pe_unblock_provider_ttm_prior_bytes(root, row["path"], content)
        if peel_d3:
            content = transition._d3_provider_rights_prior_bytes(root, row["path"], content)
        row["source_sha256_lf"] = hashlib.sha256(content).hexdigest()
        digest.update(label.encode() + b"\0" + hashlib.sha256(content).digest())
    identity["code_digest"] = digest.hexdigest()
    return identity


def _before_pe_unblock_provider_ttm(receipt):
    prior = copy.deepcopy(receipt)
    if "vietstock_collection_stop_corrective" in prior:
        prior, _ = _before_vietstock_collection_stop(prior)
    corrective = prior.pop("pe_unblock_provider_ttm_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for path in corrective["added_source_paths"]:
        del prior["source_sha256"][path]
    return prior, corrective


def _before_pe_unblock_provider_ttm_raw(raw):
    raw = _before_vietstock_collection_stop_raw(raw)
    receipt = json.loads(raw)
    if "pe_unblock_provider_ttm_corrective" not in receipt:
        return raw
    prior, corrective = _before_pe_unblock_provider_ttm(receipt)
    assert list(receipt)[-1] == "pe_unblock_provider_ttm_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "pe_unblock_provider_ttm_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b"", 1)
    assert json.loads(peeled) == prior
    return peeled


def test_pe_unblock_provider_ttm_capacity_exact_chain_and_history():
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_vietstock_collection_stop_raw((root / relative).read_bytes())
    receipt = json.loads(raw)
    prior, corrective = _before_pe_unblock_provider_ttm(receipt)
    assert list(receipt)[-2:] == ["d3_provider_rights_corrective", "pe_unblock_provider_ttm_corrective"]
    assert corrective["base_commit"] == "db406cd35d39bb82bc5fe4ed813dda95c4ff0fd7"
    assert corrective["predecessor_corrective"] == "d3_provider_rights_corrective"
    assert list(corrective) == list(prior["d3_provider_rights_corrective"])
    assert corrective["scope"] == "PE_UNBLOCK_PROVIDER_TTM_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["source_transition"] == "tests/fixtures/pe_unblock_provider_ttm_source_transition_v1.json"
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    base = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(base)
    assert _before_pe_unblock_provider_ttm_raw(raw) == base
    for eol in (b"\n", b"\r\n"):
        assert _before_pe_unblock_provider_ttm_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", eol)) == (
            base.replace(b"\r\n", b"\n").replace(b"\n", eol))
    assert _before_pe_unblock_provider_ttm_raw(base) == base
    changed, added = corrective["changed_source_paths"], corrective["added_source_paths"]
    assert changed == sorted(path for path, digest in prior["source_sha256"].items()
                             if hashlib.sha256(_source_bytes_before_vietstock(root, path).replace(b"\r\n", b"\n")).hexdigest() != digest)
    assert set(added) == set(_capacity_paths_before_vietstock(root)) - set(prior["source_sha256"])
    assert set(corrective["prior_source_sha256_lf"]) == set(changed)
    assert set(corrective["active_source_sha256_lf"]) == set(changed + added)
    for path in changed:
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == prior["source_sha256"][path] == corrective["prior_source_sha256_lf"][path]
    for path in changed + added:
        assert hashlib.sha256(_source_bytes_before_vietstock(root, path).replace(b"\r\n", b"\n")).hexdigest() == receipt["source_sha256"][path] == corrective["active_source_sha256_lf"][path]
    assert set(_capacity_paths_before_vietstock(root)) == set(receipt["source_sha256"])
    assert receipt["financial_registry_inputs"] == prior["financial_registry_inputs"]
    assert corrective["e4_v2_code_digest"] == _e4_before_phase0b(root)
    assert corrective["e4_v2_code_digest"] != prior["d3_provider_rights_corrective"]["e4_v2_code_digest"]
    assert prior["d3_provider_rights_corrective"]["e4_v2_code_digest"] == _e4_identity_before_pe(root)["code_digest"]
    assert preflight.capacity_qualification(root)["source_matches"] is True


def test_pe_unblock_provider_ttm_source_transition_exact_archives_and_fail_closed(tmp_path):
    from tools import verify_retention_reader_transition as transition

    root = preflight.ROOT
    spec = json.loads((root / transition.PE_UNBLOCK_PROVIDER_TTM_MANIFEST).read_bytes())
    target = tmp_path / transition.PE_UNBLOCK_PROVIDER_TTM_MANIFEST
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(spec), encoding="utf-8")
    for path, row in spec["sources"].items():
        expected = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{path}"], cwd=root).replace(b"\r\n", b"\n")
        archived = (root / row["archive"]).read_bytes().replace(b"\r\n", b"\n")
        assert archived == expected
        active = _source_bytes_before_vietstock(root, path).replace(b"\r\n", b"\n")
        assert transition._pe_unblock_provider_ttm_prior_bytes(root, path, active) == archived
        assert transition._pe_unblock_provider_ttm_prior_bytes(root, path, archived) == archived
        archive = tmp_path / row["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(archived)
        with pytest.raises(ValueError, match="PE_UNBLOCK_PROVIDER_TTM_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._pe_unblock_provider_ttm_prior_bytes(tmp_path, path, active + b" ")
        archive.write_bytes(archived + b" ")
        with pytest.raises(ValueError, match="PE_UNBLOCK_PROVIDER_TTM_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._pe_unblock_provider_ttm_prior_bytes(tmp_path, path, active)
    spec["release_authority"] = "GRANTED"
    target.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="PE_UNBLOCK_PROVIDER_TTM_SOURCE_TRANSITION_SCOPE_INVALID"):
        transition._pe_unblock_provider_ttm_spec(tmp_path)


def _before_d3_provider_rights(receipt):
    prior = copy.deepcopy(receipt)
    if "vietstock_collection_stop_corrective" in prior:
        prior, _ = _before_vietstock_collection_stop(prior)
    if "pe_unblock_provider_ttm_corrective" in prior:
        prior, _ = _before_pe_unblock_provider_ttm(prior)
    corrective = prior.pop("d3_provider_rights_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for path in corrective["added_source_paths"]:
        del prior["source_sha256"][path]
    return prior, corrective


def _before_d3_provider_rights_raw(raw):
    raw = _before_pe_unblock_provider_ttm_raw(raw)
    receipt = json.loads(raw)
    if "d3_provider_rights_corrective" not in receipt:
        return raw
    prior, corrective = _before_d3_provider_rights(receipt)
    assert list(receipt)[-1] == "d3_provider_rights_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "d3_provider_rights_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b"", 1)
    assert json.loads(peeled) == prior
    return peeled


def test_d3_provider_rights_capacity_exact_chain_and_history():
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_pe_unblock_provider_ttm_raw((root / relative).read_bytes())
    receipt = json.loads(raw)
    prior, corrective = _before_d3_provider_rights(receipt)
    assert list(receipt)[-2:] == ["governance_rebaseline_corrective", "d3_provider_rights_corrective"]
    assert corrective["base_commit"] == "7590ca725c4e515991f8b5610732124cc5553673"
    assert corrective["predecessor_corrective"] == "governance_rebaseline_corrective"
    assert list(corrective) == list(prior["governance_rebaseline_corrective"])
    assert corrective["scope"] == "D3_SURFACE_RIGHTS_RESEARCH_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["source_transition"] == "tests/fixtures/d3_provider_rights_source_transition_v1.json"
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    base = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(base)
    assert _before_d3_provider_rights_raw(raw) == base
    for eol in (b"\n", b"\r\n"):
        assert _before_d3_provider_rights_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", eol)) == (
            base.replace(b"\r\n", b"\n").replace(b"\n", eol))
    assert _before_d3_provider_rights_raw(base) == base
    changed, added = corrective["changed_source_paths"], corrective["added_source_paths"]
    assert changed == sorted(path for path, digest in prior["source_sha256"].items()
                             if hashlib.sha256(_pe_predecessor_bytes(root, path)).hexdigest() != digest)
    assert set(added) == set(_capacity_paths_before_vietstock(root)) - set(prior["source_sha256"])
    assert set(corrective["prior_source_sha256_lf"]) == set(changed)
    assert set(corrective["active_source_sha256_lf"]) == set(changed + added)
    for path in changed:
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == prior["source_sha256"][path] == corrective["prior_source_sha256_lf"][path]
    for path in changed + added:
        assert hashlib.sha256(_pe_predecessor_bytes(root, path)).hexdigest() == receipt["source_sha256"][path] == corrective["active_source_sha256_lf"][path]
    assert set(_capacity_paths_before_vietstock(root)) == set(receipt["source_sha256"])
    assert receipt["financial_registry_inputs"] == prior["financial_registry_inputs"]
    assert corrective["e4_v2_code_digest"] == _e4_identity_before_pe(root)["code_digest"]
    assert corrective["e4_v2_code_digest"] != prior["governance_rebaseline_corrective"]["e4_v2_code_digest"]
    assert prior["governance_rebaseline_corrective"]["e4_v2_code_digest"] == _e4_identity_before_d3(root)["code_digest"]
    assert preflight.capacity_qualification(root)["source_matches"] is True


def test_vietstock_source_transition_exact_archives_and_fail_closed(tmp_path):
    from tools import verify_retention_reader_transition as transition

    root = preflight.ROOT
    spec = json.loads((root / transition.VIETSTOCK_COLLECTION_STOP_MANIFEST).read_bytes())
    target = tmp_path / transition.VIETSTOCK_COLLECTION_STOP_MANIFEST
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(spec), encoding="utf-8")
    for path, row in spec["sources"].items():
        expected = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{path}"], cwd=root).replace(b"\r\n", b"\n")
        archived = (root / row["archive"]).read_bytes().replace(b"\r\n", b"\n")
        assert archived == expected
        active = _source_bytes_before_vowner(root, path).replace(b"\r\n", b"\n")
        assert transition._vietstock_collection_stop_prior_bytes(root, path, active) == archived
        assert transition._vietstock_collection_stop_prior_bytes(root, path, archived) == archived
        archive = tmp_path / row["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(archived)
        with pytest.raises(ValueError, match="VIETSTOCK_COLLECTION_STOP_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._vietstock_collection_stop_prior_bytes(tmp_path, path, active + b" ")
        archive.write_bytes(archived + b" ")
        with pytest.raises(ValueError, match="VIETSTOCK_COLLECTION_STOP_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._vietstock_collection_stop_prior_bytes(tmp_path, path, active)
    spec["release_authority"] = "GRANTED"
    target.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="VIETSTOCK_COLLECTION_STOP_SOURCE_TRANSITION_SCOPE_INVALID"):
        transition._vietstock_collection_stop_spec(tmp_path)


def test_d3_source_transition_exact_archives_and_fail_closed(tmp_path):
    from tools import verify_retention_reader_transition as transition

    root = preflight.ROOT
    spec = json.loads((root / transition.D3_PROVIDER_RIGHTS_MANIFEST).read_bytes())
    target = tmp_path / transition.D3_PROVIDER_RIGHTS_MANIFEST
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(spec), encoding="utf-8")
    for path, row in spec["sources"].items():
        expected = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{path}"], cwd=root).replace(b"\r\n", b"\n")
        archived = (root / row["archive"]).read_bytes().replace(b"\r\n", b"\n")
        assert archived == expected
        active = _pe_predecessor_bytes(root, path)
        assert transition._d3_provider_rights_prior_bytes(root, path, active) == archived
        assert transition._d3_provider_rights_prior_bytes(root, path, archived) == archived
        archive = tmp_path / row["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(archived)
        with pytest.raises(ValueError, match="D3_PROVIDER_RIGHTS_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._d3_provider_rights_prior_bytes(tmp_path, path, active + b" ")
        archive.write_bytes(archived + b" ")
        with pytest.raises(ValueError, match="D3_PROVIDER_RIGHTS_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._d3_provider_rights_prior_bytes(tmp_path, path, active)
    spec["release_authority"] = "GRANTED"
    target.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="D3_PROVIDER_RIGHTS_SOURCE_TRANSITION_SCOPE_INVALID"):
        transition._d3_provider_rights_spec(tmp_path)


def _before_governance_rebaseline(receipt):
    prior = copy.deepcopy(receipt)
    if "d3_provider_rights_corrective" in prior:
        prior, _ = _before_d3_provider_rights(prior)
    corrective = prior.pop("governance_rebaseline_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    assert corrective["added_source_paths"] == []
    return prior, corrective


def _before_governance_rebaseline_raw(raw):
    raw = _before_d3_provider_rights_raw(raw)
    receipt = json.loads(raw)
    if "governance_rebaseline_corrective" not in receipt:
        return raw
    prior, corrective = _before_governance_rebaseline(receipt)
    assert list(receipt)[-1] == "governance_rebaseline_corrective"
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    marker = b"," + eol + b'  "governance_rebaseline_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + eol + b"}" + eol
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = eol + f'    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = eol + f'    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    assert json.loads(peeled) == prior
    return peeled


def test_governance_rebaseline_capacity_exact_chain_and_history():
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_d3_provider_rights_raw((root / relative).read_bytes())
    receipt = json.loads(raw)
    prior, corrective = _before_governance_rebaseline(receipt)
    assert list(receipt)[-2:] == ["d2_admission_fixes_corrective", "governance_rebaseline_corrective"]
    assert corrective["base_commit"] == "40789bde40b08dba948f11f3eb377689c0185c9a"
    assert corrective["predecessor_corrective"] == "d2_admission_fixes_corrective"
    assert list(corrective) == list(prior["valuation_b_activation_corrective"])
    assert corrective["scope"] == "GOVERNANCE_REBASELINE_DEPENDENCY_COMPATIBILITY_PIN_UPDATE_ONLY"
    changed = ["constraints.txt", "requirements-test.txt", "tools/check_architecture.py"]
    assert corrective["changed_source_paths"] == changed
    assert corrective["added_source_paths"] == []
    assert corrective["source_transition"] is None
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["compatibility"] == (
        "COMPATIBILITY pin update only. No new capacity measurement was performed. "
        "Prior measured values, IID bounds, physical/commit limits, runtime safeguards, financial registry "
        "selectors and E4 source identity are unchanged. Governance rebaseline D6 extraction/OCR test "
        "dependency declarations only. No Daily launch or release authority is granted.")
    base = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(base)
    # Literal restoration protects every historical member, measurement, limit and selector.
    assert _before_governance_rebaseline_raw(raw) == base
    for eol in (b"\n", b"\r\n"):
        assert _before_governance_rebaseline_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", eol)) == (
            base.replace(b"\r\n", b"\n").replace(b"\n", eol))
    assert _before_governance_rebaseline_raw(base) == base
    changed_names = set(subprocess.check_output(
        ["git", "diff", "--name-only", corrective["base_commit"],
         json.loads((root / relative).read_bytes())["d3_provider_rights_corrective"]["base_commit"]], cwd=root, text=True).splitlines())
    assert changed_names.intersection(prior["source_sha256"]) == set(changed)
    assert set(corrective["prior_source_sha256_lf"]) == set(corrective["active_source_sha256_lf"]) == set(changed)
    for path in changed:
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root)
        old_digest = hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest()
        active_digest = hashlib.sha256(_source_bytes_before_external(root, path)).hexdigest()
        assert corrective["prior_source_sha256_lf"][path] == prior["source_sha256"][path] == old_digest
        assert corrective["active_source_sha256_lf"][path] == receipt["source_sha256"][path] == active_digest != old_digest
    assert set(_capacity_paths_before_vietstock(root)) - set(json.loads((root / relative).read_bytes())["d3_provider_rights_corrective"]["added_source_paths"]) == set(prior["source_sha256"])
    assert receipt["financial_registry_inputs"] == prior["financial_registry_inputs"]
    assert corrective["e4_v2_code_digest"] == prior["d2_admission_fixes_corrective"]["e4_v2_code_digest"]
    assert corrective["e4_v2_code_digest"] == _e4_identity_before_d3(root)["code_digest"]
    assert preflight.capacity_qualification(root)["source_matches"] is True


def _before_d2_admission_fixes(receipt):
    prior = copy.deepcopy(receipt)
    if "governance_rebaseline_corrective" in prior:
        prior, _ = _before_governance_rebaseline(prior)
    corrective = prior.pop("d2_admission_fixes_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    prior["financial_registry_inputs"] = corrective["prior_financial_registry_inputs"]
    return prior, corrective


def _before_d2_admission_fixes_raw(raw):
    raw = _before_governance_rebaseline_raw(raw)
    raw = raw.replace(b"\r\n", b"\n")
    receipt = json.loads(raw)
    if "d2_admission_fixes_corrective" not in receipt:
        return raw
    prior, corrective = _before_d2_admission_fixes(receipt)
    assert list(receipt)[-1] == "d2_admission_fixes_corrective"
    marker = b',\n  "d2_admission_fixes_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + b"\n}\n"
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = f'\n    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b"", 1)
    active_selectors = json.dumps(corrective["active_financial_registry_inputs"], indent=2).replace("\n", "\n  ").encode()
    prior_selectors = json.dumps(corrective["prior_financial_registry_inputs"], indent=2).replace("\n", "\n  ").encode()
    assert peeled.count(active_selectors) == 1
    peeled = peeled.replace(active_selectors, prior_selectors, 1)
    assert json.loads(peeled) == prior
    return peeled


def _before_valuation_b_activation(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    corrective = prior.pop("valuation_b_activation_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    assert corrective["added_source_paths"] == []
    return prior, corrective


def _before_valuation_b_activation_raw(raw):
    raw = _before_d2_admission_fixes_raw(raw)
    raw = raw.replace(b"\r\n", b"\n")
    receipt = json.loads(raw)
    if "valuation_b_activation_corrective" not in receipt:
        return raw
    prior, corrective = _before_valuation_b_activation(receipt)
    assert list(receipt)[-1] == "valuation_b_activation_corrective"
    marker = b',\n  "valuation_b_activation_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + b"\n}\n"
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = f'\n    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    assert json.loads(peeled) == prior
    return peeled


def _before_d2_admission_enablement(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    corrective = prior.pop("d2_admission_enablement_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    prior["financial_registry_inputs"] = corrective["prior_financial_registry_inputs"]
    return prior, corrective


def _before_d2_admission_enablement_raw(raw):
    raw = _before_d2_admission_fixes_raw(raw)
    raw = _before_valuation_b_activation_raw(raw)
    receipt = json.loads(raw)
    if "d2_admission_enablement_corrective" not in receipt:
        return raw
    prior, corrective = _before_d2_admission_enablement(receipt)
    assert list(receipt)[-1] == "d2_admission_enablement_corrective"
    marker = b',\n  "d2_admission_enablement_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + b"\n}\n"
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = f'\n    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(pin) == 1
        peeled = peeled.replace(pin, b"", 1)
    active_selectors = json.dumps(corrective["active_financial_registry_inputs"], indent=2).replace("\n", "\n  ").encode()
    prior_selectors = json.dumps(corrective["prior_financial_registry_inputs"], indent=2).replace("\n", "\n  ").encode()
    assert peeled.count(active_selectors) == 1
    peeled = peeled.replace(active_selectors, prior_selectors, 1)
    assert json.loads(peeled) == prior
    return peeled


def _before_dual_reader_form_support(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "d2_admission_enablement_corrective" in prior:
        prior, _ = _before_d2_admission_enablement(prior)
    corrective = prior.pop("dual_reader_form_support_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def _before_dual_reader_form_support_raw(raw):
    raw = _before_d2_admission_fixes_raw(raw)
    raw = _before_valuation_b_activation_raw(raw)
    raw = _before_d2_admission_enablement_raw(raw)
    receipt = json.loads(raw)
    prior, corrective = _before_dual_reader_form_support(receipt)
    assert list(receipt)[-1] == "dual_reader_form_support_corrective"
    marker = b',\n  "dual_reader_form_support_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + b"\n}\n"
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = f'\n    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    for path in corrective["added_source_paths"]:
        active_pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}",'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, b"", 1)
    assert json.loads(peeled) == prior
    return peeled


def _before_monday_readiness_hardening(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "dual_reader_form_support_corrective" in prior:
        prior, _ = _before_dual_reader_form_support(prior)
    corrective = prior.pop("monday_readiness_hardening_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def _before_monday_readiness_hardening_raw(raw):
    raw = _before_d2_admission_fixes_raw(raw)
    raw = _before_valuation_b_activation_raw(raw)
    if "dual_reader_form_support_corrective" in json.loads(raw):
        raw = _before_dual_reader_form_support_raw(raw)
    receipt = json.loads(raw)
    prior, corrective = _before_monday_readiness_hardening(receipt)
    assert list(receipt)[-1] == "monday_readiness_hardening_corrective"
    marker = b',\n  "monday_readiness_hardening_corrective": '
    assert raw.count(marker) == 1
    peeled = raw[:raw.index(marker)] + b"\n}\n"
    for path, digest in corrective["prior_source_sha256_lf"].items():
        active_pin = f'\n    "{path}": "{corrective["active_source_sha256_lf"][path]}"'.encode("ascii")
        prior_pin = f'\n    "{path}": "{digest}"'.encode("ascii")
        assert peeled.count(active_pin) == 1
        peeled = peeled.replace(active_pin, prior_pin, 1)
    assert json.loads(peeled) == prior
    return peeled


def _before_evf_source_registry(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "dual_reader_form_support_corrective" in prior:
        prior, _ = _before_dual_reader_form_support(prior)
    if "monday_readiness_hardening_corrective" in prior:
        prior, _ = _before_monday_readiness_hardening(prior)
    corrective = prior.pop("evf_source_registry_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def _before_valuation_b_materializer_kwarg(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "dual_reader_form_support_corrective" in prior:
        prior, _ = _before_dual_reader_form_support(prior)
    if "monday_readiness_hardening_corrective" in prior:
        prior, _ = _before_monday_readiness_hardening(prior)
    if "evf_source_registry_corrective" in prior:
        prior, _ = _before_evf_source_registry(prior)
    corrective = prior.pop("valuation_b_materializer_kwarg_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def _before_dual_reader_config_hah(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "dual_reader_form_support_corrective" in prior:
        prior, _ = _before_dual_reader_form_support(prior)
    if "monday_readiness_hardening_corrective" in prior:
        prior, _ = _before_monday_readiness_hardening(prior)
    if "evf_source_registry_corrective" in prior:
        prior, _ = _before_evf_source_registry(prior)
    if "valuation_b_materializer_kwarg_corrective" in prior:
        prior, _ = _before_valuation_b_materializer_kwarg(prior)
    corrective = prior.pop("dual_reader_config_hah_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def _before_handoff_gzip(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "dual_reader_form_support_corrective" in prior:
        prior, _ = _before_dual_reader_form_support(prior)
    if "monday_readiness_hardening_corrective" in prior:
        prior, _ = _before_monday_readiness_hardening(prior)
    if "evf_source_registry_corrective" in prior:
        prior, _ = _before_evf_source_registry(prior)
    if "valuation_b_materializer_kwarg_corrective" in prior:
        prior, _ = _before_valuation_b_materializer_kwarg(prior)
    if "dual_reader_config_hah_corrective" in prior:
        prior, _ = _before_dual_reader_config_hah(prior)
    corrective = prior.pop("handoff_oversize_gzip_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def test_handoff_gzip_capacity_corrective_exact_chain_and_history():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    live_raw = (root / relative).read_bytes()
    monday = json.loads(live_raw)["monday_readiness_hardening_corrective"]
    live_raw = _before_monday_readiness_hardening_raw(live_raw)
    live, _ = _before_dual_reader_config_hah(json.loads(live_raw))
    prior, corrective = _before_handoff_gzip(live)
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["prospective_snapshot_stream_corrective", "handoff_oversize_gzip_corrective"]
    assert corrective["predecessor_corrective"] == "prospective_snapshot_stream_corrective"
    assert corrective["scope"] == "AI_HANDOFF_OVERSIZE_GZIP_STORAGE_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["added_source_paths"] == []
    changed = corrective["changed_source_paths"]
    assert changed == ["stocklookup_core/research/ai_handoff_publication.py"]
    assert set(corrective["prior_source_sha256_lf"]) == set(corrective["active_source_sha256_lf"]) == set(changed)
    for path, digest in corrective["active_source_sha256_lf"].items():
        content = subprocess.check_output(["git", "show", f"{monday['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest() == digest == live["source_sha256"][path]
        assert corrective["prior_source_sha256_lf"][path] == prior["source_sha256"][path] != digest
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8").replace("\r\n", "\n")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end]
    for key in prior:
        if key != "source_sha256":
            assert member(live_raw, key) == member(baseline_raw, key)


def _before_prospective_stream(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "dual_reader_form_support_corrective" in prior:
        prior, _ = _before_dual_reader_form_support(prior)
    if "monday_readiness_hardening_corrective" in prior:
        prior, _ = _before_monday_readiness_hardening(prior)
    if "evf_source_registry_corrective" in prior:
        prior, _ = _before_evf_source_registry(prior)
    if "valuation_b_materializer_kwarg_corrective" in prior:
        prior, _ = _before_valuation_b_materializer_kwarg(prior)
    if "handoff_oversize_gzip_corrective" in prior:
        prior, _ = _before_handoff_gzip(prior)
    corrective = prior.pop("prospective_snapshot_stream_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def test_prospective_stream_capacity_corrective_exact_chain_and_history():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    live_raw = _before_monday_readiness_hardening_raw((root / relative).read_bytes())
    live, _ = _before_handoff_gzip(json.loads(live_raw))
    prior, corrective = _before_prospective_stream(live)
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["valuation_integration_b_corrective", "prospective_snapshot_stream_corrective"]
    assert corrective["predecessor_corrective"] == "valuation_integration_b_corrective"
    assert corrective["scope"] == "PROSPECTIVE_SNAPSHOT_FROZEN_RECORDS_STREAM_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["added_source_paths"] == []
    changed = corrective["changed_source_paths"]
    assert changed == ["stocklookup_core/evidence/record_artifact_loading.py"]
    assert set(corrective["prior_source_sha256_lf"]) == set(corrective["active_source_sha256_lf"]) == set(changed)
    for path, digest in corrective["active_source_sha256_lf"].items():
        assert hashlib.sha256(_bytes_before_immediate(root, path)).hexdigest() == digest == live["source_sha256"][path]
        assert corrective["prior_source_sha256_lf"][path] == prior["source_sha256"][path] != digest
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8").replace("\r\n", "\n")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end]
    for key in prior:
        if key != "source_sha256":
            assert member(live_raw, key) == member(baseline_raw, key)


def _before_valuation_b(receipt):
    prior = copy.deepcopy(receipt)
    if "d2_admission_fixes_corrective" in prior:
        prior, _ = _before_d2_admission_fixes(prior)
    if "valuation_b_activation_corrective" in prior:
        prior, _ = _before_valuation_b_activation(prior)
    if "dual_reader_form_support_corrective" in prior:
        prior, _ = _before_dual_reader_form_support(prior)
    if "monday_readiness_hardening_corrective" in prior:
        prior, _ = _before_monday_readiness_hardening(prior)
    if "evf_source_registry_corrective" in prior:
        prior, _ = _before_evf_source_registry(prior)
    if "valuation_b_materializer_kwarg_corrective" in prior:
        prior, _ = _before_valuation_b_materializer_kwarg(prior)
    if "prospective_snapshot_stream_corrective" in prior:
        prior, _ = _before_prospective_stream(prior)
    corrective = prior.pop("valuation_integration_b_corrective")
    prior["source_sha256"].update(corrective["prior_source_sha256_lf"])
    for relative in corrective["added_source_paths"]:
        del prior["source_sha256"][relative]
    return prior, corrective


def test_valuation_b_capacity_corrective_exact_chain_and_history():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    live_raw = (root / relative).read_bytes()
    form = json.loads(live_raw)["dual_reader_form_support_corrective"]
    enablement = json.loads(live_raw)["d2_admission_enablement_corrective"]
    activation = json.loads(live_raw)["valuation_b_activation_corrective"]
    governance = json.loads(live_raw)["governance_rebaseline_corrective"]
    pe = json.loads(live_raw)["pe_unblock_provider_ttm_corrective"]
    d3_rights = json.loads(live_raw)["d3_provider_rights_corrective"]
    vietstock = json.loads(live_raw)["vietstock_collection_stop_corrective"]
    fixes = json.loads(live_raw)["d2_admission_fixes_corrective"]
    live_raw = _before_monday_readiness_hardening_raw(live_raw)
    live, evf = _before_evf_source_registry(json.loads(live_raw))
    live, kwarg = _before_valuation_b_materializer_kwarg(live)
    live, hah = _before_dual_reader_config_hah(live)
    live, _ = _before_prospective_stream(live)
    prior, corrective = _before_valuation_b(live)
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["registry_migration_a_corrective", "valuation_integration_b_corrective"]
    assert corrective["predecessor_corrective"] == "registry_migration_a_corrective"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["added_source_paths"] == ["config/dual_reader_ttm_research_config.json"]
    changed = corrective["changed_source_paths"]
    assert set(changed) == {"ai_research_session_delivery.py", "canonical_daily_financial_v2_materialization.py",
        "stocklookup_core/evidence/dual_reader_transcription.py", "stocklookup_core/valuation/current_research_valuation_context.py",
        "tools/run_dual_reader_transcription_admission.py", "tools/verify_retention_reader_transition.py"}
    assert set(corrective["prior_source_sha256_lf"]) == set(changed)
    assert set(corrective["active_source_sha256_lf"]) == set(changed + corrective["added_source_paths"])
    for path, digest in corrective["active_source_sha256_lf"].items():
        # The first later corrective that changed this path holds B's active bytes at its own base.
        successor = next((c for c in (hah, kwarg, evf, form, enablement, activation, fixes, governance, d3_rights, pe, vietstock, _vowner_corrective(root)) if path in c["prior_source_sha256_lf"]), None)
        content = (subprocess.check_output(["git", "show", f"{successor['base_commit']}:{path}"], cwd=root)
            if successor else (root / path).read_bytes())
        assert hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest() == digest == live["source_sha256"][path]
        if path in changed:
            assert corrective["prior_source_sha256_lf"][path] == prior["source_sha256"][path] != digest
    # Every historical member retains its literal bytes, including A's selectors and corrective.
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8").replace("\r\n", "\n")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end]
    for key in prior:
        if key != "source_sha256":
            assert member(live_raw, key) == member(baseline_raw, key)


def test_dual_reader_config_hah_corrective_exact_chain_and_history():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    path = "config/dual_reader_ttm_research_config.json"
    live_raw = _before_monday_readiness_hardening_raw((root / relative).read_bytes())
    live, evf = _before_evf_source_registry(json.loads(live_raw))
    # Restore only EVF's active pin before the older literal-byte comparison.
    for source, digest in evf["prior_source_sha256_lf"].items():
        active = evf["active_source_sha256_lf"][source]
        pin = f'\n    "{source}": "{active}"'.encode("ascii")
        assert live_raw.count(pin) == 1
        live_raw = live_raw.replace(pin, f'\n    "{source}": "{digest}"'.encode("ascii"), 1)
    live, kwarg = _before_valuation_b_materializer_kwarg(live)
    prior, corrective = _before_dual_reader_config_hah(live)
    assert corrective["base_commit"] == "72d558ea771342e020a9afda5dd328da37fb2cb8"
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["handoff_oversize_gzip_corrective", "dual_reader_config_hah_corrective"]
    assert corrective["predecessor_corrective"] == "handoff_oversize_gzip_corrective"
    # HAH retains the config-only B receipt schema; gzip is its chronological predecessor.
    schema_reference = prior["valuation_integration_b_corrective"]
    assert list(corrective) == list(schema_reference)
    assert corrective["scope"] == "DUAL_READER_TTM_RESEARCH_CONFIG_HAH_R3_DEFAULT_OFF_PIN_UPDATE_ONLY"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["changed_source_paths"] == [path]
    assert corrective["added_source_paths"] == []
    assert corrective["prior_source_sha256_lf"] == {
        path: "73c25c56df3ea960bfcb433bbdc499fd5cc945726259ecf7e18cd09449e4798a"}
    assert corrective["active_source_sha256_lf"] == {
        path: "376dbced744eab0e8883386461d5eecfbb56e6565c789ab11f062beed879f02f"}
    assert corrective["source_transition"] is None  # Config-only pin change; no source-transition fixture.
    assert corrective["e4_v2_code_digest"] == schema_reference["e4_v2_code_digest"]
    for source, digest in corrective["active_source_sha256_lf"].items():
        activation = json.loads((root / relative).read_bytes())["valuation_b_activation_corrective"]
        content = subprocess.check_output(["git", "show", f"{activation['base_commit']}:{source}"], cwd=root)
        assert hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest() == digest == live["source_sha256"][source]
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{source}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == corrective["prior_source_sha256_lf"][source] == prior["source_sha256"][source] != digest
    config = json.loads(subprocess.check_output(
        ["git", "show", f"{activation['base_commit']}:{path}"], cwd=root))
    assert config["enabled"] is False
    assert config["approved_by"] == "OWNER_PENDING_ACTIVATION"
    # Every pre-existing member keeps its literal bytes; only the active pin changes.
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end].encode("utf-8")
    for key in prior:
        expected = member(baseline_raw, key)
        if key == "source_sha256":
            old = corrective["prior_source_sha256_lf"][path].encode("ascii")
            new = corrective["active_source_sha256_lf"][path].encode("ascii")
            assert expected.count(old) == 1
            expected = expected.replace(old, new)
        observed = member(live_raw, key)
        if key == "source_sha256":
            for source, digest in kwarg["active_source_sha256_lf"].items():
                observed = observed.replace(digest.encode("ascii"), kwarg["prior_source_sha256_lf"][source].encode("ascii"))
        assert observed == expected


def test_valuation_b_materializer_kwarg_corrective_exact_chain_and_history():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    path = "canonical_daily_financial_v2_materialization.py"
    live_raw = _before_monday_readiness_hardening_raw((root / relative).read_bytes())
    live, evf = _before_evf_source_registry(json.loads(live_raw))
    # Restore only EVF's active pin before the older literal-byte comparison.
    for source, digest in evf["prior_source_sha256_lf"].items():
        active = evf["active_source_sha256_lf"][source]
        pin = f'\n    "{source}": "{active}"'.encode("ascii")
        assert live_raw.count(pin) == 1
        live_raw = live_raw.replace(pin, f'\n    "{source}": "{digest}"'.encode("ascii"), 1)
    prior, corrective = _before_valuation_b_materializer_kwarg(live)
    assert corrective["base_commit"] == "09e021b1052b2ab5c1b4708777595883686873d0"
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["dual_reader_config_hah_corrective", "valuation_b_materializer_kwarg_corrective"]
    assert corrective["predecessor_corrective"] == "dual_reader_config_hah_corrective"
    schema_reference = prior["dual_reader_config_hah_corrective"]
    assert list(corrective) == list(schema_reference)
    assert corrective["scope"] == "VALUATION_B_MATERIALIZER_KWARG_DEFAULT_OFF_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["changed_source_paths"] == [path]
    assert corrective["added_source_paths"] == []
    assert corrective["prior_source_sha256_lf"] == {
        path: "6561c18b6ed9c5aee97765585a5f6d700aedc207992decfc906bd9df2adda7c8"}
    assert corrective["active_source_sha256_lf"] == {
        path: "c458021284f7e106cfab56e685d4120537e26f9239eaea2b4109399bc2567835"}
    assert corrective["source_transition"] is None
    assert corrective["e4_v2_code_digest"] == schema_reference["e4_v2_code_digest"]
    for source, digest in corrective["active_source_sha256_lf"].items():
        d3 = json.loads((root / relative).read_bytes())["d3_provider_rights_corrective"]
        content = (subprocess.check_output(["git", "show", f"{d3['base_commit']}:{source}"], cwd=root)
                   if source in d3["prior_source_sha256_lf"] else (root / source).read_bytes())
        assert hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest() == digest == live["source_sha256"][source]
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{source}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == corrective["prior_source_sha256_lf"][source] == prior["source_sha256"][source] != digest
    activation = json.loads((root / relative).read_bytes())["valuation_b_activation_corrective"]
    config = json.loads(subprocess.check_output(
        ["git", "show", f"{activation['base_commit']}:config/dual_reader_ttm_research_config.json"], cwd=root))
    assert config["enabled"] is False
    assert config["approved_by"] == "OWNER_PENDING_ACTIVATION"
    # Literal historical bytes survive; the only change within old members is the active pin.
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end].encode("utf-8")
    for key in prior:
        expected = member(baseline_raw, key)
        if key == "source_sha256":
            old = corrective["prior_source_sha256_lf"][path].encode("ascii")
            new = corrective["active_source_sha256_lf"][path].encode("ascii")
            assert expected.count(old) == 1
            expected = expected.replace(old, new)
        assert member(live_raw, key) == expected


def test_evf_source_registry_corrective_exact_chain_and_history():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    path = "config/official_source_registry.json"
    verifier = "tools/verify_retention_reader_transition.py"
    live_raw = _before_monday_readiness_hardening_raw((root / relative).read_bytes())
    live = json.loads(live_raw)
    prior, corrective = _before_evf_source_registry(live)
    assert corrective["base_commit"] == "a7e399fa459a3b118809193ae7dcf1971ca2ef00"
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["valuation_b_materializer_kwarg_corrective", "evf_source_registry_corrective"]
    assert corrective["predecessor_corrective"] == "valuation_b_materializer_kwarg_corrective"
    predecessor = prior[corrective["predecessor_corrective"]]
    assert list(corrective) == list(predecessor)
    assert corrective["scope"] == "EVF_SOURCE_REGISTRY_STATEMENT_BYTE_ACQUISITION_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["changed_source_paths"] == [path, verifier]
    assert corrective["added_source_paths"] == []
    assert corrective["prior_source_sha256_lf"] == {
        path: "1c792bd9517a54551225ac20f9e568e21e26faf15a808cf43485d234e8091881",
        verifier: "ce847490c2980be08b0fc6c491c120a05c95adee73538b6786c9714eeb658afa"}
    assert corrective["active_source_sha256_lf"] == {
        path: "2d4852b70ca341ee1ca52ec1867504e9cf5a8c44c8c405e4b1d34d7bf7de02d0",
        verifier: "4feb76e618bdc288c467bb5a8e5d20e78ce2cacd1c80c76559a756f12e3358d0"}
    assert corrective["source_transition"] == "tests/fixtures/official_source_registry_evf_reviewed_amendment_v1.json"
    assert corrective["e4_v2_code_digest"] == predecessor["e4_v2_code_digest"]
    full = json.loads((root / relative).read_bytes())
    later = [full[key] for key in ("monday_readiness_hardening_corrective", "dual_reader_form_support_corrective",
                                   "d2_admission_enablement_corrective", "valuation_b_activation_corrective",
                                   "d2_admission_fixes_corrective", "governance_rebaseline_corrective", "d3_provider_rights_corrective", "pe_unblock_provider_ttm_corrective", "vietstock_collection_stop_corrective", "vowner_d3_wiring_corrective", "external_research_store_corrective", "valuation_b_pdf_runtime_corrective", "daily_resource_recovery_corrective", "daily_immediate_resource_corrective", "l2_current_share_basis_corrective") if key in full]
    for source, digest in corrective["active_source_sha256_lf"].items():
        # EVF's active bytes sit at the base of the first later corrective that changed the source.
        successor = next((c for c in later if source in c["prior_source_sha256_lf"]), None)
        active = (subprocess.check_output(["git", "show", f"{successor['base_commit']}:{source}"], cwd=root)
                  if successor else (root / source).read_bytes())
        assert hashlib.sha256(active.replace(b"\r\n", b"\n")).hexdigest() == digest == live["source_sha256"][source]
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{source}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == corrective["prior_source_sha256_lf"][source] == prior["source_sha256"][source] != digest
    baseline_registry = json.loads(subprocess.check_output(
        ["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root))
    # EVF kept the flags; the later L2 standard successor alone flipped the VSDC flag (peeled here).
    from _capacity_receipt_chain import peel_standard_source
    live_registry = peel_standard_source(root, path, pinned_bytes(root / path))
    assert json.loads(live_registry)["feature_flags"] == baseline_registry["feature_flags"]
    # Every historical member keeps its literal bytes; only the two active pins change.
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end].encode("utf-8")
    for key in prior:
        expected = member(baseline_raw, key)
        if key == "source_sha256":
            for source in corrective["changed_source_paths"]:
                old = corrective["prior_source_sha256_lf"][source].encode("ascii")
                new = corrective["active_source_sha256_lf"][source].encode("ascii")
                assert expected.count(old) == 1
                expected = expected.replace(old, new)
        assert member(live_raw, key) == expected
    # Removing the append and restoring both active pins reproduces the exact receipt bytes.
    marker = b',\n  "evf_source_registry_corrective": '
    assert live_raw.count(marker) == 1
    peeled_raw = live_raw[:live_raw.index(marker)] + b"\n}\n"
    for source in corrective["changed_source_paths"]:
        active_pin = f'\n    "{source}": "{corrective["active_source_sha256_lf"][source]}"'.encode("ascii")
        prior_pin = f'\n    "{source}": "{corrective["prior_source_sha256_lf"][source]}"'.encode("ascii")
        assert peeled_raw.count(active_pin) == 1
        peeled_raw = peeled_raw.replace(active_pin, prior_pin, 1)
    assert peeled_raw == baseline_raw


def test_monday_readiness_hardening_corrective_exact_chain_and_history():
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    live_raw = _before_dual_reader_form_support_raw((root / relative).read_bytes())
    live = json.loads(live_raw)
    prior, corrective = _before_monday_readiness_hardening(live)
    assert corrective["base_commit"] == "4ff1665d9aec1892c1cf6d6ab46c3d9b3c57984f"
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["evf_source_registry_corrective", "monday_readiness_hardening_corrective"]
    assert corrective["predecessor_corrective"] == "evf_source_registry_corrective"
    predecessor = prior[corrective["predecessor_corrective"]]
    assert list(corrective) == list(predecessor)
    assert corrective["scope"] == "MONDAY_READINESS_HARDENING_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    changed = [
        "stocklookup_core/research/ai_handoff_publication.py",
        "stocklookup_core/financial/financial_analysis_engine_v2.py",
        "stocklookup_core/decision/market_close_intelligence.py",
        "config/daily_path_launchers.json",
    ]
    assert corrective["changed_source_paths"] == changed
    assert corrective["added_source_paths"] == []
    assert corrective["prior_source_sha256_lf"] == {
        changed[0]: "9eab870d83e451566234ebf85c197a2d8664a6e0152d6d56c7468cfb46b37915",
        changed[1]: "5a61580ad20f8a3d15a63a5a68dc6584f35f53d6278dbc2da18272128fca7eaa",
        changed[2]: "0fb11bccec4ff8bd39083a0d71641055d0e37a09db669e5aad9acf268cdd581d",
        changed[3]: "ef816298665945957cb57246f6f3939e741e11bd99cc92e6bf1f2c115c9ac562",
    }
    assert corrective["active_source_sha256_lf"] == {
        changed[0]: "f700b1294a56b9d674ced2e87f2c931c8216c71fcaa298e86b94fa7dab8b935a",
        changed[1]: "564534e83f99601560ce52ab4eb6710a32df1d592df44f883a02b2c6f56c2ee4",
        changed[2]: "ba878edd54fce884c3dfe0d2581761077dc659f348be272844117f29fa1f6070",
        changed[3]: "e4e62e468aa98bcb5e3d0e44446aaf5e3cb9466772c5cf3c1f9e0f030993dae6",
    }
    assert corrective["source_transition"] is None
    identity = _e4_identity_before_d3(root)
    assert corrective["e4_v2_code_digest"] == predecessor["e4_v2_code_digest"] == identity["code_digest"]
    assert not set(changed).intersection(source["path"] for source in identity["sources"].values())
    assert corrective["compatibility"] == (
        "COMPATIBILITY pin update only. No new capacity measurement was performed. "
        "Prior measured values, IID bounds, physical/commit limits and runtime safeguards are unchanged. "
        "Handoff previous-bundle release (no byte change to handoff output), default-OFF B TTM scope/securities guards, "
        "additive non-authoritative universe_turnover_proxy, and the reviewed launcher digest for the focused CI selection only. "
        "No Daily launch or release authority is granted.")
    for source, digest in corrective["active_source_sha256_lf"].items():
        assert hashlib.sha256(_source_bytes_before_vietstock(root, source).replace(b"\r\n", b"\n")).hexdigest() == digest == live["source_sha256"][source]
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{source}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == corrective["prior_source_sha256_lf"][source] == prior["source_sha256"][source] != digest
    # Only the four active pins change within any pre-existing member.
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end].encode("utf-8")
    for key in prior:
        expected = member(baseline_raw, key)
        if key == "source_sha256":
            for source in changed:
                old = corrective["prior_source_sha256_lf"][source].encode("ascii")
                new = corrective["active_source_sha256_lf"][source].encode("ascii")
                assert expected.count(old) == 1
                expected = expected.replace(old, new, 1)
        assert member(live_raw, key) == expected
    # Removing the append and restoring only the active pins reproduces every byte.
    assert _before_monday_readiness_hardening_raw(live_raw) == baseline_raw
    assert preflight.capacity_qualification(root)["source_matches"] is True


def test_dual_reader_form_support_corrective_exact_chain_and_history():
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    live_raw = _before_d2_admission_enablement_raw((root / relative).read_bytes())
    live = json.loads(live_raw)
    prior, corrective = _before_dual_reader_form_support(live)
    assert corrective["base_commit"] == "f164766a1ce107607d22cbf8f56969ae3938984c"
    baseline_raw = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(baseline_raw)
    assert list(live)[-2:] == ["monday_readiness_hardening_corrective", "dual_reader_form_support_corrective"]
    assert corrective["predecessor_corrective"] == "monday_readiness_hardening_corrective"
    predecessor = prior[corrective["predecessor_corrective"]]
    assert list(corrective) == list(predecessor)
    assert corrective["scope"] == "DUAL_READER_FORM_SUPPORT_RESEARCH_TIER_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["new_capacity_measurement"] is False and corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    changed = ["official_financial_filing_evidence.py", "stocklookup_core/evidence/dual_reader_transcription.py"]
    added = ["stocklookup_core/evidence/dual_reader_form_contract.py", "tools/replay_dual_reader_form_support.py"]
    assert corrective["changed_source_paths"] == changed
    assert corrective["added_source_paths"] == added
    assert corrective["prior_source_sha256_lf"] == {
        changed[0]: "88bc2c0ebbffcb21488dd871742eb7ec160badc6f420a8fc2aa63befea2842a3",
        changed[1]: "226b4b89001fc473e6dd4283a189a34fd7e2d109b17d29b00f50995dd8dd856d",
    }
    assert corrective["active_source_sha256_lf"] == {
        changed[0]: "a3cb8b80f707334c97ecafb5570d57ea79a0b2d0a60689492cbb2a80084bcfe8",
        changed[1]: "69d3ebef667f680f9991b68fbcf297099ee879a391d1dcafcae1d358d64216b9",
        added[0]: "e078c86958358de6ca02f2f335b1b9fe33343e9f773d8fcb1b712c5343a1d545",
        added[1]: "8fe9137965732cd7c5e67aa7ec01c44efb6ea1d24db41a2f1935cefd80bcbb88",
    }
    assert corrective["source_transition"] is None
    identity = _e4_identity_before_d3(root)
    assert corrective["e4_v2_code_digest"] == predecessor["e4_v2_code_digest"] == identity["code_digest"]
    assert not set(changed + added).intersection(source["path"] for source in identity["sources"].values())
    assert corrective["compatibility"] == (
        "COMPATIBILITY pin update only. No new capacity measurement was performed. "
        "Prior measured values, IID bounds, physical/commit limits and runtime safeguards are unchanged. "
        "Research-tier Decision 2 SSI/EVF form support and read-only replay helper only; "
        "default corporate behaviour is unchanged. No Daily launch or release authority is granted.")
    full = json.loads((root / relative).read_bytes())
    later = [full[key] for key in ("d2_admission_enablement_corrective", "valuation_b_activation_corrective",
                                   "d2_admission_fixes_corrective", "governance_rebaseline_corrective", "d3_provider_rights_corrective", "pe_unblock_provider_ttm_corrective", "vietstock_collection_stop_corrective", "vowner_d3_wiring_corrective", "external_research_store_corrective", "valuation_b_pdf_runtime_corrective", "daily_resource_recovery_corrective", "daily_immediate_resource_corrective")]
    for source, digest in corrective["active_source_sha256_lf"].items():
        successor = next((c for c in later if source in c["prior_source_sha256_lf"]), None)
        content = (subprocess.check_output(["git", "show", f"{successor['base_commit']}:{source}"], cwd=root)
                   if successor else (root / source).read_bytes())
        assert hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest() == digest == live["source_sha256"][source]
        if source in changed:
            old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{source}"], cwd=root)
            assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == corrective["prior_source_sha256_lf"][source] == prior["source_sha256"][source] != digest
    assert not set(added).intersection(prior["source_sha256"])
    actual_paths = _paths_before_research(root) - {path for c in later for path in c["added_source_paths"]}
    assert set(actual_paths) - set(prior["source_sha256"]) == set(added)
    assert not set(prior["source_sha256"]) - set(actual_paths)
    # Protect every old member's literal bytes, including all measured values and history.
    decoder = json.JSONDecoder()
    def member(data, key):
        text = data.decode("utf-8")
        start = text.index('\n  "' + key + '": ') + len('\n  "' + key + '": ')
        _, end = decoder.raw_decode(text, start)
        return text[start:end].encode("utf-8")
    for key in prior:
        if key != "source_sha256":
            assert member(live_raw, key) == member(baseline_raw, key)
    # Removing both additions and restoring only the active pins reproduces every byte.
    assert _before_dual_reader_form_support_raw(live_raw) == baseline_raw
    assert preflight.capacity_qualification(root)["source_matches"] is True


def safe_observation():
    return {"available_commit_bytes": 12 * GIB, "available_physical_bytes": 7 * GIB,
            "commit_limit_bytes": 32 * GIB, "committed_bytes": 20 * GIB, "c_free_bytes": 26 * GIB,
            "pagefiles": [{"AllocatedBaseSize": 16000, "CurrentUsage": 1000, "PeakUsage": 2000}],
            "writer_observation": "OBSERVED", "active_writers": [], "largest_processes": [],
            "repository": {"head_sha": "abc", "main_sha": "abc", "writer_state_observed": True,
                           "worktrees": [{"index_lock_present": False, "tracked_dirty": False}]},
            "retained": {"iid": {"file_bytes": int(1.3 * GIB), "session": "2026-10-02"},
                         "t0": {"file_bytes": None}}}


def test_green_ready_and_deterministic_without_t0():
    observation = safe_observation()
    result = preflight.evaluate(observation)
    assert result == preflight.evaluate(copy.deepcopy(observation))
    assert result["classification"] == "READY"
    assert "HOST_PREFLIGHT_READY" in result["reasons"]
    assert result["peak_model"]["peak_basis"] == "MODELED_FROM_RETAINED_CURRENT_MAIN"
    assert result["peak_model"]["monday_measured_peak_bytes"] is None


@pytest.mark.parametrize("enabled, parser_available, warned", [(True, False, True), (True, True, False), (False, False, False)])
def test_valuation_b_parser_readiness_is_nonfatal(tmp_path, monkeypatch, capsys, enabled, parser_available, warned):
    from stocklookup_core.evidence.dual_reader_transcription import DUAL_READER_TTM_CONFIG_REL

    config = json.loads((preflight.ROOT / DUAL_READER_TTM_CONFIG_REL).read_bytes())
    path = tmp_path / DUAL_READER_TTM_CONFIG_REL
    path.parent.mkdir()
    raw = json.dumps({**config, "enabled": enabled}).encode("utf-8")
    path.write_bytes(raw)
    pin = path.parent / "owner_daily_capacity_qualification.json"
    pin.write_text(json.dumps({"source_sha256": {DUAL_READER_TTM_CONFIG_REL: hashlib.sha256(raw).hexdigest()}}),
                   encoding="utf-8")
    if not parser_available:
        monkeypatch.setitem(sys.modules, "pypdf", None)
    monkeypatch.delenv("STOCK_LOOKUP_WORKSPACE_PROFILE", raising=False)
    monkeypatch.delenv("STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT", raising=False)
    monkeypatch.setattr(preflight, "windows_inventory", lambda: {})
    monkeypatch.setattr(preflight, "windows_memory", lambda: {})
    monkeypatch.setattr(preflight, "repository_observation", lambda root: {})
    observe = preflight.observe
    monkeypatch.setattr(preflight, "observe", lambda *args: observe(*args) | safe_observation())

    result = owner._require_host_ready(tmp_path)
    expected = ["VALUATION_B_PDF_PARSER_UNAVAILABLE"] if warned else []
    assert result["classification"] == "READY"
    assert result["observations"]["non_blocking_reasons"] == expected
    log = json.loads(capsys.readouterr().out.removeprefix("OWNER_DAILY_HOST_PREFLIGHT="))
    assert ("VALUATION_B_PDF_PARSER_UNAVAILABLE" in log["reasons"]) is warned


@pytest.mark.parametrize("field,value,classification,reason", [
    ("available_commit_bytes", 10 * GIB, "AMBER", "COMMIT_HEADROOM_LOW"),
    ("available_physical_bytes", 4 * GIB, "AMBER", "PHYSICAL_HEADROOM_LOW"),
    ("available_physical_bytes", 3 * GIB, "AMBER", "PHYSICAL_HEADROOM_LOW"),
    ("c_free_bytes", 20 * GIB, "AMBER", "DISK_HEADROOM_LOW"),
    ("available_commit_bytes", 8 * GIB, "BLOCKED", "COMMIT_HEADROOM_BLOCKED"),
    ("available_physical_bytes", 2 * GIB, "BLOCKED", "PHYSICAL_HEADROOM_BLOCKED"),
    ("c_free_bytes", 16 * GIB, "BLOCKED", "DISK_HEADROOM_BLOCKED"),
    ("available_commit_bytes", None, "BLOCKED", "COMMIT_HEADROOM_BLOCKED"),
    ("available_physical_bytes", None, "BLOCKED", "PHYSICAL_HEADROOM_BLOCKED"),
    ("c_free_bytes", None, "BLOCKED", "DISK_HEADROOM_BLOCKED"),
])
def test_resource_bands(field, value, classification, reason):
    observation = safe_observation()
    observation[field] = value
    result = preflight.evaluate(observation)
    assert result["classification"] == classification
    assert reason in result["reasons"]


@pytest.mark.parametrize("field,green,floor", [
    ("available_commit_bytes", 12.0, 9.2), ("available_physical_bytes", 6, 2.5), ("c_free_bytes", 25, 17)])
def test_exact_band_boundaries(field, green, floor):
    observation = safe_observation()
    observation[field] = int(green * GIB)
    assert preflight.evaluate(observation)["classification"] == "READY"
    observation[field] = int(green * GIB) - 1
    assert preflight.evaluate(observation)["classification"] == "AMBER"
    observation[field] = int(floor * GIB)
    assert preflight.evaluate(observation)["classification"] == "AMBER"
    observation[field] = int(floor * GIB) - 1
    assert preflight.evaluate(observation)["classification"] == "BLOCKED"


@pytest.mark.parametrize("unknown", ["pagefiles", "model", "main"])
def test_optional_unknowns_require_operator_action(unknown):
    observation = safe_observation()
    reason = {"pagefiles": "PAGEFILE_STATE_UNKNOWN", "model": "SCALE_MODEL_UNAVAILABLE",
              "main": "CURRENT_MAIN_PROVENANCE_UNQUALIFIED"}[unknown]
    if unknown == "model":
        observation["retained"]["iid"]["file_bytes"] = None
    elif unknown == "main":
        observation["repository"]["main_sha"] = None
    else:
        observation[unknown] = None
    result = preflight.evaluate(observation)
    assert result["classification"] == "AMBER"
    assert result["operator_action_required"] is True
    assert reason in result["reasons"]


@pytest.mark.parametrize("cause", ["process", "index_lock", "unknown_process", "unknown_git"])
def test_concurrent_or_unobservable_writer_blocks(cause):
    observation = safe_observation()
    if cause == "process":
        observation["active_writers"] = [{"pid": 32}]
    elif cause == "index_lock":
        observation["repository"]["worktrees"][0]["index_lock_present"] = True
    elif cause == "unknown_process":
        observation["writer_observation"] = "UNKNOWN"
    else:
        observation["repository"]["writer_state_observed"] = False
    assert preflight.evaluate(observation)["classification"] == "BLOCKED"


def test_larger_iid_scales_memory_bands_without_weakening_baseline():
    observation = safe_observation()
    observation["retained"]["iid"]["file_bytes"] = 2 * GIB
    result = preflight.evaluate(observation)
    assert result["peak_model"]["modeled_peak_bytes"] == int(5.05 * 2 * GIB)
    assert result["dimensions"]["commit"]["green_min_bytes"] > 12.0 * GIB
    assert result["classification"] == "BLOCKED"
    observation["retained"]["iid"]["file_bytes"] = 100
    assert preflight.evaluate(observation)["dimensions"]["commit"]["green_min_bytes"] == int(12.0 * GIB)


def test_final_benchmark_provenance_and_other_bands_unchanged():
    result = preflight.evaluate(safe_observation())
    assert result["dimensions"]["physical"]["green_min_bytes"] == 6 * GIB
    assert result["dimensions"]["physical"]["blocked_below_bytes"] == int(2.5 * GIB)
    assert result["dimensions"]["disk"]["green_min_bytes"] == 25 * GIB
    assert result["dimensions"]["disk"]["blocked_below_bytes"] == 17 * GIB
    model = result["peak_model"]
    assert model["revised_daily_child_working_band_bytes"] == [int(6.5 * GIB), 8 * GIB]
    assert model["working_band_high_end_is_floor_not_ceiling"] is True
    assert model["provenance"] == "OWNER_FINAL_REAL_SCALE_RETAINED_BENCHMARK_2026_10_04"
    assert model["monday_measured_peak_bytes"] is None


def test_process_inventory_excludes_own_wrapper_and_never_prints_arguments(tmp_path):
    def process(pid, parent, name, command, memory=100):
        return dict(ProcessId=pid, ParentProcessId=parent, Name=name, CommandLine=command, WorkingSetSize=memory)
    rows = [process(1, 0, "powershell.exe", "run_owner_daily.ps1"),
            process(2, 1, "python.exe", "run_owner_daily.py"),
            process(3, 0, "python.exe", "daily_analysis_pipeline.py --secret DONT_EMIT"),
            process(4, 0, "python.exe", "unrelated.py"),
            process(5, 0, "python.exe", 'tools/check_owner_daily_host_preflight.py'),
            process(6, 0, "python.exe", 'C:/Projects/stock-core-private/tools/writer.py --token DONT_EMIT')]
    result = preflight.process_summary(rows, tmp_path, own_pid=2)
    assert [p["pid"] for p in result["active_writers"]] == [3, 6]
    assert "DONT_EMIT" not in json.dumps(result)
    assert "CommandLine" not in json.dumps(result)


def test_unobservable_runtime_process_is_not_claimed_writer_free(tmp_path):
    result = preflight.process_summary([dict(ProcessId=9, ParentProcessId=0, Name="python.exe",
                                            CommandLine=None, WorkingSetSize=50)], tmp_path, own_pid=2)
    assert result["writer_observation"] == "UNKNOWN"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows local CIM probe")
def test_windows_inventory_real_probe_is_read_only_and_usable():
    result = preflight.windows_inventory()
    assert isinstance(result["processes"], list) and result["processes"]
    assert isinstance(result["pagefiles"], list)


def test_retained_inventory_stats_only_and_chooses_latest_largest(tmp_path, monkeypatch):
    paths = [
        "operations-review/canonical-post-close-v1/2026-10-02/enrichment/integrated_investment_decision_product.json",
        "operations-review/integrated-investment-decision-product-v1-20261002/integrated_investment_decision_product_artifact.json",
        "operations-review/integrated-investment-decision-product-v1-20260903/integrated_investment_decision_product_artifact.json",
        "operations-review/prospective-decision-retention-v1/2026-09-08/hash/prospective_decision_snapshot.json"]
    for p, length in zip(paths, [10, 20, 40, 30]):
        path = tmp_path / p
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'x' * length)
    monkeypatch.setattr(Path, "read_bytes", lambda *a: pytest.fail("must not read artifact"))
    monkeypatch.setattr(Path, "read_text", lambda *a, **k: pytest.fail("must not load artifact"))
    result = preflight.retained_sizes(tmp_path)
    assert result["iid"]["session"] == "2026-10-02"
    assert result["iid"]["file_bytes"] == 20
    assert result["t0"]["file_bytes"] == 30


def test_git_provenance_is_local_read_only(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "commit", "--allow-empty", "-qm", "fixture"], check=True)
    result = preflight.repository_observation(tmp_path)
    assert result["main_sha"] == result["head_sha"]
    assert result["ref_basis"] == "LOCAL_REFS_NO_FETCH"
    assert result["writer_state_observed"]


def test_tool_no_network_no_repository_or_evidence_writes(tmp_path, monkeypatch, capsys):
    artifact = tmp_path / "evidence.json"
    artifact.write_bytes(b'protected')
    before = {str(p): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
              for p in tmp_path.rglob('*') if p.is_file()}
    monkeypatch.setattr(preflight, "observe", lambda *a: safe_observation())
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("network forbidden"))
    monkeypatch.setattr(Path, "write_text", lambda *a, **k: pytest.fail("write forbidden"))
    monkeypatch.setattr(Path, "write_bytes", lambda *a, **k: pytest.fail("write forbidden"))
    assert preflight.main(["--root", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["contract_version"] == preflight.CONTRACT_VERSION
    assert before == {str(p): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                      for p in tmp_path.rglob('*') if p.is_file()}


@pytest.fixture
def launcher_registry_inputs(tmp_path, monkeypatch):
    # Give only these legacy launcher cases real, valid inputs so their host/child
    # failure assertions still reach the original boundary through the strict gate.
    from stocklookup_core.evidence import official_ocr_layout_proof as registry
    receipt = json.loads((preflight.ROOT / registry.CAPACITY_RECEIPT).read_bytes())
    for selector in receipt["financial_registry_inputs"].values():
        target = tmp_path / selector["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((preflight.ROOT / selector["path"]).read_bytes())
    (tmp_path / registry.CAPACITY_RECEIPT).write_bytes(json.dumps(receipt).encode("utf-8"))
    # Each fixture checkout is a distinct process binding, restored after the case.
    monkeypatch.setattr(registry, "_BOUND_REGISTRIES", None)


@pytest.mark.parametrize("classification", ["BLOCKED", "AMBER"])
@pytest.mark.registry_gate_real
def test_launcher_stops_before_child_for_nonready(tmp_path, monkeypatch, classification, launcher_registry_inputs):
    monkeypatch.setattr(preflight, "check", lambda *a: {"classification": classification, "operator_guidance": preflight.GUIDANCE})
    monkeypatch.setattr(owner.subprocess, "Popen", lambda *a, **k: pytest.fail("must not launch"))
    with pytest.raises(owner.OwnerDailyError, match="OWNER_DAILY_HOST_PREFLIGHT_" + classification):
        owner._run_daily(tmp_path, tmp_path)


@pytest.mark.registry_gate_real
def test_ready_preserves_canonical_child_gate_failure(tmp_path, monkeypatch, launcher_registry_inputs):
    monkeypatch.setattr(preflight, "check", lambda *a: {"classification": "READY"})
    class Process:
        pid = 12345
        def wait(self):
            return 7  # Existing canonical gate still refuses.
    def launch(argv, **kwargs):
        assert argv[2:] == ["daily_analysis_pipeline.py", "--runtime-root", str(tmp_path), "--canonical-post-close"]
        return Process()
    monkeypatch.setattr(owner.subprocess, "Popen", launch)
    with pytest.raises(owner.OwnerDailyError, match="CANONICAL_DAILY_EXIT_7"):
        owner._run_daily(tmp_path, tmp_path)


def test_nonwindows_standalone_fails_closed_without_network_or_bytecode(tmp_path):
    if sys.platform == "win32":
        pytest.skip("POSIX unsupported-host check")
    result = subprocess.run([sys.executable, str(Path(preflight.__file__)), "--root", str(tmp_path)],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 3
    assert json.loads(result.stdout)["classification"] == "BLOCKED"
    assert list(tmp_path.iterdir()) == []


def qualified_observation():
    observation = safe_observation()
    observation.update(available_physical_bytes=10193186816, available_commit_bytes=24732172288,
                       capacity_qualification={"source_matches": True, "profile": "PR195_CURRENT_SCALE_BOUNDED_V1"})
    observation["retained"]["iid"]["file_bytes"] = 2382095742
    return observation


def test_observed_oct27_condition_admits_only_with_compensating_guard():
    observation = qualified_observation()
    result = preflight.evaluate(observation)
    assert result["classification"] == "READY"
    assert result["runtime_capacity_guard_required"] is True
    physical = result["dimensions"]["physical"]
    assert physical["green_min_bytes"] == preflight.QUALIFIED_PHYSICAL_BYTES
    assert physical["legacy_green_min_bytes"] == 10311071568
    assert result["dimensions"]["commit"]["green_min_bytes"] == preflight.QUALIFIED_COMMIT_BYTES
    assert result["dimensions"]["commit"]["blocked_below_bytes"] < preflight.QUALIFIED_COMMIT_BYTES
    assert result["peak_model"]["monday_measured_peak_bytes"] is None
    observation["available_physical_bytes"] = physical["green_min_bytes"] - 1
    assert preflight.evaluate(observation)["classification"] == "AMBER"
    observation["available_physical_bytes"] += 1
    assert preflight.evaluate(observation)["classification"] == "READY"


def test_physical_green_is_measured_peak_not_job_ceiling():
    # Measured qualified-stage private peak + Owner allowance + the reserve the runtime guard enforces.
    assert preflight.QUALIFIED_PHYSICAL_BYTES == 7464976384 + GIB // 4 + GIB == 8807153664
    assert preflight.QUALIFIED_PHYSICAL_BYTES < preflight.SUPERSEDED_CEILING_PHYSICAL_BYTES
    assert preflight.MEASURED_MAX_RSS_BYTES <= preflight.MEASURED_MAX_PRIVATE_BYTES < 7 * GIB
    guard = (preflight.ROOT / "stocklookup_core/acquisition/feedback_resource_guard.py").read_text(encoding="utf-8")
    assert '("available_physical_bytes", GIB)' in guard  # runtime floor == PHYSICAL_RESERVE_BYTES
    assert "ORDINARY_PROCESS_CEILING_BYTES = 7 * GIB" in guard and "ORDINARY_TREE_CEILING_BYTES = 8 * GIB" in guard
    admission = preflight.evaluate(qualified_observation())["capacity_admission"]
    assert admission["physical_green_basis"] == "MEASURED_MAX_PRIVATE_PLUS_OWNER_ALLOWANCE_PLUS_RUNTIME_ENFORCED_RESERVE"
    assert admission["runtime_physical_floor_bytes"] == preflight.PHYSICAL_RESERVE_BYTES


def test_observed_nov02_clean_desktop_admits_and_busy_desktop_does_not():
    observation = qualified_observation()
    observation["retained"]["iid"]["file_bytes"] = 2392834443
    observation["available_physical_bytes"] = 9700884480  # 2026-11-02 19:46, 9.035 GiB
    result = preflight.evaluate(observation)
    assert result["classification"] == "READY"
    assert result["runtime_capacity_guard_required"] is True
    observation["available_physical_bytes"] = 8383889408  # 7.808 GiB with an agent desktop app open
    assert preflight.evaluate(observation)["classification"] == "AMBER"


@pytest.mark.parametrize("cause", ["source", "larger", "commit", "writer", "provenance", "disk", "pagefile"])
def test_bounded_admission_never_bypasses_other_guards(cause):
    observation = qualified_observation()
    if cause == "source":
        observation["capacity_qualification"]["source_matches"] = False
    elif cause == "larger":
        observation["retained"]["iid"]["file_bytes"] = preflight.QUALIFIED_IID_BYTES + 1
    elif cause == "commit":
        observation["available_commit_bytes"] = preflight.evaluate(observation)["dimensions"]["commit"]["green_min_bytes"] - 1
    elif cause == "writer":
        observation["active_writers"] = [{"pid": 17}]
    elif cause == "provenance":
        observation["repository"]["head_sha"] = "candidate"
    elif cause == "disk":
        observation["c_free_bytes"] = 24 * GIB
    else:
        observation["pagefiles"] = None
    result = preflight.evaluate(observation)
    assert result["classification"] != "READY"
    if cause in {"source", "larger"}:
        assert not result["runtime_capacity_guard_required"]
        assert result["dimensions"]["physical"]["capacity_basis"] == "LEGACY_IID_MODEL"


def test_source_receipt_matches_candidate_and_refuses_tampering(tmp_path, monkeypatch):
    receipt = json.loads((preflight.ROOT / "config/owner_daily_capacity_qualification.json").read_text(encoding="utf-8"))
    assert receipt["iid_max_bytes"] == preflight.QUALIFIED_IID_BYTES
    assert preflight.capacity_qualification(preflight.ROOT)["source_matches"]
    (tmp_path / "config").mkdir()
    source = tmp_path / "runtime.py"
    source.write_bytes(b"original\r\n")
    receipt = {"source_sha256": {"runtime.py": hashlib.sha256(b"original\n").hexdigest()}}
    (tmp_path / "config/owner_daily_capacity_qualification.json").write_text(json.dumps(receipt))
    monkeypatch.setattr(preflight, "capacity_source_paths", lambda root: ["runtime.py"])
    assert preflight.capacity_qualification(tmp_path)["source_matches"]
    source.write_bytes(b"changed\n")
    assert not preflight.capacity_qualification(tmp_path)["source_matches"]
    source.unlink()
    assert not preflight.capacity_qualification(tmp_path)["source_matches"]


def test_source_fingerprint_excludes_only_noncode_and_normal_session_registry(monkeypatch, tmp_path):
    monkeypatch.setattr(preflight, "_git", lambda *a: "\n".join([
        "runtime.py", "tools/run_owner_daily.py", "config/policy.json",
        "config/daily_research_session_input_registry.json",
        "config/owner_daily_capacity_qualification.json", "tests/fixture.json", "docs/state.json"]))
    assert preflight.capacity_source_paths(tmp_path) == [
        "config/policy.json", "runtime.py", "tools/run_owner_daily.py"]


@pytest.mark.registry_gate_real
@pytest.mark.parametrize("envelope", ["measured", "recovered"])
def test_bounded_ready_requires_strict_runner_and_propagates_failure(tmp_path, monkeypatch, launcher_registry_inputs, envelope):
    from stocklookup_core.acquisition import feedback_resource_guard as guard
    host = preflight.evaluate(qualified_observation())
    if envelope == "recovered":
        observation = tree_ceiling_observation()
        observation["capacity_qualification"].update(tree_ceiling_profile=preflight.RECOVERY_TREE_STATUS,
            tree_ceiling_bytes=preflight.RECOVERY_TREE_CEILING_BYTES)
        host = preflight.evaluate(observation)
    monkeypatch.setattr(preflight, "check", lambda *a: host)
    monkeypatch.setattr(owner.subprocess, "Popen", lambda *a, **k: pytest.fail("no unguarded fallback"))
    def refused(*a, **k):
        assert k["memory_probe"] is preflight.windows_memory
        if envelope == "recovered":
            assert k["tree_ceiling_bytes"] == 7*GIB
        raise OSError("DAILY_CAPACITY_RESERVE_LOW")
    monkeypatch.setattr(guard, "run_capacity_guarded", refused)
    with pytest.raises(owner.OwnerDailyError, match="OWNER_DAILY_CAPACITY_GUARD"):
        owner._run_daily(tmp_path, tmp_path)


@pytest.mark.registry_gate_real
@pytest.mark.parametrize("ceiling", [True, 6*GIB, 9*GIB, None])
def test_qualified_tree_ceiling_is_validated_before_any_child(tmp_path, monkeypatch, launcher_registry_inputs, ceiling):
    from stocklookup_core.acquisition import feedback_resource_guard as guard
    ready = preflight.evaluate(qualified_observation())
    ready["capacity_admission"]["child_tree_commit_ceiling_bytes"] = ceiling
    monkeypatch.setattr(preflight, "check", lambda *a: ready)
    monkeypatch.setattr(guard, "run_capacity_guarded", lambda *a, **k: pytest.fail("invalid ceiling must not launch"))
    with pytest.raises(owner.OwnerDailyError, match="OWNER_DAILY_CAPACITY_GUARD"):
        owner._run_daily(tmp_path, tmp_path)


def _live_entry(**overrides):
    entry = {"status": preflight.LIVE_REQUALIFICATION_STATUS, "iid_bytes": 2395425950,
             "iid_raw_sha256": "fc073f46c4e48a98c7e9222b00a7f9e83de1c7d97c05049054d19183c4d5adb1",
             "peak_observed_single_process_rss_bytes": 5473955840}
    entry.update(overrides)
    return entry


def test_live_requalification_extends_bound_only_by_measured_margin_and_cap():
    assert preflight.live_requalified_iid_bytes(None) == preflight.QUALIFIED_IID_BYTES
    assert preflight.live_requalified_iid_bytes([_live_entry()]) == preflight.LIVE_REQUALIFICATION_MAX_IID_BYTES
    tight = _live_entry(peak_observed_single_process_rss_bytes=preflight.MEASURED_MAX_RSS_BYTES - 505)
    assert preflight.live_requalified_iid_bytes([tight]) == 2395425950 + 100
    for bad in (_live_entry(status="OFFLINE"), _live_entry(peak_observed_single_process_rss_bytes=preflight.MEASURED_MAX_RSS_BYTES + 1),
                _live_entry(iid_bytes=True), _live_entry(iid_bytes="2395425950"), _live_entry(iid_raw_sha256=None),
                _live_entry(peak_observed_single_process_rss_bytes=0), "entry"):
        assert preflight.live_requalified_iid_bytes([bad]) == preflight.QUALIFIED_IID_BYTES
    assert preflight.live_requalified_iid_bytes({"a": _live_entry()}) == preflight.QUALIFIED_IID_BYTES


def test_november5_owner_refusal_is_ready_with_live_requalified_receipt():
    observation = qualified_observation()
    # 2026-11-05 21:22 Owner run after reboot: the 11-04 IID is 657,858 bytes above the offline bound.
    observation["retained"]["iid"]["file_bytes"] = 2395425950
    observation.update(available_physical_bytes=10303209472, available_commit_bytes=20162985984)
    legacy = preflight.evaluate(observation)
    assert legacy["classification"] == "AMBER"
    assert legacy["dimensions"]["physical"]["capacity_basis"] == "LEGACY_IID_MODEL"
    observation["capacity_qualification"]["iid_max_bytes"] = preflight.capacity_qualification(preflight.ROOT)["iid_max_bytes"]
    result = preflight.evaluate(observation)
    assert result["classification"] == "READY"
    assert result["runtime_capacity_guard_required"] is True
    assert result["dimensions"]["physical"]["green_min_bytes"] == preflight.QUALIFIED_PHYSICAL_BYTES
    assert result["dimensions"]["commit"]["green_min_bytes"] == preflight.QUALIFIED_COMMIT_BYTES
    assert result["capacity_admission"]["qualified_iid_max_bytes"] == preflight.LIVE_REQUALIFICATION_MAX_IID_BYTES
    observation["available_physical_bytes"] = preflight.QUALIFIED_PHYSICAL_BYTES - 1
    assert preflight.evaluate(observation)["classification"] == "AMBER"


def test_forged_iid_bound_never_exceeds_live_cap_or_bypasses_source_match():
    observation = qualified_observation()
    observation["capacity_qualification"]["iid_max_bytes"] = 10 ** 12
    observation["retained"]["iid"]["file_bytes"] = preflight.LIVE_REQUALIFICATION_MAX_IID_BYTES + 1
    result = preflight.evaluate(observation)
    assert result["capacity_admission"]["qualified_current_scale"] is False
    assert result["dimensions"]["physical"]["capacity_basis"] == "LEGACY_IID_MODEL"
    observation["retained"]["iid"]["file_bytes"] = 2395425950
    observation["capacity_qualification"]["source_matches"] = False
    assert preflight.evaluate(observation)["capacity_admission"]["qualified_current_scale"] is False


def test_receipt_live_requalifications_are_measured_and_capped():
    receipt = json.loads((preflight.ROOT / "config/owner_daily_capacity_qualification.json").read_text(encoding="utf-8"))
    entries = receipt["live_daily_requalifications"]
    assert {e["session"] for e in entries} == {"2026-11-03", "2026-11-04"}
    assert all(e["peak_observed_single_process_rss_bytes"] < preflight.MEASURED_MAX_RSS_BYTES for e in entries)
    assert preflight.capacity_qualification(preflight.ROOT)["iid_max_bytes"] == preflight.LIVE_REQUALIFICATION_MAX_IID_BYTES

def test_offline_financial_capacity_transition_preserves_the_qualified_daily_source():
    import ast
    import re

    from test_daily_lazy_import_closure import daily_reachable
    from tools.check_architecture import module_name

    root = preflight.ROOT
    receipt_path = "config/owner_daily_capacity_qualification.json"
    live_receipt = json.loads((root / receipt_path).read_bytes())
    governance = live_receipt["governance_rebaseline_corrective"]
    pe = live_receipt["pe_unblock_provider_ttm_corrective"]
    d3_rights = live_receipt["d3_provider_rights_corrective"]
    vietstock = live_receipt["vietstock_collection_stop_corrective"]
    live_receipt, form = _before_dual_reader_form_support(live_receipt)
    live_receipt, monday = _before_monday_readiness_hardening(live_receipt)
    live_receipt, evf = _before_evf_source_registry(live_receipt)
    # Daily 27/11 incident correctives newer than valuation B: their prior bytes live at their base.
    incident_correctives = [live_receipt[key] for key in (
        "handoff_oversize_gzip_corrective", "prospective_snapshot_stream_corrective") if key in live_receipt]
    live_receipt, valuation_b = _before_valuation_b(live_receipt)
    # Verify the older chains against the exact pre-migration source and pins.
    # The separate migration test checks this successor against the working tree.
    migration = live_receipt.pop("registry_migration_a_corrective")
    live_receipt.pop("financial_registry_inputs")
    live_receipt["source_sha256"].update(migration["prior_source_sha256_lf"])
    for path in migration["added_source_paths"]:
        del live_receipt["source_sha256"][path]

    def predecessor_source_bytes(path):
        if path in governance["prior_source_sha256_lf"]:
            return subprocess.check_output(["git", "show", f"{governance['base_commit']}:{path}"], cwd=root)
        if path in migration["prior_source_sha256_lf"]:
            raw = subprocess.check_output(["git", "show", f"{migration['base_commit']}:{path}"], cwd=root)
            assert hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == migration["prior_source_sha256_lf"][path]
            return raw
        if path in valuation_b["prior_source_sha256_lf"]:
            return subprocess.check_output(["git", "show", f"{valuation_b['base_commit']}:{path}"], cwd=root)
        if path in evf["prior_source_sha256_lf"]:
            return subprocess.check_output(["git", "show", f"{evf['base_commit']}:{path}"], cwd=root)
        for incident in incident_correctives:
            if path in incident["prior_source_sha256_lf"]:
                return subprocess.check_output(["git", "show", f"{incident['base_commit']}:{path}"], cwd=root)
        if path in monday["prior_source_sha256_lf"]:
            return subprocess.check_output(["git", "show", f"{monday['base_commit']}:{path}"], cwd=root)
        if path in form["prior_source_sha256_lf"]:
            return subprocess.check_output(["git", "show", f"{form['base_commit']}:{path}"], cwd=root)
        # The first successor to the historical step owns its predecessor bytes.
        # D3 is later than migration/B/incident/form transitions, so consult it last.
        if path in d3_rights["prior_source_sha256_lf"]:
            return subprocess.check_output(["git", "show", f"{d3_rights['base_commit']}:{path}"], cwd=root)
        if path in pe["prior_source_sha256_lf"]:
            return subprocess.check_output(["git", "show", f"{pe['base_commit']}:{path}"], cwd=root)
        if path in vietstock["prior_source_sha256_lf"]:
            return _source_bytes_before_vietstock(root, path)
        return _source_bytes_before_vowner(root, path)
    spec = json.loads((root / "tests/fixtures/offline_financial_capacity_source_transition_v1.json").read_bytes())
    assert spec["scope"] == "EXACT_OFFLINE_FINANCIAL_SOURCE_ENUMERATION_ONLY"
    assert spec["new_capacity_measurement"] is False
    relative = spec["source_path"]
    assert relative == "tools/check_owner_daily_host_preflight.py"
    archive = (root / spec["archive"]).read_bytes().replace(b"\r\n", b"\n")
    active = predecessor_source_bytes(relative).replace(b"\r\n", b"\n")
    assert hashlib.sha256(archive).hexdigest() == spec["prior_sha256_lf"]
    assert hashlib.sha256(active).hexdigest() == spec["active_sha256_lf"]

    prior_tree, active_tree = ast.parse(archive), ast.parse(active)
    scope_name = "OFFLINE_CONDITIONAL_RESEARCH_SOURCES"
    (scope,) = [node for node in active_tree.body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == scope_name for target in node.targets)]
    assert ast.unparse(scope.value.func) == "frozenset"
    assert len(scope.value.args) == 1 and not scope.value.keywords
    assert ast.literal_eval(scope.value.args[0]) == set(spec["offline_paths"])
    active_tree.body.remove(scope)
    (source_paths,) = [node for node in active_tree.body if isinstance(node, ast.FunctionDef)
                       and node.name == "capacity_source_paths"]
    (filter_expr,) = [node for node in ast.walk(source_paths) if isinstance(node, ast.BoolOp)]
    (exclusion,) = [node for node in filter_expr.values if ast.unparse(node) == f"p not in {scope_name}"]
    filter_expr.values.remove(exclusion)
    assert ast.dump(active_tree) == ast.dump(prior_tree)

    def git_blob(path):
        return subprocess.check_output(["git", "show", f"{spec['base_commit']}:{path}"], cwd=root)

    receipt_path = "config/owner_daily_capacity_qualification.json"
    prior_receipt = json.loads(git_blob(receipt_path))
    assert prior_receipt["source_sha256"][relative] == spec["prior_sha256_lf"]
    prior_receipt["source_sha256"][relative] = spec["active_sha256_lf"]
    # Rebuild the pre-migration receipt using only its enumerated successor paths.
    hah_bwe = live_receipt["decision2_hah_bwe_admission_corrective"]
    def hah_bwe_predecessor_pin(path):
        return hah_bwe["prior_source_sha256_lf"].get(path,
            hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest())
    completion = live_receipt["decision2_admission_completion_corrective"]
    def completion_predecessor_pin(path):
        return completion["prior_source_sha256_lf"].get(path, hah_bwe_predecessor_pin(path))
    issuer = live_receipt["issuer_registry_coverage_corrective"]
    def issuer_predecessor_pin(path):
        return issuer["prior_source_sha256_lf"].get(path, completion_predecessor_pin(path))
    layouts = live_receipt["decision2_pow_nvl_layout_corrective"]
    coverage = live_receipt["decision2_coverage_factlocal_corrective"]
    def coverage_predecessor_pin(path):
        return coverage["prior_source_sha256_lf"].get(path, issuer_predecessor_pin(path))
    velocity = live_receipt["retained_t0_velocity_projection_corrective"]

    dispatch = live_receipt["canonical_d4a_dispatch_corrective"]
    profitability = live_receipt["reviewed_profitability_corrective"]
    codec = live_receipt["record_subtree_codec_candidate"]

    def successor_baseline_pin(path, *successors):
        # The newest corrective is every chain's last successor before the live pin.
        for entry in (*successors, live_receipt["valuation_output_truthfulness_corrective"],
                      live_receipt["tplus_taxonomy_direction_corrective"]):
            if path in entry["prior_source_sha256_lf"]:
                return entry["prior_source_sha256_lf"][path]
        return live_receipt["source_sha256"][path]

    corrective = live_receipt["core_ai_fast_path_corrective"]
    assert corrective["new_capacity_measurement"] is False
    assert corrective["changed_source_paths"] == [
        "config/daily_path_launchers.json", "owner_daily_progress.py", "tools/owner_daily_host.py",
        "tools/run_owner_daily.ps1", "tools/run_owner_daily.py", "tools/verify_retention_reader_transition.py"]
    for path in corrective["changed_source_paths"]:
        assert live_receipt["source_sha256"][path] != prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path, dispatch, codec, velocity)
    prior_receipt["core_ai_fast_path_corrective"] = corrective
    tactical_shadow = live_receipt["tactical_shadow_deferral_corrective"]
    assert tactical_shadow["new_capacity_measurement"] is False
    assert tactical_shadow["owner_decision"].startswith("Approved 2026-11-14: defer the non-voting")
    assert tactical_shadow["changed_source_paths"] == [
        "canonical_daily_operation.py", "config/daily_path_launchers.json", "daily_analysis_pipeline.py",
        "tools/build_owner_compact_research.py", "tools/run_owner_daily.py",
        "tools/verify_retention_reader_transition.py",
    ]
    for path in tactical_shadow["changed_source_paths"]:
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path, dispatch, codec, velocity)
    prior_receipt["tactical_shadow_deferral_corrective"] = tactical_shadow
    hnx = live_receipt["hnx_listed_listing_presence_corrective"]
    assert hnx["base_commit"] == "8b60f92ce7f7576c4b58a7c8c3454495bf995d88"
    assert hnx["scope"] == "HNX_LISTED_CANONICAL_EXCHANGE_FOR_PROSPECTIVE_LISTING_PRESENCE_ONLY"
    assert hnx["stage_qualification"] == "WINDOWS_JOB_GUARDED_RETAINED_CAPTURE_AND_TPLUS1_PRICE_HORIZON_PARITY"
    assert hnx["new_capacity_measurement"] is True
    assert hnx["whole_daily_requalification"] is False
    assert "owner_decision" not in hnx
    capture_path = "stocklookup_core/evidence/prospective_pit_capture.py"
    assert hnx["changed_source_paths"] == [capture_path]
    assert hnx["prior_source_sha256_lf"] == prior_receipt["source_sha256"][capture_path]
    current = (root / capture_path).read_bytes().replace(b"\r\n", b"\n")
    from _capacity_receipt_chain import peel_standard_source
    current = peel_standard_source(root, capture_path, current)
    token_mapping = b'    if exchange == "HNX_LISTED":\n        exchange = "HNX"\n'
    assert current.count(token_mapping) == 1
    previous = current.replace(token_mapping, b"")
    assert hashlib.sha256(previous).hexdigest() == hnx["prior_source_sha256_lf"]
    prior_receipt["source_sha256"][capture_path] = hashlib.sha256(current).hexdigest()

    replay = hnx["retained_replay"]
    assert replay["baseline"]["positive_listings"] < replay["candidate"]["positive_listings"] <= replay["listing_rows"]
    assert replay["baseline"]["capture_complete"] < replay["candidate"]["capture_complete"] <= replay["capture_rows"]
    assert replay["tplus1_horizon_rows"] == replay["capture_rows"]
    for run in (replay["baseline"], replay["candidate"]):
        assert 0 < run["peak_job_private_bytes"] < preflight.MEASURED_MAX_RSS_BYTES
        assert 0 < run["guard_wall_seconds"] < 120
    prior_receipt["hnx_listed_listing_presence_corrective"] = hnx
    rebaseline = live_receipt["freeze_inventory_rebaseline_corrective"]
    sync_path = "tools/sync_producer_release.py"
    assert rebaseline["changed_source_paths"] == [sync_path]
    assert rebaseline["scope"] == "EXPLICIT_OFFLINE_FREEZE_INVENTORY_REBASELINE_ONLY"
    assert rebaseline["new_capacity_measurement"] is False
    assert rebaseline["prior_source_sha256_lf"] == prior_receipt["source_sha256"][sync_path]
    old_sync = subprocess.check_output(["git", "show", f"7d2c6915a84a9576c5783336ddca13995aaeb13f:{sync_path}"], cwd=root)
    live_sync = (root / sync_path).read_bytes().replace(b"\r\n", b"\n")
    new_sync = peel_standard_source(root, sync_path, live_sync)
    from tools.migrate_root_imports import migrate_source
    assert migrate_source(new_sync.decode(), {
        "pending_session_input_freeze": "stocklookup_core.evidence.pending_session_input_freeze",
        "runtime_paths": "stocklookup_core.evidence.runtime_paths",
        "release_checkout_identity": "stocklookup_core.evidence.release_checkout_identity",
    }).encode() == live_sync
    assert hashlib.sha256(old_sync).hexdigest() == rebaseline["prior_source_sha256_lf"]

    def sync_body(raw):
        return next(node for node in ast.parse(raw).body
                    if isinstance(node, ast.FunctionDef) and node.name == "sync_producer_release")

    assert ast.dump(sync_body(old_sync)) == ast.dump(sync_body(new_sync))
    assert module_name(sync_path) not in daily_reachable(root)
    for path in preflight.capacity_source_paths(root):
        if path != sync_path and path.endswith((".py", ".cmd", ".ps1", ".bat")):
            assert b"sync_producer_release" not in predecessor_source_bytes(path)
    prior_receipt["source_sha256"][sync_path] = hashlib.sha256(new_sync).hexdigest()
    prior_receipt["freeze_inventory_rebaseline_corrective"] = rebaseline
    scheduled = live_receipt["scheduled_capture_reliability_corrective"]
    scheduler_path = "tools/run_scheduled_capture.py"
    assert scheduled["changed_source_paths"] == [scheduler_path]
    assert scheduled["scope"] == "SCHEDULED_CAPTURE_RETRY_BUDGET_EARLY_START_AND_STATUS_EVIDENCE_ONLY"
    assert scheduled["new_capacity_measurement"] is False
    assert scheduled["prior_source_sha256_lf"] == prior_receipt["source_sha256"][scheduler_path]
    old_scheduler = subprocess.check_output(["git", "show", f"{scheduled['base_commit']}:{scheduler_path}"], cwd=root)
    assert hashlib.sha256(old_scheduler.replace(b"\r\n", b"\n")).hexdigest() == scheduled["prior_source_sha256_lf"]
    # The scheduler stays a separate operator: Daily never imports it, and the capture
    # operator it launches (admission, writer lease, Job limits) keeps its qualified bytes.
    assert module_name(scheduler_path) not in daily_reachable(root)
    later_capture = live_receipt["pit_capture_admission_precheck_corrective"]["prior_source_sha256_lf"]
    for operator in ("tools/run_capture_only.py", "tools/capture_writer_lease.py", "tools/run_scheduled_capture.cmd"):
        live_at_step = later_capture.get(operator, live_receipt["source_sha256"][operator])
        assert live_at_step == prior_receipt["source_sha256"][operator]
    prior_receipt["source_sha256"][scheduler_path] = later_capture.get(scheduler_path, hashlib.sha256(
        (root / scheduler_path).read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    prior_receipt["scheduled_capture_reliability_corrective"] = scheduled

    compact = live_receipt["compact_research_decision_scope_corrective"]
    compact_command = "tools/build_owner_compact_research.py"
    assert compact["changed_source_paths"] == [compact_command]
    assert compact["new_capacity_measurement"] is False
    previous_compact = subprocess.check_output(
        ["git", "show", f"{compact['base_commit']}:{compact_command}"], cwd=root
    )
    assert hashlib.sha256(previous_compact).hexdigest() == compact["prior_source_sha256_lf"]
    released_compact = subprocess.check_output(
        ["git", "show", f"{live_receipt['fable_handoff_and_offline_research']['base_commit']}:{compact_command}"],
        cwd=root,
    )
    prior_receipt["source_sha256"][compact_command] = hashlib.sha256(released_compact).hexdigest()
    prior_receipt["compact_research_decision_scope_corrective"] = compact

    fable = live_receipt["fable_handoff_and_offline_research"]
    assert fable["scope"] == "HANDOFF_PACKAGE_VALIDATION_AND_OFFLINE_OWNER_REPORT"
    assert fable["new_capacity_measurement"] is False
    assert set(fable["prior_source_sha256_lf"]) == {
        "stocklookup_core/research/ai_handoff_publication.py", compact_command,
    }
    for path, expected in fable["prior_source_sha256_lf"].items():
        assert expected == prior_receipt["source_sha256"][path]
        old = subprocess.check_output(["git", "show", f"{fable['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(old).hexdigest() == expected
        prior_receipt["source_sha256"][path] = hashlib.sha256(
            predecessor_source_bytes(path).replace(b"\r\n", b"\n")
        ).hexdigest()
    prior_receipt["fable_handoff_and_offline_research"] = fable
    copy_corrective = live_receipt["immutable_delivery_copy_corrective"]
    assert copy_corrective["scope"] == "BOUNDED_IMMUTABLE_DELIVERY_COPY_ONLY"
    assert copy_corrective["new_capacity_measurement"] is False
    copy_source = "stocklookup_core/acquisition/immutable_delivery.py"
    assert set(copy_corrective["prior_source_sha256_lf"]) == {copy_source}
    old = subprocess.check_output(["git", "show", f"{copy_corrective['base_commit']}:{copy_source}"], cwd=root)
    assert (copy_corrective["prior_source_sha256_lf"][copy_source]
            == hashlib.sha256(old).hexdigest() == prior_receipt["source_sha256"][copy_source])
    from _capacity_receipt_chain import peel_standard_source
    prior_receipt["source_sha256"][copy_source] = hashlib.sha256(peel_standard_source(
        root, copy_source, (root / copy_source).read_bytes().replace(b"\r\n", b"\n"))
    ).hexdigest()
    prior_receipt["immutable_delivery_copy_corrective"] = copy_corrective
    # D4a Owner activation: only the storage-reuse config pin changes, from its exact predecessor bytes.
    d4a_config = "config/daily_storage_reuse.json"
    d4a_off = subprocess.check_output(["git", "show", f"514ee89ec538a0d6aafa208cf8df4e0ea8a2068d:{d4a_config}"], cwd=root)
    assert (hashlib.sha256(d4a_off.replace(b"\r\n", b"\n")).hexdigest()
            == prior_receipt["source_sha256"][d4a_config]
            == "9ed88654a092977aec9cbe678c132695201c9e47bbc267eee332e82581b7bbf2")
    d4a_on = (root / d4a_config).read_bytes().replace(b"\r\n", b"\n")
    assert d4a_on == d4a_off.replace(b"\r\n", b"\n").replace(b": false", b": true")
    prior_receipt["source_sha256"][d4a_config] = hashlib.sha256(d4a_on).hexdigest()
    # Removals of unreferenced modules (any receipt entry carrying `removed_source_paths`, in
    # receipt order): a pin disappears only for a file deleted from the tree, outside the Daily
    # closure, whose base bytes match the pin, with no capacity measurement change. A further
    # removal needs only a new receipt entry, not a new step here.
    reachable = daily_reachable(root)
    removals = [(key, value) for key, value in live_receipt.items()
                if isinstance(value, dict) and "removed_source_paths" in value]
    assert [key for key, _ in removals][:1] == ["unreachable_historical_runner_removal"]
    for key, removal in removals:
        assert removal["scope"].startswith("REMOVE_UNREFERENCED_")
        assert removal["new_capacity_measurement"] is False
        removed = removal["removed_source_paths"]
        assert removed == sorted(set(removed))
        assert all(path.startswith(("tools/", "stocklookup_core/")) and path.endswith(".py") for path in removed)
        for path in removed:
            assert not (root / path).exists()
            assert module_name(path) not in reachable
            old = subprocess.check_output(["git", "show", f"{removal['base_commit']}:{path}"], cwd=root)
            assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"].pop(path)
        prior_receipt[key] = removal
    comparative = live_receipt["reviewed_comparative_research_corrective"]
    assert comparative["scope"] == "NON_VOTING_REVIEWED_COMPARATIVES_ONLY"
    assert comparative["new_capacity_measurement"] is False
    paths = comparative["prior_source_sha256_lf"]
    assert set(paths) == {"ai_research_session_delivery.py", "market_wide_current_fundamental_research.py",
                          "stocklookup_core/financial/interim_earnings_cash_research.py",
                          "stocklookup_core/financial/official_income_prior_period_pairing.py"}
    added = "derived/financial-evidence-currency-refresh-v1/reviewed_comparative_column_observations_20261115.json"
    assert comparative["added_source_paths"] == [added] and added not in prior_receipt["source_sha256"]
    for path, digest in paths.items():
        old = subprocess.check_output(["git", "show", f"{comparative['base_commit']}:{path}"], cwd=root)
        assert digest == hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
    for path in (*paths, added):
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path, profitability, codec)
    prior_receipt["reviewed_comparative_research_corrective"] = comparative
    assert dispatch["scope"] == "CANONICAL_DAILY_D4A_DELIVERY_SWITCH_ONLY"
    assert dispatch["new_capacity_measurement"] is False
    assert set(dispatch["prior_source_sha256_lf"]) == {"canonical_daily_operation.py", "tools/verify_retention_reader_transition.py", "config/daily_path_launchers.json"}
    for path, digest in dispatch["prior_source_sha256_lf"].items():
        old = subprocess.check_output(["git", "show", f"{dispatch['base_commit']}:{path}"], cwd=root)
        assert digest == hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest()
        assert digest == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path, codec, velocity)
    prior_receipt["canonical_d4a_dispatch_corrective"] = dispatch
    assert profitability["scope"] == "NON_VOTING_REVIEWED_REPORTED_PAT_MARGINS_AND_CASH_LABEL_ONLY"
    assert profitability["new_capacity_measurement"] is False
    path = "stocklookup_core/financial/interim_earnings_cash_research.py"
    assert set(profitability["prior_source_sha256_lf"]) == {path}
    old = subprocess.check_output(["git", "show", f"{profitability['base_commit']}:{path}"], cwd=root)
    assert profitability["prior_source_sha256_lf"][path] == hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest()
    assert profitability["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
    prior_receipt["source_sha256"][path] = successor_baseline_pin(path, codec, velocity)
    prior_receipt["reviewed_profitability_corrective"] = profitability
    assert codec["scope"] == "DEFAULT_OFF_FULL_UNIVERSE_SUBTREE_CODEC_AND_READER_DECODE_ONLY"
    assert codec["new_capacity_measurement"] is False
    added = "stocklookup_core/evidence/record_subtree_codec.py"
    assert codec["added_source_paths"] == [added] and added not in prior_receipt["source_sha256"]
    assert set(codec["prior_source_sha256_lf"]) == {
        "ai_research_session_delivery.py", "config/daily_path_launchers.json",
        "stocklookup_core/research/ai_research_ticker_extractor.py", "tools/extract_ai_ticker_context.py",
        "tools/run_market_gate_decision_quality.py", "tools/run_owner_daily.py",
        "tools/verify_retention_reader_transition.py"}
    for path, digest in codec["prior_source_sha256_lf"].items():
        old = subprocess.check_output(["git", "show", f"{codec['base_commit']}:{path}"], cwd=root)
        assert digest == hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest()
        assert digest == prior_receipt["source_sha256"][path]
    for path in (*codec["prior_source_sha256_lf"], added):
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path, velocity)
    prior_receipt["record_subtree_codec_candidate"] = codec

    assert velocity["scope"] == "RETAINED_T0_VELOCITY_PROJECTION_AND_PRODUCER_SEAL_TELEMETRY_ONLY"
    assert velocity["new_capacity_measurement"] is False
    assert velocity["whole_daily_requalification"] is False
    paths = velocity["prior_source_sha256_lf"]
    assert set(paths) == {"canonical_daily_operation.py", "canonical_post_close_pipeline.py",
                          "config/daily_path_launchers.json", "daily_producer_pipeline.py", "multi_session_signal_velocity.py",
                          "owner_daily_progress.py", "tools/verify_retention_reader_transition.py"}
    replay = velocity["component_replay"]
    assert replay["registry_entries"] == 48
    assert 0 < replay["qualified_sessions"] <= replay["registry_entries"]
    assert replay["records"] > 0 and replay["full_source_stream_bytes"] > 0
    assert replay["warm_source_stream_bytes"] == 0
    assert 0 < replay["warm_total_logical_read_bytes"] < replay["full_source_stream_bytes"]
    assert 0 < replay["warm_observer_build_seconds"] < replay["full_source_verification_seconds"]
    assert replay["cold_warm_output_file_sha256"] == replay["original_nov13_output_file_sha256"]
    for path, digest in paths.items():
        previous = subprocess.check_output(["git", "show", f"{velocity['base_commit']}:{path}"], cwd=root)
        assert digest == hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest()
        assert digest == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = successor_baseline_pin(
            path, live_receipt["tplus_feedback_io_corrective"],
            live_receipt["observer_resident_record_release_corrective"],
            live_receipt["sealed_producer_same_session_reuse"],
            live_receipt["late_stage_presentation_restage_capacity_corrective"],
        )
    prior_receipt["retained_t0_velocity_projection_corrective"] = velocity

    feedback_io = live_receipt["tplus_feedback_io_corrective"]
    feedback_paths = ["prospective_feedback_streaming.py", "tools/verify_retention_reader_transition.py"]
    assert feedback_io["changed_source_paths"] == feedback_paths
    assert feedback_io["new_capacity_measurement"] is True
    assert feedback_io["whole_daily_requalification"] is False
    transition = json.loads((root / feedback_io["source_transition"]).read_bytes())
    assert transition["base_commit"] == feedback_io["base_commit"]
    assert transition["sources"][feedback_paths[0]]["prior_sha256_lf"] == prior_receipt["source_sha256"][feedback_paths[0]]
    for path in feedback_paths:
        assert feedback_io["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = successor_baseline_pin(
            path, live_receipt["observer_resident_record_release_corrective"], live_receipt["tplus_retry_integrity_corrective"])
    for run in ("baseline", "candidate"):
        assert 0 < feedback_io["retained_component_measurement"][run]["peak_process_bytes"] < 2 * 1024**3
    prior_receipt["tplus_feedback_io_corrective"] = feedback_io

    intake = live_receipt["q3_intake_column_binding_corrective"]
    intake_path = "stocklookup_core/evidence/approved_issuer_ir_financial_evidence.py"
    assert intake["scope"] == "EXISTING_CANDIDATE_ONLY_REVIEW_SPAN_COLUMN_ISOLATION"
    assert intake["new_capacity_measurement"] is False
    assert intake["whole_daily_requalification"] is False
    assert intake["changed_source_paths"] == [intake_path]
    old_intake = subprocess.check_output(["git", "show", f"{intake['base_commit']}:{intake_path}"], cwd=root)
    assert intake["prior_source_sha256_lf"][intake_path] == prior_receipt["source_sha256"][intake_path]
    assert hashlib.sha256(old_intake.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][intake_path]
    current_intake = _source_bytes_before_vietstock(root, intake_path).replace(b"\r\n", b"\n")
    old_tree, current_tree = ast.parse(old_intake), ast.parse(current_intake)
    for tree in (old_tree, current_tree):
        tree.body = [node for node in tree.body if not (
            isinstance(node, ast.FunctionDef) and node.name == "prepare_financial_intake_candidate")]
    assert ast.dump(old_tree) == ast.dump(current_tree)
    assert module_name(intake_path) not in daily_reachable(root)
    prior_receipt["source_sha256"][intake_path] = hashlib.sha256(current_intake).hexdigest()
    prior_receipt["q3_intake_column_binding_corrective"] = intake

    resident_release = live_receipt["observer_resident_record_release_corrective"]
    release_paths = [
        "canonical_daily_operation.py",
        "config/daily_path_launchers.json",
        "flow_price_divergence_shadow.py",
        "tools/verify_retention_reader_transition.py",
    ]
    assert resident_release["scope"] == "EXACT_OBSERVER_RESIDENT_RECORD_RELEASE_AND_STREAMED_IMMUTABLE_WRITE_ONLY"
    assert resident_release["new_capacity_measurement"] is False
    assert resident_release["whole_daily_requalification"] is False
    assert resident_release["changed_source_paths"] == release_paths
    assert resident_release["base_commit"] == "5c457bb07055d14550c1cb27c2550cea85379eca"
    release_transition = json.loads((root / resident_release["source_transition"]).read_bytes())
    assert release_transition["base_commit"] == resident_release["base_commit"]
    assert release_transition["previous_e4_v2_digest"] == release_transition["active_e4_v2_digest"]
    assert release_transition["sources"]["canonical_daily_operation.py"]["prior_sha256_lf"] == prior_receipt["source_sha256"]["canonical_daily_operation.py"]
    for path in release_paths:
        assert resident_release["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path, live_receipt["tplus_retry_integrity_corrective"])
    prior_receipt["observer_resident_record_release_corrective"] = resident_release

    lineage_path = "daily_research_session_operations.py"
    lineage = live_receipt["sealed_session_operation_identity_guard"]
    assert lineage["scope"] == "EXACT_SEALED_OPERATION_IDENTITY_REUSE_OR_REFUSAL"
    assert lineage["new_capacity_measurement"] is False
    assert lineage["whole_daily_requalification"] is False
    assert lineage["changed_source_paths"] == [lineage_path]
    assert lineage["base_commit"] == "cf2e472c59575004aab7b5794dc93701459d212f"
    assert lineage["prior_source_sha256_lf"][lineage_path] == prior_receipt["source_sha256"][lineage_path]
    from tools.verify_retention_reader_transition import _source_bytes_before_earnings_quality
    current_lineage = _source_bytes_before_earnings_quality(root, lineage_path)
    prior_receipt["source_sha256"][lineage_path] = hashlib.sha256(current_lineage).hexdigest()
    prior_receipt["sealed_session_operation_identity_guard"] = lineage

    reuse_path = "daily_producer_pipeline.py"
    reuse = live_receipt["sealed_producer_same_session_reuse"]
    assert reuse["scope"] == "EXACT_SEALED_PRODUCER_REUSE_WITHOUT_RECOMPUTE"
    assert reuse["new_capacity_measurement"] is False
    assert reuse["whole_daily_requalification"] is False
    assert reuse["changed_source_paths"] == [reuse_path]
    assert reuse["base_commit"] == "0307dfba81237fd05f760fdfa951a31c4cb2208a"
    assert reuse["prior_source_sha256_lf"][reuse_path] == prior_receipt["source_sha256"][reuse_path]
    current_reuse = _source_bytes_before_earnings_quality(root, reuse_path)
    prior_receipt["source_sha256"][reuse_path] = hashlib.sha256(current_reuse).hexdigest()
    prior_receipt["sealed_producer_same_session_reuse"] = reuse

    late_stage = live_receipt["late_stage_presentation_restage_capacity_corrective"]
    late_stage_paths = [
        "canonical_current_product_projections.py",
        "canonical_dashboard_runtime_release.py",
        "canonical_post_close_pipeline.py",
    ]
    assert late_stage["scope"] == "EXACT_POST_HANDOFF_GRAPH_RELEASE_AND_BOUNDED_PRESENTATION_RESTAGE_ONLY"
    assert late_stage["new_capacity_measurement"] is False
    assert late_stage["whole_daily_requalification"] is False
    assert late_stage["changed_source_paths"] == late_stage_paths
    assert late_stage["base_commit"] == "ca14839e2239f599b1900afaf369a838a98bb36e"
    for path in late_stage_paths:
        assert late_stage["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path, live_receipt["tplus_retry_integrity_corrective"])
    prior_receipt["late_stage_presentation_restage_capacity_corrective"] = late_stage

    retry = live_receipt["tplus_retry_integrity_corrective"]
    retry_paths = [
        "canonical_post_close_pipeline.py",
        "config/daily_path_launchers.json",
        "integrated_decision_prospective_feedback.py",
        "prospective_decision_outcome_feedback.py",
        "prospective_decision_retention.py",
        "prospective_feedback_streaming.py",
        "tools/run_prospective_decision_outcome_feedback.py",
        "tools/verify_retention_reader_transition.py",
    ]
    assert retry["scope"] == "TPLUS_RETRY_IDENTITY_PRE_HANDOFF_BOUNDARY_AND_REUSE_PROOF_MEMO_ONLY"
    assert retry["new_capacity_measurement"] is True
    assert retry["whole_daily_requalification"] is False
    assert retry["changed_source_paths"] == retry_paths
    assert retry["base_commit"] == "2beffc479289be5ea17062ebc883f94da61176a1"
    retry_transition = json.loads((root / retry["source_transition"]).read_bytes())
    assert retry_transition["base_commit"] == retry["base_commit"]
    measured = retry["retained_component_measurement"]
    assert measured["method"].endswith("NOT_A_GENUINE_SESSION")
    for run in ("baseline", "candidate"):
        assert 0 < measured[run]["peak_process_bytes"] < 2 * 1024**3
    for path in retry_paths:
        previous = subprocess.check_output(["git", "show", f"{retry['base_commit']}:{path}"], cwd=root)
        assert retry["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = successor_baseline_pin(path)
    prior_receipt["tplus_retry_integrity_corrective"] = retry

    borrowing = live_receipt["securities_borrowing_cost_row_identity_corrective"]
    borrowing_path = "stocklookup_core/evidence/financial_row_identity.py"
    assert borrowing["scope"] == "OFFLINE_INTAKE_ROW_IDENTITY_ONLY_NO_DAILY_RUNTIME_EFFECT"
    assert borrowing["new_capacity_measurement"] is False
    assert borrowing["whole_daily_requalification"] is False
    assert borrowing["changed_source_paths"] == [borrowing_path]
    assert borrowing["base_commit"] == "2beffc479289be5ea17062ebc883f94da61176a1"
    old_borrowing = subprocess.check_output(["git", "show", f"{borrowing['base_commit']}:{borrowing_path}"], cwd=root)
    assert borrowing["prior_source_sha256_lf"][borrowing_path] == prior_receipt["source_sha256"][borrowing_path]
    assert hashlib.sha256(old_borrowing.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][borrowing_path]
    current_borrowing = (root / borrowing_path).read_bytes().replace(b"\r\n", b"\n")
    prior_receipt["source_sha256"][borrowing_path] = hashlib.sha256(current_borrowing).hexdigest()
    prior_receipt["securities_borrowing_cost_row_identity_corrective"] = borrowing

    precheck = live_receipt["pit_capture_admission_precheck_corrective"]
    capture_paths = ["tools/run_capture_only.py", "tools/run_scheduled_capture.py"]
    assert precheck["scope"] == "CAPTURE_MEMORY_PRECHECK_BEFORE_FULL_PREFLIGHT_AND_SCHEDULER_STATUS_EVIDENCE_ONLY"
    assert precheck["new_capacity_measurement"] is False and precheck["whole_daily_requalification"] is False
    assert precheck["changed_source_paths"] == capture_paths
    for path in capture_paths:
        # Neither the scheduler nor the capture operator is reachable from Daily.
        assert module_name(path) not in daily_reachable(root)
        assert precheck["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        old_capture = subprocess.check_output(["git", "show", f"{precheck['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(old_capture.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()
    prior_receipt["pit_capture_admission_precheck_corrective"] = precheck

    truthfulness = live_receipt["valuation_output_truthfulness_corrective"]
    truthfulness_paths = [
        "ai_research_session_delivery.py",
        "stocklookup_core/decision/daily_integrated_decision_brief.py",
        "stocklookup_core/decision/integrated_investment_decision_product.py",
        "stocklookup_core/financial/fundamental_signal_consumption_contract.py",
        "stocklookup_core/research/asymmetric_dislocation_research.py",
        "stocklookup_core/valuation/current_research_valuation_context.py",
        "tools/verify_retention_reader_transition.py",
    ]
    assert truthfulness["scope"] == "ADDITIVE_VALUATION_METHOD_BASIS_AND_FUNDAMENTAL_SCOPE_PRESENTATION_ONLY"
    assert truthfulness["new_capacity_measurement"] is False
    assert truthfulness["whole_daily_requalification"] is False
    assert truthfulness["policy_effect"] == "NONE_POSTURE_DECISION_IDENTITY_SUPPORTS_COUNTERS_UNCHANGED"
    assert truthfulness["changed_source_paths"] == truthfulness_paths
    assert truthfulness["base_commit"] == "f24956623666ce1b0e85637d159bd4153d435b02"
    # The estimated IID growth stays inside the live requalification cap over the 2026-11-20 IID.
    assert 2400019345 + truthfulness["iid_byte_delta_estimate"]["added_bytes"] < preflight.LIVE_REQUALIFICATION_MAX_IID_BYTES
    for path in truthfulness_paths:
        previous = subprocess.check_output(["git", "show", f"{truthfulness['base_commit']}:{path}"], cwd=root)
        assert truthfulness["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        current = predecessor_source_bytes(path).replace(b"\r\n", b"\n")
        direction_prior = live_receipt["tplus_taxonomy_direction_corrective"]["prior_source_sha256_lf"]
        parent_prior = live_receipt["parent_attributable_headline_pe_corrective"]["prior_source_sha256_lf"]
        prior_receipt["source_sha256"][path] = direction_prior.get(
            path, parent_prior.get(path, hashlib.sha256(current).hexdigest()))
    prior_receipt["valuation_output_truthfulness_corrective"] = truthfulness

    staleness = live_receipt["share_basis_official_event_staleness_corrective"]
    staleness_paths = ["market_wide_current_shares_resolver.py", "tools/derive_market_wide_current_valuation_input_scaleout.py"]
    assert staleness["scope"] == "VALUATION_SHARE_BASIS_STALE_FROM_RETAINED_OFFICIAL_EVENTS_AND_EXCHANGE_WITNESS_FAIL_CLOSED"
    assert staleness["new_capacity_measurement"] is False and staleness["whole_daily_requalification"] is False
    assert staleness["changed_source_paths"] == staleness_paths
    assert staleness["component_observation"]["method"].endswith("NOT_A_GENUINE_SESSION")
    assert 0 < staleness["component_observation"]["loader_python_heap_peak_bytes"] < 256 * 1024**2
    for path in staleness_paths:
        previous = subprocess.check_output(["git", "show", f"{staleness['base_commit']}:{path}"], cwd=root)
        assert staleness["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = live_receipt["share_basis_known_by_corrective"]["prior_source_sha256_lf"][path]
    prior_receipt["share_basis_official_event_staleness_corrective"] = staleness

    direction = live_receipt["tplus_taxonomy_direction_corrective"]
    direction_paths = ["prospective_decision_outcome_feedback.py", "tools/verify_retention_reader_transition.py"]
    assert direction["scope"] == "TPLUS_TAXONOMY_DOWNSIDE_CONFIRMATION_DIRECTION_LABEL_ONLY"
    assert direction["new_capacity_measurement"] is False
    assert direction["whole_daily_requalification"] is False
    assert direction["changed_source_paths"] == direction_paths
    assert direction["base_commit"] == "7ea5b514ddc53a8ec8f8fd9630863be5a743f4ff"
    direction_transition = json.loads((root / direction["source_transition"]).read_bytes())
    assert direction_transition["base_commit"] == direction["base_commit"]
    assert (direction_transition["sources"][direction_paths[0]]["prior_sha256_lf"]
            == direction["prior_source_sha256_lf"][direction_paths[0]])
    parent_pe = live_receipt["parent_attributable_headline_pe_corrective"]
    parent_prior = parent_pe["prior_source_sha256_lf"]
    for path in direction_paths:
        previous = subprocess.check_output(["git", "show", f"{direction['base_commit']}:{path}"], cwd=root)
        assert direction["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        current = predecessor_source_bytes(path).replace(b"\r\n", b"\n")
        prior_receipt["source_sha256"][path] = parent_prior.get(path, hashlib.sha256(current).hexdigest())
    prior_receipt["tplus_taxonomy_direction_corrective"] = direction

    lane_scope = live_receipt["native_lane_scope_amendment_corrective"]
    lane_scope_paths = ["roadmap_execution_state.py", "tools/stocklookup_roadmap.py"]
    assert lane_scope["scope"] == "OWNER_CONTROL_PLANE_LANE_SCOPE_AMENDMENT_CLI_ONLY"
    assert lane_scope["new_capacity_measurement"] is False
    assert lane_scope["whole_daily_requalification"] is False
    assert lane_scope["authority_effect"] == "NONE_OWNER_CONTROL_PLANE_ONLY"
    assert lane_scope["changed_source_paths"] == lane_scope_paths
    assert lane_scope["base_commit"] == "2233dc22322c5c5cfa106864f0df5be22742760f"
    dormant_release = live_receipt["dormant_lane_release_corrective"]
    dormant_prior = dormant_release["prior_source_sha256_lf"]
    for path in lane_scope_paths:
        previous = subprocess.check_output(["git", "show", f"{lane_scope['base_commit']}:{path}"], cwd=root)
        assert lane_scope["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        current = predecessor_source_bytes(path).replace(b"\r\n", b"\n")
        prior_receipt["source_sha256"][path] = dormant_prior.get(path, hashlib.sha256(current).hexdigest())
    prior_receipt["native_lane_scope_amendment_corrective"] = lane_scope

    assert parent_pe["owner_decision"] == "OWNER_DECISION_1_20261124"
    assert parent_pe["new_capacity_measurement"] is False and parent_pe["whole_daily_requalification"] is False
    assert parent_pe["release_authority"] == "NOT_GRANTED"
    vsdc_valuation_prior = live_receipt["vsdc_registered_share_valuation_corrective"]["prior_source_sha256_lf"]
    vsdc_registry_prior = live_receipt["vsdc_registry_flag_transition_corrective"]["prior_source_sha256_lf"]
    for path in parent_pe["changed_source_paths"]:
        assert parent_pe["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        previous = subprocess.check_output(["git", "show", f"{parent_pe['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = vsdc_valuation_prior.get(
            path, vsdc_registry_prior.get(path, hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()))
    assert parent_pe["added_source_paths"] == ["tools/replay_parent_attributable_headline_pe.py"]
    for path in parent_pe["added_source_paths"]:
        assert path not in prior_receipt["source_sha256"]
        assert subprocess.run(["git", "cat-file", "-e", f"{parent_pe['base_commit']}:{path}"], cwd=root).returncode != 0
        prior_receipt["source_sha256"][path] = hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()
    prior_receipt["parent_attributable_headline_pe_corrective"] = parent_pe

    dormant_release_paths = ["roadmap_execution_state.py", "tools/stocklookup_roadmap.py"]
    assert dormant_release["scope"] == "OWNER_CONTROL_PLANE_DORMANT_LANE_RELEASE_CLI_ONLY"
    assert dormant_release["new_capacity_measurement"] is False
    assert dormant_release["whole_daily_requalification"] is False
    assert dormant_release["authority_effect"] == "NONE_OWNER_CONTROL_PLANE_ONLY"
    assert dormant_release["changed_source_paths"] == dormant_release_paths
    assert dormant_release["base_commit"] == "dbc85bb3934a356fcc9d605387524f4228448cbe"
    for path in dormant_release_paths:
        previous = subprocess.check_output(["git", "show", f"{dormant_release['base_commit']}:{path}"], cwd=root)
        assert dormant_release["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == prior_receipt["source_sha256"][path]
        current = predecessor_source_bytes(path).replace(b"\r\n", b"\n")
        prior_receipt["source_sha256"][path] = hashlib.sha256(current).hexdigest()
    prior_receipt["dormant_lane_release_corrective"] = dormant_release

    known = live_receipt["share_basis_known_by_corrective"]
    assert known["scope"] == "OFFICIAL_EVENT_RUN_CLOCK_KNOWLEDGE_CUTOFF_AND_DEFAULT_OFF_VSDC_PROTOTYPE"
    assert known["new_capacity_measurement"] is False and known["whole_daily_requalification"] is False
    assert known["changed_source_paths"] == ["market_wide_current_shares_resolver.py", "tools/derive_market_wide_current_valuation_input_scaleout.py", "tools/run_core_daily_decision_coherence_replay.py", "config/official_source_registry.json", "stocklookup_core/evidence/corporate_action_events.py"]
    for path in known["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{known['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == known["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = live_receipt["vsdc_registration_shares_corrective"]["prior_source_sha256_lf"].get(path, issuer_predecessor_pin(path))
    prior_receipt["share_basis_known_by_corrective"] = known

    registration = live_receipt["vsdc_registration_shares_corrective"]
    assert registration["scope"] == "DEFAULT_OFF_DATED_VSDC_REGISTERED_ISSUED_SHARES_VENUE_INDEPENDENT"
    assert registration["new_capacity_measurement"] is False and registration["whole_daily_requalification"] is False
    assert registration["changed_source_paths"] == ["market_wide_current_shares_resolver.py", "stocklookup_core/evidence/corporate_action_events.py"]
    for path in registration["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{registration['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == registration["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = live_receipt["vsdc_notice_body_completeness_corrective"]["prior_source_sha256_lf"].get(path, hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest())
    prior_receipt["vsdc_registration_shares_corrective"] = registration

    retention = live_receipt["vsdc_market_wide_retention_corrective"]
    assert retention["scope"] == "FINITE_OPERATOR_VSDC_NOTICE_RETENTION_ONLY_NO_VALUATION_AUTHORITY_CHANGE"
    assert retention["new_capacity_measurement"] is False and retention["whole_daily_requalification"] is False
    assert retention["changed_source_paths"] == ["stocklookup_core/evidence/official_document_acquisition.py"]
    for path in retention["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{retention['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == retention["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = live_receipt["vsdc_notice_body_completeness_corrective"]["prior_source_sha256_lf"].get(path, hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest())
    assert retention["added_source_paths"] == ["tools/retain_vsdc_share_notices.py", "tools/replay_vsdc_valuation_impact.py"]
    for path in retention["added_source_paths"]:
        assert path not in prior_receipt["source_sha256"]
        prior_receipt["source_sha256"][path] = hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()
    prior_receipt["vsdc_market_wide_retention_corrective"] = retention

    valuation = live_receipt["vsdc_registered_share_valuation_corrective"]
    assert valuation["scope"] == "VSDC_REGISTERED_SHARES_VALUATION_ELIGIBILITY_FLAG_OFF"
    assert valuation["new_capacity_measurement"] is False and valuation["whole_daily_requalification"] is False
    assert valuation["changed_source_paths"] == ["stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py"]
    for path in valuation["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{valuation['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == valuation["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()
    prior_receipt["vsdc_registered_share_valuation_corrective"] = valuation

    completeness = live_receipt["vsdc_notice_body_completeness_corrective"]
    assert completeness["scope"] == "VSDC_BODY_COMPLETENESS_APPEND_ONLY_SUPERSESSION_FLAG_OFF"
    assert completeness["new_capacity_measurement"] is False
    assert completeness["whole_daily_requalification"] is False
    assert completeness["changed_source_paths"] == ["stocklookup_core/evidence/official_document_acquisition.py", "stocklookup_core/evidence/corporate_action_events.py"]
    for path in completeness["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{completeness['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == completeness["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()
    prior_receipt["vsdc_notice_body_completeness_corrective"] = completeness

    registry_flag = live_receipt["vsdc_registry_flag_transition_corrective"]
    assert registry_flag["scope"] == "VSDC_REGISTRY_FLAG_AND_PARENT_PE_VALUATION_SUCCESSOR_VERIFIER_ONLY"
    assert registry_flag["new_capacity_measurement"] is False
    assert registry_flag["whole_daily_requalification"] is False
    assert registry_flag["changed_source_paths"] == ["tools/verify_retention_reader_transition.py"]
    for path in registry_flag["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{registry_flag['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest() == registry_flag["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = live_receipt["decision2_dual_reader_corrective"]["prior_source_sha256_lf"].get(path, issuer_predecessor_pin(path))
    prior_receipt["vsdc_registry_flag_transition_corrective"] = registry_flag

    # Main's verification blocks above intentionally keep their live-byte checks.
    # Re-anchor incoming successors to the exact main baseline after those checks.
    incoming_base = "d1fc28b2bed1b40f83fb82d58355ea21e1fb5058"
    assert live_receipt["retained_income_operand_qualification_corrective"]["base_commit"] == incoming_base
    incoming_paths = sorted({path
        for key in ("retained_income_operand_qualification_corrective",
                    "retained_baseline_two_h1_ttm_corrective",
                    "retained_operand_metadata_form_corrective",
                    "retained_period_header_provenance_corrective")
        for path in live_receipt[key]["changed_source_paths"]})
    main_receipt = json.loads(subprocess.check_output(
        ["git", "show", f"{incoming_base}:{receipt_path}"], cwd=root))
    for path in incoming_paths:
        baseline = subprocess.check_output(["git", "show", f"{incoming_base}:{path}"], cwd=root)
        baseline_hash = hashlib.sha256(baseline.replace(b"\r\n", b"\n")).hexdigest()
        assert baseline_hash == main_receipt["source_sha256"][path]
        current_hash = live_receipt["decision2_dual_reader_corrective"]["prior_source_sha256_lf"].get(path, issuer_predecessor_pin(path))
        observed_pin = prior_receipt["source_sha256"][path]
        if path in hah_bwe["changed_source_paths"] and observed_pin == hah_bwe["active_source_sha256_lf"][path]:
            assert observed_pin == hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()
            observed_pin = hah_bwe["prior_source_sha256_lf"][path]
        if path in completion["changed_source_paths"] and observed_pin == completion["active_source_sha256_lf"][path]:
            assert observed_pin == hah_bwe_predecessor_pin(path)
            assert completion["prior_source_sha256_lf"][path] == current_hash
            observed_pin = completion["prior_source_sha256_lf"][path]
        assert observed_pin in (baseline_hash, current_hash)
        prior_receipt["source_sha256"][path] = baseline_hash

    income = live_receipt["retained_income_operand_qualification_corrective"]
    glyph = live_receipt["retained_baseline_two_h1_ttm_corrective"]
    operand = live_receipt['retained_operand_metadata_form_corrective']
    header = live_receipt['retained_period_header_provenance_corrective']
    income_paths = ["official_financial_filing_evidence.py",
                    "stocklookup_core/evidence/financial_row_identity.py",
                    "official_financial_structural_table.py",
                    "stocklookup_core/evidence/official_document_acquisition.py",
                    "tools/run_retained_audited_annual_context.py"]
    assert income["scope"] == "RETAINED_INCOME_LITERAL_ROW_IDENTITY_LOCATOR_AND_BOUNDED_ACQUISITION"
    assert income["new_capacity_measurement"] is False
    assert income["whole_daily_requalification"] is False
    assert income["changed_source_paths"] == income_paths
    assert set(income["prior_source_sha256_lf"]) == set(income_paths)
    for path in income_paths:
        previous = subprocess.check_output(["git", "show", f"{income['base_commit']}:{path}"], cwd=root)
        assert income["prior_source_sha256_lf"][path] == hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest()
        assert income["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = glyph["prior_source_sha256_lf"].get(
            path, operand['prior_source_sha256_lf'].get(path, header['prior_source_sha256_lf'].get(path,
                live_receipt["decision2_dual_reader_corrective"]["prior_source_sha256_lf"].get(path, coverage_predecessor_pin(path)))))
    from tools.qualify_e4_infrastructure import source_identity
    assert income["e4_v2_code_digest"] == glyph["prior_e4_v2_code_digest"]
    prior_receipt["retained_income_operand_qualification_corrective"] = income

    assert glyph["scope"] == "RETAINED_BASELINE_U00B2_GEOMETRY_AND_OFFLINE_H1_TTM_ONLY"
    assert glyph["new_capacity_measurement"] is False and glyph["whole_daily_requalification"] is False
    assert glyph["changed_source_paths"] == ["official_financial_filing_evidence.py",
        "official_financial_ocr_table_evidence.py", "stocklookup_core/evidence/official_ocr_layout_proof.py",
        "stocklookup_core/financial/financial_analysis_engine_v2.py", "tools/run_reviewed_interim_canonical_ingress.py"]
    assert set(glyph["prior_source_sha256_lf"]) == set(glyph["changed_source_paths"])
    for path in glyph["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{glyph['base_commit']}:{path}"], cwd=root)
        assert glyph["prior_source_sha256_lf"][path] == hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest()
        assert glyph["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = operand['prior_source_sha256_lf'].get(path,
            live_receipt["decision2_dual_reader_corrective"]["prior_source_sha256_lf"].get(path, coverage_predecessor_pin(path)))
    assert glyph["e4_v2_code_digest"] == operand['prior_e4_v2_code_digest']
    prior_receipt["retained_baseline_two_h1_ttm_corrective"] = glyph

    assert operand['scope'] == 'RETAINED_OPERAND_METADATA_REPLAY_AND_FORM_SCOPED_INCOME_IDENTITY'
    assert operand['new_capacity_measurement'] is False and operand['whole_daily_requalification'] is False
    assert operand['changed_source_paths'] == ['financial_evidence_currency_refresh.py',
        'official_financial_filing_evidence.py', 'official_financial_period_identity.py',
        'stocklookup_core/evidence/approved_issuer_ir_financial_evidence.py',
        'stocklookup_core/evidence/financial_row_identity.py',
        'stocklookup_core/evidence/official_document_qualification.py',
        'stocklookup_core/evidence/official_ocr_layout_proof.py',
        'stocklookup_core/financial/financial_analysis_engine_v2.py',
        'tools/run_reviewed_interim_canonical_ingress.py']
    for path in operand['changed_source_paths']:
        previous = subprocess.check_output(['git', 'show', f"{operand['base_commit']}:{path}"], cwd=root)
        assert operand['prior_source_sha256_lf'][path] == hashlib.sha256(previous.replace(b'\r\n', b'\n')).hexdigest()
        assert operand['prior_source_sha256_lf'][path] == prior_receipt['source_sha256'][path]
        prior_receipt['source_sha256'][path] = live_receipt["decision2_dual_reader_corrective"]["prior_source_sha256_lf"].get(path, coverage_predecessor_pin(path))
    assert operand['e4_v2_code_digest'] == header['prior_e4_v2_code_digest']
    prior_receipt['retained_operand_metadata_form_corrective'] = operand

    assert header['scope'] == 'RETAINED_EXACT_YEAR_AND_DOTTED_DATE_HEADER_PROVENANCE'
    assert header['new_capacity_measurement'] is False and header['whole_daily_requalification'] is False
    assert header['changed_source_paths'] == ['official_financial_structural_table.py']
    assert set(header['prior_source_sha256_lf']) == set(header['changed_source_paths'])
    for path in header['changed_source_paths']:
        previous = subprocess.check_output(['git', 'show', f"{header['base_commit']}:{path}"], cwd=root)
        assert header['prior_source_sha256_lf'][path] == hashlib.sha256(previous.replace(b'\r\n', b'\n')).hexdigest()
        assert header['prior_source_sha256_lf'][path] == prior_receipt['source_sha256'][path]
        prior_receipt['source_sha256'][path] = live_receipt["decision2_dual_reader_corrective"]["prior_source_sha256_lf"].get(path, coverage_predecessor_pin(path))
    assert header['e4_v2_code_digest'] == _e4_identity_before_d3(root)['code_digest']
    prior_receipt['retained_period_header_provenance_corrective'] = header

    dual_reader = live_receipt["decision2_dual_reader_corrective"]
    assert dual_reader["base_commit"] == "c058c7ddae69104f6e3702e4ffbbbcd2e762b1a8"
    assert dual_reader["scope"] == "DECISION2_OFFLINE_DUAL_READER_AND_EXACT_PERIOD_IDENTITY_TRANSITION"
    assert dual_reader["new_capacity_measurement"] is False
    assert dual_reader["whole_daily_requalification"] is False
    assert dual_reader["release_authority"] == "NOT_GRANTED"
    assert dual_reader["source_transition"] == "tests/fixtures/official_financial_period_identity_source_transition_v1.json"
    assert dual_reader["changed_source_paths"] == [
        "official_financial_filing_evidence.py", "official_financial_ocr_table_evidence.py",
        "stocklookup_core/evidence/official_document_qualification.py",
        "stocklookup_core/financial/financial_analysis_engine_v2.py",
        "tools/verify_retention_reader_transition.py"]
    assert dual_reader["added_source_paths"] == [
        "stocklookup_core/evidence/dual_reader_transcription.py",
        "tools/run_dual_reader_transcription_admission.py"]
    assert set(dual_reader["prior_source_sha256_lf"]) == set(dual_reader["changed_source_paths"])
    baseline_receipt = json.loads(subprocess.check_output(
        ["git", "show", f"{dual_reader['base_commit']}:{receipt_path}"], cwd=root))
    for path in dual_reader["changed_source_paths"]:
        # The integration base already contains Decision 2 code, but its receipt
        # still pins the predecessor. Chain the receipt, not those successor bytes.
        assert dual_reader["prior_source_sha256_lf"][path] == baseline_receipt["source_sha256"][path]
        assert dual_reader["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = coverage_predecessor_pin(path)
    for path in dual_reader["added_source_paths"]:
        assert path not in prior_receipt["source_sha256"]
        prior_receipt["source_sha256"][path] = coverage_predecessor_pin(path)
    prior_receipt["decision2_dual_reader_corrective"] = dual_reader

    assert coverage["scope"] == "DECISION2_COVERAGE_POW_NVL_AND_FACT_LOCAL_CORRECTIVE"
    assert coverage["new_capacity_measurement"] is False
    assert coverage["whole_daily_requalification"] is False
    assert coverage["release_authority"] == "NOT_GRANTED"
    assert coverage["changed_source_paths"] == [
        "stocklookup_core/evidence/dual_reader_transcription.py",
        "stocklookup_core/evidence/official_ocr_layout_proof.py",
        "tools/run_dual_reader_transcription_admission.py"]
    assert set(coverage["prior_source_sha256_lf"]) == set(coverage["changed_source_paths"])
    baseline = json.loads(subprocess.check_output(
        ["git", "show", f"{coverage['base_commit']}:{receipt_path}"], cwd=root))
    for path in coverage["changed_source_paths"]:
        assert coverage["prior_source_sha256_lf"][path] == baseline["source_sha256"][path]
        assert coverage["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = layouts["prior_source_sha256_lf"].get(path, completion_predecessor_pin(path))
    prior_receipt["decision2_coverage_factlocal_corrective"] = coverage

    assert layouts["scope"] == "DECISION2_EXACT_POW_NVL_INCOME_LAYOUT_REGISTRATIONS"
    assert layouts["new_capacity_measurement"] is False
    assert layouts["whole_daily_requalification"] is False
    assert layouts["release_authority"] == "NOT_GRANTED"
    assert layouts["changed_source_paths"] == ["stocklookup_core/evidence/official_ocr_layout_proof.py"]
    assert set(layouts["prior_source_sha256_lf"]) == set(layouts["changed_source_paths"])
    layout_baseline = json.loads(subprocess.check_output(
        ["git", "show", f"{layouts['base_commit']}:{receipt_path}"], cwd=root))
    for path in layouts["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{layouts['base_commit']}:{path}"], cwd=root)
        assert layouts["prior_source_sha256_lf"][path] == hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest()
        assert layouts["prior_source_sha256_lf"][path] == layout_baseline["source_sha256"][path]
        assert layouts["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        prior_receipt["source_sha256"][path] = completion_predecessor_pin(path)
    prior_receipt["decision2_pow_nvl_layout_corrective"] = layouts

    assert issuer["base_commit"] == "ab3b50727d68ae48493077a763c9e14d5ceaa187"
    assert issuer["scope"] == "OFFLINE_ISSUER_REGISTRY_COVERAGE_AND_EXACT_HISTORICAL_MANIFEST_BINDING"
    assert issuer["new_capacity_measurement"] is False
    assert issuer["whole_daily_requalification"] is False
    assert issuer["release_authority"] == "NOT_GRANTED"
    assert issuer["source_transition"] == "tests/fixtures/official_source_registry_issuer_coverage_manifest_transition_v1.json"
    assert issuer["changed_source_paths"] == [
        "config/official_source_registry.json", "tools/verify_retention_reader_transition.py"]
    assert set(issuer["prior_source_sha256_lf"]) == set(issuer["changed_source_paths"])
    assert set(issuer["active_source_sha256_lf"]) == set(issuer["changed_source_paths"])
    issuer_baseline = json.loads(subprocess.check_output(
        ["git", "show", f"{issuer['base_commit']}:{receipt_path}"], cwd=root))
    assert issuer_baseline["decision2_pow_nvl_layout_corrective"] == layouts
    for path in issuer["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{issuer['base_commit']}:{path}"], cwd=root)
        assert issuer["prior_source_sha256_lf"][path] == hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest()
        assert issuer["prior_source_sha256_lf"][path] == issuer_baseline["source_sha256"][path]
        assert issuer["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        active_pin = completion_predecessor_pin(path)
        assert active_pin == issuer["active_source_sha256_lf"][path]
        assert active_pin != issuer["prior_source_sha256_lf"][path]
        prior_receipt["source_sha256"][path] = active_pin
    prior_receipt["issuer_registry_coverage_corrective"] = issuer

    assert completion["base_commit"] == "244b1682a7a35763b7a2c9e086a5b3a7742dff09"
    assert completion["scope"] == "OFFLINE_DECISION2_ADMISSION_COMPLETION_AND_EXACT_E6_ASSURANCE_BINDING"
    assert completion["new_capacity_measurement"] is False
    assert completion["whole_daily_requalification"] is False
    assert completion["release_authority"] == "NOT_GRANTED"
    assert completion["source_transition"] == "tests/fixtures/official_financial_assurance_evidence_source_transition_v1.json"
    assert completion["changed_source_paths"] == [
        "official_financial_assurance_evidence.py",
        "official_financial_filing_evidence.py",
        "stocklookup_core/evidence/dual_reader_transcription.py",
        "stocklookup_core/evidence/financial_row_identity.py",
        "stocklookup_core/evidence/official_ocr_layout_proof.py",
        "tools/run_dual_reader_transcription_admission.py",
        "tools/verify_retention_reader_transition.py",
    ]
    assert set(completion["prior_source_sha256_lf"]) == set(completion["changed_source_paths"])
    assert set(completion["active_source_sha256_lf"]) == set(completion["changed_source_paths"])
    completion_baseline = json.loads(subprocess.check_output(
        ["git", "show", f"{completion['base_commit']}:{receipt_path}"], cwd=root))
    assert completion_baseline["issuer_registry_coverage_corrective"] == issuer
    for path in completion["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{completion['base_commit']}:{path}"], cwd=root)
        assert completion["prior_source_sha256_lf"][path] == hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest()
        assert completion["prior_source_sha256_lf"][path] == completion_baseline["source_sha256"][path]
        assert completion["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        active_pin = hah_bwe_predecessor_pin(path)
        assert active_pin == completion["active_source_sha256_lf"][path]
        assert active_pin != completion["prior_source_sha256_lf"][path]
        prior_receipt["source_sha256"][path] = active_pin
    prior_receipt["decision2_admission_completion_corrective"] = completion

    assert hah_bwe["base_commit"] == "770d8c3e338aa1219b32df38209153ea8cc8d9eb"
    assert hah_bwe["predecessor_corrective"] == "decision2_admission_completion_corrective"
    assert hah_bwe["scope"] == "OFFLINE_DECISION2_HAH_BWE_ADMISSION_COMPATIBILITY_PIN_UPDATE"
    assert hah_bwe["new_capacity_measurement"] is False
    assert hah_bwe["whole_daily_requalification"] is False
    assert hah_bwe["release_authority"] == "NOT_GRANTED"
    assert hah_bwe["compatibility"] == (
        "COMPATIBILITY pin update only. No new capacity measurement was performed. "
        "The predecessor receipt's measured values, IID bounds, physical/commit limits and runtime safeguards "
        "are reused unchanged. Offline HAH/BWE admission source transition only; no Daily launch or release authority.")
    assert hah_bwe["changed_source_paths"] == [
        "financial_evidence_currency_contract.py",
        "stocklookup_core/evidence/dual_reader_transcription.py",
        "stocklookup_core/evidence/official_ocr_layout_proof.py",
        "tools/run_dual_reader_transcription_admission.py",
        "tools/verify_retention_reader_transition.py",
    ]
    assert set(hah_bwe["prior_source_sha256_lf"]) == set(hah_bwe["changed_source_paths"])
    assert set(hah_bwe["active_source_sha256_lf"]) == set(hah_bwe["changed_source_paths"])
    hah_bwe_baseline = json.loads(subprocess.check_output(
        ["git", "show", f"{hah_bwe['base_commit']}:{receipt_path}"], cwd=root))
    assert list(hah_bwe_baseline)[-1] == hah_bwe["predecessor_corrective"]
    assert hah_bwe_baseline["decision2_admission_completion_corrective"] == completion
    # This equality also protects all measured values, limits and historical entries.
    assert prior_receipt == hah_bwe_baseline
    for path in hah_bwe["changed_source_paths"]:
        previous = subprocess.check_output(["git", "show", f"{hah_bwe['base_commit']}:{path}"], cwd=root)
        assert hah_bwe["prior_source_sha256_lf"][path] == hashlib.sha256(previous.replace(b"\r\n", b"\n")).hexdigest()
        assert hah_bwe["prior_source_sha256_lf"][path] == hah_bwe_baseline["source_sha256"][path]
        assert hah_bwe["prior_source_sha256_lf"][path] == prior_receipt["source_sha256"][path]
        active_pin = hashlib.sha256(predecessor_source_bytes(path).replace(b"\r\n", b"\n")).hexdigest()
        assert active_pin == hah_bwe["active_source_sha256_lf"][path] == live_receipt["source_sha256"][path]
        assert active_pin != hah_bwe["prior_source_sha256_lf"][path]
        prior_receipt["source_sha256"][path] = active_pin
    prior_receipt["decision2_hah_bwe_admission_corrective"] = hah_bwe
    assert live_receipt == prior_receipt
    assert archive == git_blob(relative)

    offline = set(spec["offline_paths"])
    assert offline == preflight.OFFLINE_CONDITIONAL_RESEARCH_SOURCES
    assert all((root / path).is_file() for path in offline)
    assert not offline.intersection(preflight.capacity_source_paths(root))
    assert not {module_name(path) for path in offline}.intersection(daily_reachable(root))
    # Cover string-based import and launch registrations, including basename-only
    # dispatch. The compact research command is independently checked as offline-only.
    assert module_name(compact_command) not in daily_reachable(root)
    names = re.compile(rb"\b(?:" + b"|".join(re.escape(Path(path).stem.encode()) for path in sorted(offline)) + rb")\b")
    for path in preflight.capacity_source_paths(root):
        if path not in (relative, compact_command):
            assert not names.search(predecessor_source_bytes(path)), path


def test_offline_edits_keep_receipt_but_runtime_import_or_new_runtime_file_invalidates_it(tmp_path, monkeypatch):
    offline = "tools/build_conditional_research_cases.py"
    runtime = "daily_analysis_pipeline.py"
    (tmp_path / "tools").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / offline).write_bytes(b"# offline case builder\n")
    protected = tmp_path / runtime
    protected.write_bytes(b"# qualified daily\n")
    receipt = {"source_sha256": {runtime: hashlib.sha256(protected.read_bytes()).hexdigest()}}
    (tmp_path / "config/owner_daily_capacity_qualification.json").write_text(json.dumps(receipt), encoding="utf-8")
    tracked = [runtime, offline]
    monkeypatch.setattr(preflight, "_git", lambda *_: "\n".join(tracked))
    assert preflight.capacity_qualification(tmp_path)["source_matches"]
    (tmp_path / offline).write_bytes(b"raise RuntimeError('offline only')\n")
    assert preflight.capacity_qualification(tmp_path)["source_matches"]
    protected.write_bytes(b"from tools import build_conditional_research_cases\n")
    assert not preflight.capacity_qualification(tmp_path)["source_matches"]
    protected.write_bytes(b"# qualified daily\n")
    tracked.append("tools/other_offline_tool.py")
    (tmp_path / tracked[-1]).write_bytes(b"# still needs review\n")
    assert not preflight.capacity_qualification(tmp_path)["source_matches"]


def test_issuer_registry_coverage_manifest_peels_only_exact_added_pin(tmp_path):
    from tools.verify_retention_reader_transition import evf_registry_prior_manifest_bytes, issuer_registry_coverage_prior_manifest_bytes

    root = Path(__file__).resolve().parents[1]
    manifest = "tests/fixtures/e2e3_frozen_sources.json"
    spec_path = "tests/fixtures/official_source_registry_issuer_coverage_manifest_transition_v1.json"
    spec = json.loads((root / spec_path).read_bytes())
    active = (root / manifest).read_bytes().replace(b"\r\n", b"\n")
    active = evf_registry_prior_manifest_bytes(root, manifest, active)
    prior = issuer_registry_coverage_prior_manifest_bytes(root, manifest, active)
    baseline = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{manifest}"], cwd=root)
    assert prior == baseline.replace(b"\r\n", b"\n")
    assert prior == (root / spec["archive"]).read_bytes().replace(b"\r\n", b"\n")
    active_pins = json.loads(active)["source_sha256_lf"]
    assert active_pins.pop(spec["added_source_path"]) == spec["added_source_sha256_lf"]
    assert active_pins == json.loads(prior)["source_sha256_lf"]
    assert issuer_registry_coverage_prior_manifest_bytes(root, "other.json", active) == active
    marker = (f'    "{spec["added_source_path"]}": "{spec["added_source_sha256_lf"]}",\n').encode()
    for changed in (active + b" ", prior, active.replace(marker, b"", 1),
                    active.replace(marker, marker + marker, 1), active.replace(b"3543d80a", b"4543d80a", 1)):
        with pytest.raises(ValueError, match="ISSUER_REGISTRY_COVERAGE_MANIFEST_BINDING_INVALID"):
            issuer_registry_coverage_prior_manifest_bytes(root, manifest, changed)
    for relative in (spec_path, spec["archive"]):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / relative).read_bytes())
    archive = tmp_path / spec["archive"]
    archive.write_bytes(archive.read_bytes() + b" ")
    with pytest.raises(ValueError, match="ISSUER_REGISTRY_COVERAGE_MANIFEST_BINDING_INVALID"):
        issuer_registry_coverage_prior_manifest_bytes(tmp_path, manifest, active)
    archive.write_bytes(prior)
    altered_spec = dict(spec, release_authority="GRANTED")
    (tmp_path / spec_path).write_text(json.dumps(altered_spec), encoding="utf-8")
    with pytest.raises(ValueError, match="ISSUER_REGISTRY_COVERAGE_MANIFEST_SCOPE_INVALID"):
        issuer_registry_coverage_prior_manifest_bytes(tmp_path, manifest, active)


def _evf_transition_fixture_tree(tmp_path):
    from tools import verify_retention_reader_transition as vrt
    root = Path(__file__).resolve().parents[1]
    paths = [
        "tests/fixtures/official_source_registry_evf_reviewed_amendment_v1.json",
        "tests/fixtures/official_source_registry_evf_manifest_transition_v1.json",
        vrt.EVF_REGISTRY_AMENDMENT["archive"],
        vrt.EVF_REGISTRY_MANIFEST_TRANSITION["archive"],
        "tests/fixtures/e2e3_frozen_sources.json",
        "tests/fixtures/frozen_source_reviewed_amendments.json",
        vrt.OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_MANIFEST,
        vrt.OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_ARCHIVE,
    ]
    for relative in paths:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / relative).read_bytes())
    return paths


def test_evf_reviewed_amendment_exact_successor_and_fail_closed(tmp_path):
    from tools import verify_retention_reader_transition as vrt
    root = Path(__file__).resolve().parents[1]
    spec = vrt.EVF_REGISTRY_AMENDMENT
    relative = spec["source_path"]
    active = (root / relative).read_bytes().replace(b"\r\n", b"\n")
    from _capacity_receipt_chain import peel_standard_source
    active = peel_standard_source(root, relative, active)   # L2 standard successor flipped the VSDC flag
    prior = vrt.evf_source_registry_prior_bytes(root, relative, active)
    baseline = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{relative}"], cwd=root)
    assert prior == baseline.replace(b"\r\n", b"\n")
    assert vrt._evf_registry_structure_valid(prior, active)
    assert vrt._official_source_registry_reviewed_amendment_bytes(root, active) == active
    assert vrt.historical_bytes(root, relative) == active
    assert vrt.evf_source_registry_prior_bytes(root, "other.json", active) == active
    # Both independently pinned predecessors still verify through the original checks.
    manifest = "tests/fixtures/e2e3_frozen_sources.json"
    prior_manifest = vrt.evf_registry_prior_manifest_bytes(root, manifest, (root / manifest).read_bytes().replace(b"\r\n", b"\n"))
    assert vrt._official_source_registry_acquisition_amendment_bytes(root, prior, prior_manifest) == prior
    original_amendments = subprocess.check_output([
        "git", "show", f"{spec['base_commit']}:tests/fixtures/frozen_source_reviewed_amendments.json"], cwd=root)
    assert (root / "tests/fixtures/frozen_source_reviewed_amendments.json").read_bytes().replace(b"\r\n", b"\n") == original_amendments.replace(b"\r\n", b"\n")
    for changed in (active + b" ", prior, active.replace(b"www.evnfc.vn", b"www.other.vn")):
        with pytest.raises(ValueError, match="EVF_REGISTRY_REVIEWED_AMENDMENT_BINDING_INVALID"):
            vrt._official_source_registry_reviewed_amendment_bytes(root, changed)
    # Structural proof rejects every edit beyond the exact host/types/rule append.
    for mutate in (
        lambda obj: obj.update(extra_registry_change=True),
        lambda obj: obj["feature_flags"].update(vsdc_registered_share_events_v1=True),
        lambda obj: next(s for s in obj["sources"] if s["source_id"] == "issuer_ir")["allowed_hosts"].append("evnfc.vn"),
        lambda obj: next(s for s in obj["sources"] if s["source_id"] == "issuer_ir")["host_document_types"]["www.evnfc.vn"].append("annual_report"),
        lambda obj: next(s for s in obj["sources"] if s["source_id"] == "issuer_ir").update(host_admission_rule="changed rule"),
    ):
        changed = json.loads(active)
        mutate(changed)
        changed = json.dumps(changed).encode()
        assert not vrt._evf_registry_structure_valid(prior, changed)
        with pytest.raises(ValueError, match="EVF_REGISTRY_REVIEWED_AMENDMENT_BINDING_INVALID"):
            vrt._official_source_registry_reviewed_amendment_bytes(root, changed)
    paths = _evf_transition_fixture_tree(tmp_path)
    assert vrt._official_source_registry_reviewed_amendment_bytes(tmp_path, active) == active
    for relative in (spec["archive"], vrt.EVF_REGISTRY_MANIFEST_TRANSITION["archive"], vrt.OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_ARCHIVE):
        target = tmp_path / relative
        original = target.read_bytes()
        target.write_bytes(original + b" ")
        with pytest.raises(ValueError, match="BINDING_INVALID"):
            vrt._official_source_registry_reviewed_amendment_bytes(tmp_path, active)
        target.write_bytes(original)
    for relative in paths:
        target = tmp_path / relative
        original = target.read_bytes()
        target.unlink()
        if relative == vrt.OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_MANIFEST:
            with pytest.raises(ValueError, match="OFFICIAL_SOURCE_REGISTRY_REVIEWED_AMENDMENT_BINDING_INVALID"):
                vrt._official_source_registry_reviewed_amendment_bytes(tmp_path, active)
        else:
            with pytest.raises(FileNotFoundError):
                vrt._official_source_registry_reviewed_amendment_bytes(tmp_path, active)
        target.write_bytes(original)
    spec_path = tmp_path / "tests/fixtures/official_source_registry_evf_reviewed_amendment_v1.json"
    original = spec_path.read_bytes()
    for change in ({"active_sha256_lf": "0" * 64}, {"release_authority": "GRANTED"}, {"added_host": "evnfc.vn"}):
        spec_path.write_bytes(json.dumps(dict(spec, **change)).encode())
        with pytest.raises(ValueError, match="EVF_REGISTRY_REVIEWED_AMENDMENT_SCOPE_INVALID"):
            vrt._official_source_registry_reviewed_amendment_bytes(tmp_path, active)
    spec_path.write_bytes(original)
    amendments_path = tmp_path / "tests/fixtures/frozen_source_reviewed_amendments.json"
    original = amendments_path.read_bytes()
    amendments = json.loads(original)
    amendments["amendments"][spec["source_path"]]["sha256_lf"] = spec["active_sha256_lf"]
    amendments_path.write_bytes(json.dumps(amendments).encode())
    with pytest.raises(ValueError, match="OFFICIAL_SOURCE_REGISTRY_REVIEWED_AMENDMENT_SCOPE_INVALID"):
        vrt._official_source_registry_reviewed_amendment_bytes(tmp_path, active)
    amendments_path.write_bytes(original)
    vsdc_spec = tmp_path / vrt.OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_MANIFEST
    original = vsdc_spec.read_bytes()
    vsdc_spec.write_bytes(b"{}")
    with pytest.raises(ValueError, match="OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE_TRANSITION_SCOPE_INVALID"):
        vrt._official_source_registry_reviewed_amendment_bytes(tmp_path, active)
    vsdc_spec.write_bytes(original)


def test_evf_manifest_successor_peels_only_exact_pin_change(tmp_path):
    from tools import verify_retention_reader_transition as vrt
    root = Path(__file__).resolve().parents[1]
    spec = vrt.EVF_REGISTRY_MANIFEST_TRANSITION
    relative = spec["manifest_path"]
    active = (root / relative).read_bytes().replace(b"\r\n", b"\n")
    prior = vrt.evf_registry_prior_manifest_bytes(root, relative, active)
    baseline = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{relative}"], cwd=root)
    assert prior == baseline.replace(b"\r\n", b"\n")
    assert hashlib.sha256(prior).hexdigest() == spec["prior_sha256_lf"]
    # Verify the EVF head separately from the two append-only B2 relocations.
    b2 = json.loads((root / "config/repository_layout.json").read_bytes())["root_consolidation_macro_b2"]
    evf = subprocess.check_output(["git", "show", f"{b2['base_commit']}:{relative}"], cwd=root).replace(b"\r\n", b"\n")
    assert hashlib.sha256(evf).hexdigest() == spec["active_sha256_lf"]
    assert vrt.evf_registry_prior_manifest_bytes(root, relative, evf) == prior
    pins = json.loads(evf)
    expected = json.loads(evf)
    for name in ("vn_time.py", "runtime_paths.py"):
        assert name not in expected["relocations"]
        expected["relocations"][name] = b2["relocations"][name]
    b3 = json.loads((root / "config/repository_layout.json").read_bytes())["root_consolidation_macro_b3"]
    for name, target in b3["relocations"].items():
        if name in pins["source_sha256_lf"]:
            assert name not in expected["relocations"]
            expected["relocations"][name] = target
    assert json.loads(active) == expected
    pins["source_sha256_lf"][spec["changed_source_path"]] = spec["prior_source_sha256_lf"]
    assert pins == json.loads(prior)
    assert vrt.evf_registry_prior_manifest_bytes(root, "other.json", active) == active
    older = vrt.issuer_registry_coverage_prior_manifest_bytes(root, relative, prior)
    assert hashlib.sha256(older).hexdigest() == "9cd7a7192bb35cd7863a1300ae5b46fa2dfcfa132a9254886c2ed462775c1e49"
    for changed in (active + b" ", prior, active.replace(b"3543d80a", b"4543d80a", 1)):
        with pytest.raises(ValueError, match="EVF_REGISTRY_MANIFEST_BINDING_INVALID"):
            vrt.evf_registry_prior_manifest_bytes(root, relative, changed)
    _evf_transition_fixture_tree(tmp_path)
    archive = tmp_path / spec["archive"]
    original = archive.read_bytes()
    archive.write_bytes(original + b" ")
    with pytest.raises(ValueError, match="EVF_REGISTRY_MANIFEST_BINDING_INVALID"):
        vrt.evf_registry_prior_manifest_bytes(tmp_path, relative, active)
    archive.write_bytes(original)
    spec_path = tmp_path / "tests/fixtures/official_source_registry_evf_manifest_transition_v1.json"
    original = spec_path.read_bytes()
    for change in ({"active_sha256_lf": "0" * 64}, {"release_authority": "GRANTED"}, {"changed_source_path": "other.json"}):
        spec_path.write_bytes(json.dumps(dict(spec, **change)).encode())
        with pytest.raises(ValueError, match="EVF_REGISTRY_MANIFEST_SCOPE_INVALID"):
            vrt.evf_registry_prior_manifest_bytes(tmp_path, relative, active)
    spec_path.write_bytes(original)


@pytest.mark.registry_gate_real
def test_registry_migration_capacity_corrective_is_exact_and_preserves_history():
    from datetime import datetime
    root = preflight.ROOT
    receipt_path = "config/owner_daily_capacity_qualification.json"
    raw = (root / receipt_path).read_bytes()
    live = json.loads(raw)
    later = [live[key] for key in ("dual_reader_config_hah_corrective", "valuation_b_materializer_kwarg_corrective",
                                   "evf_source_registry_corrective", "monday_readiness_hardening_corrective",
                                   "dual_reader_form_support_corrective", "d2_admission_enablement_corrective",
                                   "valuation_b_activation_corrective", "d2_admission_fixes_corrective", "governance_rebaseline_corrective", "d3_provider_rights_corrective", "pe_unblock_provider_ttm_corrective", "vietstock_collection_stop_corrective", "vowner_d3_wiring_corrective", "external_research_store_corrective", "valuation_b_pdf_runtime_corrective", "daily_resource_recovery_corrective", "daily_immediate_resource_corrective")
             if key in live]
    raw = _before_d2_admission_enablement_raw(raw)
    live, _ = _before_dual_reader_config_hah(live)
    live, valuation_b = _before_valuation_b(live)
    migration = live["registry_migration_a_corrective"]
    assert list(live)[-2:] == ["financial_registry_inputs", "registry_migration_a_corrective"]
    assert migration["base_commit"] == "74017553c7a17c33a5464ec735f3700df669bbd5"
    assert migration["predecessor_corrective"] == "decision2_hah_bwe_admission_corrective"
    assert migration["scope"] == "REGISTRY_MIGRATION_A_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert migration["new_capacity_measurement"] is False
    assert migration["whole_daily_requalification"] is False
    assert migration["release_authority"] == "NOT_GRANTED"
    assert migration["compatibility"] == (
        "COMPATIBILITY pin update only. No new capacity measurement was performed. "
        "The predecessor receipt's measured values, IID bounds, physical/commit limits and runtime safeguards "
        "are reused unchanged. Registry migration A1 + A2 integrity and child-attestation correction only; "
        "no Daily launch or release authority.")
    changed = ["config/daily_path_launchers.json", "financial_evidence_currency_contract.py",
               "stocklookup_core/acquisition/owner_daily_journal.py",
               "stocklookup_core/evidence/official_ocr_layout_proof.py",
               "tools/check_owner_daily_host_preflight.py",
               "tools/run_dual_reader_transcription_admission.py",
               "tools/run_owner_daily.py", "tools/verify_retention_reader_transition.py"]
    added = ["config/official_financial_issuers/r0001.json", "config/official_financial_layouts/r0001.json"]
    assert migration["changed_source_paths"] == changed
    assert migration["added_source_paths"] == added
    assert set(migration["prior_source_sha256_lf"]) == set(changed)
    assert set(migration["active_source_sha256_lf"]) == set(changed + added)
    baseline_raw = subprocess.check_output(["git", "show", f"{migration['base_commit']}:{receipt_path}"], cwd=root)
    baseline = json.loads(baseline_raw)
    assert list(baseline)[-1] == migration["predecessor_corrective"]
    rebuilt = copy.deepcopy(baseline)
    changed_names = set(subprocess.check_output(
        ["git", "diff", "--name-only", migration["base_commit"], valuation_b["base_commit"]], cwd=root, text=True).splitlines())
    assert changed_names.intersection(baseline["source_sha256"]) == set(changed)
    for path in changed:
        old = subprocess.check_output(["git", "show", f"{migration['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == migration["prior_source_sha256_lf"][path]
        assert baseline["source_sha256"][path] == migration["prior_source_sha256_lf"][path]
        assert migration["prior_source_sha256_lf"][path] != migration["active_source_sha256_lf"][path]
    for path in changed + added:
        # Migration A's active bytes sit at the base of the first later corrective that changed the path.
        successor = next((c for c in [valuation_b, *later] if path in c["prior_source_sha256_lf"]), None)
        content = (subprocess.check_output(["git", "show", f"{successor['base_commit']}:{path}"], cwd=root)
            if successor else (root / path).read_bytes())
        digest = hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()
        assert digest == migration["active_source_sha256_lf"][path] == live["source_sha256"][path]
        rebuilt["source_sha256"][path] = digest
    assert not set(added).intersection(baseline["source_sha256"])
    selectors = live["financial_registry_inputs"]
    assert set(selectors) == {"layouts", "issuers"}
    for role, selector in selectors.items():
        assert set(selector) == {"role", "path", "revision", "approval_reference", "approved_at"}
        assert selector["role"] == role and type(selector["revision"]) is int and selector["revision"] == 1
        assert selector["path"] == f"config/official_financial_{role}/r0001.json"
        assert selector["approval_reference"] == (
            "Claude HL review, lane REGISTRY_MIGRATION_A_20261126, Owner standing merge authorization 2026-11-26")
        assert datetime.fromisoformat(selector["approved_at"]).utcoffset() is not None
    rebuilt["financial_registry_inputs"] = selectors
    rebuilt["registry_migration_a_corrective"] = migration
    assert live == rebuilt  # Every measured value, limit and historical entry is unchanged.
    # Protect literal historical entry bytes too, not just parsed equality.
    decoder = json.JSONDecoder()
    def member_bytes(data, key):
        text = data.decode("utf-8")
        marker = '\n  "' + key + '": '
        start = text.index(marker) + len(marker)
        _, end = decoder.raw_decode(text, start)
        return text[start:end].encode("utf-8")
    for key in baseline:
        if key != "source_sha256":
            assert member_bytes(raw, key) == member_bytes(baseline_raw, key)
    assert preflight.capacity_qualification(root)["source_matches"] is True


@pytest.mark.parametrize("path", [
    "config/daily_path_launchers.json", "financial_evidence_currency_contract.py", "stocklookup_core/acquisition/owner_daily_journal.py",
    "stocklookup_core/evidence/official_ocr_layout_proof.py", "tools/check_owner_daily_host_preflight.py",
    "tools/run_dual_reader_transcription_admission.py", "tools/run_owner_daily.py",
    "tools/verify_retention_reader_transition.py", "config/official_financial_layouts/r0001.json",
    "config/official_financial_issuers/r0001.json"])
@pytest.mark.registry_gate_real
def test_registry_migration_capacity_refuses_changed_pin(tmp_path, monkeypatch, path):
    root = preflight.ROOT
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    later = [receipt[key] for key in ("dual_reader_config_hah_corrective", "valuation_b_materializer_kwarg_corrective",
                                      "evf_source_registry_corrective", "monday_readiness_hardening_corrective",
                                      "dual_reader_form_support_corrective", "d2_admission_enablement_corrective",
                                      "valuation_b_activation_corrective", "d2_admission_fixes_corrective", "governance_rebaseline_corrective", "d3_provider_rights_corrective", "pe_unblock_provider_ttm_corrective", "vietstock_collection_stop_corrective", "vowner_d3_wiring_corrective", "external_research_store_corrective", "valuation_b_pdf_runtime_corrective", "daily_resource_recovery_corrective", "daily_immediate_resource_corrective")
             if key in receipt]
    receipt, _ = _before_dual_reader_config_hah(receipt)
    selected = {path: receipt["source_sha256"][path]
                for path in receipt["registry_migration_a_corrective"]["active_source_sha256_lf"]}
    receipt["source_sha256"] = selected
    for relative in selected:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        # A peeled pin is matched by the exact bytes at the base of the first corrective that changed it.
        successor = next((c for c in later if relative in c["prior_source_sha256_lf"]), None)
        target.write_bytes(subprocess.check_output(["git", "show", f"{successor['base_commit']}:{relative}"], cwd=root)
                           if successor else (root / relative).read_bytes())
    (tmp_path / "config/owner_daily_capacity_qualification.json").write_text(json.dumps(receipt), encoding="utf-8")
    monkeypatch.setattr(preflight, "capacity_source_paths", lambda root: sorted(selected))
    assert preflight.capacity_qualification(tmp_path)["source_matches"] is True
    target = tmp_path / path
    target.write_bytes(target.read_bytes() + b" ")
    assert preflight.capacity_qualification(tmp_path)["source_matches"] is False


@pytest.mark.parametrize("tamper", [None, "missing", "approval", "revision", "pin"])
@pytest.mark.registry_gate_real
def test_registry_migration_live_selectors_and_gate_refuse_tampering(tmp_path, tamper):
    from stocklookup_core.evidence.official_ocr_layout_proof import verify_financial_registry_inputs
    root = preflight.ROOT
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    receipt, _ = _before_dual_reader_config_hah(receipt)
    for selector in receipt["financial_registry_inputs"].values():
        path = tmp_path / selector["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((root / selector["path"]).read_bytes())
    if tamper == "missing":
        del receipt["financial_registry_inputs"]["issuers"]
    elif tamper == "approval":
        receipt["financial_registry_inputs"]["layouts"]["approval_reference"] = "PENDING"
    elif tamper == "revision":
        receipt["financial_registry_inputs"]["layouts"]["revision"] = 2
    elif tamper == "pin":
        receipt["source_sha256"][receipt["financial_registry_inputs"]["layouts"]["path"]] = "0" * 64
    (tmp_path / "config/owner_daily_capacity_qualification.json").write_text(json.dumps(receipt), encoding="utf-8")
    if tamper is None:
        bindings, _ = verify_financial_registry_inputs(tmp_path)
        assert bindings["layouts"]["revision"] == bindings["issuers"]["revision"] == 1
    else:
        with pytest.raises(ValueError):
            verify_financial_registry_inputs(tmp_path)


def test_valuation_b_activation_capacity_exact_chain_and_history():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    path = "config/dual_reader_ttm_research_config.json"
    raw = _before_d2_admission_fixes_raw((root / relative).read_bytes())
    receipt = json.loads(raw)
    prior, corrective = _before_valuation_b_activation(receipt)
    assert list(receipt)[-2:] == ["d2_admission_enablement_corrective", "valuation_b_activation_corrective"]
    assert corrective["base_commit"] == "81076ed4b0f4bd77c093367806504fb1b22b5c40"
    assert corrective["predecessor_corrective"] == "d2_admission_enablement_corrective"
    assert list(corrective) == list(prior["dual_reader_config_hah_corrective"])
    assert corrective["scope"] == "VALUATION_B_OWNER_D4_ACTIVATION_CONFIG_ONLY_COMPATIBILITY_PIN_UPDATE"
    assert corrective["changed_source_paths"] == [path] and corrective["added_source_paths"] == []
    assert corrective["source_transition"] is None
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["e4_v2_code_digest"] == prior["d2_admission_enablement_corrective"]["e4_v2_code_digest"]
    assert corrective["compatibility"] == (
        "COMPATIBILITY pin update only. No new capacity measurement was performed. "
        "Prior measured values, limits and safeguards are unchanged. Valuation B config activation under "
        "OWNER_D4_APPROVED_2026-11-29 only; evidence entries and E4 source identity are unchanged. "
        "This receipt does not launch Daily or certify release, deployment or live acceptance.")
    base = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    base = base.replace(b"\r\n", b"\n")
    assert prior == json.loads(base)
    assert _before_valuation_b_activation_raw(raw) == base  # All historical member bytes, limits and selectors.
    old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root)
    active = (root / path).read_bytes()
    old_digest = hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest()
    active_digest = hashlib.sha256(active.replace(b"\r\n", b"\n")).hexdigest()
    assert corrective["prior_source_sha256_lf"] == {path: old_digest}
    assert corrective["active_source_sha256_lf"] == {path: active_digest}
    assert prior["source_sha256"][path] == old_digest != active_digest == receipt["source_sha256"][path]
    assert preflight.capacity_qualification(root)["source_matches"] is True


def test_d2_admission_enablement_capacity_exact_history_and_selectors():
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    full = json.loads((root / relative).read_bytes())
    later = [full[key] for key in ("valuation_b_activation_corrective", "d2_admission_fixes_corrective", "governance_rebaseline_corrective", "d3_provider_rights_corrective", "pe_unblock_provider_ttm_corrective", "vietstock_collection_stop_corrective", "vowner_d3_wiring_corrective", "external_research_store_corrective", "valuation_b_pdf_runtime_corrective", "daily_resource_recovery_corrective", "daily_immediate_resource_corrective")]
    raw = _before_valuation_b_activation_raw((root / relative).read_bytes())
    receipt = json.loads(raw)
    prior, corrective = _before_d2_admission_enablement(receipt)
    base = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root).replace(b"\r\n", b"\n")
    assert _before_d2_admission_enablement_raw(raw) == base
    assert prior == json.loads(base)
    assert list(receipt)[-2:] == ["dual_reader_form_support_corrective", "d2_admission_enablement_corrective"]
    assert corrective["predecessor_corrective"] == "dual_reader_form_support_corrective"
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    for path, digest in corrective["active_source_sha256_lf"].items():
        successor = next((c for c in later if path in c["prior_source_sha256_lf"]), None)
        content = (subprocess.check_output(["git", "show", f"{successor['base_commit']}:{path}"], cwd=root)
                   if successor else peel_standard_source(root, path, pinned_bytes(root / path).replace(b"\r\n", b"\n")))
        assert hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest() == digest == receipt["source_sha256"][path]
    for role, selector in receipt["financial_registry_inputs"].items():
        assert selector["revision"] == 2 and selector["path"].endswith("/r0002.json")
        assert selector["approval_reference"] == "HL-20261128-CODEX-D2-ADMISSION-ENABLEMENT"
    assert corrective["e4_v2_code_digest"] == prior["dual_reader_form_support_corrective"]["e4_v2_code_digest"]


@pytest.mark.registry_gate_real
def test_d2_admission_fixes_capacity_exact_chain_history_and_selectors():
    from stocklookup_core.evidence.official_ocr_layout_proof import verify_financial_registry_inputs
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_governance_rebaseline_raw((root / relative).read_bytes()).replace(b"\r\n", b"\n")
    receipt = json.loads(raw)
    prior, corrective = _before_d2_admission_fixes(receipt)
    assert list(receipt)[-2:] == ["valuation_b_activation_corrective", "d2_admission_fixes_corrective"]
    assert corrective["base_commit"] == "43b1c0883d894f8cb069c4a4b122da81e4ea1435"
    assert corrective["predecessor_corrective"] == "valuation_b_activation_corrective"
    assert corrective["scope"] == "D2_ADMISSION_FIXES_RESEARCH_TIER_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert list(corrective) == list(prior["valuation_b_activation_corrective"]) + [
        "prior_financial_registry_inputs", "active_financial_registry_inputs"]
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["source_transition"] is None
    changed = ["stocklookup_core/evidence/dual_reader_transcription.py",
               "tools/run_dual_reader_transcription_admission.py"]
    added = ["config/official_financial_issuers/r0003.json"]
    assert corrective["changed_source_paths"] == changed
    assert corrective["added_source_paths"] == added
    assert set(corrective["prior_source_sha256_lf"]) == set(changed)
    assert set(corrective["active_source_sha256_lf"]) == set(changed + added)
    base = subprocess.check_output(
        ["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root).replace(b"\r\n", b"\n")
    assert prior == json.loads(base)
    # Peel only the appended member, active pins/addition and selector transition.
    # Every historical member, measurement, limit and approval is byte-identical.
    assert _before_d2_admission_fixes_raw(raw) == base
    changed_names = set(subprocess.check_output(
        ["git", "diff", "--name-only", corrective["base_commit"],
         json.loads((root / relative).read_bytes())["governance_rebaseline_corrective"]["base_commit"]], cwd=root, text=True).splitlines())
    assert changed_names.intersection(prior["source_sha256"]) == set(changed)
    for path in changed:
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root)
        digest = hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest()
        assert corrective["prior_source_sha256_lf"][path] == prior["source_sha256"][path] == digest
        assert digest != corrective["active_source_sha256_lf"][path]
    for path in changed + added:
        digest = hashlib.sha256(_bytes_before_immediate(root, path)).hexdigest()
        assert corrective["active_source_sha256_lf"][path] == receipt["source_sha256"][path] == digest
    assert not set(added).intersection(prior["source_sha256"])
    actual_paths = set(_capacity_paths_before_vietstock(root))
    d3 = json.loads((root / relative).read_bytes())["d3_provider_rights_corrective"]
    assert set(d3["added_source_paths"]) <= actual_paths
    actual_paths -= set(d3["added_source_paths"])
    assert actual_paths - set(prior["source_sha256"]) == set(added)
    assert not set(prior["source_sha256"]) - actual_paths
    assert not any(path.startswith("config/dual_reader_admissions/") for path in actual_paths)
    assert corrective["prior_financial_registry_inputs"] == prior["financial_registry_inputs"]
    selectors = receipt["financial_registry_inputs"]
    assert corrective["active_financial_registry_inputs"] == selectors
    assert selectors["layouts"] == prior["financial_registry_inputs"]["layouts"]
    issuer = json.loads((root / added[0]).read_bytes())
    assert selectors["issuers"] == {
        "role": "issuers", "path": added[0], "revision": 3,
        "approval_reference": issuer["review"]["reference"],
        "approved_at": issuer["review"]["recorded_at"],
    }
    assert issuer["supersedes_sha256_lf"] == receipt["source_sha256"]["config/official_financial_issuers/r0002.json"]
    bindings, snapshots = verify_financial_registry_inputs(root)
    assert bindings["issuers"]["revision"] == snapshots["issuers"]["revision"] == 3
    assert bindings["layouts"]["revision"] == snapshots["layouts"]["revision"] == 2
    assert bindings["issuers"]["sha256_lf"] == corrective["active_source_sha256_lf"][added[0]]
    assert corrective["e4_v2_code_digest"] == prior["valuation_b_activation_corrective"]["e4_v2_code_digest"]
    assert corrective["e4_v2_code_digest"] == _e4_identity_before_d3(root)["code_digest"]
    assert preflight.capacity_qualification(root)["source_matches"] is True


def test_vowner_d3_wiring_capacity_exact_chain_and_history():
    from tools.qualify_e4_infrastructure import source_identity
    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_external_research_store_raw((root / relative).read_bytes())
    receipt = json.loads(raw)
    prior, corrective = _before_vowner_d3_wiring(receipt)
    assert list(receipt)[-2:] == ["vietstock_collection_stop_corrective", "vowner_d3_wiring_corrective"]
    assert corrective["predecessor_corrective"] == "vietstock_collection_stop_corrective"
    assert list(corrective) == list(prior["vietstock_collection_stop_corrective"])
    assert corrective["scope"] == "VOWNER_D3_WIRING_COMPATIBILITY_PIN_UPDATE_ONLY"
    assert corrective["base_commit"] == "5eca21bd72cdaae8235569babbbf7f33d94a0eee"
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    base = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(base)
    assert _before_vowner_d3_wiring_raw(raw) == base
    for eol in (b"\n", b"\r\n"):
        assert _before_vowner_d3_wiring_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", eol)) == base.replace(b"\r\n", b"\n").replace(b"\n", eol)
    changed, added = corrective["changed_source_paths"], corrective["added_source_paths"]
    assert set(corrective["prior_source_sha256_lf"]) == set(changed)
    assert set(corrective["active_source_sha256_lf"]) == set(changed + added)
    assert not set(added) & set(prior["source_sha256"])
    actual_changed = {p for p, digest in prior["source_sha256"].items()
                      if hashlib.sha256(_source_bytes_before_external(root, p)).hexdigest() != digest}
    assert actual_changed == set(changed)
    for path in changed:
        old = subprocess.check_output(["git", "show", f"{corrective['base_commit']}:{path}"], cwd=root)
        assert hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() == corrective["prior_source_sha256_lf"][path]
    for path in changed + added:
        assert hashlib.sha256(_source_bytes_before_external(root, path)).hexdigest() == corrective["active_source_sha256_lf"][path] == receipt["source_sha256"][path]
    assert _paths_before_research(root) - set(_external_corrective(root)["added_source_paths"]) == set(receipt["source_sha256"])
    assert receipt["financial_registry_inputs"] == prior["financial_registry_inputs"]
    assert corrective["e4_v2_code_digest"] == prior["vietstock_collection_stop_corrective"]["e4_v2_code_digest"] == _e4_before_phase0b(root)
    assert preflight.capacity_qualification(root)["source_matches"] is True


def test_vowner_d3_wiring_source_transition_exact_archives_and_fail_closed(tmp_path):
    from tools import verify_retention_reader_transition as transition
    root = preflight.ROOT
    spec = json.loads((root / transition.VOWNER_D3_WIRING_MANIFEST).read_bytes())
    target = tmp_path / transition.VOWNER_D3_WIRING_MANIFEST
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(spec), encoding="utf-8")
    for path, row in spec["sources"].items():
        expected = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{path}"], cwd=root).replace(b"\r\n", b"\n")
        archived = (root / row["archive"]).read_bytes().replace(b"\r\n", b"\n")
        assert archived == expected
        active = _source_bytes_before_external(root, path)
        assert transition._vowner_d3_wiring_prior_bytes(root, path, active) == archived
        assert transition._vowner_d3_wiring_prior_bytes(root, path, archived) == archived
        archive = tmp_path / row["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(archived)
        with pytest.raises(ValueError, match="VOWNER_D3_WIRING_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._vowner_d3_wiring_prior_bytes(tmp_path, path, active + b" ")
        archive.write_bytes(archived + b" ")
        with pytest.raises(ValueError, match="VOWNER_D3_WIRING_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._vowner_d3_wiring_prior_bytes(tmp_path, path, active)
    spec["release_authority"] = "GRANTED"
    target.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="VOWNER_D3_WIRING_SOURCE_TRANSITION_SCOPE_INVALID"):
        transition._vowner_d3_wiring_spec(tmp_path)


def test_valuation_b_pdf_runtime_capacity_appends_compatibility_only_corrective(tmp_path):
    from tools import verify_retention_reader_transition as transition
    from tools.qualify_e4_infrastructure import source_identity

    root = preflight.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_daily_resource_recovery_raw(_before_earnings_quality_raw((root / relative).read_bytes()))
    receipt = json.loads(raw)
    prior, corrective = _before_valuation_b_pdf_runtime(receipt)
    spec = transition._valuation_b_pdf_runtime_spec(root)
    assert list(receipt)[-2:] == ["external_research_store_corrective", "valuation_b_pdf_runtime_corrective"]
    assert corrective["predecessor_corrective"] == "external_research_store_corrective"
    assert list(corrective) == list(prior[corrective["predecessor_corrective"]])
    assert corrective["base_commit"] == spec["base_commit"]
    assert corrective["scope"] == spec["scope"]
    assert corrective["source_transition"] == transition.VALUATION_B_PDF_RUNTIME_MANIFEST
    assert corrective["added_source_paths"] == []
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["e4_v2_code_digest"] == prior[corrective["predecessor_corrective"]]["e4_v2_code_digest"]
    assert corrective["e4_v2_code_digest"] == spec["previous_e4_v2_digest"] == spec["active_e4_v2_digest"]
    assert corrective["e4_v2_code_digest"] == _e4_before_phase0b(root)
    base = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{relative}"], cwd=root)
    assert prior == json.loads(base)
    for eol in (b"\n", b"\r\n"):
        assert _before_valuation_b_pdf_runtime_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", eol)) == base.replace(b"\r\n", b"\n").replace(b"\n", eol)
    changed = corrective["changed_source_paths"]
    assert tuple(changed) == transition.VALUATION_B_PDF_RUNTIME_SOURCES
    assert set(changed) == set(corrective["prior_source_sha256_lf"]) == set(corrective["active_source_sha256_lf"])
    assert {path for path, digest in receipt["source_sha256"].items() if digest != prior["source_sha256"][path]} == set(changed)
    assert preflight.capacity_qualification(root)["source_matches"] is True

    target = tmp_path / transition.VALUATION_B_PDF_RUNTIME_MANIFEST
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(spec), encoding="utf-8")
    for path in changed:
        row = spec["sources"][path]
        old = subprocess.check_output(["git", "show", f"{spec['base_commit']}:{path}"], cwd=root).replace(b"\r\n", b"\n")
        live = transition._daily_resource_recovery_prior_bytes(root, path, transition._source_bytes_before_earnings_quality(root, path))
        assert (root / row["archive"]).read_bytes().replace(b"\r\n", b"\n") == old
        assert hashlib.sha256(old).hexdigest() == row["prior_sha256_lf"] == corrective["prior_source_sha256_lf"][path]
        assert hashlib.sha256(live).hexdigest() == row["active_sha256_lf"] == corrective["active_source_sha256_lf"][path]
        assert corrective["active_source_sha256_lf"][path] == receipt["source_sha256"][path]
        archive = tmp_path / row["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(old)
        assert transition._valuation_b_pdf_runtime_prior_bytes(tmp_path, path, live) == old
        with pytest.raises(ValueError, match="VALUATION_B_PDF_RUNTIME_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._valuation_b_pdf_runtime_prior_bytes(tmp_path, path, live + b" ")
        archive.write_bytes(old + b" ")
        with pytest.raises(ValueError, match="VALUATION_B_PDF_RUNTIME_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._valuation_b_pdf_runtime_prior_bytes(tmp_path, path, live)


def _encoded_row(script, pid=9, encoded=None):
    import base64
    value = encoded if encoded is not None else base64.b64encode(script.encode("utf-16-le")).decode()
    return dict(ProcessId=pid, ParentProcessId=0, Name="powershell.exe", WorkingSetSize=1,
                CommandLine="powershell.exe -NoProfile -EncodedCommand " + value)


def test_readable_encoded_helper_unrelated_to_the_repository_is_observed(tmp_path):
    result = preflight.process_summary([_encoded_row("$reader = New-Object System.IO.StreamReader ([Console]::OpenStandardInput())")],
                                       tmp_path, own_pid=2)
    assert result["writer_observation"] == "OBSERVED" and result["active_writers"] == []


@pytest.mark.parametrize("script", ["python T:/x/stock-core-private/tools/thing.py", "& ./run_owner_daily.py", "python run_daily_producer.py"])
def test_encoded_script_naming_a_runtime_writer_is_still_a_writer(tmp_path, script):
    result = preflight.process_summary([_encoded_row(script)], tmp_path, own_pid=2)
    assert [w["pid"] for w in result["active_writers"]] == [9]
    assert script not in json.dumps(result)


@pytest.mark.parametrize("encoded", ["", "not base64!", "AAA", "ZA==", "ZABpAHIA!", "ZABpAHIA;x"])
def test_unreadable_encoded_script_stays_unknown(tmp_path, encoded):
    result = preflight.process_summary([_encoded_row("", encoded=encoded)], tmp_path, own_pid=2)
    assert result["writer_observation"] == "UNKNOWN"


def test_script_that_hides_another_encoded_script_stays_unknown(tmp_path):
    result = preflight.process_summary([_encoded_row("powershell -EncodedCommand ZABpAHIA")], tmp_path, own_pid=2)
    assert result["writer_observation"] == "UNKNOWN"
