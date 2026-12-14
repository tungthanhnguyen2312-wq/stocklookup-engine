"""Compare explicit private P5-A JSON files without accessing the evidence store."""
import argparse
import json
import os
import sys
from html import escape
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stocklookup_core.decision.opportunity_thesis_delta import compare_opportunity_snapshots
from tools.run_fy_opportunity_discovery import LABELS, TITLES

RESULT = {
    "BASELINE_ESTABLISHED": "Lập mốc ban đầu",
    "NEW_MATCH": "Mới khớp", "STILL_MATCH": "Vẫn khớp", "LOST_MATCH": "Không còn khớp",
    "EVIDENCE_LOST": "Không còn đủ dữ liệu", "NEWLY_EVALUABLE": "Mới đủ dữ liệu",
    "BASIS_CHANGED": "Đổi cơ sở so sánh", "STILL_NOT_MATCH": "Chưa ghi nhận khớp",
}
TRUTH = {True: "đạt", False: "không đạt", None: "—"}


def _safe(value):
    return escape(" ".join(str(value).splitlines())).replace("|", "&#124;")


def _detail(row):
    if not row:
        return "—"
    parts = [row["status"], *row["reasons"]]
    for period, cells in sorted(row["operands"].items()):
        unit = row["diagnostics"][period]["unit"]
        values = ", ".join(f"{LABELS.get(k, k)}={v['reason'] or v['value']}"
                           for k, v in sorted(cells.items()))
        parts.append(f"{period} ({unit}) {values}")
    if "cfo_confirmation" in row:
        check = row["cfo_confirmation"]
        cell = check["cfo"]
        parts.append(f"CFO xác nhận riêng {check['status']} ({cell['value'] if cell else '—'})")
    return "<br>".join(map(_safe, parts))


def summary(payload):
    lines = ["# Luận điểm thay đổi", "", f"Chỉ dùng riêng · {payload['rule_version']}",
             "PASS là khớp điều kiện, kể cả cảnh báo. FAIL là không khớp. "
             "Thiếu dữ liệu hoặc không áp dụng không chứng minh điều kiện sai.",
             "Chỉ so sánh số liệu tài chính theo năm. Không có ngày công bố từng quan sát. "
             "Khi đổi cơ sở, hai kết quả chỉ để đối chiếu.", ""]
    for label, meta in (("Trước", payload["before"]), ("Sau", payload["after"])):
        if meta:
            a, b = meta["fiscal_years"]
            lines.append(f"- {label} · FY{a}–FY{b} · " + " · ".join(
                _safe(meta[k]) for k in ("attribution", "snapshot_identity", "knowledge_clock", "basis")))
        else:
            lines.append("- Lập mốc ban đầu (BASELINE_ESTABLISHED)")
    lens = None
    for row in payload["rows"]:
        if row["lens"] != lens:
            lens = row["lens"]
            lines.extend(["", f"## {TITLES[lens]}", "",
                          "|Mã|Thay đổi|Trước|Sau|Cơ sở và điều kiện thay đổi|", "|---|---|---|---|---|"])
        reasons = list(row["basis_changes"])
        reasons.extend(f"{c['clause']} ({TRUTH[c['before']]} → {TRUTH[c['after']]})"
                       for c in row["changed_clauses"])
        fields = [_safe(row["ticker"]), RESULT[row["status"]], _detail(row["before"]),
                  _detail(row["after"]), "<br>".join(map(_safe, reasons)) or "—"]
        lines.append("|" + "|".join(fields) + "|")
    return "\n".join(lines) + "\n"


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("DUPLICATE_JSON_KEY")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--current", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    runtime = os.environ.get("STOCK_LOOKUP_RUNTIME_ROOT")
    if not runtime:
        parser.error("Set STOCK_LOOKUP_RUNTIME_ROOT to the existing runtime root")
    root = Path(runtime).resolve()
    output = args.output_dir.resolve()
    if (output.is_relative_to(root) or output.is_relative_to((root / "retained-evidence").resolve())
            or any((p / ".git").exists() for p in (output, *output.parents))):
        parser.error("Choose a private directory outside Git and runtime")
    paths = [output / f"opportunity_thesis_delta.{ext}" for ext in ("json", "md")]
    if any(os.path.lexists(p) for p in paths):
        parser.error("Output already exists")

    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)

    try:
        payload = compare_opportunity_snapshots(
            read(args.current), previous=read(args.previous) if args.previous else None)
        contents = [json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False),
                    summary(payload)]
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc) if str(exc) == "RULE_VERSION_MISMATCH" else "Invalid snapshot input")
    output.mkdir(parents=True, exist_ok=True)
    for path, content in zip(paths, contents):
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)


if __name__ == "__main__":
    main()
