from pathlib import Path

import pytest

from stocklookup_core.financial.q3_2026_successor_research import (
    FOOT_CODES, HPG_9M_2026_LINES, HPG_ALTERNATE_Q3_SHA256, HPG_CONSOLIDATED_Q3_SHA256,
    HPG_CONSOLIDATED_Q3_URL, HPG_Q3_2026_LINES, HPG_TEXT_LAYER_SNIPPET,
    PAN_SEPARATE_Q3_SHA256, POW_INCOME_COLUMNS, POW_OCF_COLUMNS, POW_Q3_SHA256,
    hpg_consolidated_statement_shadow, income_cross_foot, issuer_blocker, operating_cash_flow_cross_foot,
    EVF_INCOME_COLUMNS, evf_reviewed_page_research, evf_reviewed_statement_shadow,
    finance_company_income_cross_foot, pan_consolidated_statement_shadow,
    pow_consolidated_statement_shadow, pow_reviewed_page_research,
    source_receipt, ssi_consolidated_page_research, ssi_consolidated_statement_shadow,
    text_layer_fidelity, visual_income_shadow,
)


OBSERVED_AT = "2026-11-07T10:51:54+07:00"


def test_unfaithful_text_is_not_repaired_into_a_number():
    probed = text_layer_fidelity(HPG_TEXT_LAYER_SNIPPET)
    assert probed["faithful"] is False
    assert "TEXT_LAYER_NOT_SOURCE_FAITHFUL_NO_REPAIR" in probed["reason_codes"]
    assert "value" not in probed


def test_hpg_shadow_cross_foots_and_admits_no_official_fact():
    assert income_cross_foot(HPG_Q3_2026_LINES) == []
    assert income_cross_foot(HPG_9M_2026_LINES) == []
    out = hpg_consolidated_statement_shadow(observed_at=OBSERVED_AT)
    assert out["official_fact_admitted"] is False
    assert out["official_fact_admitted_count"] == 0
    assert out["valuation_use"] == "CLOSED"
    assert out["session_binding"] == "NOT_A_SEALED_SESSION_FACT"
    assert out["publication_date"] is None
    assert out["shadow_row_count"] == 6
    periods = {row["reporting_period"] for row in out["shadow_rows"]}
    assert periods == {"2026-Q3", "2026-9M"}
    q3_revenue = next(row for row in out["shadow_rows"] if row["reporting_period"] == "2026-Q3" and row["line_code"] == "10")
    nine_revenue = next(row for row in out["shadow_rows"] if row["reporting_period"] == "2026-9M" and row["line_code"] == "10")
    assert q3_revenue["value_vnd"] != nine_revenue["value_vnd"]
    assert all(row["official_fact_admitted"] is False and row["evidence_layer"] == "VISUAL_READ_NOT_BYTE_NATIVE" for row in out["shadow_rows"])
    assert out["columns"]["2026-9M"]["nine_month_promoted_to_standalone_quarter"] is False


def test_nine_month_label_cannot_become_a_quarter():
    statement = hpg_consolidated_statement_shadow(observed_at=OBSERVED_AT)
    refused = visual_income_shadow(
        receipt={"retained_shadow": True, "ticker": "HPG", "source_url": HPG_CONSOLIDATED_Q3_URL,
                 "sha256": statement["sha256"], "byte_length": statement["byte_length"]},
        page_text=HPG_TEXT_LAYER_SNIPPET, lines=HPG_9M_2026_LINES,
        period_kind="NINE_MONTH_CUMULATIVE", period_label="2026-Q3", pdf_page=6,
    )
    assert refused["shadow_rows"] == []
    assert "NINE_MONTH_CUMULATIVE_IS_NOT_Q3_STANDALONE" in refused["reason_codes"]
    assert refused["official_fact_admitted"] is False


