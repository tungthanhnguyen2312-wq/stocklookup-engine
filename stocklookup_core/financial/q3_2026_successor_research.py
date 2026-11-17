"""Scoped Q3/2026 successor. It does not open the currency-refresh contract.

``financial_evidence_currency_refresh/v1`` still admits only FY2025 and
2026-H1/2026-Q2. Issuer IR still has no unreviewed-quarterly document type, so
this module does not call ``admit()`` and does not write the official document
store. A retained PDF can become a shadow research row only when an admitted
host served it, the text layer is not source-faithful (amounts are not
repaired), and the income identities cross-foot. ``official_fact_admitted``
stays false. Nine-month figures stay on their own period label.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping
from urllib.parse import urlsplit

from stocklookup_core.evidence.bitemporal_semantic_contract import _parse_aware
from stocklookup_core.evidence.bounded_json import canonical_bytes
from stocklookup_core.evidence.official_financial_source_discovery import prior_inbox_research_lead
from stocklookup_core.financial.q3_2026_research_freshness import classify_document

CONTRACT_VERSION = "q3_2026_successor_research/v1"
HPG_HOSTS = frozenset({"file.hoaphat.com.vn", "www.hoaphat.com.vn", "hoaphat.com.vn"})
HPG_CONSOLIDATED_Q3_URL = (
    "https://file.hoaphat.com.vn/hoaphat-com-vn/2026/11/bao-cao-tai-chinh-hop-nhat-quy-iii-2026.pdf"
)
HPG_CONSOLIDATED_Q3_SHA256 = "22a4061c9816d11121816377ea78ae99cf68928a75aa8bdcb15e7ded1bbf5ec9"
HPG_CONSOLIDATED_Q3_BYTES = 7200670
# Inbox #66 PDF. Same 36-page consolidated statement, different bytes. Not a replacement.
HPG_ALTERNATE_Q3_URL = (
    "https://file.hoaphat.com.vn/hoaphat-com-vn/2026/10/20261029-hpg-bctc-hop-nhat-quy-3-2026-va-giai-trinh.pdf"
)
HPG_ALTERNATE_Q3_SHA256 = "5e06426f238cf639061124556c833659b5336b9cfdb20837ae0a48d117e7bb6e"
HPG_ALTERNATE_Q3_BYTES = 20317398
HPG_ALTERNATE_Q3_PAGES = 36
# One mixed token from the pypdf extract of PDF page 6. It is evidence that the
# text layer remaps digits. It is not an amount and it is not repaired.
HPG_TEXT_LAYER_SNIPPET = "62.214.t87.236.97 6"
FOOT_CODES = ("01", "02", "10", "11", "20", "50", "51", "52", "60", "61", "62")
DISPLAY_METRICS = {"10": "revenue", "60": "net_income", "61": "attributable_net_income"}
_AMOUNTISH = re.compile(r"[0-9A-Za-z][0-9A-Za-z.]{4,}")

# Visual read of PDF page 6 (printed page 5), Mẫu B 02-DN/HN, consolidated,
# signed by management on 29 October 2026. Not a byte-native span.
HPG_Q3_2026_LINES = {
    "01": 62669083327239, "02": 454896090263, "10": 62214187236976,
    "11": 50291718592341, "20": 11922468644635, "50": 9108749304090,
    "51": 822816533926, "52": 20472307198, "60": 8265460462966,
    "61": 8217339610974, "62": 48120851992,
}
HPG_9M_2026_LINES = {
    "01": 171539239621771, "02": 1265302783241, "10": 170273936838530,
    "11": 139498612392469, "20": 30775324446061, "50": 27055617351061,
    "51": 3409198027423, "52": -99433606445, "60": 23745852930083,
    "61": 23582361859679, "62": 163491070404,
}


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def text_layer_fidelity(page_text: str) -> dict[str, Any]:
    """A mixed digit/letter amount token means the encoding is not source-faithful.

    The token is reported as a count only. This function never rewrites it into
    a number.
    """
    tokens = _AMOUNTISH.findall(page_text or "")
    mixed = [token for token in tokens if any(ch.isdigit() for ch in token) and any(ch.isalpha() for ch in token)]
    return {
        "faithful": not mixed and bool((page_text or "").strip()),
        "examined": bool((page_text or "").strip()),
        "mixed_token_count": len(mixed),
        "reason_codes": [] if not mixed and (page_text or "").strip() else (
            ["TEXT_LAYER_NOT_EXAMINED"] if not (page_text or "").strip()
            else ["TEXT_LAYER_NOT_SOURCE_FAITHFUL_NO_REPAIR"]
        ),
    }


def income_cross_foot(lines: Mapping[str, int]) -> list[str]:
    """Check the printed income identities. A failure blocks the shadow row."""
    if any(code not in lines or type(lines[code]) is not int for code in FOOT_CODES):
        return ["INCOME_CROSS_FOOT_INPUT_INCOMPLETE"]
    reasons = []
    if lines["10"] != lines["01"] - lines["02"]:
        reasons.append("LINE_10_DOES_NOT_FOOT_01_MINUS_02")
    if lines["20"] != lines["10"] - lines["11"]:
        reasons.append("LINE_20_DOES_NOT_FOOT_10_MINUS_11")
    if lines["60"] != lines["50"] - lines["51"] - lines["52"]:
        reasons.append("LINE_60_DOES_NOT_FOOT_50_MINUS_51_MINUS_52")
    if lines["60"] != lines["61"] + lines["62"]:
        reasons.append("LINE_60_DOES_NOT_FOOT_61_PLUS_62")
    return reasons


def source_receipt(*, ticker: str, source_url: str, pdf_bytes: bytes, observed_at: str) -> dict[str, Any]:
    """Record one download without adopting it into the official store."""
    parsed = urlsplit(source_url or "")
    host = (parsed.hostname or "").lower()
    pdf = bytes(pdf_bytes or b"")
    reasons = [
        "OUT_OF_FINANCIAL_EVIDENCE_CURRENCY_REFRESH_SCOPE",
        "UNREVIEWED_QUARTERLY_DOCUMENT_TYPE_NOT_DECLARED_FOR_ISSUER_IR",
    ]
    if str(ticker or "").upper() != "HPG" or host not in HPG_HOSTS:
        reasons.append("NO_ADMITTED_HOST_FOR_THIS_STATEMENT")
    if not pdf.startswith(b"%PDF"):
        reasons.append("NOT_A_PDF")
    if not observed_at:
        reasons.append("OBSERVED_AT_MISSING")
    retained = not any(code in reasons for code in (
        "NO_ADMITTED_HOST_FOR_THIS_STATEMENT", "NOT_A_PDF", "OBSERVED_AT_MISSING"))
    return {
        "contract_version": CONTRACT_VERSION,
        "ticker": str(ticker or "").upper(),
        "source_url": source_url,
        "host": host,
        "sha256": _sha(pdf) if pdf else None,
        "byte_length": len(pdf),
        "observed_at": observed_at or None,
        "knowledge_available_at": observed_at or None,
        "official_store_adoption": "REFUSED",
        "official_fact_admitted": False,
        "retained_shadow": retained,
        "reason_codes": reasons,
    }


def bind_retained_hpg_statement(receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Bind the receipt only to the one consolidated PDF located on the IR index."""
    matched = (
        receipt.get("retained_shadow") is True
        and receipt.get("ticker") == "HPG"
        and receipt.get("source_url") == HPG_CONSOLIDATED_Q3_URL
        and receipt.get("sha256") == HPG_CONSOLIDATED_Q3_SHA256
        and receipt.get("byte_length") == HPG_CONSOLIDATED_Q3_BYTES
    )
    return {
        "status": "BOUND" if matched else "NOT_BOUND",
        "reason_codes": [] if matched else ["NOT_THE_RETAINED_HPG_CONSOLIDATED_Q3_STATEMENT"],
        "sha256": HPG_CONSOLIDATED_Q3_SHA256 if matched else None,
    }


