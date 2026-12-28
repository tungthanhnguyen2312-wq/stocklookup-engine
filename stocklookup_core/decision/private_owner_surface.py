"""Local/private Owner Dashboard surface materializer (PHASE1B_PRIVATE_DASHBOARD_20261205).

Refreshes a local-only, session-exact private Dashboard directory after every Owner Daily
(including default CORE_AI) so the Owner can answer without AI:
1. What state is the market in today (regime, breadth, flows, leading sectors)?
2. What changed for each ticker held (price/technical, filings/fundamentals, corporate
   events, local/private relative valuation & own-history status)?

Reuses existing artifacts and engines:
- ``canonical_dashboard_runtime_release.materialize_release_ready_runtime`` (injected by the caller)
- ``dashboard-runtime`` artifacts (``screen_snapshot.csv``, ``market_breadth.csv``,
  ``dashboard_home_summary.json``, ``screener_master_projection.json``,
  ``current_decision_cockpit.json``, ``investment_decision_workspace.json``,
  ``macro_snapshot.json``)
- ``stocklookup_core.decision.workspace_public_read_model`` (thin-card & shard contract,
  streamed via ``ObjectStream`` so the 300 MB workspace monolith is never held in RAM)
- ``stocklookup_core.valuation.provider_research_valuation.project_surface(..., "LOCAL")``
- ``stocklookup_core.portfolio.private_portfolio_context``
- The existing ``market-dashboard`` static web app (read-only copy; never mutates the
  Dashboard git checkout, never runs git, never publishes to network).

No new analytics engine, no second Dashboard, never loads the 2.5 GiB IID monolith.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from stocklookup_core.acquisition.artifact_io import atomic_copy_file, atomic_write_file
from stocklookup_core.decision import workspace_public_read_model as wprm
from stocklookup_core.evidence.artifact_stream import ObjectStream
from stocklookup_core.evidence import scheduled_venue_transfer as venue_transfer
from stocklookup_core.valuation.provider_research_valuation import (
    load_rights,
    project_surface,
)

CONTRACT_VERSION = "private_owner_surface_brief/v1"
SCHEMA_VERSION = "1.0.0"
PUBLICATION_SURFACE = "LOCAL"
DISTRIBUTION_BOUNDARY = "LOCAL_PRIVATE_ONLY_NO_GIT_NO_PUBLIC_PUBLISH"
DISABLE_ENV = "STOCKLOOKUP_PRIVATE_OWNER_SURFACE"
OUTPUT_ROOT_ENV = "STOCK_LOOKUP_PRIVATE_SURFACE_ROOT"

VN_TZ = timezone(timedelta(hours=7))
SESSION_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ASSET_VERSION_ATTR_RE = re.compile(
    r'(?P<prefix>\b(?:src|href)=["\'])(?P<url>[^"\']+)(?P<quote>["\'])', re.I
)

# Static top-level app files to mirror read-only from market-dashboard (skipping historical
# per-day report/playbook HTML pages and any git/test/publisher files).
_SKIP_HTML_PREFIXES = ("report-", "playbook-", "vn_", "vnindex_", "test_")
_STATIC_ROOT_SUFFIXES = (".html", ".css", ".js")
_SKIP_STATIC_ROOT_FILES = frozenset({
    "publish_dashboard.py",
    "tailwind.config.js",
    "verify_candlestick_release_binding.cjs",
})

# Core valuation metrics projected for local/private held-ticker cards (granted via LOCAL rights).
_VALUATION_METRIC_KEYS = (
    "P/E_TTM",
    "P/E_REPORTED_PERIOD",
    "P/E_TOTAL_INCLUDING_NCI",
    "P/B",
    "P/B_OFFICIAL_RESEARCH",
    "P/B_CURRENT_RESEARCH",
    "P/S_TTM",
    "EV/EBITDA",
    "EV/EBITDA_CALC_READY",
    "EV/Sales",
    "EPS_TTM_PROXY_CURRENT_SHARES",
    "EPS_TTM_WEIGHTED_AVG",
    "BVPS",
    "ROE_TTM",
    "ROA_TTM",
    "earnings_yield_TTM",
    "market_cap",
)

_VALUATION_SUMMARY_FIELDS = (
    "status",
    "value",
    "tier",
    "provider",
    "source",
    "reporting_period",
    "period_end",
    "period_basis",
    "period_semantics",
    "statement_scope",
    "share_basis",
    "share_basis_label",
    "calculation_basis",
    "method",
    "display_label",
    "attribution",
    "distribution_surface",
    "distribution_status",
    "distribution_reason",
    "labels",
    "reason_codes",
    "blocker_reason_codes",
    "limitations",
)

_PRIVATE_PANEL_MARKER = "<!-- PHASE1B_PRIVATE_OWNER_SURFACE_MOUNT -->"

_PRIVATE_PANEL_STYLE_ID = "private-owner-surface-style"
_PRIVATE_PANEL_CSS = (
    "#private-owner-holdings-section,#private-owner-holdings-body,#private-owner-holdings-body details{"
    "min-width:0;max-width:100%;box-sizing:border-box}"
    "#private-owner-holdings-body .table-responsive{"
    "display:block;width:100%;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}"
    "#private-owner-holdings-body .table-responsive>table{width:100%;max-width:none}"
    "#private-owner-holdings-body .table-responsive th{white-space:nowrap}#private-owner-holdings-body .po-stack th{white-space:normal}#private-owner-holdings-body .po-stack th:nth-child(3){width:36%}"
    "#private-owner-holdings-body .cockpit-grid{max-width:100%;min-width:0}"
    "#private-owner-holdings-body .cockpit-card{min-width:0;overflow-wrap:anywhere}"
    "@media(max-width:576px){#private-owner-holdings-body .cockpit-grid{grid-template-columns:1fr}"
    "#private-owner-holdings-body .po-stack{min-width:0}#private-owner-holdings-body .po-stack thead{display:none}#private-owner-holdings-body .po-stack,#private-owner-holdings-body .po-stack tbody,#private-owner-holdings-body .po-stack tr,#private-owner-holdings-body .po-stack td{display:block;width:100%}#private-owner-holdings-body .po-stack tr{border-bottom:1px solid var(--border-soft);padding:.5rem 0}#private-owner-holdings-body .po-stack td{border:0;padding:.2rem .6rem}#private-owner-holdings-body .po-stack td.po-none{display:none}}"
)

_PRIVATE_PANEL_SECTION_HTML = (
    f"\n        {_PRIVATE_PANEL_MARKER}\n"
    f'        <style id="{_PRIVATE_PANEL_STYLE_ID}">{_PRIVATE_PANEL_CSS}</style>\n'
    '        <section class="card mb-4" id="private-owner-holdings-section" aria-labelledby="private-owner-holdings-heading" hidden>\n'
    '          <div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-2">\n'
    '            <h2 class="h5 mb-0" id="private-owner-holdings-heading">Danh mục nắm giữ &amp; Thay đổi phiên hôm nay (LOCAL)</h2>\n'
    '            <span id="private-owner-session-badge" class="badge-soft bs-blue">Đang kiểm tra phiên…</span>\n'
    '          </div>\n'
    '          <div class="card-body" id="private-owner-holdings-body">Đang tải dữ liệu nghiên cứu riêng…</div>\n'
    '        </section>\n'
)

_PRIVATE_PANEL_SCRIPTS_HTML = (
    f"  {_PRIVATE_PANEL_MARKER}\n"
    '  <script src="data/private_owner_brief.js" defer></script>\n'
    '  <script src="assets/js/private-owner-holdings.js" defer></script>\n'
)

_PRIVATE_OWNER_HOLDINGS_JS = r"""/* Local/private Owner surface panel (PHASE1B_PRIVATE_DASHBOARD_20261205).
 * Renders ONLY when build_info.publication_surface === "LOCAL". Never runs on PUBLIC Pages.
 * Displays exact session stamp (and loud stale/mismatch warning on divergence), Question 1
 * session delta strip, and Question 2 per-ticker daily changes (confirmed holdings vs
 * unresolved positions vs owner_focus strictly separated). Missing values are never 0.
 */
