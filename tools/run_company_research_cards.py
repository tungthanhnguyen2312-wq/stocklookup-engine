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

from stocklookup_core.decision.company_research_cards import from_statements, peer_tables


def load(account, rows=None, assumptions=None, session=None):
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
        yield dict(from_statements(ticker, files[ticker], index_row=(rows or {}).get(ticker),
                                   assumptions=assumptions, session=session), sha256=hashes[ticker])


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
    if "valuation" in card:
        lens = card["valuation"]
        books = lens["books"]
        lines.extend(["", "## Valuation lens", "",
                      f"{lens['sector']} · {lens['hierarchy']} · session {lens['session']}",
                      f"Index {books['consolidated_pb']['period']} vs provisional FY{lens['fiscal_year']} parent",
                      "", "| Consolidated P/B | Parent P/B | NCI / equity |", "|---|---|---|",
                      "| " + " | ".join(display(books[k]["value"]) for k in (
                          "consolidated_pb", "parent_pb", "nci_equity_share")) + " |"])

        def valuation_table(title, measures):
            table(title, {k: dict(v, status=v["class"]+" / "+v["status"]) for k, v in measures.items()})

        valuation_table("Book bases", books)
        valuation_table("Own history · rank 1 is highest", {
            f"{k} (n={v.get('n', 0)})": v for k, v in lens["positions"].items()})
        for name, window in lens["windows"].items():
            valuation_table(name+" · "+", ".join(map(str, window["years"])), window["measures"])
        grid = lens["reverse_dcf"]
        valuation_table("Reverse DCF", {"grid": grid})
        for s in grid.get("scenarios", []):
            valuation_table(f"r={s['r']} N={s['N']} g_T={s['g_T']} · {s['windows']} windows",
                            {k: s[k] for k in ("growth", "headroom")})
    for y, data in card["years"].items():
        lines.extend(["", f"## FY{y}", "", *("- "+s for s in data["notes"])])
        for block in ("core", "metrics", "sector"):
            table(block, data[block])
        for k, v in data["discovery"].items():
            lines.append(f"\n{k} · {v['status']} {' '.join(v['reasons'])}")
    for y, values in card["start_years"].items():
        table(f"CAGR from {y} {' '.join(values['flags'])}", {k: v for k, v in values.items() if k != "flags"})
    return "\n".join(lines)+"\n"


def run(account, out, valuation_index=None, assumptions=None):
    out = out.resolve()
    if SCRATCH not in out.parents or out == SCRATCH or (out.exists() and any(out.iterdir())):
        raise ValueError("Use a fresh directory under worktree .stocklookup/scratch")
    index, rows, digest = {}, {}, None
    if valuation_index is not None:
        raw = valuation_index.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        index = json.loads(raw, parse_float=Decimal)
        if (index.get("contract_version") != "private_local_valuation_index/v1"
                or index.get("status") != "AVAILABLE" or not index.get("session")):
            raise ValueError("Expected available private local valuation index v1")
        rows = {r["ticker"]: r for r in index["rows"]}
        if len(rows) != len(index["rows"]):
            raise ValueError("Duplicate index ticker")
    grid = json.loads(assumptions.read_bytes(), parse_float=Decimal) if assumptions else None
    if assumptions and grid is None:
        raise ValueError("Expected Owner grid")
    cards = list(load(account, rows, grid, index.get("session")))
    for card in cards:
        card["valuation"]["index_sha256"] = digest
    out.mkdir(parents=True, exist_ok=True)
    peers = peer_tables(cards)
    (out / "peers.json").write_bytes((json.dumps(peers, default=float, allow_nan=False, indent=2)+"\n").encode())
    lines = ["# Private sector peers · five fiscal years · descriptive only"]
    for sector, records in peers.items():
        lines.extend(["", "## "+sector, "", "| Ticker | Parent P/B | Mean ROE | EPS P/E | ROE P/E | Margin P/E |",
                      "|---|---|---|---|---|---|"])
        for record in records:
            cells = [display(v["value"])+" "+v["class"]+" / "+v["status"]
                     for key, v in record.items() if key != "ticker"]
            lines.append("| "+record["ticker"]+" | "+" | ".join(cells)+" |")
    (out / "peers.md").write_bytes(("\n".join(lines)+"\n").encode())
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
    parser.add_argument("--valuation-index", type=Path)
    parser.add_argument("--assumptions", type=Path)
    parser.add_argument("--out", type=Path, default=SCRATCH / "company-research-cards")
    args = parser.parse_args()
    print(run(args.input, args.out, args.valuation_index, args.assumptions), "cards")
