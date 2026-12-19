"""The projection reuse boundary is strictly narrower than evaluation or publication."""
import hashlib
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import prospective_feedback_streaming as streaming
from stocklookup_core.evidence.feedback_publication import open_feedback
from tools.verify_retention_reader_transition import peel_standard_source
from test_prospective_feedback_streaming import _build, _corpus, _legacy_artifact, TICKERS


def test_projection_pin_matches_only_the_qualified_sources():
    current = streaming._projection_code_digest()
    root = Path(__file__).resolve().parents[1]
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    observer, venue = receipt["observer_bounds_corrective"], receipt["venue_transfer_corrective"]
    assert current == venue["evaluator_projection_sha256_lf"]
    assert streaming._compatible_projections(current) == (
        observer["evaluator_projection_sha256_lf"], streaming._POST_MOVE, streaming._PRE_MOVE)
    assert streaming._compatible_projections(observer["evaluator_projection_sha256_lf"]) == (
        streaming._POST_MOVE, streaming._PRE_MOVE)
    assert not streaming._compatible_projections("0" * 64)
    names = ("prospective_decision_outcome_feedback", "integrated_decision_prospective_feedback", "prospective_feedback_streaming")
    for after, expected in (("observer_bounds_corrective", observer["evaluator_projection_sha256_lf"]),
                            ("macro_b5_session_corrective", streaming._POST_MOVE)):
        # Each pinned step's projection digest is reproduced from the exact archived bytes.
        before = hashlib.sha256()
        for name in names:
            source = f"stocklookup_core/decision/{name}.py"
            data = peel_standard_source(root, source, (root / source).read_bytes(), after=after)
            before.update(hashlib.sha256(data.replace(b"\r\n", b"\n")).digest())
        assert before.hexdigest() == expected


@pytest.mark.parametrize("prior", [streaming._POST_MOVE, streaming._PRE_MOVE])
@pytest.mark.parametrize("damage", [None, "bytes", "binding"])
def test_only_verified_inputs_reused_with_complete_ordered_outcomes(tmp_path, monkeypatch, prior, damage):
    root, state = tmp_path / "sources", tmp_path / "derived"
    sessions = _corpus(root, legacy=1, modern=6)
    expected = _legacy_artifact(root)
    with monkeypatch.context() as old:
        old.setattr(streaming, "_projection_code_digest", lambda: prior)
        streaming.seed_feedback_state(root, state)
    indexes = sorted((state / streaming.EVALUATOR_INPUT_DIR).glob("*/*.index.json"))
    assert len(indexes) == 6
    if damage == "bytes":
        data = indexes[0].with_name(prior + ".jsonl")
        data.write_bytes(data.read_bytes()[:-2])
    if damage == "binding":
        meta = json.loads(indexes[0].read_bytes())
        meta["source_sha256"] = "0" * 64
        indexes[0].write_text(json.dumps(meta))
    output = tmp_path / "consumer" / sessions[-1] / "feedback.json"
    result = _build(root, output, state, incremental_publication=True)
    assert result["metrics"]["sidecar_compatible_hits"] == 6 - bool(damage)
    assert result["record_count"] == len(sessions) * len(TICKERS)
    reader = open_feedback(output)
    try:
        reader.verify()
        actual = json.loads(b"".join(reader.iter_canonical_bytes()))
    finally:
        reader.store.close()
    assert actual == expected
    assert result["artifact_identity"] == expected["artifact_identity"]
    assert _build(root, output, state, incremental_publication=True)["outcome"] == "ALREADY_COMPLETE"
    assert not (root / "operations-review/prospective-feedback-objects-v1").exists()


def test_origination_cache_requires_exact_positive_key_and_code(tmp_path, monkeypatch):
    cache = streaming._ReuseProofCache(tmp_path, {})
    key = {"contract": "original_t0_reuse_record_proof/v1", "snapshot_raw_sha256": "ab" * 32,
           "index_sha256": "cd" * 32, "decision_count": 123}
    good = {"verified_record_count": 123}
    prior = cache._path(key, code=streaming._B5_FEEDBACK_CODE)
    prior.parent.mkdir(parents=True)
    for wrong in [{"key": key, "result": {"verified_record_count": 122}},
                  {"key": {**key, "decision_count": 122}, "result": good}]:
        prior.write_text(json.dumps(wrong))
        assert cache.get(key) is None
    prior.write_text(json.dumps({"key": key, "result": good}))
    assert cache.get(key) == good
    assert cache.get({**key, "index_sha256": "ac" * 32}) is None
    monkeypatch.setattr(streaming, "code_digest", lambda: "0" * 64)
    assert cache.get(key) is None
    assert cache.metrics["t0_compatible_proof_hits"] == 1


def test_b5_proof_source_transition_preserves_the_entire_verifier():
    root = Path(__file__).resolve().parents[1]
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    step, venue = receipt["observer_bounds_corrective"], receipt["venue_transfer_corrective"]
    assert streaming.code_digest() == venue["feedback_code_sha256_lf"]
    assert streaming._compatible_proof_codes(venue["feedback_code_sha256_lf"]) == (
        step["feedback_code_sha256_lf"], streaming._B5_FEEDBACK_CODE)
    assert streaming._compatible_proof_codes(step["feedback_code_sha256_lf"]) == (streaming._B5_FEEDBACK_CODE,)
    for after, expected in (("observer_bounds_corrective", step["feedback_code_sha256_lf"]),
                            ("macro_b5_session_corrective", streaming._B5_FEEDBACK_CODE)):
        before = hashlib.sha256()
        for module in streaming.source_verifier.FEEDBACK_MODULES:
            name = module.rsplit(".", 1)[-1]
            source = module.replace(".", "/") + ".py"
            data = peel_standard_source(root, source, (root / source).read_bytes(), after=after)
            before.update(name.encode() + b"\0" + hashlib.sha256(data.replace(b"\r\n", b"\n")).digest())
        assert before.hexdigest() == expected
    # Observer changed only the streaming module among the feedback code units.
    assert {m.replace(".", "/") + ".py" for m in streaming.source_verifier.FEEDBACK_MODULES} & set(step["prior_source_sha256_lf"]) == {
        "stocklookup_core/decision/prospective_feedback_streaming.py"}


def test_compatible_projection_cannot_repeat_a_ticker_even_with_matching_file_hash(tmp_path, monkeypatch):
    root, state = tmp_path / "sources", tmp_path / "derived"
    sessions = _corpus(root, legacy=1, modern=2)
    prior = streaming._POST_MOVE
    with monkeypatch.context() as old:
        old.setattr(streaming, "_projection_code_digest", lambda: prior)
        streaming.seed_feedback_state(root, state)
    index = next((state / streaming.EVALUATOR_INPUT_DIR).glob("*/*.index.json"))
    data = index.with_name(prior + ".jsonl")
    lines = data.read_bytes().splitlines(keepends=True)
    lines[1] = lines[0]
    payload = b"".join(lines)
    data.write_bytes(payload)
    meta = json.loads(index.read_bytes())
    meta.update(sha256=hashlib.sha256(payload).hexdigest(), bytes=len(payload))
    index.write_text(json.dumps(meta))
    output = tmp_path / "consumer" / sessions[-1] / "feedback.json"
    with pytest.raises(streaming.FeedbackStreamError, match="FEEDBACK_EVALUATOR_INPUT_INTEGRITY"):
        _build(root, output, state, incremental_publication=True)
    assert not output.exists()
