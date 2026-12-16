#!/usr/bin/env python3
"""Open or inspect the local/private Stock Lookup Dashboard surface (loopback-only).

Serves the materialized private Dashboard directory on 127.0.0.1 (never 0.0.0.0, never
network-exposed) so modern browsers can load JSON data files without file:// CORS errors.
Always verifies the exact session stamp before opening; stale or mismatched sessions are
reported explicitly, never hidden.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any

PRODUCER_ROOT = Path(__file__).resolve().parents[1]
if str(PRODUCER_ROOT) not in sys.path:
    sys.path.insert(0, str(PRODUCER_ROOT))

from stocklookup_core.decision import private_owner_surface as pos


def composition_dependencies() -> dict[str, Any]:
    """Root-module dependencies injected into the core private surface (composition root)."""
    from stocklookup_core.evidence import release_session_contract

    def materialize_runtime(*args: Any, **kwargs: Any) -> Any:
        from stocklookup_core.decision.canonical_dashboard_runtime_release import materialize_release_ready_runtime
        return materialize_release_ready_runtime(*args, **kwargs)

    try:
        from stocklookup_core.evidence.runtime_paths import workspace_profile
        profile = workspace_profile()
    except Exception:  # noqa: BLE001 -- no qualified profile: fall back to the runtime sibling
        profile = None
    return {
        "resolve_release_session": release_session_contract.resolve_release_session,
        "materialize_runtime": materialize_runtime,
        "workspace_profile": profile,
    }


class _QuietLoopbackHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

class _PrivateDashboardServer(http.server.ThreadingHTTPServer):
    request_queue_size = 64

    def handle_error(self, request, client_address):
        # Browsers routinely cancel asset downloads when navigating to another dossier.
        if not isinstance(sys.exception(), (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            super().handle_error(request, client_address)


def inspect_private_surface(surface_dir: Path, *, expected_session: str | None = None) -> dict[str, Any]:
    """Read-only inspection of the materialized private Dashboard directory."""
    build_info_path = surface_dir / "data" / "build_info.json"
    if not build_info_path.is_file():
        return {
            "status": "MISSING",
            "surface_dir": str(surface_dir),
            "expected_session": expected_session,
            "observed_session": None,
            "stale": True,
            "reason": "PRIVATE_SURFACE_BUILD_INFO_MISSING",
        }
    try:
        info = json.loads(build_info_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "status": "UNREADABLE",
            "surface_dir": str(surface_dir),
            "expected_session": expected_session,
            "observed_session": None,
            "stale": True,
            "reason": f"PRIVATE_SURFACE_BUILD_INFO_UNREADABLE:{type(exc).__name__}",
        }
    observed = info.get("market_session")
    target = expected_session or observed
    if not isinstance(target, str) or not target:
        return {
            "status": "INVALID",
            "surface_dir": str(surface_dir),
            "expected_session": expected_session,
            "observed_session": observed,
            "stale": True,
            "reason": "PRIVATE_SURFACE_SESSION_MISSING",
        }
    verified = pos.verify_private_surface_session(surface_dir, target)
    return {
        **verified,
        "surface_dir": str(surface_dir),
        "entry_page": str(surface_dir / "dashboard.html"),
    }


# 127.0.0.1:8765 is held by the Owner's PhoneBox agent; a fixed port that is not shared keeps
# one stable Dashboard address instead of an ephemeral fallback on every launch.
DEFAULT_PORT = 8770


def start_loopback_server(surface_dir: Path, *, port: int = 0) -> tuple[http.server.ThreadingHTTPServer, str]:
    """Bind strictly to 127.0.0.1 and return (server, dashboard_url)."""
    handler = functools.partial(_QuietLoopbackHandler, directory=str(surface_dir))
    server = _PrivateDashboardServer(("127.0.0.1", port), handler)
    actual_port = server.server_address[1]
    return server, f"http://127.0.0.1:{actual_port}/dashboard.html"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify, refresh, or open the local private Stock Lookup Dashboard.")
    parser.add_argument("--dir", type=Path, default=None, help="Private surface directory (default: workspace private-dashboard).")
    parser.add_argument("--session", default=None, help="Expected market session YYYY-MM-DD.")
    parser.add_argument("--refresh", action="store_true", help="Refresh the private surface from dashboard-runtime before opening.")
    parser.add_argument("--runtime-root", type=Path, default=None, help="dashboard-runtime directory (used with --refresh).")
    parser.add_argument("--web-dir", type=Path, default=None, help="Read-only market-dashboard app directory (used with --refresh).")
    parser.add_argument("--retained-evidence-root", type=Path, default=None, help="Retained evidence root (used with --refresh).")
    parser.add_argument("--portfolio-root", type=Path, default=None, help="Optional private portfolio root (used with --refresh).")
    parser.add_argument("--held-tickers", default=None, help="Optional comma-separated held tickers override (dry-run/testing).")
    parser.add_argument("--no-ensure-runtime", action="store_true", help="Do not invoke canonical_dashboard_runtime_release if runtime is stale.")
    parser.add_argument("--no-dashboard-tools", action="store_true", help="Skip optional market-dashboard companion builder scripts.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help=f"Loopback 127.0.0.1 port (default: {DEFAULT_PORT}; 0 for ephemeral).")
    parser.add_argument("--check-only", action="store_true", help="Print JSON status and exit without starting a server.")
    parser.add_argument("--no-open", action="store_true", help="Start loopback server without auto-opening browser.")
    parser.add_argument("--company-research-root", type=Path,
                        help="Local directory of dated company-research batches.")
    args = parser.parse_args(argv)

    runtime_root = args.runtime_root or (
        Path(os.environ["STOCK_LOOKUP_RUNTIME_ROOT"]).expanduser().resolve()
        if os.environ.get("STOCK_LOOKUP_RUNTIME_ROOT")
        else None
    )
    deps = composition_dependencies()
    surface_dir = args.dir.resolve() if args.dir else pos.default_private_surface_root(
        runtime_root=runtime_root, profile=deps["workspace_profile"])

    if args.refresh:
        if not args.session:
            parser.error("--session is required with --refresh")
        if runtime_root is None or args.web_dir is None:
            parser.error("--runtime-root (or STOCK_LOOKUP_RUNTIME_ROOT) and --web-dir are required with --refresh")
        held = [t.strip() for t in args.held_tickers.split(",") if t.strip()] if args.held_tickers else None
        result = pos.materialize_private_owner_surface(
            session=args.session,
            runtime_root=runtime_root,
            web_dir=args.web_dir,
            output_dir=surface_dir,
            repo_root=PRODUCER_ROOT,
            retained_evidence_root=args.retained_evidence_root,
            portfolio_root=args.portfolio_root,
            explicit_held_tickers=held,
            ensure_runtime=not args.no_ensure_runtime,
            run_dashboard_tools=not args.no_dashboard_tools,
            **deps,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.check_only:
            return 0 if result.get("status") == "READY" else 1

    status = inspect_private_surface(surface_dir, expected_session=args.session)
    if args.check_only:
        if not args.refresh:
            print(json.dumps(status, ensure_ascii=False, indent=2))
        return 0 if status.get("status") == "READY" and not status.get("stale") else 1

    if status.get("status") != "READY":
        print(json.dumps(status, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    server, url = start_loopback_server(surface_dir, port=args.port)
    try:
        research_root = args.company_research_root
        if research_root is None and args.dir is None:
            research_root = PRODUCER_ROOT.parent.parent / "private-research/company-research"
        if research_root is not None:
            from stocklookup_core.decision.private_company_research_view import refresh_latest_company_research

            try:
                refresh_latest_company_research(research_root, surface_dir, dashboard_session=status["observed_session"])
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print(f"Private company research refresh rejected ({type(exc).__name__}).", file=sys.stderr)
        print(f"Private Stock Lookup Dashboard (LOCAL, session {status['observed_session']}): {url}")
        print("Serving strictly on 127.0.0.1. Press Ctrl+C to stop.")
        if not args.no_open:
            threading.Timer(0.2, lambda: webbrowser.open(url)).start()
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
