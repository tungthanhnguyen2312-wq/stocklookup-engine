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
from stocklookup_core.decision.historical_evidence_utilization import load_audit_adjustment_evidence


def _snapshot_store():
    # The shared store imports the XLSX exporter. JSON-only reads never call it.
    from importlib.util import find_spec
    if find_spec("openpyxl") is None:
        from types import ModuleType
        from unittest.mock import patch
        with patch.dict(sys.modules, openpyxl=ModuleType("openpyxl")):
            from stocklookup_core.financial import vietstock_owner_snapshot_store
    else:
        from stocklookup_core.financial import vietstock_owner_snapshot_store
    return vietstock_owner_snapshot_store


def read_audits(root):
    store = _snapshot_store()
    store.verify_owner_rights(ROOT)
    root = root.resolve(strict=True)
    retained = root.parent.parent
    if store.store_root(retained) != root or not store.active_pointer_path(retained).is_file():
        raise ValueError("Expected active V-OWNER snapshot root")
    pin = store.resolve_active_snapshot(retained_root=retained, repo_root=ROOT)
    if not pin or pin["selection_source"] == "TRACKED_POLICY_FALLBACK":
        raise ValueError("Expected active V-OWNER snapshot")
    folder = Path(pin["folder"])
    store.verify_snapshot_metadata(folder, pin)
    digest = hashlib.sha256()
    fields = ("ticker", "period_label", "audit_status", "audit_opinion", "auditor",
              "vendor_audit_sign_date", "source_sha256")
    distinct = defaultdict(dict)
    with (folder / "observations.jsonl").open("rb") as stream:
        for line in stream:
            digest.update(line)
            row = json.loads(line)
            if row["period_label"].startswith(("Năm/", "6 tháng/")):
                key = tuple(row[k] for k in fields)
                distinct[row["ticker"]][key] = dict(zip(fields, key))
    if digest.hexdigest() != pin["rows_sha256"]:
        raise ValueError("V_OWNER_SNAPSHOT_HASH_MISMATCH")
    return {ticker: rows.values() for ticker, rows in distinct.items()}, pin["snapshot_identity"]


def read_reconciliation(folder):
    def records(name):
        with (folder / name).open(encoding="utf-8-sig", newline="") as stream:
            yield from csv.DictReader(stream)

    def key(row):
        return row["ticker"], int(row["year"]), row["field"]

    comparisons = {}
    for row in records("algolab_vs_verified_all.csv"):
        if row["cls"] == "DIFF":
            if key(row) in comparisons:
                raise ValueError(f"Duplicate comparison {key(row)}")
            comparisons[key(row)] = row
    decisions = defaultdict(list)
    for row in records("diff_classification.csv"):
        match = comparisons.pop(key(row), None)
        if not match or any(match[k] != row[k] for k in ("source", "ref", "algolab")):
            raise ValueError(f"Unmatched reconciliation {key(row)}")
        decisions[row["ticker"]].append(row)
    if comparisons:
        raise ValueError("Unclassified differences")
    return decisions