def visual_income_shadow(
    *,
    receipt: Mapping[str, Any],
    page_text: str,
    lines: Mapping[str, int],
    period_kind: str,
    period_label: str,
    pdf_page: int,
) -> dict[str, Any]:
    """One column of one statement. Official admission stays closed."""
    binding = bind_retained_hpg_statement(receipt)
    fidelity = text_layer_fidelity(page_text)
    foot = income_cross_foot(lines)
    classification = classify_document(document_kind=period_kind, period_label=period_label)
    reasons = list(classification["reason_codes"]) + list(binding["reason_codes"]) + list(fidelity["reason_codes"]) + foot
    nine_month_as_quarter = period_kind == "NINE_MONTH_CUMULATIVE" and str(period_label).endswith("-Q3")
    quarter_as_nine_month = period_kind == "Q3_STANDALONE_UNREVIEWED" and str(period_label).endswith("-9M")
    if nine_month_as_quarter or quarter_as_nine_month:
        reasons.append("PERIOD_KIND_DOES_NOT_MATCH_PERIOD_LABEL")
    if fidelity.get("faithful"):
        reasons.append("FAITHFUL_TEXT_REQUIRES_THE_ROW_MATCHER_NOT_A_VISUAL_SHADOW")
    display = []
    allowed = (
        binding["status"] == "BOUND"
        and not foot
        and not fidelity.get("faithful")
        and fidelity.get("examined")
        and not nine_month_as_quarter
        and not quarter_as_nine_month
        and period_kind in {"Q3_STANDALONE_UNREVIEWED", "NINE_MONTH_CUMULATIVE"}
        and pdf_page == 6
    )
    if allowed:
        for code, metric in DISPLAY_METRICS.items():
            display.append({
                "line_code": code,
                "canonical_metric": metric,
                "value_vnd": lines[code],
                "currency": "VND",
                "unit_scale": 1,
                "reporting_period": period_label,
                "period_kind": period_kind,
                "statement_scope": "consolidated",
                "audit_or_review_status": "unreviewed",
                "evidence_layer": "VISUAL_READ_NOT_BYTE_NATIVE",
                "pdf_page": pdf_page,
                "official_fact_admitted": False,
                "valuation_use": "CLOSED",
                "existing_consumer_usable": False,
            })
    else:
        reasons.append("SHADOW_ROW_NOT_EMITTED")
    return {
        "contract_version": CONTRACT_VERSION,
        "classification": classification,
        "text_layer": fidelity,
        "cross_foot_reason_codes": foot,
        "official_fact_admitted": False,
        "valuation_use": "CLOSED",
        "candidate_only": True,
        "session_binding": "NOT_A_SEALED_SESSION_FACT",
        "nine_month_promoted_to_standalone_quarter": False,
        "shadow_rows": display,
        "reason_codes": list(dict.fromkeys(reasons)),
    }


def hpg_consolidated_statement_shadow(*, observed_at: str, alternate_pdf_bytes: bytes | None = None) -> dict[str, Any]:
    """The one retained HPG consolidated Q3/2026 chain, both period columns."""
    receipt = {
        "contract_version": CONTRACT_VERSION,
        "ticker": "HPG",
        "source_url": HPG_CONSOLIDATED_Q3_URL,
        "host": "file.hoaphat.com.vn",
        "sha256": HPG_CONSOLIDATED_Q3_SHA256,
        "byte_length": HPG_CONSOLIDATED_Q3_BYTES,
        "observed_at": observed_at,
        "knowledge_available_at": observed_at,
        "official_store_adoption": "REFUSED",
        "official_fact_admitted": False,
        "retained_shadow": True,
        "retention_note": "BYTES_RETAINED_OUTSIDE_GIT_SHA256_MEASURED",
        "reason_codes": [
            "OUT_OF_FINANCIAL_EVIDENCE_CURRENCY_REFRESH_SCOPE",
            "UNREVIEWED_QUARTERLY_DOCUMENT_TYPE_NOT_DECLARED_FOR_ISSUER_IR",
        ],
    }
    q3 = visual_income_shadow(
        receipt=receipt, page_text=HPG_TEXT_LAYER_SNIPPET, lines=HPG_Q3_2026_LINES,
        period_kind="Q3_STANDALONE_UNREVIEWED", period_label="2026-Q3", pdf_page=6,
    )
    nine = visual_income_shadow(
        receipt=receipt, page_text=HPG_TEXT_LAYER_SNIPPET, lines=HPG_9M_2026_LINES,
        period_kind="NINE_MONTH_CUMULATIVE", period_label="2026-9M", pdf_page=6,
    )
    rows = q3["shadow_rows"] + nine["shadow_rows"]
    alternate_sha = ""
    if alternate_pdf_bytes is not None:
        if (_sha(alternate_pdf_bytes) != HPG_ALTERNATE_Q3_SHA256
                or len(alternate_pdf_bytes) != HPG_ALTERNATE_Q3_BYTES):
            raise ValueError("HPG_ALTERNATE_PDF_DOES_NOT_MATCH")
        alternate_sha = HPG_ALTERNATE_Q3_SHA256
    return {
        "contract_version": CONTRACT_VERSION,
        "ticker": "HPG",
        "source_url": HPG_CONSOLIDATED_Q3_URL,
        "host": "file.hoaphat.com.vn",
        "sha256": HPG_CONSOLIDATED_Q3_SHA256,
        "byte_length": HPG_CONSOLIDATED_Q3_BYTES,
        "knowledge_available_at": observed_at,
        "document_date_printed": "2026-10-29",
        "publication_date": None,
        "statement_scope": "consolidated",
        "form": "B02-DN/HN",
        "assurance": "unreviewed_management_signed_no_review_report_in_front_matter",
        "pdf_page": 6,
        "printed_page": 5,
        "official_store_adoption": "REFUSED",
        "official_fact_admitted": False,
        "official_fact_admitted_count": 0,
        "valuation_use": "CLOSED",
        "existing_consumer_usable": False,
        "session_binding": "NOT_A_SEALED_SESSION_FACT",
        "press_release_used_as_statement": False,
        "parent_pdf_not_fetched": "https://file.hoaphat.com.vn/hoaphat-com-vn/2026/10/20261029-hpg-bctc-cong-ty-me-quy-3-2026-va-giai-trinh.pdf",
        "columns": {"2026-Q3": q3, "2026-9M": nine},
        "shadow_row_count": len(rows),
        "shadow_rows": rows,
        "alternate_document": {
            **prior_inbox_research_lead(
                issue=66,
                reported_sha256=HPG_ALTERNATE_Q3_SHA256,
                byte_sha256=alternate_sha,
            ),
            "source_url": HPG_ALTERNATE_Q3_URL,
            "byte_length": HPG_ALTERNATE_Q3_BYTES,
            "pages": HPG_ALTERNATE_Q3_PAGES,
            "same_page_count_as_retained": True,
            "page_6_gross_revenue_and_deduction_match_retained_text": True,
            "retained_source_replaced": False,
            "new_shadow_rows": 0,
            "pdf_creation_is_not_a_pit_clock": True,
        },
    }


SSI_Q3_URL = (
    "https://www.ssi.com.vn/upload/files/IR/20261030_SSI_Bao_cao_tai_chinh_hop_nhat_Quy_3_nam_2026.pdf"
)
SSI_Q3_SHA256 = "caa48d6f0ec4122c12ba69f1c1c6a71c84cb8c53fec3ea57ce6f3655eaee2d09"
SSI_Q3_BYTES = 7752865
# Clean digit reads. A glyph that tesseract rendered as a superscript is not repaired into a row.
SSI_Q3_IDENTITY = {
    "pretax_profit": 1388580831356,
    "income_tax": 263589877632,
    "net_income": 1124990953724,
    "attributable_net_income": 1124923539033,
    "noncontrolling_interest_profit": 67414691,
}
SSI_PAGE_ROWS = (
    ("unrealized_pretax_profit", "2026-Q3", -141339414386, 11),
    ("interest_expense", "2026-Q3", 849687392269, 10),
    ("interest_expense", "2025-Q3", 686978549811, 10),
    ("interest_expense", "2026-9M", 2369337866416, 10),
    ("fvtpl_gain", "2026-Q3", 1378024703909, 8),
    ("fvtpl_coupon_dividend", "2026-Q3", 519732670550, 8),
    ("htm_interest", "2026-Q3", 140056391467, 8),
    ("loan_and_receivable_interest", "2026-Q3", 1115199256167, 8),
    ("loan_and_receivable_interest", "2025-Q3", 1005982654334, 8),
    ("brokerage_revenue", "2026-Q3", 348933594669, 8),
    ("brokerage_revenue", "2025-Q3", 921757004957, 8),
    ("pretax_profit", "2026-9M", 4510978786990, 11),
)


