"""L1 private LOCAL valuation index: pre-redaction source, fail-closed rights, public isolation."""
from __future__ import annotations

import json
from pathlib import Path

from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.valuation.provider_research_valuation import project_surface

import test_private_owner_surface as base

SESSION = base.SESSION
ROOT = Path(__file__).resolve().parents[1]

RIGHTS = {
    "grants": [
        {"grant_id": "G_LOCAL_OK", "status": "REVIEWED_ALLOWED",
         "surfaces": {"LOCAL": "ALLOWED", "PRIVATE_AI_HANDOFF": "ALLOWED",
                      "PRIVATE_CONSUMER": "ALLOWED", "PUBLIC_DASHBOARD": "DENY"}},
        {"grant_id": "G_PUBLIC_ONLY", "status": "REVIEWED_ALLOWED",
         "surfaces": {"LOCAL": "DENY", "PUBLIC_DASHBOARD": "STATUS_ONLY"}},
    ]
}


def _method(value, *, grant="G_LOCAL_OK", status="RESEARCH_USABLE", **extra):
    item = {
        "value": value, "status": status, "tier": "PROVIDER_RESEARCH", "provider": "VietstockOwner",
        "calculation_basis": "basis", "period_end": "2026-09-30", "reporting_period": "2026-Q3",
        "period_basis": "2026-Q3", "share_basis_date": "2026-08-14",
        "rights_grant_ids": [grant] if grant else [], "warnings": [],
    }
    item.update(extra)
    return item


def _context(session=SESSION, contract=lvi.SOURCE_CONTRACT):
    return {
        "artifact_identity": "ctx:abc",
        "artifact_sha256": "0" * 64,
        "contract_version": contract,
        # Large nested non-record member must be skipped without materializing it.
        "external_research_context": {"blob": {f"k{i}": {"x": "y" * 64} for i in range(2000)}},
        "records": {
            "AAA": {
                "entity_class": "corporate", "share_status": "PROVIDER_REPORTED_LAGGED",
                "methods": {
                    "P/E_TTM": _method(7.5, warnings=[{"code": "non_recurring_research_candidate"}],
                                       valuation_consistency={"status": "INCONSISTENT",
                                                              "reason_codes": ["PE_EPS_TTM_WINDOW_MISMATCH"]}),
                    "EPS_TTM_PROXY_CURRENT_SHARES": _method(3000.0),
                    "P/B": _method(None, status="INPUT_BLOCKED", grant=None,
                                   blocker_reason_codes=["SHARE_COUNT_STALE"]),
                    "P/B_CURRENT_RESEARCH": _method(1.2, grant="G_LOCAL_OK", provider="VCI"),
                    "BVPS": _method(20000.0),
                    "ROE_TTM": _method(0.15),
                    "ROA_TTM": _method(0.05, grant=None),           # no grant ids -> fail closed
                    "EV/Sales": _method(2.0, grant="G_PUBLIC_ONLY"),  # LOCAL not allowed -> stripped
                },
            },
            "BBB": {"entity_class": "bank", "share_status": "PROVIDER_REPORTED_STALE",
                    "methods": {
                        "ROE_TTM": _method(0.2), "P/E_TTM": _method(None, status="INPUT_BLOCKED"),
                        # Older FY2024 engine method (provenance under formula/period_basis, no tier).
                        "P/B": {"value": 1.45, "status": "RESEARCH_USABLE", "period_basis": "2024",
                                "formula": "market_cap / shareholders_equity",
                                "share_basis": "CURRENT_SHARE_RESEARCH_PROXY"},
                        "P/B_CURRENT_RESEARCH": _method(1.19, provider="VCI", period_end="2026-03-31",
                                                        reporting_period="2026-Q1"),
                        "EV/Sales": {"value": 1.7, "status": "RESEARCH_USABLE", "period_basis": "2024",
                                     "formula": "(market_cap + debt - cash) / revenue"},
                    },
                    "denominator_integrity": {"multiples": [
                        {"method_id": "EV/Sales", "research_presentation_allowed": False},
                        {"method_id": "P/B_CURRENT_RESEARCH", "research_presentation_allowed": True},
                    ]}},
            "PNJ": {"entity_class": "corporate", "share_status": "PROVIDER_REPORTED_LAGGED",
                    "methods": {"P/E_TTM": _method(3.36), "ROE_TTM": _method(0.128), "BVPS": _method(25760.0)}},
        },
        "requested_at": f"{session}T15:00:00+07:00",
        "summary": {"n": 2},
    }


