"""Official HOSE titles, for the private LOCAL display only (NON_VOTING)."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re

from stocklookup_core.acquisition.artifact_io import atomic_write_file

ROUTE = "https://api.hsx.vn/n/api/v1/1/news/securitiesType/1"
DIRECTORY = Path("operations-review/hose-official-disclosures-v1")
ICT = timezone(timedelta(hours=7))
RIGHTS = "cổ tức & quyền"
INSIDER = r"người nội bộ|cổ đông lớn|thay đổi sở hữu|giao dịch.*(?:quyền mua|quyền đăng ký)|(?:đăng ký|kết quả|thông báo).*giao dịch (?:cp|cổ phiếu)"
MEETING = r"đhđcđ|đhcđ|đại hội đồng cổ đông|lấy ý kiến cổ đông"
PAYOUT = r"cổ tức|cp thưởng|cổ phiếu thưởng|quyền mua"
BRANCH = "chi nhánh/PGD & đăng ký kinh doanh"
RULES = (  # first match wins; order is part of the contract
    (BRANCH, r"\bpgd\b|phòng gd|phòng giao dịch|chi nhánh|văn phòng đại diện|địa điểm kinh doanh|đăng ký doanh nghiệp|địa chỉ"),
    ("chứng quyền có bảo đảm", r"chứng quyền có bảo đảm"),
    (RIGHTS, r"cổ tức|đkcc|đăng ký cuối cùng|thực hiện quyền|quyền mua|quyền nhận|\bcp thưởng\b|cổ phiếu thưởng"),
    ("phát hành/chào bán/thay đổi số lượng CP", r"phát hành|chào bán|số lượng (?:cp|cổ phiếu)|niêm yết bổ sung|vốn điều lệ|cổ phiếu quỹ|thay đổi (?:đăng ký )?niêm yết"),
    ("giao dịch người nội bộ & cổ đông lớn", INSIDER),
    ("kết quả kinh doanh/BCTC/giải trình", r"kết quả kinh doanh|bctc|báo cáo tài chính|giải trình|lợi nhuận"),
    ("ĐHĐCĐ", MEETING + r"|lấy ý kiến.*\bbt\b"),
    ("nhân sự", r"bổ nhiệm|miễn nhiệm|từ nhiệm|nhân sự|thay đổi.*(?:giám đốc|kế toán trưởng|người đại diện|người được ủy quyền)"),
    ("vay/thế chấp/bảo lãnh/giao dịch bên liên quan", r"vay|tín dụng|thế chấp|bảo lãnh|bên liên quan|(?:người|bên) có liên quan|chấp thuận.*giao dịch|thông qua.*giao dịch|hợp đồng, giao dịch|trái phiếu"),
    ("pháp lý/thuế/xử phạt/kiểm soát", r"thuế|xử phạt|kiểm soát|cảnh báo|giấy phép|đăng ký doanh nghiệp|đình chỉ|vi phạm|điều lệ|hạn chế giao dịch|thu hồi"),
)


def posted_time(epoch):
    if type(epoch) is not int:
        raise ValueError("invalid postedDate")
    return datetime.fromtimestamp(epoch, timezone.utc).replace(tzinfo=ICT)


def classify(title):
    title = title.casefold()
    for category, pattern in RULES:
        if category == RIGHTS and (re.search(INSIDER, title)
                                   or (re.search(MEETING, title) and not re.search(PAYOUT, title))):
            continue  # insider trades in rights, or a record date for a meeting only
        if re.search(pattern, title):
            return category
    return "khác"


def validate(snapshot):
    if snapshot["source"] != ROUTE or snapshot["schema"] != 1:
        raise ValueError("invalid snapshot source/schema")
    as_of = datetime.fromisoformat(snapshot["as_of"])
    if as_of.utcoffset() != timedelta(hours=7):
        raise ValueError("invalid as_of timezone")
    rows = snapshot["items"]
    if not isinstance(rows, list) or not rows or snapshot["total_count"] != len(rows):
        raise ValueError("empty or truncated snapshot")
    ids = set()
    for row in rows:
        if type(row["id"]) is not int or row["id"] <= 0 or row["id"] in ids:
            raise ValueError("invalid or duplicate id")
        ids.add(row["id"])
        if not isinstance(row["title"], str) or not row["title"].strip():
            raise ValueError("invalid title")
        if posted_time(row["postedDate"]) > as_of:
            raise ValueError("publication after snapshot as_of")
    return snapshot


def load_snapshot(retained_root):
    try:
        directory = Path(retained_root) / DIRECTORY
        digest = (directory / "ACTIVE").read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid ACTIVE hash")
        raw = (directory / (digest + ".json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("snapshot hash mismatch")
        return {"status": "READY", "snapshot": validate(json.loads(raw))}
    except Exception as exc:
        return {"status": "UNAVAILABLE", "reason": str(exc)}


def project(retained_root, session, held, watched):
    result = load_snapshot(retained_root)
    result.update(authority="NON_VOTING", publication_surface="LOCAL")
    if result["status"] != "READY":
        return result
    snapshot = result.pop("snapshot")
    day = date.fromisoformat(session)
    as_of = datetime.fromisoformat(snapshot["as_of"])
    age = (day - as_of.date()).days
    # A snapshot newer than the session stays usable: later items are dropped below (days < 0).
    result.update(as_of=snapshot["as_of"], age_days=max(age, 0), stale=age > 0)
    focus, market = [], []
    for row in snapshot["items"]:
        match = re.match(r"^([A-Z0-9]+):\s", row["title"])
        if not match:
            continue
        ticker = match[1]
        time = posted_time(row["postedDate"])
        days = (day - time.date()).days
        category = classify(row["title"])
        item = dict(ticker=ticker, time=time.isoformat(), title=row["title"], category=category, routine=category == BRANCH,
                    badge="Đang nắm giữ" if ticker in held else "Theo dõi" if ticker in watched else "",
                    url=f"https://www.hsx.vn/vi/tin-tuc/x/{row['id']}")
        if 0 <= days < 30 and item["badge"]:
            focus.append(item)
        if 0 <= days < 10 and category == RIGHTS:
            market.append(item)
    focus.sort(key=lambda r: (r["ticker"] in held, r["time"]), reverse=True)
    market.sort(key=lambda r: r["time"], reverse=True)
    counts = Counter(r["category"] for r in focus)
    result.update(focus=focus, market_rights=market,
                  category_counts={category: counts[category] for category in [*(c for c, _ in RULES), "khác"]})
    return result


JS = r'''(function () {
  const info = window.STOCK_LOOKUP_BUILD_INFO;
  const data = window.HOSE_OFFICIAL_DISCLOSURES;
  const panel = document.getElementById("hose-disclosures");
  if (!panel || !info || info.publication_surface !== "LOCAL" || !data) return;
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const cap = v => String(v).charAt(0).toUpperCase() + String(v).slice(1);
  const when = v => { const m = /^(\d{4})-(\d\d)-(\d\d)T(\d\d:\d\d)/.exec(v || ""); return m ? `${m[3]}/${m[2]} ${m[4]}` : String(v ?? ""); };
  const row = r => `<li>${esc(when(r.time))} · <strong>${esc(r.ticker)}</strong>${r.badge ? ` <span class="badge-soft">${esc(r.badge)}</span>` : ""} ${String(r.category).toLowerCase() === "khác" ? "" : ` · ${esc(cap(r.category))}`} · ${esc(String(r.title).replace(/^[A-Z0-9]+:\s*/, ""))} <a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">hsx.vn ↗</a></li>`;
  const list = rows => `<ul>${rows.slice(0,5).map(row).join("")}</ul>` + (rows.length > 5 ? `<details><summary>${rows.length-5} công bố khác</summary><ul>${rows.slice(5).map(row).join("")}</ul></details>` : "");
  const routine = rows => rows.length ? `<details><summary>${rows.length} tin chi nhánh, phòng giao dịch, đăng ký kinh doanh</summary><ul>${rows.map(row).join("")}</ul></details>` : "";
  panel.hidden = false;
  panel.querySelector('.card-body').innerHTML = data.status !== 'READY' ? `Không có dữ liệu: ${esc(data.reason)}` :
    `<p>Nguồn: hsx.vn, lấy lúc ${esc(when(data.as_of))}. Phân loại theo tiêu đề; mở liên kết để đọc văn bản gốc.${data.stale ? ` <strong>Dữ liệu cũ hơn phiên ${esc(data.age_days)} ngày.</strong>` : ''}</p>` +
    `<details><summary>${esc(Object.values(data.category_counts).reduce((a,b) => a + b, 0))} công bố, xem số lượng theo loại</summary><p>${Object.entries(data.category_counts).filter(([,v]) => v > 0).map(([k,v]) => `${esc(cap(k))}: ${esc(v)}`).join(' · ')}</p></details>` +
    '<h3 class="h6">Danh mục và theo dõi (30 ngày)</h3>' + list(data.focus.filter(r => !r.routine)) + routine(data.focus.filter(r => r.routine)) + '<h3 class="h6">Cổ tức &amp; quyền toàn thị trường (10 ngày)</h3>' + list(data.market_rights);
})();'''


def mount_hose_disclosures(output_dir, retained_root, session, held, watched):
    page = output_dir / "dashboard.html"
    original = page.read_text(encoding="utf-8")
    anchor = original.find('id="private-owner-holdings-section"')
    end = original.find('</section>', anchor) if anchor >= 0 else -1
    if end < 0:
        return False
    data = project(retained_root, session, held, watched)
    atomic_write_file(output_dir / "data/private_hose_disclosures.js", ("window.HOSE_OFFICIAL_DISCLOSURES = " + json.dumps(data, ensure_ascii=False) + ";\n").encode("utf-8"))
    atomic_write_file(output_dir / "assets/js/private-hose-disclosures.js", JS.encode("utf-8"))
    if 'id="hose-disclosures"' not in original:
        end += len('</section>')
        section = '<section class="card mb-4" id="hose-disclosures" hidden><div class="card-header"><h2 class="h5">Công bố thông tin HOSE</h2></div><div class="card-body"></div></section>'
        updated = original[:end] + section + original[end:]
        updated = updated.replace('</body>', '<script src="data/private_hose_disclosures.js" defer></script><script src="assets/js/private-hose-disclosures.js" defer></script></body>', 1)
        atomic_write_file(page, updated.encode("utf-8"))
    return True
