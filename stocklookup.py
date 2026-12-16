"""Owner CLI: roadmap status or one canonical daily operation plus AI handoff and Dashboard release."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent


def _runtime(configured: Path | None = None) -> Path | None:
    """Resolve only the governed runtime contract; never select a worktree sibling by accident."""
    from daily_execution_environment import resolve_roots
    return resolve_roots(ROOT, runtime_root=configured).runtime_root


def _handoff() -> Path:
    if os.environ.get("STOCKLOOKUP_AI_HANDOFF_REPO"):
        return Path(os.environ["STOCKLOOKUP_AI_HANDOFF_REPO"])
    for candidate in (
        ROOT.parent / "stocklookup-ai-handoffs",
        ROOT.parent.parent / "stocklookup-ai-handoffs",
        Path("C:/Projects/StockLookup/stocklookup-ai-handoffs"),
    ):
        if candidate.is_dir():
            return candidate
    return ROOT.parent / "stocklookup-ai-handoffs"


def _producer_failure_message(code: int) -> str | None:
    """None when daily_analysis_pipeline.py already printed a complete owner-facing status for a
    known not-ready session-gate stage (its own exit code 2 -- CURRENT_SESSION_STABILIZING before
    the post-close floor, or POST_CLOSE_DATA_NOT_READY after it); the FAILED_PRODUCER trailer
    otherwise. A routine early/lagging run must never be relabelled a generic failure."""
    if code and code != 2:
        return "STATUS: FAILED_PRODUCER\nRECOVERY_ACTION: inspect canonical daily stage output"
    return None


def _previous(session: str, root: Path, *, operation_root: Path | None = None) -> Path | None:
    """Return the bundle selected by the shared governed-previous-operation contract."""
    from stocklookup_core.decision.daily_research_session_operations import load_registry
    from governed_previous_operation import AVAILABLE, NO_PRIOR_GOVERNED_SESSION, resolve_governed_previous_operation

    registry = load_registry(root)
    operation_root = operation_root or root
    previous = resolve_governed_previous_operation(session, registry, operation_root)
    if previous["status"] == AVAILABLE:
        return Path(str(previous["bundle_path"]))
    if previous["status"] == NO_PRIOR_GOVERNED_SESSION:
        return None
    raise ValueError(previous["status"] + ":" + str(previous.get("previous_session") or "none"))


def _latest_operation(root: Path = ROOT) -> tuple[str, Path, str]:
    pointer = json.loads((root / "operations-review/daily-producer-runs-v1/LATEST_COMPLETED_RUN.json").read_text(encoding="utf-8"))
    session = pointer["session"]
    run = root / "operations-review/daily-producer-runs-v1" / pointer["relative_directory"] / "run_manifest.json"
    manifest = json.loads(run.read_text(encoding="utf-8"))
    return session, root / manifest["daily_session_operation"]["directory"], pointer["run_identity"]


def _decision_brief(
    session: str, operation: Path, previous_bundle: Path | None, run_identity: str | None,
    root: Path = ROOT, *, registry_root: Path | None = None,
) -> Path | None:
    """Best-effort, non-blocking: the brief is derived evidence, never a gate on publication."""
    try:
        from stocklookup_core.decision.next_session_decision_brief import build_from_previous_bundle_path
        from stocklookup_core.decision.daily_research_session_operations import load_registry
        brief = build_from_previous_bundle_path(
            root=root, session=session, source=operation, previous=previous_bundle,
            run_identity=run_identity, registry=load_registry(registry_root or root),
        )
        payload = json.dumps(brief, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        path = operation / "next_session_decision_brief.json"
        if path.exists() and path.read_text(encoding="utf-8") != payload:
            print(f"STATUS: DECISION_BRIEF_CONTENT_CONFLICT_SKIPPED\nSESSION: {session}")
            return None
        path.write_text(payload, encoding="utf-8")
        return path
    except Exception as exc:
        print(f"STATUS: DECISION_BRIEF_SKIPPED\nREASON: {exc}")
        return None


def _daily_integrated_decision_brief(
    session: str, operation: Path, decision_brief_path: Path | None, root: Path = ROOT,
    *, registry_root: Path | None = None,
) -> Path | None:
    """Best-effort, non-blocking: derived evidence riding alongside publication, never a gate on
    it. Requires next_session_decision_brief/v2 to have built successfully (its market_transition/
    sector_transition/posture_transition sections are reused verbatim, never recomputed) and this
    session's own integrated_investment_decision_product to already be materialized by canonical
    post-close -- if that is genuinely missing, this returns None rather than silently reusing a
    stale prior-session product."""
    if decision_brief_path is None:
        print("STATUS: DAILY_INTEGRATED_DECISION_BRIEF_SKIPPED\nREASON: NEXT_SESSION_DECISION_BRIEF_NOT_AVAILABLE")
        return None
    try:
        from stocklookup_core.decision.daily_integrated_decision_brief import build_from_session
        next_session_brief = json.loads(decision_brief_path.read_text(encoding="utf-8"))
        brief = build_from_session(root=root, session=session, next_session_brief=next_session_brief)
        if brief is None:
            print(f"STATUS: DAILY_INTEGRATED_DECISION_BRIEF_SKIPPED\nREASON: INTEGRATED_INVESTMENT_DECISION_PRODUCT_NOT_MATERIALIZED\nSESSION: {session}")
            return None
        payload = json.dumps(brief, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        path = operation / "daily_integrated_decision_brief.json"
        if path.exists() and path.read_text(encoding="utf-8") != payload:
            print(f"STATUS: DAILY_INTEGRATED_DECISION_BRIEF_CONTENT_CONFLICT_SKIPPED\nSESSION: {session}")
            return None
        path.write_text(payload, encoding="utf-8")
        # Keep the exact rich brief in the freshly built Daily operation as an
        # immutable, bound companion.  The resolver is session-addressed; it
        # never scans operations-review for a newer or similar-looking result.
        try:
            from stocklookup_core.decision.daily_research_session_operations import load_registry, retain_integrated_decision_brief
            from stocklookup_core.decision.daily_session_level2_package import session_artifact_paths
            integrated_path = session_artifact_paths(root, session)["integrated_investment_decision_product"]
            integrated = json.loads(integrated_path.read_text(encoding="utf-8"))
            operation_manifest = json.loads((operation / "run_manifest.json").read_text(encoding="utf-8"))
            retain_integrated_decision_brief(
                operation,
                session=session,
                operation_manifest=operation_manifest,
                integrated_investment_decision_product=integrated,
                daily_integrated_decision_brief=brief,
                registry=load_registry(registry_root or root),
            )
        except Exception as retention_exc:
            # Preserve the pre-existing non-blocking brief contract while
            # making a failed companion retention visible to the owner.
            print(f"STATUS: DAILY_INTEGRATED_DECISION_BRIEF_RETENTION_SKIPPED\nREASON: {retention_exc}\nSESSION: {session}")
        return path
    except Exception as exc:
        print(f"STATUS: DAILY_INTEGRATED_DECISION_BRIEF_SKIPPED\nREASON: {exc}")
        return None


def complete_governed_dashboard_publication(
    *, session: str, runtime_root: Path, web_root: Path, producer_run_identity: str,
) -> dict:
    """Delegate normal Daily to the same completed-session release boundary as owner replay.

    ``tools.run_owner_daily.publish_dashboard_release`` is deliberately the only adapter used
    here: it materializes the retained run's canonical runtime (including Workspace and
    Screener), materializes the trusted subset, and invokes the sole live transaction,
    ``release_orchestrator.py all --live --complete-publication``.  This function adds no
    publishing semantics; it merely prevents this CLI from translating a retained source push
    into a false ``PUBLISHED`` result.
    """
    from tools.run_owner_daily import publish_dashboard_release

    result = publish_dashboard_release(
        ROOT,
        runtime_root,
        session,
        web_dir=web_root,
        complete_publication=True,
        producer_run_identity=producer_run_identity,
    )
    if result.get("status") != "READY":
        raise RuntimeError(result.get("reason") or f"GOVERNED_DASHBOARD_RELEASE_{result.get('status')}")
    if result.get("publication_state") != "PUBLISHED":
        raise RuntimeError(
            "GOVERNED_PUBLICATION_COMPLETION_UNATTESTED:"
            f"{result.get('publication_state') or 'MISSING_PUBLICATION_STATE'}"
        )
    return result


def _run_owner_daily_workflow() -> int:
    """The ONE production Daily path. ``stocklookup.ps1 daily`` (this CLI's own default,
    no-flag invocation) delegates to the exact same ``tools.run_owner_daily`` entrypoint the
    desktop one-click launcher (``tools/run_owner_daily.ps1``) already uses -- same journal/
    resume semantics, same presentation binding, same Dashboard publication, same AI handoff,
    same Action Center -- so the two owner-facing entrypoints can no longer retain separate
    production semantics. See CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1
    section 5. Diagnostic/override flags (``--session``, ``--replay-*``, ``--local-only``,
    ``--no-new-provider-acquisition``, ``--preflight``, explicit root overrides) remain the
    separate, explicit non-production path in ``main()`` below -- never a second production
    Daily; this function is only reached when NONE of them were given.
    """
    import tools.run_owner_daily as owner_daily

    # The result path comes from run_owner_daily's own resolver: the external workspace-level
    # run-logs directory the desktop launcher uses. A path inside this Producer checkout is
    # refused by run_owner_daily.validate_result_path (RESULT_PATH_INSIDE_PRODUCER_CHECKOUT), so
    # this entrypoint must never compute its own. run_owner_daily.main creates the directory.
    result_path = owner_daily.default_result_path(root=ROOT)
    code = owner_daily.supervised_main(["--result-path", str(result_path)])
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        result = {}
    status = result.get("status")
    lines = ["STOCK LOOKUP DAILY"]
    if status in ("PASS", "PARTIAL"):
        lines += [
            f"Session: {result.get('session')}",
            f"Daily: {result.get('daily_status')}",
            f"AI Handoff: {((result.get('ai_handoff') or {}).get('publication') or {}).get('status')}",
            f"Dashboard: {(result.get('dashboard') or {}).get('status')}",
            f"Action Center: {(result.get('action_center') or {}).get('status')}",
        ]
    else:
        lines += [f"Status: {status}", f"Reason: {result.get('reason')}"]
        if result.get("hint"):
            lines.append(f"Hint: {result['hint']}")
    lines.append(f"FINAL STATUS: {status}")
    print("\n".join(lines))
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    from tools.inspect_decision_research import configure_parser
    configure_parser(sub)
    d = sub.add_parser("daily")
    d.add_argument("--session")
    d.add_argument("--runtime-root", type=Path, default=None, help="Authoritative runtime root for canonical Daily.")
    d.add_argument("--retained-evidence-root", type=Path, default=None, help="Immutable retained-evidence root.")
    d.add_argument("--output-root", type=Path, default=None, help="Operation/Level-2 output root.")
    d.add_argument("--no-new-provider-acquisition", action="store_true", help="Refuse a resume requiring any provider request.")
    d.add_argument("--preflight", action="store_true", help="Print canonical Daily preflight facts and exit without acquisition.")
    d.add_argument("--replay-local", action="store_true")
    d.add_argument("--replay-operation", type=Path)
    d.add_argument("--replay-root", type=Path, default=ROOT)
    d.add_argument(
        "--local-only", action="store_true",
        help=(
            "Full local canonical pipeline with zero Git mutation in the AI-handoff or Dashboard "
            "repositories: no commit, no push, no deploy. Stronger than --replay-local, which "
            "still skips the push but leaves two local commits in the AI-handoff repo -- see "
            "ai_handoff_publication.publish()'s local_only parameter for exactly what this "
            "prevents. Local canonical artifacts, tests, and validation still run normally."
        ),
    )
    sub.add_parser("roadmap")
    portfolio = sub.add_parser("portfolio", help="Private local-only workbook import and status; never enters Daily.")
    portfolio_sub = portfolio.add_subparsers(dest="portfolio_action", required=True)
    portfolio_import = portfolio_sub.add_parser("import", help="Import the owner workbook into private content-addressed local artifacts.")
    portfolio_import.add_argument("--workbook", type=Path, default=None, help="Private workbook path (default: %%USERPROFILE%%\\.stocklookup\\portfolio\\portfolio_input.xlsx).")
    portfolio_import.add_argument("--portfolio-root", type=Path, default=None, help="Private local artifact root (default: %%USERPROFILE%%\\.stocklookup\\portfolio).")
    portfolio_status = portfolio_sub.add_parser("status", help="Read the private latest-import pointer without opening the workbook.")
    portfolio_status.add_argument("--portfolio-root", type=Path, default=None, help="Private local artifact root (default: %%USERPROFILE%%\\.stocklookup\\portfolio).")
    portfolio_evaluate = portfolio_sub.add_parser(
        "evaluate",
        help=(
            "Join the private portfolio state and risk policy against the latest retained "
            "completed Integrated Decision (PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1). "
            "Read-only: no Daily run, no provider call, no re-parse of the owner workbook. "
            "Console output is identities/counts/reason-codes only -- never holdings, "
            "quantities, prices, NAV, cash, or margin balances."
        ),
    )
    portfolio_evaluate.add_argument("--portfolio-root", type=Path, default=None, help="Private local artifact root (default: %%USERPROFILE%%\\.stocklookup\\portfolio).")
    portfolio_evaluate.add_argument("--session", default=None, help="Explicit YYYY-MM-DD session (default: latest retained completed session).")
    portfolio_evaluate.add_argument("--sector-snapshot", type=Path, default=None, help="Optional explicit exchange_industry_classification snapshot path.")
    portfolio_evaluate.add_argument("--exclude", action="append", default=[], help="Ticker to exclude from active portfolio workflow (repeatable); additive on top of any persisted research_exclusions.json entries.")
    portfolio_exclude = portfolio_sub.add_parser(
        "exclude",
        help="Manage the local, persistent owner research-exclusion list (research_exclusions.json). Never enters Git.",
    )
    portfolio_exclude.add_argument("--portfolio-root", type=Path, default=None, help="Private local artifact root (default: %%USERPROFILE%%\\.stocklookup\\portfolio).")
    portfolio_exclude.add_argument("--add", action="append", default=[], metavar="TICKER", help="Ticker to add to the persistent exclusion list (repeatable).")
    portfolio_exclude.add_argument("--remove", action="append", default=[], metavar="TICKER", help="Ticker to remove from the persistent exclusion list (repeatable).")
    portfolio_exclude.add_argument("--reason", default=None, help="Reason recorded for tickers added in this invocation.")
    portfolio_exclude.add_argument("--list", action="store_true", help="Print the current exclusion count only (never the tickers).")
    portfolio_handoff = portfolio_sub.add_parser(
        "handoff",
        help="Materialize the local private_portfolio_research_handoff/v1 file for manual upload to a research chat. Never enters Git.",
    )
    portfolio_handoff.add_argument("--portfolio-root", type=Path, default=None, help="Private local artifact root (default: %%USERPROFILE%%\\.stocklookup\\portfolio).")
    portfolio_shortlist = portfolio_sub.add_parser("shortlist", help="Compose a private retained-evidence owner research shortlist; no Daily or provider call.")
    portfolio_shortlist.add_argument("--portfolio-root", type=Path, default=None)
    portfolio_shortlist.add_argument("--session", required=True)
    portfolio_review = portfolio_sub.add_parser("review", help="Build a private deterministic owner review packet from the retained shortlist.")
    portfolio_review.add_argument("--portfolio-root", type=Path, default=None)
    portfolio_review.add_argument("--session", required=True)
    action_center = sub.add_parser(
        "action-center",
        help=(
            "Personal Investment Decision Action Center: one deterministic local daily view "
            "(market/portfolio/watchlist/discovery/rotation/attention). Read-only over already-"
            "retained same-session artifacts; a private portfolio is optional. Never enters Git, "
            "the Dashboard, or the public AI handoff."
        ),
    )
    action_center.add_argument("--session", default=None, help="Explicit YYYY-MM-DD session (default: latest retained completed session).")
    action_center.add_argument("--portfolio-root", type=Path, default=None, help="Private local artifact root (default: %%USERPROFILE%%\\.stocklookup\\portfolio).")
    action_center.add_argument("--action-center-root", type=Path, default=None, help="Local output root (default: %%USERPROFILE%%\\.stocklookup\\action_center).")
    action_center.add_argument("--thesis-discovery", action="store_true", help="Add market-wide thesis-based research lanes (research lists only).")
    action_center.add_argument("--compare", default=None, help="Optional 2-5 comma-separated tickers for a selected opportunity comparison (research only, no portfolio or execution authority).")
    a = p.parse_args(argv)

    if a.command == "research":
        from tools.inspect_decision_research import run
        return run(a)

    if a.command == "roadmap":
        return subprocess.run([sys.executable, str(ROOT / "tools/stocklookup_roadmap.py")]).returncode

    if a.command == "portfolio":
        from stocklookup_core.portfolio.private_portfolio_context import (
            PortfolioImportError,
            import_workbook,
            portfolio_status as load_portfolio_status,
            public_import_summary,
            public_status_summary,
        )
        try:
            if a.portfolio_action == "import":
                result = import_workbook(workbook_path=a.workbook, portfolio_root=a.portfolio_root)
                print(json.dumps(public_import_summary(result), ensure_ascii=False, sort_keys=True))
                return 0
            if a.portfolio_action == "status":
                result = load_portfolio_status(portfolio_root=a.portfolio_root)
                print(json.dumps(public_status_summary(result), ensure_ascii=False, sort_keys=True))
                return 0
            if a.portfolio_action == "shortlist":
                import stocklookup_core.portfolio.portfolio_aware_opportunity_shortlist as pas
                import stocklookup_core.portfolio.portfolio_aware_decision as pad
                try:
                    root = (a.portfolio_root or __import__('stocklookup_core.portfolio.private_portfolio_context', fromlist=['*']).default_portfolio_root()).expanduser()
                    portfolio_path = root / "portfolio_aware_decisions" / a.session / "portfolio_aware_decision_v1.json"
                    integrated = pad.load_integrated_decision_artifact(ROOT, a.session)
                    import stocklookup_core.research.asymmetric_dislocation_research as adr
                    asymmetric = adr.build_artifact(session=a.session, integrated_product=integrated)
                    artifact = pas.build_artifact(session=a.session, integrated_decision=integrated,
                        portfolio_aware_decision=json.loads(portfolio_path.read_text(encoding="utf-8")),
                        asymmetric_dislocation=asymmetric)
                except (FileNotFoundError, pas.OpportunityShortlistError, json.JSONDecodeError):
                    print(json.dumps({"status": "BLOCKED", "reason_code": "RETAINED_INPUT_CONTRACT_UNAVAILABLE_OR_INCOMPATIBLE"}, sort_keys=True))
                    return 2
                pas.write_private_artifact(artifact, portfolio_root=root)
                print(json.dumps(pas.public_console_summary(artifact), ensure_ascii=False, sort_keys=True))
                return 0
            if a.portfolio_action == "review":
                import stocklookup_core.portfolio.private_portfolio_decision_packet as packet
                root = (a.portfolio_root or __import__('stocklookup_core.portfolio.private_portfolio_context', fromlist=['*']).default_portfolio_root()).expanduser()
                path = root / "portfolio_aware_opportunity_shortlists" / a.session / "portfolio_aware_opportunity_shortlist_v1.json"
                try:
                    import stocklookup_core.portfolio.portfolio_aware_decision as pad
                    import stocklookup_core.research.asymmetric_dislocation_research as adr
                    shortlist = json.loads(path.read_text(encoding="utf-8"))
                    integrated = pad.load_integrated_decision_artifact(ROOT, a.session)
                    portfolio = json.loads((root / "portfolio_aware_decisions" / a.session / "portfolio_aware_decision_v1.json").read_text(encoding="utf-8"))
                    asymmetric = adr.build_artifact(session=a.session, integrated_product=integrated)
                    artifact = packet.build_artifact(shortlist=shortlist, integrated_decision=integrated, portfolio_aware_decision=portfolio, asymmetric_dislocation=asymmetric)
                except (FileNotFoundError, packet.PacketError, json.JSONDecodeError):
                    print(json.dumps({"status":"BLOCKED","reason_code":"RETAINED_SHORTLIST_UNAVAILABLE_OR_INCOMPATIBLE"},sort_keys=True)); return 2
                packet.write_private_artifact(artifact, root)
                print(json.dumps(packet.public_console_summary(artifact),ensure_ascii=False,sort_keys=True)); return 0
            if a.portfolio_action == "exclude":
                import datetime as _dt_exclude
                import stocklookup_core.portfolio.owner_research_exclusions as ore
                try:
                    for ticker in a.remove:
                        ore.remove_research_exclusion(ticker, portfolio_root=a.portfolio_root)
                    for ticker in a.add:
                        ore.add_research_exclusion(ticker, reason=a.reason, excluded_since=_dt_exclude.date.today().isoformat(), portfolio_root=a.portfolio_root)
                except ore.OwnerResearchExclusionError as exc:
                    print(json.dumps({"status": "BLOCKED", "reason_code": str(exc)}, ensure_ascii=False, sort_keys=True))
                    return 2
                current = ore.load_research_exclusions(a.portfolio_root)
                # Console output is counts only -- never the excluded tickers themselves.
                print(json.dumps({
                    "status": "OK", "excluded_ticker_count": len(current.get("excluded_tickers") or []),
                    "added_this_invocation": len(a.add), "removed_this_invocation": len(a.remove),
                }, ensure_ascii=False, sort_keys=True))
                return 0
            if a.portfolio_action == "handoff":
                import stocklookup_core.portfolio.private_portfolio_research_handoff as handoff
                artifact = handoff.build_artifact(portfolio_root=a.portfolio_root)
                destination = handoff.write_private_artifact(artifact, portfolio_root=a.portfolio_root)
                print(json.dumps(handoff.public_console_summary(artifact, destination=destination), ensure_ascii=False, sort_keys=True))
                return 0
            # a.portfolio_action == "evaluate"
            import datetime as _dt

            import stocklookup_core.portfolio.portfolio_aware_decision as pad
            try:
                artifact = pad.evaluate_from_retained_artifacts(
                    repo_root=ROOT, session=a.session, portfolio_root=a.portfolio_root,
                    sector_snapshot_path=a.sector_snapshot, excluded_tickers=a.exclude,
                    requested_at=_dt.datetime.now().isoformat(timespec="seconds"),
                )
            except FileNotFoundError as exc:
                print(json.dumps({"status": "BLOCKED", "reason_code": str(exc)}, ensure_ascii=False, sort_keys=True))
                return 2
            pad.write_private_artifact(artifact, portfolio_root=a.portfolio_root)
            summary = pad.public_console_summary(artifact)
            summary["private_artifact_written"] = True
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
            return 0
        except PortfolioImportError as exc:
            print(f"STATUS: {exc}")
            return 2

    if a.command == "action-center":
        import datetime as _dt_ac

        import stocklookup_core.decision.personal_investment_decision_action_center as ac
        try:
            artifact = ac.evaluate_from_retained_artifacts(
                repo_root=ROOT, session=a.session, portfolio_root=a.portfolio_root,
                requested_at=_dt_ac.datetime.now().isoformat(timespec="seconds"),
                opportunity_comparison_tickers=[t.strip() for t in a.compare.split(",")] if a.compare else None,
                include_thesis_discovery=a.thesis_discovery,
            )
        except FileNotFoundError as exc:
            print(json.dumps({"status": "BLOCKED", "reason_code": str(exc)}, ensure_ascii=False, sort_keys=True))
            return 2
        except ValueError as exc:
            if not a.compare:
                raise
            # Fail-closed comparison request (unknown/duplicate/out-of-range tickers); no partial output.
            print(json.dumps({"status": "BLOCKED", "reason_code": str(exc)}, ensure_ascii=False, sort_keys=True))
            return 2
        destination = ac.write_private_artifact(artifact, root=a.action_center_root)
        markdown_destination = ac.write_markdown(artifact, root=a.action_center_root)
        print(json.dumps(ac.public_console_summary(artifact, destination=destination, markdown_destination=markdown_destination), ensure_ascii=False, sort_keys=True))
        return 0

    daily_runtime: Path | None = None
    daily_retained_evidence_root = ROOT
    daily_output_root = ROOT
    if a.command == "daily":
        # ONE_OWNER_WORKFLOW (section 5): the vanilla, no-flag production invocation -- exactly
        # what `stocklookup.ps1 daily` runs every trading day -- delegates entirely to
        # tools.run_owner_daily.run_workflow, the same production entrypoint the desktop
        # one-click launcher already uses. Any diagnostic/override flag below opts OUT of the
        # shared production workflow into the pre-existing explicit non-production path.
        if not any([
            a.session, a.runtime_root, a.retained_evidence_root, a.output_root,
            a.no_new_provider_acquisition, a.preflight, a.replay_local, a.replay_operation, a.local_only,
        ]):
            return _run_owner_daily_workflow()
        from daily_execution_environment import format_preflight, preflight_canonical_daily
        from stocklookup_core.decision.daily_session_level2_package import resolve_level2_session
        intended_session = resolve_level2_session(a.session)["session"]
        environment = preflight_canonical_daily(
            ROOT,
            session=intended_session,
            runtime_root=a.runtime_root,
            retained_evidence_root=a.retained_evidence_root,
            output_root=a.output_root,
            no_new_provider_acquisition=a.no_new_provider_acquisition,
        )
        if a.preflight or environment["status"] != "PASS":
            print(format_preflight(environment))
        if environment["status"] != "PASS":
            return 2
        if a.preflight:
            return 0
        daily_runtime = Path(environment["roots"]["runtime_root"])
        daily_retained_evidence_root = Path(environment["roots"]["retained_evidence_root"])
        daily_output_root = Path(environment["roots"]["output_root"])

    try:
        from stocklookup_core.acquisition.stocklookup_preflight import check
        check(
            producer_root=a.replay_root if a.replay_operation else ROOT,
            runtime_root=daily_runtime or _runtime(),
            transport_root=_handoff(),
            replay_local=a.replay_local,
        )
    except Exception as exc:
        print(f"STATUS: {exc}")
        return 2

    if a.replay_operation:
        if not (a.replay_local or a.local_only) or not a.session:
            print("STATUS: FAILED_PRECHECK\nREASON: replay requires --replay-local (or --local-only) and --session")
            return 2
        session, operation, run_identity = a.session, a.replay_operation, None
    else:
        cmd = [sys.executable, str(ROOT / "daily_analysis_pipeline.py"), "--runtime-root", str(daily_runtime), "--canonical-post-close"]
        if a.session:
            cmd += ["--session", a.session]
        if a.retained_evidence_root:
            cmd += ["--retained-evidence-root", str(a.retained_evidence_root)]
        if a.output_root:
            cmd += ["--output-root", str(a.output_root)]
        if a.no_new_provider_acquisition:
            cmd.append("--no-new-provider-acquisition")
        code = subprocess.run(cmd).returncode
        if code:
            message = _producer_failure_message(code)
            if message:
                print(message)
            return code
        session, operation, run_identity = _latest_operation(daily_output_root)

    previous_bundle = _previous(
        session, a.replay_root, operation_root=daily_retained_evidence_root,
    )
    decision_brief_path = _decision_brief(
        session, operation, previous_bundle, run_identity,
        root=daily_retained_evidence_root, registry_root=a.replay_root,
    )
    daily_integrated_brief_path = _daily_integrated_decision_brief(
        session, operation, decision_brief_path,
        root=daily_output_root, registry_root=a.replay_root,
    )

    try:
        from stocklookup_core.research.ai_handoff_publication import publish
        result = publish(
            _handoff(),
            operation,
            session,
            previous=previous_bundle,
            producer_checkpoint=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, encoding="utf-8").strip(),
            push=not (a.replay_local or a.local_only),
            local_only=a.local_only,
            decision_brief=decision_brief_path,
            daily_integrated_decision_brief=daily_integrated_brief_path,
        )
    except Exception as exc:
        print(f"STATUS: FAILED_PUBLICATION\nREASON: {exc}\nRECOVERY_ACTION: verify private handoff repository")
        return 1

    try:
        web_root = Path(os.environ.get("STOCK_LOOKUP_WEB_DIR", ROOT.parent / "market-dashboard"))
        if a.replay_local or a.local_only:
            # The retired publisher remains a bounded no-Git local validation helper for
            # explicitly offline/replay diagnostics only.  It cannot push; normal Daily and
            # owner replay below share the governed remote-completion contract.
            from stocklookup_core.decision.dashboard_release_publisher import publish_dashboard_release as validate_dashboard_release_locally
            dash_res = validate_dashboard_release_locally(
                session=session,
                operation_dir=operation,
                runtime_root=daily_runtime or _runtime(),
                web_root=web_root,
                replay_local=True,
                local_only=a.local_only,
            )
        else:
            dash_res = complete_governed_dashboard_publication(
                session=session,
                runtime_root=daily_runtime or _runtime(),
                web_root=web_root,
                producer_run_identity=run_identity,
            )
        lines = [
            "STOCK LOOKUP DAILY",
            f"Session: {session}",
            f"AI Handoff: {result['status']}",
            f"Dashboard: {dash_res['status']}",
            f"REMOTE_PUBLICATION={'SKIPPED_LOCAL_MODE' if (a.replay_local or a.local_only) else dash_res['publication_state']}",
        ]
        if a.local_only:
            # The local, session-scoped AI artifact pointer already exists on disk -- these are
            # the exact files ai_handoff_publication.build_package() just hashed/validated above
            # without ever touching a Git repository. See docs/STATE.md's LOCAL_AI_ARTIFACTS
            # contract: session, operation identity, producer checkpoint, bundle/manifest/brief
            # paths, and artifact hashes are all present in `result["package"]` below.
            lines += [
                "LOCAL_AI_ARTIFACTS:",
                f"  operation_dir: {operation}",
                f"  bundle: {operation / 'ai_research_session_bundle.json'}",
                f"  manifest: {operation / 'ai_research_bundle_manifest.json'}",
                f"  decision_brief: {decision_brief_path or 'NOT_AVAILABLE'}",
                f"  daily_integrated_decision_brief: {daily_integrated_brief_path or 'NOT_AVAILABLE'}",
                f"  producer_checkpoint: {result['package']['lineage'].get('producer_checkpoint')}",
                f"  package_sha256: {result['package']['package_sha256']}",
            ]
        else:
            lines.append("Next user action: Ask ChatGPT: Phân tích Stock Lookup phiên mới nhất.")
        print("\n".join(lines))
        return 0
    except Exception as exc:
        print(f"STATUS: FAILED_DASHBOARD_RELEASE\nREASON: {exc}\nRECOVERY_ACTION: inspect Dashboard release contract and files")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