def securities_income_identity(lines: Mapping[str, int]) -> list[str]:
    """Q3 consolidated identity for a securities company. Not an industrial statement."""
    needed = tuple(SSI_Q3_IDENTITY)
    if any(code not in lines or type(lines[code]) is not int for code in needed):
        return ["SECURITIES_INCOME_IDENTITY_INCOMPLETE"]
    reasons = []
    if lines["net_income"] != lines["pretax_profit"] - lines["income_tax"]:
        reasons.append("NET_INCOME_DOES_NOT_FOOT_PRETAX_MINUS_TAX")
    if lines["net_income"] != lines["attributable_net_income"] + lines["noncontrolling_interest_profit"]:
        reasons.append("NET_INCOME_DOES_NOT_FOOT_PARENT_PLUS_NCI")
    return reasons


def ssi_consolidated_page_research() -> dict[str, Any]:
    """Rows re-read from the IR consolidated PDF. Nine-month profit after tax stays out."""
    reasons = securities_income_identity(SSI_Q3_IDENTITY)
    rows = []
    if not reasons:
        for metric, value in SSI_Q3_IDENTITY.items():
            rows.append({
                "metric": metric, "period": "2026-Q3", "value": value, "unit": "VND", "pdf_page": 11,
            })
    for metric, period, value, page in SSI_PAGE_ROWS:
        rows.append({"metric": metric, "period": period, "value": value, "unit": "VND", "pdf_page": page})
    amounts = {(row["metric"], row["period"]): row["value"] for row in rows}
    current_brokerage = amounts.get(("brokerage_revenue", "2026-Q3"))
    prior_brokerage = amounts.get(("brokerage_revenue", "2025-Q3"))
    brokerage_yoy = None
    if isinstance(current_brokerage, int) and isinstance(prior_brokerage, int) and prior_brokerage:
        brokerage_yoy = round(100 * (current_brokerage / prior_brokerage - 1), 2)
    return {
        "ticker": "SSI",
        "source_url": SSI_Q3_URL,
        "sha256": SSI_Q3_SHA256,
        "byte_length": SSI_Q3_BYTES,
        "research_kind": "UNREVIEWED_CONSOLIDATED_SECURITIES",
        "evidence_layer": "OCR_CLEAN_DIGIT_READ",
        "source_role": "ISSUER_IR_PDF_HOST_NOT_AN_APPROVED_OFFICIAL_ROUTE",
        "entity_class": "securities",
        "commercial_bank": False,
        "issuer_disclosure_date": "2026-10-30",
        "publication_precision": "DATE_ONLY",
        "audit_or_review_status": "unreviewed",
        "statement_scope": "consolidated",
        "unit": "VND",
        "income_form": "B02-CTCK/HN",
        "period_end": "2026-09-30",
        "session_binding": "NOT_A_SEALED_SESSION_FACT",
        "official_fact_admitted": False,
        "official_store_adoption": "REFUSED",
        "valuation_use": "CLOSED",
        "common_shareholder_pb": "UNAVAILABLE",
        "existing_consumer_usable": False,
        "industrial_ratios": "NOT_APPLICABLE",
        "normalized_eps": "NOT_COMPUTED",
        "observations": rows,
        "rejected_identity": reasons,
        "brokerage_revenue_yoy_pct": brokerage_yoy,
        "nine_month_profit_after_tax": "OCR_DIGIT_AMBIGUOUS_NOT_EMITTED",
        "margin_loan_and_borrowing_position": "NOT_RE_READ_THIS_PASS",
        "prior_research_lead": prior_inbox_research_lead(
            issue=109, reported_sha256=SSI_Q3_SHA256, byte_sha256=SSI_Q3_SHA256,
        ),
    }


def ssi_consolidated_statement_shadow(*, pdf_bytes: bytes) -> dict[str, Any]:
    """Bind the IR consolidated filing. A different endpoint's 403 does not erase this file."""
    if _sha(pdf_bytes) != SSI_Q3_SHA256 or len(pdf_bytes) != SSI_Q3_BYTES:
        raise ValueError("SSI_RETAINED_PDF_DOES_NOT_MATCH")
    return ssi_consolidated_page_research()


def issuer_blocker(*, ticker: str, reason_codes: list[str]) -> dict[str, Any]:
    if not reason_codes:
        raise ValueError("BLOCKER_REQUIRES_A_REASON")
    return {
        "contract_version": CONTRACT_VERSION,
        "ticker": ticker,
        "status": "BLOCKED",
        "official_fact_admitted": False,
        "valuation_use": "CLOSED",
        "exact_statement_url": None,
        "reason_codes": list(reason_codes),
    }


# Exact visual review of HOSE PDF page 8, in FOOT_CODES order.
PAN_INCOME_COLUMNS = {
    "2026-Q3": (
        4111272326123, 53769711450, 4057502614673, 3302330076444, 755172538229,
        340839371347, 5258066320, -155310834, 335736615861, 195756189127, 139980426734,
    ),
    "2025-Q3": (
        5212102498828, 74001160129, 5138101338699, 4122954757832, 1015146580867,
        304850710456, 41579736668, -3107923193, 266378896981, 156192900845, 110185996136,
    ),
    "2026-9M": (
        11694900115257, 256760945596, 11438139169661, 9170431501769, 2267707667892,
        1483766186014, 108997134749, 11249172231, 1363519879034, 963087575991, 400432303042,
    ),
}
PAN_Q3_URL = (
    "https://staticfile.hsx.vn/Uploads/UploadDocuments/2508740/"
    "20261027%20-%20PAN%20-%20BCTC%20Hop%20nhat%20Q3%202026%20kem%20giai%20trinh%20%28signed%29.pdf"
)
PAN_Q3_SHA256 = "d7e1422fcda668eb640abbdc73f1194380241e81c6ed9d33a5ef6e3ead0366b1"
PAN_SEPARATE_Q3_URL = (
    "https://staticfile.hsx.vn/Uploads/UploadDocuments/2508740/"
    "20261027%20-%20PAN%20-%20BCTC%20Rieng%20Q3%202026%20kem%20giai%20trinh%20(signed).pdf"
)
PAN_SEPARATE_Q3_SHA256 = "e96209fff482c472253d64a76eca12ce94184d5de04edc679e5f884191aceb00"
# Note 28.1, PDF page 40. External revenue only. The four amounts sum to the printed total.
PAN_SEGMENT_EXTERNAL_REVENUE = (
    ("segment_agri_external_revenue", 3962207992705),
    ("segment_seafood_external_revenue", 6229358654574),
    ("segment_packaged_food_external_revenue", 1240136581550),
    ("segment_other_external_revenue", 50909091),
)
PAN_HOLDING_CASH = 19968968615
PAN_FUNDING_REVIEWED_AT = "2026-11-17T10:27:21+07:00"
# Exact visual observations from the SHA-pinned separate filing. Code 321 on
# PDF page 6 agrees with Note 16's printed short-term subtotal on PDF page 26.
PAN_HOLDING_SHORT_TERM_FUNDING = (
    ("2026-09-30", 1754522600552, 1455992383562),
    ("2025-12-31", 1519159655995, 1263840000000),
)