def test_a_broken_cross_foot_emits_nothing():
    statement = hpg_consolidated_statement_shadow(observed_at=OBSERVED_AT)
    broken = dict(HPG_Q3_2026_LINES)
    broken["10"] += 1
    refused = visual_income_shadow(
        receipt={"retained_shadow": True, "ticker": "HPG", "source_url": HPG_CONSOLIDATED_Q3_URL,
                 "sha256": statement["sha256"], "byte_length": statement["byte_length"]},
        page_text=HPG_TEXT_LAYER_SNIPPET, lines=broken,
        period_kind="Q3_STANDALONE_UNREVIEWED", period_label="2026-Q3", pdf_page=6,
    )
    assert refused["shadow_rows"] == []
    assert "LINE_10_DOES_NOT_FOOT_01_MINUS_02" in refused["reason_codes"]


def test_receipt_stays_out_of_the_official_store():
    receipt = source_receipt(
        ticker="HPG", source_url=HPG_CONSOLIDATED_Q3_URL, pdf_bytes=b"%PDF-1.6\nnot-the-filing",
        observed_at=OBSERVED_AT,
    )
    assert receipt["official_store_adoption"] == "REFUSED"
    assert receipt["official_fact_admitted"] is False
    assert receipt["retained_shadow"] is True
    assert receipt["sha256"] != statement_sha()
    other = source_receipt(ticker="PAN", source_url="https://storage.thepangroup.vn/not-a-q3.pdf",
                           pdf_bytes=b"%PDF-1.6", observed_at=OBSERVED_AT)
    assert "NO_ADMITTED_HOST_FOR_THIS_STATEMENT" in other["reason_codes"]
    assert other["retained_shadow"] is False


def statement_sha():
    return hpg_consolidated_statement_shadow(observed_at=OBSERVED_AT)["sha256"]


def test_pow_keeps_reconciled_rows_and_rejects_the_one_dong_income_columns():
    current_quarter = dict(zip(FOOT_CODES, POW_INCOME_COLUMNS["2026-Q3"], strict=True))
    current_nine = dict(zip(FOOT_CODES, POW_INCOME_COLUMNS["2026-9M"], strict=True))
    assert current_quarter["61"] + current_quarter["62"] - current_quarter["60"] == 1
    assert current_nine["60"] - (current_nine["50"] - current_nine["51"] - current_nine["52"]) == 1
    assert income_cross_foot(current_quarter) == ["LINE_60_DOES_NOT_FOOT_61_PLUS_62"]
    assert income_cross_foot(current_nine) == ["LINE_60_DOES_NOT_FOOT_50_MINUS_51_MINUS_52"]
    assert income_cross_foot(dict(zip(FOOT_CODES, POW_INCOME_COLUMNS["2025-Q3"], strict=True))) == []
    assert income_cross_foot(dict(zip(FOOT_CODES, POW_INCOME_COLUMNS["2025-9M"], strict=True))) == []
    assert operating_cash_flow_cross_foot(POW_OCF_COLUMNS["2026-9M"]) == []
    assert operating_cash_flow_cross_foot(POW_OCF_COLUMNS["2025-9M"]) == []
    broken_cash = dict(POW_OCF_COLUMNS["2026-9M"])
    broken_cash["20"] += 1
    assert "LINE_20_DOES_NOT_FOOT_OPERATING_BRIDGE" in operating_cash_flow_cross_foot(broken_cash)


