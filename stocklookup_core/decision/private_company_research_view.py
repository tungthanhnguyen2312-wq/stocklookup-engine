"""Offline projection and LOCAL dossier mount for retrospective company research."""
import hashlib
import json
from datetime import date
from pathlib import Path

from stocklookup_core.acquisition.artifact_io import atomic_write_file

from .company_research_desk import GROUPS, NOTES, build_research_desk

MOUNT_PAGE = "investment-workspace.html"
MOUNT_ANCHOR = '<div id="ws-view-dossier" data-ws-view role="tabpanel" aria-labelledby="ws-tab-dossier" hidden>'
MOUNT_MARKER = "<!-- PRIVATE_COMPANY_RESEARCH_MOUNT -->"
ASSET = "assets/js/private-company-research.js"
HEADER = ("ticker", "source_tier", "sector_assignment", "template", "unit", "vintage",
          "cash_context", "parent_basis", "labels")


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return data


def _read(path, hashes, key):
    """Same contract as tools/run_company_research_conditions._read (kept in-package: no tools import)."""
    raw = path.read_bytes()
    hashes[key] = hashlib.sha256(raw).hexdigest()
    return json.loads(raw, object_pairs_hook=_unique)


def _load(directory, hashes):
    if (directory / "cards").is_dir():
        directory = directory / "cards"
    if not directory.is_dir() or not any(directory.glob("*.json")):
        raise ValueError("Expected a card directory")
    cards = {}
    for path in sorted(directory.glob("*.json")):
        if path.is_file() and path.stem.isascii() and path.stem.isalnum():
            cards[path.stem] = _read(path, hashes, path.stem)
    return cards


def _history(year):
    result = {k: v for k, v in year.items() if k not in ("inputs", "discovery")}
    if "discovery" in year:
        result["discovery"] = {
            key: {k: v for k, v in signal.items() if k in ("status", "reasons", "reason", "value")}
            for key, signal in year["discovery"].items()
        }
    return result


VALUE_TRAP_SCHEMA = "value_trap_research_diagnostics/v1"
DIAGNOSTICS_RELATIVE = "research-utilization/value_trap_research_diagnostics.json"
DIAGNOSTIC_FIELDS = ("diagnostic_bucket", "evidence_requirement", "incremental_return_evidence",
                     "observed_signals", "counter_evidence", "unresolved_gaps")


def _diagnostics(path, cards, hashes):
    """Load, hash-bind and validate the optional Value Trap diagnostics against the cards."""
    data = _read(Path(path), hashes, "diagnostics")
    records = data.get("tickers") if isinstance(data, dict) else None
    if (not isinstance(records, dict) or data.get("schema") != VALUE_TRAP_SCHEMA
            or set(records) != set(cards)
            or any(not isinstance(r, dict) or r.get("ticker") != t
                   or not isinstance(r.get("diagnostic_bucket"), str) for t, r in records.items())):
        raise ValueError("Invalid Value Trap diagnostics schema or tickers do not match cards")
    limitations = list(data.get("selection_bias_and_limitations") or [])
    return {t: dict({k: r.get(k) for k in DIAGNOSTIC_FIELDS}, limitations=limitations)
            for t, r in records.items()}