(function () {
  "use strict";

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function isLocalSurface() {
    if (window.VSSessionCoherence && typeof window.VSSessionCoherence.isLocalSurface === "function") {
      return window.VSSessionCoherence.isLocalSurface();
    }
    var info = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO;
    return Boolean(info && String(info.publication_surface || "").trim().toUpperCase() === "LOCAL");
  }

  function fmtNum(val, digits) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "Chưa có dữ liệu";
    return val.toFixed(digits == null ? 2 : digits);
  }

  function fmtPctFraction(val) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "Chưa có dữ liệu";
    var pct = val * 100;
    return (pct > 0 ? "+" : "") + pct.toFixed(2) + "%";
  }

  function fmtMarketCap(val) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "—";
    if (Math.abs(val) >= 1e12) return (val / 1e12).toFixed(2) + " nghìn tỷ";
    if (Math.abs(val) >= 1e9) return (val / 1e9).toFixed(1) + " tỷ";
    return val.toLocaleString("vi-VN");
  }

  function fmtVndTy(val, signed) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "—";
    var ty = val / 1e9;
    var fixed = ty.toFixed(2);
    if (fixed === "-0.00") fixed = "0.00";
    var prefix = signed && ty > 0 && fixed !== "0.00" ? "+" : "";
    return prefix + fixed + " tỷ";
  }

  function renderFlowNetBadge(val) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "—";
    var cls = val > 0 ? "bs-green" : (val < 0 ? "bs-red" : "bs-blue");
    return '<span class="badge-soft ' + cls + '">' + esc(fmtVndTy(val, true)) + "</span>";
  }

  function fmtRatioPct(val) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "—";
    return (val * 100).toFixed(2) + "%";
  }

  function fmtRawCount(val) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "—";
    return Number.isInteger(val) ? val.toLocaleString("vi-VN") : val.toLocaleString("vi-VN", { maximumFractionDigits: 2 });
  }

  function fmtQty(val) {
    if (val == null || val === "") return "—";
    var num = typeof val === "number" ? val : Number(String(val).trim());
    if (!Number.isFinite(num)) return String(val);
    return num.toLocaleString("vi-VN", { maximumFractionDigits: 2 });
  }

  function ensureResponsiveStyles() {
    if (typeof document === "undefined" || !document.head || document.getElementById("private-owner-surface-style")) return;
    var styleEl = document.createElement("style");
    styleEl.id = "private-owner-surface-style";
    styleEl.textContent = "#private-owner-holdings-section,#private-owner-holdings-body,#private-owner-holdings-body details{min-width:0;max-width:100%;box-sizing:border-box}"
      + "#private-owner-holdings-body .table-responsive{display:block;width:100%;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}"
      + "#private-owner-holdings-body .table-responsive>table{width:100%;max-width:none}"
      + "#private-owner-holdings-body .table-responsive th{white-space:nowrap}#private-owner-holdings-body .po-stack th{white-space:normal}#private-owner-holdings-body .po-stack th:nth-child(3){width:36%}"
      + "#private-owner-holdings-body .cockpit-grid{max-width:100%;min-width:0}"
      + "#private-owner-holdings-body .cockpit-card{min-width:0;overflow-wrap:anywhere}"
      + "@media(max-width:576px){#private-owner-holdings-body .cockpit-grid{grid-template-columns:1fr}"
      + "#private-owner-holdings-body .po-stack{min-width:0}#private-owner-holdings-body .po-stack thead{display:none}#private-owner-holdings-body .po-stack,#private-owner-holdings-body .po-stack tbody,#private-owner-holdings-body .po-stack tr,#private-owner-holdings-body .po-stack td{display:block;width:100%}#private-owner-holdings-body .po-stack tr{border-bottom:1px solid var(--border-soft);padding:.5rem 0}#private-owner-holdings-body .po-stack td{border:0;padding:.2rem .6rem}#private-owner-holdings-body .po-stack td.po-none{display:none}}";
    document.head.appendChild(styleEl);
  }

  function renderBoardCatCell(cats, key) {
    var c = cats && cats[key];
    if (!c || typeof c !== "object") return "<td>—</td>";
    return "<td><b>" + esc(fmtRatioPct(c.provider_raw_composition_ratio)) + "</b>"
      + '<div class="cockpit-note">raw: ' + esc(fmtRawCount(c.active_volume_raw_total)) + "</div></td>";
  }

  var MARKET_STATE_LABEL = {
    RISK_ON_BROAD_PARTICIPATION: "Tích cực — tham gia diện rộng",
    RISK_OFF_BROAD_WEAKNESS: "Thận trọng — suy yếu diện rộng",
    MIXED_NO_CLEAR_MARKET_REGIME: "Phân hóa — chưa rõ xu hướng"
  };

  var DIRECTION_LABEL = {
    IMPROVING: "Cải thiện",
    WEAKENING: "Suy yếu",
    UNCHANGED: "Không đổi",
    INSUFFICIENT_EVIDENCE: "Thiếu dữ liệu so sánh"
  };

  var PRICE_FRESHNESS_LABEL = {
    CURRENT: "Đúng phiên",
    SNAPSHOT_SESSION_LAG: "Chậm phiên",
    SNAPSHOT_MIXED_PRICE_SESSIONS: "Lẫn nhiều phiên",
    SNAPSHOT_PRICE_SESSION_UNAVAILABLE: "Thiếu ngày phiên giá",
    NO_PRICED_ROWS: "Chưa có dữ liệu giá",
    UNKNOWN: "Chưa xác định"
  };

  var PRICE_FRESHNESS_REASON_LABEL = {
    SCREEN_SNAPSHOT_PRICE_SESSION_UNAVAILABLE: "Không xác định được ngày phiên của bảng giá Screener",
    SCREEN_SNAPSHOT_MIXED_PRICE_SESSIONS: "Bảng giá Screener chứa nhiều ngày phiên khác nhau",
    NO_PRICE_IN_SCREEN_SNAPSHOT: "Bảng giá Screener không có dòng giá nào"
  };

  var FOREIGN_FLOW_STATUS_LABEL = {
    AVAILABLE: "Khả dụng",
    UNAVAILABLE: "Chưa khả dụng",
    OBSERVED_COHORT_ONLY: "Chỉ theo nhóm quan sát"
  };

  var FOREIGN_FLOW_REASON_LABEL = {
    NO_MARKET_WIDE_QUALIFIED_FOREIGN_VALUE_BOUND: "Chưa gắn nguồn giá trị khối ngoại toàn thị trường đạt chuẩn"
  };

  var POSTURE_LABEL = {
    EARLY_WATCH: "Theo dõi sớm",
    INITIATE_ON_BREAKOUT: "Chờ tín hiệu bứt phá",
    ACCUMULATE_ON_RETEST: "Chờ kiểm định lại (retest)",
    WAIT_FOR_CONFIRMATION: "Chờ xác nhận",
    HOLD: "Nắm giữ",
    HOLD_DO_NOT_ADD: "Nắm giữ, hạn chế gia tăng",
    REDUCE: "Cân nhắc hạ tỷ trọng",
    AVOID: "Chưa phù hợp tham gia",
    INSUFFICIENT_CURRENT_RESEARCH: "Thiếu dữ liệu nghiên cứu"
  };

  var POSTURE_TRANSITION_LABEL = {
    NEW_BREAKOUT: "Bứt phá mới",
    NEW_EARLY_WATCH: "Vào theo dõi sớm",
    NEW_RETEST_CANDIDATE: "Ứng viên kiểm định lại mới",
    WAIT_TO_INITIATE: "Từ chờ sang mở vị thế",
    EARLY_WATCH_TO_INITIATE: "Từ theo dõi sớm sang mở vị thế",
    INITIATE_TO_HOLD: "Từ mở vị thế sang nắm giữ",
    INITIATE_TO_EXTENDED: "Từ mở vị thế sang tăng xa điểm mua",
    BREAKOUT_FAILED: "Bứt phá thất bại",
    UPTREND_TO_BREAKDOWN: "Từ xu hướng tăng sang phá vỡ xuống",
    AVOID_TO_RECOVERY_WATCH: "Từ tránh sang theo dõi hồi phục",
    POSTURE_UNCHANGED: "Không đổi tư thế",
    NEWLY_AVAILABLE: "Mới có dữ liệu",
    NO_LONGER_AVAILABLE: "Không còn dữ liệu",
    POSTURE_CHANGED_OTHER: "Đổi tư thế khác",
    NOT_COMPARABLE_POLICY_CHANGE: "Không so sánh được (đổi chính sách)",
    UNAVAILABLE: "Chưa khả dụng",
    CHANGED: "Đã thay đổi"
  };

  var TACTICAL_ENTRY_STATE_LABEL = {
    DOWNTREND: "Xu hướng giảm",
    SELLING_PRESSURE_EASING: "Áp lực bán giảm dần",
    EARLY_REVERSAL_CANDIDATE: "Ứng viên đảo chiều sớm",
    BASE_BUILDING: "Đang xây nền",
    SIDEWAYS_NEUTRAL: "Đi ngang trung tính",
    BREAKOUT_READY: "Sẵn sàng bứt phá",
    UPTREND_CONFIRMED: "Xu hướng tăng xác nhận",
    DISTRIBUTION_RISK: "Rủi ro phân phối",
    BREAKDOWN_RISK: "Rủi ro phá vỡ xuống"
  };

  var BREAKOUT_STATE_LABEL = {
    BREAKOUT: "Vượt mốc pivot",
    TESTING_PIVOT: "Đang kiểm định pivot",
    BELOW_PIVOT: "Dưới mốc pivot",
    EXTENDED_AFTER_BREAKOUT: "Tăng xa sau bứt phá",
    FAILED_BREAKOUT: "Bứt phá thất bại",
    NO_VALID_PIVOT: "Chưa có mốc pivot hợp lệ"
  };

  var FUNDAMENTAL_STATE_LABEL = {
    IMPROVING: "Cải thiện",
    STABLE: "Ổn định",
    MIXED: "Trái chiều",
    DETERIORATING: "Suy giảm",
    TURNAROUND: "Đảo chiều phục hồi",
    INSUFFICIENT: "Chưa đủ tín hiệu định hướng",
    UNAVAILABLE: "Chưa khả dụng"
  };

  var AUTHORITY_TIER_LABEL = {
    OFFICIAL_QUALIFIED: "Chính thức đã thẩm định",
    PROVIDER_RESEARCH: "Nghiên cứu từ nhà cung cấp",
    BLOCKED: "Bị chặn"
  };

  var PE_TTM_METHOD_LABEL = {
    D3_ALGOLAB_OWNER: "P/E TTM (Algolab, tài khoản Owner)",
    D3_V_OWNER: "P/E TTM (Vietstock do Owner cung cấp)",
    D4_VALUATION_B: "P/E TTM (BCTC đọc kép)",
    RETAINED_TTM: "P/E TTM (chuỗi TTM đã lưu)"
  };

  var FUNDAMENTAL_WARNING_LABEL = {
    PROFIT_DECLINE_TTM: "LNST công ty mẹ TTM suy giảm",
    EARNINGS_NOT_BACKED_BY_CASH: "Lợi nhuận thiếu dòng tiền hỗ trợ",
    RECEIVABLES_OUTGROW_REVENUE: "Phải thu tăng nhanh hơn doanh thu",
    INVENTORY_OUTGROW_REVENUE: "Tồn kho tăng nhanh hơn doanh thu",
    DEBT_UP_WHILE_OCF_DOWN: "Nợ vay tăng trong khi dòng tiền hoạt động giảm",
    DILUTION: "Pha loãng cổ phiếu",
    DIVIDEND_NOT_COVERED_BY_OCF: "Dòng tiền HĐKD không đủ trả cổ tức tiền mặt",
    NON_RECURRING_RESEARCH_LEAD: "Dấu hiệu lợi nhuận không thường xuyên (cần kiểm tra BCTC)"
  };

  var CORPORATE_EVENTS_STATUS_LABEL = {
    CURRENT_INTELLIGENCE_AVAILABLE: "Có thông tin sự kiện hiện tại",
    HISTORICAL_INTELLIGENCE_ONLY: "Chỉ có thông tin lịch sử",
    NO_RETAINED_INTELLIGENCE: "Chưa lưu giữ thông tin sự kiện",
    AVAILABLE: "Khả dụng",
    NO_QUALIFIED_CORPORATE_EVENT: "Chưa có sự kiện doanh nghiệp đạt chuẩn",
    CURRENT_RESEARCH_ONLY: "Chỉ phục vụ nghiên cứu hiện tại",
    NOT_PROVIDED: "Chưa được cung cấp",
    UNAVAILABLE: "Chưa khả dụng"
  };

  var OWN_HISTORY_STATE_LABEL = {
    UNAVAILABLE: "Chưa khả dụng"
  };

  var OWN_HISTORY_REASON_LABEL = {
    COMPARABLE_VALUATION_HISTORY_NOT_RETAINED: "Chưa lưu giữ chuỗi lịch sử định giá tương đương"
  };

  var PORTFOLIO_STATUS_LABEL = {
    READY: "Đã nạp sổ danh mục",
    EXPLICIT_TICKER_OVERRIDE: "Danh sách mã chỉ định trực tiếp",
    PRIVATE_PORTFOLIO_NOT_SUPPLIED: "Chưa nạp sổ danh mục riêng"
  };

  var HOLDINGS_ALERT_KIND_LABEL = {
    POSTURE_TRANSITION: "Chuyển tư thế",
    TACTICAL_BREAKOUT_SETUP: "Thiết lập bứt phá kỹ thuật",
    TACTICAL_EXTENDED: "Giá tăng xa nền",
    FUNDAMENTAL_WARNINGS: "Cảnh báo cơ bản",
    DATA_QUALITY_EPS_Q4_COPIES_FY: "Chất lượng dữ liệu: EPS Q4 trùng cả năm",
    DATA_QUALITY_DA_ZERO_VS_ACCUMULATED_DEPRECIATION: "Chất lượng dữ liệu: khấu hao bằng 0 so với lũy kế",
    EARNINGS_QUALITY_OVERLAY: "Lớp kiểm tra chất lượng lợi nhuận",
    FILING_WARNING: "Báo cáo gốc, thông báo HOSE"
  };

  var UNRESOLVED_NOTE_LABEL = {
    CURRENT_POSITION_UNRESOLVED_REVIEW_WORKBOOK: "Vị thế chưa đối soát — cần kiểm tra lại sổ giao dịch"
  };

  var SETUP_WATCH_STATE_LABEL = {
    NEAR_PIVOT: "Sát mốc pivot",
    JUST_FIRED: "Vừa kích hoạt",
    WATCH: "Theo dõi"
  };

  var BOARD_COMP_STATUS_LABEL = {
    AVAILABLE: "Khả dụng",
    UNAVAILABLE: "Chưa khả dụng",
    STALE: "Chưa đúng phiên"
  };

  var BOARD_COMP_DISPOSITION_LABEL = {
    CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE: "Đủ điều kiện mô tả phiên hiện tại",
    INCOMPLETE: "Chưa đầy đủ",
    MISSING: "Thiếu dữ liệu",
    PROVIDER_REJECTED: "Nhà cung cấp từ chối",
    MALFORMED: "Dữ liệu lỗi định dạng",
    ABSENT: "Không có trong bản ghi",
    UNAVAILABLE: "Chưa khả dụng",
    UNKNOWN: "Chưa xác định"
  };

  var BOARD_COMP_REASON_LABEL = {
    LIQUIDITY_RESEARCH_ARTIFACT_UNAVAILABLE: "Chưa có dữ liệu nghiên cứu thanh khoản",
    LIQUIDITY_RESEARCH_CONTRACT_MISMATCH: "Lệch phiên bản chuẩn dữ liệu thanh khoản",
    LIQUIDITY_RESEARCH_SESSION_MISSING: "Thiếu thông tin phiên của dữ liệu thanh khoản",
    LIQUIDITY_RESEARCH_ARTIFACT_UNREADABLE: "Không đọc được tệp dữ liệu thanh khoản",
    NO_COHORT_TICKERS: "Không có mã nào trong nhóm theo dõi",
    NO_CURRENT_SESSION_ACTIVE_BOARD: "Không có giao dịch khớp lệnh/thỏa thuận trong phiên này",
    TRADES_LATEST_UNAVAILABLE: "Chưa có dữ liệu giao dịch mới nhất từ DNSE",
    CURRENT_OHLC_UNAVAILABLE: "Chưa có dữ liệu OHLC phiên hiện tại",
    COMPATIBLE_CURRENT_OHLC_V_MISSING: "Thiếu khối lượng OHLC phiên hiện tại tương thích",
    TICKER_ABSENT_FROM_ARTIFACT: "Mã không có trong tệp dữ liệu phiên",
    BOARD_COMPOSITION_MISSING: "Thiếu dữ liệu cơ cấu khớp lệnh/thỏa thuận",
    UNRECOGNIZED_BOARD_ID: "Mã bảng giao dịch không nhận diện được",
    REQUIRED_FIELD_MISSING_OR_INVALID: "Thiếu hoặc sai định dạng trường bắt buộc",
    TIME_FIELD_MISSING_OR_INVALID: "Thiếu hoặc sai định dạng thời gian giao dịch",
    TRADES_ARRAY_ABSENT_OR_INVALID: "Thiếu hoặc sai định dạng mảng giao dịch"
  };

  var BOARD_COMP_REASON_PREFIXES = [
    ["SESSION_MISMATCH:", "Lệch phiên dữ liệu"],
    ["RECORD_SESSION_MISMATCH:", "Lệch phiên bản ghi mã"],
    ["INELIGIBLE_DISPOSITION:", "Phân loại không đủ điều kiện"],
    ["BOARD_COMPOSITION_LOAD_ERROR:", "Lỗi tải dữ liệu cơ cấu khớp lệnh"]
  ];

  var TRACK_RECORD_STATUS_LABEL = {
    STALE: "Chưa đúng phiên",
    UNAVAILABLE: "Chưa khả dụng"
  };

  var TRACK_RECORD_REASON_LABEL = {
    SUMMARY_MISSING: "Chưa có bản tổng hợp kết quả",
    SESSION_MISMATCH: "Lệch phiên dữ liệu",
    SUMMARY_CONTRACT_UNAVAILABLE: "Chuẩn dữ liệu bản tổng hợp không khớp",
    SUMMARY_MISSING_OR_INVALID: "Bản tổng hợp bị thiếu hoặc không hợp lệ",
    BOUNDED_PUBLICATION_REQUIRED: "Cần tệp xuất bản có giới hạn dung lượng",
    SUMMARY_SIZE_LIMIT: "Vượt giới hạn dung lượng bản tổng hợp",
    SUMMARY_RECIPE_INVALID: "Định dạng bản tổng hợp không hợp lệ"
  };

  var TRACK_RECORD_REASON_PREFIXES = [
    ["TRACK_RECORD_LOAD_ERROR:", "Lỗi tải dữ liệu kết quả nghiên cứu"]
  ];

  var POLICY_EPOCH_LABEL = {
    FIELD_NOT_RETAINED_AT_T0: "Chưa lưu trường này tại T0"
  };

  var ALERT_SUMMARY_LABEL = {
    "TTM earnings quality flagged observe-only (verify filings before relying on P/E).": "Chất lượng lợi nhuận TTM được gắn cờ chỉ quan sát (kiểm tra BCTC trước khi dựa vào P/E)."
  };

  function enumLabel(map, code) {
    return code ? (map[code] || code) : "—";
  }

  function enumWithCode(map, code) {
    if (!code) return "—";
    var label = map[code];
    if (!label) return "<code>" + esc(code) + "</code>";
    return '<span title="' + esc(code) + '">' + esc(label) + "</span>";
  }

  function enumWithTitle(map, code) {
    if (!code) return "—";
    var label = map[code];
    if (!label) return esc(code);
    return '<span title="' + esc(code) + '">' + esc(label) + "</span>";
  }

  function prefixedReasonLabel(map, prefixes, code) {
    if (!code) return null;
    if (map[code]) return map[code];
    for (var i = 0; i < prefixes.length; i += 1) {
      var prefix = prefixes[i][0];
      if (code.indexOf(prefix) === 0) {
        return prefixes[i][1] + " (" + code.slice(prefix.length) + ")";
      }
    }
    return null;
  }

  function reasonWithCode(map, prefixes, code) {
    if (!code) return "";
    var raw = String(code);
    var label = prefixedReasonLabel(map, prefixes || [], raw);
    if (!label) return "<code>" + esc(raw) + "</code>";
    return '<span title="' + esc(raw) + '">' + esc(label) + "</span>";
  }

  function priceFreshnessReasonHtml(reason) {
    if (!reason) return "";
    var raw = String(reason);
    var label = PRICE_FRESHNESS_REASON_LABEL[raw] || null;
    if (!label) {
      var m = raw.match(/^SCREEN_SNAPSHOT_PRICES_(.+)_NOT_(.+)$/);
      if (m) label = "Giá Screener thuộc phiên " + m[1] + ", không phải phiên " + m[2];
    }
    if (!label) return "<code>" + esc(raw) + "</code>";
    return '<span title="' + esc(raw) + '">' + esc(label) + "</span>";
  }

  function formatAlertSummary(alert) {
    var summary = String((alert && alert.summary) || "");
    if (!alert || !summary) return "";
    if (ALERT_SUMMARY_LABEL[summary]) {
      return '<span title="' + esc(summary) + '">' + esc(ALERT_SUMMARY_LABEL[summary]) + "</span>";
    }
    if (alert.kind === "FUNDAMENTAL_WARNINGS") {
      return summary.split(/\s*,\s*/).filter(Boolean).map(function (code) {
        return enumWithTitle(FUNDAMENTAL_WARNING_LABEL, code);
      }).join(", ");
    }
    if (alert.kind === "POSTURE_TRANSITION") {
      var m = summary.match(/^([A-Z0-9_]+)\s*->\s*([A-Z0-9_]+)\s*\(([A-Z0-9_]+)\)$/);
      if (m) {
        return enumWithTitle(POSTURE_LABEL, m[1]) + " &rarr; " + enumWithTitle(POSTURE_LABEL, m[2])
          + " (" + enumWithTitle(POSTURE_TRANSITION_LABEL, m[3]) + ")";
      }
    }
    return esc(summary);
  }

  function ffReasonVi(row) {
    var status = String((row && row.status) || "");
    var reason = String((row && row.reason) || "");
    var checks = Array.isArray(row && row.failing_checks) ? row.failing_checks : [];
    var CHECK_VI = {
      ticker_present: "Thiếu mã trong chuỗi quan sát",
      exact_session_observation_exists: "Chưa có quan sát đúng phiên",
      qualification_status_value_only: "Chưa đạt chuẩn giá trị",
      source_is_dnse: "Nguồn không phải DNSE",
      buy_sell_net_arithmetic_consistent: "Sai lệch số học mua/bán/ròng",
      no_conflicting_same_session_observation: "Trùng quan sát cùng phiên",
      freshness_current: "Dữ liệu cũ hơn phiên hiện tại",
      VERIFICATION_FAILED: "Kiểm chứng không đạt"
    };
    if (status === "MISSING" || reason === "SERIES_MISSING" || reason === "no_qualified_foreign_flow_session_retained" || reason === "NO_QUALIFIED_OBSERVATION_RETAINED") {
      return "Chưa có dữ liệu quan sát DNSE";
    }
    if (reason.indexOf("LOAD_ERROR:") === 0) return "Lỗi đọc dữ liệu chuỗi (" + reason.slice(11) + ")";
    if (reason.indexOf("VERIFY_ERROR:") === 0) return "Lỗi kiểm chứng chuỗi (" + reason.slice(13) + ")";
    if (checks.length) {
      return checks.map(function (c) { return CHECK_VI[c] || c; }).join("; ");
    }
    if (reason) return CHECK_VI[reason] || reason;
    return "Chưa đúng phiên hoặc chưa khả dụng";
  }

  function methodPeriod(item) {
    if (!item || typeof item !== "object") return null;
    if (item.reporting_period) return String(item.reporting_period);
    if (item.period_end) return String(item.period_end);
    if (item.period_basis && item.period_basis !== "EXISTING_CURRENT_VALUATION_METHOD") {
      return String(item.period_basis);
    }
    return null;
  }

  function periodEndIso(raw) {
    if (!raw) return null;
    var s = String(raw).trim();
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
    var q = s.match(/^(\d{4})-Q([1-4])$/i);
    if (q) return q[1] + ({ "1": "-03-31", "2": "-06-30", "3": "-09-30", "4": "-12-31" }[q[2]]);
    var h = s.match(/^(\d{4})-H([12])$/i);
    if (h) return h[1] + (h[2] === "1" ? "-06-30" : "-12-31");
    var fy = s.match(/^(?:FY)?(\d{4})$/i);
    if (fy) return fy[1] + "-12-31";
    return null;
  }

  function latestPeriodIso(periods) {
    var best = null;
    (periods || []).forEach(function (p) {
      var iso = periodEndIso(p);
      if (iso && (!best || iso > best)) best = iso;
    });
    return best;
  }

  function fmtMultiplePeriodTag(period, newestIso) {
    var text = period ? esc(period) : "chưa rõ kỳ";
    var iso = periodEndIso(period);
    var older = Boolean(iso && newestIso && iso < newestIso);
    return " (" + text + ")" + (older ? ' <span class="badge-soft bs-amber">kỳ cũ hơn</span>' : "");
  }

  function renderValuationSummary(vh, newestPeIso) {
    if (!vh || typeof vh !== "object") return "Chưa có dữ liệu";
    var m = vh.methods || {};
    var parts = [];
    if (m["P/E_TTM"] && typeof m["P/E_TTM"].value === "number") {
      parts.push("P/E TTM: <b>" + fmtNum(m["P/E_TTM"].value, 2) + "x</b>" + fmtMultiplePeriodTag(methodPeriod(m["P/E_TTM"]), newestPeIso));
    }
    var pbCandidates = [m["P/B_OFFICIAL_RESEARCH"], m["P/B_CURRENT_RESEARCH"], m["P/B"]].filter(function (item) {
      return Boolean(item && typeof item.value === "number" && Number.isFinite(item.value));
    });
    var pb = pbCandidates.length ? pbCandidates[0] : null;
    if (pb) {
      var newestPbIso = latestPeriodIso(pbCandidates.map(methodPeriod));
      parts.push("P/B: <b>" + fmtNum(pb.value, 2) + "x</b>" + fmtMultiplePeriodTag(methodPeriod(pb), newestPbIso));
    }
    if (m["ROE_TTM"] && typeof m["ROE_TTM"].value === "number") {
      parts.push("ROE: <b>" + fmtPctFraction(m["ROE_TTM"].value) + "</b>" + fmtMultiplePeriodTag(methodPeriod(m["ROE_TTM"]), null));
    }
    if (m["EPS_TTM_PROXY_CURRENT_SHARES"] && typeof m["EPS_TTM_PROXY_CURRENT_SHARES"].value === "number") {
      parts.push("EPS TTM: " + Math.round(m["EPS_TTM_PROXY_CURRENT_SHARES"].value).toLocaleString("vi-VN") + fmtMultiplePeriodTag(methodPeriod(m["EPS_TTM_PROXY_CURRENT_SHARES"]), null));
    }
    if (m["BVPS"] && typeof m["BVPS"].value === "number") {
      parts.push("BVPS: " + Math.round(m["BVPS"].value).toLocaleString("vi-VN") + fmtMultiplePeriodTag(methodPeriod(m["BVPS"]), null));
    }
    if (m["market_cap"] && typeof m["market_cap"].value === "number") {
      parts.push("Vốn hóa: " + fmtMarketCap(m["market_cap"].value));
    }
    var ownState = vh.own_history_state || "UNAVAILABLE";
    var ownReasons = Array.isArray(vh.own_history_reason_codes) && vh.own_history_reason_codes.length
      ? " (" + vh.own_history_reason_codes.slice(0, 2).map(function (c) { return enumWithTitle(OWN_HISTORY_REASON_LABEL, c); }).join(", ") + ")" : "";
    var head = parts.length ? parts.join(" · ") : '<span class="cockpit-note">Chưa có bội số định giá khả dụng</span>';
    // Nothing to compare yet: one line under the table names these tickers instead.
    if (ownState === "UNAVAILABLE") return head;
    return head + '<div class="cockpit-note mt-1">So với lịch sử riêng: ' + enumWithCode(OWN_HISTORY_STATE_LABEL, ownState) + ownReasons + "</div>";
  }

  function renderTickerRows(records) {
    if (!Array.isArray(records) || !records.length) {
      return '<p class="cockpit-note mb-0">Không có mã nào trong nhóm này.</p>';
    }
    var noLiquidity = [], noEvents = [], noHistory = [];
    var rows = records.map(function (rec) {
      var pt = rec.price_and_technical || {};
      var ff = rec.filings_and_fundamentals || {};
      var ce = rec.corporate_events || {};
      var vh = rec.valuation_and_own_history || {};
      var liquidity = rec.liquidity_research || {};
      var official = liquidity.official_adtv20 || {};
      var raw = liquidity.dnse_turnover_raw || {};
      // Say nothing per ticker when there is no figure; one line under the table covers the gap.
      var liquidityHtml = "";
      if (official.value_vnd != null) {
        liquidityHtml += '<div class="cockpit-note" title="' + esc([official.source, official.state, official.window_coverage].filter(Boolean).join(" · ")) + '">Giá trị giao dịch bình quân '
          + esc((official.window_sessions || []).length) + " phiên: " + esc(fmtVndTy(official.value_vnd, false)) + " (đến " + esc(official.session) + ")</div>";
      } else {
        noLiquidity.push(rec.ticker);
      }
      if (raw.state === "AVAILABLE") {
        liquidityHtml += '<details class="cockpit-note"><summary style="cursor:pointer">Bộ đếm giao dịch thô của DNSE</summary>' + esc(raw.session) + ", chưa rõ đơn vị: "
          + esc(JSON.stringify(raw.provider_raw_counters)) + "</details>";
      }
      var pos = rec.position_context;
      var curPosture = pt.research_action_posture;
      var transitionText = pt.posture_transition
        ? (pt.previous_posture === curPosture ? "" : enumWithTitle(POSTURE_LABEL, pt.previous_posture) + " &rarr; ") + "<b>" + enumWithTitle(POSTURE_LABEL, curPosture) + "</b> (" + enumWithTitle(POSTURE_TRANSITION_LABEL, pt.posture_transition) + ")"
        : (curPosture ? (POSTURE_LABEL[curPosture] ? '<b title="' + esc(curPosture) + '">' + esc(POSTURE_LABEL[curPosture]) + "</b>" : "<b><code>" + esc(curPosture) + "</code></b>") : "<b>Chưa có dữ liệu</b>");
      var peBasisObj = ff.pe_ttm_basis_methods || {};
      var pePeriods = Object.keys(peBasisObj).map(function (k) {
        var b = peBasisObj[k] || {};
        return (typeof b.pe_ttm === "number" && Number.isFinite(b.pe_ttm)) ? b.earnings_window_end : null;
      });
      var vhPe = (vh.methods || {})["P/E_TTM"];
      if (vhPe && typeof vhPe.value === "number" && Number.isFinite(vhPe.value)) {
        pePeriods.push(methodPeriod(vhPe));
      }
      var newestPeIso = latestPeriodIso(pePeriods);
      var peMethods = Object.keys(peBasisObj).map(function (k) {
        var b = peBasisObj[k] || {};
        var bPeriod = b.earnings_window_end || null;
        var bIso = periodEndIso(bPeriod);
        var bOlder = Boolean(typeof b.pe_ttm === "number" && Number.isFinite(b.pe_ttm) && bIso && newestPeIso && bIso < newestPeIso);
        return enumWithTitle(PE_TTM_METHOD_LABEL, k) + ": " + (typeof b.pe_ttm === "number" ? fmtNum(b.pe_ttm, 2) + "x" : "—")
          + " [" + esc(bPeriod || "chưa rõ kỳ") + "]"
          + (bOlder ? ' <span class="badge-soft bs-amber">kỳ cũ hơn</span>' : "");
      });
      var fi = rec.fundamental_intelligence || null;
      var fiHtml = "";
      if (fi && typeof fi === "object") {
        var fiParts = [];
        if (typeof fi.revenue_ttm_yoy === "number") fiParts.push("DT YoY: " + fmtPctFraction(fi.revenue_ttm_yoy));
        if (typeof fi.parent_pat_ttm_yoy === "number") fiParts.push("LNST mẹ YoY: " + fmtPctFraction(fi.parent_pat_ttm_yoy));
        if (typeof fi.ocf_to_parent_pat_ttm === "number") fiParts.push("OCF/PAT: " + fmtNum(fi.ocf_to_parent_pat_ttm, 2) + "x");
        if (typeof fi.cash_dividends_paid_to_ocf_ttm === "number") fiParts.push("Cổ tức/OCF: " + fmtNum(fi.cash_dividends_paid_to_ocf_ttm, 2) + "x");
        if (Array.isArray(fi.warnings) && fi.warnings.length) fiParts.push("<span class='text-warning'>Cảnh báo: " + fi.warnings.map(function (w) { return enumWithTitle(FUNDAMENTAL_WARNING_LABEL, w); }).join(", ") + "</span>");
        if (fiParts.length) fiHtml = '<div class="cockpit-note mt-1"><b>Dài hạn:</b> ' + fiParts.join(" · ") + "</div>";
      }
      var filingsHtml = "Trạng thái: " + enumWithCode(FUNDAMENTAL_STATE_LABEL, ff.fundamental_state || "UNAVAILABLE")
        + (ff.authority_tier ? " · Nguồn: " + enumWithCode(AUTHORITY_TIER_LABEL, ff.authority_tier) : "")
        + (peMethods.length ? '<div class="cockpit-note mt-1">' + peMethods.join("<br>") + "</div>" : "")
        + fiHtml;
      var eventsHtml = enumWithCode(CORPORATE_EVENTS_STATUS_LABEL, ce.status || "UNAVAILABLE")
        + " · Xác nhận: " + esc(ce.confirmed_count == null ? "—" : ce.confirmed_count)
        + " · Chờ: " + esc(ce.planned_or_pending_count == null ? "—" : ce.planned_or_pending_count)
        + (Array.isArray(ce.event_identities) && ce.event_identities.length ? " · Sự kiện HOSE: " + ce.event_identities.length : "")
        + (Array.isArray(ce.what_changed) && ce.what_changed.length ? '<div class="cockpit-note mt-1">' + esc(ce.what_changed.join("; ")) + "</div>" : "");
      var eventTypes = {DIVIDEND: "Cổ tức", CASH_DIVIDEND: "Cổ tức tiền mặt", STOCK_DIVIDEND: "Cổ tức cổ phiếu",
        BONUS: "Cổ phiếu thưởng", RIGHTS: "Quyền mua", AGM: "Đại hội cổ đông",
        CORPORATE_ACTION: "Sự kiện doanh nghiệp", BONUS_OR_STOCK_DIVIDEND: "Thưởng hoặc cổ tức cổ phiếu"};
      var dateLabels = {ex_date: "Ngày GDKHQ", effective_date: "Hiệu lực", record_date: "Chốt quyền",
        payment_date: "Thanh toán", announcement_date: "Công bố"};
      (ce.event_details || []).forEach(function(event) {
        var label = eventTypes[event.event_type] || "Sự kiện doanh nghiệp";
        if (event.event_date) label += " · " + dateLabels[event.date_kind] + " " + event.event_date;
        label += " · " + event.status;
        if (event.age_in_sessions != null) label += " · " + event.age_in_sessions + " phiên";
        else if (event.event_date && event.status !== "Sắp tới") label += " · Chưa rõ số phiên";
        eventsHtml += '<div class="cockpit-note mt-1">' + esc(label) + "</div>";
      });
      var eventsEmpty = !(ce.event_details || []).length && ["NO_RETAINED_INTELLIGENCE", "NO_QUALIFIED_CORPORATE_EVENT", "NOT_PROVIDED", "UNAVAILABLE"].indexOf(ce.status || "UNAVAILABLE") >= 0
        && !ce.confirmed_count && !ce.planned_or_pending_count
        && !(Array.isArray(ce.event_identities) && ce.event_identities.length) && !(Array.isArray(ce.what_changed) && ce.what_changed.length);
      if (eventsEmpty) noEvents.push(rec.ticker);
      if ((vh.own_history_state || "UNAVAILABLE") === "UNAVAILABLE") noHistory.push(rec.ticker);
      var posNote = pos && pos.quantity != null ? '<div class="cockpit-note">SL: ' + esc(fmtQty(pos.quantity)) + "</div>" : "";
      var priceCell = pt.scheduled_no_trading_note
        ? ("<b>" + fmtNum(pt.close, 2) + "</b>" + (pt.price_as_of ? ' <span class="cockpit-note">(' + esc(pt.price_as_of) + ")</span>" : "") + '<div class="cockpit-note">' + esc(pt.scheduled_no_trading_note) + "</div>")
        : ("<b>" + fmtNum(pt.close, 2) + "</b> (" + fmtPctFraction(pt.change_pct) + ")");
      return "<tr>"
        + '<td><a class="fw-bold font-monospace" href="investment-workspace.html?ticker=' + encodeURIComponent(rec.ticker) + '&view=dossier">' + esc(rec.ticker) + "</a>"
        + '<div class="cockpit-note">' + esc(rec.sector || rec.exchange || "") + "</div>" + posNote + "</td>"
        + "<td>" + priceCell
        + '<div class="cockpit-note">' + enumWithTitle(TACTICAL_ENTRY_STATE_LABEL, pt.tactical_entry_state) + " · " + enumWithTitle(BREAKOUT_STATE_LABEL, pt.breakout_state) + "</div>"
        + '<div class="cockpit-note">' + transitionText + "</div>" + liquidityHtml + "</td>"
        + "<td>" + filingsHtml + "</td>"
        + (eventsEmpty ? '<td class="po-none">—</td>' : "<td>" + eventsHtml + "</td>")
        + "<td>" + renderValuationSummary(vh, newestPeIso) + "</td>"
        + "</tr>";
    }).join("");
    var gapLine = function (text, tickers) {
      return tickers.length ? '<div class="cockpit-note mt-1">' + text + ": " + (tickers.length === records.length ? "tất cả các mã trên" : esc(tickers.join(", "))) + ".</div>" : "";
    };
    return '<div class="table-responsive"><table class="cockpit-table table-sm mb-0 po-stack">'
      + "<thead><tr><th>Mã</th><th>Giá &amp; Kỹ thuật / Chuyển trạng thái</th><th>BCTC &amp; Cơ bản</th><th>Sự kiện doanh nghiệp</th><th>Định giá (LOCAL) &amp; Lịch sử</th></tr></thead>"
      + "<tbody>" + rows + "</tbody></table></div>"
      + gapLine("Chưa có giá trị giao dịch bình quân 20 phiên từ nguồn chính thức cho", noLiquidity)
      + gapLine("Chưa có thông tin sự kiện doanh nghiệp đã lưu cho", noEvents)
      + gapLine("Chưa đủ chuỗi định giá để so với lịch sử riêng", noHistory);
  }

  function renderBrief(brief) {
    ensureResponsiveStyles();
    var section = document.getElementById("private-owner-holdings-section");
    var body = document.getElementById("private-owner-holdings-body");
    var badge = document.getElementById("private-owner-session-badge");
    if (!section || !body) return;
    section.hidden = false;

    var buildInfo = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO || {};
    var releaseSession = buildInfo.market_session || null;
    var briefSession = brief && brief.session ? brief.session : null;
    var mismatch = Boolean(!briefSession || !releaseSession || briefSession !== releaseSession);

    if (badge) {
      badge.textContent = mismatch
        ? "CẢNH BÁO LỆCH PHIÊN: brief=" + (briefSession || "?") + " ≠ build=" + (releaseSession || "?")
        : "Phiên " + briefSession + " · LOCAL (Nghiên cứu riêng)";
      badge.className = mismatch ? "badge-soft bs-red" : "badge-soft bs-green";
    }

    var q1 = (brief && brief.question_1_market_state) || {};
    var q2 = (brief && brief.question_2_holdings) || {};
    var rights = (brief && brief.data_rights) || {};
    var regime = q1.regime || {};
    var bm = q1.benchmark_index || {};
    var breadth = (q1.breadth && q1.breadth.session_breadth) || {};
    var delta = (q1.breadth && q1.breadth.delta_vs_previous_session) || {};
    var flows = q1.flows_and_liquidity || {};
    var tp = flows.universe_turnover_proxy || {};
    var sectors = q1.sectors || {};
    var rotation = sectors.rotation || {};
    var ROT_STATE = { LEADING: "Dẫn dắt", MIXED: "Phân hoá", WEAKENING: "Suy yếu", DATA_LIMITED: "Thiếu dữ liệu" };
    var ROT_REASON = {
      COMPARABLE: "So sánh được",
      PRIOR_GROUP_MISSING: "Phiên trước không có nhóm này",
      CLASSIFICATION_NAMESPACE_CHANGED: "Đổi hệ phân ngành",
      CLASSIFICATION_OR_COHORT_BASIS_CHANGED: "Đổi cơ sở phân ngành/rổ",
      CURRENT_OR_PRIOR_GROUP_UNUSABLE: "Nhóm thiếu dữ liệu ở một phiên",
      DENOMINATOR_INVALID: "Mẫu số không khớp",
      METRIC_UNAVAILABLE: "Thiếu chỉ tiêu",
      NO_COMPARABLE_PRIOR_SESSION: "không có phiên trước",
      NO_COMPARABLE_GROUPS: "không nhóm nào so sánh được",
      CURRENT_ARTIFACT_MISSING: "Thiếu tệp dữ liệu phiên hiện tại",
      PRIOR_ARTIFACT_MISSING: "Thiếu tệp dữ liệu phiên trước",
      CURRENT_SESSION_NOT_GOVERNED: "Phiên hiện tại chưa được quản trị",
      PRIOR_SESSION_NOT_GOVERNED: "Phiên trước chưa được quản trị",
      CURRENT_IDENTITY_OR_LINEAGE_INVALID: "Định danh hoặc nguồn gốc phiên hiện tại không hợp lệ",
      PRIOR_IDENTITY_OR_LINEAGE_INVALID: "Định danh hoặc nguồn gốc phiên trước không hợp lệ"
    };
    var ENTITY_CLASS_LABEL = { bank: "Ngân hàng", corporate: "Doanh nghiệp phi tài chính", securities: "Công ty chứng khoán", insurance: "Bảo hiểm", finance_company: "Công ty tài chính", unknown: "Chưa xác định" };
    var isEntityClassRow = function (r) { return Boolean(r && typeof r.group_key === "string" && r.group_key.indexOf("|QUALIFIED_ENTITY_CLASS|") >= 0); };
    var allRotationRows = rotation.rows || [];
    var entityClassRowLabels = {};
    allRotationRows.filter(isEntityClassRow).forEach(function (r) {
      if (r && r.label) entityClassRowLabels[r.label] = true;
    });
    var isEntityClassSector = function (s) {
      if (!s) return false;
      if (isEntityClassRow(s)) return true;
      if (s.label && entityClassRowLabels[s.label]) return true;
      return Boolean(!s.group_key && s.label && Object.prototype.hasOwnProperty.call(ENTITY_CLASS_LABEL, s.label));
    };
    var leadingNames = (sectors.leading || []).filter(function (s) { return !isEntityClassSector(s); })
      .map(function (s) { return esc(s.label); }).join(", ") || "Chưa có nhóm dẫn dắt rõ";

    var alertHtml = mismatch
      ? '<div class="vs-alert vs-alert-warning mb-3"><b>Cảnh báo phiên dữ liệu không khớp!</b> Bản tóm tắt riêng mang phiên <code>' + esc(briefSession || "MISSING") + '</code> nhưng bản dựng Dashboard mang phiên <code>' + esc(releaseSession || "MISSING") + "</code>. Không coi đây là dữ liệu cùng phiên.</div>"
      : "";

    var pf = (brief && brief.price_freshness) || q1.price_freshness || null;
    var pfHtml = "";
    if (pf && typeof pf === "object") {
      var pfStatus = pf.status || "UNKNOWN";
      var pfClass = pfStatus === "CURRENT" ? "bs-green" : "bs-amber";
      pfHtml = '<div class="mb-2"><span class="badge-soft ' + pfClass + '" title="' + esc(pfStatus) + '">Giá Screener: ' + esc(enumLabel(PRICE_FRESHNESS_LABEL, pfStatus))
        + (pf.snapshot_session ? " (" + esc(pf.snapshot_session) + ")" : "") + "</span>"
        + (pfStatus !== "CURRENT" && pf.reason ? ' <span class="cockpit-note">' + priceFreshnessReasonHtml(pf.reason) + "</span>" : "") + "</div>";
    }

    var marketStateCode = regime.market_state;
    var marketStateHtml = marketStateCode
      ? (MARKET_STATE_LABEL[marketStateCode] ? '<b title="' + esc(marketStateCode) + '">' + esc(MARKET_STATE_LABEL[marketStateCode]) + "</b>" : "<b><code>" + esc(marketStateCode) + "</code></b>")
      : "<b>Chưa xác định</b>";
    var ffReasonCodesHtml = "";
    if (Array.isArray(flows.foreign_flow_reason_codes) && flows.foreign_flow_reason_codes.length) {
      ffReasonCodesHtml = " (" + flows.foreign_flow_reason_codes.map(function (c) {
        return enumWithCode(FOREIGN_FLOW_REASON_LABEL, c);
      }).join("; ") + ")";
    }

    var summaryCardsHtml = pfHtml + '<div class="cockpit-grid mb-3">'
      + '<div class="cockpit-card"><div class="cockpit-note">1. Chế độ &amp; VN-Index</div><div>' + marketStateHtml + "</div>"
      + '<div class="cockpit-note">VN-Index: ' + fmtNum(bm.close, 2) + " (" + (typeof bm.change_percent === "number" ? (bm.change_percent > 0 ? "+" : "") + fmtNum(bm.change_percent, 2) + "%" : "—") + ")</div></div>"
      + '<div class="cockpit-card"><div class="cockpit-note">Độ rộng &amp; So với ' + esc(q1.previous_qualified_session || "phiên trước") + "</div>"
      + "<div>Tăng <b>" + esc(breadth.up == null ? "—" : breadth.up) + "</b> · Đứng " + esc(breadth.flat == null ? "—" : breadth.flat) + " · Giảm <b>" + esc(breadth.down == null ? "—" : breadth.down) + "</b></div>"
      + '<div class="cockpit-note">Delta tỷ lệ tăng: ' + (typeof delta.advance_ratio_delta_percentage_points === "number" ? (delta.advance_ratio_delta_percentage_points > 0 ? "+" : "") + delta.advance_ratio_delta_percentage_points.toFixed(2) + " đpt (" + (delta.advance_ratio_direction ? enumWithTitle(DIRECTION_LABEL, delta.advance_ratio_direction) : "") + ")" : "Chưa có") + "</div></div>"
      + '<div class="cockpit-card"><div class="cockpit-note">Dòng tiền &amp; Thanh khoản tham khảo</div>'
      + "<div>Khối ngoại: " + enumWithCode(FOREIGN_FLOW_STATUS_LABEL, flows.foreign_flow_status || "UNAVAILABLE") + "</div>"
      + ((flows.foreign_flow_status || "UNAVAILABLE") !== "AVAILABLE"
        ? '<div class="cockpit-note">Toàn thị trường chưa có số đủ điều kiện'
          + ffReasonCodesHtml
          + (brief && brief.foreign_flow_focus && brief.foreign_flow_focus.status === "AVAILABLE" ? "; xem bảng khối ngoại nhóm theo dõi bên dưới." : ".") + "</div>"
        : "")
      + '<div class="cockpit-note">Proxy GTGD (không chính thức): ' + esc(tp.covered_ticker_count == null ? "—" : tp.covered_ticker_count) + " mã</div></div>"
      + '<div class="cockpit-card"><div class="cockpit-note">Nhóm ngành dẫn dắt</div><div>' + leadingNames + "</div></div>"
      + "</div>";

    var rotationRowHtml = function (r) {
      var name = isEntityClassRow(r)
        ? (ENTITY_CLASS_LABEL[r.label]
          ? '<span title="' + esc(r.group_key || r.label) + '">' + esc(ENTITY_CLASS_LABEL[r.label]) + "</span>"
          : '<code title="' + esc(r.group_key || r.label) + '">' + esc(r.label) + "</code>")
        : esc(r.label);
      return "<tr><td>" + name + "</td><td>" + enumWithTitle(ROT_STATE, r.current_state) + " / " + enumWithTitle(ROT_STATE, r.prior_state)
        + "</td><td>" + fmtNum(r.momentum_delta_pp, 2) + "</td><td>" + fmtNum(r.advance_ratio_delta_pp, 2)
        + "</td><td>" + esc((r.coverage || []).join("/")) + " / " + esc((r.prior_coverage || []).join("/"))
        + "</td><td>" + enumWithTitle(ROT_REASON, r.reason || "COMPARABLE") + "</td></tr>";
    };
    var rotationRows = allRotationRows.filter(function (r) { return !isEntityClassRow(r); }).map(rotationRowHtml).join("");
    var entityClassRotationRows = allRotationRows.filter(isEntityClassRow).map(rotationRowHtml).join("");
    var rotationHtml = '<h3 class="h6 mb-2" title="NON_VOTING">Luân chuyển nhóm ngành · chỉ tham khảo</h3>'
      + '<div class="cockpit-note">So với phiên ' + esc(rotation.previous_session || "—")
      + ' · Mẫu quan sát từng phiên có thể thay đổi.</div>'
      + (rotation.status !== "AVAILABLE" ? '<div class="cockpit-note">Chưa có phiên trước so sánh được (' + enumWithTitle(ROT_REASON, rotation.reason || "NO_COMPARABLE_PRIOR_SESSION") + ')</div>' : "")
      + (rotationRows ? '<div class="table-responsive mb-3"><table class="cockpit-table table-sm"><thead><tr><th>Nhóm</th><th>Hôm nay / trước</th><th>Δ trung vị 20 phiên (đpt)</th><th>Δ tỷ lệ tăng (đpt)</th><th>Độ phủ n/N hôm nay / trước</th><th>So sánh</th></tr></thead><tbody>' + rotationRows + '</tbody></table></div>' : "")
      + (entityClassRotationRows ? '<div class="cockpit-note">Theo loại hình doanh nghiệp đã thẩm định — hệ phân loại khác với nhóm ngành ở trên, một mã có thể xuất hiện ở cả hai.</div>'
        + '<div class="table-responsive mb-3"><table class="cockpit-table table-sm"><thead><tr><th>Loại hình DN</th><th>Hôm nay / trước</th><th>Δ trung vị 20 phiên (đpt)</th><th>Δ tỷ lệ tăng (đpt)</th><th>Độ phủ n/N hôm nay / trước</th><th>So sánh</th></tr></thead><tbody>' + entityClassRotationRows + '</tbody></table></div>' : "");

    var holdingsAlertsHtml = "";
    if (Array.isArray(q2.holdings_alerts) && q2.holdings_alerts.length) {
      var alertsByTicker = {}, alertTickers = [];
      q2.holdings_alerts.forEach(function (a) {
        if (!Object.prototype.hasOwnProperty.call(alertsByTicker, a.ticker)) { alertsByTicker[a.ticker] = []; alertTickers.push(a.ticker); }
        alertsByTicker[a.ticker].push(a);
      });
      holdingsAlertsHtml = '<div class="vs-alert vs-alert-warning mb-2"><b>Cảnh báo danh mục (' + esc(q2.holdings_alerts.length) + "):</b><ul class='mb-0 mt-1'>"
        + alertTickers.map(function (t) {
          return "<li><b>" + esc(t) + "</b><br>" + alertsByTicker[t].map(function (a) {
            return enumWithTitle(HOLDINGS_ALERT_KIND_LABEL, a.kind) + ": " + formatAlertSummary(a);
          }).join("<br>") + "</li>";
        }).join("")
        + "</ul></div>";
    }
    var findingRows = Array.isArray(q2.statement_findings) ? q2.statement_findings : [];
    var findingsHtml = findingRows.length
      ? '<details class="mt-3 mb-3" data-statement-findings><summary class="fw-semibold" style="cursor:pointer">Điểm cần xem trong báo cáo quý (' + esc(findingRows.length) + ' mã)</summary>'
        + findingRows.map(function (f) {
          return '<div class="mt-2"><b>' + esc(f.ticker) + '</b><ul class="mb-0">' + f.points.map(function (p) {
            return "<li>" + esc(p.text) + ' (<a href="' + esc(f.source_url) + "#page=" + esc(p.page) + '" target="_blank" rel="noopener noreferrer">trang ' + esc(p.page) + "</a>)</li>";
          }).join("") + "</ul></div>";
        }).join("") + "</details>"
      : "";

    var holdingsBlock = "";
    if (q2.portfolio_status === "READY" || q2.portfolio_status === "EXPLICIT_TICKER_OVERRIDE") {
      holdingsBlock += '<h3 class="h6 mb-2">Vị thế nắm giữ xác nhận (' + esc(q2.confirmed_count) + ' mã · ' + enumWithTitle(PORTFOLIO_STATUS_LABEL, q2.portfolio_status) + ")</h3>"
        + holdingsAlertsHtml
        + renderTickerRows(q2.confirmed_holdings);
    } else {
      var psMissing = q2.portfolio_status || "PRIVATE_PORTFOLIO_NOT_SUPPLIED";
      holdingsBlock += '<div class="vs-alert vs-alert-warning mb-3"><b>' + enumWithCode(PORTFOLIO_STATUS_LABEL, psMissing) + '</b> — Không suy diễn danh sách theo dõi thành vị thế nắm giữ.</div>';
    }

    if (Array.isArray(q2.unresolved_holdings) && q2.unresolved_holdings.length) {
      holdingsBlock += '<div class="mt-3"><h3 class="h6 mb-1">Vị thế chưa đối soát (chỉ xem xét, không suy diễn hành động)</h3><ul class="cockpit-list">'
        + q2.unresolved_holdings.map(function (u) {
          var noteHtml = enumWithCode(UNRESOLVED_NOTE_LABEL, u.note);
          return "<li><b>" + esc(u.ticker) + "</b> — " + noteHtml + "</li>";
        }).join("")
        + "</ul></div>";
    }
    holdingsBlock += findingsHtml;

    var focus = q2.owner_focus_scope || {};
    if (Array.isArray(focus.records) && focus.records.length) {
      holdingsBlock += '<details class="mt-3 mb-3"' + (q2.confirmed_count ? "" : " open") + '>'
        + '<summary class="fw-semibold" style="cursor:pointer">Phạm vi theo dõi Owner Focus (' + esc(focus.count) + ' mã — KHÔNG phải vị thế nắm giữ)</summary>'
        + '<div class="mt-2">' + renderTickerRows(focus.records) + "</div></details>";
    }

    var setupWatch = (brief && brief.structure_base_setup_watch) || null;
    if (setupWatch && Array.isArray(setupWatch.rows) && setupWatch.rows.length) {
      var setupRowsHtml = setupWatch.rows.slice(0, 10).map(function (sr) {
        return "<tr><td class='font-monospace fw-bold'>" + esc(sr.ticker) + "</td><td>" + enumWithTitle(SETUP_WATCH_STATE_LABEL, sr.setup_state || sr.state || "WATCH") + "</td><td>" + fmtNum(sr.close, 2) + "</td><td>" + esc(sr.trigger_level == null ? "—" : sr.trigger_level) + "</td><td>" + esc(sr.invalidation_level == null ? "—" : sr.invalidation_level) + "</td></tr>";
      }).join("");
      holdingsBlock += '<details class="mt-3 mb-3"><summary class="fw-semibold" style="cursor:pointer">Theo dõi nền tích lũy L8 (' + esc(setupWatch.rows.length) + ' mã · chỉ quan sát 60 phiên, chưa hiệu chỉnh xác suất)</summary>'
        + '<div class="table-responsive mt-2"><table class="cockpit-table table-sm mb-0"><thead><tr><th>Mã</th><th>Trạng thái</th><th>Giá</th><th>Mốc kích hoạt</th><th>Vô hiệu</th></tr></thead><tbody>'
        + setupRowsHtml + "</tbody></table></div></details>";
    }

    var attrNote = Array.isArray(rights.attributions_present) && rights.attributions_present.length
      ? " · Nguồn định giá nghiên cứu: " + esc(rights.attributions_present.join("; ")) : "";
    var footerNote = '<div class="cockpit-note mt-3"><span class="badge-soft bs-amber">Nghiên cứu — không phải số liệu chính thức</span> '
      + "Bề mặt LOCAL chỉ lưu trên máy cá nhân, không đẩy lên Git/GitHub Pages; không phải lệnh giao dịch." + attrNote + "</div>";

    var heldTickerSet = {};
    (q2.confirmed_holdings || []).forEach(function (h) { if (h && h.ticker) heldTickerSet[h.ticker] = true; });
    var watchTickerSet = {};
    (focus.tickers || []).forEach(function (t) { if (t) watchTickerSet[t] = true; });
    (focus.records || []).forEach(function (r) { if (r && r.ticker) watchTickerSet[r.ticker] = true; });

    var calendar = (brief && brief.event_calendar) || {};
    var eventTypes = { CASH_DIVIDEND: "Cổ tức tiền mặt", STOCK_DIVIDEND: "Cổ tức cổ phiếu", BONUS: "Cổ phiếu thưởng", RIGHTS: "Quyền mua", AGM: "Đại hội cổ đông", OTHER: "Sự kiện khác", UNKNOWN: "Chưa xác định" };
    var dateLabels = { ex_date: "GDKHQ", record_date: "Đăng ký cuối cùng", execution_date: "Thực hiện" };
    var stateLabels = { UPCOMING: "Sắp tới", EX_DATE_TODAY: "GDKHQ hôm nay", RECENT: "Gần đây", PAST: "Đã qua ngày GDKHQ", DATE_INCOMPLETE: "Thiếu ngày GDKHQ", EX_DATE_OFFICIAL_QUALIFIED: "Ngày GDKHQ đã xác nhận", PLANNED: "Dự kiến", OBSERVED: "Đã quan sát", QUALIFIED: "Đã xác nhận", UNKNOWN: "Chưa xác định" };
    var termLabels = { cash_per_share: "Tiền/cổ phiếu", cash_amount_per_share: "Tiền/cổ phiếu", ratio: "Tỷ lệ" };
    var calendarBadge = function (r) {
      if (r && r.badge) return r.badge;
      if (r && heldTickerSet[r.ticker]) return "Đang nắm giữ";
      if (r && watchTickerSet[r.ticker]) return "Theo dõi";
      return null;
    };
    var deriveCalendarEventStateHtml = function (r, session) {
      var state = r && r.event_state;
      var d = (r && r.dates) || {};
      if (session && state !== "EX_DATE_TODAY" && state !== "UPCOMING" && !(d.ex_date && d.ex_date >= session)) {
        if (d.execution_date === session) {
          return '<span title="' + esc(state || "EXECUTION_TODAY") + '">Thực hiện hôm nay</span>';
        }
        if (d.execution_date && d.execution_date > session) {
          var futureDates = [d.ex_date, d.record_date, d.execution_date].filter(function (v) { return Boolean(v && v > session); }).sort();
          if (futureDates.length && futureDates[0] === d.execution_date) {
            return '<span title="' + esc(state || "UPCOMING_EXECUTION") + '">Sắp thực hiện</span>';
          }
        }
      }
      return state ? enumWithTitle(stateLabels, state) : "";
    };
    var calendarHtml = '<h3 class="h6 mb-2" title="NON_VOTING">Lịch sự kiện doanh nghiệp sắp tới · chỉ tham khảo</h3>'
      + '<div class="cockpit-note">' + esc(calendar.coverage_note || "HNX/UPCOM: chỉ mục thực hiện quyền HNX; HOSE: chỉ HPG, độ phủ hạn chế. Thiếu dữ liệu HOSE không có nghĩa là không có sự kiện.") + '</div>';
    if (mismatch || calendar.session !== briefSession || calendar.status !== "AVAILABLE") {
      calendarHtml += '<div class="cockpit-note mb-3">Chưa có dữ liệu sự kiện chính thức đúng phiên.</div>';
    } else {
      var hnxWindow = ((calendar.source_coverage || {}).hnx_rights || {}).requested_ex_date_window || [];
      calendarHtml += '<div class="cockpit-note">Đến ' + esc(calendar.horizon_end) + ' · 30 ngày lịch; phạm vi GDKHQ HNX: ' + esc(hnxWindow.join(" – ") || "chưa rõ") + '. Ngày thực hiện là ngày công bố trong lịch.</div>';
      var sourceCell = function (r) {
        var url = String(r.source_url || "");
        var host = (url.match(/^https?:\/\/([^\/?#]+)/i) || [])[1];
        var tip = esc(String(r.source_identity || ""));
        return host
          ? '<a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer" title="' + tip + '">' + esc(host) + ' ↗</a>'
          : '<span title="' + tip + '">' + esc(r.source || "—") + '</span>';
      };
      var renderCalendarRow = function (r) {
        var dates = Object.keys(r.dates || {}).map(function (key) {
          return esc(dateLabels[key]) + ': ' + esc(r.dates[key]) + (key === 'ex_date' && r.ex_today ? ' <b>(hôm nay)</b>' : '');
        }).join('<br>');
        var terms = Object.keys(r.terms || {}).map(function (key) { return esc(termLabels[key]) + ': ' + esc(typeof r.terms[key] === 'object' ? JSON.stringify(r.terms[key]) : r.terms[key]); }).join('<br>');
        var states = [
          deriveCalendarEventStateHtml(r, briefSession),
          r.lifecycle_state ? enumWithTitle(stateLabels, r.lifecycle_state) : "",
          r.qualification ? enumWithTitle(stateLabels, r.qualification) : ""
        ].filter(Boolean).join('<br>');
        var badgeText = calendarBadge(r);
        var badgeCls = badgeText === "Đang nắm giữ" ? "bs-green" : "bs-blue";
        return '<tr><td>' + dates + '</td><td><b>' + esc(r.ticker) + '</b>' + (badgeText ? '<br><span class="badge-soft ' + badgeCls + '">' + esc(badgeText) + '</span>' : '')
          + '</td><td>' + enumWithTitle(eventTypes, r.event_type) + '</td><td>' + (terms || '—') + '</td><td>' + states
          + '</td><td>' + sourceCell(r) + '</td></tr>';
      };
      var renderCalendarTable = function (rows, wrapClass) {
        return '<div class="table-responsive ' + wrapClass + '"><table class="cockpit-table table-sm"><thead><tr><th>Ngày</th><th>Mã</th><th>Loại sự kiện</th><th>Điều khoản</th><th>Trạng thái nguồn</th><th>Nguồn chính thức</th></tr></thead><tbody>'
          + rows.map(renderCalendarRow).join('') + '</tbody></table></div>';
      };
      var allCalRows = calendar.rows || [];
      if (!allCalRows.length) {
        calendarHtml += '<div class="cockpit-note mb-3">Chưa có sự kiện được ghi nhận trong khoảng ngày và phạm vi nguồn này.</div>';
      } else {
        var focusCalRows = allCalRows.filter(function (r) { return Boolean(calendarBadge(r)); });
        if (focusCalRows.length) {
          calendarHtml += renderCalendarTable(focusCalRows, "mb-2");
        } else {
          calendarHtml += '<div class="cockpit-note mb-2">Không có sự kiện nào cho các mã đang nắm giữ hoặc theo dõi trong khoảng ngày và phạm vi nguồn này.</div>';
        }
        calendarHtml += '<details class="mb-3"><summary class="fw-semibold" style="cursor:pointer">Toàn bộ lịch sự kiện thị trường (' + esc(allCalRows.length) + ' sự kiện)</summary>'
          + renderCalendarTable(allCalRows, "mt-2 mb-0") + '</details>';
      }
    }
    var ffFocus = (brief && brief.foreign_flow_focus) || {};
    var foreignFlowHtml = '<h3 class="h6 mb-2" title="NON_VOTING">Dòng tiền khối ngoại · nhóm theo dõi · chỉ tham khảo</h3>'
      + '<div class="cockpit-note">' + esc(ffFocus.boundary || "Giá trị mua/bán ròng khối ngoại (DNSE), không phải tín hiệu; không suy ra room, khối lượng hay ý đồ.") + "</div>";
    if (mismatch || ffFocus.session !== briefSession) {
      foreignFlowHtml += '<div class="cockpit-note mb-3">Chưa có dữ liệu dòng tiền khối ngoại đúng phiên.</div>';
    } else if (!Array.isArray(ffFocus.rows) || !ffFocus.rows.length) {
      foreignFlowHtml += '<div class="cockpit-note mb-3">Chưa có dữ liệu dòng tiền khối ngoại cho nhóm theo dõi.</div>';
    } else {
      var winKeyMap = {};
      var winKeys = [];
      ffFocus.rows.forEach(function (r) {
        if (r && r.status === "CURRENT" && r.windows && typeof r.windows === "object") {
          Object.keys(r.windows).forEach(function (k) {
            if (!winKeyMap[k]) {
              winKeyMap[k] = true;
              winKeys.push(k);
            }
          });
        }
      });
      if (!winKeys.length) winKeys = ["5_session", "10_session"];
      var winLabel = function (k) {
        var m = String(k).match(/^(\d+)_session$/);
        return m ? ("Ròng " + m[1] + " phiên") : k;
      };
      var ffRowsHtml = ffFocus.rows.map(function (r) {
        var isCurrent = Boolean(r && r.status === "CURRENT");
        var winCells = winKeys.map(function (k) {
          if (!isCurrent) return "<td>—</td>";
          var w = (r.windows && r.windows[k]) || null;
          if (!w) return "<td>—</td>";
          if (w.complete && typeof w.cumulative_net_value_vnd === "number") {
            return "<td>" + renderFlowNetBadge(w.cumulative_net_value_vnd) + "</td>";
          }
          var covNote = w.coverage === "incomplete" ? "chưa đủ phiên"
            : (w.coverage === "unverifiable" ? "chưa xác minh liên tục" : (w.coverage || "chưa đủ"));
          return '<td>—<div class="cockpit-note">' + esc(covNote) + "</div></td>";
        }).join("");
        var statusCell;
        if (isCurrent) {
          var md = r.missing_days || {};
          var noteParts = [];
          if (md.has_window_gap) {
            noteParts.push("Có phiên thiếu trong cửa sổ");
          } else if (Array.isArray(md.incomplete_windows) && md.incomplete_windows.length) {
            noteParts.push("Cửa sổ chưa đầy đủ/chưa xác minh liên tục");
          }
          statusCell = '<span class="badge-soft bs-green" title="CURRENT">Đúng phiên</span>'
            + (noteParts.length ? '<div class="cockpit-note">' + esc(noteParts.join(" · ")) + "</div>" : "");
        } else {
          var stCode = (r && r.status) || "UNAVAILABLE";
          var stLabel = stCode === "MISSING" ? "Thiếu dữ liệu" : (stCode === "UNAVAILABLE" ? "Chưa khả dụng" : "Chưa đúng phiên");
          var latestNote = r && r.latest_session_date ? " (gần nhất: " + r.latest_session_date + ")" : "";
          statusCell = '<span class="badge-soft bs-amber" title="' + esc(stCode) + '">' + esc(stLabel) + "</span>"
            + '<div class="cockpit-note">' + esc(ffReasonVi(r) + latestNote) + "</div>";
        }
        return "<tr>"
          + "<td><b>" + esc(r && r.ticker) + "</b></td>"
          + "<td>" + esc((r && r.latest_session_date) || "—") + "</td>"
          + "<td>" + (isCurrent ? esc(fmtVndTy(r.foreign_buy_value_vnd, false)) : "—") + "</td>"
          + "<td>" + (isCurrent ? esc(fmtVndTy(r.foreign_sell_value_vnd, false)) : "—") + "</td>"
          + "<td>" + (isCurrent ? renderFlowNetBadge(r.foreign_net_value_vnd) : "—") + "</td>"
          + winCells
          + "<td>" + statusCell + "</td>"
          + "</tr>";
      }).join("");
      var winHeaders = winKeys.map(function (k) { return "<th>" + esc(winLabel(k)) + "</th>"; }).join("");
      foreignFlowHtml += '<div class="cockpit-note">Phiên ' + esc(ffFocus.session || briefSession)
        + " · Đúng phiên: " + esc(ffFocus.current_count == null ? "—" : ffFocus.current_count)
        + "/" + esc(ffFocus.cohort_count == null ? ffFocus.rows.length : ffFocus.cohort_count)
        + " mã (đơn vị: tỷ đồng).</div>"
        + '<div class="table-responsive mb-3"><table class="cockpit-table table-sm">'
        + "<thead><tr><th>Mã</th><th>Phiên</th><th>Mua (tỷ)</th><th>Bán (tỷ)</th><th>Ròng phiên (tỷ)</th>"
        + winHeaders + "<th>Độ mới / Trạng thái</th></tr></thead>"
        + "<tbody>" + ffRowsHtml + "</tbody></table></div>";
    }
    var boardComp = (brief && brief.board_composition) || {};
    var boardCompHtml = '<h3 class="h6 mb-2" title="NON_VOTING">Cơ cấu khớp lệnh / thỏa thuận · chỉ tham khảo</h3>'
      + '<div class="cockpit-note">' + esc(boardComp.boundary || "Chỉ mô tả từ bộ đếm thô của nguồn DNSE trong riêng phiên này; không phải tỷ trọng cổ phiếu khớp lệnh hay giá trị giao dịch, không phải quy mô kinh tế, không phải năng lực khớp lệnh, định cỡ vị thế hay ADTV/ADV.") + "</div>";
    if (mismatch || boardComp.session !== briefSession) {
      var bcMismatchReason = boardComp.reason ? " — " + reasonWithCode(BOARD_COMP_REASON_LABEL, BOARD_COMP_REASON_PREFIXES, boardComp.reason) : "";
      boardCompHtml += '<div class="cockpit-note mb-3"><span class="badge-soft bs-amber" title="STALE">' + esc(BOARD_COMP_STATUS_LABEL.STALE) + '</span> Chưa có dữ liệu cơ cấu khớp lệnh / thỏa thuận đúng phiên' + bcMismatchReason + ".</div>";
    } else if (boardComp.status !== "AVAILABLE") {
      var bcStatus = String(boardComp.status || "UNAVAILABLE");
      var bcReason = boardComp.reason ? " — " + reasonWithCode(BOARD_COMP_REASON_LABEL, BOARD_COMP_REASON_PREFIXES, boardComp.reason) : "";
      boardCompHtml += '<div class="cockpit-note mb-3"><span class="badge-soft bs-amber" title="' + esc(bcStatus) + '">' + esc(enumLabel(BOARD_COMP_STATUS_LABEL, bcStatus)) + "</span> Chưa khả dụng" + bcReason + ".</div>";
    } else {
      var bcCov = (boardComp.coverage && typeof boardComp.coverage === "object") ? boardComp.coverage : {};
      var bcElig = bcCov.eligible_current_session_count == null ? "—" : bcCov.eligible_current_session_count;
      var bcRec = bcCov.reconciled_count == null ? "—" : bcCov.reconciled_count;
      var bcDispMap = (bcCov.disposition_counts && typeof bcCov.disposition_counts === "object") ? bcCov.disposition_counts : {};
      var bcDispParts = Object.keys(bcDispMap).sort().map(function (k) {
        return enumWithTitle(BOARD_COMP_DISPOSITION_LABEL, k) + ": " + esc(bcDispMap[k]);
      });
      boardCompHtml += '<div class="cockpit-note">Phiên ' + esc(boardComp.session || briefSession)
        + " · Đủ điều kiện: <b>" + esc(bcElig) + "/" + esc(bcRec) + "</b>"
        + (bcDispParts.length ? " · Phân loại: " + bcDispParts.join(" · ") : "")
        + "</div>";
      var bcRows = Array.isArray(boardComp.rows) ? boardComp.rows : [];
      if (!bcRows.length) {
        boardCompHtml += '<div class="cockpit-note mb-3">Chưa có mã nào trong nhóm nắm giữ / theo dõi.</div>';
      } else {
        var bcRowsHtml = bcRows.map(function (r) {
          var isEligible = Boolean(r && r.disposition === "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE" && r.eligible !== false);
          var cats = isEligible && r.categories && typeof r.categories === "object" ? r.categories : null;
          var dispCode = (r && r.disposition) || "UNAVAILABLE";
          var dispCell = isEligible
            ? '<span class="badge-soft bs-green" title="' + esc(r.disposition) + '">' + esc(enumLabel(BOARD_COMP_DISPOSITION_LABEL, r.disposition)) + "</span>"
            : '<span class="badge-soft bs-amber" title="' + esc(dispCode) + '">' + esc(enumLabel(BOARD_COMP_DISPOSITION_LABEL, dispCode)) + "</span>"
              + (r && r.reason ? '<div class="cockpit-note">' + reasonWithCode(BOARD_COMP_REASON_LABEL, BOARD_COMP_REASON_PREFIXES, r.reason) + "</div>" : "");
          var tickerCell = "<b>" + esc(r && r.ticker) + "</b>"
            + (r && r.badge ? '<br><span class="badge-soft bs-blue">' + esc(r.badge) + "</span>" : "");
          return "<tr>"
            + "<td>" + tickerCell + "</td>"
            + "<td>" + dispCell + "</td>"
            + (isEligible ? renderBoardCatCell(cats, "MATCHED_ROUND_LOT") : "<td>—</td>")
            + (isEligible ? renderBoardCatCell(cats, "MATCHED_ODD_LOT") : "<td>—</td>")
            + (isEligible ? renderBoardCatCell(cats, "PUT_THROUGH_ROUND_LOT") : "<td>—</td>")
            + (isEligible ? renderBoardCatCell(cats, "PUT_THROUGH_ODD_LOT") : "<td>—</td>")
            + "<td>" + (isEligible ? esc(r.latest_board_raw_time || "—") : "—") + "</td>"
            + "<td>" + (isEligible && r.boards_not_counted_count != null ? esc(r.boards_not_counted_count) : "—") + "</td>"
            + "</tr>";
        }).join("");
        boardCompHtml += '<div class="table-responsive mb-3"><table class="cockpit-table table-sm">'
          + "<thead><tr><th>Mã</th><th>Phân loại</th><th>Khớp lô chẵn</th><th>Khớp lô lẻ</th><th>Thỏa thuận lô chẵn</th><th>Thỏa thuận lô lẻ</th><th>Giờ bảng gần nhất</th><th>Bảng không tính</th></tr></thead>"
          + "<tbody>" + bcRowsHtml + "</tbody></table></div>";
      }
    }
    var track = (brief && brief.decision_track_record) || {};
    var trackHtml = '<h3 class="h6 mb-2" title="NON_VOTING">Kết quả nghiên cứu trước đây · chỉ tham khảo</h3>'
      + '<div class="cockpit-note">' + esc(track.boundary || "Thống kê mô tả ban đầu; chưa hiệu chuẩn.") + '</div>';
    if (mismatch || track.session !== briefSession || track.status !== "AVAILABLE") {
      var trStatus = (mismatch || track.session !== briefSession) ? "STALE" : "UNAVAILABLE";
      trackHtml += '<div class="cockpit-note mb-3">' + enumWithCode(TRACK_RECORD_STATUS_LABEL, trStatus)
        + ' · ' + (track.reason ? reasonWithCode(TRACK_RECORD_REASON_LABEL, TRACK_RECORD_REASON_PREFIXES, track.reason) : "Chưa có dữ liệu đúng phiên") + '</div>';
    } else {
      trackHtml += '<div class="cockpit-note">Phiên công bố ' + esc(track.artifact_session) + ' · Cửa sổ quyết định '
        + esc(track.window_start) + ' – ' + esc(track.window_end) + '</div>';
      trackHtml += '<div class="table-responsive mb-3"><table class="cockpit-table table-sm">'
        + '<thead><tr><th>Kỳ hạn</th><th>Đủ điều kiện</th><th>Chờ thêm phiên</th><th>Trạng thái khác</th></tr></thead><tbody>'
        + track.horizons.map(function (r) {
          return '<tr><td>' + esc(r.horizon) + '</td><td>' + esc(r.mature) + '</td><td>' + esc(r.pending) + '</td><td>' + esc(r.other) + '</td></tr>';
        }).join('') + '</tbody></table></div>';
      trackHtml += '<div class="table-responsive mb-3"><table class="cockpit-table table-sm">'
        + '<thead><tr><th>Tư thế nghiên cứu T+5</th><th>Phiên bản chính sách</th><th>Mẫu đủ / tổng</th><th>Trung vị lợi suất đóng cửa</th><th>Tỷ lệ lợi suất dương</th><th>Trung vị CLOSE_MFE</th><th>Trung vị CLOSE_MAE</th></tr></thead><tbody>'
        + track.rows.map(function (r) {
          var trLabel = POSTURE_LABEL[r.value];
          var trCell = trLabel ? ('<span title="' + esc(r.value) + '">' + esc(trLabel) + '</span>') : esc(r.value);
          var epochLabel = POLICY_EPOCH_LABEL[r.fundamental_decision_policy_version];
          var epochCell = epochLabel ? ('<span title="' + esc(r.fundamental_decision_policy_version) + '">' + esc(epochLabel) + '</span>') : esc(r.fundamental_decision_policy_version);
          return '<tr><td>' + trCell + '</td><td>' + epochCell
            + '</td><td>' + esc(r.mature_T5_sample_size) + '/' + esc(r.sample_size) + (r.small_sample ? ' · Mẫu nhỏ' : '')
            + '</td><td>' + esc(fmtPctFraction(r.median_forward_return_T5)) + '</td><td>' + esc(fmtPctFraction((r.observed_positive_rate_T5 || {}).value))
            + '</td><td>' + esc(fmtPctFraction(r.median_CLOSE_MFE_T5)) + '</td><td>' + esc(fmtPctFraction(r.median_CLOSE_MAE_T5)) + '</td></tr>';
        }).join('') + '</tbody></table></div>';
    }
    // Market-wide background tables stay one tap away, below what the Owner holds.
    var fold = function (html) {
      return html.replace(/^<h3 class="h6 mb-2" title="NON_VOTING">(.*?)<\/h3>/, '<details class="mb-3"><summary class="fw-semibold mb-2" style="cursor:pointer" title="NON_VOTING">$1</summary>') + "</details>";
    };
    body.innerHTML = alertHtml + summaryCardsHtml + holdingsBlock + calendarHtml + foreignFlowHtml + fold(rotationHtml) + fold(boardCompHtml) + fold(trackHtml) + footerNote;
  }

  function boot() {
    if (!isLocalSurface()) return;
    fetch("data/private_owner_brief.json", { cache: "no-cache" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP_" + res.status);
        return res.json();
      })
      .then(renderBrief)
      .catch(function () {
        if (window.PRIVATE_OWNER_BRIEF) {
          renderBrief(window.PRIVATE_OWNER_BRIEF);
        }
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
"""


def _mount_private_holdings_panel_in_local_dashboard(output_dir: Path) -> bool:
    """Progressively mount the LOCAL-only Question 2 panel into output_dir/dashboard.html.

    Never touches the read-only market-dashboard git checkout (web_dir). Idempotent.
    """
    js_target = output_dir / "assets" / "js" / "private-owner-holdings.js"
    _write_if_changed(js_target, _PRIVATE_OWNER_HOLDINGS_JS)

    dashboard_html = output_dir / "dashboard.html"
    if not dashboard_html.is_file():
        return False
    original = dashboard_html.read_text(encoding="utf-8")
    if _PRIVATE_PANEL_MARKER in original:
        return False
    updated = original
    # Insert right after the opening hero/pulse section (or right after <main ...>) so Question 1 + 2 are immediately visible.
    anchor = '<section class="card mb-4" aria-labelledby="home-market-close-heading">'
    if anchor in updated:
        updated = updated.replace(anchor, _PRIVATE_PANEL_SECTION_HTML + "        " + anchor, 1)
    elif "</main>" in updated:
        updated = updated.replace("</main>", _PRIVATE_PANEL_SECTION_HTML + "      </main>", 1)
    else:
        return False
    if "</body>" in updated:
        updated = updated.replace("</body>", _PRIVATE_PANEL_SCRIPTS_HTML + "</body>", 1)
    else:
        updated += _PRIVATE_PANEL_SCRIPTS_HTML
    dashboard_html.write_text(updated, encoding="utf-8", newline="\n")
    return True


class PrivateOwnerSurfaceError(RuntimeError):
    """Fail-closed error inside private surface materialization (caught fail-soft by Daily)."""


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_if_changed(path: Path, content: str | bytes) -> bool:
    raw = content.encode("utf-8") if isinstance(content, str) else content
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_bytes() == raw:
        return False
    atomic_write_file(path, raw)
    return True


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def default_private_surface_root(
    *, runtime_root: Path | None = None, profile: Mapping[str, Any] | None = None,
) -> Path:
    """Resolve the local-only output root outside Git (never inside market-dashboard).

    ``profile`` is the qualified workspace profile resolved by the composition root
    (``runtime_paths.workspace_profile()``); this core module never imports runtime paths.
    """
    configured = os.environ.get(OUTPUT_ROOT_ENV, "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    if profile:
        destination = profile["paths"]["logs"].parent / "private-dashboard"
        if destination.is_symlink() or destination.is_junction():
            raise PrivateOwnerSurfaceError("PRIVATE_OWNER_SURFACE_ROOT_REDIRECTED")
        return destination
    if runtime_root is not None:
        return Path(runtime_root).resolve().parent / "private-dashboard"
    user_profile = os.environ.get("USERPROFILE")
    base = Path(user_profile) if user_profile else Path.home()
    return base / ".stocklookup" / "private-dashboard"


def _read_workspace_header(path: Path) -> dict[str, Any]:
    header: dict[str, Any] = {}
    with path.open(encoding="utf-8-sig") as handle:
        parser = ObjectStream(handle, sorted_required=False)
        for key in parser.members():
            if key in {"cards", "records"} and parser.peek() == "{":
                for _ticker in parser.members():
                    parser.value()
            else:
                header[key] = parser.value()
        if parser.peek():
            raise PrivateOwnerSurfaceError("WORKSPACE_TRAILING_JSON")
    return header


def _check_runtime_exact_session(
    runtime_root: Path, session: str, resolve_release_session: Callable[..., Any],
) -> tuple[bool, list[str]]:
    """Verify whether dashboard-runtime already serves exact-session coherent artifacts."""
    reasons: list[str] = []
    required_session_files = [
        name for name in ("screen_snapshot.csv", "market_breadth.csv", "analysis_latest.json")
        if (runtime_root / name).is_file()
    ]
    if len(required_session_files) < 3:
        missing = sorted({"screen_snapshot.csv", "market_breadth.csv", "analysis_latest.json"} - set(required_session_files))
        reasons.append("RUNTIME_SESSION_FILES_MISSING:" + ",".join(missing))
    else:
        report = resolve_release_session(runtime_root, required_session_files)
        if not report.ready or report.session != session:
            detail = "|".join([*report.problems, *report.mismatch_lines()])
            reasons.append(
                f"RUNTIME_RELEASE_SESSION_MISMATCH:expected={session}:observed={report.session}"
                + (f":{detail}" if detail else "")
            )

    for rel, key in (
        ("data/current_decision_cockpit.json", "session"),
        ("data/dashboard_home_summary.json", "as_of_session"),
        ("data/screener_master_projection.json", "as_of_session"),
    ):
        payload = _load_json(runtime_root / rel)
        if payload is None:
            reasons.append(f"RUNTIME_ARTIFACT_MISSING_OR_UNREADABLE:{rel}")
        elif payload.get(key) != session:
            reasons.append(f"RUNTIME_ARTIFACT_SESSION_MISMATCH:{rel}:{payload.get(key)}!={session}")

    ws_path = runtime_root / "data/investment_decision_workspace.json"
    if not ws_path.is_file():
        reasons.append("RUNTIME_WORKSPACE_MISSING")
    else:
        try:
            header = _read_workspace_header(ws_path)
            if header.get("as_of_session") != session:
                reasons.append(f"RUNTIME_WORKSPACE_SESSION_MISMATCH:{header.get('as_of_session')}!={session}")
        except Exception as exc:
            reasons.append(f"RUNTIME_WORKSPACE_UNREADABLE:{type(exc).__name__}")
    return not reasons, reasons


def _ensure_exact_session_runtime(
    repo_root: Path | None,
    runtime_root: Path,
    session: str,
    *,
    producer_run_identity: str | None = None,
    ensure_runtime: bool = True,
    resolve_release_session: Callable[..., Any],
    materialize_runtime: Callable[..., Any] | None = None,
) -> str:
    ok, reasons = _check_runtime_exact_session(runtime_root, session, resolve_release_session)
    if ok:
        return "REUSED_EXACT_SESSION_RUNTIME"
    if not ensure_runtime or repo_root is None or materialize_runtime is None:
        raise PrivateOwnerSurfaceError("RUNTIME_NOT_SESSION_EXACT:" + ";".join(reasons))
    try:
        materialize_runtime(repo_root, runtime_root, session, producer_run_identity=producer_run_identity)
    except Exception as exc:  # noqa: BLE001 -- the injected governed boundary owns its error types
        raise PrivateOwnerSurfaceError(f"CANONICAL_RUNTIME_MATERIALIZATION_FAILED:{exc}") from exc
    ok_after, reasons_after = _check_runtime_exact_session(runtime_root, session, resolve_release_session)
    if not ok_after:
        raise PrivateOwnerSurfaceError("RUNTIME_STILL_NOT_SESSION_EXACT:" + ";".join(reasons_after))
    return "MATERIALIZED_RELEASE_READY_RUNTIME"


def _copy_dashboard_app_shell(web_dir: Path, output_dir: Path) -> dict[str, int]:
    """Copy read-only static Dashboard UI assets into output_dir. Never mutates web_dir."""
    if not web_dir.is_dir() or not (web_dir / "dashboard.html").is_file():
        raise PrivateOwnerSurfaceError(f"DASHBOARD_APP_SHELL_MISSING:{web_dir}")
    copied = 0
    unchanged = 0
    for item in sorted(web_dir.iterdir()):
        if not item.is_file():
            continue
        if item.name in _SKIP_STATIC_ROOT_FILES:
            continue
        if item.suffix.lower() not in _STATIC_ROOT_SUFFIXES:
            continue
        if item.suffix.lower() == ".html" and item.name.startswith(_SKIP_HTML_PREFIXES):
            continue
        target = output_dir / item.name
        if _write_if_changed(target, item.read_bytes()):
            copied += 1
        else:
            unchanged += 1

    assets_src = web_dir / "assets"
    if assets_src.is_dir():
        for src in sorted(assets_src.rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(web_dir)
            target = output_dir / rel
            if _write_if_changed(target, src.read_bytes()):
                copied += 1
            else:
                unchanged += 1
    return {"copied": copied, "unchanged": unchanged}


def _stream_workspace_local_read_model(
    workspace_path: Path,
    output_dir: Path,
    *,
    session: str,
    rights: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Stream investment_decision_workspace.json into LOCAL workspace_index + detail shards.

    Uses ``ObjectStream`` plus temporary per-shard JSONL spill files so peak RAM stays
    bounded to one detail shard (~10-20 MB) instead of holding the full ~300 MB monolith.
    Applies ``project_surface(card, surface="LOCAL")`` per card so LOCAL data-rights grants
    are enforced fail-closed without stripping granted local research values.
    """
    rights = load_rights() if rights is None else rights
    header: dict[str, Any] = {}
    index_cards: dict[str, Any] = {}
    shard_counts: dict[str, int] = {}

    with tempfile.TemporaryDirectory(dir=output_dir, prefix=".ws-shards-") as tmp_dir:
        spill_dir = Path(tmp_dir)
        spill_handles: dict[str, Any] = {}
        try:
            with workspace_path.open(encoding="utf-8-sig") as handle:
                parser = ObjectStream(handle, sorted_required=False)
                for key in parser.members():
                    if key == "cards" and parser.peek() == "{":
                        for ticker in parser.members():
                            raw_card = parser.value()
                            if not isinstance(raw_card, Mapping):
                                continue
                            local_card = project_surface(raw_card, surface=PUBLICATION_SURFACE, rights=rights)
                            shard_key = wprm.shard_key_for_ticker(ticker)
                            index_cards[ticker] = wprm._thin_card(ticker, local_card, shard_key)
                            shard_counts[shard_key] = shard_counts.get(shard_key, 0) + 1
                            fh = spill_handles.get(shard_key)
                            if fh is None:
                                fh = (spill_dir / f"{shard_key}.jsonl").open("w", encoding="utf-8", newline="\n")
                                spill_handles[shard_key] = fh
                            fh.write(json.dumps([ticker, local_card], ensure_ascii=False, separators=(",", ":")) + "\n")
                    else:
                        header[key] = parser.value()
                if parser.peek():
                    raise PrivateOwnerSurfaceError("WORKSPACE_TRAILING_JSON")
        finally:
            for fh in spill_handles.values():
                fh.close()

        if header.get("as_of_session") != session:
            raise PrivateOwnerSurfaceError(
                f"WORKSPACE_SESSION_MISMATCH:workspace={header.get('as_of_session')}:expected={session}"
            )
        if header.get("contract_version") != "investment_decision_workspace_projection/v1":
            raise PrivateOwnerSurfaceError("WORKSPACE_CONTRACT_VERSION_MISMATCH")
        if not index_cards:
            raise PrivateOwnerSurfaceError("WORKSPACE_EMPTY_CORPUS")
        coverage = header.get("coverage")
        if (
            not isinstance(coverage, Mapping)
            or coverage.get("ticker_denominator") != len(index_cards)
            or coverage.get("zero_silent_ticker_drops") is not True
        ):
            raise PrivateOwnerSurfaceError("WORKSPACE_DENOMINATOR_OR_SILENT_DROP_VIOLATION")
        artifact_identity = header.get("artifact_identity")
        if not isinstance(artifact_identity, str) or not artifact_identity:
            raise PrivateOwnerSurfaceError("WORKSPACE_ARTIFACT_IDENTITY_MISSING")

        detail_dir = output_dir / "data" / "workspace_detail"
        detail_dir.mkdir(parents=True, exist_ok=True)
        existing_shards = {p.name for p in detail_dir.glob("*.json")}
        written_shards: set[str] = set()
        shard_manifest: dict[str, Any] = {}

        for shard_key in sorted(shard_counts):
            tickers_map: dict[str, Any] = {}
            with (spill_dir / f"{shard_key}.jsonl").open(encoding="utf-8") as fh:
                for line in fh:
                    t, card = json.loads(line)
                    tickers_map[t] = card
            sorted_tickers = {t: tickers_map[t] for t in sorted(tickers_map)}
            shard_doc = {
                "schema_version": "1.0.0",
                "contract_version": wprm.SHARD_CONTRACT_VERSION,
                "publication_surface": PUBLICATION_SURFACE,
                "as_of_session": session,
                "source_artifact_identity": artifact_identity,
                "shard_key": shard_key,
                "ticker_count": len(sorted_tickers),
                "tickers": sorted_tickers,
            }
            content = json.dumps(shard_doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            filename = f"{shard_key}.json"
            written_shards.add(filename)
            _write_if_changed(detail_dir / filename, content)
            shard_manifest[shard_key] = {
                "path": f"data/workspace_detail/{filename}",
                "ticker_count": len(sorted_tickers),
                "sha256": _sha256_bytes(content.encode("utf-8")),
            }

        for stale in existing_shards - written_shards:
            (detail_dir / stale).unlink()

    sorted_index_cards = {t: index_cards[t] for t in sorted(index_cards)}
    index_doc: dict[str, Any] = {
        "schema_version": "1.0.0",
        "contract_version": wprm.INDEX_CONTRACT_VERSION,
        "publication_surface": PUBLICATION_SURFACE,
        "as_of_session": session,
        "source_artifact_identity": artifact_identity,
        "source_contract_version": header.get("contract_version"),
        "milestone": header.get("milestone"),
        "coverage": header.get("coverage") or {},
        "official_scope_coverage": header.get("official_scope_coverage"),
        "blocked_outputs": header.get("blocked_outputs") or {},
        "decision_authority": header.get("decision_authority"),
        "authority_effect": header.get("authority_effect"),
        "source_artifacts": header.get("source_artifacts") or {},
        "display_metric_catalog": header.get("display_metric_catalog") or {},
        "shard_manifest": shard_manifest,
        "cards": sorted_index_cards,
    }
    index_content = json.dumps(index_doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    _write_if_changed(output_dir / "data" / "workspace_index.json", index_content)
    return {
        "as_of_session": session,
        "artifact_identity": artifact_identity,
        "ticker_count": len(sorted_index_cards),
        "shard_count": len(shard_manifest),
    }


def _typed_csv_rows(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for row in rows:
        out: dict[str, Any] = {}
        for key, value in row.items():
            text = "" if value is None else str(value).strip()
            if text == "":
                out[key] = None
            elif text.lower() in {"true", "false"}:
                out[key] = text.lower() == "true"
            else:
                try:
                    out[key] = float(text) if any(ch in text for ch in ".eE") else int(text)
                except ValueError:
                    out[key] = text
        converted.append(out)
    return converted


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _resolve_operation_dir(
    retained_root: Path | None,
    repo_root: Path | None,
    session: str,
    *,
    operation_dir: Path | None = None,
    expected_operation_identity: str | None = None,
) -> Path | None:
    if operation_dir is not None and operation_dir.is_dir():
        return operation_dir
    roots: list[Path] = []
    for candidate in (retained_root, repo_root):
        if candidate is not None and candidate not in roots:
            roots.append(candidate)
    if repo_root is not None:
        try:
            from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
            for base in governed_evidence_roots(repo_root):
                if base not in roots:
                    roots.append(base)
        except Exception:
            pass
    matches: list[Path] = []
    seen: set[Path] = set()
    for base in roots:
        parent = base / "operations-review" / "daily-research-session-operations-v1" / session
        if not parent.is_dir():
            continue
        for manifest_path in sorted(parent.glob("*/run_manifest.json")):
            resolved = manifest_path.parent.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            manifest = _load_json(manifest_path)
            if not manifest or manifest.get("market_session") != session:
                continue
            if expected_operation_identity and manifest.get("operation_identity") != expected_operation_identity:
                continue
            matches.append(manifest_path.parent)
    return matches[0] if len(matches) == 1 else (matches[-1] if matches else None)


def _extract_bundle_sections(bundle_path: Path, target_tickers: set[str]) -> dict[str, Any]:
    """Stream compact private sections from ai_research_session_bundle.json."""
    wanted_top = {
        "session",
        "operation_identity",
        "product_identity",
        "market",
        "market_close_intelligence",
        "pe_ttm_basis_and_earnings_quality",
        "owner_focus_research_contexts",
    }
    extracted: dict[str, Any] = {"ticker_contexts": {}}
    with bundle_path.open(encoding="utf-8-sig") as handle:
        parser = ObjectStream(handle, sorted_required=False)
        for key in parser.members():
            if key in wanted_top:
                extracted[key] = parser.value()
            elif key == "ticker_research_contexts" and target_tickers:
                # Could be a dict or a list depending on schema vintage.
                ch = parser.peek()
                if ch == "{":
                    for ticker in parser.members():
                        val = parser.value()
                        if ticker in target_tickers and isinstance(val, dict):
                            extracted["ticker_contexts"][ticker] = val
                elif ch == "[":
                    for item in parser.items():
                        if isinstance(item, dict) and item.get("ticker") in target_tickers:
                            extracted["ticker_contexts"][str(item["ticker"])] = item
                else:
                    parser.value()
            else:
                parser.value()
    for item in extracted.get("owner_focus_research_contexts") or []:
        if isinstance(item, dict) and item.get("ticker"):
            extracted["ticker_contexts"].setdefault(str(item["ticker"]), item)
    return extracted


def _resolve_owner_focus(repo_root: Path | None) -> tuple[list[str], list[str]]:
    candidates = []
    if repo_root is not None:
        candidates.append(repo_root / "config" / "owner_research_focus.json")
    candidates.append(Path(__file__).resolve().parents[2] / "config" / "owner_research_focus.json")
    for path in candidates:
        data = _load_json(path)
        if data:
            focus = [str(t).strip().upper() for t in (data.get("owner_focus_tickers") or []) if str(t).strip()]
            watch = [str(t).strip().upper() for t in (data.get("broader_watchlist") or []) if str(t).strip()]
            return focus, watch
    return [], []


def _owner_statement_holdings(folder: Path, session: str) -> dict[str, Any] | None:
    """The Owner's newest dated statement known on this session, or None when there is none.

    One private file per statement date, so an older session keeps the statement it had. A damaged file
    raises: showing the older workbook import instead would present stale quantities as current.
    """
    dated = sorted(p for p in folder.glob("????-??-??.json") if p.stem <= session) if folder.is_dir() else []
    if not dated:
        return None
    raw = dated[-1].read_bytes()
    statement = json.loads(raw.decode("utf-8-sig"))
    rows, seen = [], set()
    for row in statement["rows"]:
        ticker, quantity = str(row["ticker"]).strip().upper(), row["quantity"]
        if not ticker or ticker in seen or isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("OWNER_STATEMENT_ROW_INVALID")
        seen.add(ticker)
        rows.append({"ticker": ticker, "position_state": "OWNER_STATED", "quantity": quantity,
                     "average_cost_basis": row.get("cost"), "as_of_date": statement["as_of"]})
    if statement["as_of"] != dated[-1].stem:
        raise ValueError("OWNER_STATEMENT_DATE_INVALID")
    return {
        "status": "READY",
        "is_portfolio_holdings": True,
        "portfolio_snapshot_identity": "owner_statement:" + hashlib.sha256(raw).hexdigest(),
        "confirmed": sorted(rows, key=lambda r: r["ticker"]),
        "unresolved": [],
        "reason": None,
    }


def _resolve_holdings(
    *,
    portfolio_root: Path | None = None,
    session: str | None = None,
    explicit_held_tickers: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Resolve Owner's confirmed & unresolved holdings without fabricating holdings."""
    if explicit_held_tickers is not None:
        cleaned = []
        for t in explicit_held_tickers:
            sym = str(t or "").strip().upper()
            if sym and sym not in cleaned:
                cleaned.append(sym)
        return {
            "status": "EXPLICIT_TICKER_OVERRIDE",
            "is_portfolio_holdings": True,
            "portfolio_snapshot_identity": None,
            "confirmed": [{"ticker": sym, "position_state": "EXPLICIT_OVERRIDE", "quantity": None} for sym in cleaned],
            "unresolved": [],
            "reason": "EXPLICIT_HELD_TICKERS_SUPPLIED",
        }
    try:
        from stocklookup_core.portfolio import private_portfolio_context as ppc
        if session:
            stated = _owner_statement_holdings(
                (portfolio_root or ppc.default_portfolio_root()) / "owner_statements", session)
            if stated is not None:
                return stated
        status = ppc.portfolio_status(portfolio_root=portfolio_root, session=session)
    except Exception as exc:
        return {
            "status": "PRIVATE_PORTFOLIO_NOT_SUPPLIED",
            "is_portfolio_holdings": False,
            "portfolio_snapshot_identity": None,
            "confirmed": [],
            "unresolved": [],
            "reason": f"PORTFOLIO_STATUS_UNAVAILABLE:{type(exc).__name__}",
        }
    if not isinstance(status, Mapping) or status.get("status") != "READY":
        return {
            "status": "PRIVATE_PORTFOLIO_NOT_SUPPLIED",
            "is_portfolio_holdings": False,
            "portfolio_snapshot_identity": None,
            "confirmed": [],
            "unresolved": [],
            "reason": str((status or {}).get("reason") or (status or {}).get("status") or "PRIVATE_PORTFOLIO_NOT_SUPPLIED"),
        }
    snapshot = status.get("snapshot") if isinstance(status.get("snapshot"), Mapping) else {}
    positions = snapshot.get("positions") or []
    confirmed: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    for row in positions:
        if not isinstance(row, Mapping):
            continue
        ticker = str(row.get("ticker") or "").strip().upper()
        if not ticker:
            continue
        state = str(row.get("current_position_status") or "")
        if state == "CURRENT_CONFIRMED":
            confirmed.append({
                "ticker": ticker,
                "position_state": state,
                "quantity": row.get("current_quantity"),
                "average_cost_basis": row.get("current_average_cost_basis") or row.get("weighted_average_cost"),
                "as_of_date": snapshot.get("as_of_date"),
            })
        elif state == "CURRENT_POSITION_UNRESOLVED":
            unresolved.append({
                "ticker": ticker,
                "position_state": state,
                "note": row.get("reconciliation_note") or "CURRENT_POSITION_UNRESOLVED_REVIEW_WORKBOOK",
            })
    return {
        "status": "READY",
        "is_portfolio_holdings": True,
        "portfolio_snapshot_identity": snapshot.get("artifact_identity"),
        "confirmed": sorted(confirmed, key=lambda r: r["ticker"]),
        "unresolved": sorted(unresolved, key=lambda r: r["ticker"]),
        "reason": None,
    }


def _compact_valuation_method(method_id: str, item: Mapping[str, Any]) -> dict[str, Any]:
    # "value" is always present: an explicit None records a rights redaction or absence.
    out = {"method_id": method_id, "value": item.get("value")}
    for key in _VALUATION_SUMMARY_FIELDS:
        if key in item and item[key] is not None:
            out[key] = item[key]
    return out


def _collect_attributions(obj: Any, found: set[str]) -> None:
    if isinstance(obj, Mapping):
        attr = obj.get("attribution")
        if isinstance(attr, str) and attr.strip():
            found.add(attr.strip())
        for val in obj.values():
            _collect_attributions(val, found)
    elif isinstance(obj, list):
        for val in obj:
            _collect_attributions(val, found)


def _build_ticker_delta_record(
    ticker: str,
    *,
    session: str,
    screener_card: Mapping[str, Any] | None,
    brief_watchlist_row: Mapping[str, Any] | None,
    transition_row: Mapping[str, Any] | None,
    bundle_ctx: Mapping[str, Any] | None,
    pe_eq_record: Mapping[str, Any] | None,
    position_info: Mapping[str, Any] | None,
    rights: Mapping[str, Any],
) -> dict[str, Any]:
    sc = screener_card or {}
    bw = brief_watchlist_row or {}
    tr = transition_row or {}
    ctx = bundle_ctx or {}
    iid = ctx.get("integrated_decision_v1") if isinstance(ctx.get("integrated_decision_v1"), Mapping) else {}
    sc_price = sc.get("price") if isinstance(sc.get("price"), Mapping) else {}
    sc_tactical = sc.get("tactical") if isinstance(sc.get("tactical"), Mapping) else {}
    sc_sector = sc.get("sector") if isinstance(sc.get("sector"), Mapping) else {}
    sc_decision = sc.get("decision") if isinstance(sc.get("decision"), Mapping) else {}

    # 1. Price & technical (with posture transition vs prior session)
    posture = iid.get("research_action_posture") or bw.get("research_action_posture") or sc_decision.get("research_action_posture")
    price_and_technical = {
        "price_status": sc_price.get("status") or "UNAVAILABLE",
        "close": sc_price.get("value"),
        "change_pct": sc_price.get("change_pct"),
        "change_pct_unit": sc_price.get("change_pct_unit") or "FRACTION",
        "price_as_of": sc_price.get("as_of"),
        "price_basis": sc_price.get("basis"),
        "tactical_entry_state": sc_tactical.get("entry_state"),
        "tactical_phase": iid.get("tactical_phase") or tr.get("current_tactical_phase"),
        "previous_tactical_phase": tr.get("previous_tactical_phase"),
        "breakout_state": bw.get("breakout_state") or iid.get("breakout_state_v3"),
        "bos_state": bw.get("bos_state"),
        "choch_state": bw.get("choch_state"),
        "research_action_posture": posture,
        "previous_posture": tr.get("previous_posture"),
        "posture_transition": tr.get("transition"),
        "posture_condition_class": iid.get("posture_condition_class") or tr.get("current_posture_condition_class"),
        "evidence_currency": iid.get("evidence_currency") or sc_decision.get("evidence_currency"),
        "trigger": iid.get("trigger") or ctx.get("trigger"),
        "invalidation": iid.get("invalidation") or ctx.get("invalidation"),
        "retest_reference": iid.get("retest_reference") or bw.get("retest_reference"),
    }
    if not (sc_price.get("value") is not None and sc_price.get("as_of") == session):
        scheduled_note = venue_transfer.scheduled_no_trading_note(
            ticker, session, price_as_of=sc_price.get("as_of") if sc_price.get("value") is not None else None)
        if scheduled_note:
            price_and_technical["price_reason"] = venue_transfer.SCHEDULED_VENUE_TRANSFER_NO_TRADING
            price_and_technical["scheduled_no_trading_note"] = scheduled_note

    # 2. Filings & fundamentals
    fc = ctx.get("fundamental_context") if isinstance(ctx.get("fundamental_context"), Mapping) else {}
    local_pe_eq = (
        project_surface(pe_eq_record, surface=PUBLICATION_SURFACE, rights=rights)
        if isinstance(pe_eq_record, Mapping)
        else None
    )
    pe_eq_methods_summary: dict[str, Any] = {}
    if isinstance(local_pe_eq, Mapping) and isinstance(local_pe_eq.get("methods"), Mapping):
        for method_name, method_body in local_pe_eq["methods"].items():
            if not isinstance(method_body, Mapping):
                continue
            ew = method_body.get("earnings_window") if isinstance(method_body.get("earnings_window"), Mapping) else {}
            pe_eq_methods_summary[method_name] = {
                "pe_ttm": method_body.get("pe_ttm") if "pe_ttm" in method_body else method_body.get("value"),
                "earnings_line": method_body.get("earnings_line"),
                "earnings_window_end": ew.get("end"),
                "earnings_window_method": ew.get("method"),
                "share_basis": method_body.get("share_basis"),
                "distribution_surface": method_body.get("distribution_surface") or PUBLICATION_SURFACE,
                "attribution": method_body.get("attribution"),
            }
    filings_and_fundamentals = {
        "fundamental_state": iid.get("fundamental_state") or bw.get("fundamental_state"),
        "authority_tier": fc.get("authority_tier"),
        "earnings_direction": fc.get("earnings_direction"),
        "pe_ttm_basis_methods": pe_eq_methods_summary,
        "pe_ttm_comparisons": list((local_pe_eq or {}).get("comparisons") or []) if isinstance(local_pe_eq, Mapping) else [],
        "assessment_limits": (local_pe_eq or {}).get("assessment_limits") if isinstance(local_pe_eq, Mapping) else None,
    }

    # 3. Corporate events & disclosures
    ci_ctx = ctx.get("corporate_intelligence_context") if isinstance(ctx.get("corporate_intelligence_context"), Mapping) else {}
    ci_iid = iid.get("corporate_intelligence_context") if isinstance(iid.get("corporate_intelligence_context"), Mapping) else {}
    if not ci_iid and isinstance(bw.get("corporate_intelligence_context"), Mapping):
        ci_iid = bw["corporate_intelligence_context"]
    corporate_events = {
        "event_details": list(ctx.get("event_details") or []),
        "status": ci_ctx.get("status") or ci_iid.get("fitness") or "UNAVAILABLE",
        "fitness": ci_iid.get("fitness"),
        "evidence_session": ci_iid.get("evidence_session"),
        "evidence_session_stale": ci_iid.get("evidence_session_stale"),
        "confirmed_count": len(ci_ctx.get("confirmed") or []),
        "planned_or_pending_count": len(ci_ctx.get("planned_or_pending") or []),
        "active_catalyst_count": ci_iid.get("active_catalyst_count"),
        "active_risk_count": ci_iid.get("active_risk_count"),
        "event_identities": list(ci_iid.get("event_identities") or [])[:10],
        "what_changed": list(ci_ctx.get("what_changed") or [])[:10],
        "blocker_reason_codes": list(ci_iid.get("blocker_reason_codes") or [])[:5],
    }

    # 4. Local/private valuation & own-history status (LOCAL rights enforced via project_surface)
    raw_vm = iid.get("valuation_methods") if isinstance(iid.get("valuation_methods"), Mapping) else {}
    local_vm = project_surface(raw_vm, surface=PUBLICATION_SURFACE, rights=rights) if raw_vm else {}
    raw_vs = iid.get("valuation_context_summary") if isinstance(iid.get("valuation_context_summary"), Mapping) else {}
    local_vs = project_surface(raw_vs, surface=PUBLICATION_SURFACE, rights=rights) if raw_vs else {}

    selected_methods: dict[str, Any] = {}
    available_metric_count = 0
    for key in _VALUATION_METRIC_KEYS:
        item = local_vm.get(key) if isinstance(local_vm, Mapping) else None
        if isinstance(item, Mapping):
            compact = _compact_valuation_method(key, item)
            if compact.get("value") is not None:
                available_metric_count += 1
            selected_methods[key] = compact

    valuation_and_own_history = {
        "status": local_vs.get("status") or ("AVAILABLE" if available_metric_count > 0 else "UNAVAILABLE"),
        "available_metric_count": available_metric_count,
        "methods": selected_methods,
        "own_history_state": local_vs.get("own_history_state") or "UNAVAILABLE",
        "own_history_reason_codes": list(local_vs.get("own_history_reason_codes") or []),
        "peer_relative_state": local_vs.get("peer_relative_state") or "UNAVAILABLE",
        "unavailable_reason_codes": list(local_vs.get("unavailable_reason_codes") or [])[:8],
        "limitations": list(local_vs.get("limitations") or [])[:5],
    }

    return {
        "ticker": ticker,
        "session": session,
        "exchange": sc.get("display_exchange") or sc.get("listing_exchange"),
        "sector": sc_sector.get("label") if sc_sector.get("status") == "AVAILABLE" else None,
        "entity_type": (sc.get("entity_type") or {}).get("value") if isinstance(sc.get("entity_type"), Mapping) else None,
        "position_context": dict(position_info) if isinstance(position_info, Mapping) else None,
        "why_now": iid.get("why_now") or bw.get("why_now"),
        "counter_thesis": list(iid.get("counter_thesis") or [])[:3],
        "liquidity_research": (((iid.get("current_research_decision_input") or {}).get("dimensions") or {}).get("LIQUIDITY") or {}).get("display_research"),
        "price_and_technical": price_and_technical,
        "filings_and_fundamentals": filings_and_fundamentals,
        "corporate_events": corporate_events,
        "valuation_and_own_history": valuation_and_own_history,
    }


def _rotation_previous_session(registry: Mapping[str, Any], session: str) -> str | None:
    from stocklookup_core.decision.daily_research_session_operations import frozen_input_identities

    return max((s for s in registry.get("completed_sessions", {})
                if s < session and frozen_input_identities(registry, s)), default=None)


def build_sector_rotation(current, prior, *, session: str, registry: Mapping[str, Any]) -> dict[str, Any]:
    """Compare session-specific observed cohorts using the same frozen universe and method."""
    from stocklookup_core.decision.current_market_sector_leadership_context import content_identity, replay
    from stocklookup_core.decision.daily_research_session_operations import frozen_input_identities
    from stocklookup_core.evidence.session_comparison_semantics import build_comparison_metadata

    previous = _rotation_previous_session(registry, session)
    result = {"authority": "NON_VOTING", "session": session, "previous_session": previous,
              "status": "UNAVAILABLE", "reason": None, "rows": [],
              "comparison": build_comparison_metadata(registry=registry, current_session=session,
                                                      comparison_session=previous)}
    for artifact, expected, name in ((current, session, "CURRENT"), (prior, previous, "PRIOR")):
        if not artifact or not expected:
            result["reason"] = f"{name}_ARTIFACT_MISSING" if expected else "NO_COMPARABLE_PRIOR_SESSION"
            return result
        if artifact.get("session") != expected:
            result["reason"] = f"{name}_SESSION_NOT_GOVERNED"
            return result
        try:
            replay(artifact)
            frozen = frozen_input_identities(registry, expected) or {}
            lineage = artifact["input_lineage"]
            if artifact.get("artifact_identity") != content_identity(artifact)["artifact_identity"] or any(
                not frozen.get(key) or frozen[key] != lineage.get(field)
                for key, field in (("descriptive", "current_descriptive_artifact_identity"),
                                   ("screening", "current_screening_artifact_identity"),
                                   ("official_universe", "current_official_universe_artifact_identity"))
            ) or lineage.get("technical_session") != expected:
                raise ValueError("lineage mismatch")
        except (ValueError, TypeError, KeyError):
            result["reason"] = f"{name}_IDENTITY_OR_LINEAGE_INVALID"
            return result
        result[name.lower() + "_artifact_identity"] = artifact["artifact_identity"]

    old_groups = prior["groups"]["records"]
    same_basis = (current["schema_version"] == prior["schema_version"]
                  and current["state_rules"] == prior["state_rules"]
                  and current["input_lineage"]["current_official_universe_artifact_identity"]
                  == prior["input_lineage"]["current_official_universe_artifact_identity"])
    for key, group in current["groups"]["records"].items():
        old = old_groups.get(key)
        row = {"group_key": key, "label": group["group_identity"], "current_state": group["leadership_state"],
               "prior_state": old.get("leadership_state") if old else None,
               "coverage": [group["exact_session_observed_count"], group["universe_member_count"]],
               "prior_coverage": [old["exact_session_observed_count"], old["universe_member_count"]] if old else None,
               "momentum_delta_pp": None, "advance_ratio_delta_pp": None, "reason": None}
        if old is None:
            row["reason"] = "CLASSIFICATION_NAMESPACE_CHANGED" if any(
                g.get("group_identity") == group["group_identity"] and
                g.get("classification_namespace") != group.get("classification_namespace")
                for g in old_groups.values()) else "PRIOR_GROUP_MISSING"
        elif any(group.get(field) != old.get(field) for field in (
            "group_key", "classification_namespace", "classification_authority", "group_scope",
            "minimum_member_requirement", "universe_member_count")) or not same_basis:
            row["reason"] = "CLASSIFICATION_OR_COHORT_BASIS_CHANGED"
        elif group["status"] != "AVAILABLE" or old["status"] != "AVAILABLE":
            row["reason"] = "CURRENT_OR_PRIOR_GROUP_UNUSABLE"
        elif not all(
            g["minimum_member_requirement"] <= g["exact_session_observed_count"] <= g["universe_member_count"]
            and g["exact_session_observed_count"] + g["missing_current_session_count"] == g["universe_member_count"]
            and g["advancing"] + g["declining"] + g["unchanged"] == g["exact_session_observed_count"]
            and g["advance_ratio"] == g["advancing"] / g["exact_session_observed_count"]
            for g in (group, old)
        ):
            row["reason"] = "DENOMINATOR_INVALID"
        elif not all(isinstance(g.get(metric), (int, float)) and math.isfinite(g[metric])
                     for g in (group, old) for metric in ("median_momentum_20d", "advance_ratio")):
            row["reason"] = "METRIC_UNAVAILABLE"
        else:
            row["prior_median_momentum_20d"] = old["median_momentum_20d"]
            row["prior_advance_ratio"] = old["advance_ratio"]
            row["momentum_delta_pp"] = (group["median_momentum_20d"] - old["median_momentum_20d"]) * 100
            row["advance_ratio_delta_pp"] = (group["advance_ratio"] - old["advance_ratio"]) * 100
        row["status"] = "REFUSED" if row["reason"] else "COMPARABLE"
        result["rows"].append(row)
    result["rows"].sort(key=lambda r: (r["momentum_delta_pp"] is None, -(r["momentum_delta_pp"] or 0), r["group_key"]))
    result["status"] = "AVAILABLE" if any(r["status"] == "COMPARABLE" for r in result["rows"]) else "UNAVAILABLE"
    if result["status"] == "UNAVAILABLE":
        result["reason"] = "NO_COMPARABLE_GROUPS"
    return result


def _load_sector_rotation(root: Path | None, repo_root: Path | None, session: str) -> dict[str, Any]:
    from stocklookup_core.evidence.session_registry import load_registry

    try:
        if root is None or repo_root is None:
            raise ValueError("missing roots")
        registry = load_registry(repo_root)
        previous = _rotation_previous_session(registry, session)

        def load(stamp):
            if stamp is None:
                return None
            return _load_json(root / "operations-review" / f"current-market-sector-leadership-context-v1-{stamp.replace('-', '')}"
                              / "current_market_sector_leadership_context_artifact.json")

        return build_sector_rotation(load(session), load(previous), session=session, registry=registry)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"authority": "NON_VOTING", "status": "UNAVAILABLE", "reason": "NO_COMPARABLE_PRIOR_SESSION", "rows": []}


def build_event_calendar(artifact, *, session: str, held=(), watch=()) -> dict[str, Any]:
    """Local research calendar, using only retained date and term observations."""
    from stocklookup_core.evidence.current_official_event_context import CONTRACT_VERSION, _identity

    result = {"authority": "NON_VOTING", "status": "UNAVAILABLE", "session": session,
              "reason": "EXACT_OFFICIAL_EVENT_CONTEXT_UNAVAILABLE", "rows": [],
              "coverage_note": "HNX/UPCOM: chỉ mục thực hiện quyền HNX; HOSE: phạm vi hạn chế, chỉ HPG. Thiếu dữ liệu HOSE không có nghĩa là không có sự kiện."}
    try:
        if (not artifact or artifact.get("contract_version") != CONTRACT_VERSION
                or artifact.get("research_session") != session
                or any(artifact.get(k) != v for k, v in _identity(artifact).items())):
            return result
        end = (date.fromisoformat(session) + timedelta(days=30)).isoformat()
        rows = []
        for event in artifact["all_current_universe_event_records"]:
            dates = {key: event[key] for key in ("ex_date", "record_date", "execution_date")
                     if event.get(key) and session <= date.fromisoformat(event[key]).isoformat() <= end}
            if not dates:
                continue
            ticker = event["ticker"]
            rows.append({"date": min(dates.values()), "dates": dates, "ticker": ticker,
                         "ex_today": dates.get("ex_date") == session,
                         "badge": "Đang nắm giữ" if ticker in held else "Theo dõi" if ticker in watch else None,
                         "event_type": event["event_type"], "event_state": event.get("event_state"),
                         "qualification": event.get("qualification"), "lifecycle_state": event.get("lifecycle_state"),
                         "terms": {key: event[key] for key in ("cash_per_share", "cash_amount_per_share", "ratio")
                                   if event.get(key) is not None},
                         "source": event["source"], "source_url": event.get("source_url"),
                         "source_identity": event["source_identity"], "event_id": event["event_id"]})
        rows.sort(key=lambda row: (not bool(row["badge"]), row["date"], row["ticker"], row["event_id"]))
        result.update(status="AVAILABLE", reason=None, horizon_end=end, rows=rows,
                      source_identity=artifact["artifact_identity"], source_coverage=artifact.get("source_coverage_scopes"))
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return result


def _load_event_calendar(repo_root: Path | None, session: str, *, held=(), watch=()) -> dict[str, Any]:
    from stocklookup_core.decision.daily_session_level2_package import registered_official_event_context

    try:
        artifact = registered_official_event_context(repo_root, session) if repo_root is not None else None
        return build_event_calendar(artifact, session=session, held=held, watch=watch)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return build_event_calendar(None, session=session)


FOREIGN_FLOW_BOUNDARY_NOTE = (
    "Giá trị mua/bán ròng khối ngoại (DNSE), không phải tín hiệu; "
    "không suy ra room, khối lượng hay ý đồ."
)


def _unavailable_foreign_flow_focus(session: str, reason: str) -> dict[str, Any]:
    return {
        "authority": "NON_VOTING",
        "status": "UNAVAILABLE",
        "session": session,
        "reason": reason,
        "boundary": FOREIGN_FLOW_BOUNDARY_NOTE,
        "cohort": [],
        "cohort_count": 0,
        "current_count": 0,
        "non_current_count": 0,
        "rows": [],
    }


def _non_current_foreign_flow_row(
    ticker: str,
    *,
    session: str,
    status: str,
    reason: str,
    failing_checks: Sequence[str] = (),
    latest_session_date: str | None = None,
    freshness: Mapping[str, Any] | None = None,
    source: str | None = None,
    source_contract_version: str | None = None,
) -> dict[str, Any]:
    freshness_map = freshness if isinstance(freshness, Mapping) else {}
    freshness_reason = freshness_map.get("reason")
    notes = [str(freshness_reason)] if freshness_reason else ([reason] if reason else [])
    return {
        "ticker": ticker,
        "status": status,
        "reason": reason,
        "failing_checks": list(failing_checks),
        "latest_session_date": latest_session_date,
        "foreign_buy_value_vnd": None,
        "foreign_sell_value_vnd": None,
        "foreign_net_value_vnd": None,
        "windows": {},
        "freshness": {
            "status": freshness_map.get("status"),
            "reference_session_date": freshness_map.get("reference_session_date") or session,
            "latest_qualified_session_date": freshness_map.get("latest_qualified_session_date"),
            "sessions_behind": None,
            "reason": freshness_reason or reason,
        },
        "missing_days": {
            "sessions_behind": None,
            "has_window_gap": False,
            "incomplete_windows": [],
            "notes": notes,
        },
        "qualified_session_count": None,
        "current_consecutive_net_buy_sessions": None,
        "current_consecutive_net_sell_sessions": None,
        "source": source,
        "source_contract_version": source_contract_version,
    }


def build_foreign_flow_focus(
    series_by_ticker: Mapping[str, Mapping[str, Any] | None] | None,
    *,
    session: str,
    cohort: Sequence[str] | None = None,
    errors_by_ticker: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Pure projection of verified DNSE foreign-flow VALUE series for the focus cohort.

    Copies numeric values verbatim from each CURRENT series without recomputing arithmetic.
    Any missing or non-CURRENT ticker receives a row with status and reason and no numbers.
    """
    from stocklookup_core.evidence.dnse_foreign_flow_store import (
        STATUS_MISSING,
        verify_current_series,
    )

    cohort_list: list[str] = []
    seen: set[str] = set()
    for item in (cohort or ()):
        sym = str(item or "").strip().upper()
        if sym and sym not in seen:
            seen.add(sym)
            cohort_list.append(sym)
    if not cohort_list:
        return _unavailable_foreign_flow_focus(session, "NO_COHORT_TICKERS")

    series_map: dict[str, Mapping[str, Any] | None] = {}
    if isinstance(series_by_ticker, Mapping):
        for k, v in series_by_ticker.items():
            sym = str(k or "").strip().upper()
            if sym:
                series_map[sym] = v if isinstance(v, Mapping) else None

    error_map: dict[str, str] = {}
    if isinstance(errors_by_ticker, Mapping):
        for k, v in errors_by_ticker.items():
            sym = str(k or "").strip().upper()
            if sym and v:
                error_map[sym] = str(v)

    rows: list[dict[str, Any]] = []
    current_count = 0
    for ticker in cohort_list:
        if ticker in error_map:
            rows.append(_non_current_foreign_flow_row(
                ticker, session=session, status="UNAVAILABLE", reason=error_map[ticker],
            ))
            continue

        series = series_map.get(ticker)
        if series is None:
            rows.append(_non_current_foreign_flow_row(
                ticker,
                session=session,
                status="MISSING",
                reason="SERIES_MISSING",
                freshness={"status": "not_applicable", "reference_session_date": session, "reason": "SERIES_MISSING"},
            ))
            continue

        freshness_raw = series.get("freshness") if isinstance(series.get("freshness"), Mapping) else {}
        latest = series.get("latest_session") if isinstance(series.get("latest_session"), Mapping) else {}
        source = series.get("source")
        source_contract_version = series.get("source_contract_version")

        try:
            verification = verify_current_series(series, ticker, session)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            rows.append(_non_current_foreign_flow_row(
                ticker,
                session=session,
                status="NOT_CURRENT",
                reason=f"VERIFY_ERROR:{type(exc).__name__}",
                latest_session_date=latest.get("session_date"),
                freshness=freshness_raw,
                source=source,
                source_contract_version=source_contract_version,
            ))
            continue

        verify_status = str(verification.get("status") or "NOT_CURRENT")
        failing_checks = list(verification.get("failing_checks") or [])

        if verify_status != "CURRENT":
            observations = series.get("observations")
            if series.get("status") == STATUS_MISSING and not observations:
                row_status = "MISSING"
                reason = str(freshness_raw.get("reason") or "NO_QUALIFIED_OBSERVATION_RETAINED")
            else:
                row_status = verify_status
                reason = ",".join(failing_checks) if failing_checks else str(
                    freshness_raw.get("reason") or "VERIFICATION_FAILED"
                )
            rows.append(_non_current_foreign_flow_row(
                ticker,
                session=session,
                status=row_status,
                reason=reason,
                failing_checks=failing_checks,
                latest_session_date=latest.get("session_date"),
                freshness=freshness_raw,
                source=source,
                source_contract_version=source_contract_version,
            ))
            continue

        current_count += 1
        windows: dict[str, dict[str, Any]] = {}
        raw_windows = series.get("window_summaries")
        if isinstance(raw_windows, Mapping):
            for win_key, win in raw_windows.items():
                if not isinstance(win, Mapping):
                    continue
                cont_ref = (
                    win.get("continuity_reference")
                    if isinstance(win.get("continuity_reference"), Mapping)
                    else {}
                )
                coverage = win.get("coverage")
                windows[str(win_key)] = {
                    "window_size": win.get("window_size"),
                    "coverage": coverage,
                    "complete": coverage == "complete",
                    "cumulative_net_value_vnd": win.get("cumulative_net_value_vnd"),
                    "buy_value_vnd": win.get("buy_value_vnd"),
                    "sell_value_vnd": win.get("sell_value_vnd"),
                    "reason": win.get("reason"),
                    "proof_state": cont_ref.get("proof_state"),
                    "sessions": list(win.get("sessions") or []),
                }

        incomplete_windows = [k for k, w in windows.items() if not w["complete"]]
        missing_notes: list[str] = []
        if freshness_raw.get("reason"):
            missing_notes.append(str(freshness_raw["reason"]))
        for k in incomplete_windows:
            if windows[k].get("reason"):
                missing_notes.append(f"{k}: {windows[k]['reason']}")

        rows.append({
            "ticker": ticker,
            "status": "CURRENT",
            "reason": None,
            "failing_checks": [],
            "latest_session_date": latest.get("session_date"),
            "foreign_buy_value_vnd": latest.get("foreign_buy_value_vnd"),
            "foreign_sell_value_vnd": latest.get("foreign_sell_value_vnd"),
            "foreign_net_value_vnd": latest.get("foreign_net_value_vnd"),
            "windows": windows,
            "freshness": {
                "status": freshness_raw.get("status"),
                "reference_session_date": freshness_raw.get("reference_session_date"),
                "latest_qualified_session_date": freshness_raw.get("latest_qualified_session_date"),
                "sessions_behind": freshness_raw.get("sessions_behind"),
                "reason": freshness_raw.get("reason"),
            },
            "missing_days": {
                "sessions_behind": freshness_raw.get("sessions_behind"),
                "has_window_gap": any(w.get("proof_state") == "PROVEN_GAP" for w in windows.values()),
                "incomplete_windows": incomplete_windows,
                "notes": missing_notes,
            },
            "qualified_session_count": series.get("qualified_session_count"),
            "current_consecutive_net_buy_sessions": series.get("current_consecutive_net_buy_sessions"),
            "current_consecutive_net_sell_sessions": series.get("current_consecutive_net_sell_sessions"),
            "source": source,
            "source_contract_version": source_contract_version,
        })

    return {
        "authority": "NON_VOTING",
        "status": "AVAILABLE" if current_count > 0 else "UNAVAILABLE",
        "session": session,
        "reason": None if current_count > 0 else "NO_CURRENT_FOREIGN_FLOW_OBSERVATIONS",
        "boundary": FOREIGN_FLOW_BOUNDARY_NOTE,
        "cohort": cohort_list,
        "cohort_count": len(cohort_list),
        "current_count": current_count,
        "non_current_count": len(rows) - current_count,
        "rows": rows,
    }


def _resolve_foreign_flow_cohort(
    runtime_root: Path | None,
    session: str,
    *,
    repo_root: Path | None = None,
    retained_evidence_root: Path | None = None,
) -> list[str]:
    """Resolve foreign-flow cohort from enrichment operation's requested_tickers, else sorted observation files."""
    roots: list[Path] = []
    for candidate in (repo_root, retained_evidence_root):
        if candidate is not None:
            path = Path(candidate)
            if path not in roots:
                roots.append(path)
    if repo_root is not None:
        try:
            from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
            for base in governed_evidence_roots(Path(repo_root)):
                if base not in roots:
                    roots.append(base)
        except Exception:
            pass
    for base in roots:
        op_path = (
            base
            / "operations-review"
            / "current-foreign-flow-enrichment-v1"
            / session
            / "current_foreign_flow_enrichment_operation.json"
        )
        op_data = _load_json(op_path)
        if isinstance(op_data, Mapping) and isinstance(op_data.get("requested_tickers"), list):
            op_session = op_data.get("reference_session")
            if op_session is not None and op_session != session:
                continue
            tickers = list(dict.fromkeys(
                str(t).strip().upper()
                for t in op_data["requested_tickers"]
                if str(t).strip()
            ))
            if tickers:
                return tickers
    if runtime_root is not None:
        from stocklookup_core.evidence import dnse_foreign_flow_store

        obs_dir = dnse_foreign_flow_store.observations_root(runtime_root)
        if obs_dir.is_dir():
            return sorted({
                p.stem.strip().upper()
                for p in obs_dir.glob("*.json")
                if p.is_file() and p.stem.strip()
            })
    return []


def _load_foreign_flow_focus(
    runtime_root: Path | None,
    session: str,
    cohort: Sequence[str] | None = None,
    *,
    repo_root: Path | None = None,
    retained_evidence_root: Path | None = None,
) -> dict[str, Any]:
    """Load and verify DNSE foreign-flow VALUE series per cohort ticker; fail-soft per ticker and overall."""
    try:
        if runtime_root is None or not isinstance(session, str) or not session.strip():
            return _unavailable_foreign_flow_focus(
                str(session or ""), "FOREIGN_FLOW_RUNTIME_OR_SESSION_MISSING",
            )
        from stocklookup_core.evidence import dnse_foreign_flow_store

        runtime_path = Path(runtime_root)
        if cohort is None:
            resolved_cohort = _resolve_foreign_flow_cohort(
                runtime_path,
                session,
                repo_root=repo_root,
                retained_evidence_root=retained_evidence_root,
            )
        else:
            resolved_cohort = list(dict.fromkeys(
                str(t).strip().upper() for t in cohort if str(t).strip()
            ))
        if not resolved_cohort:
            return _unavailable_foreign_flow_focus(session, "NO_COHORT_TICKERS")

        # Same governed calendar receipts Daily uses. Without them the 5/10-session
        # windows stay "unverifiable"; a load failure keeps exactly that fail-closed state.
        calendar_evidence = None
        if retained_evidence_root is not None and repo_root is not None:
            try:
                from stocklookup_core.evidence.prospective_pit_capture_retention import (
                    calendar_evidence_at_cutoff,
                )
                calendar_evidence = calendar_evidence_at_cutoff(
                    retained_evidence_root, cutoff=session + "T23:59:59+07:00",
                    static_path=Path(repo_root) / "config" / "governed_trading_session_calendar_v1.json",
                )
            except Exception:  # noqa: BLE001 - continuity stays unproven, values still show
                calendar_evidence = None

        series_by_ticker: dict[str, Mapping[str, Any]] = {}
        errors_by_ticker: dict[str, str] = {}
        for ticker in resolved_cohort:
            try:
                series = dnse_foreign_flow_store.build_series(
                    runtime_path, ticker, reference_session_date=session,
                    calendar_evidence=calendar_evidence,
                )
                dnse_foreign_flow_store.verify_current_series(series, ticker, session)
                series_by_ticker[ticker] = series
            except Exception as exc:  # noqa: BLE001 - one ticker failure must not block the rest
                errors_by_ticker[ticker] = f"LOAD_ERROR:{type(exc).__name__}"
        return build_foreign_flow_focus(
            series_by_ticker,
            session=session,
            cohort=resolved_cohort,
            errors_by_ticker=errors_by_ticker,
        )
    except Exception as exc:  # noqa: BLE001 - overall loader failure must fail-soft
        return _unavailable_foreign_flow_focus(
            str(session or ""), f"FOREIGN_FLOW_LOAD_ERROR:{type(exc).__name__}",
        )


LIQUIDITY_RESEARCH_CONTRACT_VERSION = "market_wide_current_liquidity_research/v1"
BOARD_COMPOSITION_ELIGIBLE_DISPOSITION = "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE"
BOARD_COMPOSITION_CATEGORIES = (
    "MATCHED_ROUND_LOT",
    "MATCHED_ODD_LOT",
    "PUT_THROUGH_ROUND_LOT",
    "PUT_THROUGH_ODD_LOT",
)
BOARD_COMPOSITION_BOUNDARY_NOTE = (
    "Chỉ mô tả từ bộ đếm thô của nguồn DNSE trong riêng phiên này; "
    "không phải tỷ trọng cổ phiếu khớp lệnh hay giá trị giao dịch, "
    "không phải quy mô kinh tế, không phải năng lực khớp lệnh, định cỡ vị thế hay ADTV/ADV."
)


def _unavailable_board_composition(
    session: str,
    reason: str,
    *,
    status: str = "UNAVAILABLE",
    artifact_session: str | None = None,
    cohort: Sequence[str] = (),
) -> dict[str, Any]:
    return {
        "authority": "NON_VOTING",
        "status": status,
        "session": session,
        "artifact_session": artifact_session,
        "reason": reason,
        "boundary": BOARD_COMPOSITION_BOUNDARY_NOTE,
        "source_contract_version": LIQUIDITY_RESEARCH_CONTRACT_VERSION,
        "source_identity": None,
        "coverage": None,
        "cohort": list(cohort),
        "cohort_count": len(cohort),
        "eligible_count": 0,
        "ineligible_count": 0,
        "rows": [],
    }


def _latest_board_raw_time(board_snapshot: Any) -> str | None:
    if not isinstance(board_snapshot, Mapping):
        return None
    boards = board_snapshot.get("boards")
    if not isinstance(boards, Mapping):
        return None
    active_times: list[str] = []
    any_times: list[str] = []
    for board in boards.values():
        if not isinstance(board, Mapping):
            continue
        raw_time = board.get("raw_time")
        if not isinstance(raw_time, str) or not raw_time.strip():
            continue
        cleaned = raw_time.strip()
        any_times.append(cleaned)
        if board.get("activity_state") == "OBSERVED_ACTIVE_THIS_SESSION":
            active_times.append(cleaned)
    if active_times:
        return max(active_times)
    return max(any_times) if any_times else None


def _ineligible_board_composition_row(
    ticker: str,
    *,
    badge: str | None,
    disposition: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "badge": badge,
        "eligible": False,
        "disposition": disposition,
        "reason": reason,
        "categories": {},
        "latest_board_raw_time": None,
        "boards_not_counted_count": None,
    }


def build_board_composition(
    artifact: Mapping[str, Any] | None,
    *,
    session: str,
    held: Sequence[str] | set[str] = (),
    watch: Sequence[str] | set[str] = (),
) -> dict[str, Any]:
    """Pure projection of current-session DNSE board composition for held and watched tickers.

    Copies provider raw ratios, totals and coverage counts verbatim without recomputation.
    Any absent or non-CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE ticker receives a reason and no numbers.
    """
    held_clean = sorted({str(t).strip().upper() for t in (held or ()) if str(t or "").strip()})
    held_set = set(held_clean)
    watch_clean = sorted({str(t).strip().upper() for t in (watch or ()) if str(t or "").strip()} - held_set)
    cohort = held_clean + watch_clean

    if not isinstance(artifact, Mapping):
        return _unavailable_board_composition(
            session, "LIQUIDITY_RESEARCH_ARTIFACT_UNAVAILABLE", cohort=cohort,
        )
    if artifact.get("contract_version") != LIQUIDITY_RESEARCH_CONTRACT_VERSION:
        return _unavailable_board_composition(
            session, "LIQUIDITY_RESEARCH_CONTRACT_MISMATCH", cohort=cohort,
        )
    artifact_session = artifact.get("resolved_completed_session") or artifact.get("session")
    if not isinstance(artifact_session, str) or not artifact_session.strip():
        return _unavailable_board_composition(
            session, "LIQUIDITY_RESEARCH_SESSION_MISSING", cohort=cohort,
        )
    if artifact_session != session:
        return _unavailable_board_composition(
            session,
            f"SESSION_MISMATCH:expected={session}:observed={artifact_session}",
            status="STALE",
            artifact_session=artifact_session,
            cohort=cohort,
        )
    if not cohort:
        return _unavailable_board_composition(
            session, "NO_COHORT_TICKERS", artifact_session=artifact_session,
        )

    raw_coverage = artifact.get("coverage") if isinstance(artifact.get("coverage"), Mapping) else {}
    raw_disp_counts = (
        raw_coverage.get("disposition_counts")
        if isinstance(raw_coverage.get("disposition_counts"), Mapping)
        else {}
    )
    coverage = {
        "eligible_current_session_count": raw_coverage.get("eligible_current_session_count"),
        "reconciled_count": raw_coverage.get("reconciled_count"),
        "disposition_counts": {str(k): raw_disp_counts[k] for k in sorted(raw_disp_counts)},
        "unattempted_without_disposition": raw_coverage.get("unattempted_without_disposition"),
    }

    records = artifact.get("records") if isinstance(artifact.get("records"), Mapping) else {}
    rows: list[dict[str, Any]] = []
    eligible_count = 0
    for ticker in cohort:
        badge = "Đang nắm giữ" if ticker in held_set else "Theo dõi"
        rec = records.get(ticker)
        if not isinstance(rec, Mapping):
            rows.append(_ineligible_board_composition_row(
                ticker,
                badge=badge,
                disposition="ABSENT",
                reason="TICKER_ABSENT_FROM_ARTIFACT",
            ))
            continue

        disposition = str(rec.get("disposition") or "UNKNOWN")
        if disposition != BOARD_COMPOSITION_ELIGIBLE_DISPOSITION:
            rows.append(_ineligible_board_composition_row(
                ticker,
                badge=badge,
                disposition=disposition,
                reason=str(rec.get("reason") or f"INELIGIBLE_DISPOSITION:{disposition}"),
            ))
            continue

        rec_session = rec.get("session")
        if rec_session is not None and rec_session != session:
            rows.append(_ineligible_board_composition_row(
                ticker,
                badge=badge,
                disposition=disposition,
                reason=f"RECORD_SESSION_MISMATCH:observed={rec_session}",
            ))
            continue

        bc = rec.get("board_composition")
        if not isinstance(bc, Mapping):
            rows.append(_ineligible_board_composition_row(
                ticker,
                badge=badge,
                disposition=disposition,
                reason="BOARD_COMPOSITION_MISSING",
            ))
            continue

        categories: dict[str, dict[str, Any]] = {}
        total_not_counted = 0
        for cat_key in BOARD_COMPOSITION_CATEGORIES:
            cat_raw = bc.get(cat_key) if isinstance(bc.get(cat_key), Mapping) else {}
            not_counted = cat_raw.get("boards_not_counted")
            cat_not_counted = len(not_counted) if isinstance(not_counted, list) else 0
            total_not_counted += cat_not_counted
            categories[cat_key] = {
                "provider_raw_composition_ratio": cat_raw.get("provider_raw_composition_ratio"),
                "active_volume_raw_total": cat_raw.get("active_volume_raw_total"),
                "boards_not_counted_count": cat_not_counted,
                "ratio_basis": cat_raw.get("ratio_basis"),
            }

        eligible_count += 1
        rows.append({
            "ticker": ticker,
            "badge": badge,
            "eligible": True,
            "disposition": disposition,
            "reason": None,
            "categories": categories,
            "latest_board_raw_time": _latest_board_raw_time(rec.get("board_snapshot")),
            "boards_not_counted_count": total_not_counted,
        })

    return {
        "authority": "NON_VOTING",
        "status": "AVAILABLE",
        "session": session,
        "artifact_session": artifact_session,
        "reason": None,
        "boundary": BOARD_COMPOSITION_BOUNDARY_NOTE,
        "source_contract_version": LIQUIDITY_RESEARCH_CONTRACT_VERSION,
        "source_identity": artifact.get("artifact_identity"),
        "coverage": coverage,
        "cohort": cohort,
        "cohort_count": len(cohort),
        "eligible_count": eligible_count,
        "ineligible_count": len(rows) - eligible_count,
        "rows": rows,
    }


def _resolve_liquidity_research_path(
    repo_root: Path | None,
    session: str,
    *,
    retained_evidence_root: Path | None = None,
) -> Path | None:
    from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths

    roots: list[Path] = []
    for candidate in (retained_evidence_root, repo_root):
        if candidate is not None:
            path = Path(candidate)
            if path not in roots:
                roots.append(path)
    if repo_root is not None:
        try:
            from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
            for base in governed_evidence_roots(Path(repo_root)):
                if base not in roots:
                    roots.append(base)
        except Exception:
            pass
    for base in roots:
        candidate_path = fixed_session_artifact_paths(base, session)["liquidity_research"]
        if candidate_path.is_file():
            return candidate_path
    return None


def _load_board_composition(
    repo_root: Path | None,
    session: str,
    *,
    retained_evidence_root: Path | None = None,
    held: Sequence[str] | set[str] = (),
    watch: Sequence[str] | set[str] = (),
) -> dict[str, Any]:
    """Load market_wide_current_liquidity_research/v1 via session_paths; fail-soft on any error."""
    try:
        if not isinstance(session, str) or not session.strip():
            return _unavailable_board_composition(
                str(session or ""), "LIQUIDITY_RESEARCH_SESSION_MISSING",
            )
        path = _resolve_liquidity_research_path(
            repo_root, session, retained_evidence_root=retained_evidence_root,
        )
        if path is None:
            return build_board_composition(None, session=session, held=held, watch=watch)
        artifact = _load_json(path)
        if artifact is None:
            return _unavailable_board_composition(
                session, "LIQUIDITY_RESEARCH_ARTIFACT_UNREADABLE",
            )
        return build_board_composition(artifact, session=session, held=held, watch=watch)
    except Exception as exc:  # noqa: BLE001 -- display-only panel must fail-soft
        return _unavailable_board_composition(
            str(session or ""), f"BOARD_COMPOSITION_LOAD_ERROR:{type(exc).__name__}",
        )


_TRACK_RECORD_BOUNDARY = (
    "Bằng chứng mô tả ban đầu, NON_VOTING; chưa phải chiến lược đã hiệu chuẩn, "
    "không khẳng định hiệu suất hay quan hệ nhân quả. Mẫu nhỏ: N < 30 (ngưỡng hiển thị). "
    "Không so sánh giữa các phiên bản chính sách. Tỷ lệ dương là tỷ lệ lợi suất đóng cửa > 0."
)


def build_decision_track_record(sections, *, session: str, artifact_session: str | None = None) -> dict[str, Any]:
    """Project only retained descriptive summaries; no row-derived statistics."""
    result = {"session": session, "status": "UNAVAILABLE", "authority": "NON_VOTING",
              "boundary": _TRACK_RECORD_BOUNDARY, "reason": "SUMMARY_MISSING"}
    if sections is None:
        return result
    if artifact_session != session:
        return dict(result, reason="SESSION_MISMATCH")
    try:
        summary = sections["posture_outcome_summary"]
        corpus = sections["prospective_corpus"]
        coverage = sections["forward_outcome_coverage"]["horizons"]
        if (sections["contract_version"] != "prospective_decision_outcome_feedback/v3"
                or summary["authority_boundary"] != "DESCRIPTIVE_SAMPLE_STATISTICS_NOT_CALIBRATION_OR_CAUSAL_RANKING"
                or summary["cross_policy_epoch_comparison"] != "NOT_COMPARABLE_POLICY_CHANGE"
                or not summary["groups"] or not corpus["unique_sessions"]):
            return dict(result, reason="SUMMARY_CONTRACT_UNAVAILABLE")
        rows = []
        for group in summary["groups"]:
            n = group["mature_T5_sample_size"]
            total = group["sample_size"]
            if type(n) is not int or type(total) is not int or not 0 <= n <= total:
                raise ValueError("invalid sample count")
            rows.append({key: group.get(key) for key in (
                "value", "fundamental_decision_policy_version", "sample_size", "mature_T5_sample_size",
                "median_forward_return_T5", "observed_positive_rate_T5", "median_CLOSE_MFE_T5",
                "median_CLOSE_MAE_T5",
            )} | {"small_sample": n < 30})
        horizons = []
        for horizon in (1, 3, 5, 10, 20):
            counts = coverage[f"forward_close_return_{horizon}"]
            if not counts or any(type(count) is not int or count < 0 for count in counts.values()):
                raise ValueError("invalid horizon counts")
            mature = counts.get("MATURE", 0)
            pending = counts.get("PENDING_NOT_ENOUGH_FUTURE_SESSIONS", 0)
            horizons.append({"horizon": f"T+{horizon}", "mature": mature, "pending": pending,
                             "other": sum(counts.values()) - mature - pending, "status_counts": counts})
        return dict(result, status="AVAILABLE", reason=None, rows=rows, horizons=horizons,
                    artifact_session=artifact_session,
                    window_start=min(corpus["unique_sessions"]), window_end=max(corpus["unique_sessions"]),
                    summary_authority=summary["authority_boundary"],
                    cross_policy_epoch_comparison=summary["cross_policy_epoch_comparison"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return dict(result, reason="SUMMARY_MISSING_OR_INVALID")


def _load_decision_track_record(repo_root: Path | None, session: str, *,
                                retained_evidence_root: Path | None = None) -> dict[str, Any]:
    unavailable = build_decision_track_record(None, session=session)
    try:
        from stocklookup_core.evidence.evidence_roots import governed_evidence_roots
        from stocklookup_core.evidence.feedback_publication import PublishedFeedback, RECIPE, open_feedback
        from stocklookup_core.decision.post_handoff_presentation_attestation import deferred_feedback_path

        roots = [root for root in (retained_evidence_root, repo_root) if root is not None]
        if repo_root is not None:
            roots.extend(governed_evidence_roots(Path(repo_root)))
        paths = []
        for root in roots:
            path = (Path(root) / "operations-review" / "prospective-decision-outcome-feedback-post-handoff-v1"
                    / session / "prospective_decision_feedback_artifact.json")
            if path.is_file():
                paths.append(path)
                break
        if not paths:
            paths = [path for root in roots if (path := deferred_feedback_path(Path(root) / "operations-review", session))]
            paths.sort(key=lambda path: path.parent.name, reverse=True)
        for path in paths:
            reader = open_feedback(path)
            if not isinstance(reader, PublishedFeedback):
                return dict(unavailable, reason="BOUNDED_PUBLICATION_REQUIRED")
            # The manifest/completion and section digest are verified by the existing reader.
            # metadata() also materializes required ticker cases; read the aggregate object directly.
            reference = reader.manifest["sections"]
            if reference["size"] > 16 * 1024 * 1024:
                return dict(unavailable, reason="SUMMARY_SIZE_LIMIT")
            stored = reader.store.get(reference)
            if stored["recipe"] != RECIPE:
                return dict(unavailable, reason="SUMMARY_RECIPE_INVALID")
            published = reader.manifest["session"]
            if published != path.parent.name:
                return dict(unavailable, reason="SESSION_MISMATCH")
            record = build_decision_track_record(stored["values"], session=published, artifact_session=published)
            return dict(record, session=session)
        return unavailable
    except Exception as exc:  # noqa: BLE001 -- display-only panel must fail-soft
        return dict(unavailable, reason=f"TRACK_RECORD_LOAD_ERROR:{type(exc).__name__}")


def _extract_leading_and_lagging_sectors(
    brief_inner: Mapping[str, Any] | None,
    cockpit: Mapping[str, Any] | None,
) -> dict[str, Any]:
    sectors_raw = ((brief_inner or {}).get("sector_summary") or {}).get("sectors") or []
    rows: list[dict[str, Any]] = []
    for item in sectors_raw:
        if not isinstance(item, Mapping):
            continue
        group_key = str(item.get("group_key") or "")
        label = item.get("group_label") or item.get("label") or (group_key.split("|")[-1] if "|" in group_key else group_key)
        trans = item.get("breadth_transition_vs_previous_session") if isinstance(item.get("breadth_transition_vs_previous_session"), Mapping) else {}
        curr = trans.get("current") if isinstance(trans.get("current"), Mapping) else {}
        prev = trans.get("previous") if isinstance(trans.get("previous"), Mapping) else {}
        rows.append({
            **({"group_key": group_key} if group_key else {}),
            "label": label,
            "leadership_state": item.get("leadership_state"),
            "transition": trans.get("transition"),
            "advance_ratio": curr.get("advance_ratio") if curr.get("advance_ratio") is not None else item.get("advance_ratio"),
            "previous_advance_ratio": prev.get("advance_ratio"),
            "advancing": curr.get("advancing"),
            "declining": curr.get("declining"),
            "observed_count": item.get("exact_session_observed_count"),
            "breakout_count": item.get("breakout_count"),
            "breakdown_count": item.get("breakdown_count"),
        })
    mci_sectors = (((cockpit or {}).get("market_close_intelligence") or {}).get("components") or {}).get("sectors") or {}
    groups_by_state = mci_sectors.get("groups_by_leadership_state") if isinstance(mci_sectors, Mapping) else {}
    rows_sorted = sorted(
        rows,
        key=lambda r: (
            -(r["advance_ratio"] if isinstance(r["advance_ratio"], (int, float)) else -1.0),
            -(r["observed_count"] if isinstance(r["observed_count"], int) else 0),
            str(r["label"]),
        ),
    )
    leading = [r for r in rows_sorted if r.get("leadership_state") in {"LEADING", "BROAD_STRENGTH", "IMPROVING"}][:6]
    if not leading:
        leading = [r for r in rows_sorted if isinstance(r.get("advance_ratio"), (int, float)) and r["advance_ratio"] >= 0.5][:5]
    lagging = [r for r in reversed(rows_sorted) if r.get("leadership_state") in {"LAGGING", "WEAK", "WEAKENING"}][:5]
    if not lagging:
        lagging = [r for r in reversed(rows_sorted) if isinstance(r.get("advance_ratio"), (int, float)) and r["advance_ratio"] < 0.35][:5]
    return {
        "sector_count": len(rows) or mci_sectors.get("group_count"),
        "groups_by_leadership_state": groups_by_state if isinstance(groups_by_state, Mapping) else {},
        "leading": leading,
        "lagging": lagging,
        "all_sectors": rows_sorted[:15],
    }


def _enrich_confirmed_holding(
    rec: dict[str, Any],
    trend_row: Mapping[str, Any] | None,
    local_val_row: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Attach D1 fundamental intelligence, local valuation snapshot, and horizon separation."""
    out = dict(rec)
    fundamental_intelligence: dict[str, Any] | None = None
    if isinstance(trend_row, Mapping):
        tm = trend_row.get("metrics") if isinstance(trend_row.get("metrics"), Mapping) else {}
        fundamental_intelligence = {
            "entity_class": trend_row.get("entity_class"),
            "latest_period": trend_row.get("latest_period"),
            "revenue_ttm_yoy": (tm.get("revenue_ttm_yoy") or {}).get("value") if isinstance(tm.get("revenue_ttm_yoy"), Mapping) else None,
            "parent_pat_ttm_yoy": (tm.get("parent_pat_ttm_yoy") or {}).get("value") if isinstance(tm.get("parent_pat_ttm_yoy"), Mapping) else None,
            "ocf_to_parent_pat_ttm": (tm.get("ocf_to_parent_pat_ttm") or {}).get("value") if isinstance(tm.get("ocf_to_parent_pat_ttm"), Mapping) else None,
            "cash_dividends_paid_to_ocf_ttm": (tm.get("cash_dividends_paid_to_ocf_ttm") or {}).get("value") if isinstance(tm.get("cash_dividends_paid_to_ocf_ttm"), Mapping) else None,
            "roe_ttm": (tm.get("roe_ttm") or {}).get("value") if isinstance(tm.get("roe_ttm"), Mapping) else None,
            "warnings": list(trend_row.get("warnings") or []),
            "data_quality_diagnostics": trend_row.get("data_quality_diagnostics"),
            "bank_sector_diagnostics": trend_row.get("bank_sector_diagnostics"),
        }

    valuation_snapshot_local: dict[str, Any] | None = None
    if isinstance(local_val_row, Mapping):
        lm = local_val_row.get("metrics") if isinstance(local_val_row.get("metrics"), Mapping) else {}
        pb_cell = lm.get("pb") if isinstance(lm.get("pb"), Mapping) else {}
        valuation_snapshot_local = {
            "pe_ttm": (lm.get("pe_ttm") or {}).get("value") if isinstance(lm.get("pe_ttm"), Mapping) else None,
            "pb": pb_cell.get("value"),
            "pb_basis": pb_cell.get("pb_basis") or pb_cell.get("equity_basis"),
            "eps_ttm": (lm.get("eps_ttm") or {}).get("value") if isinstance(lm.get("eps_ttm"), Mapping) else None,
            "bvps": (lm.get("bvps") or {}).get("value") if isinstance(lm.get("bvps"), Mapping) else None,
            "roe_ttm": (lm.get("roe_ttm") or {}).get("value") if isinstance(lm.get("roe_ttm"), Mapping) else None,
            "earnings_quality": local_val_row.get("earnings_quality"),
        }

    pt = out.get("price_and_technical") if isinstance(out.get("price_and_technical"), Mapping) else {}
    ff = out.get("filings_and_fundamentals") if isinstance(out.get("filings_and_fundamentals"), Mapping) else {}
    horizon_separation = {
        "separation_rule": "SHORT_TERM_TACTICAL_SIGNAL_IS_NOT_A_CORE_POSITION_SELL_TRIGGER",
        "tactical_view": {
            "posture": pt.get("research_action_posture"),
            "tactical_phase": pt.get("tactical_phase"),
            "posture_transition": pt.get("posture_transition"),
            "trigger": pt.get("trigger"),
            "invalidation": pt.get("invalidation"),
            "retest_reference": pt.get("retest_reference"),
        },
        "long_term_fundamental_view": {
            "fundamental_state": ff.get("fundamental_state"),
            "revenue_ttm_yoy": fundamental_intelligence.get("revenue_ttm_yoy") if fundamental_intelligence else None,
            "parent_pat_ttm_yoy": fundamental_intelligence.get("parent_pat_ttm_yoy") if fundamental_intelligence else None,
            "ocf_to_parent_pat_ttm": fundamental_intelligence.get("ocf_to_parent_pat_ttm") if fundamental_intelligence else None,
            "cash_dividends_paid_to_ocf_ttm": fundamental_intelligence.get("cash_dividends_paid_to_ocf_ttm") if fundamental_intelligence else None,
            "active_warnings": list(fundamental_intelligence.get("warnings") or []) if fundamental_intelligence else [],
            "valuation_basis": {
                "pb_basis": valuation_snapshot_local.get("pb_basis") if valuation_snapshot_local else None,
                "earnings_quality": valuation_snapshot_local.get("earnings_quality") if valuation_snapshot_local else None,
            },
        },
    }
    out["fundamental_intelligence"] = fundamental_intelligence
    out["valuation_snapshot_local"] = valuation_snapshot_local
    out["horizon_separation"] = horizon_separation
    return out


def _build_holdings_alerts(confirmed_records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    for rec in confirmed_records:
        ticker = str(rec.get("ticker") or "")
        pt = rec.get("price_and_technical") if isinstance(rec.get("price_and_technical"), Mapping) else {}
        prev_posture = pt.get("previous_posture")
        cur_posture = pt.get("research_action_posture")
        if prev_posture and cur_posture and prev_posture != cur_posture:
            alerts.append({
                "ticker": ticker,
                "kind": "POSTURE_TRANSITION",
                "severity": "INFO",
                "summary": f"{prev_posture} -> {cur_posture} ({pt.get('posture_transition') or 'CHANGED'})",
            })
        elif pt.get("tactical_phase") in {"BREAKOUT_SETUP", "EXTENDED"}:
            alerts.append({
                "ticker": ticker,
                "kind": f"TACTICAL_{pt.get('tactical_phase')}",
                "severity": "INFO",
                "summary": f"Tactical {pt.get('tactical_phase')} ({cur_posture}); short-term signal only.",
            })
        fi = rec.get("fundamental_intelligence") if isinstance(rec.get("fundamental_intelligence"), Mapping) else {}
        warnings = list(fi.get("warnings") or [])
        if warnings:
            alerts.append({
                "ticker": ticker,
                "kind": "FUNDAMENTAL_WARNINGS",
                "severity": "WARN",
                "summary": ", ".join(warnings),
            })
        dq = fi.get("data_quality_diagnostics") if isinstance(fi.get("data_quality_diagnostics"), Mapping) else {}
        for diag_key in ("eps_q4_copies_fy", "da_zero_vs_accumulated_depreciation"):
            d_obj = dq.get(diag_key)
            if isinstance(d_obj, Mapping) and d_obj.get("status") == "FLAGGED":
                alerts.append({
                    "ticker": ticker,
                    "kind": f"DATA_QUALITY_{diag_key.upper()}",
                    "severity": "WARN",
                    "summary": str(d_obj.get("reason") or diag_key),
                })
        vs = rec.get("valuation_snapshot_local") if isinstance(rec.get("valuation_snapshot_local"), Mapping) else {}
        if isinstance(vs.get("earnings_quality"), Mapping) and any(
                key != "reviewed_one_off_items" for key in vs["earnings_quality"]):
            alerts.append({
                "ticker": ticker,
                "kind": "EARNINGS_QUALITY_OVERLAY",
                "severity": "WARN",
                "summary": "TTM earnings quality flagged observe-only (verify filings before relying on P/E).",
            })
    return alerts


def build_private_owner_brief(
    *,
    session: str,
    home_summary: Mapping[str, Any],
    cockpit: Mapping[str, Any],
    screener: Mapping[str, Any],
    brief_artifact: Mapping[str, Any] | None,
    bundle_sections: Mapping[str, Any] | None,
    holdings_info: Mapping[str, Any],
    owner_focus_tickers: Sequence[str],
    rights: Mapping[str, Any] | None = None,
    generated_at: str | None = None,
    local_valuation: Mapping[str, Any] | None = None,
    vowner_trends: Mapping[str, Any] | None = None,
    sector_rotation: Mapping[str, Any] | None = None,
    event_calendar: Mapping[str, Any] | None = None,
    foreign_flow_focus: Mapping[str, Any] | None = None,
    board_composition: Mapping[str, Any] | None = None,
    decision_track_record: Mapping[str, Any] | None = None,
    filing_warnings: Mapping[str, Any] | None = None,
    statement_findings: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Pure projection building data/private_owner_brief.json (Question 1 + Question 2)."""
    rights = load_rights() if rights is None else rights
    brief_inner = None
    if isinstance(brief_artifact, Mapping):
        candidate = brief_artifact.get("daily_integrated_decision_brief")
        brief_inner = candidate if isinstance(candidate, Mapping) else brief_artifact

    market_overview = cockpit.get("market_overview") if isinstance(cockpit.get("market_overview"), Mapping) else {}
    scenario_ctx = market_overview.get("market_scenario_context") if isinstance(market_overview.get("market_scenario_context"), Mapping) else {}
    mci = cockpit.get("market_close_intelligence") if isinstance(cockpit.get("market_close_intelligence"), Mapping) else {}
    mci_components = mci.get("components") if isinstance(mci.get("components"), Mapping) else {}
    benchmark = mci_components.get("benchmark_index") if isinstance(mci_components.get("benchmark_index"), Mapping) else {}
    foreign_flow = mci_components.get("foreign_flow") if isinstance(mci_components.get("foreign_flow"), Mapping) else {}
    turnover_proxy = mci_components.get("universe_turnover_proxy") if isinstance(mci_components.get("universe_turnover_proxy"), Mapping) else {}
    macro_regime = cockpit.get("macro_market_regime_context") if isinstance(cockpit.get("macro_market_regime_context"), Mapping) else {}
    what_changed = (brief_inner or {}).get("what_changed_today") if isinstance(brief_inner, Mapping) else {}

    price_freshness = dict(screener["price_freshness"]) if isinstance(screener.get("price_freshness"), Mapping) else None
    raw_setup_watch = (
        ((brief_inner or {}).get("opportunity_sets") or {}).get("structure_base_setups")
        or (brief_inner or {}).get("structure_base_setup_watch")
    )
    if isinstance(raw_setup_watch, Mapping):
        structure_base_setup_watch = {
            **dict(raw_setup_watch),
            "authority_note": "RESEARCH_WATCH_ONLY_60_SESSION_INITIAL_EVIDENCE_NOT_CALIBRATED_STRATEGY",
        }
    else:
        structure_base_setup_watch = {
            "status": "UNAVAILABLE",
            "reason": "STRUCTURE_BASE_SETUPS_NOT_PRESENT",
            "rows": [],
            "authority_note": "RESEARCH_WATCH_ONLY_60_SESSION_INITIAL_EVIDENCE_NOT_CALIBRATED_STRATEGY",
        }

    question_1_market_state = {
        "session": session,
        "previous_qualified_session": (brief_inner or {}).get("previous_qualified_session"),
        "price_freshness": price_freshness,
        "regime": {
            "market_state": scenario_ctx.get("market_state"),
            "breadth_state": market_overview.get("breadth_state"),
            "momentum_state": market_overview.get("momentum_state"),
            "volatility_median": scenario_ctx.get("volatility_median"),
            "trend_state": market_overview.get("trend_state"),
            "macro_regime": macro_regime.get("macro_regime"),
            "macro_disposition": macro_regime.get("disposition"),
        },
        "benchmark_index": {
            "index": benchmark.get("index"),
            "close": benchmark.get("close"),
            "previous_close": benchmark.get("previous_close"),
            "change_points": benchmark.get("change_points"),
            "change_percent": benchmark.get("change_percent"),
            "previous_session": benchmark.get("previous_session"),
            "status": (mci.get("component_status") or {}).get("benchmark_index"),
        },
        "breadth": {
            "session_breadth": home_summary.get("session_breadth"),
            "advance_ratio": scenario_ctx.get("advance_ratio"),
            "coverage": market_overview.get("coverage"),
            "delta_vs_previous_session": (what_changed or {}).get("market_breadth_change"),
            "participation_change": (what_changed or {}).get("market_participation_change"),
        },
        "flows_and_liquidity": {
            "foreign_flow_status": (mci.get("component_status") or {}).get("foreign_flow") or foreign_flow.get("status") or "UNAVAILABLE",
            "foreign_flow_reason_codes": list(foreign_flow.get("reason_codes") or []),
            "official_liquidity_status": (mci.get("component_status") or {}).get("liquidity") or "UNAVAILABLE",
            "universe_turnover_proxy": {
                "status": (mci.get("component_status") or {}).get("universe_turnover_proxy") or "UNAVAILABLE",
                "authority": turnover_proxy.get("authority") or "NON_AUTHORITATIVE_RESEARCH_PROXY",
                "is_official_liquidity": False,
                "covered_ticker_count": turnover_proxy.get("covered_ticker_count"),
                "eligible_universe_count": turnover_proxy.get("eligible_universe_count"),
                "coverage_ratio": turnover_proxy.get("coverage_ratio"),
                "baseline_reference_ratio": turnover_proxy.get("baseline_reference_ratio"),
                "method": turnover_proxy.get("method"),
            },
        },
        "sectors": _extract_leading_and_lagging_sectors(brief_inner, cockpit),
        "posture_distribution": home_summary.get("research_action_posture"),
        "evidence_currency": home_summary.get("evidence_currency"),
        "risk_data_gaps": cockpit.get("risk_data_gaps"),
    }
    question_1_market_state["sectors"]["rotation"] = sector_rotation or {
        "authority": "NON_VOTING", "status": "UNAVAILABLE", "reason": "NO_COMPARABLE_PRIOR_SESSION", "rows": [],
    }

    screener_cards = screener.get("cards") if isinstance(screener.get("cards"), Mapping) else {}
    watchlist_by_ticker = {
        str(row.get("ticker")): row
        for row in (((brief_inner or {}).get("watchlist") or {}).get("records") or [])
        if isinstance(row, Mapping) and row.get("ticker")
    }
    transitions_by_ticker = (
        ((brief_inner or {}).get("decision_transitions") or {}).get("watchlist_transitions") or {}
    )
    bundle_ctxs = (bundle_sections or {}).get("ticker_contexts") or {}
    pe_eq_records = (((bundle_sections or {}).get("pe_ttm_basis_and_earnings_quality") or {}).get("records") or {})

    def _project_ticker(ticker: str, position_info: Mapping[str, Any] | None) -> dict[str, Any]:
        return _build_ticker_delta_record(
            ticker,
            session=session,
            screener_card=screener_cards.get(ticker),
            brief_watchlist_row=watchlist_by_ticker.get(ticker),
            transition_row=transitions_by_ticker.get(ticker) if isinstance(transitions_by_ticker, Mapping) else None,
            bundle_ctx=bundle_ctxs.get(ticker),
            pe_eq_record=pe_eq_records.get(ticker),
            position_info=position_info,
            rights=rights,
        )

    trends_by_ticker = (
        {
            str(r.get("ticker")).strip().upper(): r
            for r in (vowner_trends.get("rows") or [])
            if isinstance(r, Mapping) and r.get("ticker")
        }
        if isinstance(vowner_trends, Mapping) and vowner_trends.get("status") == "AVAILABLE"
        else {}
    )
    local_val_by_ticker = (
        {
            str(r.get("ticker")).strip().upper(): r
            for r in (local_valuation.get("rows") or [])
            if isinstance(r, Mapping) and r.get("ticker")
        }
        if isinstance(local_valuation, Mapping) and local_valuation.get("status") == "AVAILABLE"
        else {}
    )

    confirmed_records = [
        _enrich_confirmed_holding(
            _project_ticker(row["ticker"], row),
            trends_by_ticker.get(str(row["ticker"]).strip().upper()),
            local_val_by_ticker.get(str(row["ticker"]).strip().upper()),
        )
        for row in (holdings_info.get("confirmed") or [])
    ]
    focus_list = [str(t).strip().upper() for t in owner_focus_tickers if str(t).strip()]
    focus_records = [_project_ticker(t, None) for t in focus_list]
    holdings_alerts = _build_holdings_alerts(confirmed_records)
    if filing_warnings:
        from stocklookup_core.decision.filing_warnings import holdings_alerts as filing_alerts

        # what the auditor, the exchange or the debt note says is read before technical changes
        holdings_alerts = filing_alerts(
            filing_warnings, [str(r.get("ticker") or "").strip().upper() for r in confirmed_records]) + holdings_alerts

    question_2_holdings = {
        "portfolio_status": holdings_info.get("status"),
        "portfolio_reason": holdings_info.get("reason"),
        "portfolio_snapshot_identity": holdings_info.get("portfolio_snapshot_identity"),
        "confirmed_count": len(confirmed_records),
        "confirmed_holdings": confirmed_records,
        "holdings_alerts": holdings_alerts,
        "unresolved_count": len(holdings_info.get("unresolved") or []),
        "unresolved_holdings": list(holdings_info.get("unresolved") or []),
        "owner_focus_scope": {
            "is_portfolio_holdings": False,
            "role": "OWNER_FOCUS_REVIEW_SCOPE",
            "count": len(focus_records),
            "tickers": focus_list,
            "records": focus_records,
        },
        "financial_evidence_as_of_period": ((brief_inner or {}).get("financial_evidence_context") or {}).get("financial_evidence_as_of_period"),
    }
    if statement_findings:
        held = [str(r.get("ticker") or "").strip().upper()
                for r in confirmed_records + list(holdings_info.get("unresolved") or [])]
        question_2_holdings["statement_findings"] = [
            statement_findings[ticker] for ticker in dict.fromkeys(held) if ticker in statement_findings]

    attributions: set[str] = set()
    _collect_attributions(question_2_holdings, attributions)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "contract_version": CONTRACT_VERSION,
        "publication_surface": PUBLICATION_SURFACE,
        "distribution_boundary": DISTRIBUTION_BOUNDARY,
        "local_only": True,
        "session": session,
        "as_of_session": session,
        "generated_at": generated_at or datetime.now(VN_TZ).isoformat(timespec="seconds"),
        "authority_boundary": {
            "is_actionable": False,
            "no_new_analytics_engine": True,
            "no_universal_score_or_rank": True,
            "no_target_price_or_probability": True,
            "no_position_sizing_or_execution": True,
            "missing_values_never_zero": True,
        },
        "data_rights": {
            "publication_surface": PUBLICATION_SURFACE,
            "distribution_boundary": DISTRIBUTION_BOUNDARY,
            "public_dashboard_untouched": True,
            "raw_or_bulk_export_included": False,
            "attributions_present": sorted(attributions),
        },
        "source_identities": {
            "dashboard_home_summary": home_summary.get("artifact_identity"),
            "screener_master_projection": screener.get("artifact_identity"),
            "current_decision_cockpit": cockpit.get("projection_identity"),
            "daily_integrated_decision_brief": (brief_inner or {}).get("artifact_identity"),
            "operation_identity": (cockpit.get("source") or {}).get("operation_identity")
            or (bundle_sections or {}).get("operation_identity"),
        },
        "price_freshness": price_freshness,
        "structure_base_setup_watch": structure_base_setup_watch,
        "question_1_market_state": question_1_market_state,
        "question_2_holdings": question_2_holdings,
        "event_calendar": event_calendar or build_event_calendar(None, session=session),
        "foreign_flow_focus": foreign_flow_focus or build_foreign_flow_focus(None, session=session, cohort=()),
        "board_composition": board_composition or build_board_composition(None, session=session),
        "decision_track_record": decision_track_record or build_decision_track_record(None, session=session),
    }
    digest = _sha256_bytes(_canonical_json(body).encode("utf-8"))
    body["artifact_sha256"] = digest
    body["artifact_identity"] = f"{CONTRACT_VERSION}:{digest}"
    return body


def _run_optional_dashboard_tool(
    script: Path,
    argv: list[str],
    *,
    env: dict[str, str],
    timeout_seconds: int = 60,
) -> dict[str, Any]:
    if not script.is_file():
        return {"status": "SKIPPED", "reason": "TOOL_NOT_PRESENT"}
    try:
        proc = subprocess.run(
            [sys.executable, str(script), *argv],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout_seconds,
            check=False,
        )
    except Exception as exc:
        return {"status": "FAILED", "reason": f"{type(exc).__name__}:{exc}"}
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        return {"status": "FAILED", "reason": f"EXIT_{proc.returncode}:{tail}"}
    return {"status": "READY"}



def render_reviewed_one_off_block(summaries):
    from html import escape
    from stocklookup_core.decision.reviewed_one_off_earnings import https_url

    def vn(number: float, digits: int) -> str:
        return f"{number:,.{digits}f}".translate(str.maketrans(",.", ".,"))

    def versus_pbt(amount: int, pbt: int) -> str:
        ratio = amount / pbt
        return (f"gấp {vn(ratio, 1)} lần lợi nhuận trước thuế" if ratio > 1
                else f"bằng {vn(ratio * 100, 1)}% lợi nhuận trước thuế")

    if not summaries:
        return ""
    parts = ['<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
             'border:1px solid rgba(255,193,7,.45);border-radius:12px">'
             '<h3 style="font-size:1.05rem;margin:0 0 8px">Lãi, lỗ một lần đã đọc từ BCTC gốc</h3>']
    for group in summaries:
        pbt, gains, losses = (group[k] for k in ("pbt_period_vnd", "gains_total_vnd", "losses_total_vnd"))
        period = group["period_label"]
        lines = [(f"{name} {vn(total / 1e9, 1)} tỷ đồng"
                  + (f", {versus_pbt(total, pbt)}" if pbt > 0 else ""))
                 for name, total in (("lãi một lần", gains), ("chi phí, lỗ một lần", losses)) if total]
        tail = "" if pbt > 0 else " Lợi nhuận trước thuế không dương nên không tính tỷ lệ."
        parts.append(f"<p><strong>{escape(period[:1].upper() + period[1:])}:</strong> "
                     f"{escape('; '.join(lines))}.{tail}</p><ul>")
        for item in group["items"]:
            effect = "tăng" if item["effect"] == "GAIN" else "giảm"
            url = item["source_url"]
            filing = (f' · <a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                      f'BCTC gốc, trang {escape(str(item["page"]))}</a>' if https_url(url) else "")
            published = "/".join(reversed(item["published_date"].split("-")))
            parts.append(f'<li>{escape(item["label_vi"])}: {effect} lợi nhuận {vn(item["amount_vnd"] / 1e9, 1)}'
                         f' tỷ đồng{filing} · công bố {escape(published)}</li>')
        parts.append("</ul>")
    return "".join(parts) + "</section>"


def attach_industry(local_valuation, screener) -> None:
    """Name each company's industry in the private index, from the retained provider label the home page already uses."""
    cards = screener.get("cards") or {}
    for row in local_valuation.get("rows") or ():
        label = ((cards.get(row.get("ticker")) or {}).get("sector") or {}).get("label")
        if isinstance(label, str) and label.strip():
            row["industry"] = label.strip()


# One reading order for the company page and the quick drawer: what blocks a trade, then deadlines, value and facts.
_DOSSIER_ORDER = (
    "pause", "exit", "status", "margin", "audit_review", "auditor", "audit_margin", "overdue",
    "valuation", "policy", "peers", "price", "official_adtv", "rights", "findings", "one_off", "unusual", "fvtpl",
    "debt", "bank_quality", "bonds", "outlook", "plan", "dividends",
    "trades", "news", "mix", "history", "profile",
)


def _dossier_html(cards):
    unknown = cards.keys() - set(_DOSSIER_ORDER)
    if unknown:
        raise ValueError(f"Missing dossier order for {unknown}")
    return "".join(cards.get(name, "") for name in _DOSSIER_ORDER)


def _dossier_details(block, preview):
    from html import escape

    return (
        '<details style="min-width:0;overflow-wrap:anywhere;margin-bottom:16px">'
        '<summary style="cursor:pointer;padding:10px 0;white-space:normal">'
        f'<strong>{escape(preview)}</strong></summary>{block}</details>'
    )


def _mount_reviewed_one_off_block(
    destination,
    local_valuation,
    *,
    repo_root=None,
    session=None,
    retained_evidence_root=None,
):
    from html import escape
    from stocklookup_core.decision.profit_mix_hint import hint_lines
    from stocklookup_core.decision import securities_fvtpl_warning

    page = destination / "investment-workspace.html"
    if not page.is_file():
        return
    from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR

    source = page.read_text(encoding="utf-8")
    marker = '<div id="private-reviewed-one-off"></div>'
    if MOUNT_ANCHOR not in source:
        return
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
    cards = {}

    def add(ticker, name, block, *, preview=None):
        if block:
            cards.setdefault(ticker, {})[name] = _dossier_details(block, preview) if preview else block

    for row in local_valuation.get("rows") or ():
        summaries = (row.get("earnings_quality") or {}).get("reviewed_one_off_items")
        hint = row.get("profit_mix_hint") or {}
        lines = hint_lines(hint)
        block = render_reviewed_one_off_block(summaries)
        add(row["ticker"], "one_off", block)
        if lines:
            unusual = ('<section style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;padding:14px 16px;'
                      'border:1px solid rgba(148,163,184,.45);border-radius:12px">'
                      '<h3 style="font-size:1.05rem;margin:0 0 8px">Quý có lợi nhuận bất thường (máy tự phát hiện)</h3><ul>'
                      + "".join(f"<li>{escape(line)}</li>" for line in lines) + "</ul></section>")
            add(row["ticker"], "unusual", unusual)
    try:
        fvtpl_warnings = securities_fvtpl_warning.collect(
            local_valuation, retained_root=retained_evidence_root, repo_root=root
        )
    except securities_fvtpl_warning.ERRORS:
        fvtpl_warnings = {}
    for ticker, item in fvtpl_warnings.items():
        block = securities_fvtpl_warning.render_block(item)
        if block:
            add(ticker, "fvtpl", block)
    from stocklookup_core.decision import reviewed_bank_asset_quality as bank_quality

    try:
        items = bank_quality.load(root / "config" / bank_quality.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        bank_quality.iso_date(cutoff)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        items = []
    try:
        credit_items = bank_quality.load_credit_cost(root / "config" / bank_quality.CREDIT_CONFIG)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        credit_items = []
    for ticker in sorted({item["ticker"] for item in items}):
        block = bank_quality.render_block(bank_quality.summary(items, ticker, cutoff, credit_items))
        if block:
            add(ticker, "bank_quality", block)
    from stocklookup_core.decision import reviewed_company_debt as company_debt

    try:
        debt_items = company_debt.load(root / "config" / company_debt.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        company_debt.iso_date(cutoff)
        debt_blocks = {ticker: company_debt.render_block(company_debt.summary(debt_items, ticker, cutoff))
                       for ticker in sorted({item["ticker"] for item in debt_items})}
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        debt_blocks = {}
    overdue = {item["ticker"] for item in debt_items if item["overdue_principal_vnd"]} if debt_blocks else set()
    from stocklookup_core.decision import upcoming_rights as rights

    try:
        right_items, closed_days = rights.load(root / "config" / rights.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        right_rows = rights.upcoming(right_items, cutoff, closed_days)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        right_rows = []
    from stocklookup_core.decision import annual_plan

    try:
        plan_data = annual_plan.load(root / "config" / annual_plan.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        plan_rows, plan_year = annual_plan.progress(plan_data, cutoff), plan_data["year"]
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        plan_rows, plan_year = [], None
    from stocklookup_core.decision import year_end_outlook

    try:
        outlook = year_end_outlook.load(root / "config" / year_end_outlook.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        outlook_rows, outlook_year = year_end_outlook.visible(outlook, cutoff), outlook["year"]
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        outlook_rows, outlook_year = [], None
    for ticker in sorted({item["ticker"] for item in outlook_rows}):
        add(ticker, "outlook", year_end_outlook.render_block(outlook_rows, ticker, outlook_year))
    from stocklookup_core.decision import cash_dividends

    try:
        dividend_data = cash_dividends.load(root / "config" / cash_dividends.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        dividends = cash_dividends.summaries(dividend_data, cutoff, local_valuation.get("rows") or ())
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        dividends = {}
    for ticker in sorted(dividends):
        add(ticker, "dividends", cash_dividends.render_block(dividends[ticker]))
    for _, item in plan_rows:
        add(item["ticker"], "plan", annual_plan.render_block(plan_rows, item["ticker"], plan_year))
    from stocklookup_core.decision import bond_watch

    try:
        bond_data = bond_watch.load(root / "config" / bond_watch.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        bond_late, bond_due = bond_watch.select(bond_data, cutoff)
        bond_checked = bond_data["checked_date"]
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        bond_late, bond_due, bond_checked = [], [], None
    for ticker in sorted({item["ticker"] for item in bond_late + bond_due}):
        add(ticker, "bonds", bond_watch.render_block(bond_late, bond_due, ticker))
    for ticker in sorted({row[2]["ticker"] for row in right_rows}):
        add(ticker, "rights", rights.render_block(right_rows, ticker))
    for ticker, block in debt_blocks.items():
        add(ticker, "overdue" if ticker in overdue else "debt", block)
    from stocklookup_core.decision import reviewed_statement_findings as statement_findings

    findings = statement_findings.load_for_session(
        root, session if session is not None else local_valuation.get("session"))
    for ticker, item in findings.items():
        add(ticker, "findings", statement_findings.render_block(item))
    from stocklookup_core.decision import company_events, registered_trades

    trade_rows = registered_trades.load_for_session(
        root, session if session is not None else local_valuation.get("session"))
    for ticker in sorted({item["ticker"] for item in trade_rows}):
        add(ticker, "trades", registered_trades.render_block(trade_rows, ticker))

    event_session = session if session is not None else local_valuation.get("session")
    calendar = company_events.calendar_for_session(
        retained_evidence_root or root, event_session, static_path=root / "config/governed_trading_session_calendar_v1.json")
    event_rows = company_events.load_for_session(root, event_session, calendar=calendar)
    for ticker in sorted({item["ticker"] for item in event_rows}):
        add(ticker, "news", company_events.render_block(event_rows, ticker))
    from stocklookup_core.decision import official_adtv_card

    observed_transfers = set()
    try:
        adtv_cards = official_adtv_card.collect(
            session if session is not None else local_valuation.get("session"),
            retained_root=retained_evidence_root,
            repo_root=root,
            observed_transfers=observed_transfers,
        )
    except official_adtv_card.ERRORS:
        adtv_cards = {}
    for ticker, item in adtv_cards.items():
        block = official_adtv_card.render_block(item)
        if block:
            add(ticker, "official_adtv", block)
    from stocklookup_core.decision import reviewed_annual_history as annual_history

    history_session = session if session is not None else local_valuation.get("session")
    industries = {row.get("ticker"): row.get("industry") for row in local_valuation.get("rows") or ()}
    history = annual_history.load_for_session(root, history_session)
    for ticker, item in history.items():
        block = annual_history.render_block(item, industries.get(ticker))
        if block:
            add(ticker, "history", block, preview=annual_history.preview(item))
    from stocklookup_core.decision import reviewed_revenue_breakdown as revenue_breakdown

    breakdown_session = session if session is not None else local_valuation.get("session")
    net_revenue = revenue_breakdown.nine_month_net(root)
    breakdowns = revenue_breakdown.load_for_session(root, breakdown_session)
    for ticker, item in breakdowns.items():
        block = revenue_breakdown.render_block(item, net_revenue.get((ticker, item["period_end"])))
        if block:
            add(ticker, "mix", block, preview=revenue_breakdown.preview(item))
    from stocklookup_core.decision import hose_first_session, price_position_card, valuation_card

    valuation_session = session if session is not None else local_valuation.get("session")
    trades = {}
    price_cards = price_position_card.load(retained_evidence_root, valuation_session, trades=trades)
    for ticker, item in price_cards.items():
        add(ticker, "price", price_position_card.render_block(item))
    from stocklookup_core.decision import reviewed_company_profile as company_profile  # below every warning

    profile_session = session if session is not None else local_valuation.get("session")
    from stocklookup_core.decision import peer_card

    profiles = company_profile.load_for_session(root, profile_session)
    policies = peer_card.policy_blocks(local_valuation, profile_session, root, profiles, breakdowns)
    for ticker, block in policies.items():
        add(ticker, "policy", block)
    comparisons = {}
    peers = peer_card.build(local_valuation, valuation_session, root, profiles, breakdowns, comparisons)
    for ticker, block in peers.items():
        add(ticker, "peers", block)
    for ticker, item in profiles.items():
        block = company_profile.render_block(item)
        if block:
            add(ticker, "profile", block, preview=company_profile.preview(item))
    from stocklookup_core.decision import reviewed_auditor_conclusion as auditor

    try:
        audit_items = auditor.load(root / "config" / auditor.CONFIG)
        cutoff = session if session is not None else local_valuation.get("session")
        audit_blocks = {ticker: auditor.render_block(auditor.summary(audit_items, ticker, cutoff))
                        for ticker in sorted({item["ticker"] for item in audit_items})}
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        audit_blocks = {}
    for name in auditor.MARGIN_CONFIGS:
        try:
            margin = auditor.load_margin_list(root / "config" / name)
            cutoff = session if session is not None else local_valuation.get("session")
            margin_blocks = {ticker: auditor.render_margin_block(margin, ticker, cutoff)
                             for ticker in margin["reasons"]}
        except (OSError, ValueError, TypeError, OverflowError, RecursionError):
            continue
        for ticker, block in margin_blocks.items():
            if block:
                add(ticker, "audit_margin", block)
    for ticker, block in audit_blocks.items():
        if block:
            add(ticker, "auditor", block)
    from stocklookup_core.decision import audit_file_review

    try:
        reviews = audit_file_review.visible(
            audit_file_review.load(root / "config" / audit_file_review.CONFIG),
            session if session is not None else local_valuation.get("session"))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        reviews = {}
    for ticker, item in reviews.items():
        add(ticker, "audit_review", audit_file_review.render_block(item))
    from stocklookup_core.decision import market_exit, trading_status

    cutoff = session if session is not None else local_valuation.get("session")
    try:
        exited = market_exit.visible(market_exit.load(root / "config" / market_exit.CONFIG), cutoff)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        exited = {}
    try:
        statuses = trading_status.visible(trading_status.load(root / "config" / trading_status.CONFIG), cutoff)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        statuses = {}
    from stocklookup_core.decision import margin_ineligible
    try:
        margin_blocks = margin_ineligible.blocks(margin_ineligible.load(root / "config" / margin_ineligible.CONFIG), cutoff)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        margin_blocks = {}
    for ticker, block in margin_blocks.items():
        if ticker not in exited:
            add(ticker, "margin", block)
    suspended_transfers = set()
    for ticker, item in statuses.items():
        transfer = venue_transfer.transfer_for(ticker)
        if (transfer and transfer.to_exchange == "HOSE" and item["exchange"] == "HNX"
                and cutoff >= transfer.first_to_exchange_session
                and trading_status.ordered_statuses(item)[0]["kind"] == "SUSPENDED"):
            if any(day >= transfer.first_to_exchange_session for day in trades.get(ticker, {})):
                continue
            suspended_transfers.add(ticker)
        if ticker not in exited:
            add(ticker, "status", trading_status.render_block(item, suspended_transfer=ticker in suspended_transfers))
    for ticker, item in exited.items():
        add(ticker, "exit", market_exit.render_block(item))
    try:
        reference = hose_first_session.load(root / "config" / hose_first_session.CONFIG)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        reference = None
    indexed = set()
    for row in local_valuation.get("rows") or ():
        ticker = row["ticker"]
        indexed.add(ticker)
        if ticker in suspended_transfers:
            row = {**row, "hose_first_session": None}
        add(ticker, "valuation", valuation_card.render_block(row, valuation_session))
    for transfer in venue_transfer.active_transfers():
        for ticker in transfer.tickers:
            if ticker in suspended_transfers:
                continue
            if ticker not in observed_transfers and ticker not in adtv_cards and cutoff:
                add(ticker, "official_adtv", official_adtv_card.pending_block(transfer, cutoff))
            if reference and cutoff and "valuation" not in cards.get(ticker, {}):
                note = hose_first_session.first_session_note(reference, ticker, cutoff)
                close = trades.get(ticker, {}).get(cutoff)
                if ticker not in indexed and close is not None and cutoff >= transfer.first_to_exchange_session:
                    from stocklookup_core.evidence.price_representation_contract import to_canonical

                    close = float(to_canonical(close, source="DNSE", capability_id="ohlc_1D",
                                               instrument_class="VN_LISTED_EQUITY", field="close")["canonical_value"])
                else:
                    close = None
                if note or close is not None:
                    add(ticker, "valuation", valuation_card.render_block(
                        {"hose_first_session": note}, cutoff, fallback_close=close))
            suspended = ticker in statuses and trading_status.ordered_statuses(statuses[ticker])[0]["kind"] == "SUSPENDED"
            block = venue_transfer.render_no_trading_block(ticker, cutoff, suspended=suspended)
            if block:
                add(ticker, "pause", block)
    blocks = {ticker: _dossier_html(slots) for ticker, slots in cards.items()}
    directory = destination / "assets/js"
    parts = {}
    for ticker, html in blocks.items():
        payload = "document.currentScript.reviewedHtml = " + json.dumps(html, ensure_ascii=False) + ";\n"
        raw = payload.encode("utf-8")
        parts[ticker] = f"private-reviewed-block-{hashlib.sha256(raw).hexdigest()[:32]}.js"
        part = directory / parts[ticker]
        # The name is the content, so a plain replace is enough; a synced write for each company takes 40 seconds.
        if not part.is_file() or part.read_bytes() != raw:
            directory.mkdir(parents=True, exist_ok=True)
            pending = part.with_suffix(".tmp")
            pending.write_bytes(raw)
            pending.replace(part)

    js = "const reviewedParts = " + json.dumps(parts, ensure_ascii=False) + ";\n" + r"""
(function () {
  const requests = new Map();
  function blockFor(ticker) {
    if (!Object.hasOwn(reviewedParts, ticker)) return;
    if (!requests.has(ticker)) {
      const request = new Promise(resolve => {
        const tag = document.createElement("script");
        const failed = () => {
          requests.delete(ticker);
          tag.remove();
          resolve("Không tải được thông tin công ty. Hãy tải lại trang.");
        };
        tag.onerror = failed;
        tag.onload = () => {
          if (typeof tag.reviewedHtml !== "string") return failed();
          tag.remove();
          resolve(tag.reviewedHtml);
        };
        tag.src = "assets/js/" + reviewedParts[ticker];
        document.head.appendChild(tag);
      });
      requests.set(ticker, request);
    }
    return requests.get(ticker);
  }
  const target = document.getElementById("private-reviewed-one-off");
  const wb = document.getElementById("wb-dossier");
  function render() {
    if (!target) return;
    const ticker = wb?.querySelector("[data-dossier-ticker]")?.dataset.dossierTicker ||
      new URLSearchParams(location.search).get("ticker") || "";
    if (target.dataset.ticker === ticker) return;  // keep the sections the reader opened
    target.dataset.ticker = ticker;
    target.innerHTML = "";
    blockFor(ticker)?.then(html => {
      if (target.dataset.ticker === ticker) target.innerHTML = html;
    });
  }
  render();
  if (wb) new MutationObserver(render).observe(wb, {childList:true, subtree:true,
    attributes:true, attributeFilter:["data-dossier-ticker"]});

  // Quick drawer: the first thing opened for a ticker. Its link names the ticker shown.
  const drawer = document.getElementById("decision-drawer");
  function renderDrawer() {
    const body = document.getElementById("decision-drawer-body");
    const link = document.getElementById("drawer-dossier-link");
    if (!body || !link) return;
    const ticker = new URL(link.href, location.href).searchParams.get("ticker") || "";
    const old = body.querySelector("[data-reviewed-one-off]");
    const overview = body.querySelector(".ws-drawer-overview");
    if (old && old.dataset.reviewedOneOff === ticker) return;
    if (old) old.remove();
    if (!overview) return;
    const request = blockFor(ticker);
    if (!request) return;
    const holder = document.createElement("div");
    holder.dataset.reviewedOneOff = ticker;
    holder.style.marginTop = "16px";
    overview.after(holder);
    request.then(html => {
      if (!holder.isConnected) return;
      holder.innerHTML = html;
      holder.querySelector("[data-registered-trades]")?.remove();
    });
  }
  if (drawer) {
    renderDrawer();
    new MutationObserver(renderDrawer).observe(drawer, {childList:true, subtree:true,
      attributes:true, attributeFilter:["href"]});
  }
})();
"""
    from stocklookup_core.decision import filing_warnings as fw

    js += "\n" + rights.script(right_rows)  # first, so the warnings table is placed above it
    js += "\n" + cash_dividends.script(dividends)
    js += "\n" + annual_plan.script(plan_rows, plan_year)
    js += "\n" + year_end_outlook.script(outlook_rows, outlook_year)
    js += "\n" + bond_watch.script(bond_late, bond_due, bond_checked)
    warnings = fw.collect(root, cutoff)
    js += "\n" + fw.script(warnings)
    from stocklookup_core.decision import clean_value_list

    try:
        clean_rows = clean_value_list.build(root, cutoff, local_valuation.get("rows") or (), warnings)
        js += "\n" + clean_value_list.script(clean_rows, findings, comparisons, history)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        pass  # the list is an extra; every company page still works without it
    js += "\n" + company_events.script(event_rows)  # last, so it is placed above the other lists
    _write_if_changed(directory / "private-reviewed-one-off.js", js)
    active = set(parts.values())
    for stale in directory.glob("private-reviewed-block-*.js"):
        if stale.name not in active:
            stale.unlink()
    if marker not in source:
        source = source.replace(MOUNT_ANCHOR, MOUNT_ANCHOR + marker, 1)
        source = source.replace("</body>", '<script defer src="assets/js/private-reviewed-one-off.js"></script></body>', 1)
        _write_if_changed(page, source)


def _version_html_assets(output_dir: Path, build_id: str) -> int:
    def _replace(match: re.Match[str]) -> str:
        url = match.group("url")
        if url.startswith(("http://", "https://", "//", "data:", "#", "/")):
            return match.group(0)
        bare = url.split("?", 1)[0].split("#", 1)[0]
        if not bare.lower().endswith((".js", ".css")):
            return match.group(0)
        return f"{match.group('prefix')}{bare}?v={build_id}{match.group('quote')}"

    updated_count = 0
    for page in sorted(output_dir.glob("*.html")):
        original = page.read_text(encoding="utf-8")
        updated = ASSET_VERSION_ATTR_RE.sub(_replace, original)
        if updated != original:
            page.write_text(updated, encoding="utf-8", newline="\n")
            updated_count += 1
    return updated_count


def _verify_build_info_session(web_dir: Path, session: str) -> dict[str, Any]:
    """Same exact-session rule as ``tools.run_owner_daily.verify_dashboard_session``.

    Kept local: a core module must not import a tool module (the tool binds the active
    production workspace at import time and would refuse every non-production checkout).
    """
    build_info_path = Path(web_dir) / "data" / "build_info.json"
    try:
        build_info = json.loads(build_info_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "FAILED", "expected_session": session, "observed_session": None,
                "reason": f"DASHBOARD_BUILD_INFO_UNREADABLE:{type(exc).__name__}:{exc}"}
    market_session = build_info.get("market_session")
    workspace_session = (build_info.get("investment_workspace") or {}).get("source_session")
    cockpit_session = (build_info.get("current_decision_cockpit") or {}).get("source_session")
    if market_session != session or workspace_session != session or cockpit_session != session:
        return {
            "status": "FAILED", "expected_session": session, "observed_session": market_session,
            "reason": ("DASHBOARD_SESSION_MISMATCH:"
                       f"build_info.market_session={market_session!r}:"
                       f"build_info.investment_workspace.source_session={workspace_session!r}:"
                       f"build_info.current_decision_cockpit.source_session={cockpit_session!r}"),
        }
    return {"status": "READY", "expected_session": session, "observed_session": market_session,
            "build_id": build_info.get("build_id")}


def verify_private_surface_session(surface_dir: Path, expected_session: str) -> dict[str, Any]:
    """Verify exact-session stamp & LOCAL surface on the materialized private Dashboard."""
    base = _verify_build_info_session(surface_dir, expected_session)
    if base.get("status") != "READY":
        return {**base, "stale": True, "surface": None}
    build_info = _load_json(surface_dir / "data" / "build_info.json") or {}
    surface = build_info.get("publication_surface")
    if surface != PUBLICATION_SURFACE:
        return {
            "status": "FAILED",
            "expected_session": expected_session,
            "observed_session": build_info.get("market_session"),
            "surface": surface,
            "stale": False,
            "reason": f"PRIVATE_SURFACE_NOT_LOCAL:observed={surface!r}",
        }
    brief = _load_json(surface_dir / "data" / "private_owner_brief.json")
    if not brief or brief.get("session") != expected_session or brief.get("publication_surface") != PUBLICATION_SURFACE:
        observed_brief = brief.get("session") if isinstance(brief, dict) else None
        return {
            "status": "FAILED",
            "expected_session": expected_session,
            "observed_session": observed_brief,
            "surface": surface,
            "stale": observed_brief != expected_session,
            "reason": f"PRIVATE_BRIEF_SESSION_MISMATCH:expected={expected_session}:observed={observed_brief!r}",
        }
    return {
        "status": "READY",
        "expected_session": expected_session,
        "observed_session": expected_session,
        "surface": PUBLICATION_SURFACE,
        "stale": False,
        "build_id": build_info.get("build_id"),
        "brief_identity": brief.get("artifact_identity"),
    }


# PRIVATE_DASHBOARD_INDEPENDENCE_20261212: a refresh is built in a sibling staging directory and
# swapped in only after its own exact-session verification. An interrupted or failed refresh
# therefore never leaves a mixed-session directory and never removes the previous valid surface.
STAGING_SUFFIX = ".staging"
PREVIOUS_SUFFIX = ".previous"
_STAGING_HARDLINK_SUBTREES = ("data/workspace_detail",)


def _surface_siblings(destination: Path) -> tuple[Path, Path]:
    return (destination.with_name(destination.name + STAGING_SUFFIX),
            destination.with_name(destination.name + PREVIOUS_SUFFIX))


def recover_interrupted_surface_swap(destination: Path) -> str:
    """Repair the only two-rename window: restore ``.previous`` when the live directory is missing."""
    destination = Path(destination)
    staging, previous = _surface_siblings(destination)
    action = "NONE"
    if previous.is_dir() and not destination.exists():
        os.replace(previous, destination)
        action = "RESTORED_PREVIOUS"
    elif previous.is_dir():
        shutil.rmtree(previous)
        action = "REMOVED_SUPERSEDED_PREVIOUS"
    if staging.exists():
        shutil.rmtree(staging)
        action = action + "+REMOVED_STALE_STAGING" if action != "NONE" else "REMOVED_STALE_STAGING"
    return action


def _clone_surface_for_staging(source: Path, staging: Path) -> dict[str, int]:
    """Copy the live surface into staging. Shard JSON files directly in ``data/workspace_detail``
    are only ever replaced atomically by this module, so they may be hard links (no data
    duplication); every other file -- appended logs, files external Dashboard tools rewrite -- is
    a real copy, so no staging write can reach a byte of the live surface."""
    stats = {"linked": 0, "copied": 0}
    if not source.is_dir():
        return stats
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        target = staging / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if rel.parent.as_posix() in _STAGING_HARDLINK_SUBTREES and rel.suffix == ".json":
            try:
                os.link(path, target)
                stats["linked"] += 1
                continue
            except OSError:
                pass
        shutil.copy2(path, target)
        stats["copied"] += 1
    return stats


def _swap_in_staged_surface(staging: Path, destination: Path) -> None:
    _, previous = _surface_siblings(destination)
    if previous.exists():
        shutil.rmtree(previous)
    if destination.exists():
        os.replace(destination, previous)
    try:
        os.replace(staging, destination)
    except OSError:
        if previous.is_dir() and not destination.exists():
            os.replace(previous, destination)
        raise
    shutil.rmtree(previous, ignore_errors=True)


def materialize_private_owner_surface(
    *,
    session: str,
    runtime_root: Path,
    web_dir: Path,
    output_dir: Path | None = None,
    workspace_profile: Mapping[str, Any] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Materialize a complete, session-exact LOCAL private Dashboard surface on local disk.

    The surface is built in ``<dir>.staging`` and replaces the live directory only after it
    verifies READY for ``session``; any failure leaves the previous surface byte-for-byte intact.
    See ``_materialize_private_owner_surface_into`` for the composition-root dependencies.
    """
    if not isinstance(session, str) or not SESSION_RE.fullmatch(session):
        raise PrivateOwnerSurfaceError(f"INVALID_SESSION:{session!r}")
    web_dir_resolved = Path(web_dir).resolve()
    destination = (Path(output_dir).resolve() if output_dir is not None
                   else default_private_surface_root(runtime_root=Path(runtime_root).resolve(), profile=workspace_profile))
    if destination == web_dir_resolved or (destination / ".git").exists():
        raise PrivateOwnerSurfaceError(f"PRIVATE_SURFACE_TARGET_MUST_NOT_BE_GIT_CHECKOUT:{destination}")
    recovery = recover_interrupted_surface_swap(destination)
    staging, _ = _surface_siblings(destination)
    staging_stats = _clone_surface_for_staging(destination, staging)
    try:
        result = _materialize_private_owner_surface_into(
            session=session, runtime_root=runtime_root, web_dir=web_dir, output_dir=staging,
            workspace_profile=workspace_profile, **kwargs,
        )
        if result.get("status") != "READY":
            raise PrivateOwnerSurfaceError(f"PRIVATE_SURFACE_STAGING_NOT_READY:{result.get('status')}")
        _swap_in_staged_surface(staging, destination)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    verification = verify_private_surface_session(destination, session)
    if verification.get("status") != "READY":
        raise PrivateOwnerSurfaceError(f"PRIVATE_SURFACE_VERIFICATION_FAILED:{verification.get('reason')}")
    result.update(
        output_dir=str(destination),
        entry_page=str(destination / "dashboard.html"),
        brief_path=str(destination / "data/private_owner_brief.json"),
        staged_refresh={"recovery": recovery, **staging_stats},
    )
    return result


def _peak_rss_bytes() -> int | None:
    """Measure current process peak working set (RSS) in bytes on Windows/POSIX."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class _PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = _PMC()
            pmc.cb = ctypes.sizeof(pmc)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
                return int(pmc.PeakWorkingSetSize)
            return None
        import resource
        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    except Exception:
        return None


def _materialize_private_owner_surface_into(
    *,
    session: str,
    runtime_root: Path,
    web_dir: Path,
    output_dir: Path | None = None,
    repo_root: Path | None = None,
    retained_evidence_root: Path | None = None,
    operation_dir: Path | None = None,
    producer_run_identity: str | None = None,
    expected_operation_identity: str | None = None,
    portfolio_root: Path | None = None,
    explicit_held_tickers: Sequence[str] | None = None,
    ensure_runtime: bool = True,
    run_dashboard_tools: bool = True,
    resolve_release_session: Callable[..., Any],
    materialize_runtime: Callable[..., Any] | None = None,
    workspace_profile: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Materialize a complete, session-exact LOCAL private Dashboard surface on local disk.

    Composition-root dependencies are injected so this core module imports no root module:
    ``resolve_release_session`` is ``release_session_contract.resolve_release_session``;
    ``materialize_runtime`` is the governed ``materialize_release_ready_runtime`` boundary
    (only used when the runtime is stale and ``ensure_runtime``); ``workspace_profile`` is
    ``runtime_paths.workspace_profile()`` for the default output root.
    """
    started = time.monotonic()
    if not isinstance(session, str) or not SESSION_RE.fullmatch(session):
        raise PrivateOwnerSurfaceError(f"INVALID_SESSION:{session!r}")

    runtime_root = Path(runtime_root).resolve()
    web_dir = Path(web_dir).resolve()
    destination = Path(output_dir).resolve() if output_dir is not None else default_private_surface_root(runtime_root=runtime_root, profile=workspace_profile)

    # Guard: never overwrite the public Dashboard git checkout, and require app shell before work.
    if destination == web_dir or (destination / ".git").exists():
        raise PrivateOwnerSurfaceError(f"PRIVATE_SURFACE_TARGET_MUST_NOT_BE_GIT_CHECKOUT:{destination}")
    if not web_dir.is_dir() or not (web_dir / "dashboard.html").is_file():
        raise PrivateOwnerSurfaceError(f"DASHBOARD_APP_SHELL_MISSING:{web_dir}")

    runtime_action = _ensure_exact_session_runtime(
        repo_root,
        runtime_root,
        session,
        producer_run_identity=producer_run_identity,
        ensure_runtime=ensure_runtime,
        resolve_release_session=resolve_release_session,
        materialize_runtime=materialize_runtime,
    )

    destination.mkdir(parents=True, exist_ok=True)
    (destination / "data").mkdir(parents=True, exist_ok=True)
    shell_stats = _copy_dashboard_app_shell(web_dir, destination)

    rights = load_rights()

    # 1. Copy exact-session CSV/JSON/JS runtime artifacts (LOCAL surface, unstripped of granted local values).
    for rel in ("screen_snapshot.csv", "market_breadth.csv", "analysis_latest.json"):
        src = runtime_root / rel
        if src.is_file():
            _write_if_changed(destination / rel, src.read_bytes())

    for rel in ("data/macro_snapshot.json", "data/macro_snapshot.js"):
        src = runtime_root / rel
        if src.is_file():
            _write_if_changed(destination / rel, src.read_bytes())

    # Optional signal sidecars: copy ONLY when session-exact so stale sidecars never pose as current.
    for rel_json, rel_js in (
        ("data/candlestick_patterns.json", "data/candlestick_patterns.js"),
        ("data/candle_signals.json", "data/candle_signals.js"),
        ("data/sector_heatmap.json", "data/sector_heatmap.js"),
    ):
        sidecar = _load_json(runtime_root / rel_json)
        if sidecar and (sidecar.get("as_of_session") == session or sidecar.get("scan_date") == session):
            _write_if_changed(destination / rel_json, (runtime_root / rel_json).read_bytes())
            if (runtime_root / rel_js).is_file():
                _write_if_changed(destination / rel_js, (runtime_root / rel_js).read_bytes())

    # 2. Load compact runtime JSONs and emit LOCAL JSON + JS fallbacks.
    home_summary = _load_json(runtime_root / "data/dashboard_home_summary.json")
    screener = _load_json(runtime_root / "data/screener_master_projection.json")
    cockpit = _load_json(runtime_root / "data/current_decision_cockpit.json")
    if not home_summary or not screener or not cockpit:
        raise PrivateOwnerSurfaceError("REQUIRED_RUNTIME_PROJECTIONS_UNREADABLE")

    local_home = project_surface(home_summary, surface=PUBLICATION_SURFACE, rights=rights)
    local_screener = project_surface(screener, surface=PUBLICATION_SURFACE, rights=rights)
    local_cockpit = project_surface(cockpit, surface=PUBLICATION_SURFACE, rights=rights)

    from stocklookup_core.decision.dashboard_home_summary import js_fallback as home_js_fallback
    from stocklookup_core.decision.screener_master_projection import js_fallback as screener_js_fallback

    _write_if_changed(destination / "data/dashboard_home_summary.json", json.dumps(local_home, ensure_ascii=False) + "\n")
    _write_if_changed(destination / "data/dashboard_home_summary.js", home_js_fallback(local_home))
    _write_if_changed(destination / "data/screener_master_projection.json", json.dumps(local_screener, ensure_ascii=False) + "\n")
    _write_if_changed(destination / "data/screener_master_projection.js", screener_js_fallback(local_screener))

    # 3. Stream workspace monolith into LOCAL two-layer read model (bounded RSS).
    ws_stats = _stream_workspace_local_read_model(
        runtime_root / "data/investment_decision_workspace.json",
        destination,
        session=session,
        rights=rights,
    )

    # 3b. LOCAL per-metric valuation index from the retained PRE-redaction evaluated valuation
    #     context (the runtime workspace is already PUBLIC_DASHBOARD-projected at build time).
    from stocklookup_core.decision import private_local_valuation_index as lvi

    from stocklookup_core.decision import reviewed_ttm_profit

    ttm_path = Path(repo_root or Path(__file__).resolve().parents[2]) / "config" / reviewed_ttm_profit.CONFIG
    try:
        reviewed_tickers = frozenset(item["ticker"] for item in reviewed_ttm_profit.load(ttm_path)["items"])
    except (OSError, ValueError):  # the overlay below reports the same failure
        reviewed_tickers = frozenset()
    from stocklookup_core.decision import reviewed_share_counts

    try:
        reviewed_shares = reviewed_share_counts.by_ticker(
            reviewed_share_counts.load(ttm_path.with_name(reviewed_share_counts.CONFIG)), session)
    except (OSError, ValueError):  # no reviewed count: those companies keep an empty market cap
        reviewed_shares = {}
    local_valuation = lvi.build_local_valuation_index(retained_evidence_root, session, rights=rights,
                                                      reviewed_tickers=reviewed_tickers, reviewed_shares=reviewed_shares)

    # 3c. LOCAL V-OWNER multi-period fundamental trends and value-trap warnings (L4),
    #     strictly pinned to the session-frozen V-OWNER snapshot when present.
    from stocklookup_core.decision import vowner_fundamental_trends as vft

    frozen_vowner_pin = (local_valuation.get("source") or {}).get("vietstock_owner_snapshot")
    try:
        vowner_trends = vft.build_vowner_fundamental_trends(
            retained_evidence_root,
            session,
            repo_root=repo_root,
            rights=rights,
            session_pin=frozen_vowner_pin if isinstance(frozen_vowner_pin, Mapping) else None,
        )
    except Exception as exc:  # noqa: BLE001 -- display-only panel must never fail the private surface build
        vowner_trends = vft._unavailable_payload(
            session=session,
            reason=f"VOWNER_TRENDS_COMPUTATION_ERROR:{type(exc).__name__}:{str(exc)[:120]}",
        )
    try:
        display_trends = vft.extend_algolab_trends(vowner_trends, retained_evidence_root, local_valuation,
                                                 repo_root=repo_root, rights=rights)
    except Exception:  # display-only extension is fail-soft
        display_trends = vowner_trends
    _write_if_changed(
        destination / "data/vowner_fundamental_trends.json",
        json.dumps(display_trends, ensure_ascii=False) + "\n",
    )
    _write_if_changed(
        destination / "data/vowner_fundamental_trends.js",
        vft.js_fallback(display_trends),
    )

    # 3c'. L7: gate L1 TTM-earnings columns on the L4 earnings-quality checks (same session and
    #      V-OWNER snapshot), plus Algolab cells using their own pinned history.
    #      An unavailable Algolab check leaves its populated TTM cells observe-only.
    try:
        local_valuation = lvi.apply_earnings_quality(local_valuation, vowner_trends,
                                                    retained_root=retained_evidence_root,
                                                    repo_root=repo_root, rights=rights)
    except Exception as exc:  # noqa: BLE001 -- display-only overlay must never fail the private surface build
        local_valuation = {**local_valuation, "earnings_quality_overlay": {
            "status": "UNAVAILABLE", "reason": f"EARNINGS_QUALITY_OVERLAY_ERROR:{type(exc).__name__}:{str(exc)[:120]}"}}
        lvi._apply_algolab_earnings_quality(local_valuation, local_valuation["earnings_quality_overlay"],
                                           retained_root=None, repo_root=repo_root, rights=rights)
        local_valuation = lvi._identity(local_valuation)
    try:
        local_valuation = lvi.apply_reviewed_one_off_earnings(local_valuation, repo_root=repo_root)
    except Exception as exc:  # noqa: BLE001 -- reviewed notes must never stop the private build
        local_valuation["earnings_quality_overlay"]["reviewed_one_off_items"] = {
            "status": "NOT_APPLIED", "reason": f"REVIEWED_ONE_OFF_ERROR:{type(exc).__name__}"}
        local_valuation = lvi._identity(local_valuation)
    from stocklookup_core.decision import profit_mix_hint
    try:
        profit_mix_hint.apply(local_valuation, retained_root=retained_evidence_root,
                              repo_root=Path(repo_root) if repo_root else Path(__file__).resolve().parents[2])
    except Exception as exc:
        local_valuation["profit_mix_hint"] = {"status": "NOT_APPLIED", "reason": type(exc).__name__}
    from stocklookup_core.decision import hose_first_session
    try:
        reference_root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
        reference_data = hose_first_session.load(reference_root / "config" / hose_first_session.CONFIG)
        local_valuation["hose_first_session"] = {"status": "APPLIED", **hose_first_session.apply(local_valuation, reference_data)}
    except Exception as exc:  # noqa: BLE001 -- official reference prices must never stop the private build
        local_valuation["hose_first_session"] = {"status": "NOT_APPLIED", "reason": type(exc).__name__}
    from stocklookup_core.decision import reviewed_ttm_profit
    try:
        ttm_root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
        ttm_data = reviewed_ttm_profit.load(ttm_root / "config" / reviewed_ttm_profit.CONFIG)
        local_valuation["reviewed_ttm_profit"] = {"status": "APPLIED", **reviewed_ttm_profit.apply(local_valuation, ttm_data)}
    except Exception as exc:  # noqa: BLE001 -- reviewed bridge must never stop the private build
        local_valuation["reviewed_ttm_profit"] = {"status": "NOT_APPLIED", "reason": type(exc).__name__}
    from stocklookup_core.decision import reviewed_book_value
    try:
        book_root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
        book_data = reviewed_book_value.load(book_root / "config" / reviewed_book_value.CONFIG)
        local_valuation["reviewed_book_value"] = {"status": "APPLIED", **reviewed_book_value.apply(local_valuation, book_data)}
    except Exception as exc:  # noqa: BLE001 -- reviewed figures must never stop the private build
        local_valuation["reviewed_book_value"] = {"status": "NOT_APPLIED", "reason": type(exc).__name__}
    from stocklookup_core.decision import reviewed_company_debt, reviewed_revenue
    try:
        revenue_root = (Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]) / "config"
        local_valuation["reviewed_revenue"] = {"status": "APPLIED", **reviewed_revenue.apply(
            local_valuation, reviewed_revenue.load(revenue_root / reviewed_revenue.CONFIG),
            reviewed_ttm_profit.load(revenue_root / reviewed_ttm_profit.CONFIG),
            reviewed_company_debt.load(revenue_root / reviewed_company_debt.CONFIG))}
    except Exception as exc:  # noqa: BLE001 -- reviewed figures must never stop the private build
        local_valuation["reviewed_revenue"] = {"status": "NOT_APPLIED", "reason": type(exc).__name__}
    try:
        debt_root = (Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]) / "config"
        local_valuation["reviewed_debt"] = {"status": "APPLIED", **reviewed_company_debt.attach(
            local_valuation, reviewed_company_debt.load(debt_root / reviewed_company_debt.CONFIG))}
    except Exception as exc:  # noqa: BLE001 -- reviewed figures must never stop the private build
        local_valuation["reviewed_debt"] = {"status": "NOT_APPLIED", "reason": type(exc).__name__}
    attach_industry(local_valuation, local_screener)
    from stocklookup_core.decision import reviewed_company_profile as company_profile

    try:
        profile_root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
        company_profile.attach_company_names(
            local_valuation,
            company_profile.load_for_session(profile_root, session),
        )
    except Exception:  # noqa: BLE001 -- display-only profile must never stop the private build
        pass
    from stocklookup_core.decision import reviewed_annual_history as annual_history

    try:
        history_root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
        annual_history.attach_summaries(
            local_valuation,
            annual_history.load_for_session(history_root, session),
        )
    except Exception:  # noqa: BLE001 -- display-only summary must never stop the private build
        pass
    hose_first_session.keep_out_of_screens(local_valuation)
    try:
        local_valuation = lvi.apply_period_age(local_valuation)
    except Exception as exc:  # noqa: BLE001 -- display-only gate must never stop the private build
        local_valuation["period_age_gate"] = {"status": "NOT_APPLIED", "reason": type(exc).__name__}
    local_valuation = lvi._identity(local_valuation)
    _write_if_changed(destination / "data/local_valuation_index.json", json.dumps(local_valuation, ensure_ascii=False) + "\n")
    _write_if_changed(destination / "data/local_valuation_index.js", lvi.js_fallback(local_valuation))

    # 3d. LOCAL V-OWNER research screener (L5): joins the already-built in-memory L1 valuation
    #     index and L4 fundamental trends payloads (no recomputation, no snapshot re-read).
    from stocklookup_core.decision import vowner_research_screen as vrs

    try:
        vowner_screen = vrs.build_vowner_research_screen(
            local_valuation,
            vowner_trends,
            session=session,
            repo_root=repo_root,
            rights=rights,
        )
    except Exception as exc:  # noqa: BLE001 -- display-only panel must never fail the private surface build
        vowner_screen = vrs._unavailable_payload(
            session=session,
            reason=f"VOWNER_SCREEN_COMPUTATION_ERROR:{type(exc).__name__}:{str(exc)[:120]}",
        )
    _write_if_changed(
        destination / "data/vowner_research_screen.json",
        json.dumps(vowner_screen, ensure_ascii=False) + "\n",
    )
    _write_if_changed(
        destination / "data/vowner_research_screen.js",
        vrs.js_fallback(vowner_screen),
    )

    # 4. Resolve retained operation brief & bundle sections (compact streaming) for Question 1 & 2.
    resolved_op = _resolve_operation_dir(
        retained_evidence_root,
        repo_root,
        session,
        operation_dir=operation_dir,
        expected_operation_identity=expected_operation_identity or (cockpit.get("source") or {}).get("operation_identity"),
    )
    brief_artifact = (
        _load_json(resolved_op / "daily_integrated_decision_brief_artifact.json")
        if resolved_op is not None
        else None
    )
    holdings_info = _resolve_holdings(
        portfolio_root=portfolio_root,
        explicit_held_tickers=explicit_held_tickers,
        session=session,
    )
    owner_focus_tickers, broader_watchlist = _resolve_owner_focus(repo_root)
    target_tickers = (
        {row["ticker"] for row in holdings_info.get("confirmed") or []}
        | set(owner_focus_tickers)
        | set(broader_watchlist)
    )
    bundle_sections: dict[str, Any] | None = None
    if resolved_op is not None and (resolved_op / "ai_research_session_bundle.json").is_file():
        bundle_sections = _extract_bundle_sections(resolved_op / "ai_research_session_bundle.json", target_tickers)

    # Upgrade local cockpit's pe_ttm_basis_and_earnings_quality with LOCAL-projected bundle records when coherent.
    if (
        isinstance(bundle_sections, Mapping)
        and bundle_sections.get("session") == session
        and isinstance(bundle_sections.get("pe_ttm_basis_and_earnings_quality"), Mapping)
    ):
        local_cockpit["pe_ttm_basis_and_earnings_quality"] = project_surface(
            bundle_sections["pe_ttm_basis_and_earnings_quality"],
            surface=PUBLICATION_SURFACE,
            rights=rights,
        )
    local_cockpit["publication_surface"] = PUBLICATION_SURFACE
    _write_if_changed(destination / "data/current_decision_cockpit.json", json.dumps(local_cockpit, ensure_ascii=False) + "\n")

    # 5. Materialize Question 1 + Question 2 private_owner_brief.json & .js.
    generated_at = datetime.now(VN_TZ).isoformat(timespec="seconds")
    held_tickers = {row["ticker"] for row in holdings_info.get("confirmed") or []}
    watch_tickers = set(owner_focus_tickers) | set(broader_watchlist)
    from stocklookup_core.decision import filing_warnings as fw

    warnings_root = repo_root or Path(__file__).resolve().parents[2]
    filing_warnings = fw.collect(warnings_root, session)
    from stocklookup_core.decision import reviewed_statement_findings

    private_brief = build_private_owner_brief(
        statement_findings=reviewed_statement_findings.load_for_session(warnings_root, session),
        filing_warnings=filing_warnings,
        session=session,
        home_summary=local_home,
        cockpit=local_cockpit,
        screener=local_screener,
        brief_artifact=brief_artifact,
        bundle_sections=bundle_sections,
        holdings_info=holdings_info,
        owner_focus_tickers=owner_focus_tickers,
        rights=rights,
        generated_at=generated_at,
        local_valuation=local_valuation,
        vowner_trends=vowner_trends,
        sector_rotation=_load_sector_rotation(retained_evidence_root, repo_root, session),
        event_calendar=_load_event_calendar(
            repo_root, session, held=held_tickers, watch=watch_tickers),
        foreign_flow_focus=_load_foreign_flow_focus(
            runtime_root, session,
            repo_root=repo_root,
            retained_evidence_root=retained_evidence_root,
        ),
        board_composition=_load_board_composition(
            repo_root, session,
            retained_evidence_root=retained_evidence_root,
            held=held_tickers,
            watch=watch_tickers,
        ),
        decision_track_record=_load_decision_track_record(
            repo_root, session, retained_evidence_root=retained_evidence_root,
        ),
    )
    brief_json_str = json.dumps(private_brief, ensure_ascii=False, indent=2) + "\n"
    _write_if_changed(destination / "data/private_owner_brief.json", brief_json_str)
    _write_if_changed(
        destination / "data/private_owner_brief.js",
        "window.PRIVATE_OWNER_BRIEF = "
        + json.dumps(private_brief, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
    )

    # 6. Emit screener_data.js fallback (LOCAL values).
    snap_rows = _read_csv(destination / "screen_snapshot.csv")
    breadth_rows = _read_csv(destination / "market_breadth.csv")
    screener_js = (
        "window.SCREENER_DATA_META = "
        + json.dumps(
            {
                "schema_version": 1,
                "generated_at": generated_at,
                "market_session": session,
                "publication_surface": PUBLICATION_SURFACE,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + ";\n"
        + "window.SCREEN_ROWS = "
        + json.dumps(_typed_csv_rows(snap_rows), ensure_ascii=False, separators=(",", ":"))
        + ";\n"
        + "window.BREADTH_ROWS = "
        + json.dumps(_typed_csv_rows(breadth_rows), ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    _write_if_changed(destination / "data/screener_data.js", screener_js)

    # 7. Run existing Dashboard companion builders (capability_sync + valuation_coverage LOCAL) when available.
    tool_results: dict[str, Any] = {}
    if run_dashboard_tools:
        tool_env = dict(os.environ)
        tool_env["STOCK_LOOKUP_RUNTIME_ROOT"] = str(runtime_root)
        tool_env["STOCK_LOOKUP_PUBLICATION_SURFACE"] = PUBLICATION_SURFACE
        if retained_evidence_root is not None:
            tool_env["STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT"] = str(retained_evidence_root)

        val_script = web_dir / "tools" / "build_valuation_coverage.py"
        val_argv = [
            "--workspace-dir", str(destination / "data"),
            "--session", session,
            "--surface", PUBLICATION_SURFACE,
            "--output", str(destination / "data" / "valuation_coverage_summary.json"),
            "--emit-ticker-projection", str(destination / "data" / "valuation_methods_index.json"),
        ]
        tool_results["valuation_coverage"] = _run_optional_dashboard_tool(val_script, val_argv, env=tool_env)

        cap_script = web_dir / "tools" / "build_capability_sync_artifacts.py"
        if retained_evidence_root is not None:
            cap_argv = [
                "--session", session,
                "--retained-evidence-root", str(retained_evidence_root),
                "--runtime-root", str(runtime_root),
                "--output-dir", str(destination / "data"),
            ]
            tool_results["capability_sync"] = _run_optional_dashboard_tool(cap_script, cap_argv, env=tool_env)
        else:
            tool_results["capability_sync"] = {"status": "SKIPPED", "reason": "NO_RETAINED_EVIDENCE_ROOT"}

    # 8. Write build_info.json + build_info.js (LOCAL surface + exact session bindings) & bust HTML asset versions.
    sig = hashlib.sha256(
        f"{session}|LOCAL|{ws_stats['artifact_identity']}|{private_brief['artifact_sha256']}".encode("utf-8")
    ).hexdigest()[:10]
    build_id = f"{session}-local-{sig}"
    build_info: dict[str, Any] = {
        "schema_version": 1,
        "build_id": build_id,
        "generated_at": generated_at,
        "published_at": None,
        "market_session": session,
        "publication_surface": PUBLICATION_SURFACE,
        "distribution_boundary": DISTRIBUTION_BOUNDARY,
        "local_only": True,
        "row_counts": {"screen_snapshot": len(snap_rows), "market_breadth": len(breadth_rows)},
        "investment_workspace": {
            "status": "CURRENT",
            "source_session": ws_stats["as_of_session"],
            "artifact_identity": ws_stats["artifact_identity"],
        },
        "current_decision_cockpit": {
            "status": "CURRENT",
            "source_session": local_cockpit.get("session"),
            "projection_identity": local_cockpit.get("projection_identity"),
            "operation_identity": (local_cockpit.get("source") or {}).get("operation_identity"),
        },
        "private_owner_brief": {
            "status": "CURRENT",
            "source_session": private_brief["session"],
            "artifact_identity": private_brief["artifact_identity"],
            "portfolio_status": private_brief["question_2_holdings"]["portfolio_status"],
            "confirmed_holdings_count": private_brief["question_2_holdings"]["confirmed_count"],
            "owner_focus_count": private_brief["question_2_holdings"]["owner_focus_scope"]["count"],
        },
        "local_valuation_index": {
            "status": local_valuation["status"],
            "reason": local_valuation.get("reason"),
            "source_session": local_valuation["session"],
            "artifact_identity": local_valuation.get("artifact_identity"),
            "source_artifact_identity": (local_valuation.get("source") or {}).get("artifact_identity"),
            **({"vietstock_owner_snapshot": (local_valuation.get("source") or {}).get("vietstock_owner_snapshot")}
               if (local_valuation.get("source") or {}).get("vietstock_owner_snapshot") is not None else {}),
            "ticker_count": local_valuation["ticker_count"],
            "coverage": local_valuation["coverage"],
        },
        "vowner_fundamental_trends": {
            "status": display_trends["status"],
            "reason": display_trends.get("reason"),
            "source_session": display_trends["session"],
            "artifact_identity": display_trends.get("artifact_identity"),
            **({"vietstock_owner_snapshot": (display_trends.get("source") or {}).get("vietstock_owner_snapshot")}
               if (display_trends.get("source") or {}).get("vietstock_owner_snapshot") is not None else {}),
            **({"algolab_owner_snapshot": display_trends["source"]["algolab_owner_snapshot"]}
               if (display_trends.get("source") or {}).get("algolab_owner_snapshot") else {}),
            "ticker_count": display_trends["ticker_count"],
            "tickers_with_warnings": display_trends.get("tickers_with_warnings", 0),
            "warning_summary": display_trends.get("warning_summary") or {},
        },
        "vowner_research_screen": {
            "status": vowner_screen["status"],
            "reason": vowner_screen.get("reason"),
            "source_session": vowner_screen["session"],
            "artifact_identity": vowner_screen.get("artifact_identity"),
            **({"vietstock_owner_snapshot": (vowner_screen.get("source") or {}).get("vietstock_owner_snapshot")}
               if (vowner_screen.get("source") or {}).get("vietstock_owner_snapshot") is not None else {}),
            "ticker_count": vowner_screen["ticker_count"],
            "valuation_matched_count": vowner_screen.get("valuation_matched_count", 0),
            "preset_summary": vowner_screen.get("preset_summary") or {},
        },
    }
    _write_if_changed(destination / "data/build_info.json", json.dumps(build_info, ensure_ascii=False, indent=2) + "\n")
    _write_if_changed(
        destination / "data/build_info.js",
        "window.STOCK_LOOKUP_BUILD_INFO = "
        + json.dumps(build_info, ensure_ascii=False, separators=(",", ":"))
        + ";\nwindow.BUILD_INFO = window.STOCK_LOOKUP_BUILD_INFO;\n",
    )
    panel_mounted = _mount_private_holdings_panel_in_local_dashboard(destination)
    try:
        from stocklookup_core.research.hose_official_disclosures import mount_hose_disclosures
        mount_hose_disclosures(destination, retained_evidence_root, session, held_tickers, watch_tickers)
    except Exception:  # noqa: BLE001 -- private display only
        pass
    try:
        from stocklookup_core.research.operating_context import mount_operating_context
        mount_operating_context(destination, retained_evidence_root, session, held_tickers, watch_tickers)
    except Exception:  # noqa: BLE001 -- private display only
        pass
    valuation_mounted = lvi.mount_local_valuation_view(destination)
    try:
        _mount_reviewed_one_off_block(
            destination,
            local_valuation,
            repo_root=repo_root,
            session=session,
            retained_evidence_root=retained_evidence_root,
        )
    except Exception:  # noqa: BLE001 -- display-only block must never fail the private surface build
        pass
    try:
        trends_mounted = vft.mount_vowner_fundamental_trends_view(destination)
    except Exception:  # noqa: BLE001 -- display-only panel must never fail the private surface build
        trends_mounted = False
    try:
        screen_mounted = vrs.mount_vowner_research_screen_view(destination)
    except Exception:  # noqa: BLE001 -- display-only panel must never fail the private surface build
        screen_mounted = False
    html_versioned = _version_html_assets(destination, build_id)

    # 9. Verify output directory session exactness using verify_dashboard_session semantics.
    verification = verify_private_surface_session(destination, session)
    if verification.get("status") != "READY":
        raise PrivateOwnerSurfaceError(f"PRIVATE_SURFACE_VERIFICATION_FAILED:{verification.get('reason')}")

    wall_seconds = round(time.monotonic() - started, 3)
    return {
        "status": "READY",
        "session": session,
        "publication_surface": PUBLICATION_SURFACE,
        "output_dir": str(destination),
        "entry_page": str(destination / "dashboard.html"),
        "brief_path": str(destination / "data/private_owner_brief.json"),
        "build_id": build_id,
        "brief_identity": private_brief["artifact_identity"],
        "runtime_action": runtime_action,
        "shell": shell_stats,
        "html_versioned": html_versioned,
        "workspace_tickers": ws_stats["ticker_count"],
        "workspace_shards": ws_stats["shard_count"],
        "portfolio_status": private_brief["question_2_holdings"]["portfolio_status"],
        "confirmed_holdings_count": private_brief["question_2_holdings"]["confirmed_count"],
        "owner_focus_count": private_brief["question_2_holdings"]["owner_focus_scope"]["count"],
        "tools": tool_results,
        "local_valuation_index": {
            "status": local_valuation["status"],
            "reason": local_valuation.get("reason"),
            "ticker_count": local_valuation["ticker_count"],
            "coverage": local_valuation["coverage"],
            "view_mounted": valuation_mounted,
            **({"vietstock_owner_snapshot": (local_valuation.get("source") or {}).get("vietstock_owner_snapshot")}
               if (local_valuation.get("source") or {}).get("vietstock_owner_snapshot") is not None else {}),
        },
        "vowner_fundamental_trends": {
            "status": display_trends["status"],
            "reason": display_trends.get("reason"),
            **({"algolab_owner_snapshot": display_trends["source"]["algolab_owner_snapshot"]}
               if (display_trends.get("source") or {}).get("algolab_owner_snapshot") else {}),
            "ticker_count": display_trends["ticker_count"],
            "tickers_with_warnings": display_trends.get("tickers_with_warnings", 0),
            "warning_summary": display_trends.get("warning_summary") or {},
            "view_mounted": trends_mounted,
            **({"vietstock_owner_snapshot": (display_trends.get("source") or {}).get("vietstock_owner_snapshot")}
               if (display_trends.get("source") or {}).get("vietstock_owner_snapshot") is not None else {}),
        },
        "vowner_research_screen": {
            "status": vowner_screen["status"],
            "reason": vowner_screen.get("reason"),
            "ticker_count": vowner_screen["ticker_count"],
            "valuation_matched_count": vowner_screen.get("valuation_matched_count", 0),
            "preset_summary": vowner_screen.get("preset_summary") or {},
            "view_mounted": screen_mounted,
            **({"vietstock_owner_snapshot": (vowner_screen.get("source") or {}).get("vietstock_owner_snapshot")}
               if (vowner_screen.get("source") or {}).get("vietstock_owner_snapshot") is not None else {}),
        },
        "verification": verification,
        "wall_seconds": wall_seconds,
        "peak_rss_bytes": _peak_rss_bytes(),
    }