def test_pow_sha_and_scope_when_bytes_match():
    try:
        pow_consolidated_statement_shadow(pdf_bytes=b"%PDF-1.3\nnot-the-filing")
    except ValueError as exc:
        assert "POW_RETAINED_PDF_DOES_NOT_MATCH" in str(exc)
    else:
        raise AssertionError("wrong POW bytes were accepted")
    out = pow_reviewed_page_research()
    assert out["sha256"] == POW_Q3_SHA256
    assert out["official_fact_admitted"] is False
    assert out["valuation_use"] == "CLOSED"
    assert out["statement_scope"] == "consolidated"
    assert out["audit_or_review_status"] == "unreviewed"
    assert out["publication_precision"] == "DATE_ONLY"
    periods = {(row["metric"], row["period"]) for row in out["observations"]}
    assert ("revenue", "2026-Q3") not in periods
    assert ("net_income", "2026-9M") not in periods
    assert ("operating_cash_flow", "2026-9M") in periods
    assert ("operating_cash_flow", "2025-9M") in periods
    assert ("revenue", "2025-Q3") in periods
    assert len(out["observations"]) == 12
    assert out["gas_balance_is_not_cash_collection"] is True
    assert out["prior_research_lead"]["bytes_rechecked"] is False
    assert out["prior_research_lead"]["hub_memo_is_fact_authority"] is False
    amounts = {(row["metric"], row["period"]): row["value"] for row in out["observations"]}
    payable = amounts["trade_payable_pv_gas", "2026-09-30"]
    accrual = amounts["accrued_uninvoiced_gas_purchase", "2026-09-30"]
    assert payable + accrual != amounts["operating_cash_flow", "2026-9M"]
    assert all(row["value"] != 8870358006299 for row in out["observations"])
    assert out["operating_cash_flow_yoy_pct"] == -19.78
    assert out["rejected_income_columns"]["2026-Q3"] == ["LINE_60_DOES_NOT_FOOT_61_PLUS_62"]
    assert all(row["value"] != 2073116246766 for row in out["observations"])
    path = Path(r"T:\StockLookup\scratch\codex-product-gap-closeout-20261107\pow-q3-2026.pdf")
    if path.is_file():
        bound = pow_consolidated_statement_shadow(pdf_bytes=path.read_bytes())
        assert bound["observations"] == out["observations"]


def test_evf_reviewed_nine_month_rows_are_not_a_standalone_quarter_or_a_bank():
    for period in ("2026-9M", "2025-9M"):
        assert finance_company_income_cross_foot(EVF_INCOME_COLUMNS[period]) == []
    out = evf_reviewed_page_research()
    assert out["official_fact_admitted"] is False
    assert out["valuation_use"] == "CLOSED"
    assert out["entity_class"] == "finance_company"
    assert out["commercial_bank"] is False
    assert out["statement_scope"] == "separate"
    assert out["audit_or_review_status"] == "reviewed"
    assert out["standalone_quarter_column"] is False
    assert out["unit"] == "MILLION_VND"
    assert out["industrial_ratios"] == "NOT_APPLICABLE"
    assert len(out["observations"]) == 16
    assert {row["period"] for row in out["observations"]} == {"2026-9M", "2025-9M"}
    assert all(row["unit"] == "MILLION_VND" for row in out["observations"])
    assert out["net_income_yoy_pct"] == round(100 * (835339 / 736213 - 1), 2)
    assert out["pre_provision_profit_yoy_pct"] < 0
    assert out["credit_loss_provision_yoy_pct"] < 0
    try:
        evf_reviewed_statement_shadow(pdf_bytes=b"%PDF-1.3\nnot-the-filing")
    except ValueError as exc:
        assert "EVF_RETAINED_PDF_DOES_NOT_MATCH" in str(exc)
    else:
        raise AssertionError("wrong EVF bytes were accepted")
    path = Path(r"T:\StockLookup\scratch\codex-product-gap-closeout-20261107\evf-q3-2026-reviewed.pdf")
    if path.is_file():
        bound = evf_reviewed_statement_shadow(pdf_bytes=path.read_bytes())
        assert bound["observations"] == out["observations"]