def load(account, rows=None, assumptions=None, session=None, audits=None, reconciliation=None,
         audit_adjustments=None):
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
        adj_entry = None
        if audit_adjustments is not None:
            t_adj = audit_adjustments["tickers"].get(ticker)
            adj_entry = {
                "source_tier": audit_adjustments["source_tier"],
                "source_sha256": audit_adjustments["source_sha256"],
                "verified_count": t_adj["verified_count"] if t_adj else 0,
                "partial_count": t_adj["partial_count"] if t_adj else 0,
                "summary_flags": list(t_adj["summary_flags"]) if t_adj else [],
                "observations": list(t_adj["observations"]) if t_adj else [],
            }
        yield dict(from_statements(ticker, files[ticker], index_row=(rows or {}).get(ticker),
                                   assumptions=assumptions, session=session,
                                   audit_rows=(audits or {}).get(ticker, ()),
                                   reconciliation=None if reconciliation is None else reconciliation.get(ticker, ()),
                                   audit_adjustments=adj_entry),
                   sha256=hashes[ticker])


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

    if "reconciliation" in card:
        rec = card["reconciliation"]
        counts = rec["counts"]
        lines.extend(["", "## Đối chiếu số liệu", "",
                      f"Thay {counts['replaced']} ô theo V-OWNER đã kiểm toán, ghi chú {counts['noted']} ô."])
        if rec["fiscal_year_flag"]:
            lines.append(f"{rec['fiscal_year_flag']} · {counts['calendar']} ô lệch niên độ. "
                         "Algolab tổng hợp theo năm dương lịch, không so sánh chuỗi nhiều năm.")
        for entry in rec["replaced_cells"]:
            lines.append(f"- FY{entry['fy']} {entry['field']} · {display(entry['old'])} → "
                         f"{display(entry['new'])} ({entry['category']})")
    evidence = card["audit_evidence"]
    lines.extend(["", "## Ý kiến kiểm toán (V-OWNER)", "",
                  evidence["source_tier"] + " · Dữ liệu nhà cung cấp, không phải báo cáo kiểm toán.",
                  "Cờ: " + (", ".join(card["audit_flags"]) or "—"), ""])
    if evidence["entries"]:
        lines.extend(["| Kỳ | Trạng thái | Ý kiến | Phân loại kỳ | Kiểm toán viên | Ngày ký |",
                      "|---|---|---|---|---|---|"])
        for entry in evidence["entries"]:
            for obs in entry["observations"]:
                cells = (entry["period_label"], obs["audit_status"], obs["audit_opinion"],
                         entry["opinion_class"], obs["auditor"], obs["vendor_audit_sign_date"])
                lines.append("| " + " | ".join(display(v).replace("|", r"\|").replace("\n", " ")
                                               for v in cells) + " |")
    if "audit_adjustment_evidence" in card:
        adj = card["audit_adjustment_evidence"]
        lines.extend(["", "## Điều chỉnh kiểm toán (BCTC gốc)", "",
                      f"{adj['source_tier']} · verified={adj['verified_count']}, partial={adj['partial_count']} · "
                      f"flags: {', '.join(adj['summary_flags']) or '—'}"])
        if adj["observations"]:
            lines.extend(["", "| FY | Scope | Status | Total PAT (Pre → Aud) | Diff % | Parent PAT (Pre → Aud) | Opinion | Class |",
                          "|---:|---|---|---|---|---|---|---|"])
            for obs in adj["observations"]:
                tp, pp = obs["total_pat"], obs["parent_pat"]
                t_pre = display(tp["pre_audit"]) if tp["pre_audit"] is not None else tp["pre_audit_status"]
                t_aud = display(tp["audited"]) if tp["audited"] is not None else tp["audited_status"]
                p_pre = display(pp["pre_audit"]) if pp["pre_audit"] is not None else pp["pre_audit_status"]
                p_aud = display(pp["audited"]) if pp["audited"] is not None else pp["audited_status"]
                lines.append(
                    f"| {obs['fiscal_year']} | {obs['statement_scope']} | {obs['verification_status']} | "
                    f"{t_pre} → {t_aud} | {display(tp['diff_pct'])} | "
                    f"{p_pre} → {p_aud} | {obs['audit_opinion']} | {obs['discrepancy_class']} |"
                )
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
        if grid.get("required_inputs"):
            lines.append("\nReverse DCF inputs: " + ", ".join(grid["required_inputs"]) + " · missing: "
                         + (", ".join(grid["missing_inputs"]) or "—"))
        if "per_share" in lens:
            ps = lens["per_share"]
            lines.extend(["", "## Per-share economics and dilution", "",
                          f"Issued common shares = common-share capital / par {display(ps['par_value_vnd'])} VND; "
                          "cross-check parent PAT / basic EPS (annual only).", "",
                          "| FY | Issued shares | Status | EPS-implied shares | Gap | Flags |", "|---|---:|---|---:|---:|---|"])
            for y in ps["years"]:
                i, e = y["issued_common_shares"], y["eps_implied_shares"]
                lines.append(f"| {y['fy']} | {display(i['value'])} | {i['status']} {i['reason'] or ''} | "
                             f"{display(e['value'])} | {display(y['basis_gap']['value'])} | {', '.join(y['flags'])} |")
            growth = {"dilution_cagr": ps["dilution_cagr"]}
            growth.update({f"{k} drag ({v.get('start')}-{v.get('end')})": v for k, v in ps["growth"].items()})
            table("Dilution and per-share growth gap", growth)
        if "enterprise_value" in lens:
            ev = lens["enterprise_value"]
            table(f"EV/EBITDA · FY{ev['fiscal_year']} · VND billion",
                  {"EBITDA": ev["ebitda"][ev["fiscal_year"]], "EV": ev["enterprise_value"],
                   "EV/EBITDA": ev["ev_ebitda"]})
    for y, data in card["years"].items():
        lines.extend(["", f"## FY{y}", "", *("- "+s for s in data["notes"])])
        for block in ("core", "metrics", "sector"):
            table(block, data[block])
        for k, v in data["discovery"].items():
            lines.append(f"\n{k} · {v['status']} {' '.join(v['reasons'])}")
    for y, values in card["start_years"].items():
        table(f"CAGR from {y} {' '.join(values['flags'])}", {k: v for k, v in values.items() if k != "flags"})
    return "\n".join(lines)+"\n"


