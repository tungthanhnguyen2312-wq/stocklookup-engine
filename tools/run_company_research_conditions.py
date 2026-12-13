"""Write proposed research observations to a fresh private scratch directory."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / ".stocklookup" / "scratch"
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from stocklookup_core.decision import company_research_conditions as engine

ROLES = {"STRENGTHEN": "Củng cố", "WEAKEN": "Suy yếu", "RENEW_RESEARCH": "Nghiên cứu lại",
         "POTENTIAL_INVALIDATION": "Cần kiểm tra lại giả thuyết"}
RESULTS = {"MET": "Đạt", "NOT_MET": "Không đạt", "DATA_UNAVAILABLE": "Thiếu dữ liệu",
           "NON_COMPARABLE": "Không thể so sánh"}
CHANGES = {"NEWLY_MET": "Mới đạt", "NO_LONGER_MET": "Không còn đạt",
           "UNCHANGED": "Không đổi", None: "Chưa đủ căn cứ"}


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return data


def _read(path, hashes, key):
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


def _values(item):
    return ", ".join(f"FY {op['fy']} {op.get('field', '')}= {op['value']} ({op['status']}"
                     + (f", {op['reason']}" if op["reason"] else "") + ")"
                     for op in item["operands"]) or "Chưa có dữ liệu"


def markdown(report):
    lines = ["# Theo dõi điều kiện nghiên cứu đề xuất", "", report["label"], "",
             f"Nội bộ · {report['source_tier']} · {report['vintage']}", ""]
    audit = report["audit_triggers"]
    lines.extend([f"## Kiểm toán và soát xét · {audit['source_tier']}", "",
                  "Đề xuất nghiên cứu lại khi có dấu hiệu sau", ""])
    for flag, reason in engine.AUDIT_RULES.items():
        lines.append(f"- {flag} · {reason}")
    lines.extend(["", "| Mã | " + " | ".join(engine.AUDIT_RULES) + " |", "|---|---|---|---|"])
    for ticker, rows in audit["tickers"].items():
        cells = []
        for row in rows:
            cell = RESULTS[row["result"]]
            if "previous" in row:
                cell = f"{RESULTS[row['previous']['result']]} → {cell} ({CHANGES[row['transition']]})"
            cells.append(cell)
        lines.append(f"| {ticker} | " + " | ".join(cells) + " |")
    lines.extend(["", "## Điều kiện đề xuất theo mã", ""])
    for ticker, group in report["tickers"].items():
        lines.extend([f"## {ticker}", "", "| Vai trò | " + " | ".join(RESULTS.values()) + " |",
                      "|---|---:|---:|---:|---:|"])
        for role, counts in group["summary"].items():
            lines.append(f"| {ROLES[role]} | " + " | ".join(str(counts[k]) for k in RESULTS) + " |")
        for row in group["conditions"]:
            lines.extend(["", f"### {row['id']} · {ROLES[row['role']]} · {RESULTS[row['result']]}",
                          "", row["rationale_vi"], "",
                          f"- Chỉ tiêu: `{row['metric_path'] or 'Cần thuyết minh'}`",
                          f"- Kỳ hiện tại: {_values(row)}", f"- Cần đối chiếu: {row['evidence_needed']}"])
            if "previous" in row:
                old = row["previous"]
                lines.extend([f"- Bản trước: {RESULTS[old['result']]} · {_values(old)}",
                              f"- Thay đổi: {CHANGES[row['transition']]}"])
        lines.append("")
    return "\n".join(lines)


def run(cards, conditions, out, previous=None):
    out = out.resolve()
    if SCRATCH not in out.parents or out.exists():
        raise ValueError("Use a fresh directory under .stocklookup/scratch")
    hashes = {"current": {}}
    config = _read(conditions, hashes, "conditions")
    engine.validate(config)
    current = _load(cards, hashes["current"])
    prior = None
    if previous is not None:
        hashes["previous"] = {}
        prior = _load(previous, hashes["previous"])
    report = engine.evaluate(config, current, prior)
    report["sha256"] = hashes
    data = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    md = markdown(report)
    out.mkdir(parents=True, exist_ok=False)
    (out / "conditions.json").write_bytes(data.encode())
    (out / "conditions.md").write_bytes(md.encode())
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("cards", "conditions", "previous", "out"):
        parser.add_argument("--" + arg, type=Path, required=arg != "previous")
    print(len(run(**vars(parser.parse_args()))["tickers"]), "tickers")