def _write_context(retained: Path, payload) -> Path:
    path = lvi.source_path(retained, SESSION)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_index_reads_pre_redaction_values_and_enforces_local_rights(tmp_path):
    _write_context(tmp_path, _context())
    index = lvi.build_local_valuation_index(tmp_path, SESSION, rights=RIGHTS)
    assert index["status"] == "AVAILABLE" and index["publication_surface"] == "LOCAL"
    assert index["ticker_count"] == 3
    rows = {row["ticker"]: row for row in index["rows"]}
    aaa = rows["AAA"]["metrics"]
    assert aaa["pe_ttm"]["value"] == 7.5
    assert aaa["pe_ttm"]["warnings"] == ["non_recurring_research_candidate"]
    assert aaa["pe_ttm"]["consistency_status"] == "INCONSISTENT"
    assert aaa["pe_ttm"]["share_basis_date"] == "2026-08-14"
    assert aaa["pe_ttm"]["reporting_period"] == "2026-Q3"
    # Inconsistent P/E-EPS window is surfaced as a do-not-pair warning, never silently paired.
    assert lvi.PE_EPS_BASIS_INCONSISTENT in rows["AAA"]["row_warnings"]
    assert lvi.PE_EPS_BASIS_INCONSISTENT in aaa["eps_ttm"]["warnings"]
    # P/B falls back to the next RESEARCH_USABLE method with its own source label.
    assert aaa["pb"]["value"] == 1.2 and aaa["pb"]["method"] == "P/B_CURRENT_RESEARCH"
    assert aaa["roe_ttm"]["value"] == 0.15
    # Fail-closed rights: missing grant ids and LOCAL-denied grant are stripped to None.
    assert aaa["roa_ttm"]["value"] is None
    assert aaa["roa_ttm"]["distribution_reason"]
    assert aaa["ev_sales"]["value"] is None
    # Non-usable engine status never becomes a value (no recomputation, missing != 0).
    assert rows["BBB"]["metrics"]["pe_ttm"]["value"] is None
    # Most recent fiscal period wins among usable P/B methods (2026-Q1 over FY2024).
    bbb = rows["BBB"]["metrics"]
    assert bbb["pb"]["value"] == 1.19 and bbb["pb"]["method"] == "P/B_CURRENT_RESEARCH"
    # Tierless engine methods expose their own period/formula, never an invented source.
    assert bbb["ev_sales"]["value"] == 1.7
    assert bbb["ev_sales"]["reporting_period"] == "2024"
    assert bbb["ev_sales"]["calculation_basis"].startswith("(market_cap")
    assert bbb["ev_sales"]["provider"] is None and bbb["ev_sales"]["tier"] is None
    assert index["coverage"] == {"pe_ttm": 2, "pb": 2, "eps_ttm": 1, "bvps": 2,
                                 "roe_ttm": 3, "roa_ttm": 0, "ev_sales": 1}
    # Screening eligibility reuses existing engine signals; values stay visible for observation.
    assert aaa["pe_ttm"]["screen_eligible"] is False
    assert lvi.PE_EPS_BASIS_INCONSISTENT in aaa["pe_ttm"]["screen_ineligible_reasons"]
    assert "WARNING:non_recurring_research_candidate" in aaa["pe_ttm"]["screen_ineligible_reasons"]
    assert aaa["eps_ttm"]["screen_eligible"] is False and aaa["eps_ttm"]["value"] == 3000.0
    assert aaa["pb"]["screen_eligible"] is True and aaa["roe_ttm"]["screen_eligible"] is True
    assert bbb["ev_sales"]["screen_eligible"] is False
    assert bbb["ev_sales"]["screen_ineligible_reasons"] == ["RESEARCH_PRESENTATION_NOT_ALLOWED"]
    # L2 2026-12-08: PNJ share count resolved (VCI 511,721,959 = HOSE outstanding; the ~275M
    # figure was a mixed-basis quarterly EPS sum), so no share-count review hold remains.
    pnj = rows["PNJ"]
    assert not pnj["review_hold"] and lvi.SHARE_COUNT_CONFLICT_UNRESOLVED not in pnj["row_warnings"]
    # The share-count resolution does not prove the price: price-based columns stay observe-only.
    assert pnj["price_basis_review"] and lvi.PRICE_BASIS_UNPROVEN in pnj["row_warnings"]
    assert pnj["metrics"]["pe_ttm"]["value"] == 3.36
    assert pnj["metrics"]["pe_ttm"]["screen_ineligible_reasons"] == [lvi.PRICE_BASIS_UNPROVEN]
    assert pnj["metrics"]["bvps"]["screen_eligible"] is True      # per-share, not price based
    assert pnj["metrics"]["roe_ttm"]["screen_eligible"] is True
    assert set(index["price_basis_reviews"]) == {"PNJ"}
    assert index["review_holds"] == {}
    assert index["screen_eligible_coverage"] == {"pe_ttm": 0, "pb": 2, "eps_ttm": 0, "bvps": 2,
                                                 "roe_ttm": 3, "roa_ttm": 0, "ev_sales": 0}
    assert index["authority"] == "DISPLAY_ONLY_NO_SCORE_NO_RANK_NO_TRADE_INSTRUCTION"
    assert index["artifact_identity"].startswith(lvi.CONTRACT_VERSION + ":")