def _pan_holding_funding_rows() -> list[dict[str, Any]]:
    rows = []
    for period, short_term_total, related_party in PAN_HOLDING_SHORT_TERM_FUNDING:
        context = {
            "period": period, "unit": "VND", "statement_scope": "separate",
            "source_sha256": PAN_SEPARATE_Q3_SHA256, "note": "16",
            "evidence_layer": "VISUAL_READ_NOT_BYTE_NATIVE",
            "knowledge_available_at": PAN_FUNDING_REVIEWED_AT,
        }
        rows.extend((
            {**context, "metric": "holding_short_term_borrowings_and_finance_lease_liabilities",
             "value": short_term_total, "pdf_page": 6, "line_code": "321", "corroborating_pdf_page": 26},
            {**context, "metric": "holding_short_term_related_party_borrowings",
             "value": related_party, "pdf_page": 26},
        ))
    return rows


def pan_funding_consultation(artifact: Mapping[str, Any], *, cutoff: str) -> dict[str, Any]:
    """Project the four reviewed separate-statement rows into current research."""
    boundary = _parse_aware(cutoff)
    if boundary is None:
        raise ValueError("TIMEZONE_AWARE_CUTOFF_REQUIRED")
    issuers = artifact.get("issuers")
    pan = issuers.get("PAN") if isinstance(issuers, Mapping) else None
    if (artifact.get("contract_version") != CONTRACT_VERSION
            or artifact.get("session_binding") != "NOT_A_SEALED_SESSION_FACT"
            or type(artifact.get("official_fact_admitted_count")) is not int
            or artifact["official_fact_admitted_count"] != 0
            or artifact.get("knowledge_available_at") != PAN_FUNDING_REVIEWED_AT
            or not isinstance(pan, Mapping)
            or pan.get("ticker") != "PAN"
            or pan.get("holding_cash_sha256") != PAN_SEPARATE_Q3_SHA256
            or pan.get("holding_cash_source_url") != PAN_SEPARATE_Q3_URL
            or pan.get("holding_funding_reviewed_at") != PAN_FUNDING_REVIEWED_AT
            or pan.get("audit_or_review_status") != "unreviewed"
            or pan.get("official_fact_admitted") is not False
            or pan.get("existing_consumer_usable") is not False
            or pan.get("valuation_use") != "CLOSED"):
        raise ValueError("PAN_FUNDING_SOURCE_BINDING_INVALID")

    expected = _pan_holding_funding_rows()
    metrics = tuple(row["metric"] for row in expected)
    rows = pan.get("observations")
    if not isinstance(rows, list) or any(not isinstance(row, Mapping) for row in rows):
        raise ValueError("PAN_FUNDING_OBSERVATIONS_INVALID")
    selected = [row for row in rows if row.get("metric") in metrics]
    if sorted(map(canonical_bytes, selected)) != sorted(map(canonical_bytes, expected)):
        raise ValueError("PAN_FUNDING_OBSERVATIONS_INVALID")

    result = {
        "status": "UNAVAILABLE", "observations": [], "knowledge_cutoff": cutoff,
        "statement_basis": "SEPARATE_STATEMENT", "research_use": "RESEARCH_ONLY",
        "vote_effect": "NON_VOTING", "official_fact_admitted": False,
        "valuation_use": "CLOSED", "reason_codes": ["REVIEW_AFTER_CONSULTATION_CUTOFF"],
    }
    if boundary < _parse_aware(PAN_FUNDING_REVIEWED_AT):
        return result

    columns = {"2026-09-30": "Ngày 30 tháng 9 năm 2026", "2025-12-31": "Ngày 31 tháng 12 năm 2025"}
    result.update(
        status="AVAILABLE", reason_codes=[], publication_time=None,
        audit_or_review_status="unreviewed",
        observations=[
            {**row, "source_url": PAN_SEPARATE_Q3_URL, "currency": "VND", "period_type": "BALANCE_INSTANT",
             "reported_column_label": columns[row["period"]],
             "raw_label": ("Vay và nợ thuê tài chính ngắn hạn" if "line_code" in row
                           else "Vay bên liên quan (Thuyết minh số 25)")}
            for row in expected
        ],
        interpretation=[
            "Code 321 is the holding company's reported short-term borrowings and finance lease liabilities.",
            "The Note 16 related-party balance is a component of code 321 and must not be added to it.",
        ],
        funding_questions=[
            "What are the related-party renewal terms and the holding company's available liquidity?",
            "What is the current third-party maturity schedule and how much funding is secured?",
            "What survives consolidation and elimination of intercompany balances?",
        ],
    )
    return result


PAN_CONSOLIDATED_RISK_REVIEWED_AT = "2026-11-17T12:57:54+07:00"

# Each row records the exact visible label, PDF page, code or note, and amounts
# in the order of the table's columns. These are visual observations on pinned bytes.
_PAN_GROUP_BALANCES = (
    ("short_term_debt_and_finance_leases", "Vay và nợ thuê tài chính ngắn hạn", 7, "321", 4135575472285, 3234961964724),
    ("long_term_debt_and_finance_leases", "Vay và nợ thuê tài chính dài hạn", 7, "339", 227414485669, 455740727612),
    ("total_debt_and_finance_leases", "TỔNG CỘNG", 32, "21", 4362989957954, 3690702692336),
    ("short_term_bank_loans", "Vay ngắn hạn từ ngân hàng", 32, "21", 3860948672285, 2997595059738),
    ("current_portion_long_term_loans", "Vay dài hạn đến hạn trả", 32, "21", 271126800000, 204885830243),
    ("other_short_term_loans", "Vay từ bên khác", 32, "21", 3500000000, 29143663059),
    ("current_finance_leases", "Nợ thuê tài chính", 32, "21", 0, 3337411684),  # Current column prints a dash.
    ("long_term_bank_loans", "Vay dài hạn từ ngân hàng", 32, "21", 227414485669, 455740727612),
    ("cash_and_equivalents", "Tiền và các khoản tương đương tiền", 5, "110", 1360001965980, 2626720406458),
    ("cash", "Tiền", 5, "111", 1280789562019, 1589797640496),
    ("cash_equivalents", "Các khoản tương đương tiền", 5, "112", 79212403961, 1036922765962),
    ("term_deposits_outside_cash", "Tiền gửi có kỳ hạn", 25, "5", 3321456327298, 2255778992583),
    ("short_term_held_to_maturity", "Đầu tư nắm giữ đến ngày đáo hạn ngắn hạn", 5, "123", 3923209519063, 2302061262746),
    ("related_party_loan_assets", "Cho vay bên liên quan (Thuyết minh số 27)", 25, "5, 27", 47493169858, 46282270163),
    ("operating_lease_under_one_year", "Dưới 1 năm", 43, "29", 12153540896, 22961281667),
    ("operating_lease_one_to_five_years", "Từ 1 đến 5 năm", 43, "29", 28638777890, 59436345012),
    ("operating_lease_over_five_years", "Trên 5 năm", 43, "29", 103888910158, 316846066570),
    ("operating_lease_total_as_printed", "TỔNG CỘNG", 43, "29", 144681228943, 399243693249),
)

_PAN_GROUP_CASH_FLOWS = (
    ("operating_cash_flow", "Lưu chuyển tiền thuần từ (sử dụng vào) hoạt động kinh doanh", 9, "20",
     -619520988619, 5576732880830),
    ("receivables_cash_movement", "Giảm (tăng) các khoản phải thu", 9, "09", -2803360221257, -1303643001296),
    ("inventory_cash_movement", "Giảm (tăng) hàng tồn kho", 9, "10", -1099450415124, -655840408792),
    ("payables_cash_movement", "(Giảm) tăng các khoản phải trả", 9, "11", 2319729336747, -745400699651),
    ("trading_securities_cash_movement", "Giảm (tăng) chứng khoán kinh doanh", 9, "13", -466460826934, 7667901759001),
    ("cash_interest_paid", "Tiền lãi vay đã trả", 9, "14", -177128822009, -372182762044),
    ("investing_cash_flow", "Lưu chuyển tiền thuần từ (sử dụng vào) hoạt động đầu tư", 9, "30",
     182463423039, -72894301681),
    ("investments_recovered", "Tiền thu hồi đầu tư vốn vào đơn vị khác", 9, "26", 1591980276088, 60000000),
    ("financing_cash_flow", "Lưu chuyển tiền thuần từ hoạt động tài chính", 10, "40", -832746795035, -5726222708023),
    ("borrowing_proceeds", "Tiền thu từ đi vay", 10, "33", 6497790535131, 14380119803120),
    ("principal_repaid", "Tiền trả nợ gốc vay", 10, "34", -6529121877286, -19729979502978),
    ("dividends_paid", "Cổ tức đã trả", 10, "36", -801415452880, -376363008165),
    ("net_cash_movement", "Lưu chuyển tiền thuần trong kỳ", 10, "50", -1269804360615, -222384128874),
    ("cash_fx_translation", "Ảnh hưởng của thay đổi tỷ giá hối đoái quy đổi ngoại tệ", 10, "61", 3085920137, 0),
)


