import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from tools import check_owner_daily_host_preflight as host
from tools import verify_retention_reader_transition as transition

GIB=1024**3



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

def observation():
    return dict(available_physical_bytes=int(9.188*GIB), available_commit_bytes=28*GIB,
        c_free_bytes=100*GIB,pagefiles=[],writer_observation='OBSERVED',active_writers=[],
        repository=dict(head_sha='main',main_sha='main',writer_state_observed=True,worktrees=[]),
        retained={'iid':{'file_bytes':2468596284}},capacity_qualification=dict(
            source_matches=True,profile='PR195_CURRENT_SCALE_BOUNDED_V1',iid_max_bytes=2418715772,
            tree_ceiling_iid_max_bytes=2468596284,tree_ceiling_profile=host.RECOVERY_TREE_STATUS,
            tree_ceiling_bytes=7*GIB))


def test_owner_9188_gib_baseline_requires_the_smaller_enforced_tree():
    result=host.evaluate(observation())
    assert result['classification']=='READY'
    assert result['runtime_capacity_guard_required'] is True
    assert result['dimensions']['physical']['green_min_bytes']==int(8.25*GIB)
    assert result['dimensions']['commit']['green_min_bytes']==int(10.25*GIB)
    assert result['capacity_admission']['child_tree_commit_ceiling_bytes']==7*GIB
    assert result['capacity_admission']['child_process_commit_ceiling_bytes']==7*GIB
    assert result['capacity_admission']['runtime_physical_floor_bytes']==GIB
    assert result['capacity_admission']['runtime_commit_reserve_bytes']==2*GIB


@pytest.mark.parametrize('cause',['profile','ceiling','boolean','source','scale','physical','commit','writer'])
def test_recovery_never_forges_capacity_or_bypasses_a_host_dimension(cause):
    o=observation();q=o['capacity_qualification']
    if cause=='profile':q['tree_ceiling_profile']='UNKNOWN'
    elif cause=='ceiling':q['tree_ceiling_bytes']=6*GIB
    elif cause=='boolean':q['tree_ceiling_bytes']=True
    elif cause=='source':q['source_matches']=False
    elif cause=='scale':o['retained']['iid']['file_bytes']+=1
    elif cause=='physical':o['available_physical_bytes']=int(8.25*GIB)-1
    elif cause=='commit':o['available_commit_bytes']=int(10.25*GIB)-1
    else:o['active_writers']=[{'pid':123}]
    result=host.evaluate(o)
    assert result['classification']!='READY'
    if cause in {'profile','ceiling','boolean'}:
        assert result['dimensions']['physical']['green_min_bytes']==int(9.25*GIB)
        assert result['capacity_admission']['child_tree_commit_ceiling_bytes']==8*GIB


def test_exact_current_sources_and_preserved_history_reject_tampering(tmp_path):
    root=host.ROOT;relative='config/owner_daily_capacity_qualification.json'
    receipt=json.loads((root/relative).read_bytes())
    # Later successors are peeled first, in chain order, before this corrective is checked.
    from tests.test_owner_daily_host_preflight import _before_phase0b_receipt
    receipt = _before_phase0b_receipt(receipt)
    phase0=receipt.pop('phase0_storage_survival_corrective',None)
    if phase0:
        receipt['source_sha256'].update(phase0['prior_source_sha256_lf'])
        for path in phase0['added_source_paths']:del receipt['source_sha256'][path]
    p0_handoff=receipt.pop('p0_handoff_capacity_recovery_corrective',None)
    if p0_handoff:receipt['source_sha256'].update(p0_handoff['prior_source_sha256_lf'])
    governed_prev=receipt.pop('governed_previous_valuation_context_corrective',None)
    if governed_prev:receipt['source_sha256'].update(governed_prev['prior_source_sha256_lf'])
    research=receipt.pop('external_research_integration_corrective',None)
    if research:
        receipt['source_sha256'].update(research['prior_source_sha256_lf'])
        for path in research['added_source_paths']:del receipt['source_sha256'][path]
    hose=receipt.pop('hose_disclosure_recovery_corrective',None)
    if hose:receipt['source_sha256'].update(hose['prior_source_sha256_lf'])
    successor=receipt.pop('earnings_quality_corrective',None)
    if successor:receipt['source_sha256'].update(successor['prior_source_sha256_lf'])
    correction=receipt.pop('daily_immediate_resource_corrective')
    receipt['source_sha256'].update(correction['prior_source_sha256_lf'])
    base=json.loads(subprocess.check_output(['git','show',correction['base_commit']+':'+relative],cwd=root))
    assert receipt==base
    assert host.capacity_qualification(root)['source_matches'] is True
    assert host.capacity_qualification(root)['tree_ceiling_bytes']==7*GIB
    assert transition.active_thesis_evidence_identity(root)
    from tools.qualify_e4_infrastructure import source_identity
    assert _e4_before_phase0b(root)==correction['e4_v2_code_digest']
    assert correction['measurement']['artifacts_byte_identical'] is True
    assert correction['measurement']['saved_process_private_bytes']>GIB
    assert correction['measurement']['candidate_job_private_peak_bytes']<7*GIB
    spec_path='tests/fixtures/daily_immediate_resource_source_transition_v1.json'
    spec=json.loads((root/spec_path).read_bytes());target=tmp_path/spec_path
    target.parent.mkdir(parents=True);target.write_text(json.dumps(spec))
    for path,row in spec['sources'].items():
        from _capacity_receipt_chain import pinned_bytes
        active=pinned_bytes(root/path).replace(b'\r\n',b'\n')
        # Standard successors (L1..L9) archive their prior bytes; peel them first.
        from _capacity_receipt_chain import peel_standard_source
        active=peel_standard_source(root,path,active)
        if p0_handoff and path in p0_handoff['prior_source_sha256_lf']:
            active=transition._p0_handoff_capacity_prior_bytes(root,path,active)
        if successor and path in successor['prior_source_sha256_lf']:
            # This corrective's active bytes are the successor's exact archived predecessor.
            later=json.loads((root/'tests/fixtures/earnings_quality_source_transition_v1.json').read_bytes())['sources'][path]
            active=(root/later['archive']).read_bytes().replace(b'\r\n',b'\n')
            assert hashlib.sha256(active).hexdigest()==later['prior_sha256_lf']==successor['prior_source_sha256_lf'][path]
        archived=(root/row['archive']).read_bytes().replace(b'\r\n',b'\n')
        assert hashlib.sha256(active).hexdigest()==row['active_sha256_lf']
        assert archived==subprocess.check_output(['git','show',correction['base_commit']+':'+path],cwd=root).replace(b'\r\n',b'\n')
        copy=tmp_path/row['archive'];copy.parent.mkdir(parents=True,exist_ok=True);copy.write_bytes(archived)
        assert transition._daily_immediate_resource_prior_bytes(tmp_path,path,active)==archived
        with pytest.raises(ValueError,match='DAILY_IMMEDIATE_RESOURCE_SOURCE_TRANSITION_BINDING_INVALID'):
            transition._daily_immediate_resource_prior_bytes(tmp_path,path,active+b' ')
        copy.write_bytes(archived+b' ')
        with pytest.raises(ValueError,match='DAILY_IMMEDIATE_RESOURCE_SOURCE_TRANSITION_BINDING_INVALID'):
            transition._daily_immediate_resource_prior_bytes(tmp_path,path,active)
