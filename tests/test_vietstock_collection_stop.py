"""Offline stop-switch, retention and downstream-publication regression tests."""
import json
import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

import news_sync
from stocklookup_core.acquisition import vietstock_policy as policy
from stocklookup_core.evidence import official_document_acquisition as acquisition
from stocklookup_core.evidence import official_source_registry as registry
from stocklookup_core.evidence import official_source_route_coverage as coverage
from stocklookup_core.evidence import approved_issuer_ir_financial_evidence as approved
from stocklookup_core.evidence.field_identity import stable_id
from stocklookup_core.research import ai_handoff_publication as handoff
from stocklookup_core.research.conditional_investment_case import (
    build_structured_financial_research, build_structured_financial_daily_context,
    build_structured_financial_ai_research,
)


@pytest.fixture
def disabled(tmp_path, monkeypatch):
    config = tmp_path / "switch.json"
    config.write_text('{"automated_collection_enabled": false}', encoding="utf-8")
    monkeypatch.setattr(policy, "CONFIG_PATH", config)
    return config


def test_repository_switch_defaults_off():
    assert json.loads(policy.CONFIG_PATH.read_text())["automated_collection_enabled"] is False
    assert not policy.automated_collection_enabled()


@pytest.mark.parametrize("content", ['{}', 'null', '{', '{"automated_collection_enabled":"true"}',
                                     '{"automated_collection_enabled":1}'])
def test_invalid_switch_is_off(disabled, content):
    disabled.write_text(content)
    assert not policy.automated_collection_enabled()


def test_missing_switch_is_off(disabled):
    disabled.unlink()
    assert not policy.automated_collection_enabled()


@pytest.mark.parametrize("source", ["https://vietstock.vn/145/chung-khoan.rss",
    "https://finance.vietstock.vn/AAA", "https://static2.vietstock.vn/statement.pdf",
    "VIETSTOCK_FINANCE_STANDARD"])
def test_all_fetch_adapters_skip_before_http_or_storage(disabled, monkeypatch, tmp_path, source, capsys):
    network = Mock(side_effect=AssertionError("HTTP must not run"))
    monkeypatch.setattr(news_sync.requests, "get", network)
    assert news_sync.fetch_feed(source, "source") is None
    assert policy.REASON in capsys.readouterr().out
    path = tmp_path / "existing.pdf"
    path.write_bytes(b"retained evidence must survive")
    before = path.read_bytes()
    status, headers, raw, _ = acquisition.fetch_http(source, temporary_path=path)
    assert (status, raw) == (0, b"")
    assert acquisition._response_failure(status, headers, raw, 0) == policy.REASON
    assert path.read_bytes() == before
    for fetcher in (coverage.requests_fetcher, approved.fetch):
        status, headers, body, _ = fetcher(source)
        assert (status, body) == (0, b"")
        assert headers["X-StockLookup-Unavailable-Reason"] == policy.REASON
    decision = registry.admit("issuer_ir", source, "annual_report", registry={})
    assert decision["decision"] == registry.REFUSED
    assert decision["reason"] == policy.REASON
    from tools.run_official_issuer_disclosure_acquisition import fetch_feed_bytes
    result = fetch_feed_bytes(source, "issuer_disclosure_index", registry={}, limiter=Mock())
    assert result["state"] == "UNAVAILABLE" and result["reason"] == policy.REASON
    network.assert_not_called()


@pytest.mark.parametrize("adapter", ["rss", "tuple", "document"])
def test_redirect_to_vietstock_is_never_requested(disabled, monkeypatch, tmp_path, adapter, capsys):
    response = Mock(status_code=302, is_redirect=True, is_permanent_redirect=False,
                    headers={"Location": "https://finance.vietstock.vn/statement.pdf"})
    network = Mock(return_value=response)
    monkeypatch.setattr(news_sync.requests, "get", network)
    if adapter == "rss":
        assert news_sync.fetch_feed("https://issuer.example/feed", "issuer") is None
        assert policy.REASON in capsys.readouterr().out
    elif adapter == "tuple":
        status, headers, _, _ = approved.fetch("https://issuer.example/filing")
        assert status == 0 and headers["X-StockLookup-Unavailable-Reason"] == policy.REASON
    else:
        status, headers, _, _ = acquisition.fetch_http("https://issuer.example/filing", temporary_path=tmp_path / "new", admit_hop=lambda _: False)
        assert status == 0 and headers["X-StockLookup-Unavailable-Reason"] == policy.REASON
        assert not (tmp_path / "new").exists()
    assert network.call_count == 1
    response.close.assert_called_once()