def _pan_risk_rows(rows, columns):
    return [
        {"metric": metric, "raw_label": label, "pdf_page": page, "line_or_note": anchor,
         "values_vnd": dict(zip(columns, amounts, strict=True))}
        for metric, label, page, anchor, *amounts in rows
    ]


def pan_consolidated_risk_consultation(*, pdf_bytes: bytes, separate_pdf_bytes: bytes, cutoff: str) -> dict[str, Any]:
    """Project exact consolidated filing evidence for the existing offline PAN packet."""
    if _sha(pdf_bytes) != PAN_Q3_SHA256:
        raise ValueError("PAN_RETAINED_PDF_DOES_NOT_MATCH")
    if _sha(separate_pdf_bytes) != PAN_SEPARATE_Q3_SHA256:
        raise ValueError("PAN_SEPARATE_PDF_DOES_NOT_MATCH")
    boundary = _parse_aware(cutoff)
    if boundary is None:
        raise ValueError("TIMEZONE_AWARE_CUTOFF_REQUIRED")
    result = {
        "status": "UNAVAILABLE", "knowledge_cutoff": cutoff,
        "statement_basis": "CONSOLIDATED_STATEMENT", "research_use": "RESEARCH_ONLY",
        "vote_effect": "NON_VOTING", "official_fact_admitted": False, "valuation_use": "CLOSED",
        "reason_codes": ["REVIEW_AFTER_CONSULTATION_CUTOFF"], "observations": {},
    }
    if boundary < _parse_aware(PAN_CONSOLIDATED_RISK_REVIEWED_AT):
        return result

    income = {period: dict(zip(FOOT_CODES, values, strict=True)) for period, values in PAN_INCOME_COLUMNS.items()}
    q3, prior_q3, ytd = (income[period] for period in ("2026-Q3", "2025-Q3", "2026-9M"))
    result.update(
        status="AVAILABLE", reason_codes=[], currency="VND", unit="VND",
        source={
            "filing": "061.26/PAN-CV", "exchange_attachment_id": "2508740", "ticker": "PAN",
            "source_url": PAN_Q3_URL, "source_sha256": PAN_Q3_SHA256, "pdf_page_count": 43,
            "evidence_layer": "VISUAL_READ_NOT_BYTE_NATIVE", "assurance": "UNAUDITED_INTERIM",
            "issuer_publication_date": "2026-10-27", "publication_precision": "DATE_ONLY",
            "publication_time": None, "publication_pdf_page": 1,
            "knowledge_available_at": PAN_CONSOLIDATED_RISK_REVIEWED_AT,
        },
        observations={
            "balance_instants": _pan_risk_rows(_PAN_GROUP_BALANCES, ("2026-09-30", "2025-12-31")),
            "cash_flows": _pan_risk_rows((row[:-1] for row in _PAN_GROUP_CASH_FLOWS), ("2026-9M",)),
            "quarter_income": _pan_risk_rows((
                ("net_revenue", "Doanh thu thuần về bán hàng và cung cấp dịch vụ", 8, "10", q3["10"], prior_q3["10"]),
                ("gross_profit", "Lợi nhuận gộp về bán hàng và cung cấp dịch vụ", 8, "20", q3["20"], prior_q3["20"]),
                ("pretax_profit", "Tổng lợi nhuận kế toán trước thuế", 8, "50", q3["50"], prior_q3["50"]),
                ("profit_after_tax", "Lợi nhuận sau thuế thu nhập doanh nghiệp", 8, "60", q3["60"], prior_q3["60"]),
                ("parent_attributable_profit", "Phần thuộc về các cổ đông Công ty mẹ", 8, "61", q3["61"], prior_q3["61"]),
                ("borrowing_cost", "Chi phí đi vay", 8, "24", 68947805908, 89130531403),
                ("selling_expenses", "Chi phí bán hàng", 8, "25", 302650139617, 565376745666),
                ("administrative_expenses", "Chi phí quản lý doanh nghiệp", 8, "26", 115064506289, 155760101874),
                ("current_income_tax_expense", "Chi phí thuế TNDN hiện hành", 8, "51", q3["51"], prior_q3["51"]),
                ("deferred_income_tax_expense", "Chi phí thuế TNDN hoãn lại", 8, "52", q3["52"], prior_q3["52"]),
            ), ("2026-Q3", "2025-Q3")),
            "nine_month_income_as_printed": _pan_risk_rows((
                ("pretax_profit", "Tổng lợi nhuận kế toán trước thuế", 8, "50", ytd["50"], 848313443737),
                ("profit_after_tax", "Lợi nhuận sau thuế thu nhập doanh nghiệp", 8, "60", ytd["60"], 724316240835),
                ("borrowing_cost", "Chi phí đi vay", 8, "24", 162302211755, 342105543414),
                ("interest_and_bond_issue_cost", "Chi phí lãi vay, phát hành trái phiếu", 36, "25", 162302211753, 342105543414),
                ("subsidiary_disposal_gain", "Lãi thanh lý Công ty con", 36, "23.2", 561507166021, 0),
            ), ("2026-9M", "2025-9M")),
        },
        excluded_cash_flow_comparator={
            "comparison_eligible": False, "reason_code": "PRINTED_CASH_FLOW_PERIOD_CONFLICT",
            "printed_duration_months": 3,
            "rows": _pan_risk_rows(
                ((*row[:4], row[-1]) for row in _PAN_GROUP_CASH_FLOWS), ("2025-09-30_AS_PRINTED",)
            ),
        },
        separate_funding_reconciliation={
            "as_of": "2026-09-30", "currency": "VND", "principal_pdf_page": 34,
            "separate_source_sha256": PAN_SEPARATE_Q3_SHA256, "separate_source_url": PAN_SEPARATE_Q3_URL,
            "consolidation_policy_pdf_page": 20, "statement_basis": "SEPARATE_STATEMENT",
            "basis": "Separate Note 25 names five lenders with non-zero principal. Each is listed as a "
                     "consolidated subsidiary. The intra-group elimination policy applies to these balances. "
                     "The elimination journal and the subsidiaries' underlying external funding remain unverified.",
            "principal_by_named_lender": [
                {"lender": lender, "principal_vnd": principal, "group_roster_pdf_page": page}
                for lender, principal, page in (
                    ("Công ty Cổ phần Thực phẩm PAN", 872840000000, 12),
                    ("Công ty Cổ phần PAN Farm", 232152383562, 12),
                    ("Công ty Cổ phần Giống cây trồng miền Nam", 87000000000, 15),
                    ("Công ty Cổ phần Khử trùng Việt Nam", 250000000000, 14),
                    ("Công ty Cổ phần PAN - Hulic", 14000000000, 14),
                )
            ],
        },
        evidence_limits=[
            {"pdf_pages": [8, 9, 10, 19], "issue": "The cash-flow comparison says three months in 2025, but the "
             "column includes opening-year cash and matches nine-month PBT. Preserve the comparative as printed, "
             "exclude it from period comparisons, and leave standalone Q3 2026 cash flows unavailable."},
            {"pdf_pages": [18, 19], "issue": "The balance comparatives are carried from the audited 2025 "
             "year-end accounts. Changes in consolidation perimeter and 2026 accounting presentation limit "
             "like-for-like comparisons."},
            {"pdf_pages": [8, 36, 43], "issue": "Keep the existing 2026 nine-month income cross-foot rejection. "
             "Printed PAT differs by VND 1 from parent plus non-controlling profit, borrowing cost differs by VND 2 "
             "from Note 25, and the Note 29 operating lease total differs by VND 1 from its buckets."},
            {"pdf_pages": [5, 25, 38], "issue": "Cash equivalents are bank deposits of up to three months original "
             "maturity. Code 123 includes the term-deposit line and other held-to-maturity assets. Note 27's "
             "related-party balance is a loan asset, including accrued interest. Cash accessibility, pledges, "
             "early withdrawal rights and the timing of deposit maturities remain unverified."},
            {"pdf_pages": [7, 32, 43], "issue": "Note 21 reports the current portion and bank/other categories. "
             "The instrument-level maturity and security schedule remains unavailable. Note 29 operating lease "
             "commitments are separate from finance lease liabilities."},
        ],
        interpretation=[
            {"pdf_pages": [5, 7, 25, 32], "inference": "Debt migrated toward short maturities and cash coverage "
             "weakened. Term deposits are a potential buffer subject to accessibility and maturity."},
            {"pdf_pages": [8, 9, 10], "inference": "Positive nine-month earnings coexist with operating cash "
             "outflow. Receivables and inventory absorbed cash, partly offset by payables. Large reported debt "
             "proceeds and principal payments indicate frequent funding turnover. Their net does not reconcile "
             "the change in debt stocks without a perimeter and non-cash movement bridge."},
            {"pdf_pages": [8, 18, 36, 43], "inference": "The nine-month subsidiary disposal gain materially "
             "lifts reported PBT. The signed report records Bibica and Bibica Capital leaving the group on March 27. "
             "The disposal gain is pretax. Q3 profit increased alongside lower sales and gross profit, lower "
             "selling and administrative expenses, lower borrowing costs and a smaller tax charge. Management "
             "cites gains in selected operating segments and better parent financial results. The evidence does "
             "not establish recurring earnings."},
            {"pdf_pages": [20, 32, 37, 38], "inference": "The filing eliminates intra-group balances on consolidation. "
             "The separate-statement related-party liability and consolidated borrowing categories answer distinct "
             "questions. Neither Note 21 nor Note 27 provides a lender-level elimination bridge. The difference "
             "between parent and group borrowing balances has no elimination attribution."},
        ],
        funding_questions=[
            "Which borrowings mature in the next 30, 90 and 180 days by entity and lender, and which facilities are committed or secured?",
            "Which deposits are unencumbered, withdrawable and transferable within the group before each maturity?",
            "What are the renewal and repayment terms of the five intra-group lines, and do the lending subsidiaries rely on external funding to support them?",
            "How do disposals, other non-cash movements and financing proceeds bridge opening to closing group debt?",
            "Can PAN confirm the period of the 2025 cash-flow comparator and provide standalone Q3 cash flows and a like-for-like earnings bridge?",
        ],
    )
    return result


