"""Private LOCAL operating context. All workbook observations are NON_VOTING."""
from collections import Counter
from calendar import monthrange
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

from stocklookup_core.acquisition.artifact_io import atomic_write_file

DIRECTORY = Path("operations-review/operating-context-v1")
FACT_COLUMNS = ("record_id entity_scope metric period period_basis value unit yoy_pct_reported "
                "mom_pct_reported source_status published_date observed_date source_id source_url "
                "locator limitation admission_status").split()
SOURCE_COLUMNS = "source_id publisher published_date source_url description".split()
EVENT_COLUMNS = ("event_id scope ticker event_type date date_status title_vi why_it_matters_vi "
                 "source_url published_date observed_date limitation").split()
HELD_SOURCES = {
    r"B29-PNJ-DEC-LEAD": "Indexed interview; original not opened",
    r"HNX-.*-INDEX": "Index only; original not opened",
    r"WGC-.*": "Redistribution rights not cleared",
    r"VIS-.*": "Redistribution rights not cleared",
    r"AU-DISR-.*": "Redistribution rights not cleared",
}


HELD_POINTS = {}
UNIT_SYNONYMS = {"VND/kWh": "VND_per_kWh", "thousand_tonnes": "thousand_metric_tonnes"}


def point_reason(row):
    reason = HELD_POINTS.get((row.get("series_id"), row.get("period")))
    if row.get("series_id") in ("FPT_NEW_CONTRACTS_Q", "GMD_PORT_TEU_Q") and "conflict" in (row.get("limitation") or "").lower():
        return row["limitation"]
    return reason


def held_reason(source_id):
    return next((reason for pattern, reason in HELD_SOURCES.items()
                 if source_id and re.fullmatch(pattern, source_id)), None)


def safe_url(value):
    try:
        parsed = urlsplit(value)
        return value if parsed.scheme in ("http", "https") and parsed.hostname and not any(
            c.isspace() or ord(c) < 32 or c == "\\" for c in value) else ""
    except (TypeError, ValueError):
        return ""


def iso(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("invalid ISO date")
    return value


def date_bounds(value):
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}", value):
        start = date.fromisoformat(value + "-01")
        return start.isoformat(), start.replace(day=monthrange(start.year, start.month)[1]).isoformat()
    return iso(value), iso(value)


def event_bounds(value):
    parts = value.split("/")
    if len(parts) > 2:
        raise ValueError("invalid event range")
    start, end = date_bounds(parts[0])[0], date_bounds(parts[-1])[1]
    if start > end:
        raise ValueError("reversed event range")
    return start, end


def check_rows(rows, columns, identity, numeric=(), optional=()):
    if not isinstance(rows, list):
        raise ValueError("invalid rows")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not set(columns).issubset(row):
            raise ValueError("missing columns")
        gap = "series_id" in columns and row["value"] in (None, "")
        if gap and (not row["limitation"] or row["admission_status"] != "MISSING_NOT_ADMISSIBLE"):
            raise ValueError("series gap requires limitation and missing status")
        for key in columns:
            value = row[key]
            if gap and key in ("value", "published_date", "source_id", "source_url") and value in (None, ""):
                continue
            if key in optional and value in ("", None):
                continue
            if key in numeric:
                if type(value) not in (float, int) or not math.isfinite(value):
                    raise ValueError(f"invalid number: {key}")
            elif not isinstance(value, str) or (not value.strip() and key not in optional):
                raise ValueError(f"invalid text: {key}")
        if row[identity] in ids:
            raise ValueError(f"duplicate {identity}: {row[identity]}")
        ids.add(row[identity])
        for key in ("published_date", "observed_date", "date"):
            if key in columns:
                if gap and key == "published_date" and not row[key]:
                    continue
                if key == "date":
                    event_bounds(row[key])
                elif key == "published_date":
                    if row[key] != "UNKNOWN":
                        date_bounds(row[key])
                else:
                    iso(row[key])
        if "observed_date" in columns and row["published_date"] not in (None, "", "UNKNOWN") and date_bounds(row["published_date"])[1] > row["observed_date"]:
            raise ValueError("publication after observation")


def held_counts(snapshot):
    counts = Counter(row["source_id"] for key in ("facts", "series")
                     for row in snapshot.get(key, []) if held_reason(row["source_id"]))
    counts.update(f"{row['series_id']}|{row['period']}" for row in snapshot.get("series", [])
                  if point_reason(row) and not held_reason(row["source_id"]))
    return dict(counts)


def validate(snapshot):
    if snapshot["schema"] != 1 or not re.fullmatch("[a-f0-9]{64}", snapshot["input_sha256"]):
        raise ValueError("invalid schema or input hash")
    check_rows(snapshot["sources"], SOURCE_COLUMNS, "source_id", optional=("description",))
    source_ids = {row["source_id"] for row in snapshot["sources"]}
    for key in ("facts", "series"):
        if key not in snapshot and key == "series":
            continue
        columns = FACT_COLUMNS + (["series_id"] if key == "series" else [])
        check_rows(snapshot[key], columns, "record_id",
                   numeric=("value", "yoy_pct_reported", "mom_pct_reported"),
                   optional=("yoy_pct_reported", "mom_pct_reported", "limitation", "locator"))
        if any(row["source_id"] not in source_ids for row in snapshot[key]
               if row["source_id"] or key == "facts" or row["value"] not in (None, "")):
            raise ValueError("unresolved source_id")
    facts = {row["record_id"]: row for row in snapshot["facts"]}
    slots = set()
    for row in snapshot.get("series", []):
        slot = (row["series_id"], row["period"])
        if slot in slots:
            raise ValueError("duplicate series slot")
        slots.add(slot)
        prior = facts.get(row["record_id"])
        if prior and any(prior[k] != row[k] for k in FACT_COLUMNS):
            raise ValueError("conflicting series record_id")
    if "events" in snapshot:
        check_rows(snapshot["events"], EVENT_COLUMNS, "event_id", optional=("limitation", "ticker"))
    if snapshot["held_counts"] != held_counts(snapshot):
        raise ValueError("held counts mismatch")
    return snapshot


def publish(root, snapshot):
    snapshot["held_counts"] = held_counts(snapshot)
    validate(snapshot)
    raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    directory = Path(root) / DIRECTORY
    target = directory / (digest + ".json")
    if target.exists():
        if target.read_bytes() != raw:
            raise ValueError("existing immutable snapshot differs")
    else:
        atomic_write_file(target, raw)
    atomic_write_file(directory / "ACTIVE", (digest + "\n").encode("ascii"))
    return digest