def test_licensed_collection_switch_is_reversible_but_not_a_publication_grant(disabled, monkeypatch):
    disabled.write_text('{"automated_collection_enabled": true}')
    response = Mock(status_code=200, content=b"<rss/>", is_redirect=False, is_permanent_redirect=False)
    network = Mock(return_value=response)
    monkeypatch.setattr(news_sync.requests, "get", network)
    monkeypatch.setattr(news_sync.time, "sleep", lambda *_: None)
    assert news_sync.fetch_feed("https://vietstock.vn/feed", "source").tag == "rss"
    assert network.call_count == 1
    assert policy.contains_vietstock({"providers": ["VIETSTOCK_FINANCE_STANDARD"]})
    frame = pd.DataFrame([{"source": "Vietstock CK", "title": "restricted retained title"}])
    assert policy.filter_news_frame(frame).empty


def test_skipped_feed_does_not_modify_retained_database(disabled, monkeypatch):
    monkeypatch.setattr(news_sync.requests, "get", Mock(side_effect=AssertionError("HTTP")))
    with sqlite3.connect(":memory:") as conn:
        news_sync.init_db(conn)
        row = ("https://vietstock.vn/old", "vn", "Vietstock CK", "retained title", "body", "2026-11-28", "old")
        conn.execute("INSERT INTO news VALUES(?,?,?,?,?,?,?)", row)
        conn.commit()
        assert news_sync.sync_feed(conn, "vn", "Vietstock CK", "https://vietstock.vn/feed") == (0, 0)
        assert conn.execute("SELECT * FROM news").fetchall() == [row]


def test_retained_news_consumers_exclude_restricted_rows_without_deletion(tmp_path, monkeypatch):
    import ai_analyzer
    import stock_analyzer
    import news_ticker_mapping as mapping
    rows = [
        {"region": "vn", "source": "Vietstock CK", "title": "restricted retained title", "link": "https://vietstock.vn/a", "published_utc": "2026-11-29T00:00:00Z"},
        {"region": "vn", "source": "issuer", "title": "PAN Group reports", "link": "https://issuer.example/a", "published_utc": "2026-11-29T00:00:00Z"},
    ]
    path = tmp_path / "retained_news.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    before = path.read_bytes()
    monkeypatch.setattr(ai_analyzer, "NEWS_LATEST_PATH", path)
    text = ai_analyzer.load_news(20)
    assert "restricted retained title" not in text and "PAN Group reports" in text
    assert policy.REASON in text
    hub = stock_analyzer.DataHub()
    monkeypatch.setattr(hub, "FILES", {"news": path})
    frame = hub.get("news")
    assert frame["title"].tolist() == ["PAN Group reports"]
    assert frame.attrs["restricted_source_status"]["availability"] == "UNAVAILABLE"
    aliases = mapping.TickerAliasRegistry([mapping.Alias("PAN", "PAN Group", "registered_alias", 90)])
    summary = mapping.summarize_news("PAN", rows, aliases, now=datetime(2026, 11, 29, tzinfo=timezone.utc))
    assert summary["restricted_source_status"]["reason_codes"] == [policy.REASON]
    assert "restricted retained title" not in json.dumps(summary)
    assert summary["company_news_count"] == 1
    assert mapping.map_article(rows[0], aliases) == {"accepted": [], "candidates": []}
    assert path.read_bytes() == before