def pan_consolidated_statement_shadow(*, pdf_bytes: bytes, separate_pdf_bytes: bytes | None = None) -> dict[str, Any]:
    """Materialize display-only observations for the exact visually reviewed filing."""
    if _sha(pdf_bytes) != PAN_Q3_SHA256:
        raise ValueError("PAN_RETAINED_PDF_DOES_NOT_MATCH")

    rows = []
    rejected_columns = {}
    for period, values in PAN_INCOME_COLUMNS.items():
        lines = dict(zip(FOOT_CODES, values, strict=True))
        reasons = income_cross_foot(lines)
        if reasons:
            rejected_columns[period] = reasons
            continue
        for code, metric in DISPLAY_METRICS.items():
            rows.append({
                "metric": metric, "period": period, "value": lines[code],
                "unit": "VND", "pdf_page": 8, "line_code": code,
            })

    point_in_time = "2026-09-30"
    for metric, period, value, unit, page in (
        ("total_equity", point_in_time, 9414380321367, "VND", 7),
        ("noncontrolling_interest", point_in_time, 3855460149352, "VND", 7),
        ("issued_shares", point_in_time, 258072996, "shares", 34),
        ("treasury_shares", point_in_time, 7399830, "shares", 34),
        ("outstanding_shares", point_in_time, 250673166, "shares", 34),
        ("net_inventory", point_in_time, 4331055601966, "VND", 26),
        ("net_inventory", "2025-12-31", 3179033807421, "VND", 26),
        ("operating_cash_flow", "2026-9M", -619520988619, "VND", 9),
        ("receivables_cash_movement", "2026-9M", -2803360221257, "VND", 9),
        ("inventory_cash_movement", "2026-9M", -1099450415124, "VND", 9),
        ("pretax_disposal_gain", "2026-9M", 561507166021, "VND", 36),
    ):
        rows.append({"metric": metric, "period": period, "value": value, "unit": unit, "pdf_page": page})
    segment_total = sum(value for _, value in PAN_SEGMENT_EXTERNAL_REVENUE)
    if segment_total != 11431754137920:
        raise ValueError("PAN_SEGMENT_EXTERNAL_REVENUE_DOES_NOT_FOOT")
    for metric, value in PAN_SEGMENT_EXTERNAL_REVENUE:
        rows.append({
            "metric": metric, "period": "2026-9M", "value": value, "unit": "VND",
            "pdf_page": 40, "statement_scope": "consolidated_segment",
        })
    rows.append({
        "metric": "segment_external_revenue_total", "period": "2026-9M", "value": segment_total,
        "unit": "VND", "pdf_page": 40, "statement_scope": "consolidated_segment",
    })
    holding_cash_bound = False
    if separate_pdf_bytes is not None:
        if _sha(separate_pdf_bytes) != PAN_SEPARATE_Q3_SHA256:
            raise ValueError("PAN_SEPARATE_PDF_DOES_NOT_MATCH")
        rows.append({
            "metric": "holding_cash_and_equivalents", "period": "2026-09-30",
            "value": PAN_HOLDING_CASH, "unit": "VND", "pdf_page": 5,
            "statement_scope": "separate", "source_sha256": PAN_SEPARATE_Q3_SHA256,
        })
        rows.extend(_pan_holding_funding_rows())
        holding_cash_bound = True

    amounts = {(row["metric"], row["period"]): row["value"] for row in rows}
    equity = amounts["total_equity", point_in_time] - amounts["noncontrolling_interest", point_in_time]
    shares = amounts["outstanding_shares", point_in_time]
    if amounts["issued_shares", point_in_time] - amounts["treasury_shares", point_in_time] != shares:
        raise ValueError("PAN_SHARE_NOTE_DOES_NOT_RECONCILE")
    price = 16900
    return {
        "ticker": "PAN",
        "source_url": PAN_Q3_URL,
        "sha256": PAN_Q3_SHA256,
        "evidence_layer": "VISUAL_READ_NOT_BYTE_NATIVE",
        "source_role": "EXCHANGE_HOSTED_ISSUER_DISCLOSURE_ATTACHMENT",
        "issuer_disclosure_date": "2026-10-27",
        "publication_precision": "DATE_ONLY",
        "retained_at": "2026-11-07T09:01:04Z",
        "audit_or_review_status": "unreviewed",
        "statement_scope": "consolidated",
        "session_binding": "NOT_A_SEALED_SESSION_FACT",
        "official_fact_admitted": False,
        "valuation_use": "CLOSED",
        "existing_consumer_usable": False,
        "observations": rows,
        "rejected_income_columns": rejected_columns,
        "revenue_yoy_pct": round(100 * (amounts["revenue", "2026-Q3"] / amounts["revenue", "2025-Q3"] - 1), 2),
        "parent_profit_yoy_pct": round(100 * (
            amounts["attributable_net_income", "2026-Q3"] / amounts["attributable_net_income", "2025-Q3"] - 1
        ), 2),
        "common_shareholder_pb": "UNAVAILABLE",
        "prior_research_lead": prior_inbox_research_lead(
            issue=150, reported_sha256=PAN_Q3_SHA256, byte_sha256=PAN_Q3_SHA256,
        ),
        "rejected_nine_month_income_line_10_matches_segment_note_total": (
            PAN_INCOME_COLUMNS["2026-9M"][FOOT_CODES.index("10")] == 11438139169661
        ),
        "holding_company_short_term_borrowing": (
            "REPORTED_LINE_321_RESEARCH_ONLY" if holding_cash_bound else "SEPARATE_FILING_NOT_SUPPLIED"
        ),
        "holding_funding_reviewed_at": PAN_FUNDING_REVIEWED_AT if holding_cash_bound else None,
        "holding_cash_source_url": PAN_SEPARATE_Q3_URL if holding_cash_bound else None,
        "holding_cash_sha256": PAN_SEPARATE_Q3_SHA256 if holding_cash_bound else None,
        "book_sensitivity": {
            "kind": "CROSS_DATE_ILLUSTRATION",
            "book_date": point_in_time,
            "reference_price_session": "2026-11-06",
            "reference_price_basis": "CURRENT_DESCRIPTIVE_DNSE_REST_ADJUSTED_RETROSPECTIVE_RAW_AS_TRADED_NOT_PROMOTED",
            "reference_price_source": "decision:PAN:5339b11b31869af6",
            "reference_price_vnd": price,
            "quarter_end_shares": shares,
            "derived_equity_excluding_nci_vnd": equity,
            "illustrative_multiple": price * shares / equity,
            "reason_codes": [
                "RECONCILED_PARENT_EQUITY_METHOD_NOT_ADMITTED",
                "SHARE_CONTINUITY_THROUGH_PRICE_SESSION_UNPROVEN",
                "RAW_PRICE_BASIS_NOT_BOUND",
            ],
        },
    }


