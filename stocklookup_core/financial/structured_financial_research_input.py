"""Shared normalized-long financial input vocabulary and exact label mappings.

Used by both the conditional research parser and offline Owner export import.
No source promotion or statement inference is supplied by these tokens.
"""
from __future__ import annotations

import re

STRUCTURED_INPUT_CONTRACT = "structured_financial_research_input/v1"
_REQUIRED_INPUT_FIELDS = (
    "ticker", "period_label", "consolidation", "unit", "item", "value", "statement",
    "source", "source_file", "source_sha256", "period_year", "period_kind", "period_basis",
)
_PERIOD_TOKENS = {
    ("Q1", "quarterly_discrete"): ("Q1", "STANDALONE_QUARTER"),
    ("Q2", "quarterly_discrete"): ("Q2", "STANDALONE_QUARTER"),
    ("Q3", "quarterly_discrete"): ("Q3", "STANDALONE_QUARTER"),
    ("Q4", "quarterly_discrete"): ("Q4", "STANDALONE_QUARTER"),
    ("6M", "cumulative_ytd"): ("6M", "CUMULATIVE_SIX_MONTH"),
    ("9M", "cumulative_ytd"): ("9M", "CUMULATIVE_NINE_MONTH"),
    ("FY", "cumulative_ytd"): ("FY", "FISCAL_YEAR"),
}
_SCOPE_TOKENS = {"Hợp nhất": "consolidated", "Riêng": "separate", "Công ty mẹ": "separate"}
_FAMILY_MARKERS = (
    ("BANK_STATEMENT", "XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)"),
    ("SECURITIES_STATEMENT", "1.6. Doanh thu môi giới chứng khoán"),
    ("INDUSTRIAL_STATEMENT", "3. Doanh thu thuần về bán hàng và cung cấp dịch vụ"),
)
_FLOW_LABELS = {
    "INDUSTRIAL_STATEMENT": (
        ("net_revenue", "IS", "3. Doanh thu thuần về bán hàng và cung cấp dịch vụ"),
        ("gross_profit", "IS", "5. Lợi nhuận gộp về bán hàng và cung cấp dịch vụ"),
        ("profit_before_tax", "IS", "15. Tổng lợi nhuận kế toán trước thuế"),
        ("current_tax_expense", "IS", "16. Chi phí thuế TNDN hiện hành"),
        ("deferred_tax_expense", "IS", "17. Chi phí thuế TNDN hoãn lại"),
        ("group_profit_after_tax", "IS", "18. Lợi nhuận sau thuế thu nhập doanh nghiệp"),
        ("parent_profit_after_tax", "IS", "Lợi nhuận sau thuế của cổ đông của Công ty mẹ"),
        ("noncontrolling_profit", "IS", "Lợi ích của cổ đông thiểu số"),
        ("operating_cash_flow", "CF", "Lưu chuyển tiền thuần từ hoạt động kinh doanh"),
    ),
    "BANK_STATEMENT": (
        ("net_interest_income", "IS", "I. Thu nhập lãi thuần (1-2)"),
        ("pre_provision_profit", "IS", "IX. Lợi nhuận thuần từ hoạt động kinh doanh trước chi phí dự phòng rủi ro tín dụng (I+II+III+IV+V+VI+VII-VIII)"),
        ("credit_loss_provision", "IS", "X. Chi phí dự phòng rủi ro tín dụng"),
        ("group_profit_after_tax", "IS", "XIII. Lợi nhuận sau thuế (XI-XII)"),
        ("parent_profit_after_tax", "IS", "XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)"),
    ),
    "SECURITIES_STATEMENT": (
        ("brokerage_revenue", "IS", "1.6. Doanh thu môi giới chứng khoán"),
        ("loan_and_receivable_interest", "IS", "1.3. Lãi từ các khoản cho vay và phải thu"),
        ("interest_expense", "IS", "4.2. Chi phí lãi vay"),
        ("securities_net_revenue", "IS", "Doanh thu thuần"),
        ("parent_profit_after_tax", "IS", "11.1. Lợi nhuận sau thuế phân bổ cho chủ sở hữu"),
        ("operating_cash_flow", "CF", "Lưu chuyển tiền thuần từ hoạt động kinh doanh chứng khoán"),
    ),
}
_STOCK_LABELS = {
    "INDUSTRIAL_STATEMENT": (
        ("cash_and_equivalents", "BS", "I. Tiền và các khoản tương đương tiền"),
        ("total_assets", "BS", "TỔNG CỘNG TÀI SẢN"),
        ("total_liabilities", "BS", "C. NỢ PHẢI TRẢ"),
        ("borrowings_and_finance_leases_short", "BS", "11. Vay và nợ thuê tài chính ngắn hạn"),
        ("borrowings_and_finance_leases_long", "BS", "9. Vay và nợ thuê tài chính dài hạn"),
    ),
    "BANK_STATEMENT": (
        ("total_assets", "BS", "TỔNG CỘNG TÀI SẢN"),
        ("total_liabilities", "BS", "TỔNG NỢ PHẢI TRẢ"),
    ),
    "SECURITIES_STATEMENT": (
        ("cash_and_equivalents", "BS", "1. Tiền và các khoản tương đương tiền"),
        ("total_assets", "BS", "TỔNG CỘNG TÀI SẢN (270=100+200)"),
        ("total_liabilities", "BS", "A. NỢ PHẢI TRẢ (300=310+340)"),
    ),
}
_BANK_OCF_LABELS = (
    "I. Lưu chuyển tiền thuần từ hoạt động kinh doanh",
    "I - Lưu chuyển tiền thuần từ hoạt động kinh doanh",
)


def _structured_unit(text: str) -> tuple[str, int, str] | None:
    compact = " ".join(text.casefold().replace("đ", "d").split())
    if "usd" in compact and "vnd" not in compact:
        return ("USD", 1, "USD")
    if "1.000.000" in text or "1,000,000" in text or "trieu" in compact:
        return ("MILLION_VND", 1_000_000, "VND")
    if re.search(r"1\.000(?!\.)", text) or "nghin" in compact:
        return ("THOUSAND_VND", 1000, "VND")
    if compact.endswith("1 vnd") or re.search(r"(^|:\s*)1\s*vnd$", compact):
        return ("VND", 1, "VND")
    return None