def test_owner_financial_import_and_private_handoff_keep_labeled_figures(tmp_path, monkeypatch):
    from tools.build_conditional_research_cases import render_structured_financial_ai_markdown, render_structured_financial_daily_markdown
    row = {"ticker": "ZZZ", "period_label": "9 tháng/2026", "consolidation": "Hợp nhất",
           "audit_status": "Chưa kiểm toán", "unit": "Đơn vị tính: 1 VNĐ",
           "item": "3. Doanh thu thuần về bán hàng và cung cấp dịch vụ", "value": "987654321",
           "statement": "IS", "source": "VIETSTOCK_FINANCE_STANDARD", "source_file": "example.xlsx",
           "source_sha256": "a" * 64, "period_year": "2026", "period_kind": "9M",
           "period_basis": "cumulative_ytd", "is_blank": "false"}
    path = tmp_path / "retained.json"
    path.write_text(json.dumps({"observations": [row]}, ensure_ascii=False), encoding="utf-8")
    before = path.read_bytes()
    packet = build_structured_financial_research(path)
    assert packet["tier"] == "PROVIDER_RESEARCH"
    assert packet["attribution"] == policy.OWNER_ATTRIBUTION
    assert any(item.get("value") == 987654321 for item in packet["measures"])
    daily = build_structured_financial_daily_context(packet, first_eligible_session="2026-11-29")
    ai = build_structured_financial_ai_research(packet, question="industrial_profitability")
    for projection in (daily, ai):
        assert projection.get("availability") != "UNAVAILABLE"
        assert projection["tier"] == "PROVIDER_RESEARCH"
        assert projection["attribution"] == policy.OWNER_ATTRIBUTION
        assert "987654321" in json.dumps(projection)
        assert projection["official_fact_admitted"] is False
        assert projection["historical_pit"] == "UNKNOWN"
        assert not policy.contains_raw_export(projection)
    assert policy.REASON not in render_structured_financial_daily_markdown(daily)
    assert policy.REASON not in render_structured_financial_ai_markdown(ai)
    assert policy.OWNER_ATTRIBUTION in render_structured_financial_daily_markdown(daily)
    assert policy.OWNER_ATTRIBUTION in render_structured_financial_ai_markdown(ai)
    assert handoff.owner_private_research_allowed(ai)
    source = tmp_path / "session" / "operation"
    source.mkdir(parents=True)
    for name in handoff.REQUIRED:
        (source / name).write_text(json.dumps({"artifact_identity": name}))
    sidecar = source / handoff.STRUCTURED_FINANCIAL_CONTEXT
    sidecar.write_text(json.dumps(daily))
    sidecar_before = sidecar.read_bytes()
    files, result = handoff.build_package(source, "2026-11-29")
    published = json.loads(files[handoff.STRUCTURED_FINANCIAL_CONTEXT])
    assert published == daily
    assert published["context_sha256"] == stable_id({k: v for k, v in published.items() if k != "context_sha256"})
    assert result["lineage"]["structured_financial_research"]["availability"] == "AVAILABLE"
    assert "restricted_source_status" not in result["lineage"]
    assert b"987654321" not in policy.publication_bytes(files[handoff.STRUCTURED_FINANCIAL_CONTEXT], ".json")
    import export_ai_bundle as export
    consumer = tmp_path / "ZZZ_context.json"
    consumer.write_text(json.dumps(daily), encoding="utf-8")
    consumer_before = consumer.read_bytes()
    monkeypatch.setattr(export, "context_packages_dir", lambda: tmp_path)
    assert export.load_context_package_full("ZZZ") == daily
    assert consumer.read_bytes() == consumer_before
    assert path.read_bytes() == before and sidecar.read_bytes() == sidecar_before


def test_independent_official_route_is_not_vietstock():
    assert not policy.contains_vietstock({"rights_route": "OWNER_APPROVED_OFFICIAL_ISSUER_RESEARCH_NOT_VIETSTOCK"})


def test_old_mirror_acceptance_cannot_qualify_restricted_retained_document(tmp_path):
    import stocklookup_core.financial.semantic_evidence_bridge as bridge
    digest = "63498215e56d0d61a6c27c161913395cdbac45a027017b308301b771e27aa104"
    record = {"sha256": digest, "evidence_id": "retained-mirror", "qualification_state": "qualified"}
    assert policy.restricted_retained_record(record)
    assert not bridge._manifest_acceptance_ok(record)
    manifest = tmp_path / bridge.MANIFEST_RELATIVE
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"schema_version": bridge.MANIFEST_SCHEMA_VERSION, "records": [record]}))
    before = manifest.read_bytes()
    # Missing citation files still carry the source stop, instead of an ambiguous empty result.
    result = bridge.load_verified_citations(tmp_path)
    assert result["status"] == "unavailable"
    assert result["rejected"][0]["availability"] == "UNAVAILABLE"
    assert result["rejected"][0]["reason"] == policy.REASON
    assert manifest.read_bytes() == before
    independent = {**record, "rights_route": "OWNER_APPROVED_OFFICIAL_ISSUER_RESEARCH_NOT_VIETSTOCK",
                   "acquisition_route": "INDEPENDENT_OFFICIAL_SOURCE", "rights_status": "RESEARCH_AND_AI_READING_APPROVED"}
    assert not policy.restricted_retained_record(independent)
    # Renaming a source locator never erases proven restricted-host provenance.
    independent["source_url"] = "https://static2.vietstock.vn/retained.pdf"
    assert policy.restricted_retained_record(independent)


