"""Synthetic contract checks; no evidence admission or production writes."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from stocklookup_core.evidence import dual_reader_transcription as dual
from stocklookup_core.evidence import dual_reader_form_contract as form
from stocklookup_core.evidence import official_ocr_layout_proof as registry
from tools import verify_retention_reader_transition as transition
from _capacity_receipt_chain import pinned_bytes

ROOT = Path(__file__).resolve().parents[1]


def test_r0003_preserves_released_snapshots_and_unaffected_entries():
    pins = {"admissions": ("dual_reader_admissions", "4034712a24e55064c87705cb08563fc695eac56f909a98a9c17af606a996815a"),
            "issuers": ("official_financial_issuers", "1d337f9169348d1cd69b5e7c93b8325b71015f8246dcb1ab86faf55d65540dec")}
    for role, (folder, digest) in pins.items():
        raw = (ROOT / f"config/{folder}/r0002.json").read_bytes().replace(b"\r\n", b"\n")
        old = json.loads(raw)
        new = registry.load_registry_snapshot(role, relative=f"config/{folder}/r0003.json")
        assert hashlib.sha256(raw).hexdigest() == new["supersedes_sha256_lf"] == digest
        assert new["revision"] == 3
        group = "entries" if role == "admissions" else "issuer_legal_names"
        for key, entry in old[group].items():
            changed = key.startswith(("EVF-", "PAN-")) if role == "admissions" else key == "PAN"
            if not changed:
                assert new[group][key] == entry
            else:
                assert new[group][key]["revision"] == entry["revision"] + 1
                assert new[group][key]["supersedes"] == hashlib.sha256(json.dumps(
                    entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if role == "issuers":
            assert new["entity_families"] == old["entity_families"]


def test_r0003_evf_registers_sealed_r2_pair_without_relabeling():
    from tools import run_dual_reader_transcription_admission as runner
    entries = registry.load_registry_snapshot("admissions", relative=runner.ADMISSION_SNAPSHOT)["entries"]
    hashes = {"2025": "3aee265f2bba57cecbef1fe54b54c35e7956e1a20b08eface68ba270d6deeeee",
              "2025-H1": "5b30ff30a69e7ea388fc2e415731692fb54dbff78afd76d56bdb3c21d9631805",
              "2026-H1": "a33fd53d9ce05416486178895403b98885c64273a2c15b70a9be6e85f717c51a"}
    prior = registry.load_registry_snapshot("admissions", relative="config/dual_reader_admissions/r0002.json")
    for period, digest in hashes.items():
        key = f"EVF-{period}-P11"
        entry, spec = entries[key], runner.SPECS[key]
        assert entry["inputs"]["reader_sha256"][0] == digest
        assert entry["inputs"]["reader_sha256"][1] == prior["entries"][key]["inputs"]["reader_sha256"][1]
        assert spec["column_id"] == "c2" and "/claude-r2/output/" in spec["readings"][0][1]
        assert spec["readings"][0][0] == "claude" and spec["readings"][1][0] == "gpt"
        assert dual._time(spec["readings"][0][2]) < dual._time(spec["comparison_started_at"])
        assert spec["new_subdir"] != prior["entries"][key]["payload"]["new_subdir"]


def test_pan_r0003_has_each_family_literal_per_page_without_folded_alias():
    entry = registry.load_registry_snapshot("issuers", relative="config/official_financial_issuers/r0003.json")["issuer_legal_names"]["PAN"]
    assert entry["folded"] == [] and len(entry["exact"]) == 6
    by_pdf = {}
    for name in entry["exact"]:
        p = name["provenance"]
        assert p["source_page"] == 12 and len(p["reader_files"]) == 1
        assert len(p["document_sha256"]) == len(p["image_sha256"]) == len(p["reader_files"][0]["sha256"]) == 64
        by_pdf.setdefault(p["document_sha256"], []).append(name["literal"])
    assert len(by_pdf) == 3
    for literals in by_pdf.values():
        assert "THE PAN GROUP JOINT STOCK COMPANY" in literals and len(set(literals)) == 2


def test_successor_snapshots_preserve_every_predecessor_entry_and_digest():
    for role, folder in [("layouts", "official_financial_layouts"), ("issuers", "official_financial_issuers"),
                         ("admissions", "dual_reader_admissions")]:
        prior_path = ROOT / f"config/{folder}/r0001.json"
        old = json.loads(prior_path.read_bytes())
        new = registry.load_registry_snapshot(role, relative=f"config/{folder}/r0002.json")
        assert new["revision"] == 2
        assert new["supersedes_sha256_lf"] == hashlib.sha256(prior_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        groups = ("issuer_legal_names", "entity_families") if role == "issuers" else ("entries",)
        for group in groups:
            assert {k: new[group][k] for k in old[group]} == old[group]
        assert new["review"]["reference"] == "HL-20261128-CODEX-D2-ADMISSION-ENABLEMENT"


def test_new_legal_names_have_page_hash_provenance_and_no_inferred_fold():
    names = registry.load_registry_snapshot("issuers")["issuer_legal_names"]
    for ticker, count in [("SSI", 1), ("EVF", 2), ("PAN", 1)]:
        assert len(names[ticker]["exact"]) == count and names[ticker]["folded"] == []
        for name in names[ticker]["exact"]:
            p = name["provenance"]
            assert p["source_page"] > 0 and len(p["document_sha256"]) == len(p["image_sha256"]) == 64
            assert len(p["reader_files"]) == 2 and all(len(r["sha256"]) == 64 for r in p["reader_files"])
            assert registry.exact_registered_issuer_name(ticker, name["literal"])
            assert not registry.exact_registered_issuer_name(ticker, name["literal"] + " address")


def test_metadata_only_layout_cannot_qualify_numeric_ocr_row():
    registered = registry.load_registry_snapshot("layouts")["entries"]
    new = [s for s in registered.values() if s["payload"]["layout"] == "DECISION2_DOCUMENT_METADATA_ONLY_20261128"]
    assert len(new) == 9 and all(s["payload"]["metric_line_codes"] == {} for s in new)
    for sha, entry in registered.items():
        if entry not in new:
            continue
        assert registry.verify_row({}, {"document_sha256": sha}, metric="revenue", source_page=entry["payload"]["statement_pages"][0],
            line_code="10", raw_value="123", value=123, unit_scale=1, parse_amount=int) == ["OCR_LAYOUT_DOCUMENT_METADATA_ONLY"]


def _scope_case():
    sha, docid = next(iter(form.EVF_SCOPE_DOCUMENTS.items()))
    literal = "Separate financial statements"
    image = {"relative_path": "reader-transcriptions/scope/page.png", "sha256": hashlib.sha256(b"synthetic image").hexdigest(),
             "source_page": 1, "printed_page": "1"}
    row = {"ticker": "EVF", "form_identity_basis": form.DERIVED_FORM_BASIS, "document_sha256": sha,
           "statement_scope": "standalone", "document_metadata": {"metadata_claims": {"statement_scope": {
               "value": "standalone", "evidence_span": {"text": literal, "source_page": 1, "document_sha256": sha}}}}}
    proof = {"document_id": docid, "comparison_started_at": "2026-11-28T12:00:00Z",
             "admission_completed_at": "2026-11-28T13:00:00Z", "document_scope": {"literal": literal, "page_image": image, "readings": []}}
    raws = []
    for i, family in enumerate(("claude", "gpt")):
        raw = {"contract_version": dual.RAW_VERSION, "model_family": family, "reader_id": family,
               "method": "DIRECT_PAGE_IMAGE", "independent_input": True, "saw_other_reader_output": False,
               "recorded_at": "2026-11-28T10:00:00Z", "input": {"document_sha256": sha, "document_id": docid,
                   "source_page": 1, "printed_page": "1", "image_sha256": image["sha256"]},
               "prose_observations": [{"quote_literal": literal, "uncertainty": []}]}
        payload = json.dumps(raw).encode()
        raws.append(payload)
        proof["document_scope"]["readings"].append({"relative_path": f"reader-{i}.json", "sha256": hashlib.sha256(payload).hexdigest(),
                                                  "retained_at": "2026-11-28T11:00:00Z"})
    source = {"sha256": sha, "document_id": docid, "observed_at": "2026-11-28T09:00:00Z", "page_image_bindings": [image]}
    return row, {"image_bytes": b"synthetic image", "raw_reader_bytes": raws}, proof, source


def _verify_scope(row, evidence, proof, source):
    from stocklookup_core.evidence.official_financial_period_identity import recognize_scope
    return form.verify_evf_document_scope(row, evidence, proof=proof, source_record=source,
        families=["claude", "gpt"], family_aliases=dual.FAMILY_ALIASES, time=dual._time,
        input_binding_matches=dual.input_binding_matches, recognize_scope=recognize_scope)


@pytest.mark.parametrize("case", ["valid", "missing", "corporate", "ssi", "other_pdf", "wrong_page", "missing_quote",
                                   "hash", "late", "uncertain", "caller_scope", "metadata_page"])
def test_evf_scope_requires_same_document_independent_explicit_provenance(case):
    row, evidence, proof, source = _scope_case()
    if case == "missing": evidence = None
    elif case in {"corporate", "ssi"}: row["ticker"] = "PAN" if case == "corporate" else "SSI"
    elif case == "other_pdf": row["document_sha256"] = "0" * 64
    elif case == "wrong_page": proof["document_scope"]["page_image"]["source_page"] = 17
    elif case == "hash": evidence["image_bytes"] += b"tampered"
    elif case == "late": proof["document_scope"]["readings"][0]["retained_at"] = "2026-11-28T14:00:00Z"
    elif case == "caller_scope": row["statement_scope"] = "consolidated"
    elif case == "metadata_page": row["document_metadata"]["metadata_claims"]["statement_scope"]["evidence_span"]["source_page"] = 2
    elif case in {"missing_quote", "uncertain"}:
        raw = json.loads(evidence["raw_reader_bytes"][0])
        if case == "missing_quote": raw["prose_observations"] = []
        else: raw["prose_observations"][0]["uncertainty"] = ["unclear"]
        payload = json.dumps(raw).encode()
        evidence["raw_reader_bytes"][0] = payload
        proof["document_scope"]["readings"][0]["sha256"] = hashlib.sha256(payload).hexdigest()
    result = _verify_scope(row, evidence, proof, source)
    assert result["valid"] is (case == "valid")
    if case == "valid":
        assert result["document_scope_evidence"]["literal"] == proof["document_scope"]["literal"]
    else:
        assert result["reason_codes"] == ["DUAL_READER_DOCUMENT_SCOPE_UNPROVEN"]


@pytest.mark.parametrize("source,manifest", [
    ("financial_evidence_currency_contract.py", transition.FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_MANIFEST),
    ("stocklookup_core/evidence/official_ocr_layout_proof.py", transition.REGISTRY_LAYOUT_TRANSITION)])
def test_exact_e6_successor_peels_and_refuses_tampering(source, manifest):
    spec = json.loads((ROOT / manifest).read_bytes())
    # A relocated sealed source resolves to its digest-verified archive.
    active = pinned_bytes(ROOT / source).replace(b"\r\n", b"\n")
    prior = transition._d2_admission_enablement_prior_bytes(source, active, deepcopy(spec))
    assert prior == spec["admission_enablement_transition"]["prior_source_lf"].encode()
    with pytest.raises(ValueError, match="D2_ADMISSION_ENABLEMENT_TRANSITION_BINDING_INVALID"):
        transition._d2_admission_enablement_prior_bytes(source, active + b"# tampered", deepcopy(spec))
    tampered = deepcopy(spec)
    tampered["admission_enablement_transition"]["prior_source_lf"] += "# tampered"
    with pytest.raises(ValueError, match="D2_ADMISSION_ENABLEMENT_TRANSITION_BINDING_INVALID"):
        transition._d2_admission_enablement_prior_bytes(source, active, tampered)