def load_snapshot(root):
    try:
        directory = Path(root) / DIRECTORY
        digest = (directory / "ACTIVE").read_text(encoding="ascii").strip()
        if not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("invalid ACTIVE hash")
        raw = (directory / (digest + ".json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("snapshot hash mismatch")
        return {"status": "READY", "snapshot": validate(json.loads(raw))}
    except Exception as exc:
        return {"status": "UNAVAILABLE", "reason": str(exc)}


OWN = {
    "PNJ": ("PNJ", "PNJ"),
    "FPT global IT": ("FPT", "CNTT toàn cầu"),
    "GMD port system": ("GMD", "Hệ thống cảng"),
    "PVD": ("PVD", "PVD"),
    "HPG_GROUP": ("HPG", "Tập đoàn Hòa Phát"),
    "HPG_POSCO_VN": ("HPG", "HPG – POSCO Việt Nam"),
    "POW_REPORTED_TOTAL": ("POW", "Tổng theo báo cáo POW"),
    "POW_CA_MAU_1_2": ("POW", "Cà Mau 1–2"),
    "POW_NHON_TRACH_1": ("POW", "Nhơn Trạch 1"),
    "POW_NHON_TRACH_2": ("POW", "Nhơn Trạch 2"),
    "POW_NHON_TRACH_3_4": ("POW", "Nhơn Trạch 3–4"),
    "POW_HUA_NA": ("POW", "Hủa Na"),
    "POW_DAKDRINH": ("POW", "Đakđrinh"),
    "POW_VUNG_ANG_1": ("POW", "Vũng Áng 1"),
    "POW_NLTT": ("POW", "Năng lượng tái tạo"),
    "POW_NAM_NON": ("POW", "Nậm Nơn"),
    "FPT_GLOBAL_IT": ("FPT", "CNTT toàn cầu"),
    "FPT_DX_REPORTED_SCOPE": ("FPT", "Chuyển đổi số theo báo cáo"),
    "FPT_JAPAN_IT": ("FPT", "CNTT Nhật Bản"),
    "FPT_TECHNOLOGY": ("FPT", "Khối công nghệ"),
    "PVD_FLEET": ("PVD", "Đội giàn PVD"),
    "PVD_OFFSHORE_FLEET": ("PVD", "Giàn ngoài khơi PVD"),
    "PVD_MALAYSIA": ("PVD", "Malaysia"),
    "PVD_INDONESIA": ("PVD", "Indonesia"),
    "PVD_VIETNAM": ("PVD", "Việt Nam"),
    "GMD_PORT_SYSTEM": ("GMD", "Hệ thống cảng GMD"),
    "GMD_PORT_NORTH": ("GMD", "Cảng miền Bắc GMD"),
    "GMD_PORT_CENTRAL": ("GMD", "Cảng miền Trung GMD"),
    "GMD_PORT_SOUTH": ("GMD", "Cảng miền Nam GMD"),
}
INDUSTRY = {
    "VN electricity market": (("POW",), "Thị trường điện Việt Nam"),
    "WORLDSTEEL_70_REPORTING": (("HPG",), "Thép thế giới (70 nước báo cáo)"),
    "IRON_ORE_62FE": (("HPG",), "Quặng sắt 62% Fe"),
    "HPG_REPORTED_HCC_MARKET": (("HPG",), "Than luyện cốc theo HPG"),
    "AU_HARD_COKING_COAL_EAST_COAST_FOB": (("HPG",), "Than luyện cốc Úc FOB"),
    "VN_POWER_MARKET": (("POW",), "Thị trường điện Việt Nam"),
    "VN_POWER_SYSTEM": (("POW",), "Hệ thống điện Việt Nam"),
    "COAL_AU_THERMAL": (("POW",), "Than nhiệt Úc"),
    "JAPAN_LNG": (("POW",), "LNG Nhật Bản"),
    "BRENT_CRUDE": (("PVD",), "Dầu Brent"),
    "GLOBAL_FAO_SUGAR": (("QNS",), "Đường thế giới FAO"),
    "GLOBAL_FAO_DAIRY": (("VNM",), "Sữa thế giới FAO"),
    "VN_PANGASIUS": (("PAN",), "Cá tra Việt Nam"),
    "VN_SHRIMP": (("PAN",), "Tôm Việt Nam"),
    "VN_SEAFOOD": (("PAN",), "Thủy sản Việt Nam"),
    "VN_PANGASIUS_TO_CHINA": (("PAN",), "Cá tra sang Trung Quốc"),
    "VN_PANGASIUS_TO_US": (("PAN",), "Cá tra sang Mỹ"),
    "VN_PANGASIUS_TO_BRAZIL": (("PAN",), "Cá tra sang Brazil"),
    "VN_BANKING_SYSTEM": (("EVF",), "Hệ thống ngân hàng Việt Nam"),
}
METRICS = {
    "FMP_AVG": "Giá thị trường điện bình quân FMP",
    "GLOBAL_IT_REVENUE": "Doanh thu CNTT toàn cầu", "NEW_CONTRACT_SIGNED_VALUE": "Giá trị hợp đồng mới",
    "CONTAINER_THROUGHPUT": "Sản lượng container", "OWNED_OPERATING_JACKUP_AVG": "Số giàn tự nâng sở hữu bình quân",
    "LEASED_OPERATING_RIG_AVG": "Số giàn thuê bình quân", "JACKUP_AVG_DAYRATE_STRICT_LOWER_BOUND": "Giá thuê giàn (cận dưới)",
    "TAD_UTILIZATION": "Hiệu suất giàn tiếp trợ", "JACKUP_TECHNICAL_OPERATING_EFFICIENCY": "Hiệu suất kỹ thuật",
    "JACKUP_DAYRATE_YOY_REPORTED": "Tăng trưởng giá thuê giàn", "WORK_HOURS_STRICT_LOWER_BOUND": "Giờ làm việc (cận dưới)",
    "RIG_GROUP_WORK_HOURS_YOY": "Tăng trưởng giờ làm việc",
    "CASH_DEPOSITS_SEPARATE": "Tiền và tiền gửi riêng lẻ", "DIAMOND_INVENTORY_SHARE": "Tỷ trọng tồn kho kim cương",
    "BUYBACK_POLICY_ACCUMULATED_SCOPE": "Doanh số thuộc chính sách mua lại (không phải tiền phải trả)",
    "BUYBACK_LOSS_PROVISION_REVIEWED": "Dự phòng theo trình bày H1 soát xét",
    "BUYBACK_LOSS_PROVISION_ESTIMATE": "Dự phòng dự kiến (chưa kiểm toán)",
    "FUNDING_REQUIREMENT": "Nhu cầu vốn (chưa huy động)", "MONTHLY_OPERATING_FUNDING_NEED": "Nhu cầu vốn vận hành tháng",
    "RETAIL_REVENUE_YOY": "Tăng trưởng doanh thu bán lẻ", "RETAIL_REVENUE_SHARE": "Tỷ trọng doanh thu bán lẻ",
    "STORE_NETWORK_TOTAL": "Số điểm bán", "STORE_OPENINGS": "Mở mới", "STORE_CLOSURES": "Đóng cửa", "GROSS_MARGIN": "Biên lợi nhuận gộp",
    "generation": "Sản lượng điện", "generation_plan": "Kế hoạch sản lượng điện",
    "market_generation": "Sản lượng điện thị trường", "market_contract_Qc": "Sản lượng hợp đồng Qc",
    "market_electricity_revenue": "Doanh thu điện thị trường ước tính",
    "operating_revenue_estimate": "Doanh thu vận hành ước tính",
    "crude_steel_produced": "Sản lượng thép thô", "crude_steel_production": "Sản lượng thép thô",
    "core_steel_sales": "Tiêu thụ thép chính", "HRC_sales": "Tiêu thụ HRC",
    "billet_sales": "Tiêu thụ phôi thép", "construction_and_quality_wire_sales": "Tiêu thụ thép xây dựng và dây thép chất lượng",
    "steel_pipe_sales": "Tiêu thụ ống thép", "steel_coated_sales": "Tiêu thụ tôn mạ",
    "prestressed_steel_sales": "Tiêu thụ thép dự ứng lực", "hrc_sales_domestic": "Tiêu thụ HRC nội địa",
    "hrc_sales_export": "Xuất khẩu HRC", "hrc_supply_mou_volume": "Khối lượng HRC theo biên bản ghi nhớ",
    "revenues": "Doanh thu", "revenue": "Doanh thu", "new_contract_value": "Giá trị hợp đồng mới",
    "digital_transformation_revenue": "Doanh thu chuyển đổi số",
    "AI_and_data_analytics_revenue": "Doanh thu AI và phân tích dữ liệu",
    "large_project_wins_gt_10M_USD": "Số dự án thắng thầu trên 10 triệu USD",
    "revenue_growth_JPY": "Tăng trưởng doanh thu tính bằng JPY", "headcount": "Số nhân viên",
    "technical_operating_efficiency_lower_bound": "Hiệu suất kỹ thuật",
    "market_day_rate_approx": "Giá thuê giàn tham khảo", "benchmark_price": "Giá tham chiếu",
    "price_index": "Chỉ số giá", "price_index_change_mom": "Thay đổi chỉ số giá so tháng trước",
    "export_value": "Giá trị xuất khẩu", "export_growth_yoy": "Tăng trưởng xuất khẩu cùng kỳ",
    "FMP_average": "Giá thị trường điện bình quân FMP", "container_throughput": "Sản lượng container",
    "cargo_throughput": "Sản lượng hàng hóa", "port_throughput": "Sản lượng qua cảng",
    "market_share_reported": "Thị phần theo báo cáo", "container_throughput_share": "Thị phần container",
    "credit_growth_YTD": "Tăng trưởng tín dụng từ đầu năm", "credit_growth_YOY": "Tăng trưởng tín dụng cùng kỳ",
    "credit_outstanding": "Dư nợ tín dụng", "deposit_growth_YTD": "Tăng trưởng tiền gửi từ đầu năm",
    "deposit_balance": "Số dư tiền gửi", "new_deposit_average_rate": "Lãi suất tiền gửi mới bình quân",
    "operated_jackups_including_leased": "Số giàn tự nâng vận hành (gồm thuê)",
    "owned_operating_jackups": "Số giàn tự nâng sở hữu đang vận hành",
    "owned_tender_assisted_rigs": "Số giàn tiếp trợ sở hữu",
}
UNITS = {
    "locations": "điểm", "VND_billion_per_month": "tỷ đồng/tháng", "hours": "giờ",
    "million_kWh": "triệu kWh", "billion_kWh": "tỷ kWh", "VND_billion": "tỷ đồng",
    "VND_trillion": "nghìn tỷ đồng", "VND_per_kWh": "đồng/kWh", "million_tonnes": "triệu tấn",
    "million_metric_tonnes": "triệu tấn", "thousand_metric_tonnes": "nghìn tấn",
    "metric_tonnes": "tấn", "tonnes": "tấn", "percent": "%", "percentage_points": "điểm %",
    "percent_per_year": "%/năm", "USD_per_metric_tonne": "USD/tấn",
    "USD_per_dry_metric_tonne": "USD/tấn khô", "USD_per_barrel": "USD/thùng",
    "USD_per_MMBtu": "USD/MMBtu", "USD_per_day": "USD/ngày", "USD_million": "triệu USD",
    "USD_billion": "tỷ USD", "index_points_2014_2016_100": "điểm (2014–2016 = 100)",
    "index_points": "điểm", "projects": "dự án", "employees": "người", "rigs": "giàn",
    "TEU": "TEU", "million_TEU": "triệu TEU",
}
BASES = {"AS_OF_DATE": "tại ngày", "FY_ESTIMATE": "ước tính năm", "FY_PLAN": "kế hoạch năm", "TWO_MONTH": "hai tháng", "HALF_YEAR": "nửa năm","MONTH": "tháng", "MONTH_AVERAGE": "bình quân tháng", "YTD": "lũy kế",
         "QUARTER": "quý", "QUARTER_AVERAGE": "bình quân quý", "AS_OF": "tại ngày",
         "MONTH_END": "cuối tháng", "AS_OF_MONTH": "tại tháng", "PRE_CLOSE_H1": "ước trước khi hết kỳ",
         "MONTH_COMPARATIVE": "so sánh tháng", "FY_AVERAGE": "bình quân năm",
         "FY": "năm", "YEAR": "năm", "YEAR_AVERAGE": "bình quân năm",
         "MULTI_YEAR_PLAN": "kế hoạch nhiều năm", "YTD_AS_OF": "lũy kế đến", "YEAR_PLAN": "kế hoạch năm"}


def period_label(row):
    period = row["period"]
    basis = BASES.get(row["period_basis"])
    if not basis:
        return None
    match = re.fullmatch(r"(\d{4})-01/(\d{2})", period)
    if match:
        return f"{basis} 01–{match[2]}/{match[1]}"
    match = re.fullmatch(r"(\d{4})-(\d{2})", period)
    if match:
        return f"{basis} {match[2]}/{match[1]}"
    return f"{basis} {period}"


def period_key(row):
    period = row["period"]
    match = re.fullmatch(r"(\d{4})-01/(\d{2})", period)
    if match:
        return f"{match[1]}-{match[2]}-31"
    match = re.fullmatch(r"(\d{4})-Q([1-4])", period)
    if match:
        return f"{match[1]}-{int(match[2])*3:02}-31"
    match = re.fullmatch(r"(\d{4})-(\d{2})", period)
    if match:
        return f"{match[1]}-{match[2]}-31"
    return period


def number(value):
    return format(value, ",.10g").replace(",", "_").replace(".", ",").replace("_", ".")


def visible(row, session):
    return bool(row["published_date"] not in (None, "", "UNKNOWN") and date_bounds(row["published_date"])[1] <= session and row["observed_date"] <= session)


def status_label(status):
    if "UNVERIFIED" in status or "CONFLICT" in status:
        return "Cần kiểm tra thêm"
    if "LOWER_BOUND" in status:
        return "ít nhất"
    if "ESTIMATE" in status or "APPROX" in status or "PROVISIONAL" in status:
        return "Ước tính/sơ bộ"
    if "PLAN" in status or "FORECAST" in status:
        return "Kế hoạch/dự báo"
    if "COMMENTARY" in status:
        return "Nhận định thị trường từ nguồn"
    return ""


HEADLINE_ORDER = {
    "HPG": ("core_steel_sales", "HRC_sales", "construction_and_quality_wire_sales", "crude_steel_produced", "billet_sales", "steel_pipe_sales", "steel_coated_sales", "prestressed_steel_sales", "hrc_supply_mou_volume"),
    "POW": ("generation", "operating_revenue_estimate", "market_generation", "market_contract_Qc", "market_electricity_revenue", "generation_plan"),
    "FPT": ("revenues", "revenue", "new_contract_value", "digital_transformation_revenue", "AI_and_data_analytics_revenue", "revenue_growth_JPY", "large_project_wins_gt_10M_USD", "headcount"),
    "PVD": ("technical_operating_efficiency_lower_bound", "market_day_rate_approx", "benchmark_price"),
    "PAN": ("export_value", "export_growth_yoy"),
    "QNS": ("price_index", "price_index_change_mom"),
    "VNM": ("price_index", "price_index_change_mom"),
    "SSI": (),  # No admitted metrics.
    "EVF": ("credit_growth_YTD", "credit_growth_YOY", "new_deposit_average_rate"),
}

LIMITATION_VI = {
    "Thông báo cũ; cần rà cập nhật, không cộng lần nữa vào số cổ phiếu niêm yết; không suy áp lực bán.": "Thông báo cũ; cần rà cập nhật, không cộng lần nữa vào số cổ phiếu niêm yết; không suy áp lực bán.",
    "Chốt quyền 18/12 đã qua; địa điểm thông báo sau, chưa coi nghị quyết đã thông qua.": "Chốt quyền 18/12 đã qua; địa điểm thông báo sau, chưa coi nghị quyết đã thông qua.",
    "Thông báo lịch, không chứng minh HOSE master đã xác nhận từng mã; loại UPCoM.": "Thông báo lịch, không chứng minh HOSE master đã xác nhận từng mã; loại UPCoM.",
    "Chưa có ngày và danh sách kết quả chính thức; không dự đoán thành phần.": "Chưa có ngày và danh sách kết quả chính thức; không dự đoán thành phần.",
    "Lịch thanh toán, không thay thế lịch giao dịch của sàn.": "Lịch thanh toán, không thay thế lịch giao dịch của sàn.",
    "QĐ 802; ngày văn bản, đăng PDF tháng 12; số liệu chưa phát hành.": "QĐ 802; ngày văn bản, đăng PDF tháng 12; số liệu chưa phát hành.",
    "Ngày lịch Mỹ; lịch tentative có thể đổi; không dự đoán lãi suất.": "Ngày lịch Mỹ; lịch dự kiến có thể đổi; không dự đoán lãi suất.",
    "Lịch ban hành; chưa phải dữ liệu thực.": "Lịch ban hành; chưa phải dữ liệu thực.",
    "Hai đầu mút được công bố; không suy ra lịch giao dịch từng mã.": "Hai đầu mút được công bố; không suy ra lịch giao dịch từng mã.",
    "Any origin fines 62% Fe spot CFR China, dry tonne; not wet tonne or HPG actual cost": "Quặng 62% Fe giao ngay CFR Trung Quốc, tấn khô; không phải chi phí HPG.",
    "Before VAT, resource taxes/fees; excludes outside-market; not audited BCTC": "Chưa gồm VAT, thuế phí tài nguyên và ngoài thị trường; chưa kiểm toán.",
    "Company market commentary not actual purchase price; benchmark grade/location not specified; date from issuer index.": "Nhận định thị trường; chưa rõ chuẩn giá và địa điểm, không phải giá mua thực tế.",
    "Country production, not sales, consumption, prices or company market share": "Sản lượng quốc gia; không suy ra tiêu thụ, giá hay thị phần.",
    "End-month headcount not average FTE; do not divide YTD revenue to claim labor productivity.": "Nhân sự cuối tháng; không dùng tính năng suất lao động lũy kế.",
    "FOB Newcastle 6000 kcal/kg thermal futures; not coking coal or actual landed price": "Than nhiệt kỳ hạn FOB Newcastle 6000 kcal/kg; không phải giá nhập thực tế hay than luyện cốc.",
    "Full market price; not contract tariff nor margin": "Giá thị trường toàn phần, không phải giá hợp đồng hay biên lợi nhuận.",
    "Issuer period update, not audited; preserve published vintage. Count, not revenue or contract value.": "Chưa kiểm toán; chỉ là số dự án.",
    "JPY growth separate; this is VND revenue.": "Doanh thu bằng VND; tăng trưởng JPY tính riêng.",
    "JPY-denominated YoY growth, not VND growth or exchange rate.": "Tăng trưởng cùng kỳ bằng JPY, không phải VND hay tỷ giá.",
    "Japan LNG CIF import benchmark; most recent two months estimates; not Vietnam landed cost": "Giá LNG CIF Nhật Bản; hai tháng gần nhất là ước tính, không phải giá nhập Việt Nam.",
    "Later VASEP-TRA reports 13%; separate vintage": "Bản VASEP-TRA sau đó báo 13%; khác lần công bố.",
    "Separate from p2 total generation; excludes off-market": "Tách riêng tổng sản lượng trang 2; chưa gồm ngoài thị trường.",
    "UK Brent 38° API; not gas input contract or netback": "Brent Anh 38° API; không phải giá hợp đồng khí hay giá thực thu.",
    "HPG IR one vintage; HL checked 9M arithmetic. Not crude steel production.": "Cùng bản IR HPG, đã kiểm tra phép cộng 9 tháng; không phải thép thô.",
    "Domestic+export printed labels, not independent total; HPG IR one vintage; HL checked 9M arithmetic. Not crude steel production.": "Tổng nhãn nội địa và xuất khẩu cùng bản IR, đã kiểm tra phép cộng 9 tháng; không phải thép thô.",
    "Domestic+export printed labels, not independent total; HPG IR one vintage; Q3 2026 total 1338kt vs >1.3m press release, 9M 4077kt vs >4m; screenshot not available. Not crude steel production.": "Cộng nhãn nội địa và xuất khẩu cùng bản IR; quý 3 và 9 tháng phù hợp mức công bố, thiếu ảnh đối chiếu; không phải thép thô.",
    "Sum LEGACY_GAS fixed scope; excludes off-market volume. Not consolidated actual; no difference YTD.": "Tổng nhóm nhà máy cố định; không gồm ngoài thị trường, không phải số hợp nhất; không lấy chênh lệch lũy kế.",
    "Sum COAL_VA1 fixed scope; excludes off-market volume. Not consolidated actual; no difference YTD.": "Tổng nhóm nhà máy cố định; không gồm ngoài thị trường, không phải số hợp nhất; không lấy chênh lệch lũy kế.",
    "Sum LEGACY_GAS fixed scope; CM table 388 vs prose 393, table estimate retained; excludes off-market volume. Not consolidated actual; no difference YTD.": "Tổng nhóm nhà máy cố định; không gồm ngoài thị trường, không phải số hợp nhất; không lấy chênh lệch lũy kế. Cà Mau: bảng 388, văn bản 393; giữ ước tính trong bảng.",
    "Sum HYDRO_HN_DK fixed scope; excludes off-market volume. Not consolidated actual; no difference YTD.": "Tổng nhóm nhà máy cố định; không gồm ngoài thị trường, không phải số hợp nhất; không lấy chênh lệch lũy kế.",

    "70 reporting countries, not exhaustive world": "Chỉ gồm 70 nước báo cáo.",
    "IR operating data; no consolidated BCTC or PAT inference": "Số liệu IR; không suy ra BCTC hợp nhất hay lợi nhuận sau thuế.",
    "Industry data, not issuer revenue; compiled data": "Số liệu tổng hợp ngành, không phải doanh thu công ty.",
    "Issuer period update, not audited; preserve published vintage.": "Cập nhật của công ty, chưa kiểm toán.",
    "Plant scope; not parent attribution": "Phạm vi nhà máy; không quy toàn bộ cho công ty mẹ.",
    "Rounded plant-level plan": "Kế hoạch nhà máy đã làm tròn.",
    "Not total dispatch": "Không phải tổng sản lượng huy động.",
    "Source missing": "Thiếu nguồn.",
    "Approximate rent level; not verified realized blended rate or contract-by-contract.": "Giá thuê tham khảo, chưa xác minh giá thực tế.",
    "Published June23 before period close; technical uptime not revenue days.": "Công bố 23/6 trước hết kỳ; hiệu suất kỹ thuật khác số ngày tạo doanh thu.",
    "Memorandum of understanding across three years; not guaranteed order or shipment/revenue.": "Biên bản ghi nhớ ba năm; chưa bảo đảm đơn hàng, giao hàng hay doanh thu.",
    "Không cộng hạ nguồn vào core steel; khác doanh thu/biên lợi nhuận": "Không cộng hạ nguồn vào thép chính; không suy ra doanh thu hay biên lợi nhuận.",
    "Original same-scope monthly table not retrieved or plant not reported; no assumption of zero.": "Thiếu bảng tháng cùng phạm vi hoặc nhà máy chưa báo cáo; không coi là 0.",
    "Official December vintage; prior dates not point-in-time; do not infer issuer price or CPI.": "Bản tháng 12; không phản ánh dữ liệu biết tại các kỳ trước, không suy ra giá công ty hay CPI.",
    "Quoted % change; prior-month revision possible; no inferred level.": "Mức thay đổi công bố; tháng trước có thể điều chỉnh, không suy ra mức chỉ số.",
    "Issuer period update, not audited; preserve published vintage. Bookings not recognized revenue, contracted backlog, or cash flow.": "Chưa kiểm toán; hợp đồng mới không phải doanh thu ghi nhận, backlog hay dòng tiền.",
    "Issuer period update, not audited; preserve published vintage. Combined metric, not standalone AI. Subset of digital transformation; do not double count.": "Chưa kiểm toán; AI và dữ liệu thuộc chuyển đổi số, không cộng trùng.",
    "Issuer period update, not audited; preserve published vintage. H1/9M explicitly global IT; 10M/11M release wording not explicitly same scope, no automatic differencing.": "Chưa kiểm toán; phạm vi 10–11 tháng chưa rõ có đồng nhất với 6–9 tháng, không lấy chênh lệch.",
    "Reported on official Government portal, not raw SBV statistical table. Shares overlap; do not sum. Conflicting absolute outstanding level excluded.": "Theo Cổng Chính phủ; tỷ trọng có thể trùng, dư nợ tuyệt đối còn mâu thuẫn.",
    "Reported on official Government portal, not raw SBV statistical table. New deals; maturity mix unspecified.": "Theo Cổng Chính phủ; giao dịch mới, chưa rõ cơ cấu kỳ hạn.",
}


def limitation_label(value, counts):
    if not value:
        return ""
    if value.startswith("Confirmed as approximately 295 VND/kWh"):
        return "Nguồn xác nhận khoảng 295 đồng/kWh; mưa lũ, thời tiết lạnh và phụ tải thấp."
    if value in LIMITATION_VI:
        return LIMITATION_VI[value]
    counts["unmapped_limitations"] += 1
    return "Có lưu ý của nguồn (xem báo cáo gốc)"


EVENT_STATUS = {"CONFIRMED": "", "WINDOW": "khoảng thời gian",
                "EXPECTED_FROM_PATTERN": "dự kiến theo quy tắc, chưa có thông báo"}
CHARTS = {
    "HPG": [("HRC – tổng, nội địa, xuất khẩu", ("HPG_HRC_TOTAL", "HPG_HRC_DOMESTIC", "HPG_HRC_EXPORT"), ("Tổng", "Nội địa", "Xuất khẩu")),
            ("Thép xây dựng – tổng", ("HPG_CONSTRUCTION_TOTAL",), ("Tổng",))],
    "FPT": [("Doanh thu CNTT toàn cầu", ("FPT_GLOBAL_IT_REVENUE_Q",), ("Doanh thu",)), ("Hợp đồng mới", ("FPT_NEW_CONTRACTS_Q",), ("Giá trị",))],
    "GMD": [("Sản lượng container", ("GMD_PORT_TEU_Q",), ("Container",))],
    "PVD": [("Giàn sở hữu", ("PVD_OWNED_JACKUP_AVG",), ("Số giàn",)), ("Giàn thuê", ("PVD_LEASED_RIG_AVG",), ("Số giàn",))],
    "POW": [("Giá FMP", ("POW_SYSTEM_FMP",), ("FMP",))] + [(label, (prefix + "_GENERATION", prefix + "_QC"), ("Sản lượng", "Qc"))
            for prefix, label in (("POW_LEGACY_GAS", "Điện khí hiện hữu"), ("POW_COAL_VA1", "Vũng Áng 1"),
                                  ("POW_HYDRO_HN_DK", "Thủy điện Hủa Na và Đakđrinh"))],
}


def project_series(rows, sources, session, cards, counts):
    by_id = {}
    for row in rows:
        if row["observed_date"] > session or (row["value"] not in (None, "") and not visible(row, session)):
            continue
        if held_reason(row["source_id"]) or point_reason(row) or "VASEP" in str(row["source_id"]).upper():
            continue
        source = sources.get(row["source_id"])
        if source and (source["published_date"] == "UNKNOWN" or date_bounds(source["published_date"])[1] > session):
            continue
        if row["value"] not in (None, "") and (row["admission_status"] != "NON_VOTING_CANDIDATE" or "UNVERIFIED" in row["source_status"] or "CONFLICT" in row["source_status"]):
            continue
        by_id.setdefault(row["series_id"], {})[row["period"]] = row
    result = {}
    for ticker in cards:
        charts = []
        for title, ids, labels in CHARTS.get(ticker, ()):
            series = [by_id.get(id_, {}) for id_ in ids]
            if ticker in ("FPT", "GMD", "PVD"):
                series = [{p: r for p, r in points.items() if r["period_basis"] == "QUARTER"} for points in series]
                if any(sum(r["value"] not in (None, "") for r in points.values()) < 4
                       or len({(r["entity_scope"], r["metric"], r["unit"], r["period_basis"]) for r in points.values()}) != 1
                       for points in series):
                    continue
            periods = sorted(set().union(*(set(points) for points in series)))
            if ids != ("POW_SYSTEM_FMP",):
                periods = periods[-8:]
            if not periods:
                continue
            unit_keys = {UNIT_SYNONYMS.get(r["unit"], r["unit"]) for points in series for r in points.values()}
            if len(unit_keys) != 1 or not unit_keys <= UNITS.keys():
                continue
            unit = UNITS[next(iter(unit_keys))]
            slots = []
            for period in periods:
                values = []
                for points in series:
                    row = points.get(period, {})
                    value = row.get("value")
                    values.append(dict(value=value if value not in (None, "") else None,
                                       reason=limitation_label(row.get("limitation"), counts) or ("Không có số liệu" if value in (None, "") else ""), display=number(value) if value not in (None, "") else "thiếu",
                                       published_date=row.get("published_date"), source=sources.get(row.get("source_id"), {}).get("publisher", "Nguồn"), url=safe_url(row.get("source_url"))))
                slots.append(dict(period=period, values=values))
            latest = [next((f"{slot['period']}: {slot['values'][i]['display']} {unit}" for slot in reversed(slots)
                           if slot["values"][i]["value"] is not None), "thiếu") for i in range(len(ids))]
            charts.append(dict(title=title, labels=labels, unit=unit, slots=slots, latest=latest))
        if charts:
            result[ticker] = charts
    return result


def project(root, session, held, watched):
    result = load_snapshot(root)
    result.update(authority="NON_VOTING", publication_surface="LOCAL")
    if result["status"] != "READY":
        return result
    try:
        iso(session)
        snapshot = result.pop("snapshot")
        sources = {s["source_id"]: s for s in snapshot["sources"]}
        tickers = sorted(set(held)) + sorted(set(watched) - set(held))
        cards = {ticker: [] for ticker in tickers}
        result.update(cards=cards, held_counts=snapshot["held_counts"], unmapped={}, unknown_metrics={},
                      imported=len(snapshot["facts"]), shown=0, unmapped_limitations=0)
        all_rows = snapshot["facts"] + snapshot.get("series", [])
        # Same record may be repeated in a dedicated series sheet.
        rows = list({r["record_id"]: r for r in all_rows}.values())
        result["unknown_publication_count"] = sum(r["published_date"] == "UNKNOWN" or sources.get(r.get("source_id"), {}).get("published_date") == "UNKNOWN" for r in rows + snapshot.get("events", []))
        plans = {}
        for row in rows:
            if row["value"] not in (None, "") and row["metric"] == "generation_plan" and visible(row, session) and not held_reason(row["source_id"]):
                key = tuple(row[k] for k in ("entity_scope", "period", "period_basis", "unit", "source_id", "published_date"))
                plans.setdefault(key, []).append(row)
        for row in rows:
            if held_reason(row["source_id"]) or point_reason(row) or row["value"] in (None, ""):
                continue
            if "VASEP" in str(row["source_id"]).upper() and not safe_url(row["source_url"]):
                continue
            row = dict(row, unit=UNIT_SYNONYMS.get(row["unit"], row["unit"]))
            scope, metric = row["entity_scope"], row["metric"]
            if metric not in METRICS:
                result["unknown_metrics"][metric] = result["unknown_metrics"].get(metric, 0) + 1
            if scope in OWN:
                ticker, label = OWN[scope]
                targets, relation = (ticker,), "Số liệu của công ty"
            elif scope == "VN" and metric == "crude_steel_production":
                targets, label = ("HPG",), "Thép Việt Nam"
                relation = "Bối cảnh ngành"
            elif scope in INDUSTRY:
                targets, label = INDUSTRY[scope]
                relation = "Bối cảnh ngành"
            else:
                result["unmapped"][scope] = result["unmapped"].get(scope, 0) + 1
                continue
            if metric not in METRICS:
                continue
            period = period_label(row)
            if row["admission_status"] != "NON_VOTING_CANDIDATE" or not visible(row, session) or row["unit"] not in UNITS or not period:
                continue
            if "UNVERIFIED" in row["source_status"] or "CONFLICT" in row["source_status"]:
                continue
            source = sources[row["source_id"]]
            if source["published_date"] == "UNKNOWN" or date_bounds(source["published_date"])[1] > session:
                continue
            value = number(row["value"]) + " " + UNITS[row["unit"]]
            if row["metric"] == "generation":
                key = tuple(row[k] for k in ("entity_scope", "period", "period_basis", "unit", "source_id", "published_date"))
                matches = plans.get(key, [])
                if len(matches) == 1 and matches[0]["value"] > 0:
                    plan = matches[0]["value"]
                    delta = round((row["value"]/plan-1)*100, 1)
                    comparison = "cao hơn" if delta > 0 else "thấp hơn" if delta < 0 else "bằng"
                    value += f" — kế hoạch {number(plan)} ({comparison} kế hoạch {number(abs(delta))}%; Tính từ hai số trên)"
            yoy = row["yoy_pct_reported"]
            status = status_label(row["source_status"])
            if scope == "PNJ":
                status = {"ISSUER_ESTIMATE": "ước tính của ban lãnh đạo", "ISSUER_PLAN": "kế hoạch", "ISSUER_REPORTED": "đã báo cáo"}.get(row["source_status"], status)
            if status == "ít nhất":
                value = f"ít nhất {value}"
                status = ""
            text = f"{relation} · {label} · {METRICS[metric]} {period}: {value}"
            if yoy not in ("", None):
                text += f" · So cùng kỳ: {"+" if yoy > 0 else ""}{number(yoy)}%"
            if status:
                text += f" · {status}"
            text += f" · Công bố {row['published_date']}"
            for ticker in targets:
                if ticker in cards:
                    cards[ticker].append(dict(text=text, source=source["publisher"], url=safe_url(row["source_url"]),
                                              limitation=limitation_label(row["limitation"], result), period=period_key(row), own=scope in OWN,
                                              metric=metric, scope=scope, basis=row["period_basis"],
                                              total=scope == "POW_REPORTED_TOTAL", actual=metric == "generation", record_id=row["record_id"]))
        for ticker, items in cards.items():
            order = HEADLINE_ORDER.get(ticker, ())
            ranks = {metric: len(order) - i for i, metric in enumerate(order)}
            items.sort(key=lambda r: (
                r["own"],
                r["metric"] not in ("generation_plan", "hrc_supply_mou_volume"),
                r["total"],
                ticker == "PAN" and r["scope"] in ("VN_SEAFOOD", "VN_SHRIMP", "VN_PANGASIUS"),
                ranks.get(r["metric"], 0),
                r["period"],
            ), reverse=True)
            # Keep the latest observation per metric and scope ahead of older vintages.
            seen = set()
            latest, older = [], []
            for row in items:
                key = (row["metric"], row["scope"], row["basis"])
                (older if key in seen else latest).append(row)
                seen.add(key)
            items[:] = sorted(latest + [r for r in older if ticker not in ("FPT", "GMD", "PVD")], key=lambda r: (
                r["own"], r["metric"] not in ("generation_plan", "hrc_supply_mou_volume")
            ), reverse=True)
            result["shown"] += len(items)
        observations = [r["observed_date"] for r in all_rows]
        result["later_snapshot"] = bool(observations and max(observations) > session)
        if "series" in snapshot:
            result["series"] = project_series(snapshot["series"], sources, session, cards, result)
            result["held_points"] = [{"series_id": r["series_id"], "period": r["period"], "reason": point_reason(r)}
                                     for r in snapshot["series"] if point_reason(r)]
            result["series_slots"] = len(snapshot["series"])
            result["series_numbers"] = sum(r["value"] not in (None, "") for r in snapshot["series"])
        if "events" in snapshot:
            end = (date.fromisoformat(session) + timedelta(days=45)).isoformat()
            held_urls = {r["source_url"] for r in snapshot["sources"] + all_rows if held_reason(r["source_id"]) or r["published_date"] == "UNKNOWN"}
            result["events"] = sorted(
                [dict(ticker=r["ticker"], date=r["date"], title=r["title_vi"], detail=r["why_it_matters_vi"],
                      date_status=r["date_status"], status_label=EVENT_STATUS.get(r["date_status"], "Ngày chưa xác nhận"), url=safe_url(r["source_url"]), source=next((src["publisher"] for src in sources.values() if src["source_url"] == r["source_url"]), urlsplit(safe_url(r["source_url"])).hostname or "Nguồn"), limitation=limitation_label(r["limitation"], result))
                 for r in snapshot["events"] if (r["ticker"] in cards or r["scope"] == "MARKET") and visible(r, session)
                 and event_bounds(r["date"])[1] > session and event_bounds(r["date"])[0] <= end and r["source_url"] not in held_urls],
                key=lambda r: (0 if r["ticker"] in held else 1 if r["ticker"] in watched else 2, event_bounds(r["date"])[0]))
        return result
    except Exception as exc:
        return dict(status="UNAVAILABLE", reason=str(exc), authority="NON_VOTING", publication_surface="LOCAL")


JS = r'''(function () {
  const info = window.STOCK_LOOKUP_BUILD_INFO;
  const data = window.OPERATING_CONTEXT;
  const panel = document.getElementById("operating-context");
  if (!panel || !info || info.publication_surface !== "LOCAL" || !data) return;
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const link = (url, name) => {
    try {
      const parsed = new URL(url);
      if (parsed.protocol === "http:" || parsed.protocol === "https:")
        return `<a href="${esc(parsed.href)}" target="_blank" rel="noopener noreferrer">${esc(name)} ↗</a>`;
    } catch (_) {}
    return esc(name);
  };
  const row = (r, shared) => `<li>${esc(r.text)} · ${link(r.url, r.source)}${shared ? "" : ` <small>${esc(r.limitation)}</small>`}</li>`;
  const list = rows => {
    const shared = rows.length > 1 && rows[0].limitation && rows.every(r => r.limitation === rows[0].limitation);
    return `<ul>${rows.map(r => row(r, shared)).join("")}</ul>` + (shared ? `<p><small>Lưu ý chung: ${esc(rows[0].limitation)}</small></p>` : "");
  };
  const more = rows => rows.length ? `<details><summary>${rows.length} số liệu khác</summary>${list(rows)}</details>` : "";
  const cash = r => /Nhu cầu vốn|Dự phòng|Tiền và tiền gửi|mua lại|tồn kho/i.test(r.text);
  const chart = c => {
    const colors = ["#3b82f6", "#14b8a6", "#f59e0b"];
    const max = Math.max(1, ...c.slots.flatMap(s => s.values.map(v => Math.abs(v.value ?? 0))));
    const width = 320, step = width / c.slots.length;
    const bars = c.slots.map((s, i) => {
      const x = i * step;
      const points = s.values.map((v, j) => {
        const w = (step - 5) / s.values.length;
        const h = Math.abs(v.value ?? 0) / max * 64;
        const tooltip = `<title>${esc(c.labels[j])}: ${esc(v.display)} · ${esc(v.reason)} · ${esc(v.published_date ?? "")}</title>`;
        return v.value === null ? c.slots.length > 12 ? `<circle cx="${x+step/2}" cy="78" r="1.2" fill="currentColor" opacity=".6">${tooltip}</circle>` : `<text x="${x+j*w+2}" y="78" font-size="7" fill="currentColor" opacity=".7" transform="rotate(-60 ${x+j*w+2} 78)">thiếu${tooltip}</text>` :
          `<rect x="${x+j*w+2}" y="${80-h}" width="${w-1}" height="${h}" fill="${colors[j]}">${tooltip}</rect>`;
      }).join("");
      const every = Math.ceil(c.slots.length / 8);
      return points + ((c.slots.length - 1 - i) % every ? "" : `<text x="${x+step/2}" y="91" font-size="8" fill="currentColor" text-anchor="${every > 1 && i === c.slots.length - 1 ? "end" : "middle"}">${esc(s.period)}</text>`);
    }).join("");
    return `<figure style="margin:0 0 1rem"><figcaption>${esc(c.title)} · ${esc(c.unit)}</figcaption>` +
      `<svg viewBox="0 0 320 98" style="width:100%;max-width:420px;height:auto" role="img" aria-label="${esc(c.title)}">${bars}</svg>` +
      `<p>${c.slots.length > 12 && c.slots.some(s => s.values.some(v => v.value === null)) ? "Chấm nhỏ: tháng thiếu nguồn. " : ""}${c.labels.map((label,i) => `<span style="color:${colors[i]}">●</span> ${esc(label)} · ${esc(c.latest[i])}`).join(" · ")}</p>` +
      `<details><summary>Chi tiết chuỗi</summary><ul>${c.slots.map(s => `<li>${esc(s.period)}: ${s.values.map((v,i) => `${esc(c.labels[i])} ${esc(v.display)} · ${esc(v.reason)} · ${esc(v.published_date ?? "")} ${link(v.url,v.source)}`).join("; ")}</li>`).join("")}</ul></details></figure>`;
  };
  const body = (ticker, rows) => {
    const risk = ticker === "PNJ" ? rows.filter(cash).sort((a, b) => /Tiền và tiền gửi/.test(b.text) - /Tiền và tiền gửi/.test(a.text)) : [];
    const rest = risk.length ? rows.filter(r => !cash(r)) : rows;
    return (data.series?.[ticker] ?? []).map(chart).join("") +
      (risk.length ? "<h4 class='h6'>Rủi ro thanh khoản cần theo dõi</h4>" + list(risk) + more(rest) : list(rest.slice(0, 6)) + more(rest.slice(6)));
  };
  const card = ([ticker, rows]) => `<details class="operating-ticker" style="border-top:1px solid rgba(128,128,128,.3);padding:.6rem 0">` +
    `<summary><strong>${esc(ticker)}</strong> · ${esc((rows.find(r => ticker === "PNJ" && /Tiền và tiền gửi/.test(r.text)) ?? rows[0]).text.replace("Số liệu của công ty · ", ""))}</summary>${body(ticker, rows)}</details>`;
  const day = v => String(v).split("/").map(p => p.split("-").reverse().join("/")).join(" đến ");
  const event = r => `<li>${esc(day(r.date))} · <strong>${esc(r.ticker || "Thị trường")}</strong> · ${esc(r.title)} ${r.status_label ? "(" + esc(r.status_label) + ")" : ""} · ${esc(r.detail)} · ${link(r.url, r.source)}${!r.limitation || /^Có lưu ý của nguồn/.test(r.limitation) ? "" : ` <small>${esc(r.limitation)}</small>`}</li>`;
  const events = data.events ?? [];
  const entries = Object.entries(data.cards);
  const own = entries.filter(([, rows]) => rows.some(r => r.own));
  const context = entries.filter(([, rows]) => rows.length && !rows.some(r => r.own));
  const none = entries.filter(([, rows]) => !rows.length).map(([ticker]) => ticker);
  panel.hidden = false;
  panel.querySelector(".card-body").innerHTML = data.status !== "READY"
    ? `Không có dữ liệu: ${esc(data.reason)}`
    : "<p>Số liệu để tham khảo, trích từ công bố gốc; không dùng để chấm điểm hay lọc mã. Bấm từng mã để xem.</p>" +
      (data.later_snapshot ? "<p>Bản dữ liệu thu thập sau phiên; chỉ hiển thị số liệu đã biết đến phiên.</p>" : "") +
      `<p>${esc(data.unknown_publication_count)} dòng chưa rõ ngày công bố, không hiển thị như dữ liệu đã biết tại phiên.</p>` +
      own.map(card).join("") +
      (context.length ? "<h3 class='h6 mt-3'>Chỉ có bối cảnh ngành, chưa có số liệu vận hành riêng của công ty</h3>" + context.map(card).join("") : "") +
      (none.length ? `<p>Chưa có số liệu vận hành: ${esc(none.join(", "))}</p>` : "") +
      (events.length ? "<h3 class='h6'>Sắp tới</h3><ul>" + events.slice(0, 6).map(event).join("") + "</ul>" +
        (events.length > 6 ? `<details><summary>${events.length - 6} sự kiện khác</summary><ul>${events.slice(6).map(event).join("")}</ul></details>` : "") : "");
})();'''


def mount_operating_context(output_dir, retained_root, session, held, watched):
    page = output_dir / "dashboard.html"
    original = page.read_text(encoding="utf-8")
    anchor = original.find('id="hose-disclosures"')
    end = original.find("</section>", anchor) if anchor >= 0 else -1
    if end < 0:
        end = original.find("</body>")
        if end < 0:
            return False
        end -= len("</section>")
    data = project(retained_root, session, held, watched)
    atomic_write_file(output_dir / "data/private_operating_context.js",
                      ("window.OPERATING_CONTEXT = " + json.dumps(data, ensure_ascii=False) + ";\n").encode("utf-8"))
    atomic_write_file(output_dir / "assets/js/private-operating-context.js", JS.encode("utf-8"))
    if 'id="operating-context"' not in original:
        end += len("</section>")
        section = '<section class="card mb-4" id="operating-context" hidden style="overflow-wrap:anywhere;min-width:0"><div class="card-header"><h2 class="h5">Doanh nghiệp đang vận hành ra sao</h2></div><div class="card-body"></div></section>'
        updated = original[:end] + section + original[end:]
        updated = updated.replace("</body>", '<script src="data/private_operating_context.js" defer></script><script src="assets/js/private-operating-context.js" defer></script></body>', 1)
        atomic_write_file(page, updated.encode("utf-8"))
    return True