def test_unattributed_financial_sidecar_cannot_bypass_stop():
    context = {"availability": "AVAILABLE", "first_eligible_session": "2026-11-29"}
    result = handoff._qualify_structured_financial_context(context, "2026-11-29")
    assert result["availability"] == "UNAVAILABLE"
    assert result["reason_codes"] == ["STRUCTURED_FINANCIAL_CONTEXT_SOURCE_UNPROVEN"]


def test_urllib_admission_and_redirects_skip_before_io(disabled, monkeypatch):
    from urllib.request import Request
    opener = Mock(side_effect=AssertionError("opener must not be built"))
    monkeypatch.setattr(policy, "build_opener", opener)
    with pytest.raises(policy.VietstockCollectionDisabled, match=policy.REASON):
        policy.guarded_urlopen(Request("https://static2.vietstock.vn/filing.pdf"), timeout=5)
    opener.assert_not_called()
    response = Mock()
    with pytest.raises(policy.VietstockCollectionDisabled, match=policy.REASON):
        policy._CollectionRedirectHandler().redirect_request(
            Request("https://issuer.example/a"), response, 302, "Found", {},
            "https://finance.vietstock.vn/a")
    response.close.assert_called_once()


@pytest.mark.parametrize("adapter", ["enrichment", "hnx_filing", "hnx_profile", "hose", "liquidity", "disclosure_document"])
def test_other_source_tools_skip_without_network_or_retained_changes(disabled, monkeypatch, tmp_path, adapter):
    network = Mock(side_effect=AssertionError("network must not run"))
    monkeypatch.setattr(policy, "build_opener", network)
    url = "https://finance.vietstock.vn/filing.pdf"
    sentinel = tmp_path / "retained.bin"
    sentinel.write_bytes(b"keep original")
    if adapter == "enrichment":
        from stocklookup_core.evidence.bounded_official_route_evidence_enrichment import synchronous_fetch_and_retain
        result = synchronous_fetch_and_retain("AAA", url, evidence_dir=tmp_path / "unused")
        assert result["availability"] == "UNAVAILABLE" and not result["success"]
        assert not (tmp_path / "unused").exists()
    elif adapter == "hnx_filing":
        from stocklookup_core.evidence.hnx_financial_filing_scaleout import _fetch
        result = _fetch(url, "annual_report", {})
    elif adapter == "hnx_profile":
        from stocklookup_core.evidence.hnx_official_issuer_profile_multi_gate import fetch
        result = fetch(url)
    elif adapter == "hose":
        from stocklookup_core.evidence.hose_source_surface_authority_qualification import fetch
        result = fetch(url)
    elif adapter == "liquidity":
        from tools.run_liquidity_authority_closure import _execute
        status, _, body, reason = _execute({"url": url, "method": "GET", "form": {}})
        assert status is None and body == b"" and reason == policy.REASON
        result = {"reason": reason}
    else:
        from tools.run_official_issuer_disclosure_acquisition import fetch_admitted
        limiter = Mock()
        result = fetch_admitted(url, "annual_report", registry={}, limiter=limiter, temp_path=sentinel)
        limiter.wait.assert_not_called()
    assert policy.REASON in str(result)
    assert sentinel.read_bytes() == b"keep original"
    network.assert_not_called()


def test_old_consumer_context_is_not_reexported(tmp_path, monkeypatch):
    import export_ai_bundle as export
    path = tmp_path / "PAN_context.json"
    path.write_text(json.dumps({"news_summary": {"source": "Vietstock CK", "count": 42,
                                                "items": [{"title": "restricted retained title"}]}}))
    before = path.read_bytes()
    monkeypatch.setattr(export, "context_packages_dir", lambda: tmp_path)
    result = export.load_context_package_full("PAN")
    assert result == policy.unavailable_source()
    assert "restricted retained title" not in json.dumps(result)
    assert path.read_bytes() == before


