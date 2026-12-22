"""Equality and edge-case tests for the optimized T0 snapshot stream verifier.

Compares ``source_verifier_receipts._verify_snapshot_stream`` directly against the
original ``bounded_artifact_stream.stream_artifact`` + ``on_record`` reference oracle.
"""
from __future__ import annotations

import gc
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

import pytest

import stocklookup_core.evidence.bounded_artifact_stream as bas
import stocklookup_core.evidence.prospective_decision_retention as retention
import stocklookup_core.decision.prospective_feedback_streaming as streaming  # binds _retention/_streaming runtime
from stocklookup_core.evidence import source_verifier_receipts as receipts


def _reference_verify_snapshot_stream(path: Path) -> dict[str, Any]:
    """Original pre-optimization ``_verify_snapshot_stream`` implementation as oracle."""
    state = {"valid": True, "reason": None}
    t0_candidates: dict[str, Any] = {}

    def on_record(ticker, row):
        if not state["valid"]:
            return
        if not isinstance(row, Mapping) or row.get("ticker") != ticker:
            state.update(valid=False, reason="RECORD_TICKER_MISMATCH")
            return
        body = {k: v for k, v in row.items() if k != "prospective_snapshot_record_identity"}
        if row.get("prospective_snapshot_record_identity") != retention.RECORD_PREFIX + hashlib.sha256(bas.canonical_bytes(body)).hexdigest():
            state.update(valid=False, reason="RECORD_IDENTITY_MISMATCH")
            return
        observation = row.get("t0_close_observation")
        if isinstance(observation, Mapping):
            t0_candidates[ticker] = dict(observation)

    metadata, digest, count = bas.stream_artifact(path, excluded={"snapshot_identity"}, on_record=on_record)
    if metadata.get("snapshot_identity") != retention.SNAPSHOT_PREFIX + digest:
        state.update(valid=False, reason="SNAPSHOT_IDENTITY_MISMATCH")
    if metadata.get("contract_version") != retention.CONTRACT_VERSION:
        state.update(valid=False, reason="SNAPSHOT_CONTRACT_MISMATCH")
    session = metadata.get("session")
    t0_prices = {t: row for t, row in t0_candidates.items() if isinstance(session, str) and row.get("session") == session}
    return {"header": metadata, "record_count": count, "valid": state["valid"], "reason": state["reason"], "t0_prices": t0_prices}


def _sealed_record(ticker: str, session: str, close: float, *, extra: dict[str, Any] | None = None, obs_session: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "decision_session": session,
        "integrated_decision_at_t0": {
            "nested": {"z": [1, 2.5, None, True, False], "a": "Việt Nam ế ộ ủ 日 🚀 \u2028 \" \\ \n\t\x01"},
            "numbers": {"tiny": 1e-7, "neg": -1.234e-12, "sum": 0.1 + 0.2, "big": 10**30, "int": 12345},
        },
        "t0_close_observation": {"session": obs_session or session, "close": close, "provider": "DNSE"},
        "ticker": ticker,
    }
    if extra:
        body.update(extra)
    digest = hashlib.sha256(bas.canonical_bytes(body)).hexdigest()
    body["prospective_snapshot_record_identity"] = retention.RECORD_PREFIX + digest
    return body


def _sealed_snapshot(records: dict[str, Any], *, session: str = "2026-10-05", contract_version: str = retention.CONTRACT_VERSION) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "contract_version": contract_version,
        "decision_count": len(records),
        "records": records,
        "session": session,
    }
    digest = hashlib.sha256(bas.canonical_bytes(payload)).hexdigest()
    payload["snapshot_identity"] = retention.SNAPSHOT_PREFIX + digest
    return payload


def _assert_equal_to_oracle(path: Path, **verify_kwargs) -> dict[str, Any]:
    expected = _reference_verify_snapshot_stream(path)
    actual = receipts._verify_snapshot_stream(path, **verify_kwargs)
    assert actual == expected
    assert bas.canonical_bytes(actual) == bas.canonical_bytes(expected)
    return actual


