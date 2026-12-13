"""Offline private account statement adapter and deterministic card writer."""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / ".stocklookup" / "scratch"
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from stocklookup_core.decision.company_research_cards import from_statements


def load(account):
    account = account.resolve(strict=True)
    if account.name != "account" or "unauthenticated" in (part.lower() for part in account.parts):
        raise ValueError("Private account directory required")
    files, hashes = defaultdict(list), defaultdict(dict)
    for path in sorted(account.glob("*.json")):
        match = re.fullmatch(r"([A-Z0-9]+)_(income|balance|cash)_(annual|quarter)", path.stem)
        if not match:
            continue
        ticker, kind, period = match.groups()
        if path.resolve() != path:
            raise ValueError(path.name)
        raw = path.read_bytes()
        obj = json.loads(raw, parse_float=Decimal)
        if obj.get("status") != "ok" or not obj.get("data"):
            raise ValueError(path.name)
        d = obj["data"]
        if (d["symbol"], d["statement"], d["period"]) != match.groups():
            raise ValueError(path.name)
        hashes[ticker][path.name] = hashlib.sha256(raw).hexdigest()
        files[ticker].append((kind, d))
    if not files:
        raise ValueError("No statements")
    for ticker in sorted(files):
        yield dict(from_statements(ticker, files[ticker]), sha256=hashes[ticker])


def display(v):
    return f"{v:.6f}" if isinstance(v, Decimal) else str(v) if v is not None else "—"


def markdown(card):
    lines = [f"# {card['ticker']} · {card['template']}", "",
             f"{card['source_tier']} · latest-restated · NOT PIT · {card['unit']}",
             "Provisional parent PAT. Private research only. No investment recommendation.",
             card["cash_context"]]
    if card["cash_context"] == "RE_CYCLE_CONTEXT":
        lines.append("Read cash tests alongside land acquisition, advances and handover timing.")

    def table(title, values):
        if not values:
            return
        lines.extend(["", f"### {title}", "", "| Measure | Value | Status | Reason |", "|---|---:|---|---|"])
        for key, c in values.items():
            lines.append(f"| {key} | {display(c['value'])} | {c['status']} | {c['reason'] or ''} |")

    table("Matched history", card["summary"])
    for y, data in card["years"].items():
        lines.extend(["", f"## FY{y}", "", *("- "+s for s in data["notes"])])
        for block in ("core", "metrics", "sector"):
            table(block, data[block])
        for k, v in data["discovery"].items():
            lines.append(f"\n{k} · {v['status']} {' '.join(v['reasons'])}")
    for y, values in card["start_years"].items():
        table(f"CAGR from {y} {' '.join(values['flags'])}", {k: v for k, v in values.items() if k != "flags"})
    return "\n".join(lines)+"\n"


def run(account, out):
    out = out.resolve()
    if SCRATCH not in out.parents or out == SCRATCH or (out.exists() and any(out.iterdir())):
        raise ValueError("Use a fresh directory under worktree .stocklookup/scratch")
    cards = list(load(account))
    out.mkdir(parents=True, exist_ok=True)
    (out / "cards").mkdir()
    coverage, profiles = [], []
    for c in cards:
        ticker, years = c["ticker"], c["years"]
        path = out / "cards" / ticker
        data = json.dumps(c, default=float, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)
        path.with_suffix(".json").write_bytes((data+"\n").encode())
        path.with_suffix(".md").write_bytes(markdown(c).encode())
        cov = dict(ticker=ticker, form=c["template"], first_fy=min(years), last_fy=max(years), n_full=len(years))
        for key in ("parent_pat", "parent_equity", "cfo", "reported_capex", "total_debt", "eps", "ms36"):
            cov[key+"_n"] = sum(r["core"].get(key, {}).get("value") is not None for r in years.values())
            sources = {"parent_equity": {"nci", "total_equity"}, "total_debt": {"short", "long"}}
            cov[key] = ("SUSPECT" if any(sources.get(key, {key}).intersection(r["suspect"]) for r in years.values())
                        else "Y" if cov[key+"_n"] else "N")
        coverage.append(cov)
        profile = dict(ticker=ticker, cash_context=c["cash_context"], latest=max(years))
        for key, v in {**c["summary"], **{"latest_"+k: v for k, v in years[max(years)]["metrics"].items()}}.items():
            profile[key] = v["value"] if v["value"] is not None else v["status"]
            profile[key+"_status"] = v["status"]
        profiles.append(profile)
    for name, records in (("coverage", coverage), ("profile", profiles)):
        with (out / (name+".csv")).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    return len(cards)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=SCRATCH / "company-research-cards")
    args = parser.parse_args()
    print(run(args.input, args.out), "cards")