def test_replayed_handoff_core_and_previous_bundle_are_status_only(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    original = {}
    for name in handoff.REQUIRED:
        path = source / name
        path.write_text(json.dumps({"artifact_identity": name, "source": "Vietstock CK",
                                    "retained_value": 987654321}))
        original[path] = path.read_bytes()
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({"providers": ["VIETSTOCK_FINANCE_STANDARD"], "retained_value": 987654321}))
    original[previous] = previous.read_bytes()
    files, package = handoff.build_package(source, "2026-11-29", previous=previous)
    for name, entry in files.items():
        assert isinstance(entry, bytes)
        payload = json.loads(entry)
        assert payload == policy.unavailable_source()
        assert package["files"][name] == hashlib.sha256(entry).hexdigest()
    assert package["lineage"]["restricted_source_status"]["reason_codes"] == [policy.REASON]
    assert all(path.read_bytes() == raw for path, raw in original.items())


@pytest.mark.parametrize("suffix,raw", [
    (".json", b'{"source":"VIETSTOCK_FINANCE_STANDARD","value":987654321}'),
    (".js", b'window.RESEARCH = {"source":"Vietstock CK","value":987654321};'),
    (".md", b'Vietstock CK: retained value 987654321'),
])
def test_dashboard_egress_is_status_only_and_preserves_source(tmp_path, suffix, raw):
    import stocklookup_core.decision.dashboard_release_publisher as publisher
    source, target = tmp_path / ("retained" + suffix), tmp_path / ("presentation" + suffix)
    source.write_bytes(raw)
    publisher._atomic_copy(source, target)
    safe = target.read_bytes()
    assert b"987654321" not in safe and policy.REASON.encode() in safe
    assert source.read_bytes() == raw
    assert policy.publication_bytes(safe, suffix) == safe


def test_unrestricted_publication_bytes_are_identical():
    raw = b'{"rights_route":"OWNER_APPROVED_OFFICIAL_ISSUER_RESEARCH_NOT_VIETSTOCK","value":7}'
    assert policy.publication_bytes(raw, ".json") is raw
    independent = {"document_sha256": next(iter(policy._RESTRICTED_LEGACY_DOCUMENT_SHA256)),
                   "rights_route": "OWNER_APPROVED_OFFICIAL_ISSUER_RESEARCH_NOT_VIETSTOCK",
                   "acquisition_route": "INDEPENDENT_OFFICIAL_SOURCE", "rights_status": "RESEARCH_AND_AI_READING_APPROVED"}
    raw = json.dumps(independent).encode()
    assert policy.publication_bytes(raw, ".json") is raw
    assert policy.restricted_retained_record({"citation": {"document_sha256": independent["document_sha256"]}})


@pytest.mark.parametrize("filename,content,restricted", [
    ("analysis_latest.json", '{"source":"VCI","pb_multiple":1.2,"close":5000}', False),
    ("analysis_latest.json", '{"source":"Vietstock CK","pb_multiple":1.2,"close":5000}', True),
    ("ai_report_latest.json", '{"source":"Vietstock CK","session":"2026-11-29","value":5000}', True),
    ("ai_report_latest.md", 'Vietstock CK: retained value 5000', True),
    ("data/macro_snapshot.js", 'window.MACRO = {"source":"Vietstock CK","value":5000};', True),
])
def test_public_copy_plan_matches_both_filters_and_exact_bytes(tmp_path, monkeypatch, filename, content, restricted):
    import publish_dashboard as publisher

    backend, web = tmp_path / "backend", tmp_path / "web"
    source, target = backend / filename, web / filename
    source.parent.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(content, encoding="utf-8")
    original = source.read_bytes()
    monkeypatch.setattr(publisher, "BACKEND_ROOT", backend)
    monkeypatch.setattr(publisher, "WEB_ROOT", web)
    monkeypatch.setattr(publisher, "COPY_ARTIFACTS", (filename,))
    monkeypatch.setattr(publisher, "BACKEND_SOURCED", {filename})
    monkeypatch.setattr(publisher, "LIVE_MODE", False)
    safe = publisher.public_artifact_bytes(source)
    entry = publisher.file_entry(filename)
    assert entry["sha256"] == hashlib.sha256(safe).hexdigest()
    assert entry["size"] == len(safe)
    assert b"1.2" not in safe
    if restricted:
        assert b"5000" not in safe and policy.REASON.encode() in safe
    else:
        assert b"5000" in safe
    # A D3-only copy can have lost its source label: it must still be replaced.
    target.write_bytes(publisher.public_artifact_content(source).encode("utf-8"))
    assert publisher.plan_copy_artifacts() == ([filename] if target.read_bytes() != safe else [])
    target.write_bytes(b"\xef\xbb\xbf" + safe)
    assert publisher.plan_copy_artifacts() == [filename]
    assert publisher.copy_public_artifacts() == [filename]
    assert target.read_bytes() == safe
    assert publisher.plan_copy_artifacts() == []
    assert publisher.copy_public_artifacts() == []
    assert source.read_bytes() == original