@pytest.mark.parametrize("layout", ["crlf_pretty", "lf_pretty", "compact"])
def test_valid_snapshot_equality_across_layouts_and_unicode(tmp_path: Path, layout: str):
    snap = _sealed_snapshot({
        "A32": _sealed_record("A32", "2026-10-05", 32.5),
        "FPT": _sealed_record("FPT", "2026-10-05", 131.0, extra={"a_before": "first", "z_after": "last"}),
        "VNM": _sealed_record("VNM", "2026-10-05", 66.2, obs_session="2026-10-04"),  # mismatched obs session filtered out
    })
    path = tmp_path / f"snap_{layout}.json"
    if layout == "compact":
        raw = json.dumps(snap, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    else:
        text = json.dumps(snap, ensure_ascii=False, sort_keys=True, indent=2)
        if layout == "crlf_pretty":
            text = text.replace("\n", "\r\n")
        raw = text.encode("utf-8")
    path.write_bytes(raw)

    result = _assert_equal_to_oracle(path)
    assert result["valid"] is True
    assert result["reason"] is None
    assert result["record_count"] == 3
    assert set(result["t0_prices"]) == {"A32", "FPT"}


@pytest.mark.parametrize("chunk_size", [1, 3, 5, 13, 64])
def test_small_chunk_boundaries_split_utf8_and_numbers_identically(tmp_path: Path, chunk_size: int):
    snap = _sealed_snapshot({
        "AAA": _sealed_record("AAA", "2026-10-05", 12345.6789, extra={"unicode_key": "Tiếng Việt 🚀 日\u2028"}),
        "BBB": _sealed_record("BBB", "2026-10-05", -1.234e-12),
    })
    path = tmp_path / f"chunk_{chunk_size}.json"
    path.write_bytes(json.dumps(snap, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8"))
    result = _assert_equal_to_oracle(path, _read_chunk=chunk_size, _low_water=chunk_size)
    assert result["valid"] is True


def test_record_identity_key_positions_first_last_and_missing(tmp_path: Path):
    # First key in sorted order: keys after "prospective_snapshot_record_identity"
    rec_first = {"ticker": "AAA", "z_payload": {"v": 1}}
    rec_first["prospective_snapshot_record_identity"] = (
        retention.RECORD_PREFIX + hashlib.sha256(bas.canonical_bytes(rec_first)).hexdigest()
    )
    # Last key in sorted order: all other keys sort before "prospective_snapshot_record_identity"
    # Note: "ticker" > "prospective_snapshot_record_identity", so put identity as the only non-ticker check via tamper.
    rec_only_before = {"a_field": 1, "b_field": 2}
    rec_only_before["prospective_snapshot_record_identity"] = (
        retention.RECORD_PREFIX + hashlib.sha256(bas.canonical_bytes(rec_only_before)).hexdigest()
    )
    # Missing identity key
    rec_missing = {"a": 1, "ticker": "CCC"}

    for name, records in (
        ("identity_first", {"AAA": rec_first}),
        ("identity_last_ticker_mismatch", {"BBB": rec_only_before}),
        ("identity_missing", {"CCC": rec_missing}),
    ):
        path = tmp_path / f"{name}.json"
        snap = _sealed_snapshot(records)
        path.write_text(json.dumps(snap, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        _assert_equal_to_oracle(path)


def test_unsorted_nested_keys_inside_record_canonicalize_identically(tmp_path: Path):
    rec = _sealed_record("FPT", "2026-10-05", 100.0)
    snap = _sealed_snapshot({"FPT": rec})
    # Write root and records in sorted order, but scramble nested dict insertion order inside FPT
    unsorted_nested = {"z": 2, "a": 1, "m": {"y": 10, "b": 20}}
    rec["integrated_decision_at_t0"] = unsorted_nested
    body = {k: v for k, v in rec.items() if k != "prospective_snapshot_record_identity"}
    rec["prospective_snapshot_record_identity"] = retention.RECORD_PREFIX + hashlib.sha256(bas.canonical_bytes(body)).hexdigest()
    snap = _sealed_snapshot({"FPT": rec})
    # Manually emit root/records sorted while preserving unsorted nested keys
    ordered_root = {k: snap[k] for k in sorted(snap)}
    path = tmp_path / "unsorted_nested.json"
    path.write_text(json.dumps(ordered_root, ensure_ascii=False, sort_keys=False), encoding="utf-8")
    result = _assert_equal_to_oracle(path)
    assert result["valid"] is True


def test_tamper_modes_and_reason_precedence_match_oracle(tmp_path: Path):
    # 1. RECORD_TICKER_MISMATCH on valid snapshot identity
    r_bad_ticker = _sealed_record("WRONG", "2026-10-05", 10.0)
    p1 = tmp_path / "bad_ticker.json"
    p1.write_text(json.dumps(_sealed_snapshot({"AAA": r_bad_ticker}), sort_keys=True), encoding="utf-8")
    assert _assert_equal_to_oracle(p1)["reason"] == "RECORD_TICKER_MISMATCH"

    # 2. Non-dict record value
    p2 = tmp_path / "non_dict_record.json"
    p2.write_text(json.dumps(_sealed_snapshot({"AAA": ["not", "a", "dict"]}), sort_keys=True), encoding="utf-8")
    assert _assert_equal_to_oracle(p2)["reason"] == "RECORD_TICKER_MISMATCH"

    # 3. RECORD_IDENTITY_MISMATCH on valid snapshot identity, preceded & followed by valid records
    r_ok1 = _sealed_record("AAA", "2026-10-05", 10.0)
    r_bad = _sealed_record("BBB", "2026-10-05", 20.0)
    r_bad["prospective_snapshot_record_identity"] = retention.RECORD_PREFIX + "0" * 64
    r_ok2 = _sealed_record("CCC", "2026-10-05", 30.0)
    p3 = tmp_path / "mid_record_tamper.json"
    p3.write_text(json.dumps(_sealed_snapshot({"AAA": r_ok1, "BBB": r_bad, "CCC": r_ok2}), sort_keys=True), encoding="utf-8")
    res3 = _assert_equal_to_oracle(p3)
    assert res3["valid"] is False and res3["reason"] == "RECORD_IDENTITY_MISMATCH"
    assert set(res3["t0_prices"]) == {"AAA"}

    # 4. RECORD_IDENTITY_MISMATCH + SNAPSHOT_IDENTITY_MISMATCH -> SNAPSHOT_IDENTITY_MISMATCH wins
    snap4 = _sealed_snapshot({"AAA": r_ok1, "BBB": r_bad})
    snap4["snapshot_identity"] = retention.SNAPSHOT_PREFIX + "f" * 64
    p4 = tmp_path / "both_bad.json"
    p4.write_text(json.dumps(snap4, sort_keys=True), encoding="utf-8")
    assert _assert_equal_to_oracle(p4)["reason"] == "SNAPSHOT_IDENTITY_MISMATCH"

    # 5. Wrong contract_version overrides SNAPSHOT_IDENTITY_MISMATCH
    snap5 = _sealed_snapshot({"AAA": r_ok1}, contract_version="other/v0")
    snap5["snapshot_identity"] = retention.SNAPSHOT_PREFIX + "f" * 64
    p5 = tmp_path / "bad_contract.json"
    p5.write_text(json.dumps(snap5, sort_keys=True), encoding="utf-8")
    assert _assert_equal_to_oracle(p5)["reason"] == "SNAPSHOT_CONTRACT_MISMATCH"

    # 6. Empty records and empty root
    p6 = tmp_path / "empty_records.json"
    p6.write_text(json.dumps(_sealed_snapshot({}), sort_keys=True), encoding="utf-8")
    assert _assert_equal_to_oracle(p6)["valid"] is True

    p7 = tmp_path / "empty_root.json"
    p7.write_text("{}", encoding="utf-8")
    assert _assert_equal_to_oracle(p7)["reason"] == "SNAPSHOT_CONTRACT_MISMATCH"


@pytest.mark.parametrize(
    "payload,expected_match",
    [
        ('{"b": 1, "a": 2}', "ACCEPTANCE_OBJECT_NOT_SORTED_UNIQUE"),
        ('{"a": 1, "a": 2}', "ACCEPTANCE_OBJECT_NOT_SORTED_UNIQUE"),
        ('{"records": {"BBB": {}, "AAA": {}}}', "ACCEPTANCE_OBJECT_NOT_SORTED_UNIQUE"),
        ('{"records": {"AAA": {}, "AAA": {}}}', "ACCEPTANCE_OBJECT_NOT_SORTED_UNIQUE"),
        ('{"records": {}} {}', "ACCEPTANCE_TRAILING_JSON"),
        ('{"records": []} ', "ACCEPTANCE_JSON_SYNTAX"),
        ('{"a": NaN, "records": {}}', "Out of range float"),
        ('{"records": {"AAA": {"ticker": "AAA", "v": Infinity}}}', "Out of range float"),
        ('{"records": {"AAA": {"ticker": "WRONG"}, "BBB": {"ticker": "BBB", "v": NaN}}}', "Out of range float"),
    ],
)
def test_strict_json_rejections_match_oracle(tmp_path: Path, payload: str, expected_match: str):
    path = tmp_path / "invalid.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(ValueError, match=expected_match):
        _reference_verify_snapshot_stream(path)
    with pytest.raises(ValueError, match=expected_match):
        receipts._verify_snapshot_stream(path)


def test_truncated_json_and_invalid_utf8_rejections_match_oracle(tmp_path: Path):
    trunc = tmp_path / "trunc.json"
    trunc.write_text('{"records": {"AAA": {"ticker": "AAA"', encoding="utf-8")
    with pytest.raises(ValueError):
        _reference_verify_snapshot_stream(trunc)
    with pytest.raises(ValueError):
        receipts._verify_snapshot_stream(trunc)

    bad_utf8 = tmp_path / "bad_utf8.json"
    bad_utf8.write_bytes(b'{"records": {"AAA": "\xff\xfe"}}')
    with pytest.raises(UnicodeError):
        _reference_verify_snapshot_stream(bad_utf8)
    with pytest.raises(UnicodeError):
        receipts._verify_snapshot_stream(bad_utf8)


def test_member_limit_enforced_per_member_not_whole_file(tmp_path: Path):
    oversized = tmp_path / "oversized.json"
    oversized.write_text('{"records": {"AAA": "' + "x" * 500 + '"}}', encoding="utf-8")
    with pytest.raises(ValueError, match="ACCEPTANCE_JSON_MEMBER_LIMIT"):
        receipts._verify_snapshot_stream(oversized, _limit=200, _read_chunk=64)

    # Multiple small records whose combined size exceeds _limit still succeed.
    records = {f"T{i:02d}": _sealed_record(f"T{i:02d}", "2026-10-05", float(i)) for i in range(6)}
    snap = _sealed_snapshot(records)
    multi = tmp_path / "multi.json"
    raw = json.dumps(snap, ensure_ascii=False, sort_keys=True)
    multi.write_text(raw, encoding="utf-8")
    single_max = max(len(json.dumps(v, ensure_ascii=False, sort_keys=True)) for v in records.values())
    assert len(raw) > single_max + 200
    result = _assert_equal_to_oracle(multi, _limit=single_max + 200, _read_chunk=256)
    assert result["valid"] is True and result["record_count"] == 6


def test_gc_state_preserved_on_success_and_error(tmp_path: Path):
    snap = _sealed_snapshot({"AAA": _sealed_record("AAA", "2026-10-05", 10.0)})
    good = tmp_path / "good.json"
    good.write_text(json.dumps(snap, sort_keys=True), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text('{"b": 1, "a": 2}', encoding="utf-8")

    assert gc.isenabled() is True
    receipts._verify_snapshot_stream(good)
    assert gc.isenabled() is True

    with pytest.raises(ValueError):
        receipts._verify_snapshot_stream(bad)
    assert gc.isenabled() is True

    gc.disable()
    try:
        receipts._verify_snapshot_stream(good)
        assert gc.isenabled() is False
    finally:
        gc.enable()


def test_digest_scope_for_exact_session_path(tmp_path, monkeypatch):
    from stocklookup_core.evidence import source_verifier
    from stocklookup_core.evidence.exact_session_snapshot_path import exact_session_snapshot_path
    from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths
    from stocklookup_core.decision import daily_session_level2_package as level2

    for session in ('2026-12-22', '20261222', ''):
        expected = exact_session_snapshot_path(tmp_path, session)
        assert level2.session_artifact_paths(tmp_path, session)['exact_session_snapshot'] == expected
        assert fixed_session_artifact_paths(tmp_path, session)['exact_session_snapshot'] == expected

    original_path = source_verifier.unit_path
    engine = 'stocklookup_core.decision.daily_session_level2_package'
    locator = 'stocklookup_core.evidence.exact_session_snapshot_path'
    reader = 'stocklookup_core.evidence.prospective_decision_retention'
    copies = {}
    for name in (engine, locator, reader):
        copies[name] = tmp_path / original_path(name).name
        copies[name].write_bytes(original_path(name).read_bytes())
    monkeypatch.setattr(source_verifier, 'unit_path', lambda name: copies.get(name, original_path(name)))

    def digests():
        source_verifier.reset_verification_code_digest()
        return streaming.code_digest(), source_verifier.verification_code_digest()

    try:
        before = digests()
        engine_bytes = copies[engine].read_bytes()
        changed = engine_bytes.replace(b'def _emit_progress(', b'def _changed_emit_progress(')
        assert changed != engine_bytes
        copies[engine].write_bytes(changed)
        assert digests() == before
        copies[locator].write_bytes(copies[locator].read_bytes().replace(b'p3f9b_mva_exact_session_snapshot.json', b'changed.json'))
        after_path = digests()
        assert after_path[0] != before[0]
        assert after_path[1] == before[1]
        copies[reader].write_bytes(copies[reader].read_bytes().replace(b'def validate_snapshot(', b'def changed_validate_snapshot('))
        after_reader = digests()
        assert all(a != b for a, b in zip(after_reader, after_path))
    finally:
        source_verifier.reset_verification_code_digest()