# Printed cash-flow codes. Line 16 is absent on this statement and is not invented.
_OCF_ADJUSTMENT = ("1", "2", "3", "04", "05", "6", "7")
_OCF_BRIDGE = ("8", "09", "10", "11", "12", "13", "14", "15", "17")


def operating_cash_flow_cross_foot(lines: Mapping[str, int]) -> list[str]:
    """Reconcile indirect operating cash flow without using an income-statement column."""
    needed = (*_OCF_ADJUSTMENT, *_OCF_BRIDGE, "20")
    if any(code not in lines or type(lines[code]) is not int for code in needed):
        return ["OPERATING_CASH_FLOW_CROSS_FOOT_INPUT_INCOMPLETE"]
    reasons = []
    if lines["8"] != sum(lines[code] for code in _OCF_ADJUSTMENT):
        reasons.append("LINE_08_DOES_NOT_FOOT_ADJUSTMENTS")
    if lines["20"] != sum(lines[code] for code in _OCF_BRIDGE):
        reasons.append("LINE_20_DOES_NOT_FOOT_OPERATING_BRIDGE")
    return reasons


POW_Q3_URL = (
    "https://staticfile.hsx.vn/Uploads/UploadDocuments/2510748/"
    "20261030%20-%20POW%20-%20BCTC%20HN%20Q3.2026.pdf"
)
POW_Q3_SHA256 = "c423af37737c4fb9ec1df98ff7b0145488f103a9667db5215aacd848ac12bcfb"
# Issuer-site PDF in Inbox #111. Different bytes from the retained HOSE filing.
POW_INBOX_ISSUER_PDF_SHA256 = "ec37fd3aca86baab0167e5c90f5e30c930a95e9f558eb316431b4afec74b10a8"
# Visual read of PDF page 8, Mẫu B 02-DN/HN. FOOT_CODES order. The text layer is not used.
POW_INCOME_COLUMNS = {
    "2026-Q3": (
        16772209338395, 35309657, 16772174028738, 14460963526725, 2311210502013,
        2414031200864, 264579538441, 76335415657, 2073116246766, 1859571515433, 213544731334,
    ),
    "2025-Q3": (
        7855188738891, 0, 7855188738891, 6564435636945, 1290753101946,
        1011826163428, 63448641579, 0, 948377521849, 809300749571, 139076772278,
    ),
    "2026-9M": (
        49405538196735, 35309657, 49405502887078, 40704201296076, 8701301591002,
        7743502646042, 768090471308, 76846458593, 6898565716142, 6434493112525, 464072603617,
    ),
    "2025-9M": (
        25404267937149, 0, 25404267937149, 22129728253869, 3274539683280,
        2332117178740, 154529139499, -4385813849, 2181973853090, 1856808001611, 325165851479,
    ),
}
# Visual read of PDF page 10, Mẫu B 03-DN/HN, indirect method. Nine-month columns only.
POW_OCF_COLUMNS = {
    "2026-9M": {
        "1": 7743502646042, "2": 2914951688624, "3": -187835162208, "04": -91338511310,
        "05": -1106693891039, "6": 1569009965027, "7": 0, "8": 10841596735136,
        "09": -10695294079903, "10": -516740475711, "11": 4485469971400, "12": 60934634228,
        "13": 0, "14": -685789088103, "15": -527074441481, "17": -224122149460,
        "20": 2738981106106,
    },
    "2025-9M": {
        "1": 2332117178740, "2": 2133062844670, "3": 336710508500, "04": 266135429886,
        "05": -635500696480, "6": 411031425707, "7": 0, "8": 4843556691023,
        "09": 1453805734294, "10": -469338827413, "11": -2905408694950, "12": 1177734207429,
        "13": 0, "14": -380417324190, "15": -125156592660, "17": -180544591090,
        "20": 3414230602443,
    },
}


def pow_reviewed_page_research() -> dict[str, Any]:
    """Rows read from the retained POW pages. Callers still have to match the PDF SHA."""
    rows = []
    rejected_columns = {}
    for period, values in POW_INCOME_COLUMNS.items():
        lines = dict(zip(FOOT_CODES, values, strict=True))
        reasons = income_cross_foot(lines)
        if reasons:
            rejected_columns[period] = reasons
            continue
        for code, metric in DISPLAY_METRICS.items():
            rows.append({
                "metric": metric, "period": period, "value": lines[code],
                "unit": "VND", "pdf_page": 8, "line_code": code,
            })

    for period, lines in POW_OCF_COLUMNS.items():
        reasons = operating_cash_flow_cross_foot(lines)
        if reasons:
            rejected_columns[period + ":operating_cash_flow"] = reasons
            continue
        rows.append({
            "metric": "operating_cash_flow", "period": period, "value": lines["20"],
            "unit": "VND", "pdf_page": 10, "line_code": "20",
        })
    # Note 15 and Note 18 balances. They are not cash collected and are not added together.
    for metric, period, value, page in (
        ("trade_payable_pv_gas", "2026-09-30", 9597456727354, 29),
        ("trade_payable_pv_gas", "2026-01-01", 4690622795164, 29),
        ("accrued_uninvoiced_gas_purchase", "2026-09-30", 2213344253594, 30),
        ("accrued_uninvoiced_gas_purchase", "2026-01-01", 1759162249417, 30),
    ):
        rows.append({
            "metric": metric, "period": period, "value": value, "unit": "VND", "pdf_page": page,
            "balance_not_cash_collection": True,
        })

    amounts = {(row["metric"], row["period"]): row["value"] for row in rows}
    current_ocf = amounts.get(("operating_cash_flow", "2026-9M"))
    prior_ocf = amounts.get(("operating_cash_flow", "2025-9M"))
    ocf_yoy = None
    if isinstance(current_ocf, int) and isinstance(prior_ocf, int) and prior_ocf:
        ocf_yoy = round(100 * (current_ocf / prior_ocf - 1), 2)
    return {
        "ticker": "POW",
        "source_url": POW_Q3_URL,
        "sha256": POW_Q3_SHA256,
        "research_kind": "COMPARATIVE_INCOME_AND_OPERATING_CASH_FLOW",
        "evidence_layer": "VISUAL_READ_NOT_BYTE_NATIVE",
        "source_role": "EXCHANGE_HOSTED_ISSUER_DISCLOSURE_ATTACHMENT",
        "issuer_disclosure_date": "2026-10-30",
        "publication_precision": "DATE_ONLY",
        "document_signature_time": "2026-10-30T16:40:59+07:00",
        "retention": "LOCAL_PDF_SHA256_MATCHES_CODEX_CLOSEOUT_RECEIPT",
        "audit_or_review_status": "unreviewed",
        "statement_scope": "consolidated",
        "unit": "VND",
        "income_form": "B02-DN/HN",
        "cash_flow_form": "B03-DN/HN",
        "cash_flow_method": "INDIRECT",
        "period_start_printed": "2026-01-01",
        "period_end": "2026-09-30",
        "session_binding": "NOT_A_SEALED_SESSION_FACT",
        "official_fact_admitted": False,
        "official_store_adoption": "REFUSED",
        "valuation_use": "CLOSED",
        "common_shareholder_pb": "UNAVAILABLE",
        "existing_consumer_usable": False,
        "text_layer": "NOT_SOURCE_FAITHFUL_NO_REPAIR",
        "observations": rows,
        "rejected_income_columns": rejected_columns,
        "operating_cash_flow_yoy_pct": ocf_yoy,
        "loan_and_lease_lines_excluded": ["321", "339"],
        "gas_balance_is_not_cash_collection": True,
        "pv_gas_receivable_pdf_not_bound": "INBOX_111_GAS_PDF_NOT_REDOWNLOADED",
        "prior_research_lead": {
            **prior_inbox_research_lead(
                issue=111,
                reported_sha256=POW_INBOX_ISSUER_PDF_SHA256,
                byte_sha256=POW_Q3_SHA256,
            ),
            "retained_hose_pdf_checked_instead": True,
            "retained_sha256": POW_Q3_SHA256,
        },
    }