def test_pan_segments_stay_on_the_consolidated_note_and_nine_month_profit_stays_rejected():
    path = Path(r"T:\StockLookup\scratch\codex-product-gap-closeout-20261107\pan-q3-2026.pdf")
    separate = Path(r"T:\StockLookup\scratch\grok-weekend-continuation-20261107\pan-q3-2026-separate.pdf")
    if not path.is_file():
        return
    out = pan_consolidated_statement_shadow(pdf_bytes=path.read_bytes())
    amounts = {(row["metric"], row["period"]): row["value"] for row in out["observations"]}
    assert amounts["segment_external_revenue_total", "2026-9M"] == 11431754137920
    assert out["rejected_income_columns"]["2026-9M"]
    assert ("attributable_net_income", "2026-9M") not in amounts
    assert out["holding_cash_sha256"] is None
    assert out["prior_research_lead"]["bytes_rechecked"] is True
    assert out["prior_research_lead"]["hub_memo_is_fact_authority"] is False
    if separate.is_file():
        bound = pan_consolidated_statement_shadow(
            pdf_bytes=path.read_bytes(), separate_pdf_bytes=separate.read_bytes(),
        )
        holding = {(row["metric"], row["period"]): row for row in bound["observations"]}
        assert holding["holding_cash_and_equivalents", "2026-09-30"]["value"] == 19968968615
        assert holding["holding_cash_and_equivalents", "2026-09-30"]["source_sha256"] == PAN_SEPARATE_Q3_SHA256
        assert bound["holding_company_short_term_borrowing"] == "REPORTED_LINE_321_RESEARCH_ONLY"
        assert holding["holding_short_term_borrowings_and_finance_lease_liabilities", "2026-09-30"]["value"] == 1754522600552
        assert holding["holding_short_term_related_party_borrowings", "2025-12-31"]["value"] == 1263840000000


def test_pan_holding_funding_stays_bound_to_exact_separate_filing_and_review_time(tmp_path, monkeypatch, capsys):
    import hashlib
    from stocklookup_core.financial import q3_2026_successor_research as research
    from tools.emit_weekend_current_research import OBSERVED_AT, pan_funding_packet, q3_artifact

    consolidated = tmp_path / "consolidated.pdf"
    separate = tmp_path / "separate.pdf"
    consolidated.write_bytes(b"consolidated filing identity")
    separate.write_bytes(b"separate filing identity")
    monkeypatch.setattr(research, "PAN_Q3_SHA256", hashlib.sha256(consolidated.read_bytes()).hexdigest())
    separate_sha = hashlib.sha256(separate.read_bytes()).hexdigest()
    monkeypatch.setattr(research, "PAN_SEPARATE_Q3_SHA256", separate_sha)

    before = q3_artifact(pan_pdf=consolidated)
    assert before["knowledge_available_at"] == OBSERVED_AT
    assert before["issuers"]["PAN"]["holding_company_short_term_borrowing"] == "SEPARATE_FILING_NOT_SUPPLIED"
    result = q3_artifact(pan_pdf=consolidated, pan_separate_pdf=separate)
    pan = result["issuers"]["PAN"]
    assert result["knowledge_available_at"] == research.PAN_FUNDING_REVIEWED_AT
    assert result["official_fact_admitted_count"] == 0
    assert pan["existing_consumer_usable"] is False and pan["valuation_use"] == "CLOSED"
    rows = [row for row in pan["observations"] if row.get("note") == "16"]
    assert {(row["period"], row["metric"], row["value"]) for row in rows} == {
        ("2026-09-30", "holding_short_term_borrowings_and_finance_lease_liabilities", 1754522600552),
        ("2025-12-31", "holding_short_term_borrowings_and_finance_lease_liabilities", 1519159655995),
        ("2026-09-30", "holding_short_term_related_party_borrowings", 1455992383562),
        ("2025-12-31", "holding_short_term_related_party_borrowings", 1263840000000),
    }
    assert all(row["source_sha256"] == separate_sha and row["statement_scope"] == "separate"
               and row["knowledge_available_at"] == result["knowledge_available_at"] for row in rows)
    assert {(row["pdf_page"], row.get("corroborating_pdf_page")) for row in rows} == {(6, 26), (26, None)}
    import json
    from tools.emit_weekend_current_research import main

    saved = tmp_path / "research.json"
    saved.write_text(json.dumps(result), encoding="utf-8")
    reasons_key = "separate_statement_funding_research"
    for cutoff, expected_count in (("2026-11-17T03:27:20Z", 0), ("2026-11-17T03:27:21Z", 4)):
        packet = pan_funding_packet(saved, cutoff=cutoff)
        field = packet["sections"]["stock"]["fields"][reasons_key]
        assert field["claim"] == "DATA_WARNING"
        view = field["value"]
        assert len(view["observations"]) == expected_count
        assert view["statement_basis"] == "SEPARATE_STATEMENT"
        assert view["research_use"] == "RESEARCH_ONLY" and view["vote_effect"] == "NON_VOTING"
        assert view["research_artifact_sha256"] == hashlib.sha256(saved.read_bytes()).hexdigest()
    assert view["publication_time"] is None
    assert {r["raw_label"] for r in view["observations"]} == {
        "Vay và nợ thuê tài chính ngắn hạn", "Vay bên liên quan (Thuyết minh số 25)",
    }
    assert all(r["currency"] == r["unit"] == "VND" and r["period_type"] == "BALANCE_INSTANT"
               and r["source_url"] == research.PAN_SEPARATE_Q3_URL for r in view["observations"])
    monkeypatch.setattr("sys.argv", ["emit_weekend_current_research", "--pan-funding-artifact", str(saved),
                                    "--cutoff", "2026-11-17T03:27:21Z"])
    assert main() == 0
    assert json.loads(capsys.readouterr().out) == packet

    with pytest.raises(ValueError, match="TIMEZONE_AWARE_CUTOFF_REQUIRED"):
        research.pan_funding_consultation(result, cutoff="2026-11-17")
    for key, wrong in (("statement_scope", "consolidated"), ("period", "2026-Q3"), ("unit", "million VND"),
                       ("source_sha256", "0" * 64), ("pdf_page", 7), ("value", float(rows[0]["value"])),
                       ("knowledge_available_at", "2026-09-30T00:00:00+07:00")):
        original = rows[0][key]
        rows[0][key] = wrong
        with pytest.raises(ValueError, match="PAN_FUNDING_OBSERVATIONS_INVALID"):
            research.pan_funding_consultation(result, cutoff=research.PAN_FUNDING_REVIEWED_AT)
        rows[0][key] = original
    pan["holding_cash_source_url"] = research.PAN_Q3_URL
    with pytest.raises(ValueError, match="PAN_FUNDING_SOURCE_BINDING_INVALID"):
        research.pan_funding_consultation(result, cutoff=research.PAN_FUNDING_REVIEWED_AT)

    separate.write_bytes(b"different separate filing")
    with pytest.raises(ValueError, match="PAN_SEPARATE_PDF_DOES_NOT_MATCH"):
        q3_artifact(pan_pdf=consolidated, pan_separate_pdf=separate)