def test_disabled_document_cache_is_unavailable_without_manifest_rewrite(disabled, tmp_path):
    retained = tmp_path / "retained.pdf"
    retained.write_bytes(b"retained original")
    url = "https://static2.vietstock.vn/retained.pdf"
    record = {"ticker": "HPG", "canonical_url": url, "relative_path": retained.name,
              "sha256": hashlib.sha256(retained.read_bytes()).hexdigest(), "document_id": "original"}
    manifest = tmp_path / acquisition.MANIFEST
    manifest.write_text(json.dumps({"schema_version": acquisition.VERSION, "records": [record]}, indent=3))
    before = manifest.read_bytes()
    spec = {"ticker": "HPG", "canonical_url": url, "source_id": "issuer_ir",
            "document_class": "annual_report", "reporting_period": "2024"}
    registry_fixture = {"sources": [{"source_id": "issuer_ir", "document_types": ["annual_report"]}]}
    result = acquisition.acquire([spec], tmp_path, registry=registry_fixture,
                                 fetcher=Mock(side_effect=AssertionError("HTTP")))
    assert result["outcomes"][0]["availability"] == "UNAVAILABLE"
    assert result["outcomes"][0]["reason"] == policy.REASON
    assert manifest.read_bytes() == before and retained.read_bytes() == b"retained original"


@pytest.mark.parametrize("url", [
    "https://www.hsx.vn/Modules/Listed/Web/ReportView/123",
    "https://hnx.vn/vi-vn/quan-he-co-dong.html",
    "https://www.hoaphat.com.vn/quan-he-co-dong/bao-cao-tai-chinh",
    "https://vsd.vn/vi/ad/123", "https://ssc.gov.vn/bao-cao",
    "https://issuer.example/reports/vietstock-comparison.pdf?ref=vietstock",
])
def test_independent_official_urls_pass_fetch_guard(disabled, monkeypatch, url):
    assert policy.collection_disabled_reason(url) is None
    assert policy.collection_disabled_reason(["issuer_ir", url]) is None
    assert policy.collection_disabled_reason({"source_id": "issuer_ir", "url": url}) is None
    response = Mock(status_code=200, headers={}, content=b"official", url=url,
                    is_redirect=False, is_permanent_redirect=False)
    get = Mock(return_value=response)
    assert policy.guarded_source_get(url, get=get, headers={}) == (200, {}, b"official", url)
    get.assert_called_once_with(url, timeout=(5, 15), headers={}, allow_redirects=False)
    opener = Mock()
    monkeypatch.setattr(policy, "build_opener", Mock(return_value=opener))
    assert policy.guarded_urlopen(url, timeout=5) is opener.open.return_value
    opener.open.assert_called_once_with(url, timeout=5)


def test_issuer_ir_redirect_to_independent_host_still_passes(disabled):
    from urllib.request import Request
    first, final = "https://issuer.example/ir/report", "https://cdn.issuer.example/report.pdf"
    redirect = Mock(status_code=302, headers={"Location": final}, is_redirect=True, is_permanent_redirect=False)
    response = Mock(status_code=200, headers={}, content=b"official filing", url=final,
                    is_redirect=False, is_permanent_redirect=False)
    get = Mock(side_effect=[redirect, response])
    assert policy.guarded_source_get(first, get=get, headers={}) == (200, {}, b"official filing", final)
    assert [call.args[0] for call in get.call_args_list] == [first, final]
    request = policy._CollectionRedirectHandler().redirect_request(Request(first), Mock(), 302, "Found", {}, final)
    assert request.full_url == final
