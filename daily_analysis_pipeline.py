"""Sequential canonical post-session analysis pipeline."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

from stocklookup_core.evidence.freshness_history import freshness_envelope
from stocklookup_core.evidence.runtime_paths import RUNTIME_ROOT_ENV

try:
    from stocklookup_core.acquisition.artifact_io import atomic_write_json
except ImportError:
    from stock_core_private.atomic_io import atomic_write_json

try:
    from stocklookup_core.acquisition.artifact_io import (
        EventOutcome,
        EventStage,
        build_observability_event,
        emit_observability_event,
    )
except ImportError:
    try:
        from stock_core_private.observability_events import (
            EventOutcome,
            EventStage,
            build_observability_event,
            emit_observability_event,
        )
    except ImportError:
        EventOutcome = EventStage = build_observability_event = emit_observability_event = None

SCRIPT_DIR = Path(__file__).resolve().parent
# vn_stock_pipeline.EXIT_REFUSED_UNGOVERNED_PROVIDER (kept literal: this orchestrator never imports
# the provider adapter).
LEGACY_PROVIDER_REFUSED_EXIT_CODE = 4
DEFAULT_TICKERS = [
    "POW",
    "SSI",
    "HPG",
    "EVF",
    "PAN",
    "PNJ",
    "QNS",
    "PDR",
    "GEX",
]
REQUIRED = ("screen_snapshot.csv", "screen_snapshot_live.csv", "market_breadth.csv",
            "analysis_latest.json", "analysis_latest.md", "Market_Scan.csv", "Market_Scan.md",
            "Focus_Analysis.md", "ta_signals.csv", "ta_signals.json", "macro_snapshot.csv",
            "news_latest.csv", "analysis_bundle.json", "bundle_manifest.json")
DEPS = {"screen_snapshot_live.csv": ("screen_snapshot.csv",),
        "market_breadth.csv": ("screen_snapshot.csv",),
        "ta_signals.csv": ("screen_snapshot.csv",), "ta_signals.json": ("ta_signals.csv",),
        "analysis_latest.json": ("screen_snapshot_live.csv", "ta_signals.csv"),
        "analysis_latest.md": ("analysis_latest.json",), "Market_Scan.csv": ("screen_snapshot_live.csv", "ta_signals.csv"), "Market_Scan.md": ("Market_Scan.csv",),
        "Focus_Analysis.md": ("screen_snapshot_live.csv", "market_breadth.csv", "macro_snapshot.csv", "news_latest.csv"),
        "analysis_bundle.json": ("screen_snapshot_live.csv", "market_breadth.csv", "ta_signals.csv", "analysis_latest.json", "Focus_Analysis.md", "macro_snapshot.csv", "news_latest.csv")}

MANDATORY_SUBSOURCE_FRESHNESS = {
    "vnstock_metadata_snapshot": {"domain": "vnstock_metadata_snapshot", "table": "metadata", "column": "updated"},
}

def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""): h.update(block)
    return h.hexdigest()

def inspect(root: Path, names: Sequence[str] = REQUIRED) -> dict[str, dict]:
    """`freshness_status` here is an artifact-presence + mtime-ordering build-dependency signal
    (gates whether this pipeline run may proceed to the next step), never a claim about
    market/business data freshness -- the only consumers are this module's own main() and its
    own tests. `modified_time` is raw filesystem mtime, named honestly; `data_as_of`/session
    identity for published artifacts comes from bundle_manifest.json's content-derived
    freshness.reference_session (see release_session_contract.py), never from here."""
    report = {}
    for name in names:
        p = root / name
        item = {"path": str(p), "exists": p.is_file(), "freshness_status": "missing", "dependency_status": "not_checked"}
        if p.is_file():
            st = p.stat(); item.update(size=st.st_size, modified_time=datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat(timespec="seconds"), sha256=digest(p), freshness_status="fresh")
        report[name] = item
    for name, deps in DEPS.items():
        if name not in report:
            continue
        item = report[name]
        if not item["exists"]: item["dependency_status"] = "missing_artifact"; continue
        stale = [dep for dep in deps if not report[dep]["exists"] or (root / name).stat().st_mtime < (root / dep).stat().st_mtime]
        item["dependency_status"] = "stale" if stale else "ok"
        if stale: item.update(freshness_status="stale_dependency", stale_dependencies=stale)
    return report

def upstream_ok(root: Path) -> tuple[bool, dict[str, dict]]:
    report = inspect(root, REQUIRED[:-2])
    return all(x["freshness_status"] == "fresh" for x in report.values()), report

def subsource_as_of(root: Path, table: str, column: str) -> str | None:
    """Read-only MAX(column) probe for one DB-resident sub-source."""
    db_path = root / "vn_stock.db"
    if not db_path.is_file():
        return None
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
        row = conn.execute(f"SELECT MAX({column}) FROM {table}").fetchone()
        return row[0] if row else None
    except sqlite3.DatabaseError:
        return None
    finally:
        conn.close()

def check_subsource_freshness(root: Path, reference_at: datetime, matrix: dict = MANDATORY_SUBSOURCE_FRESHNESS) -> dict:
    """Mandatory sub-source freshness gate."""
    envelopes = {}
    for name, spec in matrix.items():
        as_of = subsource_as_of(root, spec["table"], spec["column"])
        envelopes[name] = freshness_envelope(domain=spec["domain"], as_of_date=as_of, generated_at=as_of,
                                             source=f"{spec['table']}.{spec['column']}", reference_at=reference_at)
    blocked = any(e["freshness_status"] == "stale" for e in envelopes.values())
    return {"reference_at": reference_at.isoformat(timespec="seconds"), "sources": envelopes, "blocked": blocked}

def run(name: str, command: list[str], env: dict[str, str], runner: Callable, root: Path | None = None) -> dict:
    started, tick = now(), time.monotonic()
    result = runner(command, cwd=SCRIPT_DIR, env=env, check=False)
    record = {"name": name, "command": command, "started_at": started, "ended_at": now(), "exit_code": result.returncode, "duration_seconds": round(time.monotonic()-tick, 3)}
    print(f"[daily_analysis] {name}: exit={result.returncode} duration={record['duration_seconds']}s", flush=True)

    if root and build_observability_event and emit_observability_event:
        try:
            stage = EventStage.ARTIFACT_GENERATION
            if name == "verify_bundle":
                stage = EventStage.MANIFEST_VERIFICATION
            elif name == "publish_dashboard":
                stage = EventStage.PUBLISH_DASHBOARD

            outcome = EventOutcome.SUCCESS if result.returncode == 0 else EventOutcome.FAILED
            ev = build_observability_event(
                stage,
                outcome,
                artifact_filename=name,
                reason=f"step_{name}_failed_exit_{result.returncode}" if result.returncode else None,
                target_path=root / name,
                provenance={"duration_seconds": record["duration_seconds"]},
            )
            emit_observability_event(ev, root / "logs" / "observability_events.jsonl")
        except Exception:
            pass

    if result.returncode == LEGACY_PROVIDER_REFUSED_EXIT_CODE and name == "price_update":
        # APPROVED_PROVIDER_BUILD_AND_EXECUTION_BOUNDARY_V1: `vn_stock_pipeline.py update` refuses to
        # run vnstock under the core interpreter. Report the refusal and its migration path, not a
        # generic step failure.
        from provider_execution_guard import legacy_operator_refusal

        raise RuntimeError(f"{name} refused: {legacy_operator_refusal('daily_analysis_pipeline.legacy_price_update')}")
    if result.returncode:
        raise RuntimeError(f"{name} failed with exit code {result.returncode}")
    return record

def steps(args: argparse.Namespace, tickers: list[str]) -> list[tuple[str, list[str]]]:
    py = sys.executable
    result = []
    def producer_script(name: str) -> str:
        return str(SCRIPT_DIR / name)

    if not args.skip_price_update:
        raise RuntimeError("RETIRED_PROVIDER:legacy_price_update; use stocklookup.ps1 daily for DNSE acquisition")
    if not args.skip_macro:
        result.append(("macro_sync", [py, producer_script("macro_sync.py")]))
    if not args.skip_news:
        result.append(("news_sync", [py, producer_script("news_sync.py")]))

    base = [
        ("indicators", [py, producer_script("vn_indicators.py")]),
        ("candle_scan", [py, producer_script("candle_scan.py")]),
        ("strategy_all", [py, producer_script("stock_analyzer.py"), "--strategy", "all"]),
        ("market_scan", [py, producer_script("stock_analyzer.py"), "--scan-market"]),
        ("focus_analysis", [py, producer_script("stock_analyzer.py"), "--tickers", *tickers]),
        ("export_bundle", [py, producer_script("export_ai_bundle.py"), "--tickers", ",".join(tickers)]),
    ]
    res = result + base
    if getattr(args, "publish_dashboard", False):
        cmd = [py, producer_script("publish_dashboard.py")]
        if getattr(args, "live_publish", False):
            cmd.append("--live")
        res.append(("publish_dashboard", cmd))
    return res

def enrich(root: Path, tickers: list[str], executed: list[dict], report: dict[str, dict]) -> None:
    path = root / "bundle_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    session = json.loads((root / "analysis_bundle.json").read_text(encoding="utf-8")).get("reference_session_date")
    manifest.update(
        schema_version="1.2.0",
        runtime_root=str(root),
        session_date=session,
        daily_analysis={"generated_at": now(), "command_step_order": executed, "watchlist": tickers},
        artifact_verification=report,
        overall_verification_result="passed",
        subsource_freshness=check_subsource_freshness(root, datetime.now(timezone.utc)),
    )
    atomic_write_json(path, manifest)

def parse(argv=None):
    p = argparse.ArgumentParser(description="Run canonical daily analysis sequentially.")
    p.add_argument("--runtime-root", default=None, help="Dashboard runtime root. Defaults to STOCK_LOOKUP_RUNTIME_ROOT.")
    p.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    p.add_argument("--skip-price-update", action="store_true")
    p.add_argument("--skip-macro", action="store_true")
    p.add_argument("--skip-news", action="store_true")
    p.add_argument("--publish-dashboard", action="store_true", help="Trigger dashboard publisher step post-export")
    p.add_argument("--live-publish", action="store_true", help="Run dashboard publisher in live mode")
    p.add_argument("--verify-only", action="store_true")
    p.add_argument("--session", default=None, help="Explicit market session YYYY-MM-DD. Optional with --canonical-post-close (resolved by Phase A). Ignored by the LEGACY_NON_CANONICAL VCI/KBS step list.")
    p.add_argument("--canonical-post-close", action="store_true",
                    help="Run the canonical DNSE-based daily operation (Phase A eligibility, one P3F9B "
                         "acquisition, Phase B completion, current research, Canonical Daily Producer, "
                         "runtime + trusted-subset materialization). Never falls back to vn_stock_pipeline.py.")
    p.add_argument("--defer-tactical-shadow", action="store_true",
                   help="Defer the retained-only tactical shadow collector from Canonical Daily.")
    p.add_argument("--complete-publication", action="store_true",
                    help="After local/session gates, delegate to tools/release_orchestrator.py all "
                         "--live --expected-session <session> --complete-publication. Requires --canonical-post-close.")
    p.add_argument("--requested-at", default=None, help="ISO-8601 evaluation instant for --canonical-post-close. Defaults to now in Asia/Ho_Chi_Minh.")
    p.add_argument("--working-dates-path", default=None, help="Retained DNSE working_dates JSON for --canonical-post-close.")
    p.add_argument("--offline", action="store_true", help="Never probe DNSE working_dates; require --working-dates-path.")
    p.add_argument("--allow-provider-probe", action="store_true", help="Permit exactly one working_dates GET.")
    p.add_argument("--web-dir", default=None, help="Dashboard checkout for --complete-publication.")
    p.add_argument("--out-dir", default=None, help="Daily-operation artifact root; defaults to operations-review.")
    p.add_argument("--retained-evidence-root", default=None, help="Immutable retained-evidence root; defaults to the producer checkout.")
    p.add_argument("--output-root", default=None, help="Operation/Level-2 output root; defaults to the producer checkout.")
    p.add_argument("--no-new-provider-acquisition", action="store_true", help="Fail before execution if resume requires any provider acquisition.")
    p.add_argument("--preflight", action="store_true", help="Print canonical Daily execution-environment facts and exit without acquisition.")
    p.add_argument("--workers", type=int, default=12, help="Parallel DNSE fetch workers; only used by --canonical-post-close.")
    return p.parse_args(argv)

def main(argv=None, runner=subprocess.run) -> int:
    args = parse(argv)
    from stocklookup_core.evidence.runtime_paths import RUNTIME_ROOT_ENV, runtime_root as resolve_runtime_root
    if args.complete_publication and not args.canonical_post_close:
        print("[daily_analysis] --complete-publication requires --canonical-post-close", file=sys.stderr)
        return 2
    if args.defer_tactical_shadow and (not args.canonical_post_close or args.complete_publication):
        print("[daily_analysis] --defer-tactical-shadow requires local Canonical Daily", file=sys.stderr)
        return 2
    if args.canonical_post_close:
        from daily_execution_environment import format_preflight, preflight_canonical_daily
        from stocklookup_core.decision.daily_session_level2_package import resolve_level2_session
        intended_session = resolve_level2_session(args.session)["session"]
        preflight = preflight_canonical_daily(
            SCRIPT_DIR,
            session=intended_session,
            runtime_root=args.runtime_root,
            retained_evidence_root=args.retained_evidence_root,
            output_root=args.output_root,
            no_new_provider_acquisition=args.no_new_provider_acquisition,
        )
        if args.preflight or preflight["status"] != "PASS":
            print(format_preflight(preflight))
        if preflight["status"] != "PASS":
            return 2
        if args.preflight:
            return 0
        root = Path(preflight["roots"]["runtime_root"])
    elif args.runtime_root:
        root = Path(args.runtime_root).expanduser().resolve()
    elif os.environ.get(RUNTIME_ROOT_ENV, "").strip():
        root = resolve_runtime_root()
    else:
        print(f"[daily_analysis] --runtime-root or {RUNTIME_ROOT_ENV} is required", file=sys.stderr)
        return 2
    if not root.is_dir():
        print(f"[daily_analysis] runtime root does not exist: {root}", file=sys.stderr)
        return 2
    if args.canonical_post_close:
        from canonical_daily_operation import (
            OPERATING_MODE_DIAGNOSTIC,
            OPERATING_MODE_ORDINARY_DAILY,
            CanonicalDailyOperationError,
            NOT_READY_STAGES,
            format_owner_daily_status,
            print_daily_operation_handoff,
            run_canonical_daily_operation,
        )
        from stocklookup_core.evidence.completed_market_session_gate import load_json_mapping, parse_requested_at
        from stocklookup_core.acquisition.vn_time import vn_now
        probe = bool(args.allow_provider_probe) and not args.offline
        if not args.offline and args.working_dates_path is None and not args.allow_provider_probe:
            probe = True
        instant = parse_requested_at(args.requested_at) if args.requested_at else vn_now()
        # Any diagnostic/override flag makes this a DIAGNOSTIC_OVERRIDE operation, which can never be
        # offered to M1 live acceptance (canonical_daily_operation.m1_live_acceptance_eligible).
        diagnostic_override = bool(
            args.retained_evidence_root or args.output_root or args.out_dir or args.no_new_provider_acquisition
            or args.requested_at or args.working_dates_path or args.offline
        )
        # The Owner launcher supplies this explicit sidecar path through its foreground child
        # environment.  The callback is optional and operational only; no CLI/prod result
        # contract changes when no owner progress path was supplied.
        from stocklookup_core.acquisition.owner_daily_progress import progress_from_environment
        owner_progress = progress_from_environment(session=intended_session)
        progress_callback = owner_progress.callback(phase_index=2, phase_name="Canonical Daily") if owner_progress else None
        try:
            operation_args = (SCRIPT_DIR, root, intended_session)
            operation_kwargs = dict(
                now=instant,
                workers=args.workers,
                complete_publication=args.complete_publication,
                working_dates_evidence=load_json_mapping(args.working_dates_path) if args.working_dates_path else None,
                allow_provider_probe=probe,
                web_dir=Path(args.web_dir) if args.web_dir else None,
                out_dir=args.out_dir,
                retained_evidence_root=Path(preflight["roots"]["retained_evidence_root"]),
                operation_output_root=Path(preflight["roots"]["output_root"]),
                no_new_provider_acquisition=args.no_new_provider_acquisition,
                operating_mode=OPERATING_MODE_DIAGNOSTIC if diagnostic_override else OPERATING_MODE_ORDINARY_DAILY,
            )
            if args.defer_tactical_shadow:
                operation_kwargs["include_tactical_shadow"] = False
            if progress_callback is not None:
                operation_kwargs["progress_callback"] = progress_callback
            result = run_canonical_daily_operation(*operation_args, **operation_kwargs)
        except CanonicalDailyOperationError as exc:
            print(f"DAILY_OPERATION_STATE={exc.stage}", file=sys.stderr)
            print(f"[daily_analysis] {exc.stage}: {exc}", file=sys.stderr)
            print(format_owner_daily_status(exc, now=instant, producer_root=SCRIPT_DIR))
            return 2 if exc.stage in NOT_READY_STAGES else 1
        print_daily_operation_handoff(result)
        return 0
    tickers = [x.upper() for x in args.tickers]
    env = os.environ.copy()
    env[RUNTIME_ROOT_ENV] = str(root)
    executed = []
    try:
        if args.verify_only:
            executed.append(run("verify_bundle", [sys.executable, "export_ai_bundle.py", "--verify", str(root / "bundle_manifest.json")], env, runner, root=root))
            if not all(item["freshness_status"] == "fresh" for item in inspect(root).values()):
                raise RuntimeError("required artifact missing or stale during verification")
            return 0
        else:
            for name, command in steps(args, tickers):
                if name == "export_bundle":
                    if not upstream_ok(root)[0]:
                        raise RuntimeError("required upstream artifact missing or stale; refusing bundle export")
                    subsource = check_subsource_freshness(root, datetime.now(timezone.utc))
                    if subsource["blocked"]:
                        raise RuntimeError(f"mandatory sub-source freshness gate failed; refusing bundle export: {subsource['sources']}")
                executed.append(run(name, command, env, runner, root=root))
            executed.append(run("verify_bundle", [sys.executable, "export_ai_bundle.py", "--verify", str(root / "bundle_manifest.json")], env, runner, root=root))
        report = inspect(root)
        if not all(item["freshness_status"] == "fresh" for item in report.values()):
            raise RuntimeError("required artifact missing or stale after pipeline")
        enrich(root, tickers, executed, report)
        return 0
    except (RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"[daily_analysis] FAILED: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