def test_ssi_rows_are_securities_research_and_reject_a_different_hash():
    out = ssi_consolidated_page_research()
    amounts = {(row["metric"], row["period"]): row["value"] for row in out["observations"]}
    assert out["entity_class"] == "securities"
    assert out["industrial_ratios"] == "NOT_APPLICABLE"
    assert out["official_fact_admitted"] is False
    assert out["official_store_adoption"] == "REFUSED"
    assert out["nine_month_profit_after_tax"] == "OCR_DIGIT_AMBIGUOUS_NOT_EMITTED"
    assert amounts["net_income", "2026-Q3"] == amounts["pretax_profit", "2026-Q3"] - amounts["income_tax", "2026-Q3"]
    assert amounts["brokerage_revenue", "2026-Q3"] == 348933594669
    assert out["prior_research_lead"]["done_label_is_product_verified"] is False
    assert out["sha256"] == "caa48d6f0ec4122c12ba69f1c1c6a71c84cb8c53fec3ea57ce6f3655eaee2d09"
    try:
        ssi_consolidated_statement_shadow(pdf_bytes=b"%PDF-1.4\nnot-the-filing")
    except ValueError as exc:
        assert "SSI_RETAINED_PDF_DOES_NOT_MATCH" in str(exc)
    else:
        raise AssertionError("wrong SSI bytes were accepted")
    path = Path(r"T:\StockLookup\scratch\grok-weekend-continuation-20261107\ssi-q3-2026-consolidated.pdf")
    if path.is_file():
        assert ssi_consolidated_statement_shadow(pdf_bytes=path.read_bytes())["observations"] == out["observations"]


