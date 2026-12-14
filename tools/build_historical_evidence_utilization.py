"""CLI to build structured audit-adjustment, delisting taxonomy, and Value Trap research outputs."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from stocklookup_core.decision.historical_evidence_utilization import (
    CORE_HOLDINGS_PRIORITY,
    build_value_trap_diagnostics,
    load_audit_adjustment_evidence,
    load_delisting_taxonomy,
    sha256_file,
)


def _write_json(path: Path, payload: dict) -> None:
    text = json.dumps(payload, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n"
    path.write_bytes(text.encode("utf-8"))


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _render_report_md(
    audit_idx: dict,
    delist_tax: dict,
    vt_diag: dict,
    card_tickers: set[str],
) -> str:
    ac = audit_idx["counts"]
    dc = delist_tax["counts"]
    vc = vt_diag["counts"]
    lines = [
        "# Historical Evidence Utilization & Value Trap Research Report (2026-12-14)",
        "",
        "PRIVATE RETROSPECTIVE RESEARCH · LATEST RESTATED / OFFICIAL POST-AUDIT · NOT PIT · NOT INVESTMENT ADVICE",
        "",
        "## 1. Audit-Adjustment Evidence (`historical_audit_adjustment_evidence/v1`)",
        f"- Total observations: **{ac['total_observations']}** ({ac['verified_observations']} `VERIFIED`, {ac['partial_observations']} `PARTIAL`) across **{ac['unique_tickers']}** unique tickers.",
        f"- By audit opinion: `{json.dumps(ac['by_opinion'], ensure_ascii=False)}`",
        f"- By discrepancy class: `{json.dumps(ac['by_discrepancy_class'], ensure_ascii=False)}`",
        "",
        "### Core Holdings & Research-Universe Highlights",
        "| Ticker | FY | Scope | Status | Pre-Audit Total PAT | Audited Total PAT | Diff % | Pre-Audit Parent PAT | Audited Parent PAT | Parent Diff % | Opinion | Class |",
        "|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    priority_order = list(CORE_HOLDINGS_PRIORITY) + sorted(
        t for t in audit_idx["tickers"] if t in card_tickers and t not in CORE_HOLDINGS_PRIORITY
    )
    for t in priority_order:
        entry = audit_idx["tickers"].get(t)
        if not entry:
            continue
        for o in entry["observations"]:
            tp, pp = o["total_pat"], o["parent_pat"]
            lines.append(
                f"| {t} | {o['fiscal_year']} | {o['statement_scope']} | {o['verification_status']} | "
                f"{tp['pre_audit'] if tp['pre_audit'] is not None else tp['pre_audit_status']} | "
                f"{tp['audited'] if tp['audited'] is not None else tp['audited_status']} | "
                f"{tp['diff_pct'] if tp['diff_pct'] is not None else '—'} | "
                f"{pp['pre_audit'] if pp['pre_audit'] is not None else pp['pre_audit_status']} | "
                f"{pp['audited'] if pp['audited'] is not None else pp['audited_status']} | "
                f"{pp['diff_pct'] if pp['diff_pct'] is not None else '—'} | "
                f"{o['audit_opinion']} | {o['discrepancy_class']} |"
            )

    lines.extend(
        [
            "",
            "## 2. Compulsory Delisting Taxonomy (`historical_delisting_taxonomy/v1`)",
            f"- Total records: **{dc['total_records']}** ({dc['official_count']} `OFFICIAL`, {dc['partial_count']} `PARTIAL` — `HOSE:ATG`).",
            f"- By track: `{json.dumps(dc['by_track'], ensure_ascii=False)}`",
            f"- By exchange: `{json.dumps(dc['by_exchange'], ensure_ascii=False)}`",
            f"- By reason bucket: `{json.dumps(dc['by_reason_bucket'], ensure_ascii=False)}`",
            f"- Overlap with audit-adjustment dataset: `{', '.join(dc['audit_adjustment_overlaps']) or 'None'}`",
        ]
    )
    if delist_tax.get("control_group_context"):
        cg = delist_tax["control_group_context"]
        lines.extend(
            [
                f"- Control group (`{cg['source_file']}`, {cg['window']}): {cg['market_baseline_reference']}.",
                f"  - Caveat: {cg['caveat']}",
            ]
        )

    lines.extend(
        [
            "",
            "## 3. Value Trap vs Temporary Deficit Diagnostics (`value_trap_research_diagnostics/v1`)",
            f"- Total Research Cards diagnosed: **{vc['total_cards']}**",
            f"- By diagnostic bucket: `{json.dumps(vc['by_bucket'], ensure_ascii=False)}`",
            "",
            "| Ticker | Core | Bucket | Cycle | CFO/PAT | Med ROE | Cons P/B | Parent P/B | Signals | Counter-Evidence | Unresolved Gaps |",
            "|---|---|---|---|---:|---:|---:|---:|---|---|---|",
        ]
    )
    for t, d in vt_diag["tickers"].items():
        def fmt(v):
            return f"{v:.2f}" if isinstance(v, (int, float)) else "—"

        lines.append(
            f"| {t} | {'Y' if d['is_core_holding'] else ''} | {d['diagnostic_bucket']} | "
            f"{d['investment_cycle'] or '—'} | {fmt(d['cfo_to_pat'])} | {fmt(d['median_parent_roe'])} | "
            f"{fmt(d['consolidated_pb'])} | {fmt(d['parent_pb'])} | "
            f"{'; '.join(d['observed_signals']) or '—'} | "
            f"{'; '.join(d['counter_evidence']) or '—'} | "
            f"{'; '.join(d['unresolved_gaps']) or '—'} |"
        )

    lines.extend(["", "## 4. Selection Bias & Methodological Limitations"])
    for item in vt_diag["selection_bias_and_limitations"]:
        lines.append(f"- {item}")
    return "\n".join(lines) + "\n"


def run_build(
    audit_adj_dir: Path,
    delist_dir: Path,
    cards_dir: Path,
    out_dir: Path,
    duet_control_csv: Path | None = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_idx = load_audit_adjustment_evidence(audit_adj_dir)
    delist_tax = load_delisting_taxonomy(delist_dir, audit_idx, duet_control_csv)

    cards_path = cards_dir / "cards" if (cards_dir / "cards").is_dir() else cards_dir
    cards_by_ticker = {}
    for p in sorted(cards_path.glob("*.json")):
        obj = json.loads(p.read_bytes().decode("utf-8"))
        cards_by_ticker[obj["ticker"]] = obj

    vt_diag = build_value_trap_diagnostics(cards_by_ticker, audit_idx, delist_tax)

    _write_json(out_dir / "audit_adjustment_evidence_index.json", audit_idx)
    _write_json(out_dir / "delisting_taxonomy_190.json", delist_tax)
    _write_json(out_dir / "value_trap_research_diagnostics_49.json", vt_diag)
    # Canonical name the private research view binds (identical bytes).
    _write_json(out_dir / "value_trap_research_diagnostics.json", vt_diag)

    overlay_rows = []
    for t, entry in audit_idx["tickers"].items():
        if t not in cards_by_ticker and t not in CORE_HOLDINGS_PRIORITY:
            continue
        for o in entry["observations"]:
            overlay_rows.append(
                {
                    "ticker": t,
                    "fiscal_year": o["fiscal_year"],
                    "statement_scope": o["statement_scope"],
                    "verification_status": o["verification_status"],
                    "discrepancy_class": o["discrepancy_class"],
                    "pre_audit_npat_total": o["total_pat"]["pre_audit"],
                    "audited_npat_total": o["total_pat"]["audited"],
                    "diff_pct_npat_total": o["total_pat"]["diff_pct"],
                    "pre_audit_npat_parent": o["parent_pat"]["pre_audit"],
                    "audited_npat_parent": o["parent_pat"]["audited"],
                    "diff_pct_npat_parent": o["parent_pat"]["diff_pct"],
                    "audit_opinion": o["audit_opinion"],
                    "is_going_concern_eom": o["is_going_concern_eom"],
                    "is_regulatory_enforcement": o["is_regulatory_enforcement"],
                    "accounting_cause_category": o["accounting_cause_category"] or "",
                    "summary_flags": "|".join(entry["summary_flags"]),
                }
            )
    _write_csv(
        out_dir / "audit_adjustment_research_universe_overlay.csv",
        [
            "ticker", "fiscal_year", "statement_scope", "verification_status",
            "discrepancy_class", "pre_audit_npat_total", "audited_npat_total",
            "diff_pct_npat_total", "pre_audit_npat_parent", "audited_npat_parent",
            "diff_pct_npat_parent", "audit_opinion", "is_going_concern_eom",
            "is_regulatory_enforcement", "accounting_cause_category", "summary_flags",
        ],
        overlay_rows,
    )

    delist_rows = [
        {
            "ticker": r["ticker"],
            "exchange": r["exchange"],
            "effective_date": r["effective_date"],
            "effective_year": r["effective_year"],
            "status": r["status"],
            "delisting_track": r["delisting_track"],
            "reason_bucket": r["reason_bucket"],
            "observable_pre_event_signals": "|".join(r["observable_pre_event_signals"]),
            "moved_to_upcom": r["moved_to_upcom"],
            "in_audit_adjustment_dataset": r["in_audit_adjustment_dataset"],
            "stated_legal_reason": r["stated_legal_reason"],
        }
        for r in delist_tax["records"]
    ]
    _write_csv(
        out_dir / "delisting_taxonomy_190.csv",
        [
            "ticker", "exchange", "effective_date", "effective_year", "status",
            "delisting_track", "reason_bucket", "observable_pre_event_signals",
            "moved_to_upcom", "in_audit_adjustment_dataset", "stated_legal_reason",
        ],
        delist_rows,
    )

    vt_rows = [
        {
            "ticker": d["ticker"],
            "is_core_holding": d["is_core_holding"],
            "template": d["template"],
            "cash_context": d["cash_context"],
            "history_years_count": d["history_years_count"],
            "diagnostic_bucket": d["diagnostic_bucket"],
            "investment_cycle": d["investment_cycle"] or "",
            "cfo_to_pat": d["cfo_to_pat"] if d["cfo_to_pat"] is not None else "",
            "median_parent_roe": d["median_parent_roe"] if d["median_parent_roe"] is not None else "",
            "consolidated_pb": d["consolidated_pb"] if d["consolidated_pb"] is not None else "",
            "parent_pb": d["parent_pb"] if d["parent_pb"] is not None else "",
            "nci_equity_share": d["nci_equity_share"] if d["nci_equity_share"] is not None else "",
            "observed_signals": "|".join(d["observed_signals"]),
            "counter_evidence": "|".join(d["counter_evidence"]),
            "unresolved_gaps": "|".join(d["unresolved_gaps"]),
            "evidence_requirement": d.get("evidence_requirement") or "",
        }
        for d in vt_diag["tickers"].values()
    ]
    _write_csv(
        out_dir / "value_trap_research_diagnostics_49.csv",
        [
            "ticker", "is_core_holding", "template", "cash_context", "history_years_count",
            "diagnostic_bucket", "investment_cycle", "cfo_to_pat", "median_parent_roe",
            "consolidated_pb", "parent_pb", "nci_equity_share",
            "observed_signals", "counter_evidence", "unresolved_gaps", "evidence_requirement",
        ],
        vt_rows,
    )

    report_md = _render_report_md(audit_idx, delist_tax, vt_diag, set(cards_by_ticker))
    (out_dir / "RESEARCH_UTILIZATION_REPORT_20261214.md").write_bytes(report_md.encode("utf-8"))

    checksums = []
    for p in sorted(out_dir.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            checksums.append(f"{sha256_file(p)}  {p.name}")
    (out_dir / "SHA256SUMS.txt").write_bytes(("\n".join(checksums) + "\n").encode("utf-8"))

    return {
        "audit_observations": audit_idx["counts"]["total_observations"],
        "delisting_records": delist_tax["counts"]["total_records"],
        "value_trap_cards": vt_diag["counts"]["total_cards"],
        "out_dir": str(out_dir),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-adj-dir", type=Path, required=True)
    parser.add_argument("--delist-dir", type=Path, required=True)
    parser.add_argument("--cards-dir", type=Path, required=True)
    parser.add_argument("--duet-control-csv", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    res = run_build(
        args.audit_adj_dir,
        args.delist_dir,
        args.cards_dir,
        args.out_dir,
        args.duet_control_csv,
    )
    print(json.dumps(res, separators=(",", ":")))


if __name__ == "__main__":
    main()