def build_company_research_view(cards, conditions, desk, diagnostics=None):
    """Take paths so every identity covers the exact bytes used for projection."""
    hashes = {"cards": {}}
    cards = _load(Path(cards), hashes["cards"])
    conditions = _read(Path(conditions), hashes, "conditions")
    desk = _read(Path(desk), hashes, "desk")
    if (conditions.get("schema") != "company_research_condition_results/v1"
            or desk.get("schema") != "company_research_desk/v1"
            or not cards or any(c.get("schema") != "company_research_cards/v1"
                                or c.get("ticker") != t for t, c in cards.items())):
        raise ValueError("Invalid research schema or ticker")
    if (hashes["cards"] != conditions.get("sha256", {}).get("current")
            or conditions["sha256"] != desk.get("condition_sources", {}).get("sha256")):
        raise ValueError("Card, condition and desk SHA-256 maps disagree")

    groups = {k: [row["ticker"] for row in desk[k]] for k in GROUPS[:2]}
    groups["red_flag_review"] = list(desk["red_flag_review"])
    # The desk runner checks hashes inline. Replay its builder to bind rows and notes.
    if build_research_desk(cards, conditions, {**groups, NOTES: desk[NOTES]}) != desk:
        raise ValueError("Desk does not match supplied research")
    diagnostic = _diagnostics(diagnostics, cards, hashes) if diagnostics else None
    tickers = {}
    for t, card in cards.items():
        tickers[t] = {
            "header": {k: card[k] for k in HEADER if k in card},
            "years": {y: _history(row) for y, row in card["years"].items()},
            **{k: card.get(k) for k in ("summary", "start_years", "valuation",
                                         "audit_evidence", "audit_flags", "reconciliation")},
            "conditions": conditions["tickers"].get(t, {}).get("conditions", []),
            "audit_triggers": conditions.get("audit_triggers", {}).get("tickers", {}).get(t, []),
            "groups": [k for k in GROUPS if t in groups[k]],
            NOTES: desk[NOTES].get(t, []),
        }
        if diagnostic:
            tickers[t]["value_trap_diagnostic"] = diagnostic[t]
    return dict(schema="private_company_research_view/v1", publication_surface="LOCAL",
                labels=["PRIVATE_RETROSPECTIVE_RESEARCH", "LATEST_RESTATED_NOT_PIT",
                        "NOT_INVESTMENT_ADVICE"], sha256=hashes, groups=groups, tickers=tickers,
                condition_sources=desk["condition_sources"], audit_source=desk["audit_source"])


def refresh_latest_company_research(batch_root, output_dir, *, dashboard_session):
    """Mount the newest complete local batch through the Dashboard session."""
    session = date.fromisoformat(dashboard_session)
    root = Path(batch_root)
    if not root.is_dir():
        return None
    for batch in sorted(root.iterdir(), reverse=True):
        try:
            cutoff = date.fromisoformat(batch.name)
        except ValueError:
            continue
        if batch.name != cutoff.strftime("%Y%m%d") or cutoff > session or not batch.is_dir():
            continue
        cards = batch / "cards-run/cards"
        conditions = batch / "conditions/conditions.json"
        desk = batch / "desk/research_desk.json"
        if not cards.is_dir() or not conditions.is_file() or not desk.is_file():
            continue
        diagnostics = batch / DIAGNOSTICS_RELATIVE
        payload = build_company_research_view(cards, conditions, desk,
                                              diagnostics if diagnostics.is_file() else None)
        for record in payload["tickers"].values():
            valuation_session = (record["valuation"] or {}).get("session")
            if valuation_session and date.fromisoformat(valuation_session) > cutoff:
                raise ValueError("Research valuation is later than its retained batch")
        return write_company_research_view(payload, output_dir)
    return None


def _json(payload):
    return json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _wire(payload):
    # Keep annotated cells intact, including any per-cell reconciliation evidence.
    fields = ["value", "status", "reason"]
    def pack(year):
        row = year.copy()
        for group in ("core", "metrics", "sector"):
            if group in row:
                row[group] = {
                    k: [v[f] for f in fields] if isinstance(v, dict) and v.keys() == set(fields) else v
                    for k, v in year[group].items()
                }
        return row

    return _json(dict(payload, cell_fields=fields, tickers={
        t: dict(record, years={y: pack(row) for y, row in record["years"].items()})
        for t, record in payload["tickers"].items()
    }))


def js_fallback(payload):
    return "window.STOCK_LOOKUP_COMPANY_RESEARCH = " + _wire(payload) + ";\n"


def _target(directory, dry_run=False):
    root = Path(directory).resolve(strict=True)
    if not dry_run and any((p / ".git").exists() for p in (root, *root.parents)):
        raise ValueError("Refusing Git checkout")
    for name in (MOUNT_PAGE, ASSET, "data/build_info.json", "data/company_research.json",
                 "data/company_research.js"):
        path = root / name
        if path.resolve() != path or (path.exists() and path.stat().st_nlink > 1):
            raise ValueError(f"Refusing linked path {name}")
    info = root / "data/build_info.json"
    if not info.is_file() or json.loads(info.read_bytes()).get("publication_surface") != "LOCAL":
        raise ValueError("Expected LOCAL build_info")
    return root