def run(account, out, valuation_index=None, assumptions=None, vowner_snapshot_root=None,
        reconciliation_dir=None, audit_adjustments_dir=None):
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
    audits, identity = read_audits(vowner_snapshot_root) if vowner_snapshot_root else ({}, None)
    decisions = read_reconciliation(reconciliation_dir) if reconciliation_dir is not None else None
    audit_adj = load_audit_adjustment_evidence(audit_adjustments_dir) if audit_adjustments_dir is not None else None
    cards = list(load(account, rows, grid, index.get("session"), audits, decisions, audit_adj))
    for card in cards:
        card["audit_evidence"]["snapshot_identity"] = identity
        card["valuation"]["index_sha256"] = digest
        sources = {"statements": dict(sorted((card.get("sha256") or {}).items()))}
        if digest:
            sources["valuation_index"] = digest
        if audit_adj is not None:
            sources["audit_adjustment_evidence"] = audit_adj["source_sha256"]
        card["valuation"]["sources"] = sources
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
        profile["latest_annual_opinion_class"] = c["audit_evidence"]["latest_annual_opinion_class"]
        profile["audit_flags"] = "|".join(c["audit_flags"])
        if "reconciliation" in c:
            rec = c["reconciliation"]
            profile.update(reconciled_cells=rec["counts"]["replaced"], fiscal_year_flag=rec["fiscal_year_flag"])
        if "audit_adjustment_evidence" in c:
            adj = c["audit_adjustment_evidence"]
            profile.update(
                audit_adj_verified_n=adj["verified_count"],
                audit_adj_partial_n=adj["partial_count"],
                audit_adj_flags="|".join(adj["summary_flags"]),
            )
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
    parser.add_argument("--vowner-snapshot-root", type=Path)
    parser.add_argument("--reconciliation-dir", type=Path)
    parser.add_argument("--audit-adjustments-dir", type=Path)
    parser.add_argument("--assumptions", type=Path)
    parser.add_argument("--out", type=Path, default=SCRATCH / "company-research-cards")
    args = parser.parse_args()
    print(run(args.input, args.out, args.valuation_index, args.assumptions, args.vowner_snapshot_root,
              args.reconciliation_dir, args.audit_adjustments_dir), "cards")