def test_share_count_review_hold_still_blocks_share_based_screening(tmp_path, monkeypatch):
    monkeypatch.setattr(lvi, "UNRESOLVED_SHARE_COUNT_REVIEW", {"PNJ": "fixture hold"})
    monkeypatch.setattr(lvi, "UNRESOLVED_PRICE_BASIS_REVIEW", {})
    _write_context(tmp_path, _context())
    index = lvi.build_local_valuation_index(tmp_path, SESSION, rights=RIGHTS)
    pnj = {row["ticker"]: row for row in index["rows"]}["PNJ"]
    assert pnj["review_hold"] and lvi.SHARE_COUNT_CONFLICT_UNRESOLVED in pnj["row_warnings"]
    assert pnj["metrics"]["pe_ttm"]["value"] == 3.36
    assert pnj["metrics"]["pe_ttm"]["screen_ineligible_reasons"] == [lvi.SHARE_COUNT_CONFLICT_UNRESOLVED]
    assert pnj["metrics"]["bvps"]["screen_eligible"] is False
    assert pnj["metrics"]["roe_ttm"]["screen_eligible"] is True   # not share-count based


def test_index_fails_soft_on_missing_mismatched_or_wrong_contract(tmp_path):
    assert lvi.build_local_valuation_index(None, SESSION)["reason"] == "NO_RETAINED_EVIDENCE_ROOT"
    assert lvi.build_local_valuation_index(tmp_path, SESSION)["reason"] == "VALUATION_CONTEXT_MISSING"
    _write_context(tmp_path, _context(session="2026-12-03"))
    stale = lvi.build_local_valuation_index(tmp_path, SESSION, rights=RIGHTS)
    assert stale["status"] == "UNAVAILABLE" and stale["rows"] == []
    assert stale["reason"] == "VALUATION_CONTEXT_SESSION_MISMATCH:2026-12-03"
    other = tmp_path / "other"
    _write_context(other, _context(contract="something/v0"))
    assert lvi.build_local_valuation_index(other, SESSION, rights=RIGHTS)["reason"].startswith(
        "VALUATION_CONTEXT_CONTRACT_MISMATCH")


def test_public_projection_of_same_source_never_carries_values():
    record = _context()["records"]["AAA"]
    public = project_surface(record["methods"], surface="PUBLIC_DASHBOARD", rights=RIGHTS)
    for method_id, item in public.items():
        assert item.get("value") is None, method_id