def _mounted_html(root):
    page = root / MOUNT_PAGE
    if not page.is_file():
        return None
    html = page.read_bytes().decode()
    if MOUNT_ANCHOR not in html or "</body>" not in html or MOUNT_MARKER in html:
        return None
    section = '<section class="cockpit-section card mb-4" id="company-research" hidden></section>'
    html = html.replace(MOUNT_ANCHOR, MOUNT_ANCHOR + "\n" + MOUNT_MARKER + "\n" + section, 1)
    return html.replace("</body>", f'<script src="{ASSET}" defer></script>\n</body>', 1)


def mount_company_research_view(output_dir):
    root = _target(output_dir)
    html = _mounted_html(root)
    if html is None:
        return False
    atomic_write_file(root / MOUNT_PAGE, html.encode())
    return True


def write_company_research_view(payload, output_dir, *, dry_run=False):
    root = _target(output_dir, dry_run)
    if payload.get("publication_surface") != "LOCAL":
        raise ValueError("Expected LOCAL payload")
    data = _wire(payload).encode()
    if dry_run:
        mounted = _mounted_html(root) is not None
    else:
        (root / ASSET).parent.mkdir(parents=True, exist_ok=True)
        for path, content in (
            (root / ASSET, COMPANY_RESEARCH_JS.encode()),
            (root / "data/company_research.json", data),
            (root / "data/company_research.js", b"window.STOCK_LOOKUP_COMPANY_RESEARCH = " + data + b";\n"),
        ):
            if not path.is_file() or path.read_bytes() != content:
                atomic_write_file(path, content)
        mounted = mount_company_research_view(root)
    hashes = payload["sha256"].copy()
    hashes["cards"] = hashlib.sha256(_json(hashes["cards"]).encode()).hexdigest()
    return dict(tickers=len(payload["tickers"]), bytes=len(data), dry_run=dry_run,
                mounted_pages=[MOUNT_PAGE] if mounted else [], sha256=hashes)


