"""Phase 0-D: the evaluated valuation context copy shares the primary only when byte-identical."""
import os
from pathlib import Path

import pytest

import stocklookup_core.decision.canonical_current_product_projections as projections

SESSION = "2026-12-04"
NAME = "current_research_valuation_context_artifact.json"
GRAPH = {
    "schema": "evaluated_valuation/v1",
    "session": SESSION,
    "records": {"HPG": {"pe": 12.5, "note": "giá"}, "POW": {"pe": None}},
}


def _legacy_bytes(tmp_path: Path, graph) -> bytes:
    target = tmp_path / "legacy" / NAME
    target.parent.mkdir(parents=True)
    projections._write_workspace_json(target, graph, validation_record_tickers=())
    return target.read_bytes()


def _primary(root: Path, data: bytes) -> Path:
    path = root / "operations-review" / f"financial-analysis-product-v2-{SESSION.replace('-', '')}" / NAME
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    return path


def _target(root: Path) -> Path:
    path = root / "operations-review" / "daily-research-session-operations-v1" / SESSION / "abc" / NAME
    path.parent.mkdir(parents=True)
    return path


def test_identical_primary_is_shared_with_same_path_and_bytes(tmp_path):
    expected = _legacy_bytes(tmp_path, GRAPH)
    primary = _primary(tmp_path, expected)
    target = _target(tmp_path)
    assert projections._evaluated_valuation_primary(tmp_path, SESSION) == primary
    status = projections._write_evaluated_valuation_copy(target, GRAPH, primary=primary)
    assert status == "SHARED_IDENTICAL_PRIMARY"
    assert os.path.samefile(primary, target)
    assert target.read_bytes() == primary.read_bytes() == expected
    assert not [p for p in target.parent.iterdir() if p.name.startswith(".")]


def test_different_primary_bytes_write_an_independent_legacy_copy(tmp_path):
    expected = _legacy_bytes(tmp_path, GRAPH)
    primary = _primary(tmp_path, expected.replace(b"12.5", b"13.5"))
    target = _target(tmp_path)
    assert projections._write_evaluated_valuation_copy(target, GRAPH, primary=primary) == "WRITTEN_INDEPENDENT"
    assert not os.path.samefile(primary, target)
    assert target.read_bytes() == expected


def test_missing_primary_writes_the_legacy_bytes(tmp_path):
    expected = _legacy_bytes(tmp_path, GRAPH)
    target = _target(tmp_path)
    missing = projections._evaluated_valuation_primary(tmp_path, SESSION)
    assert not missing.exists()
    assert projections._write_evaluated_valuation_copy(target, GRAPH, primary=missing) == "WRITTEN_INDEPENDENT"
    assert target.read_bytes() == expected


def test_existing_target_is_replaced_independently_and_primary_untouched(tmp_path):
    expected = _legacy_bytes(tmp_path, GRAPH)
    primary = _primary(tmp_path, expected)
    target = _target(tmp_path)
    target.write_bytes(b"{}\n")
    assert projections._write_evaluated_valuation_copy(target, GRAPH, primary=primary) == "WRITTEN_INDEPENDENT"
    assert target.read_bytes() == expected
    assert not os.path.samefile(primary, target)
    assert primary.read_bytes() == expected


def test_rerun_after_sharing_never_mutates_primary(tmp_path):
    expected = _legacy_bytes(tmp_path, GRAPH)
    primary = _primary(tmp_path, expected)
    target = _target(tmp_path)
    projections._write_evaluated_valuation_copy(target, GRAPH, primary=primary)
    changed = {**GRAPH, "records": {"HPG": {"pe": 99.0}}}
    assert projections._write_evaluated_valuation_copy(target, changed, primary=primary) == "WRITTEN_INDEPENDENT"
    assert primary.read_bytes() == expected
    assert target.read_bytes() == _legacy_bytes(tmp_path / "again", changed)


def test_link_failure_falls_back_to_independent_copy(tmp_path, monkeypatch):
    expected = _legacy_bytes(tmp_path, GRAPH)
    primary = _primary(tmp_path, expected)
    target = _target(tmp_path)

    def refuse(*_args, **_kwargs):
        raise OSError("link refused")

    monkeypatch.setattr(projections.os, "link", refuse)
    assert projections._write_evaluated_valuation_copy(target, GRAPH, primary=primary) == "WRITTEN_INDEPENDENT"
    assert target.read_bytes() == expected


def test_identity_mismatch_after_link_removes_link_and_falls_back(tmp_path, monkeypatch):
    expected = _legacy_bytes(tmp_path, GRAPH)
    primary = _primary(tmp_path, expected)
    target = _target(tmp_path)
    real = projections._sha256_file
    calls = {"n": 0}

    def flaky(path):
        calls["n"] += 1
        return "0" * 64 if calls["n"] == 3 else real(path)

    monkeypatch.setattr(projections, "_sha256_file", flaky)
    assert projections._write_evaluated_valuation_copy(target, GRAPH, primary=primary) == "WRITTEN_INDEPENDENT"
    assert not os.path.samefile(primary, target)
    assert target.read_bytes() == expected


def test_invalid_graph_is_still_refused(tmp_path):
    with pytest.raises(ValueError):
        projections._write_evaluated_valuation_copy(tmp_path / NAME, {"x": float("nan")}, primary=None)