EVF_Q3_SHA256 = "ace221dd37e1fd6e3036d6d5df431a43902246903b96a88b6a626dfcdf4b8475"
EVF_Q3_URL = (
    "https://www.evnfc.vn/storage/app/media/anh_ban_lanh_dao/"
    "20261026%20-%20EVF%20-%20Bao%20cao%20tai%20chinh%20Q3%202026%20soat%20xet%201.pdf"
)
EVF_DISCLOSURE_URL = "https://www.evnfc.vn/index.php/tin-co-dong/reviewed-financial-statements-q3-2026"
EVF_INCOME_LINES = (
    "interest_income", "interest_expense", "net_interest_income", "pre_provision_profit",
    "credit_loss_provision", "pretax_profit", "tax", "net_income",
)
# Visual read of PDF page 11 (printed page 10), million VND. Nine-month columns only.
EVF_INCOME_COLUMNS = {
    "2026-9M": {
        "interest_income": 5839452, "interest_expense": 4126903, "net_interest_income": 1712549,
        "pre_provision_profit": 1469579, "credit_loss_provision": 433809,
        "pretax_profit": 1035770, "tax": 200431, "net_income": 835339,
    },
    "2025-9M": {
        "interest_income": 4026565, "interest_expense": 2593169, "net_interest_income": 1433396,
        "pre_provision_profit": 1546421, "credit_loss_provision": 641834,
        "pretax_profit": 904587, "tax": 168374, "net_income": 736213,
    },
}


def finance_company_income_cross_foot(lines: Mapping[str, int]) -> list[str]:
    """Check the reviewed finance-company identities. This is not an industrial income statement."""
    if any(code not in lines or type(lines[code]) is not int for code in EVF_INCOME_LINES):
        return ["FINANCE_COMPANY_INCOME_CROSS_FOOT_INPUT_INCOMPLETE"]
    reasons = []
    if lines["net_interest_income"] != lines["interest_income"] - lines["interest_expense"]:
        reasons.append("NET_INTEREST_DOES_NOT_FOOT")
    if lines["pretax_profit"] != lines["pre_provision_profit"] - lines["credit_loss_provision"]:
        reasons.append("PRETAX_DOES_NOT_FOOT_PRE_PROVISION_MINUS_CREDIT_PROVISION")
    if lines["net_income"] != lines["pretax_profit"] - lines["tax"]:
        reasons.append("NET_INCOME_DOES_NOT_FOOT_PRETAX_MINUS_TAX")
    return reasons


def evf_reviewed_page_research() -> dict[str, Any]:
    """Nine-month reviewed rows. There is no standalone third-quarter column on the page."""
    rows = []
    rejected_columns = {}
    for period, lines in EVF_INCOME_COLUMNS.items():
        reasons = finance_company_income_cross_foot(lines)
        if reasons:
            rejected_columns[period] = reasons
            continue
        for metric in EVF_INCOME_LINES:
            rows.append({
                "metric": metric, "period": period, "value": lines[metric],
                "unit": "MILLION_VND", "pdf_page": 11,
            })
    amounts = {(row["metric"], row["period"]): row["value"] for row in rows}

    def _yoy(metric: str):
        current = amounts.get((metric, "2026-9M"))
        prior = amounts.get((metric, "2025-9M"))
        if not isinstance(current, int) or not isinstance(prior, int) or not prior:
            return None
        return round(100 * (current / prior - 1), 2)

    return {
        "ticker": "EVF",
        "source_url": EVF_Q3_URL,
        "disclosure_url": EVF_DISCLOSURE_URL,
        "sha256": EVF_Q3_SHA256,
        "research_kind": "REVIEWED_NINE_MONTH_FINANCE_COMPANY",
        "evidence_layer": "VISUAL_READ_NOT_BYTE_NATIVE",
        "source_role": "ISSUER_SITE_DISCLOSURE_PDF_HOST_NOT_AN_APPROVED_OFFICIAL_ROUTE",
        "entity_class": "finance_company",
        "commercial_bank": False,
        "issuer_disclosure_date": "2026-10-26",
        "publication_precision": "DATE_ONLY",
        "statement_signed_date": "2026-10-22",
        "reviewer": "A&C Auditing and Consulting Co., Ltd.",
        "review_report_number": "2.0010/27/TC-AC",
        "review_standard": "VSA_2410",
        "review_pdf_page": 6,
        "audit_or_review_status": "reviewed",
        "review_scope": "POSITION_AT_2026-09-30_AND_NINE_MONTHS_ENDED_THAT_DATE",
        "standalone_quarter_column": False,
        "statement_scope": "separate",
        "statement_scope_basis": "COVER_AND_INCOME_TITLE_DO_NOT_SAY_CONSOLIDATED",
        "unit": "MILLION_VND",
        "income_form": "B03a/TCTD",
        "period_start_printed": "2026-01-01",
        "period_end": "2026-09-30",
        "session_binding": "NOT_A_SEALED_SESSION_FACT",
        "official_fact_admitted": False,
        "official_store_adoption": "REFUSED",
        "valuation_use": "CLOSED",
        "common_shareholder_pb": "UNAVAILABLE",
        "existing_consumer_usable": False,
        "industrial_ratios": "NOT_APPLICABLE",
        "normalized_eps": "NOT_COMPUTED",
        "observations": rows,
        "rejected_income_columns": rejected_columns,
        "net_income_yoy_pct": _yoy("net_income"),
        "pre_provision_profit_yoy_pct": _yoy("pre_provision_profit"),
        "credit_loss_provision_yoy_pct": _yoy("credit_loss_provision"),
    }


def evf_reviewed_statement_shadow(*, pdf_bytes: bytes) -> dict[str, Any]:
    """Bind the reviewed finance-company filing. Official admission stays closed."""
    if _sha(pdf_bytes) != EVF_Q3_SHA256:
        raise ValueError("EVF_RETAINED_PDF_DOES_NOT_MATCH")
    return evf_reviewed_page_research()


def pow_consolidated_statement_shadow(*, pdf_bytes: bytes) -> dict[str, Any]:
    """Research rows from the exact HOSE POW filing. A failed income column stays out."""
    if _sha(pdf_bytes) != POW_Q3_SHA256:
        raise ValueError("POW_RETAINED_PDF_DOES_NOT_MATCH")
    return pow_reviewed_page_research()
