"""Build local, Owner-only annual research lists from retained evidence."""
import argparse
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stocklookup_core.decision import fy_opportunity_discovery as discovery
from stocklookup_core.decision.vowner_fy_cash_quality import AFTER, PAID, build_vowner_fy_cash_quality

TITLES = {
    discovery.GROWTH: "LNST công ty mẹ tăng từ mức dương, CFO dương và không giảm",
    discovery.RECOVERY: "LNST công ty mẹ từ âm hoặc bằng 0 chuyển sang dương",
    discovery.CONVERSION: "LNST công ty mẹ tăng nhưng CFO giảm",
    discovery.PRESSURE: "Hai năm liên tiếp có tiền phân phối hợp nhất vượt CFO",
    discovery.SHORTFALL: "Hai năm liên tiếp có tiền phân phối hợp nhất vượt dòng tiền sau chi mua tài sản",
    discovery.DEBT: "Nợ tăng trong khi CFO giảm hoặc tăng chậm hơn",
}
LABELS = {"parent_pat": "LNST công ty mẹ", "cfo": "CFO", "total_debt": "Nợ",
          PAID: "tiền phân phối hợp nhất", AFTER: "dòng tiền sau chi mua tài sản"}


def _value(cell):
    return cell["reason"] if cell["value"] is None else str(cell["value"])


def _detail(row):
    values, notes = [], []
    for fy, cells in row["operands"].items():
        diag = row["diagnostics"][fy]
        amounts = ", ".join(f"{LABELS.get(k, k)}={_value(v)}" for k, v in cells.items())
        values.append(f"{fy} ({diag['unit']}) {amounts}")
        items = [f"ROE công ty mẹ={_value(diag['average_parent_roe'])}",
                 f"Nợ={_value(diag['total_debt'])}", *diag["notes"]]
        items.extend(f"Q4 khác FY ({k})" for k in diag["q4_conflicts"])
        notes.append(f"{fy} " + ", ".join(items))
    ids = set(row["observation_ids"])
    if "cfo_confirmation" in row:
        check = row["cfo_confirmation"]
        cell = check["cfo"]
        if cell:
            ids.update(cell["observation_ids"])
        values.append(f"CFO năm cuối > 0 ({check['status']}) = {_value(cell) if cell else '?'}")
    fields = [row["ticker"], row["status"], "<br>".join(values), "<br>".join(notes),
              ", ".join(row["reasons"]), ", ".join(sorted(ids))]
    return "|" + "|".join((f or "—").replace("|", "&#124;").replace("\n", " ") for f in fields) + "|"


def summary(payload):
    prior, current = payload["fiscal_years"]
    lines = [
        f"# Sàng lọc FY{prior}–FY{current} · Chỉ dùng riêng",
        "",
        f"{payload['attribution']} · Bộ quy tắc {payload['rule_version']} · "
        f"Dữ liệu `{payload['snapshot_identity']}`",
        "",
        "Báo cáo hợp nhất theo nhãn kiểm toán của nhà cung cấp. Q4 chỉ để đối chiếu.",
        "CFO là dòng tiền từ hoạt động kinh doanh. Dòng tiền sau chi mua tài sản "
        "bằng CFO cộng MS21 theo dấu báo cáo, chưa bao gồm mọi dòng tiền đầu tư và tài trợ.",
        "Khoản tiền phân phối hợp nhất (trị tuyệt đối MS36) có thể bao gồm phần của cổ đông "
        "không kiểm soát. Chưa xác định được người nhận hay số tiền trên mỗi cổ phiếu.",
        "Hai năm tài chính không chứng minh tính bền vững qua cả chu kỳ.",
        "PASS nghĩa là khớp điều kiện, kể cả điều kiện cảnh báo. FAIL là không khớp. "
        "INSUFFICIENT_DATA là thiếu dữ liệu. NOT_APPLICABLE là không áp dụng.",
        "Khi lợi nhuận phục hồi, CFO năm cuối dương là thông tin xác nhận riêng.",
    ]
    for lens, group in payload["lenses"].items():
        matches = [r["ticker"] for r in group["rows"] if r["status"] == "PASS"]
        lines.extend([
            "", f"## {TITLES[lens]}", "",
            f"Áp dụng {group['applicable']}/{group['total']} · "
            f"Đủ dữ liệu {group['evaluable']}/{group['applicable']} · "
            f"Khớp {group['matched']}/{group['evaluable']}", "",
            "**Mã khớp** " + (", ".join(matches) or "—"), "",
            "|Mã|Kết quả|Dữ liệu so sánh|Đối chiếu|Lý do thiếu hoặc loại|Mã quan sát|",
            "|---|---|---|---|---|---|",
        ])
        lines.extend(_detail(row) for row in group["rows"])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--year", type=int, help="Ending FY (default: latest in snapshot)")
    args = parser.parse_args(argv)
    runtime = os.environ.get("STOCK_LOOKUP_RUNTIME_ROOT")
    if not runtime:
        parser.error("Set STOCK_LOOKUP_RUNTIME_ROOT to the existing runtime root")
    root = Path(runtime).resolve()
    output = args.output_dir.resolve()
    if (output.is_relative_to(root) or output.is_relative_to((root / "retained-evidence").resolve())
            or any((p / ".git").exists() for p in (output, *output.parents))):
        parser.error("Choose a private directory outside Git and runtime")
    paths = [output / f"fy_opportunity_discovery.{suffix}" for suffix in ("json", "md")]
    if any(os.path.lexists(path) for path in paths):
        parser.error("Output already exists")
    report = build_vowner_fy_cash_quality(root / "retained-evidence")
    payload = discovery.build_fy_opportunity_discovery(report, year=args.year)
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False)
    markdown = summary(payload)
    output.mkdir(parents=True, exist_ok=True)
    for path, content in zip(paths, (data, markdown)):
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)


if __name__ == "__main__":
    main()
