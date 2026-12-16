"""Offline policy, arithmetic, private boundaries and durable research integration."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.research import external_research_observations as e


def broker(**changes):
    row = {"ticker": "AAA", "broker": "Broker A", "report_date": "2026-11-01", "title": "Report",
        "url": "https://broker.example/report.pdf", "page": "1", "recommendation": None,
        "target_price_vnd": None, "forecasts": [{"fiscal_year": "FY2027E", "revenue_vnd_bn": None,
        "npatmi_vnd_bn": 2, "eps_vnd": 2000, "eps_basis": "printed basic EPS",
        "bvps_vnd": None, "dps_vnd": None}], "key_assumptions": [], "shares_used_mn": 1, "confidence": "PRINTED"}
    return {**row, **changes}


def admit(row):
    return e.admit_document({"schema": "stocklookup.broker_forecast_observation.v1", "generated_by": "chatgpt-web",
        "observations": [row], "not_found": [], "provenance": {"conversation": "https://chatgpt.com/c/example"}},
        filename="input.json", input_sha256="a" * 64)


PRICES = {"AAA": {"value": 20000, "unit": "VND/share", "session": "2026-11-27", "source_identity": "retained-price:1"}}


@pytest.mark.parametrize("host", ["vietstock.vn", "static1.vietstock.vn", "cafef.vn", "fiingroup.com", "simplize.vn",
                                  "dchart-api.vndirect.com.vn", "dchart.vndirect.com.vn"])
def test_vendor_values_rejected_even_if_claimed_primary(host):
    rows, rejects = admit(broker(url=f"https://{host}/report.pdf"))
    assert rows == []
    assert rejects[0]["reason"] == rejects[0]["source_class"] == "SECONDARY_VENDOR"
    assert e.source_class("https://vietstock.vn.attacker.example/doc") != "SECONDARY_VENDOR"
    assert e.source_class("https://www.vndirect.com.vn/broker-report.pdf") != "SECONDARY_VENDOR"


@pytest.mark.parametrize("change,reason", [({"url": ""}, "TYPE_NONEMPTY_TEXT"), ({"url": "file:///private/a"}, "SOURCE_URL_INVALID"),
    ({"shares_used_mn": True}, "TYPE_FINITE_NUMBER"), ({"report_date": "2026-02-30"}, "day is out of range"),
    ({"shares_used_mn": float("nan")}, "TYPE_FINITE_NUMBER"), ({"extra": "field"}, "FIELDS")])
def test_strict_validation(change, reason):
    rows, rejects = admit(broker(**change))
    assert not rows and reason in rejects[0]["reason"]


def test_forward_uses_broker_basis_and_separate_fiscal_cohorts_and_expiry():
    rows, _ = admit(broker())
    other, _ = admit(broker(broker="Broker B", forecasts=[{**broker()["forecasts"][0], "eps_vnd": 4000}]))
    result = e.forward_consensus(rows + other, PRICES, as_of="2026-11-29", price_session="2026-11-27")
    assert result["records"][0]["forward_pe"] == {"median": 7.5, "min": 5, "max": 10}
    assert result["records"][0]["brokers"][0]["npatmi_per_broker_share_vnd"] == 2000
    assert result["records"][0]["expires_on"] == "2027-04-30"
    assert e.forward_consensus(rows, PRICES, as_of="2027-04-30", price_session="2026-11-27")["records"]
    expired = e.forward_consensus(rows, PRICES, as_of="2027-05-01", price_session="2026-11-27")
    assert not expired["records"] and "ESTIMATE_EXPIRED" in expired["blocked"][0]["reasons"]
    no_shares, _ = admit(broker(shares_used_mn=None))
    assert not e.forward_consensus(no_shares, PRICES, as_of="2026-11-29", price_session="2026-11-27")["records"]
    no_eps, _ = admit(broker(forecasts=[{**broker()["forecasts"][0], "eps_vnd": None, "eps_basis": None}]))
    assert e.forward_consensus(no_eps, PRICES, as_of="2026-11-29", price_session="2026-11-27")["records"][0]["forward_eps"]["median"] == 2000
    future, _ = admit(broker(report_date="2026-11-30"))
    assert "REPORT_AFTER_AS_OF" in e.forward_consensus(future, PRICES, as_of="2026-11-29", price_session="2026-11-27")["blocked"][0]["reasons"]


def test_same_broker_same_date_conflict_and_vendor_bypass_fail_closed():
    first, _ = admit(broker())
    second, _ = admit(broker(forecasts=[{**broker()["forecasts"][0], "eps_vnd": 3000}]))
    args = {"as_of": "2026-11-29", "price_session": "2026-11-27"}
    result = e.forward_consensus(first + second, PRICES, **args)
    assert not result["records"] and "BROKER_REPORT_SAME_DATE_CONFLICT" in result["blocked"][0]["reasons"]
    assert result == e.forward_consensus(second + first, PRICES, **args)
    forged = copy.deepcopy(first)
    forged[0]["source_urls"] = ["https://vietstock.vn/report.pdf"]
    with pytest.raises(ValueError, match="ADMITTED_RESEARCH_REQUIRED"):
        e.forward_consensus(forged, PRICES, **args)


def test_snapshot_is_deterministic_immutable_and_hash_verified(tmp_path):
    source = tmp_path / "input.json"
    source.write_bytes(e.encoded({"schema": "stocklookup.broker_forecast_observation.v1", "generated_by": "test",
                                  "observations": [broker()], "not_found": []}))
    target, manifest = e.write_snapshot([(source, None)], tmp_path / "config/store")
    assert e.write_snapshot([(source, None)], tmp_path / "config/store")[0] == target
    pin_path = tmp_path / "config/pin.json"
    pin_path.write_bytes(e.encoded({"contract_version": e.CONTRACT, "relative_path": target.relative_to(tmp_path).as_posix(),
        "rows_sha256": manifest["rows_sha256"], "manifest_sha256": e.sha((target / "manifest.json").read_bytes())}))
    assert e.load_snapshot(pin_path)[0][0]["shares_used"] == 1000000
    (target / "rows.jsonl").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="SNAPSHOT_HASH_MISMATCH"):
        e.load_snapshot(pin_path)
    with pytest.raises(ValueError, match="IMMUTABLE_OUTPUT_CONFLICT"):
        e.write_snapshot([(source, None)], tmp_path / "config/store")


def test_admitted_corpus_private_projection_sidecar_and_feature_isolation():
    rows, digest = e.load_snapshot()
    assert len(rows) == 620
    assert not any(e.source_class(url) == "SECONDARY_VENDOR" for row in rows for url in row["source_urls"])
    assert all(row["provenance"]["generated_by"] for row in rows)
    assert any(row["provenance"]["conversation_url"] for row in rows)
    context = e.build_context(rows, snapshot_sha256=digest, as_of="2026-11-29", price_session="2026-11-27")
    assert len(e.encoded(context)) <= e.MAX_BYTES
    records = {"ACB": {"methods": {"P/E_TTM": {"value": 10}}, "features": {"nim": {"value": .02, "computed": True}}}}
    saved = copy.deepcopy(records)
    e.attach_private_context(records, context)
    assert records["ACB"]["methods"] == saved["ACB"]["methods"]
    assert records["ACB"]["features"] == saved["ACB"]["features"]
    reported = records["ACB"]["bank_kpi_research_context"]
    assert reported["computed"] is False
    assert all(r["period_end"] and r["source_urls"] and "THIRD_PARTY_REPORTED" in r["labels"] for r in reported["observations"])
    from stocklookup_core.valuation.provider_research_valuation import project_surface
    public = project_surface(context, "PUBLIC_DASHBOARD")
    assert public == {"tier": e.TIER, "PUBLIC": "DENY", "status": "WITHHELD", "distribution_status": "STATUS_ONLY"}
    assert project_surface(context, "PRIVATE_AI_HANDOFF") == context
    assert e.build_context(rows, snapshot_sha256=digest, as_of="2026-11-29", surface="PUBLIC")["status"] == "WITHHELD"


def test_kpi_sources_are_bound_per_field_and_units_are_explicit():
    row = {"ticker": "AAA", "period_end": "2026-09-30", **{k: None for k in e.KPI_FIELDS.split()},
           "nim_pct": 3.5, "npl_pct": 1.2, "sources": [{"metric": "nim_pct", "url": "https://issuer.example/p.pdf", "page": "2"}]}
    doc = {"schema": "stocklookup.bank_kpi_observation.v1", "generated_by": "test", "observations": [row], "not_found": []}
    accepted, rejected = e.admit_document(doc, filename="k.json", input_sha256="b" * 64)
    assert len(accepted) == 1 and accepted[0]["value"] == .035
    assert rejected[0]["field"] == "npl_pct" and rejected[0]["reason"] == "SOURCE_URL_MISSING"
    assert e.scaled(148795417583205, 1) == 148795417583205


def test_reconciliation_report_does_not_admit_and_distinguishes_missing_pillar():
    rows = [{"kind": "current_shares", "ticker": "AAA", "field": "outstanding_shares", "value": 100,
             "as_of": "2026-09-30", "source_urls": ["https://issuer.example/shares"]},
            {"kind": "corporate_action", "ticker": "AAA", "ex_date": "2026-09-01", "type": "BONUS", "source_urls": []}]
    saved = copy.deepcopy(rows)
    refs = {"AAA": {"value": 1020000, "as_of": "2026-09-30", "source_identity": "owner:1"}}
    result = e.reconcile_shares(rows, official_events=[], owner_charter=refs)
    assert result["share_basis_conflicts"][0]["reference_shares"] == 102
    assert result["ex_dates_missing_from_official_pillar"][0]["ticker"] == "AAA"
    assert result["authority_admitted"] is False and rows == saved
    assert e.reconcile_shares(rows)["uncheckable"][-1]["reason"] == "OFFICIAL_CA_PILLAR_UNAVAILABLE"


def test_cited_w1_parent_earnings_match_importer_and_equity_disagreement_is_reported():
    result = e.review_parent_mappings()
    assert {r["sector"] for r in result["parent_earnings_checks"]} == {"BANK", "SECURITIES"}
    assert all(r["agrees"] for r in result["parent_earnings_checks"])
    assert result["disagreements"] == [{"sector": "SECURITIES", "field": "total_equity", "candidate_code": "400",
        "importer_code": "410", "candidate_result": None,
        "citation": result["disagreements"][0]["citation"], "resolution": "REVIEW_REQUIRED_NO_AUTOMATIC_MAPPING_CHANGE"}]


def test_compact_bank_context_and_private_valuation_axis_keep_research_separate(monkeypatch):
    import stocklookup_core.research.canonical_daily_financial_v2_materialization as daily
    from stocklookup_core.valuation.current_research_valuation_context import valuation_axis
    compact = {"contract_version": "financial_analysis_product_integration/v1", "records": {
        "ACB": {"feature_fitness": {"nim": {"value": .02}}, "methods": {}}}}
    monkeypatch.setattr(daily.product_projection, "build_product_projection", lambda **kwargs: copy.deepcopy(compact))
    product = daily.build_compact_product(engine_artifact={}, product_tickers=["ACB"], requested_at="2026-12-02T10:00:00+07:00")
    assert product["records"]["ACB"]["feature_fitness"] == compact["records"]["ACB"]["feature_fitness"]
    assert product["records"]["ACB"]["bank_kpi_research_context"]["computed"] is False
    row = {"methods": {}, "research_method_families": {e.FAMILY: {"tier": e.TIER, "PUBLIC": "DENY", "records": [{"forward_pe": 10}]}}}
    axis = valuation_axis(ticker="ACB", decision_session="2026-11-27", valuation_artifact=None,
                          feature_store=None, row=row, freshness={})
    assert axis["research_method_families"] == row["research_method_families"]
    assert not axis["applicable_methods"]


def test_private_handoff_adds_bounded_sidecar_without_touching_sealed_inputs(tmp_path):
    from stocklookup_core.research.ai_handoff_publication import build_package
    from tests.test_ai_handoff_publication import source
    tmp_path = tmp_path / "source"
    source(tmp_path)
    saved = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    files, package = build_package(tmp_path, "2026-12-02")
    assert e.SIDECAR in files
    raw = files[e.SIDECAR]
    context = json.loads(raw)
    assert len(raw) <= e.MAX_BYTES and context["tier"] == e.TIER
    assert package["files"][e.SIDECAR] == e.sha(raw)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == saved
    assert e.SIDECAR not in build_package(tmp_path, "2026-08-28")[0]


def test_sidecar_cap_fails_closed_and_price_units_are_never_guessed():
    rows, digest = e.load_snapshot()
    oversized = copy.deepcopy(rows)
    kpi = next(r for r in oversized if r["kind"] == "bank_kpi")
    kpi["citations"][0]["page"] = "x" * e.MAX_BYTES
    with pytest.raises(ValueError, match="SIZE_CAP"):
        e.build_context(oversized, snapshot_sha256=digest, as_of="2026-11-29")
    assert e.prices_from_valuation_records({"AAA": {"price_input": {"status": "PRICE_READY", "value": 20,
        "price_unit": "snapshot_native_close", "currency": "VND", "session": "2026-11-27",
        "source_snapshot_identity": "retained"}}}, session="2026-11-27") == {}
    forecasts, _ = admit(broker())
    wrong_unit = copy.deepcopy(PRICES)
    wrong_unit["AAA"]["unit"] = "thousand VND/share"
    result = e.forward_consensus(forecasts, wrong_unit, as_of="2026-11-29", price_session="2026-11-27")
    assert not result["records"] and "EXACT_SESSION_VND_PRICE_MISSING" in result["blocked"][0]["reasons"]


def test_capacity_corrective_preserves_exact_predecessor_and_requires_staging():
    import hashlib
    import subprocess
    from tools import check_owner_daily_host_preflight as preflight
    from tools import verify_retention_reader_transition as transition
    from tools.qualify_e4_infrastructure import source_identity
    from tests.test_owner_daily_host_preflight import (_before_external_research_store_raw, _before_valuation_b_pdf_runtime_raw,
        _before_research_bytes, _paths_before_research, _bytes_before_hose)
    root = e.ROOT
    relative = "config/owner_daily_capacity_qualification.json"
    raw = _before_valuation_b_pdf_runtime_raw((root / relative).read_bytes()).replace(b"\r\n", b"\n")
    receipt = json.loads(raw)
    corrective = receipt["external_research_store_corrective"]
    base = subprocess.check_output(["git", "show", corrective["base_commit"] + ":" + relative], cwd=root)
    for newline in (b"\n", b"\r\n"):
        assert _before_external_research_store_raw(raw.replace(b"\r\n", b"\n").replace(b"\n", newline)) == base.replace(b"\n", newline)
    prior = json.loads(base)
    assert list(receipt)[-2:] == ["vowner_d3_wiring_corrective", "external_research_store_corrective"]
    assert corrective["predecessor_corrective"] == "vowner_d3_wiring_corrective"
    assert list(corrective) == list(prior["vowner_d3_wiring_corrective"])
    assert receipt["financial_registry_inputs"] == prior["financial_registry_inputs"]
    assert corrective["new_capacity_measurement"] is corrective["whole_daily_requalification"] is False
    assert corrective["release_authority"] == "NOT_GRANTED"
    assert corrective["e4_v2_code_digest"] == source_identity(root, version="v2")["code_digest"]
    changed = {p for p, h in prior["source_sha256"].items()
               if hashlib.sha256(_bytes_before_hose(root,p,_before_research_bytes(root,p,transition._source_bytes_before_valuation_b_pdf_runtime(root, p)))).hexdigest() != h}
    assert changed == set(corrective["changed_source_paths"])
    for path, digest in receipt["source_sha256"].items():
        assert hashlib.sha256(_bytes_before_hose(root,path,_before_research_bytes(root,path,transition._source_bytes_before_valuation_b_pdf_runtime(root, path)))).hexdigest() == digest
    tracked = _paths_before_research(root)
    missing = set(receipt["source_sha256"]) - tracked
    assert missing <= set(corrective["added_source_paths"])
    assert not tracked - set(receipt["source_sha256"])
    # Edit-only delegation forbids git add. Real preflight must stay closed until HL stages.
    assert preflight.capacity_qualification(root)["source_matches"] is (not missing)


def test_external_source_transition_binds_archives_and_refuses_tampering(tmp_path):
    import subprocess
    from tools import verify_retention_reader_transition as transition
    spec = transition._external_research_store_spec(e.ROOT)
    target = tmp_path / transition.EXTERNAL_RESEARCH_STORE_MANIFEST
    target.parent.mkdir(parents=True)
    target.write_bytes(e.encoded(spec))
    for relative, record in spec["sources"].items():
        prior = subprocess.check_output(["git", "show", spec["base_commit"] + ":" + relative], cwd=e.ROOT).replace(b"\r\n", b"\n")
        assert (e.ROOT / record["archive"]).read_bytes() == prior
        archive = tmp_path / record["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(prior)
        active = transition._source_bytes_before_valuation_b_pdf_runtime(e.ROOT, relative)
        assert transition._external_research_store_prior_bytes(tmp_path, relative, active) == prior
        assert transition._external_research_store_prior_bytes(tmp_path, relative, prior) == prior
        with pytest.raises(ValueError, match="BINDING_INVALID"):
            transition._external_research_store_prior_bytes(tmp_path, relative, active + b" ")
        archive.write_bytes(prior + b" ")
        with pytest.raises(ValueError, match="BINDING_INVALID"):
            transition._external_research_store_prior_bytes(tmp_path, relative, active)
    spec["release_authority"] = "GRANTED"
    target.write_bytes(e.encoded(spec))
    with pytest.raises(ValueError, match="SCOPE_INVALID"):
        transition._external_research_store_spec(tmp_path)
