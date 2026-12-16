"""Lossless IID record references and bounded replay, including historical evidence."""
import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.evidence import iid_record_references as codec
from stocklookup_core.decision import integrated_investment_decision_product as iid
from tools.measure_sparse_iid import measure


def historical_record():
    intrinsic = {"state": "BLOCKED", "methods": {"FCFF": {"readiness": "BLOCKED",
                 "reason_codes": ["MISSING_WACC", "UNKNOWN_CURRENCY"], "value": None}},
                 "identity": "sealed", "cutoff": "2026-12-04", "rights": "PRIVATE_ONLY"}
    divergence = {"assessment": "UNKNOWN", "reason_codes": ["NO_BALANCE_SHEET"], "value": None}
    record = {"ticker": "AAA", "as_of_session": "2026-12-04", "decision_identity": "unchanged",
              "intrinsic_scenario_valuation": intrinsic, "valuation_balance_sheet_divergence": divergence}
    context = {"intrinsic_scenario_valuation": copy.deepcopy(intrinsic),
               "balance_sheet_divergence": copy.deepcopy(divergence), "state": "UNKNOWN"}
    record["evidence_axes"] = {"VALUATION": {"context": copy.deepcopy(context)}}
    record["current_research_decision_input"] = {"dimensions": {"VALUATION": copy.deepcopy(context)}}
    return record


def test_roundtrip_pointer_shape_reasons_identity_and_no_mutation():
    old = historical_record()
    saved = copy.deepcopy(old)
    new = codec.sparse_iid_record(old)
    assert old == saved
    assert codec.resolve_iid_record(old) == old
    assert codec.resolve_iid_record(new) == old
    assert codec.sparse_iid_record(new) == new
    assert new["decision_identity"] == old["decision_identity"]
    for path, field in codec._REFERENCE_PATHS:
        _, pointer = codec._path_value(new, path)
        assert set(pointer) == {"ref", "content_sha256", "summary", "contract_version"}
        assert pointer["ref"] == "record." + field
        assert pointer["content_sha256"] == codec._reference_digest(old[field])
    assert iid.content_identity({"records": {"AAA": new}}) == iid.content_identity(
        {"records": {"AAA": codec.sparse_iid_record(saved)}})


@pytest.mark.parametrize("tamper", ["target", "hash", "summary", "ref", "contract", "missing"])
def test_invalid_reference_fails_closed(tamper):
    new = copy.deepcopy(codec.sparse_iid_record(historical_record()))
    pointer = new["evidence_axes"]["VALUATION"]["context"]["intrinsic_scenario_valuation"]
    if tamper == "target":
        new["intrinsic_scenario_valuation"]["state"] = "READY"
    elif tamper == "missing":
        del new["intrinsic_scenario_valuation"]
    else:
        key = {"hash": "content_sha256", "contract": "contract_version"}.get(tamper, tamper)
        pointer[key] = "invalid"
    with pytest.raises(ValueError, match="IID_REFERENCE"):
        codec.resolve_iid_record(new)


def test_unequal_historical_payload_and_absence_are_preserved():
    old = historical_record()
    old["evidence_axes"]["VALUATION"]["context"]["intrinsic_scenario_valuation"]["state"] = "UNKNOWN"
    new = codec.sparse_iid_record(old)
    assert codec.resolve_iid_record(new) == old
    assert "ref" not in new["evidence_axes"]["VALUATION"]["context"]["intrinsic_scenario_valuation"]
    assert codec.sparse_iid_record({"ticker": "EMPTY"}) == {"ticker": "EMPTY"}


def test_stream_measure_matches_actual_serialization(tmp_path):
    old = {"records": {"AAA": historical_record(), "BBB": historical_record()}, "session": "2026-12-04"}
    path = tmp_path / "iid.json"
    path.write_text(json.dumps(old, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    report = measure(path)
    new = {**old, "records": {t: codec.sparse_iid_record(r) for t, r in old["records"].items()}}
    assert report["bytes_after"] == len((json.dumps(new, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode())
    assert report["semantic_mismatches"] == 0
    assert report["bytes_saved"] == sum(report["per_path_bytes_saved"].values())


def test_ai_delivery_preserves_historical_projection():
    from stocklookup_core.decision.ai_research_session_delivery import project_integrated_decision_for_ai_delivery
    old = historical_record()
    assert project_integrated_decision_for_ai_delivery(codec.sparse_iid_record(old)) == project_integrated_decision_for_ai_delivery(old)


def test_source_transition_is_exact_and_rejects_archive_tampering(tmp_path):
    from _capacity_receipt_chain import pinned_bytes
    from tools import verify_retention_reader_transition as transition
    root = Path(__file__).resolve().parents[1]
    spec = transition._phase0b_sparse_iid_spec(root)
    manifest = tmp_path / transition.PHASE0B_SPARSE_IID_MANIFEST
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes((root / transition.PHASE0B_SPARSE_IID_MANIFEST).read_bytes())
    for relative, row in spec["sources"].items():
        live = pinned_bytes(root / relative).replace(b"\r\n", b"\n")
        live = transition._phase0c_feedback_publication_prior_bytes(root, relative, live)
        prior = (root / row["archive"]).read_bytes().replace(b"\r\n", b"\n")
        assert transition._phase0b_sparse_iid_prior_bytes(root, relative, live) == prior
        assert transition._phase0b_sparse_iid_prior_bytes(root, relative, live + b" ") == live + b" "
        archive = tmp_path / row["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(prior + b" ")
        with pytest.raises(ValueError, match="BINDING_INVALID"):
            transition._phase0b_sparse_iid_prior_bytes(tmp_path, relative, live)
    spec["release_authority"] = "GRANTED"
    manifest.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="SCOPE_INVALID"):
        transition._phase0b_sparse_iid_spec(tmp_path)
