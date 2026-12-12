"""Recovery boundaries and verified publication for bounded Daily optimization."""
import hashlib
import json
from pathlib import Path

import pytest

from tools import run_market_wide_current_liquidity_research as liquidity
from stocklookup_core.research import thesis_evidence_production as thesis


def setup_liquidity(tmp_path, monkeypatch):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({"snapshot_identity": "routing:v1", "records": {
        f"A{i:03d}": {} for i in range(205)}}))
    monkeypatch.setattr(liquidity.dnse_secrets_env, "ensure_credentials_loaded", lambda: None)
    monkeypatch.setattr(liquidity, "credentials_for_request", lambda: ("fixture", "fixture"))
    calls = []
    def one(ticker, *_):
        calls.append(ticker)
        return ticker, {"ok": False, "body": None}, {"ok": False, "body": None}
    monkeypatch.setattr(liquidity, "_one", one)
    return snapshot, calls


def test_single_worker_has_identical_batches_and_consolidated_bytes(tmp_path, monkeypatch):
    snapshot, calls = setup_liquidity(tmp_path, monkeypatch)
    baseline, candidate = tmp_path / "baseline", tmp_path / "candidate"
    for i in range(3):
        liquidity.batch(snapshot, baseline, i, 100, "2026-12-11", 2)
    liquidity.consolidate(snapshot, baseline, "2026-12-11")
    loaded = []
    original = liquidity._load
    def load(path):
        loaded.append(path)
        return original(path)
    monkeypatch.setattr(liquidity, "_load", load)
    liquidity.all_batches(snapshot, candidate, 100, "2026-12-11", 2)
    assert loaded == [snapshot]
    assert len(calls) == 410
    assert {p.relative_to(baseline): p.read_bytes() for p in baseline.rglob("*.json")} == {
        p.relative_to(candidate): p.read_bytes() for p in candidate.rglob("*.json")}


def test_batch_failure_retains_checkpoint_and_resume_skips_completed_requests(tmp_path, monkeypatch):
    snapshot, calls = setup_liquidity(tmp_path, monkeypatch)
    out = tmp_path / "out"
    original = liquidity._one
    def failing(ticker, *args):
        if ticker == "A100":
            raise RuntimeError("fixture batch failure")
        return original(ticker, *args)
    monkeypatch.setattr(liquidity, "_one", failing)
    with pytest.raises(RuntimeError, match="fixture batch failure"):
        liquidity.all_batches(snapshot, out, 100, "2026-12-11", 1)
    checkpoint = (out / "batches/batch-000.json").read_bytes()
    assert not (out / "batches/batch-001.json").exists()
    assert not (out / "market_wide_current_liquidity_research_artifact.json").exists()
    calls.clear()
    monkeypatch.setattr(liquidity, "_one", original)
    liquidity.all_batches(snapshot, out, 100, "2026-12-11", 2)
    assert (out / "batches/batch-000.json").read_bytes() == checkpoint
    assert len(calls) == 105 and all(t >= "A100" for t in calls)
    with pytest.raises(ValueError, match="BATCH_PATH_CONFLICT"):
        liquidity.all_batches(snapshot, out, 100, "2026-12-12", 2)


def test_environment_only_credentials_survive_batch_cleanup_without_reloading(tmp_path, monkeypatch):
    snapshot, calls = setup_liquidity(tmp_path, monkeypatch)
    credentials_read = []
    def credentials():
        credentials_read.append(True)
        assert len(credentials_read) == 1
        return ("ephemeral-fixture", "ephemeral-fixture")
    monkeypatch.setattr(liquidity, "credentials_for_request", credentials)
    liquidity.all_batches(snapshot, tmp_path / "out", 100, "2026-12-11", 2)
    assert len(calls) == 205 and credentials_read == [True]


@pytest.mark.parametrize("valid", [True, False])
def test_technical_quarantine_publishes_only_after_complete_source_verification(tmp_path, monkeypatch, valid):
    import stocklookup_core.tactical.contextual_technical_dispatch as dispatch
    path = tmp_path / "technical.json"
    path.write_text("{}")
    finished = False
    rows = {t: {"contract_version": dispatch.V2, "as_of_session": "2026-12-11",
                "knowledge_cutoff": "2026-12-11T16:00:00+07:00", "artifact_identity": t}
            for t in ("AAA", "BBB")}
    def stream(path, *, excluded, on_record):
        nonlocal finished
        for ticker, context in rows.items():
            on_record(ticker, {"contextual_technical": context})
        finished = True
        return {"session": "2026-12-11", "artifact_sha256": "proof", "artifact_identity": "source"}, (
            "proof" if valid else "tampered"), 2
    monkeypatch.setattr(thesis, "stream_artifact", stream)
    monkeypatch.setattr(dispatch, "verify_context", lambda *args, **kwargs: None)
    seen = []
    def put(kind, ticker, context):
        assert finished
        seen.append((kind, ticker, context))
    digest = hashlib.sha256()
    result = thesis.stage_qualified_v2_technical(path, "2026-12-11", put, digest, tmp_path)
    assert result["status"] == ("ADOPTED" if valid else "NOT_ADOPTED")
    assert seen == ([("technical", t, c) for t, c in rows.items()] if valid else [])