COMPANY_RESEARCH_JS = r"""
(() => {
  "use strict";
  const local = () => (window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO || {}).publication_surface === "LOCAL";
  if (!local()) return;
  const root = document.getElementById("company-research");
  if (!root) return;
  const esc = s => String(s ?? "—").replace(/[&<>"']/g, c =>
    ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[c]);
  const percent = new Set([
    "average_parent_roe", "parent_roe", "median_parent_roe", "mean_parent_roe", "roic",
    "incremental_roic_3y", "incremental_roic_5y", "cash_flow_accruals", "gross_profitability",
    "gross_margin", "delta_gross_margin", "cfo_to_total_pat", "cfo_to_pat", "cfo_to_pat_3y",
    "cfo_to_pat_5y", "after_capex_to_pat", "before_wc_to_pat", "issuance_dependence",
    "loans_incl_margin_to_equity", "debt_to_equity", "gross_composition_621110",
    "gross_composition_700039", "gross_composition_700044", "net_fvtpl_to_pbt",
    "available_capital_ratio", "gross_loan_growth", "funding_customers", "funding_institutions",
    "funding_other", "funding_papers", "nii_to_avg_assets", "allowance_to_gross_loans", "npl",
    "car", "presales_coverage", "net_debt_to_equity", "interest_sales", "nci_equity_share",
    "operating_margin", "tax_pbt"
  ]);
  const multiple = new Set([
    "parent_pb", "consolidated_pb", "pe_roe", "pe_margin", "pe_eps", "asset_turnover",
    "delta_asset_turnover", "capex_to_da", "ebit_to_interest", "liquidity_12m"
  ]);
  const cagr = /^(parent_pat|total_pat|sales)_cagr_(3y|5y|longest|peak|trough)$/;
  const fmt = (v, k) => {
    if (typeof v === "number") {
      const metric = k?.toLowerCase();
      if (percent.has(metric) || cagr.test(metric)) return (v * 100).toLocaleString("vi-VN", {maximumFractionDigits: 1}) + "%";
      if (multiple.has(metric)) return v.toLocaleString("vi-VN", {maximumFractionDigits: 2}) + "×";
      return v.toLocaleString("vi-VN", {maximumFractionDigits: Math.abs(v) >= 100 ? 0 : 2});
    }
    return typeof v === "boolean" ? (v ? "Có" : "Không") : esc(typeof v === "object" && v ? JSON.stringify(v) : v);
  };
  const labels = {
    VALID:"Đủ chuẩn", AVAILABLE:"Có dữ liệu", PROXY:"Ước tính-proxy", UNAVAILABLE:"Không có",
    NOT_CONFIGURED:"Chưa cấu hình",
    NOT_APPLICABLE:"Không áp dụng", NON_COMPARABLE:"Không thể so sánh",
    UNQUALIFIED:"Chưa đủ chuẩn", MET:"Đạt", NOT_MET:"Chưa đạt", DATA_UNAVAILABLE:"Thiếu dữ liệu",
    STRENGTHEN:"Củng cố luận điểm", WEAKEN:"Làm yếu luận điểm",
    RENEW_RESEARCH:"Nghiên cứu lại", POTENTIAL_INVALIDATION:"Kiểm tra lại luận điểm",
    holdings:"Đang nắm giữ", candidates:"Ứng viên", red_flag_review:"Cần rà soát",
    sales:"Doanh thu", parent_pat:"LNST công ty mẹ", total_pat:"LNST tổng",
    parent_equity:"Vốn chủ sở hữu mẹ", average_parent_roe:"ROE mẹ bình quân", roic:"ROIC",
    cfo:"Dòng tiền kinh doanh", reported_capex:"Chi đầu tư", cfo_after_reported_capex:"CFO sau đầu tư",
    pure_wc_cash_impact:"Tác động vốn lưu động", SELF_FUNDING_GAP:"Khoảng thiếu hụt tự tài trợ",
    ms36:"Cổ tức và lợi nhuận đã trả (MS36)", total_debt:"Tổng nợ vay",
    parent_pat_cagr_longest:"CAGR LNST mẹ toàn kỳ", sales_cagr_longest:"CAGR doanh thu toàn kỳ",
    cfo_to_pat:"CFO / LNST", parent_pb:"P/B mẹ", consolidated_pb:"P/B hợp nhất",
    pe_roe:"P/E theo ROE", pe_margin:"P/E theo biên", pe_eps:"P/E theo EPS",
    sector_assignment:"Ngành", template:"Mẫu", unit:"Đơn vị", vintage:"Bản dữ liệu",
    parent_basis:"Cơ sở vốn mẹ", cash_context:"Dòng tiền", source_tier:"Nguồn",
    audit_flags:"Cờ kiểm toán", audit_evidence:"Bằng chứng kiểm toán", reconciliation:"Đối soát",
    notes:"Ghi chú", suspect:"Cần kiểm tra", discovery:"Quan sát", years:"Các năm", source:"Nguồn"
  };
  const name = k => Object.hasOwn(labels,k) ? labels[k] : esc(k);
  function chip(s) {
    const color = s === "VALID" || s === "AVAILABLE" ? "#14532d" : s === "PROXY" ? "#854d0e" : "#475569";
    return '<span style="display:inline-block;border-radius:1em;padding:1px 7px;color:white;background:' +
      color + '">' + name(s) + '</span>';
  }
  const fold = (title, body) => "<details><summary>" + title + "</summary>" + body + "</details>";
  function show(v, key) {
    if (v === null || typeof v !== "object") return fmt(v, key);
    if (Array.isArray(v)) return v.length ? v.map(x => show(x)).join(" · ") : "∅";
    const cell = Object.hasOwn(v,"status");
    const meta = Object.entries(v).filter(([k]) => !cell || !["value","status","reason"].includes(k))
      .map(([k,x]) => "<div><strong>" + name(k) + "</strong> " + show(x, k) + "</div>").join("");
    if (!cell) return meta || "—";
    return (Object.hasOwn(v,"value") ? fmt(v.value, key) + " " : "") + chip(v.status) +
      (v.reason ? "<br><small>" + esc(v.reason) + "</small>" : "") + (meta ? fold("Chi tiết",meta) : "");
  }
  function history(years) {
    const fy = Object.keys(years).sort();
    const rows = [];
    for (const group of ["core","metrics","sector"]) {
      const keys = new Set(fy.flatMap(y => Object.keys(years[y][group] || {})));
      for (const k of keys) {
        const cells = fy.map(y => {
          const x = years[y][group]?.[k];
          return "<td>" + show(Array.isArray(x) ? {value:x[0],status:x[1],reason:x[2]} : x, k) + "</td>";
        });
        rows.push({k, html:'<tr><th scope="row">' + name(k) + "</th>" + cells.join("") + "</tr>"});
      }
    }
    const order = Object.keys(labels);
    rows.sort((a,b) => (order.includes(a.k) ? order.indexOf(a.k) : Infinity) -
                       (order.includes(b.k) ? order.indexOf(b.k) : Infinity));
    const table = list => '<div style="overflow:auto"><table class="table" style="min-width:100%"><thead><tr>' +
      "<th>Năm tài chính</th>" + fy.map(y => "<th>" + esc(y) + "</th>").join("") +
      "</tr></thead><tbody>" + list.map(r => r.html).join("") + "</tbody></table></div>";
    return table(rows.filter(r => order.includes(r.k))) +
      fold("Chỉ tiêu khác và đặc thù ngành", table(rows.filter(r => !order.includes(r.k)))) +
      fold("Giới hạn và quan sát từng năm", fy.map(y => {
        const {core,metrics,sector,...rest} = years[y];
        return fold(esc(y),show(rest));
      }).join(""));
  }
  function condition(item) {
    const {status,...details} = item;
    return fold(name(item.role) + " · " + chip(item.result) + " " + esc(item.rationale_vi || item.id) +
      (item.transition ? " · " + esc(item.transition) : ""), show({...details,proposal:status}));
  }
  const none = "<em>không có</em>";
  const first = (o, keys) => { for (const k of keys) if (o && o[k] != null && o[k] !== "") return o[k]; };
  const cellOf = x => x && typeof x === "object" && Object.hasOwn(x, "value") ? x : null;
  function valuationFacts(v) {
    const books = Object.values(v.books || {}).filter(x => x && typeof x === "object");
    const pick = keys => first(v, keys) ?? books.map(b => first(b, keys)).find(x => x != null);
    const flat = x => x && typeof x === "object" && !Array.isArray(x) ?
      Object.entries(x).map(([k, y]) => k + "=" + (y && typeof y === "object" ? JSON.stringify(y) : y)).join(" · ") : x;
    const list = x => x == null ? null : x && typeof x === "object" && !Array.isArray(x) ? flat(x) : Array.isArray(x) ? (x.length ? x.map(y => typeof y === "object" ? JSON.stringify(y) : y).join(", ") : null) : x;
    const missing = list(first(v, ["missing_inputs", "missing"]));
    const proxies = Object.entries(v.books || {}).filter(([, b]) => cellOf(b)?.status === "PROXY").map(([k]) => name(k));
    const proxy = first(v, ["proxy_status", "proxy"]);
    const rows = [
      ["Phiên giá định giá", first(v, ["session", "valuation_session"])],
      ["Kỳ dữ liệu tài chính", list(pick(["data_period", "fiscal_period", "period", "fiscal_year"]))],
      ["Phạm vi báo cáo (hợp nhất/riêng lẻ, công ty mẹ/tổng)", list(pick(["scope", "reporting_scope", "basis"]))],
      ["Nguồn và mã SHA-256", list(pick(["sources", "provenance", "source_sha256", "sha256", "tier", "provider"]))],
      ["Đầu vào còn thiếu", missing],
      ["Trạng thái PROXY", proxy != null ? (proxy === false ? "Không" : proxy === true ? "PROXY" + (v.proxy_sources?.length ? ": " + v.proxy_sources.join(", ") : "") : String(proxy)) : (proxies.length ? "PROXY: " + proxies.join(", ") : null)],
      ["Giới hạn", list(first(v, ["limitations", "limits"]))]
    ];
    return '<div data-valuation-facts>' + rows.map(([k, x]) =>
      "<div><strong>" + esc(k) + "</strong> " + (x == null ? none : esc(typeof x === "object" ? JSON.stringify(x) : x)) + "</div>").join("") + "</div>";
  }
  const pct = x => typeof x === "number" ? (x * 100).toLocaleString("vi-VN", {maximumFractionDigits: 1}) + "%" : "—";
  const num = (x, d) => typeof x === "number" ? x.toLocaleString("vi-VN", {maximumFractionDigits: d || 0}) : "—";
  const stat = c => c ? chip(c.status) + (c.reason ? " <small>" + esc(c.reason) + "</small>" : "") : none;
  const flagsVi = {
    SHARE_BASES_DISAGREE_GT_2PCT:"Hai cách tính số cổ phiếu lệch trên 2%",
    TREASURY_SHARES_HELD_AT_COST_COUNT_UNKNOWN:"Có cổ phiếu quỹ (ghi theo giá vốn, không rõ số lượng)",
    QUARTER_ROLLUP_PROVISIONAL:"Cộng 4 quý, tạm tính",
    SHARE_INCREASE_EXCEEDS_CASH_PROCEEDS_AT_PAR:"Tăng vốn vượt tiền thu phát hành (thưởng/cổ tức bằng cổ phiếu/chuyển đổi)",
    SHARE_INCREASE_CASH_PROCEEDS_AT_LEAST_PAR:"Tăng vốn có tiền thu phát hành tương ứng",
    SHARE_INCREASE_CASH_PROCEEDS_UNKNOWN:"Tăng vốn, không rõ tiền thu phát hành",
    PRICE_INDEX_PERIOD_DIFFERS_FROM_BALANCE_FY:"Kỳ giá khác kỳ bảng cân đối",
    PRICE_INDEX_PERIOD_BEFORE_BALANCE_FY:"Kỳ giá trước kỳ bảng cân đối",
    FISCAL_YEAR_NOT_CALENDAR:"Niên độ không theo năm dương lịch"
  };
  const flagList = f => f && f.length ? f.map(x => esc(flagsVi[x] || x)).join(" · ") : "—";
  const growthVi = {parent_pat:"LNST công ty mẹ", parent_equity:"Giá trị sổ sách mẹ", cfo:"Dòng tiền kinh doanh"};
  function researchGaps(v) {
    const p = v.per_share, e = v.enterprise_value, d = v.reverse_dcf;
    if (!p && !e && !d) return "";
    let html = "<h3>Pha loãng cổ phần, EV/EBITDA và DCF ngược</h3><div data-research-gaps>";
    if (p) {
      html += "<p><small>Số cổ phiếu phát hành = vốn cổ phiếu phổ thông / mệnh giá " + num(p.par_value_vnd) +
        " đồng (cuối năm tài chính). Đối chiếu: LNST mẹ / EPS cơ bản (chỉ số liệu năm, không cộng EPS quý).</small></p>" +
        '<div style="overflow:auto"><table class="table"><thead><tr><th>Năm tài chính</th><th>Số CP phát hành</th>' +
        "<th>Số CP suy từ LNST mẹ / EPS</th><th>Chênh lệch</th><th>Tăng vốn không bằng tiền (tỷ, theo mệnh giá)</th><th>Cờ</th></tr></thead><tbody>" +
        (p.years || []).map(y => "<tr><th scope=\"row\">" + esc(y.fy) + "</th><td>" + num(y.issued_common_shares?.value) + " " +
          stat(y.issued_common_shares) + "</td><td>" + num(y.eps_implied_shares?.value) + " " + stat(y.eps_implied_shares) +
          "</td><td>" + pct(y.basis_gap?.value) + "</td><td>" + num(y.non_cash_par_increase?.value, 1) +
          "</td><td>" + flagList(y.flags) + "</td></tr>").join("") + "</tbody></table></div>";
      const dc = p.dilution_cagr || {};
      html += "<div><strong>Tốc độ tăng số cổ phiếu (CAGR)</strong> " + pct(dc.value) +
        (dc.start ? " · " + esc(dc.start) + "–" + esc(dc.end) : "") + " " + stat(dc) + "</div>" +
        '<div style="overflow:auto"><table class="table"><thead><tr><th>Chỉ tiêu</th><th>Kỳ</th><th>CAGR tổng</th>' +
        "<th>CAGR trên mỗi cổ phiếu</th><th>Chênh lệch (pha loãng)</th><th>Trạng thái</th></tr></thead><tbody>" +
        Object.entries(p.growth || {}).map(([k, g]) => "<tr><th scope=\"row\">" + esc(growthVi[k] || k) + "</th><td>" +
          (g.start ? esc(g.start) + "–" + esc(g.end) : "—") + "</td><td>" + pct(g.aggregate_cagr?.value) + "</td><td>" +
          pct(g.per_share_cagr?.value) + "</td><td>" + pct(g.value) + "</td><td>" + stat(g) + "</td></tr>").join("") +
        "</tbody></table></div>" + fold("Giới hạn số cổ phiếu", (p.limitations || []).map(x => "<p>" + esc(x) + "</p>").join(""));
    }
    if (e) {
      const fy = e.fiscal_year, eb = (e.ebitda || {})[fy], ev = e.enterprise_value || {}, m = e.ev_ebitda || {};
      html += "<div><strong>EBITDA năm " + esc(fy) + "</strong> " + num(eb?.value, 1) + " tỷ " + stat(eb) + "</div>" +
        "<div><strong>EV</strong> " + num(ev.value, 1) + " tỷ " + stat(ev) +
        (ev.market_cap_period ? " · giá kỳ " + esc(ev.market_cap_period) + ", bảng cân đối " + esc(ev.balance_period) : "") +
        (ev.flags?.length ? " · " + flagList(ev.flags) : "") + "</div>" +
        "<div><strong>EV/EBITDA</strong> " + (typeof m.value === "number" ? m.value.toLocaleString("vi-VN", {maximumFractionDigits: 2}) + "×" : "—") +
        " " + stat(m) + "</div>" + (ev.ev_bridge ? fold("Cầu nối EV", show(ev.ev_bridge)) : "");
    }
    if (d) {
      html += "<div><strong>DCF ngược</strong> " + stat(d) +
        (d.required_inputs ? " · đầu vào giả định cần có từ tệp --assumptions: " + d.required_inputs.map(esc).join(", ") : "") +
        (d.missing_inputs?.length ? "<br><small>Còn thiếu: " + d.missing_inputs.map(esc).join(", ") + "</small>" : "") + "</div>";
    }
    return html + "<p><small>Mô tả từ số liệu báo cáo; không phải giá mục tiêu hay khuyến nghị.</small></p></div>";
  }
  const bucketVi = {
    STRUCTURAL_OR_DISTRESS_RISK:"Rủi ro cấu trúc hoặc khó khăn tài chính",
    ACCOUNTING_OR_BASIS_APPARENT_CHEAPNESS:"Rẻ bề ngoài do kế toán hoặc cơ sở tính",
    INVESTMENT_EXPANSION_WATCH:"Theo dõi mở rộng đầu tư",
    CYCLICAL_OR_WORKING_CAPITAL_WATCH:"Theo dõi chu kỳ hoặc vốn lưu động",
    UNRESOLVED_EVIDENCE_OR_NON_COMPARABLE:"Bằng chứng chưa đủ hoặc không thể so sánh",
    OPERATING_CASH_SUPPORTED_BASELINE:"Nền tảng có dòng tiền kinh doanh hỗ trợ"
  };
  function trap(d) {
    const head = "<h3>Chẩn đoán Value Trap (mô tả, không dự báo)</h3>";
    if (!d) return head + "<p>Chưa có chẩn đoán Value Trap cho mã này.</p>";
    const items = (title, list) => "<div><strong>" + title + "</strong> " +
      (list && list.length ? list.map(esc).join(" · ") : none) + "</div>";
    return head + "<div data-value-trap><div><strong>Nhóm mô tả</strong> " + esc(bucketVi[d.diagnostic_bucket] || d.diagnostic_bucket) +
      " <small>(" + esc(d.diagnostic_bucket) + ")</small></div>" +
      (d.evidence_requirement ? "<div><strong>Bằng chứng còn cần</strong> " + esc(d.evidence_requirement) + "</div>" : "") +
      (d.incremental_return_evidence && Object.keys(d.incremental_return_evidence).length
        ? "<div><strong>Quan sát lợi suất vốn tăng thêm trên thẻ</strong> " + show(d.incremental_return_evidence) + "</div>" : "") +
      items("Tín hiệu quan sát", d.observed_signals) + items("Bằng chứng ngược chiều", d.counter_evidence) +
      items("Khoảng trống chưa giải quyết", d.unresolved_gaps) +
      fold("Giới hạn", (d.limitations || []).map(x => "<p>" + esc(x) + "</p>").join("") || none) +
      "<p><small>Mô tả nghiên cứu; không phải dự báo, điểm số hay khuyến nghị.</small></p></div>";
  }
  function dossier(r) {
    const v = r.valuation || {};
    const date = String(v.session || "—").replace(/^(\d{4})-(\d{2})-(\d{2})$/, "$3/$2/$1");
    const {parent_pat_cagr_longest,sales_cagr_longest,cfo_to_pat} = r.summary || {};
    const {parent_pb,consolidated_pb} = v.books || {};
    const {pe_roe,pe_margin,pe_eps} = v.windows?.full?.measures || {};
    return show(r.header) + "<p><small>Mục này là nghiên cứu doanh nghiệp dài hạn, tách biệt với các tín hiệu chiến thuật ngắn hạn.</small></p>" +
      "<p>Số tiền: tỷ VND (EPS: VND). Tỷ lệ hiển thị dạng %, bội số dạng lần. Dấu — biểu thị dữ liệu thiếu.</p>" +
      "<h3>Xu hướng theo năm tài chính</h3>" + history(r.years) +
      "<h3>Tăng trưởng và chất lượng dòng tiền</h3>" +
      show({parent_pat_cagr_longest,sales_cagr_longest,cfo_to_pat}) +
      fold("Các kỳ và năm bắt đầu",show(r.summary) + show(r.start_years)) +
      "<h3>Định giá · Phiên giá " + esc(date) + "</h3>" + valuationFacts(v) +
      show({parent_pb,consolidated_pb,pe_roe,pe_margin,pe_eps}) + researchGaps(v) +
      fold("Cơ sở và cửa sổ định giá",show(r.valuation)) +
      trap(r.value_trap_diagnostic) +
      "<h3>Điều kiện theo dõi đề xuất</h3>" + (r.conditions.map(condition).join("") || "Chưa có điều kiện.") +
      "<h3>Kiểm toán và giới hạn</h3><p>Nhãn của nhà cung cấp cần đối chiếu với báo cáo gốc.</p>" +
      show({audit_flags:r.audit_flags}) + r.audit_triggers.map(condition).join("") +
      fold("Bằng chứng và đối soát",show({audit_evidence:r.audit_evidence,reconciliation:r.reconciliation})) +
      (r.research_notes_vi.length ? "<h3>Ghi chú định tính</h3>" + r.research_notes_vi.map(n =>
        '<p style="white-space:pre-wrap">' + esc(n.text) + "<br>Nguồn · " + esc(n.source) + "</p>").join("") : "");
  }
  function start(data) {
    if (!local() || data?.publication_surface !== "LOCAL") return;
    const desk = Object.entries(data.groups).map(([group,tickers]) =>
      "<div><b>" + name(group) + "</b> " + (tickers.map(t =>
        '<a href="investment-workspace.html?ticker=' + encodeURIComponent(t) + '&amp;view=dossier">' +
        esc(t) + "</a>").join(" · ") || "—") + "</div>").join("");
    const wb = document.getElementById("wb-dossier");
    function render() {
      if (!local()) { root.hidden = true; return; }
      const t = wb?.querySelector("[data-dossier-ticker]")?.dataset.dossierTicker ||
        (new URLSearchParams(location.search).get("ticker") || "").toUpperCase();
      const r = Object.hasOwn(data.tickers,t) && data.tickers[t];
      root.style.overflowWrap = "anywhere";
      root.innerHTML = "<h2>Nghiên cứu doanh nghiệp (riêng tư) · " + esc(t) + "</h2>" +
        "<p>Nghiên cứu hồi cứu, có thể đã điều chỉnh. Không phải khuyến nghị đầu tư.</p>" +
        "<small>" + show(data.labels) + "</small><h3>Bàn nghiên cứu</h3>" + desk +
        (r ? dossier(r) + fold("Nguồn và mã SHA-256",show({card:data.sha256.cards[t],
          conditions:data.sha256.conditions, desk:data.sha256.desk, audit:data.audit_source,
          source_tier:data.condition_sources.source_tier, vintage:data.condition_sources.vintage}))
          : "<p>Chưa có dữ liệu nghiên cứu riêng cho mã này.</p>");
      root.hidden = false;
    }
    render();
    if (wb) new MutationObserver(render).observe(wb,{childList:true,subtree:true,attributes:true,
      attributeFilter:["data-dossier-ticker"]});
  }
  const script = document.createElement("script");
  script.src = "data/company_research.js";
  script.onload = () => start(window.STOCK_LOOKUP_COMPANY_RESEARCH);
  document.head.appendChild(script);
})();
"""
