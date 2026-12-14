"""Offline private FY report. Never invoked by Daily."""
import argparse
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stocklookup_core.decision.vowner_fy_cash_quality import AFTER, PAID, build_vowner_fy_cash_quality


def summary(payload):
    lines = [
        "# FY cash quality · Owner private only",
        "",
        payload["attribution"] + " · " + payload["basis"],
        f"Q4 balance conflicts: {payload['q4_conflict_count']}. Amounts in stated units.",
        "Latest FY per unit. ? means unavailable. Two years cannot establish through-cycle sustainability.",
        "After = CFO + signed MS21, not FCFE. Paid = absolute consolidated MS36 including possible NCI, not DPS.",
        "PAT_UP_CFO_DOWN uses parent PAT. Ratios use total PAT. Fewer than five FYs are insufficient for through-cycle inference.",
        "Q4 differences by balance field (diagnostic only) " + ", ".join(
            f"{k} {v}" for k, v in payload.get("q4_conflicts_by_field", {}).items()),
        "Review notes highlight absolute ratios above 4, payments below 100 million VND and CF13 releases exceeding positive CFO.",
        "Nếu LNST của cổ đông công ty mẹ bằng tổng LNST và giá trị tuyệt đối của lợi ích cổ đông không kiểm soát "
        "đạt ít nhất 5% vốn chủ sở hữu dương, dữ liệu có thể bị lỗi. Giữ nguyên số gốc và không dùng LNST công ty mẹ năm đó để tính ROE hoặc PAT_UP_CFO_DOWN.",
        "",
        "|Ticker|FY|Years|Unit|CFO|After|Paid|CFO / total PAT|True flags, unavailable checks and review notes|",
        "|---|---:|---:|---|---:|---:|---:|---:|---|",
    ]
    for row in payload["rows"]:
        if row["entity_class"] != "corporate":
            continue
        if not row["years"]:
            lines.append(f"|{row['ticker']}|?|0|?|?|?|?|?|UNAVAILABLE|")
        for y in {v["unit"]: v for v in row["years"]}.values():
            if y["status"] != "AVAILABLE":
                lines.append(f"|{row['ticker']}|{y['year']}|?|?|?|?|?|?|UNKNOWN_UNIT|")
                continue
            fields = [row["ticker"], str(y["year"]), str(y["evidence_window_years"]), y["unit"]]
            for key in ("cfo", AFTER, PAID):
                value = y["metrics"][key]["value"]
                fields.append("?" if value is None else f"{value:,}")
            ratio = y["flags"]["CFO_TO_TOTAL_PAT"]["value"]
            fields.append("?" if ratio is None else f"{ratio:.2f}")
            flags = [("?" if f["value"] is None else "") + k for k, f in y["flags"].items()
                     if k != "CFO_TO_TOTAL_PAT" and f["value"] is not False]
            flags.extend(y["diagnostics"])
            flags.extend("Q4 differs " + k for k in y["q4_conflicts"])
            fields.append(", ".join(flags) or "None")
            lines.append("|" + "|".join(fields) + "|")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path, help="Local private folder outside Git")
    args = parser.parse_args()
    runtime = os.environ.get("STOCK_LOOKUP_RUNTIME_ROOT")
    if not runtime:
        parser.error("Set STOCK_LOOKUP_RUNTIME_ROOT to the existing runtime root")
    output = args.output_dir.resolve()
    retained = (Path(runtime) / "retained-evidence").resolve()
    if output.is_relative_to(retained) or any((p / ".git").exists() for p in (output, *output.parents)):
        parser.error("Choose a private directory outside Git and retained evidence")
    payload = build_vowner_fy_cash_quality(retained)
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False)
    markdown = summary(payload)
    output.mkdir(parents=True, exist_ok=True)
    for suffix, content in (("json", data), ("md", markdown)):
        with (output / f"vowner_fy_cash_quality.{suffix}").open("x", encoding="utf-8") as file:
            file.write(content)


if __name__ == "__main__":
    main()