def test_hpg_alternate_pdf_does_not_replace_the_retained_statement():
    out = hpg_consolidated_statement_shadow(observed_at=OBSERVED_AT)
    assert out["sha256"] == HPG_CONSOLIDATED_Q3_SHA256
    assert out["shadow_row_count"] == 6
    assert out["alternate_document"]["retained_source_replaced"] is False
    assert out["alternate_document"]["bytes_rechecked"] is False
    assert out["alternate_document"]["reported_sha256"] == HPG_ALTERNATE_Q3_SHA256
    assert out["alternate_document"]["pdf_creation_is_not_a_pit_clock"] is True
    path = Path(r"T:\StockLookup\scratch\grok-weekend-continuation-20261107\hpg-q3-20261029-consolidated.pdf")
    if path.is_file():
        bound = hpg_consolidated_statement_shadow(observed_at=OBSERVED_AT, alternate_pdf_bytes=path.read_bytes())
        assert bound["sha256"] == HPG_CONSOLIDATED_Q3_SHA256
        assert bound["alternate_document"]["bytes_rechecked"] is True
        assert bound["shadow_rows"] == out["shadow_rows"]


def test_blocker_requires_a_reason_and_admits_nothing():
    blocked = issuer_blocker(ticker="EVF", reason_codes=["NO_ADMITTED_ISSUER_IR_HOST"])
    assert blocked["official_fact_admitted"] is False
    assert blocked["exact_statement_url"] is None
    try:
        issuer_blocker(ticker="SSI", reason_codes=[])
    except ValueError as exc:
        assert "BLOCKER_REQUIRES_A_REASON" in str(exc)
    else:
        raise AssertionError("empty blocker was accepted")