def test_materialize_mounts_local_table_only_in_private_copy(tmp_path):
    runtime, web, output, op_dir = base._make_runtime_fixture(tmp_path)
    (web / lvi.MOUNT_PAGE).write_text(
        '<!DOCTYPE html><html><head></head><body><main class="vs-content">' + lvi.MOUNT_ANCHOR + '</div></main>'
        '<script src="data/build_info.js?v=old" defer></script></body></html>\n', encoding="utf-8")
    web_before = {p.relative_to(web).as_posix(): p.read_bytes() for p in web.rglob("*") if p.is_file()}
    retained = tmp_path / "retained"
    _write_context(retained, _context())
    rights = json.loads((ROOT / "config/provider_research_valuation_rights.json").read_text(encoding="utf-8"))
    rights = {**rights, "grants": list(rights.get("grants") or []) + RIGHTS["grants"]}
    import stocklookup_core.decision.private_owner_surface as pos
    original = pos.load_rights
    pos.load_rights = lambda *a, **k: rights
    try:
        result = base._materialize(
            session=SESSION, runtime_root=runtime, web_dir=web, output_dir=output,
            operation_dir=op_dir, retained_evidence_root=retained,
            explicit_held_tickers=["HPG"], ensure_runtime=False, run_dashboard_tools=False,
        )
    finally:
        pos.load_rights = original
    assert result["status"] == "READY"
    assert result["local_valuation_index"]["status"] == "AVAILABLE"
    assert result["local_valuation_index"]["view_mounted"] is True
    index = json.loads((output / "data/local_valuation_index.json").read_text(encoding="utf-8"))
    assert index["coverage"]["pe_ttm"] == 2
    assert (output / "data/local_valuation_index.js").read_text(encoding="utf-8").startswith(
        "window.LOCAL_VALUATION_INDEX = ")
    build_info = json.loads((output / "data/build_info.json").read_text(encoding="utf-8"))
    assert build_info["local_valuation_index"]["coverage"]["roe_ttm"] == 3
    html = (output / lvi.MOUNT_PAGE).read_text(encoding="utf-8")
    assert lvi.MOUNT_MARKER in html and "tblLocalValuation" in html
    assert html.index("tblLocalValuation") > html.index(lvi.MOUNT_ANCHOR)
    assert f"private-local-valuation.js?v={build_info['build_id']}" in html
    js = (output / "assets/js/private-local-valuation.js").read_text(encoding="utf-8")
    assert "if (!isLocalSurface()) return;" in js
    # The read-only market-dashboard checkout (public source) is byte-identical.
    web_after = {p.relative_to(web).as_posix(): p.read_bytes() for p in web.rglob("*") if p.is_file()}
    assert web_after == web_before
    # Idempotent re-mount.
    assert lvi.mount_local_valuation_view(output) is False


def test_local_index_module_stays_out_of_public_publication_paths():
    """Only the LOCAL private surface imports the index; no public publisher/runtime module does."""
    allowed = {"stocklookup_core/decision/private_owner_surface.py",
               "stocklookup_core/decision/private_local_valuation_index.py",
               # Offline, run by hand, writes only under the git-ignored .stocklookup/scratch.
               "tools/run_company_research_cards.py"}
    for path in ROOT.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(("tests/", ".")) or "/." in rel or rel in allowed:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        assert "private_local_valuation_index" not in text, rel


