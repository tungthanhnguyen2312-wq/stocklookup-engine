"""Exact Phase 0-C source binding, frozen E4 peeling and finite receipt conservation."""
import ast
import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools import qualify_e4_infrastructure as e4
from tools import verify_retention_reader_transition as transition

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest()


def test_transition_exact_and_all_prior_chains_peel_first(tmp_path):
    spec = transition._phase0c_feedback_publication_spec(ROOT)
    structure_setup = transition._l8_structure_setup_spec(ROOT)
    assert structure_setup['previous_e4_v2_digest'] == spec['active_e4_v2_digest']
    # L8 predates Lean Daily and the package relocations. Check both the
    # frozen predecessor and the entire transition through today's live bytes.
    assert structure_setup['active_e4_v2_digest'] == transition._lean_daily_predecessor_digest(ROOT, 'v2')
    live = transition.active_thesis_evidence_identity(ROOT)
    assert live['active_e4_v2_digest'] == e4.source_identity(ROOT, version='v2')['code_digest']
    digest = hashlib.sha256(b'e4_infrastructure_source/v2\0')
    for label, relative in [*e4.V1_SOURCES, *((p, p) for p in e4.V2_SOURCES)]:
        active = transition._live_source_bytes(ROOT, relative).replace(b'\r\n', b'\n')
        prior = transition._phase0c_feedback_publication_prior_bytes(ROOT, relative, active)
        digest.update(label.encode() + b'\0' + hashlib.sha256(prior).digest())
    assert digest.hexdigest() == spec['previous_e4_v2_digest']
    manifest = tmp_path / transition.PHASE0C_FEEDBACK_PUBLICATION_MANIFEST
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes((ROOT / transition.PHASE0C_FEEDBACK_PUBLICATION_MANIFEST).read_bytes())
    from _capacity_receipt_chain import pinned_bytes, peel_standard_source
    for relative, row in spec['sources'].items():
        # Live bytes as of this corrective: later standard successors are peeled digest-exactly.
        active = peel_standard_source(ROOT, relative, pinned_bytes(ROOT / relative).replace(b'\r\n', b'\n'))
        prior = (ROOT / row['archive']).read_bytes().replace(b'\r\n', b'\n')
        assert transition._phase0c_feedback_publication_prior_bytes(ROOT, relative, active) == prior
        assert transition._phase0c_feedback_publication_prior_bytes(ROOT, relative, active + b' ') == active + b' '
        archive = tmp_path / row['archive']
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(prior + b' ')
        with pytest.raises(ValueError, match='BINDING_INVALID'):
            transition._phase0c_feedback_publication_prior_bytes(tmp_path, relative, active)
    tree = ast.parse((ROOT / 'tools/verify_retention_reader_transition.py').read_text(encoding='utf-8'))
    for node in tree.body:
        if (isinstance(node, ast.FunctionDef) and node.name.endswith('_prior_bytes')
                and node.name not in {'_phase0c_feedback_publication_prior_bytes', '_l8_structure_setup_prior_bytes'}
                and [a.arg for a in node.args.args] == ['root', 'relative', 'active']):
            assert '_phase0c_feedback_publication_prior_bytes' in ast.unparse(node.body[0])


def test_corrective_conserves_predecessor_and_all_bounds():
    from _capacity_receipt_chain import pinned_bytes, peel_standard_source, peel_standard_successors
    receipt = peel_standard_successors(json.loads((ROOT / 'config/owner_daily_capacity_qualification.json').read_bytes()))
    before_bytes = (ROOT / 'tests/fixtures/phase0c_feedback_publication_v1_sources/owner_daily_capacity_qualification.json.txt').read_bytes()
    before = json.loads(before_bytes)
    prior = copy.deepcopy(receipt)
    correction = prior.pop('phase0c_feedback_publication_corrective')
    assert list(receipt)[-1] == 'phase0c_feedback_publication_corrective'
    assert correction['predecessor_corrective'] == 'phase0b_sparse_iid_corrective'
    assert correction['predecessor_receipt_sha256_lf'] == sha(before_bytes)
    prior['source_sha256'].update(correction['prior_source_sha256_lf'])
    for name in correction['added_source_paths']:
        del prior['source_sha256'][name]
    assert prior == before
    for name, digest in {**correction['active_source_sha256_lf'], **correction['added_source_sha256_lf']}.items():
        live = peel_standard_source(ROOT, name, pinned_bytes(ROOT / name).replace(b'\r\n', b'\n'))
        assert receipt['source_sha256'][name] == digest == sha(live)
    assert correction['new_capacity_measurement'] is correction['whole_daily_requalification'] is False
    assert correction['release_authority'] == 'NOT_GRANTED'