def test_pan_consolidated_packet_preserves_scope_period_identity_and_cutoff(tmp_path, monkeypatch, capsys):
    import hashlib
    import json
    from stocklookup_core.financial import q3_2026_successor_research as research
    from tools.emit_weekend_current_research import main, pan_funding_packet, q3_artifact

    consolidated = tmp_path / "group.pdf"
    separate = tmp_path / "parent.pdf"
    consolidated.write_bytes(b"consolidated reviewed identity")
    separate.write_bytes(b"separate reviewed identity")
    group_sha = hashlib.sha256(consolidated.read_bytes()).hexdigest()
    parent_sha = hashlib.sha256(separate.read_bytes()).hexdigest()
    monkeypatch.setattr(research, "PAN_Q3_SHA256", group_sha)
    monkeypatch.setattr(research, "PAN_SEPARATE_Q3_SHA256", parent_sha)
    saved = tmp_path / "research.json"
    saved.write_text(json.dumps(q3_artifact(pan_pdf=consolidated, pan_separate_pdf=separate)), encoding="utf-8")

    cutoff = research.PAN_CONSOLIDATED_RISK_REVIEWED_AT
    group_key = "consolidated_financial_risk_research"
    parent_key = "separate_statement_funding_research"
    args = dict(consolidated_pdf=consolidated, separate_pdf=separate)
    early = pan_funding_packet(saved, cutoff="2026-11-17T05:57:53Z", **args)
    early_fields = early["sections"]["stock"]["fields"]
    assert early_fields[group_key]["value"]["status"] == "UNAVAILABLE"
    assert early_fields[group_key]["value"]["observations"] == {}
    assert len(early_fields[parent_key]["value"]["observations"]) == 4

    original = pan_funding_packet(saved, cutoff=cutoff)
    packet = pan_funding_packet(saved, cutoff=cutoff, **args)
    fields = packet["sections"]["stock"]["fields"]
    assert fields[parent_key] == original["sections"]["stock"]["fields"][parent_key]
    assert fields[group_key]["claim"] == "DATA_WARNING"
    value = fields[group_key]["value"]
    assert value["status"] == "AVAILABLE" and value["statement_basis"] == "CONSOLIDATED_STATEMENT"
    assert value["research_use"] == "RESEARCH_ONLY" and value["vote_effect"] == "NON_VOTING"
    assert value["official_fact_admitted"] is False and value["valuation_use"] == "CLOSED"
    assert value["source"]["source_sha256"] == group_sha
    assert value["source"]["issuer_publication_date"] == "2026-10-27"
    assert value["source"]["publication_time"] is None
    observations = {name: {r["metric"]: r for r in rows} for name, rows in value["observations"].items()}
    balances = observations["balance_instants"]
    for day in ("2026-09-30", "2025-12-31"):
        amounts = {metric: row["values_vnd"][day] for metric, row in balances.items()}
        assert amounts["short_term_debt_and_finance_leases"] == sum(amounts[k] for k in (
            "short_term_bank_loans", "current_portion_long_term_loans", "other_short_term_loans", "current_finance_leases"
        ))
        assert amounts["total_debt_and_finance_leases"] == (
            amounts["short_term_debt_and_finance_leases"] + amounts["long_term_debt_and_finance_leases"]
        )
        assert amounts["cash_and_equivalents"] == amounts["cash"] + amounts["cash_equivalents"]
    assert balances["short_term_debt_and_finance_leases"]["pdf_page"] == 7
    assert balances["short_term_bank_loans"]["pdf_page"] == 32
    assert balances["term_deposits_outside_cash"]["pdf_page"] == 25
    cashflows = observations["cash_flows"]
    assert set(cashflows["operating_cash_flow"]["values_vnd"]) == {"2026-9M"}
    assert sum(cashflows[k]["values_vnd"]["2026-9M"] for k in (
        "operating_cash_flow", "investing_cash_flow", "financing_cash_flow"
    )) == cashflows["net_cash_movement"]["values_vnd"]["2026-9M"]
    assert value["excluded_cash_flow_comparator"]["comparison_eligible"] is False
    assert observations["quarter_income"]["borrowing_cost"]["values_vnd"]["2026-Q3"] == 68947805908
    assert observations["nine_month_income_as_printed"]["subsidiary_disposal_gain"]["pdf_page"] == 36
    bridge = value["separate_funding_reconciliation"]
    related = next(r for r in fields[parent_key]["value"]["observations"]
                   if r["metric"] == "holding_short_term_related_party_borrowings" and r["period"] == bridge["as_of"])
    assert bridge["statement_basis"] == "SEPARATE_STATEMENT"
    assert bridge["separate_source_sha256"] == related["source_sha256"] == parent_sha
    assert sum(row["principal_vnd"] for row in bridge["principal_by_named_lender"]) == related["value"]
    assert {row["group_roster_pdf_page"] for row in bridge["principal_by_named_lender"]} == {12, 14, 15}

    monkeypatch.setattr("sys.argv", ["emit_weekend_current_research", "--pan-funding-artifact", str(saved),
                                    "--cutoff", cutoff, "--pan-pdf", str(consolidated),
                                    "--pan-separate-pdf", str(separate)])
    assert main() == 0
    assert json.loads(capsys.readouterr().out) == packet
    with pytest.raises(ValueError, match="PAN_CONSOLIDATED_RISK_REQUIRES_BOTH_ORIGINALS"):
        pan_funding_packet(saved, cutoff=cutoff, consolidated_pdf=consolidated)
    for source, reason in ((consolidated, "PAN_RETAINED_PDF_DOES_NOT_MATCH"),
                           (separate, "PAN_SEPARATE_PDF_DOES_NOT_MATCH")):
        payload = source.read_bytes()
        source.write_bytes(payload + b"changed")
        with pytest.raises(ValueError, match=reason):
            pan_funding_packet(saved, cutoff=cutoff, **args)
        source.write_bytes(payload)