def test_local_valuation_js_has_reason_mapping_fallback_summary_and_mounts_asset(tmp_path):
    """LOCAL_VALUATION_JS explains blocker/ineligibility codes in Vietnamese, falls back cleanly, and summarizes coverage."""
    js = lvi.LOCAL_VALUATION_JS
    assert "var REASON_EXPLANATIONS = {" in js
    assert "function explainCode(" in js
    assert "return { code: code, viSao: code, canGi: \"\", known: false };" in js
    assert "function summarizeCoverage(" in js
    assert "function renderSummaryHtml(" in js
    assert "local-valuation-summary" in js
    assert "Top 3 nguyên nhân chặn phổ biến" in js
    assert "<b>Vì sao:</b>" in js
    assert "<b>Cần gì:</b>" in js
    assert '<details class="lv-reason' in js and "Lý do</summary>" in js
    assert 'var sortKey = "filled", sortDir = -1;' in js
    assert "#tblVownerScreen{table-layout:auto}" in lvi.SECTION_HTML
    assert "lv-raw-code" in js
    assert "if (!isLocalSurface()) return;" in js

    for expected_code in (
        "PROVIDER_STATEMENT_SCOPE_UNRESOLVED",
        "MARKET_CAP_MONETARY_BASIS_UNAVAILABLE",
        "EV_NCI_UNRESOLVED",
        "PROVIDER_FIELD_SEMANTIC_BLOCKED",
        "PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED",
        "PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED",
        "PROVIDER_TTM_QUARTER_GAP",
        "PROVIDER_FINANCIAL_PERIOD_STALE",
        "PROVIDER_MONETARY_BASIS_UNRESOLVED",
        "PRICE_SESSION_MISSING",
        "SECTOR_ENTITY_METHOD_NOT_SUPPORTED",
        "ENTITY_CLASS_UNRESOLVED",
        "NONPOSITIVE_DENOMINATOR_NOT_MEANINGFUL",
        "EXACT_EBITDA_COMPARABILITY_NOT_RETAINED",
        "WEIGHTED_AVERAGE_SHARES_UNAVAILABLE",
        "contradicted_by_official_exchange_share_observation",
        "invalidated_by_share_changing_event_after_observation",
        "vsdc_entitlement_notice_after_provider_observation",
        "EARNINGS_QUALITY:SINGLE_QUARTER_PROFIT_SPIKE",
        "EARNINGS_QUALITY:EARNINGS_NOT_BACKED_BY_CASH",
        "PRICE_BASIS_UNPROVEN_OBSERVE_ONLY",
        "PE_EPS_TTM_BASIS_INCONSISTENT_DO_NOT_PAIR",
        "RESEARCH_PRESENTATION_NOT_ALLOWED",
    ):
        assert f'"{expected_code}":' in js, expected_code

    page = tmp_path / lvi.MOUNT_PAGE
    page.write_text(
        '<!DOCTYPE html><html><head></head><body>' + lvi.MOUNT_ANCHOR + '</div></body></html>\n',
        encoding="utf-8",
    )
    assert lvi.mount_local_valuation_view(tmp_path) is True
    asset = tmp_path / "assets" / "js" / "private-local-valuation.js"
    assert asset.is_file()
    assert asset.read_text(encoding="utf-8") == js
    mounted_html = page.read_text(encoding="utf-8")
    assert 'id="local-valuation-summary"' in mounted_html
    assert lvi.mount_local_valuation_view(tmp_path) is False



def test_local_valuation_js_shows_vietnamese_provider_labels():
    from stocklookup_core.decision import private_local_valuation_index as module
    js = module.LOCAL_VALUATION_JS
    assert '"Algolab (tài khoản Owner)"' in js and '"Vietstock (tài khoản Owner)"' in js
    assert '"Nguồn: " + (cell.provider' not in js
    assert "providerLabel(cell.provider)" in js


def test_values_from_old_reports_stay_visible_but_leave_the_screens():
    def cell(**extra):
        return {"value": 1.0, "screen_eligible": True, "screen_ineligible_reasons": [], **extra}

    metrics = {"pb": cell(period_end="2026-03-31"), "bvps": cell(period_end="2026-09-30"),
               "ev_sales": cell(period_end=None, reporting_period="2024"), "roe_ttm": cell(period_end=None),
               "roa_ttm": cell(period_end="2026-06-30"), "pe_ttm": {"value": None}, "eps_ttm": None}
    out = lvi.apply_period_age({"status": "AVAILABLE", "session": "2026-12-25",
                                "rows": [{"ticker": "AAA", "metrics": metrics}]})
    for name in ("pb", "ev_sales"):
        assert metrics[name]["value"] == 1.0 and metrics[name]["screen_eligible"] is False
        assert metrics[name]["screen_ineligible_reasons"] == [lvi.PERIOD_TOO_OLD]
    assert all(metrics[name]["screen_eligible"] for name in ("bvps", "roe_ttm", "roa_ttm"))
    assert out["period_age_gate"]["cells_flagged"] == 2
    assert out["screen_eligible_coverage"]["pb"] == 0 and out["screen_eligible_coverage"]["bvps"] == 1
    assert lvi.apply_period_age({"status": "UNAVAILABLE"}) == {"status": "UNAVAILABLE"}
