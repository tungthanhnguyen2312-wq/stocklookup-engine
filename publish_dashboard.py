"""Build and publish the public Stock Look Up dashboard safely.

Default mode (no ``--live``) is a strict, read-only dry-run: it validates
inputs, computes the exact plan (which artifacts would be copied, the build
id that would be generated, which HTML pages would get new asset-version
tokens, and the git whitelist), and only *prints* that plan. It does not
copy any artifact, does not write or update the build manifest, does not
touch any HTML/CSS/JS file, does not write a log file, and never invokes a
mutating git command (add/commit/push/fetch/pull).

Only ``--live`` may write files and fetch/stage/commit/push. The
publisher is the single source of truth for copying artifacts, rebuilding
the file:// fallback, writing build_info and deriving the exact git
whitelist.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping

from stocklookup_core.acquisition.artifact_io import atomic_copy_file, atomic_write_file, validate_json_file
from stocklookup_core.decision import dashboard_session_companions
from stocklookup_core.evidence import release_session_contract
import stocklookup_core.evidence.trusted_subset_contract as trusted_subset_contract
from stocklookup_core.decision import workspace_public_read_model
from stocklookup_core.valuation.provider_research_valuation import project_surface
from stocklookup_core.evidence.release_checkout_identity import (
    CANONICAL_BACKEND_ROOT,
    CANONICAL_WEB_ROOT,
    ReleaseIdentityError,
    assert_producer_publisher_file,
    assert_runtime_root_identity,
    assert_web_checkout_identity,
)
try:
    from stocklookup_core.acquisition.artifact_io import (
        EventOutcome,
        EventStage,
        build_observability_event,
        emit_observability_event,
    )
except ImportError:
    from stock_core_private.observability_events import (
        EventOutcome,
        EventStage,
        build_observability_event,
        emit_observability_event,
    )

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

VN_TZ = timezone(timedelta(hours=7))
SCRIPT_ROOT = Path(__file__).resolve().parent

def get_default_backend_root() -> Path:
    if os.environ.get("STOCK_LOOKUP_BACKEND_DIR"):
        return Path(os.environ["STOCK_LOOKUP_BACKEND_DIR"]).expanduser().resolve()
    if os.environ.get("STOCK_LOOKUP_RUNTIME_ROOT"):
        return Path(os.environ["STOCK_LOOKUP_RUNTIME_ROOT"]).expanduser().resolve()
    return CANONICAL_BACKEND_ROOT

BACKEND_ROOT = get_default_backend_root()
WEB_ROOT = Path(os.environ.get("STOCK_LOOKUP_WEB_DIR", CANONICAL_WEB_ROOT)).expanduser().resolve()

# LIVE_MODE gates every filesystem/log write in this module. main() sets it
# from --live before doing anything else. Tests may also set it directly.
LIVE_MODE = False
# Fixed once per process so every log() call in one run lands in the same
# file; the *directory* is still resolved from the current WEB_ROOT at each
# call (not cached), so monkeypatching WEB_ROOT in tests is respected and a
# dry-run never has a reason to touch this at all (see log() below).
_RUN_TIMESTAMP = f"{datetime.now(VN_TZ):%Y%m%d-%H%M%S}"

COPY_ARTIFACTS = (
    "screen_snapshot.csv", "market_breadth.csv",
    "analysis_latest.json",
    "ai_report_latest.md", "ai_report_latest.json",
    "data/macro_snapshot.json", "data/macro_snapshot.js",
    "data/candlestick_patterns.json", "data/candlestick_patterns.js",
    "data/candle_signals.json", "data/candle_signals.js",
    "data/sector_heatmap.json", "data/sector_heatmap.js",
)
# The Producer's canonical RUNTIME artifact (BACKEND_ROOT-relative). Read and validated here,
# but -- since DASHBOARD_PAYLOAD_COMPACTION_AND_INVESTOR_FIRST_IA_V1 -- never itself copied into
# the served checkout: it is a ~95MB monolith (all 1,683 tickers' full diagnostic detail) and a
# GitHub/Pages release-size concern in its own right. What gets published is the two-layer
# public read model derived from it -- see workspace_public_read_model.py.
WORKSPACE_ASSET = "data/investment_decision_workspace.json"
# ``schema_version`` (the artifact's structural/versioning field -- currently "1.0.0") and
# ``contract_version`` (the semantic contract identifier) are two distinct fields on the real
# Workspace artifact (see ``investment_decision_workspace_projection.py``'s ``SCHEMA_VERSION``/
# ``CONTRACT_VERSION``) -- never one field checked against the other's-shaped value. The prior
# single constant here (``investment_decision_workspace_dashboard_projection/v1``) was compared
# against ``schema_version``, which the real artifact never carries there, silently rejecting
# every genuine publish attempt. Fixed by CURRENT_OFFICIAL_RESEARCH_UNIVERSE_PRODUCT_CUTOVER_AND_
# RELEASE_INTEGRATION_V1 -- validate both fields against their own real expected values.
WORKSPACE_SCHEMA_VERSION = "1.0.0"
WORKSPACE_CONTRACT_VERSION = "investment_decision_workspace_projection/v1"
# The PUBLIC two-layer read model materialized from the validated WORKSPACE_ASSET payload (see
# materialize_workspace_read_model() / workspace_public_read_model.py). WORKSPACE_INDEX_ASSET is
# a required, statically-known path; shard files under WORKSPACE_DETAIL_DIR are dynamically
# named per workspace_public_read_model.shard_key_for_ticker() and are discovered on disk (see
# build_whitelist()/validate_json_artifacts()), never statically enumerated here.
WORKSPACE_INDEX_ASSET = "data/workspace_index.json"
WORKSPACE_DETAIL_DIR = "data/workspace_detail"
SCREENER_MASTER_ASSET = "data/screener_master_projection.json"
SCREENER_MASTER_JS_ASSET = "data/screener_master_projection.js"
SCREENER_MASTER_SCHEMA = "screener_master_projection/v1"
# DASHBOARD_HOME_SUMMARY_AND_CACHE_BUSTING_V1: the small, presentation-only Home summary
# (dashboard_home_summary.py) derived from SCREENER_MASTER_ASSET above. Optional in the
# same sense as the Screener projection itself (a retained pre-migration Producer run may
# not have materialized it yet -- see canonical_dashboard_runtime_release._stage_dashboard_
# home_summary's None-return contract), but present on every normal run going forward.
HOME_SUMMARY_ASSET = "data/dashboard_home_summary.json"
HOME_SUMMARY_JS_ASSET = "data/dashboard_home_summary.js"
HOME_SUMMARY_SCHEMA = "dashboard_home_summary/v1"
OPTIONAL_SAFE_WEB_ARTIFACTS = {
    SCREENER_MASTER_ASSET,
    SCREENER_MASTER_JS_ASSET,
    HOME_SUMMARY_ASSET,
    HOME_SUMMARY_JS_ASSET,
}
# M1_LIVE_ACCEPTANCE_CORRECTIVE_V1: the Investment Workspace renders its market, owner-focus,
# portfolio-risk, data-gap, verify-next and lineage panels from this Decision Cockpit, so it is a
# REQUIRED current product: staged into BACKEND_ROOT by the canonical runtime release from the same
# Producer run as the Workspace, and published only when it carries this release's session. The
# 2026-09-24 release served a 2026-09-15 cockpit because nothing on this path ever restaged it.
COCKPIT_ASSET = "data/current_decision_cockpit.json"
COCKPIT_SCHEMA = "current_decision_cockpit_projection/v2"
SAFE_WEB_ARTIFACTS = set(COPY_ARTIFACTS) | {
    WORKSPACE_INDEX_ASSET, "data/screener_data.js", "data/build_info.json", "data/build_info.js",
    COCKPIT_ASSET,
}
# A legacy web-root artifact this publisher must actively retire (never re-create) once found --
# see retire_legacy_workspace_monolith(). Distinct from NEVER_PUBLISH (paths that were never
# meant to be published at all); this one WAS the governed public asset before this milestone.
LEGACY_WORKSPACE_MONOLITH_ASSET = "data/investment_decision_workspace.json"
NEVER_PUBLISH = {
    "vn_stock.db", "config.json", "publish_log.txt", "tickers.txt",
    "sync_and_publish.bat", "sync_and_push.bat",
}
REQUIRED_SNAPSHOT_COLUMNS = {"ticker", "exchange", "date"}
CANONICAL_EXCHANGES = {"HSX", "HNX", "UPCOM", "DELISTED"}
EXCHANGE_ALIASES = {"HOSE": "HSX", "HCM": "HSX", "UPCOM": "UPCOM"}
ASSET_VERSION_ATTR_RE = re.compile(r'(?P<prefix>\b(?:src|href)=["\'])(?P<url>[^"\']+)(?P<quote>["\'])', re.I)

# Names whose current-truth bytes live in BACKEND_ROOT for this run (the artifacts
# copy_public_artifacts() mirrors into WEB_ROOT). Reading them through source_root()
# instead of a hardcoded WEB_ROOT is what makes the dry-run preview and a live write
# agree on content/build_id, and what lets session validation see the fresh generation
# instead of the previous publish's already-copied — possibly stale — file.
BACKEND_SOURCED = {"screen_snapshot.csv", "market_breadth.csv", "analysis_latest.json",
                   "ai_report_latest.md", "ai_report_latest.json"}
# screen_snapshot_live.csv is not copied by this publisher (see COPY_ARTIFACTS) but is
# generated alongside screen_snapshot.csv by the same vn_indicators.py run, so its
# session is cross-checked here whenever it is present.
# analysis_latest.json is required, not optional: analysis.js declares it its sole data
# source (analysis.html has no other content path), so a missing/stale/session-mismatched
# copy must fail the whole publish rather than silently leave a stale served copy in place
# -- see operations-review/runtime_pipeline_publish_contract_audit_20260808.md's confirmed
# drift finding and docs/dashboard_release_session_contract.md's analysis_latest.json section.
REQUIRED_SESSION_ARTIFACTS = ("screen_snapshot.csv", "market_breadth.csv", "analysis_latest.json")
OPTIONAL_SESSION_ARTIFACTS = ("screen_snapshot_live.csv",)


def source_root(relative: str) -> Path:
    """Where `relative`'s current-truth bytes live for this run.

    BACKEND_ROOT when it is a name copy_public_artifacts() sources from there AND
    BACKEND_ROOT actually has the file; WEB_ROOT otherwise (frontend source, destination
    -only build outputs, or an optional backend artifact never generated there — e.g. a
    single-root invocation where BACKEND_ROOT == WEB_ROOT already covers this trivially).
    """
    if relative in BACKEND_SOURCED and (BACKEND_ROOT / relative).is_file():
        return BACKEND_ROOT
    return WEB_ROOT


def log(message: str) -> None:
    line = f"[{datetime.now(VN_TZ).isoformat(timespec='seconds')}] {message}"
    print(line)
    if not LIVE_MODE:
        return
    log_dir = WEB_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / f"publish-{_RUN_TIMESTAMP}.log").open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def fail(message: str) -> int:
    log(f"[LỖI] {message}")
    return 1


def git(*args: str, timeout: int = 180) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=WEB_ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"
    # Git có thể ghi warning line-ending vào stderr ngay cả khi thành công; dữ liệu
    # máy đọc (SHA, branch, conflict list) chỉ lấy stdout để không báo conflict giả.
    output = (proc.stdout if proc.returncode == 0 else proc.stdout + proc.stderr).strip()
    return proc.returncode == 0, output


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def content_sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def write_if_changed(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    atomic_write_file(path, content, encoding="utf-8", newline="\n")
    return True


def normalize_exchange(value: object) -> str:
    raw = str(value or "").strip().upper()
    return EXCHANGE_ALIASES.get(raw, raw)


# ---------------------------------------------------------------------------
# Copy artifacts backend -> web: plan (read-only) + apply (writes, LIVE only)
# ---------------------------------------------------------------------------

def plan_copy_artifacts() -> list[str]:
    """Return the relative paths that a live run would copy. Never touches disk."""
    planned: list[str] = []
    for relative in COPY_ARTIFACTS:
        source, target = BACKEND_ROOT / relative, WEB_ROOT / relative
        if not source.exists():
            continue
        safe = public_artifact_bytes(source)
        if target.exists() and target.read_bytes() == safe:
            continue
        planned.append(relative)
    return planned


def public_artifact_content(source: Path) -> str:
    """Render legacy public assets through the same surface gate, without I/O writes."""
    text = source.read_text(encoding="utf-8-sig")
    if source.name == "ai_report_latest.json":
        payload = json.loads(text)
        return json.dumps({"status": "STATUS_ONLY", "distribution_surface": "PUBLIC_DASHBOARD",
                           "distribution_reason": "PUBLIC_REPORT_INPUT_DISTRIBUTION_RIGHTS_UNVERIFIED",
                           **{k: payload[k] for k in ("session", "session_date", "generated_at") if k in payload}}) + "\n"
    if source.suffix == ".json":
        payload = json.loads(text)
        public = project_surface(payload)
        return text if public == payload else json.dumps(public, ensure_ascii=False) + "\n"
    if source.suffix == ".csv":
        rows = csv.DictReader(io.StringIO(text))
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=rows.fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "" if value is None else value
                             for key, value in project_surface(row).items()})
        return output.getvalue()
    if source.name == "ai_report_latest.md":
        # Free text has no field-level provenance; never guess which numbers it contains.
        return "# Research report\n\nSTATUS_ONLY: public distribution rights for research report inputs are unverified.\n"
    if source.suffix == ".js":
        pattern = re.compile(r"(window\.[A-Za-z_][A-Za-z_0-9]*\s*=\s*)(.*?)(;\s*$)", re.M | re.S)
        match = pattern.fullmatch(text.strip())
        if match is None:
            raise ValueError("PUBLIC_ASSET_UNSTRUCTURED_SCRIPT_RIGHTS_UNVERIFIED:" + source.name)
        return match[1] + json.dumps(project_surface(json.loads(match[2])), ensure_ascii=False) + ";\n"
    raise ValueError("PUBLIC_ASSET_RIGHTS_PROJECTION_UNSUPPORTED:" + source.name)


def public_artifact_bytes(source: Path) -> bytes:
    """Apply source withholding before surface projection can remove provenance."""
    from stocklookup_core.acquisition.vietstock_policy import publication_bytes

    raw = source.read_bytes()
    safe = publication_bytes(raw, source.suffix)
    if safe != raw:
        return safe
    return publication_bytes(public_artifact_content(source).encode("utf-8"), source.suffix)


def copy_public_artifacts() -> list[str]:
    """Apply: actually copy the artifacts computed by plan_copy_artifacts(). LIVE only."""
    copied: list[str] = []
    for relative in COPY_ARTIFACTS:
        source, target = BACKEND_ROOT / relative, WEB_ROOT / relative
        if not source.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        validator = validate_json_file if relative.endswith(".json") else None
        safe = public_artifact_bytes(source)
        if target.exists() and target.read_bytes() == safe:
            continue
        atomic_write_file(target, safe, validator=validator)
        copied.append(relative)
    log(f"Đã copy {len(copied)} artifact từ backend: {', '.join(copied) or '(không đổi)'}")
    return copied


def validate_workspace_projection(source: Path, market_session: str) -> dict[str, object]:
    """Fail closed before publishing the primary current-product static corpus."""
    if not source.is_file():
        raise ValueError(f"CURRENT_PRODUCT_ARTIFACT_NOT_PUBLISHED: missing {source}")
    try:
        payload = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"CURRENT_PRODUCT_ARTIFACT_NOT_PUBLISHED: unreadable {source}") from exc
    if (
        not isinstance(payload, dict)
        or payload.get("schema_version") != WORKSPACE_SCHEMA_VERSION
        or payload.get("contract_version") != WORKSPACE_CONTRACT_VERSION
    ):
        raise ValueError("CURRENT_PRODUCT_ARTIFACT_NOT_PUBLISHED: unsupported workspace schema or contract version")
    cards = payload.get("cards")
    if not isinstance(cards, dict) or not cards:
        raise ValueError("CURRENT_PRODUCT_ARTIFACT_NOT_PUBLISHED: empty workspace corpus")
    if payload.get("as_of_session") != market_session:
        raise ValueError(
            "CURRENT_PRODUCT_ARTIFACT_SESSION_MISMATCH: "
            f"workspace={payload.get('as_of_session')} market={market_session}"
        )
    # WORKSPACE_PUBLISHER_LINEAGE_CONTRACT_RECONCILIATION_V1: this used to require a top-level
    # ``producer_artifact_identity`` field. No Workspace producer, past or present, has ever
    # emitted that field (traced via `git log -S producer_artifact_identity` across the whole
    # repository) -- it was invented in isolation when this validator was first written
    # (2026-09-01) and never reconciled with the real field
    # ``investment_decision_workspace_projection.py`` actually emits as its own content
    # identity: ``artifact_identity`` (``f"{CONTRACT_VERSION}:{digest}"``). The sibling
    # ``validate_screener_master_projection`` below already validates the analogous real field
    # (``artifact_identity``) on the Screener contract; Workspace now does the same instead of
    # requiring a phantom field or fabricating one.
    if not isinstance(payload.get("artifact_identity"), str) or not payload["artifact_identity"]:
        raise ValueError("CURRENT_PRODUCT_ARTIFACT_NOT_PUBLISHED: missing artifact identity")
    coverage = payload.get("coverage")
    if not isinstance(coverage, dict) or coverage.get("ticker_denominator") != len(cards) or coverage.get("zero_silent_ticker_drops") is not True:
        raise ValueError("CURRENT_PRODUCT_ARTIFACT_NOT_PUBLISHED: invalid denominator or silent-drop guard")
    return payload


def materialize_workspace_read_model(workspace: Mapping[str, object]) -> dict[str, object]:
    """Split the already-validated Workspace artifact into the public index + detail shards and
    write only what actually changed (LIVE only). Pure split logic lives in
    workspace_public_read_model.py; this function owns the I/O and the no-op-republish guarantee
    (unchanged content -> untouched mtimes -> no git diff), same contract the old single-file
    copy_workspace_projection() gave.

    Also retires any stale shard file this run no longer produces (e.g. a ticker whose first
    letter previously had a shard but now has zero tickers) -- the shard set is a function of the
    current ticker universe, not append-only.
    """
    index_document, shards = workspace_public_read_model.build_public_read_model(workspace)

    index_target = WEB_ROOT / WORKSPACE_INDEX_ASSET
    index_content = json.dumps(index_document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    index_changed = write_if_changed(index_target, index_content)

    detail_dir = WEB_ROOT / WORKSPACE_DETAIL_DIR
    detail_dir.mkdir(parents=True, exist_ok=True)
    existing_shard_files = {path.name for path in detail_dir.glob("*.json")}
    written_shard_files: set[str] = set()
    changed_shards = 0
    for key, shard_document in shards.items():
        filename = f"{key}.json"
        written_shard_files.add(filename)
        content = json.dumps(shard_document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if write_if_changed(detail_dir / filename, content):
            changed_shards += 1

    stale_shard_files = existing_shard_files - written_shard_files
    for filename in stale_shard_files:
        (detail_dir / filename).unlink()

    return {
        "index_changed": index_changed,
        "shard_count": len(shards),
        "shards_changed": changed_shards,
        "shards_removed": len(stale_shard_files),
        "ticker_count": len(index_document["cards"]),
    }


def verify_workspace_read_model_binding() -> None:
    """Fail closed if the index and the shard files actually sitting on disk right now disagree
    -- the one check that makes "never combine an index from one session with a shard from
    another" a proven property of what was just written, not just of the pure split function."""
    index_path = WEB_ROOT / WORKSPACE_INDEX_ASSET
    index_document = json.loads(index_path.read_text(encoding="utf-8-sig"))
    shard_manifest = index_document.get("shard_manifest")
    if not isinstance(shard_manifest, dict) or not shard_manifest:
        raise ValueError("WORKSPACE_READ_MODEL_NOT_PUBLISHED: empty shard manifest")
    for key, entry in shard_manifest.items():
        shard_path = WEB_ROOT / str(entry.get("path") or f"{WORKSPACE_DETAIL_DIR}/{key}.json")
        if not shard_path.is_file():
            raise ValueError(f"WORKSPACE_READ_MODEL_SHARD_MISSING: {shard_path}")
        shard_document = json.loads(shard_path.read_text(encoding="utf-8-sig"))
        actual_sha256 = workspace_public_read_model._sha256_of(shard_document)
        if actual_sha256 != entry.get("sha256"):
            raise ValueError(f"WORKSPACE_READ_MODEL_SHARD_HASH_MISMATCH: {shard_path}")
        if shard_document.get("as_of_session") != index_document.get("as_of_session"):
            raise ValueError(f"WORKSPACE_READ_MODEL_SHARD_SESSION_MISMATCH: {shard_path}")
        if shard_document.get("source_artifact_identity") != index_document.get("source_artifact_identity"):
            raise ValueError(f"WORKSPACE_READ_MODEL_SHARD_IDENTITY_MISMATCH: {shard_path}")
    extra_shard_files = {path.name for path in (WEB_ROOT / WORKSPACE_DETAIL_DIR).glob("*.json")} - {
        f"{key}.json" for key in shard_manifest
    }
    if extra_shard_files:
        raise ValueError(f"WORKSPACE_READ_MODEL_UNDECLARED_SHARD_FILES: {sorted(extra_shard_files)}")


def retire_legacy_workspace_monolith() -> str | None:
    """Delete the pre-migration ~95MB monolithic workspace file from the served checkout if it
    is still sitting there (e.g. from before this milestone), so a normal publish converges the
    repository onto the new read model instead of keeping the old artifact forever alongside it.
    Returns the relative path if a deletion happened, so main() can stage it for this commit."""
    legacy_path = WEB_ROOT / LEGACY_WORKSPACE_MONOLITH_ASSET
    if not legacy_path.is_file():
        return None
    legacy_path.unlink()
    return LEGACY_WORKSPACE_MONOLITH_ASSET


def validate_screener_master_projection(source: Path, market_session: str) -> dict[str, object]:
    """Fail closed when a Screener master projection is supplied for publication."""
    if not source.is_file():
        raise ValueError(f"SCREENER_MASTER_PROJECTION_NOT_PUBLISHED: missing {source}")
    try:
        payload = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"SCREENER_MASTER_PROJECTION_NOT_PUBLISHED: unreadable {source}") from exc
    if not isinstance(payload, dict) or payload.get("contract_version") != SCREENER_MASTER_SCHEMA:
        raise ValueError("SCREENER_MASTER_PROJECTION_NOT_PUBLISHED: unsupported contract")
    cards = payload.get("cards")
    if not isinstance(cards, dict) or not cards:
        raise ValueError("SCREENER_MASTER_PROJECTION_NOT_PUBLISHED: empty screener corpus")
    if payload.get("as_of_session") != market_session:
        raise ValueError(
            "SCREENER_MASTER_PROJECTION_SESSION_MISMATCH: "
            f"projection={payload.get('as_of_session')} market={market_session}"
        )
    if not isinstance(payload.get("artifact_identity"), str) or not payload["artifact_identity"]:
        raise ValueError("SCREENER_MASTER_PROJECTION_NOT_PUBLISHED: missing artifact identity")
    coverage = payload.get("coverage")
    if not isinstance(coverage, dict) or coverage.get("ticker_denominator") != len(cards) or coverage.get("zero_silent_drops") is not True:
        raise ValueError("SCREENER_MASTER_PROJECTION_NOT_PUBLISHED: invalid denominator or silent-drop guard")
    return payload


def copy_screener_master_projection(source: Path) -> bool:
    """Copy the Producer projection JSON and emit the identical JS fallback."""
    from stocklookup_core.decision.screener_master_projection import js_fallback

    target = WEB_ROOT / SCREENER_MASTER_ASSET
    js_target = WEB_ROOT / SCREENER_MASTER_JS_ASSET
    payload = project_surface(json.loads(source.read_text(encoding="utf-8-sig")))
    js_content = js_fallback(payload)
    changed = False
    target.parent.mkdir(parents=True, exist_ok=True)
    changed = write_if_changed(target, json.dumps(payload, ensure_ascii=False) + "\n")
    if not js_target.is_file() or content_sha256(js_target.read_text(encoding="utf-8")) != content_sha256(js_content):
        atomic_write_file(js_target, js_content)
        changed = True
    return changed


def validate_dashboard_home_summary(source: Path, market_session: str, *, screener_artifact_identity: str | None) -> dict[str, object]:
    """Fail closed when a Home summary is supplied for publication.

    Mirrors ``validate_screener_master_projection`` exactly, plus one additional check
    this small presentation artifact alone needs: it must be bound to the SAME Screener
    projection this publish is already about to serve, never a Home summary left over
    from a different Screener projection (Phase 3's session/identity-binding
    requirement).
    """
    if not source.is_file():
        raise ValueError(f"DASHBOARD_HOME_SUMMARY_NOT_PUBLISHED: missing {source}")
    try:
        payload = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"DASHBOARD_HOME_SUMMARY_NOT_PUBLISHED: unreadable {source}") from exc
    if not isinstance(payload, dict) or payload.get("contract_version") != HOME_SUMMARY_SCHEMA:
        raise ValueError("DASHBOARD_HOME_SUMMARY_NOT_PUBLISHED: unsupported contract")
    if payload.get("as_of_session") != market_session:
        raise ValueError(
            "DASHBOARD_HOME_SUMMARY_SESSION_MISMATCH: "
            f"summary={payload.get('as_of_session')} market={market_session}"
        )
    if not isinstance(payload.get("artifact_identity"), str) or not payload["artifact_identity"]:
        raise ValueError("DASHBOARD_HOME_SUMMARY_NOT_PUBLISHED: missing artifact identity")
    if not isinstance(payload.get("denominator"), int) or payload["denominator"] <= 0:
        raise ValueError("DASHBOARD_HOME_SUMMARY_NOT_PUBLISHED: invalid denominator")
    if screener_artifact_identity is not None and payload.get("source_artifact_identity") != screener_artifact_identity:
        raise ValueError(
            "DASHBOARD_HOME_SUMMARY_SOURCE_SCREENER_IDENTITY_MISMATCH: "
            f"summary_source={payload.get('source_artifact_identity')} screener={screener_artifact_identity}"
        )
    return payload


def copy_dashboard_home_summary(source: Path) -> bool:
    """Copy the Producer Home-summary JSON and emit the identical JS fallback."""
    from stocklookup_core.decision.dashboard_home_summary import js_fallback

    target = WEB_ROOT / HOME_SUMMARY_ASSET
    js_target = WEB_ROOT / HOME_SUMMARY_JS_ASSET
    payload = project_surface(json.loads(source.read_text(encoding="utf-8-sig")))
    js_content = js_fallback(payload)
    changed = False
    target.parent.mkdir(parents=True, exist_ok=True)
    changed = write_if_changed(target, json.dumps(payload, ensure_ascii=False) + "\n")
    if not js_target.is_file() or content_sha256(js_target.read_text(encoding="utf-8")) != content_sha256(js_content):
        atomic_write_file(js_target, js_content)
        changed = True
    return changed


def _runtime_release_cockpit_lineage() -> Mapping[str, object] | None:
    """The canonical runtime release's own lineage entry for the cockpit it staged, if declared
    (before or after the trusted-subset manifest embeds the release under
    ``canonical_runtime_release``)."""
    try:
        manifest = json.loads((BACKEND_ROOT / "bundle_manifest.json").read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(manifest, dict):
        return None
    release = manifest.get("canonical_runtime_release")
    lineage = (release.get("lineage") if isinstance(release, dict) else None) or manifest.get("lineage")
    entry = lineage.get("current_decision_cockpit") if isinstance(lineage, dict) else None
    return entry if isinstance(entry, dict) else None


def validate_current_decision_cockpit(source: Path, market_session: str) -> dict[str, object]:
    """Fail closed unless the current Decision Cockpit belongs to THIS release session.

    ``current release artifact session == release session``: a cockpit from any other session is
    refused rather than published (or left published) under the ``current_*`` path. When the
    runtime release declares the cockpit it staged, the bytes must be exactly those.
    """
    if not source.is_file():
        raise ValueError(f"CURRENT_DECISION_COCKPIT_NOT_PUBLISHED: missing {source}")
    try:
        payload = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"CURRENT_DECISION_COCKPIT_NOT_PUBLISHED: unreadable {source}") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != COCKPIT_SCHEMA:
        raise ValueError("CURRENT_DECISION_COCKPIT_NOT_PUBLISHED: unsupported schema")
    if payload.get("session") != market_session:
        raise ValueError(
            "CURRENT_DECISION_COCKPIT_SESSION_MISMATCH: "
            f"cockpit={payload.get('session')} market={market_session}"
        )
    if not isinstance(payload.get("projection_identity"), str) or not payload["projection_identity"]:
        raise ValueError("CURRENT_DECISION_COCKPIT_NOT_PUBLISHED: missing projection identity")
    if not (payload.get("source") or {}).get("operation_identity"):
        raise ValueError("CURRENT_DECISION_COCKPIT_NOT_PUBLISHED: missing operation lineage")
    if (payload.get("authority_boundary") or {}).get("is_actionable") is not False:
        raise ValueError("CURRENT_DECISION_COCKPIT_NOT_PUBLISHED: authority boundary is not non-actionable")
    declared = _runtime_release_cockpit_lineage()
    if declared is not None and (declared.get("sha256") != sha256(source)
                                 or declared.get("projection_identity") != payload["projection_identity"]
                                 or declared.get("session") != market_session):
        raise ValueError("CURRENT_DECISION_COCKPIT_RELEASE_LINEAGE_MISMATCH")
    return payload


def copy_current_decision_cockpit(source: Path) -> bool:
    """Copy the release's validated same-session cockpit bytes into the served checkout."""
    target = WEB_ROOT / COCKPIT_ASSET
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = project_surface(json.loads(source.read_text(encoding="utf-8-sig")))
    return write_if_changed(target, json.dumps(payload, ensure_ascii=False) + "\n")


def read_csv_rows(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError(f"thiếu/rỗng: {path.name}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        fields = list(reader.fieldnames or [])
    if not rows:
        raise ValueError(f"không có dòng dữ liệu: {path.name}")
    return rows, fields


def validate_release_session() -> release_session_contract.ReleaseSessionReport:
    """Resolve + validate the one authoritative release session before trusting anything
    already sitting in WEB_ROOT. Runs against BACKEND_ROOT (the fresh generation root;
    identical to WEB_ROOT in a single-root invocation) so a leftover stale WEB_ROOT copy
    from a previous publish can never mask itself as current — see
    docs/dashboard_release_session_contract.md."""
    root = BACKEND_ROOT
    required = list(REQUIRED_SESSION_ARTIFACTS)
    required += [name for name in OPTIONAL_SESSION_ARTIFACTS if (root / name).is_file()]
    return release_session_contract.resolve_release_session(root, required)


def validate_snapshot() -> tuple[list[dict[str, str]], list[dict[str, str]], str]:
    rows, fields = read_csv_rows(BACKEND_ROOT / "screen_snapshot.csv")
    missing = REQUIRED_SNAPSHOT_COLUMNS - set(fields)
    if missing:
        raise ValueError(f"screen_snapshot.csv thiếu cột: {', '.join(sorted(missing))}")
    seen: set[str] = set()
    duplicates: set[str] = set()
    for row in rows:
        ticker = str(row.get("ticker") or "").strip().upper()
        row["ticker"] = ticker
        row["exchange"] = normalize_exchange(row.get("exchange"))
        if row["exchange"] and row["exchange"] not in CANONICAL_EXCHANGES:
            raise ValueError(f"sàn không hợp lệ {row['exchange']} tại {ticker}")
        if ticker in seen:
            duplicates.add(ticker)
        seen.add(ticker)
    if duplicates:
        raise ValueError(f"snapshot trùng ticker: {', '.join(sorted(duplicates)[:20])}")
    hpg = [row for row in rows if row["ticker"] == "HPG"]
    if len(hpg) != 1 or hpg[0]["exchange"] != "HSX":
        got = [row.get("exchange") for row in hpg]
        raise ValueError(f"sentinel HPG phải có đúng 1 dòng HSX/HOSE, nhận {got}")
    active_dates = [str(row.get("date") or "") for row in rows
                    if row["exchange"] != "DELISTED" and row.get("date")]
    if not active_dates:
        raise ValueError("không xác định được phiên mới nhất của mã đang niêm yết")
    market_session = max(active_dates)
    breadth, _ = read_csv_rows(BACKEND_ROOT / "market_breadth.csv")
    log(f"Snapshot hợp lệ: {len(rows)} mã, {len(breadth)} dòng breadth, phiên {market_session}, HPG=HSX.")
    return rows, breadth, market_session


def typed_rows(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    converted: list[dict[str, object]] = []
    for row in rows:
        out: dict[str, object] = {}
        for key, value in row.items():
            text = "" if value is None else str(value).strip()
            if text == "":
                out[key] = None
            elif text.lower() in {"true", "false"}:
                out[key] = text.lower() == "true"
            else:
                try:
                    out[key] = float(text) if any(ch in text for ch in ".eE") else int(text)
                except ValueError:
                    out[key] = text
        converted.append(out)
    return converted


def current_head() -> str:
    ok, head = git("rev-parse", "HEAD")
    if not ok:
        raise ValueError(f"không đọc được HEAD: {head}")
    return head.strip()


def build_signature(market_session: str, head: str) -> str:
    digest = hashlib.sha256(f"{market_session}|{head}".encode())
    for relative in (
        "screen_snapshot.csv", "market_breadth.csv", "app.js", "style.css",
        "assets/js/value-format.js", "assets/js/company-panel.js",
        "assets/css/tailwind.generated.css",
    ):
        path = source_root(relative) / relative
        if not path.exists():
            raise ValueError(f"thiếu file build bắt buộc: {relative}")
        digest.update(relative.encode())
        digest.update(bytes.fromhex(sha256(path)))
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Build manifest + screener_data.js fallback: compute (read-only) + write (LIVE only)
# ---------------------------------------------------------------------------

def screener_fallback_content(rows: list[dict[str, str]], breadth: list[dict[str, str]],
                              market_session: str, generated_at: str) -> str:
    """Pure: the exact text that would become data/screener_data.js. No I/O."""
    meta = {"schema_version": 1, "generated_at": generated_at, "market_session": market_session}
    return (
        "window.SCREENER_DATA_META = " + json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + ";\n"
        "window.SCREEN_ROWS = " + json.dumps(project_surface(typed_rows(rows)), ensure_ascii=False, separators=(",", ":")) + ";\n"
        "window.BREADTH_ROWS = " + json.dumps(typed_rows(breadth), ensure_ascii=False, separators=(",", ":")) + ";\n"
    )


def file_entry(relative: str) -> dict[str, object]:
    path = source_root(relative) / relative
    stat = path.stat()
    from stocklookup_core.acquisition.vietstock_policy import publication_bytes
    safe = (public_artifact_bytes(path) if relative in COPY_ARTIFACTS
            else publication_bytes(path.read_bytes(), path.suffix))
    return {
        "sha256": hashlib.sha256(safe).hexdigest(), "size": len(safe),
        "mtime": datetime.fromtimestamp(stat.st_mtime, VN_TZ).isoformat(timespec="seconds"),
    }


def compute_published_at(existing: dict[str, object], build_id: str, live: bool,
                         now: datetime | None = None) -> str | None:
    """None until a --live run actually commits this exact build_id for the first time.

    Mirrors generated_at's carry-forward rule (unchanged build_id -> unchanged value), which
    keeps republishing an unchanged release a true no-op (docs/release_publication_contract.md).
    Unlike generated_at, this starts out None: a dry run previews the content that *would* be
    generated, but must never claim a publish that did not happen, and new content that has not
    yet been committed by a --live run has no publish instant yet either.

    `now` is injectable (defaults to a real VN_TZ clock read) so callers -- currently only the
    test suite -- can pin the instant instead of depending on wall-clock timing.
    """
    if existing.get("build_id") == build_id:
        return existing.get("published_at")  # type: ignore[return-value]
    if not live:
        return None
    return (now or datetime.now(VN_TZ)).isoformat(timespec="seconds")


CANDLESTICK_SIDECAR = "data/candlestick_patterns.json"


def candlestick_signal_domain(market_session: str) -> dict[str, object] | None:
    """build_info ``domains.signals`` for the candlestick sidecar already in the web root.

    Additive and fail-closed: only a ``current_session_candlestick_projection/v1`` payload whose
    own identity verifies and whose source session equals this release's session is CURRENT.
    A legacy scan (e.g. the frozen 2026-08-25 ``candle_scan.py`` output) is published as
    explicitly not current, never as an implicit pass. No sidecar -> no domain (unchanged).
    """
    # The manifest is computed BEFORE copy_public_artifacts() runs, so read the bytes this run
    # will actually serve: the BACKEND_ROOT copy when one exists (COPY_ARTIFACTS mirrors it into
    # WEB_ROOT), otherwise the file already in WEB_ROOT. Reading WEB_ROOT unconditionally
    # attested the previous release's sidecar (found by the 2026-11-06 staging publish).
    backend = BACKEND_ROOT / CANDLESTICK_SIDECAR
    path = backend if BACKEND_ROOT != WEB_ROOT and backend.is_file() else WEB_ROOT / CANDLESTICK_SIDECAR
    if not path.is_file():
        return None
    from stocklookup_core.tactical import current_session_candlestick_projection as candles
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        payload = None
    component = candles.component_state(payload, market_session)
    current = component["status"] == "CURRENT"
    return {
        "status": "CURRENT" if current else component["status"],
        "source_session": market_session if current else component.get("source_session"),
        "reason_codes": [] if current else list(component.get("reason_codes") or []),
        "components": {"candlestick_patterns": component},
    }


def compute_manifest(rows: list[dict[str, str]], breadth: list[dict[str, str]],
                     market_session: str, head: str, live: bool = False,
                     workspace: Mapping[str, object] | None = None,
                     cockpit: Mapping[str, object] | None = None) -> tuple[dict[str, object], str]:
    """Pure: compute the manifest dict + the screener_data.js content it references.

    Reads existing on-disk files (screen_snapshot.csv, market_breadth.csv, the
    build-signature inputs, and the previous data/build_info.json if present)
    but never writes anything. Safe to call in dry-run. `live` only selects which value
    published_at computes to (see compute_published_at) -- it never triggers I/O here.

    ``workspace``, when supplied, is the already-validated `validate_workspace_projection()`
    payload for this exact release (its ``as_of_session`` is already proven == market_session
    before this function is ever called -- see main()). WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_
    DAILY_DASHBOARD_BINDING_V1: additive only. This records the Workspace product's own session
    directly on the manifest this publisher writes, so `tools/run_owner_daily.py`'s Dashboard
    session gate can prove ``build_info.market_session == investment_workspace.source_session``
    against the exact bytes this governed publisher produced, without a second/parallel
    build_info schema. Never required by any existing caller: omitted, the manifest is
    byte-identical to before.
    """
    signature = build_signature(market_session, head)
    build_id = f"{market_session}-{head[:7]}-{signature[:10]}"
    existing_path = WEB_ROOT / "data/build_info.json"
    existing: dict[str, object] = {}
    if existing_path.exists():
        try:
            existing = json.loads(existing_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}
    generated_at = (existing.get("generated_at") if existing.get("build_id") == build_id else None)
    generated_at = str(generated_at or datetime.now(VN_TZ).isoformat(timespec="seconds"))
    published_at = compute_published_at(existing, build_id, live)
    screener_js_content = screener_fallback_content(rows, breadth, market_session, generated_at)
    tracked_files = ["screen_snapshot.csv", "market_breadth.csv"]
    tracked_files += [name for name in ("analysis_latest.json", "ai_report_latest.md", "ai_report_latest.json")
                      if (source_root(name) / name).exists()]
    files: dict[str, object] = {name: file_entry(name) for name in tracked_files}
    files["data/screener_data.js"] = {
        "sha256": content_sha256(screener_js_content),
        "size": len(screener_js_content.encode("utf-8")),
        # Chưa ghi ra đĩa ở giai đoạn compute (dry-run có thể dừng ở đây) nên
        # chưa có mtime thật; live apply sẽ có mtime thật sau khi write_build_manifest() ghi file.
        "mtime": None,
    }
    bundle_path = source_root("analysis_bundle.json") / "analysis_bundle.json"

    basis_contract: dict[str, object] = {
        "price_basis": "unknown",
        "price_basis_verified": False,
        "is_actionable": False,
        "volume_basis": "unknown",
        "volume_basis_verified": False,
        "adjustment_source": None,
        "effective_date": None,
        "limitations": ["Price basis is unverified or unknown; corporate actions may affect price and return calculations."],
    }
    if bundle_path.exists():
        try:
            from stocklookup_core.acquisition.vietstock_policy import publication_bytes
            b_data = json.loads(publication_bytes(bundle_path.read_bytes(), ".json"))
            if isinstance(b_data, dict):
                prov = b_data.get("price_basis_provenance")
                if isinstance(prov, dict):
                    basis_contract.update({
                        "price_basis": prov.get("price_basis", b_data.get("price_basis", "unknown")),
                        "price_basis_verified": prov.get("price_basis_verified", b_data.get("price_basis_verified", False)),
                        "is_actionable": prov.get("is_actionable", False),
                        "volume_basis": prov.get("volume_basis", "unknown"),
                        "volume_basis_verified": prov.get("volume_basis_verified", False) is True,
                        "adjustment_source": prov.get("adjustment_source"),
                        "effective_date": prov.get("effective_date"),
                        "limitations": prov.get("limitations", basis_contract["limitations"]),
                    })
                elif "price_basis" in b_data:
                    basis_contract["price_basis"] = str(b_data["price_basis"])
                    basis_contract["price_basis_verified"] = b_data.get("price_basis_verified") is True
        except (OSError, json.JSONDecodeError):
            pass

    manifest: dict[str, object] = {
        "schema_version": 1,
        "build_id": build_id,
        "generated_at": generated_at,
        "published_at": published_at,
        "market_session": market_session,
        "git_commit": head,
        # The final publication SHA cannot be embedded in the files that create it
        # without a nondeterministic commit-recursion.  This is deliberately the
        # pre-publication source checkout used to build this artifact set.
        "git_commit_semantics": "pre_publication_source_head",
        "row_counts": {"screen_snapshot": len(rows), "market_breadth": len(breadth)},
        "price_basis_contract": basis_contract,
        "files": files,
    }
    signals = candlestick_signal_domain(market_session)
    if signals is not None:
        manifest["domains"] = {"signals": signals}
    if workspace is not None:
        manifest["investment_workspace"] = {
            "status": "CURRENT" if workspace.get("as_of_session") == market_session else "SESSION_MISMATCH",
            "source_session": workspace.get("as_of_session"),
            "artifact_identity": workspace.get("artifact_identity"),
        }
    if cockpit is not None:
        # Same additive pattern as investment_workspace: Owner Daily proves the served cockpit's
        # session against these exact bytes (M1_LIVE_ACCEPTANCE_CORRECTIVE_V1).
        manifest["current_decision_cockpit"] = {
            "status": "CURRENT" if cockpit.get("session") == market_session else "SESSION_MISMATCH",
            "source_session": cockpit.get("session"),
            "projection_identity": cockpit.get("projection_identity"),
            "operation_identity": (cockpit.get("source") or {}).get("operation_identity"),
        }
    return manifest, screener_js_content


def write_build_manifest(manifest: dict[str, object], screener_js_content: str) -> dict[str, object]:
    """Apply: write data/screener_data.js, data/build_info.json, data/build_info.js. LIVE only.

    Takes the already-computed manifest/content from compute_manifest() so
    preview and live always agree on build_id/content — this function only
    performs the filesystem writes and re-derives the real (post-write) file
    entries for what actually landed on disk.
    """
    changed = write_if_changed(WEB_ROOT / "data/screener_data.js", screener_js_content)
    log(f"Fallback screener_data.js: {'đã tái tạo' if changed else 'không đổi'}.")
    manifest = dict(manifest)
    files = dict(manifest["files"])  # type: ignore[arg-type]
    files["data/screener_data.js"] = file_entry("data/screener_data.js")
    manifest["files"] = files
    existing_path = WEB_ROOT / "data/build_info.json"
    payload = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    write_if_changed(existing_path, payload)
    write_if_changed(
        WEB_ROOT / "data/build_info.js",
        "window.STOCK_LOOKUP_BUILD_INFO = "
        + json.dumps(manifest, ensure_ascii=False, separators=(",", ":"))
        + ";\nwindow.BUILD_INFO = window.STOCK_LOOKUP_BUILD_INFO;\n",
    )
    # Parse lại chính artifact vừa tạo; hỏng JSON phải dừng trước git.
    json.loads(existing_path.read_text(encoding="utf-8"))
    log(f"Build manifest: {manifest['build_id']} · {manifest['generated_at']}")
    try:
        bc = manifest.get("price_basis_contract", {})
        ev = build_observability_event(
            EventStage.PUBLISH_DASHBOARD,
            EventOutcome.SUCCESS,
            artifact_filename="build_info.json",
            sha256=hashlib.sha256(existing_path.read_bytes()).hexdigest(),
            size_bytes=existing_path.stat().st_size,
            price_basis=bc.get("price_basis") if isinstance(bc, dict) else None,
            volume_basis=bc.get("volume_basis") if isinstance(bc, dict) else None,
            is_actionable=bc.get("is_actionable") if isinstance(bc, dict) else None,
            is_live_write=True,
            target_path=existing_path,
        )
        emit_observability_event(ev, WEB_ROOT / "logs" / "observability_events.jsonl")
    except Exception:
        pass
    return manifest


# ---------------------------------------------------------------------------
# Asset cache-busting in HTML: plan (read-only) + apply (writes, LIVE only)
# ---------------------------------------------------------------------------

def _versioned_html(original: str, build_id: str) -> str:
    """Pure text transform — no I/O. Shared by plan_asset_versions() and update_asset_versions()
    so preview and live can never disagree about which pages/tags would change."""
    def replace(match: re.Match[str]) -> str:
        url = match.group("url")
        if url.startswith(("http://", "https://", "//", "data:", "#", "/")):
            return match.group(0)
        bare = url.split("?", 1)[0].split("#", 1)[0]
        if not bare.lower().endswith((".js", ".css")):
            return match.group(0)
        return f"{match.group('prefix')}{bare}?v={build_id}{match.group('quote')}"
    return ASSET_VERSION_ATTR_RE.sub(replace, original)


def plan_asset_versions(build_id: str) -> list[str]:
    """Return the HTML page names that a live run would rewrite. Never touches disk."""
    changed: list[str] = []
    for page in sorted(WEB_ROOT.glob("*.html")):
        original = page.read_text(encoding="utf-8")
        if _versioned_html(original, build_id) != original:
            changed.append(page.name)
    return changed


def update_asset_versions(build_id: str) -> list[str]:
    """Apply: actually rewrite the HTML pages computed by plan_asset_versions(). LIVE only."""
    changed: list[str] = []
    for page in sorted(WEB_ROOT.glob("*.html")):
        original = page.read_text(encoding="utf-8")
        updated = _versioned_html(original, build_id)
        if updated != original:
            page.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(page.name)
    log(f"Asset cache token {build_id}: cập nhật {len(changed)} trang.")
    return changed


def discover_workspace_shard_files() -> list[str]:
    """Every workspace detail shard currently on disk in WEB_ROOT, as repo-relative paths.

    Shard filenames are dynamic (one per workspace_public_read_model.shard_key_for_ticker()
    bucket actually populated this run), so -- unlike WORKSPACE_INDEX_ASSET -- they cannot be a
    static SAFE_WEB_ARTIFACTS entry. Discovered by directory listing instead, same as
    OPTIONAL_SAFE_WEB_ARTIFACTS' existence-conditional inclusion just above.
    """
    detail_dir = WEB_ROOT / WORKSPACE_DETAIL_DIR
    if not detail_dir.is_dir():
        return []
    return sorted(f"{WORKSPACE_DETAIL_DIR}/{path.name}" for path in detail_dir.glob("*.json"))


def validate_json_artifacts() -> None:
    required = set(SAFE_WEB_ARTIFACTS)
    optional_present = {
        relative for relative in OPTIONAL_SAFE_WEB_ARTIFACTS
        if (WEB_ROOT / relative).is_file()
    }
    for relative in sorted(required | optional_present | set(discover_workspace_shard_files())):
        if not relative.endswith(".json"):
            continue
        path = WEB_ROOT / relative
        if not path.exists() or path.stat().st_size == 0:
            if relative in OPTIONAL_SAFE_WEB_ARTIFACTS:
                continue
            raise ValueError(f"artifact JSON thiếu/rỗng: {relative}")
        json.loads(path.read_text(encoding="utf-8-sig"))


def build_whitelist() -> list[str]:
    pages = sorted(path.name for path in WEB_ROOT.glob("*.html"))
    paths = set(pages) | SAFE_WEB_ARTIFACTS | set(discover_workspace_shard_files())
    for relative in OPTIONAL_SAFE_WEB_ARTIFACTS:
        if (WEB_ROOT / relative).is_file():
            paths.add(relative)
    attr_re = re.compile(r'(?:src|href)=["\']([^"\']+)["\']', re.I)
    data_re = re.compile(r'["\']([\w./-]+\.(?:csv|json|md))["\']', re.I)
    for relative in pages:
        text = (WEB_ROOT / relative).read_text(encoding="utf-8")
        paths.update(attr_re.findall(text))
        paths.update(data_re.findall(text))
    # A download("name.json", ...) literal names a file the browser builds from local state
    # (e.g. portfolio.js's private review export). It is never a served file, so it must not
    # be required on disk, and it is never published.
    download_re = re.compile(r'\bdownload\(\s*["\']([\w./-]+)["\']')
    client_downloads: set[str] = set()
    for script in list(WEB_ROOT.glob("*.js")) + list((WEB_ROOT / "assets/js").glob("*.js")):
        text = script.read_text(encoding="utf-8")
        client_downloads.update(download_re.findall(text))
        paths.update(data_re.findall(text))
    paths -= client_downloads - SAFE_WEB_ARTIFACTS
    cleaned: set[str] = set()
    for raw in paths:
        relative = raw.replace("\\", "/").split("?", 1)[0].split("#", 1)[0]
        # A bare in-page anchor (`href="#"`, `href="#section"`) strips to "" here -- a real,
        # ordinary placeholder/jump link, never a file reference. Requiring an empty string to
        # exist as a file was a latent defect this milestone's real-checkout validation surfaced
        # (WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_DAILY_DASHBOARD_BINDING_V1), independent of any
        # actual missing artifact.
        if not relative:
            continue
        if relative.startswith(("http://", "https://", "//", "/", "data:")) or ".." in relative.split("/"):
            continue
        if relative in NEVER_PUBLISH:
            continue
        cleaned.add(relative)
    missing = sorted(relative for relative in cleaned if not (WEB_ROOT / relative).is_file())
    if missing:
        raise ValueError(f"whitelist tham chiếu file thiếu: {', '.join(missing)}")
    leaked = sorted(set(cleaned) & NEVER_PUBLISH)
    if leaked:
        raise ValueError(f"denylist lọt vào whitelist: {', '.join(leaked)}")
    return sorted(cleaned)


def compute_current_session_companions(market_session: str, build_id: str) -> dashboard_session_companions.SessionCompanionPlan:
    """Pure: plan the current-session public companions from retained canonical evidence."""
    return dashboard_session_companions.compute_session_companions(
        SCRIPT_ROOT,
        market_session,
        producer_commit=dashboard_session_companions.producer_git_head(SCRIPT_ROOT),
        producer_commit_summary=dashboard_session_companions.producer_git_subject(SCRIPT_ROOT),
        build_id=build_id,
    )


def run_release_smoke_tests() -> int:
    """Run tests/release-smoke.test.js against WEB_ROOT — the exact post-copy worktree —
    via `node --test`. LIVE only, and only after copy_public_artifacts()/write_build_manifest()
    have run: a dry-run has not copied anything yet, so there is no post-copy worktree to
    test. This is the authoritative content check trusted_subset_contract cannot perform
    (rendered HTML, per-ticker Altman/statement-taxonomy sections) — it must pass before
    any git add/commit/push. See tests/release-smoke.test.js's own docstring: it runs
    against the committed analysis_bundle.json/bundle_manifest.json, not a fixture."""
    test_path = WEB_ROOT / "tests" / "release-smoke.test.js"
    if not test_path.is_file():
        log(f"[LỖI] không thấy {test_path} — release-smoke bắt buộc trước khi commit.")
        return 1
    proc = subprocess.run(["node", "--test", str(test_path)], cwd=WEB_ROOT,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    for stream in (proc.stdout, proc.stderr):
        if stream:
            log(stream.rstrip())
    return proc.returncode


def git_preflight() -> tuple[str, str, str]:
    ok, root = git("rev-parse", "--show-toplevel")
    if not ok or Path(root).resolve() != WEB_ROOT:
        raise ValueError(f"WEB_ROOT không phải git root: {root}")
    ok, branch = git("branch", "--show-current")
    if not ok or not branch.strip():
        raise ValueError("không xác định được branch hiện tại")
    ok, remote = git("remote", "get-url", "origin")
    if not ok or not remote.strip():
        raise ValueError("thiếu remote origin")
    ok, conflicts = git("diff", "--name-only", "--diff-filter=U")
    if not ok or conflicts:
        raise ValueError(f"worktree có conflict: {conflicts}")
    ok, head = git("rev-parse", "HEAD")
    if not ok:
        raise ValueError(head)
    ok, origin_main = git("rev-parse", "origin/main")
    try:
        assert_web_checkout_identity(
            WEB_ROOT,
            backend_dir=BACKEND_ROOT,
            origin_url=remote.strip(),
            branch=branch.strip(),
            head=head.strip(),
            origin_main=origin_main.strip() if ok else None,
            live=LIVE_MODE,
            git_toplevel=Path(root),
        )
    except ReleaseIdentityError as exc:
        raise ValueError(str(exc)) from exc
    ok, when = git("show", "-s", "--format=%cI", "HEAD")
    log(f"Git root={root} · branch={branch} · origin={remote}")
    log(f"Local HEAD={head} · commit_time={when if ok else '?'}")
    return branch.strip(), remote.strip(), head.strip()


def sync_remote_before_live(branch: str) -> None:
    """Refresh the remote ref and fail closed; never pull during publication.

    The release orchestrator may already have promoted a verified trusted subset into
    this worktree for its one-commit ``all`` transaction.  Pulling at this point would
    mix an external commit into that transaction, so an advanced remote is a terminal
    race, not an invitation to synchronize the checkout.
    """
    ok, output = git("fetch", "origin", branch)
    if not ok:
        raise ValueError(f"git fetch thất bại: {output}")
    ok, remote_head = git("rev-parse", f"origin/{branch}")
    if not ok:
        raise ValueError(f"không đọc được origin/{branch}: {remote_head}")
    ok, relation = git("rev-list", "--left-right", "--count", f"HEAD...origin/{branch}")
    if not ok:
        raise ValueError(relation)
    ahead, behind = [int(part) for part in relation.split()]
    log(f"Remote origin/{branch}={remote_head} · local ahead={ahead}, behind={behind}")
    if ahead or behind:
        raise ValueError(
            "Dashboard HEAD no longer equals origin before final publication "
            f"(ahead={ahead}, behind={behind}); refusing to merge or pull"
        )


def publish_live(whitelist: list[str], branch: str,
                 *, required_release_paths: tuple[str, ...] = ()) -> int:
    ok, staged_before = git("diff", "--cached", "--name-only")
    if not ok:
        return fail(staged_before)
    unrelated = sorted(set(staged_before.splitlines()) - set(whitelist))
    if unrelated:
        return fail(f"đang có file staged ngoài whitelist: {', '.join(unrelated)}")
    ok, output = git("add", "--", *whitelist)
    if not ok:
        return fail(f"git add whitelist thất bại: {output}")
    ok, staged = git("diff", "--cached", "--name-only")
    staged_files = [line for line in staged.splitlines() if line]
    if not ok or set(staged_files) - set(whitelist):
        return fail(f"stage vượt whitelist: {staged}")
    missing_required = [
        relative for relative in required_release_paths
        if (WEB_ROOT / relative).is_file()
        and git("diff", "--name-only", "HEAD", "--", relative)[1].strip()
        and relative not in staged_files
    ]
    if missing_required:
        return fail("trusted subset changed but was not staged: " + ", ".join(missing_required))
    if not staged_files:
        log("Không có thay đổi; không commit/push.")
        return 0
    log(f"Staged {len(staged_files)} file: {', '.join(staged_files)}")
    message = f"Auto update dashboard data - {datetime.now(VN_TZ):%Y-%m-%d %H:%M} (giờ VN)"
    ok, output = git("commit", "-m", message)
    if not ok:
        return fail(f"git commit thất bại: {output}")
    ok, local_head = git("rev-parse", "HEAD")
    if not ok:
        return fail(local_head)
    log(f"Commit thành công: {local_head} · {message}")
    ok, output = git("push", "origin", f"HEAD:{branch}")
    if not ok:
        return fail(f"git push thất bại: {output}")
    ok, remote_line = git("ls-remote", "origin", f"refs/heads/{branch}")
    remote_head = remote_line.split()[0] if ok and remote_line else ""
    if not ok or remote_head != local_head.strip():
        return fail(f"remote SHA không khớp sau push: local={local_head}, remote={remote_head or remote_line}")
    log(f"Push và verify thành công: origin/{branch}={remote_head}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build/publish dashboard with atomic writes, asset versioning, basis contracts, and Phase 2A pipeline integration.")
    parser.add_argument("--live", action="store_true", help="cho phép ghi file, fetch/add/commit/push thật")
    parser.add_argument("--include-trusted-subset", action="store_true",
                        help="Stage and verify every canonical trusted-subset artifact in this final commit.")
    parser.add_argument("--isolated-test-fixture", action="store_true", help="cho phép BACKEND_ROOT trùng WEB_ROOT trong môi trường test isolated")
    parser.add_argument("--cockpit-projection-source", type=Path, default=None,
                        help="accepted for orchestrator compatibility; does not select a dashboard-repo publisher")
    parser.add_argument("--expected-cockpit-session", default=None)
    parser.add_argument("--expected-cockpit-operation-identity", default=None)
    parser.add_argument("--workspace-projection-source", type=Path, default=None,
                        help="Explicit validated Investment Workspace dashboard projection required for current product surfaces.")
    parser.add_argument("--screener-projection-source", type=Path, default=None,
                        help="Optional Producer screener_master_projection/v1 JSON copied into the Dashboard allowlist when present.")
    parser.add_argument("--home-summary-source", type=Path, default=None,
                        help="Optional Producer dashboard_home_summary/v1 JSON copied into the Dashboard allowlist when present.")
    args = parser.parse_args()

    global LIVE_MODE
    LIVE_MODE = args.live
    mode = "LIVE" if args.live else "DRY-RUN (read-only)"
    log(f"=== publish_dashboard {mode} ===")
    log(f"Backend={BACKEND_ROOT} · Web={WEB_ROOT}")

    try:
        assert_producer_publisher_file(Path(__file__), role="publish_dashboard")
        assert_runtime_root_identity(BACKEND_ROOT)
    except ReleaseIdentityError as exc:
        return fail(str(exc))

    if args.isolated_test_fixture:
        os.environ.setdefault(
            "STOCK_LOOKUP_RELEASE_IDENTITY_TEST_FIXTURE", str(WEB_ROOT.resolve())
        )

    if BACKEND_ROOT.resolve() == WEB_ROOT.resolve() and not args.isolated_test_fixture:
        return fail(f"BACKEND_ROOT và WEB_ROOT trùng nhau ({BACKEND_ROOT}). Cannot publish backend artifacts from web root to itself. Set STOCK_LOOKUP_BACKEND_DIR to point to dashboard-runtime (e.g. C:\\Projects\\StockLookup\\dashboard-runtime).")

    try:
        branch, _remote, head = git_preflight()
        session_report = validate_release_session()
    except (OSError, ValueError, json.JSONDecodeError, csv.Error) as exc:
        return fail(str(exc))

    for line in session_report.render():
        log(line)
    if not session_report.ready:
        return fail("release session validation failed — see SESSION_MISMATCH above; "
                     "no artifact was copied, no manifest written, no git mutation performed")

    try:
        if args.live:
            sync_remote_before_live(branch)
            head = current_head()
        rows, breadth, market_session = validate_snapshot()
        workspace_source = args.workspace_projection_source or (BACKEND_ROOT / WORKSPACE_ASSET)
        workspace = validate_workspace_projection(workspace_source, market_session)
        screener_source = args.screener_projection_source or (BACKEND_ROOT / SCREENER_MASTER_ASSET)
        screener = None
        if screener_source.is_file():
            screener = validate_screener_master_projection(screener_source, market_session)
        home_summary_source = args.home_summary_source or (BACKEND_ROOT / HOME_SUMMARY_ASSET)
        home_summary = None
        if home_summary_source.is_file():
            home_summary = validate_dashboard_home_summary(
                home_summary_source, market_session,
                screener_artifact_identity=screener.get("artifact_identity") if screener else None,
            )
        cockpit_source = BACKEND_ROOT / COCKPIT_ASSET
        cockpit = validate_current_decision_cockpit(cockpit_source, market_session)
        copy_plan = plan_copy_artifacts()
        manifest, screener_js_content = compute_manifest(rows, breadth, market_session, head, live=args.live,
                                                         workspace=workspace, cockpit=cockpit)
        version_plan = plan_asset_versions(str(manifest["build_id"]))
        companion_plan = compute_current_session_companions(market_session, str(manifest["build_id"]))
        # LIVE mode validates the real post-copy state below (after copy_public_artifacts()) --
        # that is the meaningful check, and `whitelist` is fully recomputed there too. This
        # pre-copy validate/whitelist pass only serves the dry-run preview, where no copy ever
        # happens so it is the only signal available; requiring it to already hold in LIVE mode
        # too meant the very first publish of a not-yet-fully-published WEB_ROOT could never
        # succeed, since copy_plan above is only a plan, not yet applied (surfaced by
        # WORKSPACE_DIAGNOSTIC_TRANSPARENCY_AND_DAILY_DASHBOARD_BINDING_V1's real 2026-09-16
        # validation against the live market-dashboard checkout).
        whitelist: list[str] = []
        if not args.live:
            validate_json_artifacts()
            whitelist = build_whitelist()
            if args.include_trusted_subset:
                whitelist = sorted(set(whitelist) | set(trusted_subset_contract.TRUSTED_SUBSET_ARTIFACTS))
            whitelist = dashboard_session_companions.extend_whitelist(
                whitelist, companion_plan, web_root=WEB_ROOT, require_exist=False,
            )
    except (OSError, ValueError, json.JSONDecodeError, csv.Error,
            dashboard_session_companions.DashboardSessionCompanionError) as exc:
        return fail(str(exc))

    if not args.live:
        log("[DRY-RUN] Kiểm tra xong — CHƯA copy artifact, CHƯA ghi manifest, CHƯA sửa "
            "HTML/CSS/JS, CHƯA git add/commit/push. Không file nào trên đĩa bị thay đổi.")
        log(f"[DRY-RUN] Sẽ copy {len(copy_plan)} artifact từ backend: "
            f"{', '.join(copy_plan) or '(không có — backend=web hoặc đã khớp)'}")
        planned_index, planned_shards = workspace_public_read_model.build_public_read_model(workspace)
        log(f"[DRY-RUN] Workspace product: {workspace_source} · {len(workspace['cards'])} cards · session {workspace['as_of_session']} · {workspace['artifact_identity']}")
        log(f"[DRY-RUN] Workspace read model dự kiến: {WORKSPACE_INDEX_ASSET} + {len(planned_shards)} shard trong {WORKSPACE_DETAIL_DIR}/ ({len(planned_index['cards'])} mã)")
        if screener is None:
            log("[DRY-RUN] Screener master projection: optional / not supplied")
        else:
            log(f"[DRY-RUN] Screener master projection: {screener_source} · {len(screener['cards'])} cards · {screener['artifact_identity']}")
        if home_summary is None:
            log("[DRY-RUN] Dashboard Home summary: optional / not supplied")
        else:
            log(f"[DRY-RUN] Dashboard Home summary: {home_summary_source} · {home_summary['denominator']} mã · {home_summary['artifact_identity']}")
        log(f"[DRY-RUN] Current decision cockpit: {cockpit_source} · session {cockpit['session']} · {cockpit['projection_identity']}")
        log(f"[DRY-RUN] Build id dự kiến (phiên {market_session}): {manifest['build_id']}")
        log(f"[DRY-RUN] Sẽ cập nhật asset-version trên {len(version_plan)} trang HTML: "
            f"{', '.join(version_plan) or '(không có)'}")
        if companion_plan.omitted:
            log(f"[DRY-RUN] Session companions omitted: {companion_plan.omit_reason}")
        else:
            log("[DRY-RUN] Session companions planned (zero mutation):")
            log(f"  {companion_plan.manifest_relpath}")
            log(f"  {companion_plan.report_relpath}")
        log(f"[DRY-RUN] Whitelist git nếu publish thật: {len(whitelist)} file")
        log("[DRY-RUN] Muốn xuất bản thật phải gọi rõ: publish_dashboard.py --live")
        return 0

    try:
        copy_public_artifacts()
        read_model_result = materialize_workspace_read_model(workspace)
        log(
            "Workspace read model: "
            f"index {'đã materialize' if read_model_result['index_changed'] else 'không đổi'} · "
            f"{read_model_result['shard_count']} shard ({read_model_result['shards_changed']} thay đổi, "
            f"{read_model_result['shards_removed']} gỡ bỏ) · {read_model_result['ticker_count']} mã."
        )
        verify_workspace_read_model_binding()
        retired_legacy = retire_legacy_workspace_monolith()
        if retired_legacy:
            log(f"Đã gỡ bỏ artifact Workspace cũ (đơn khối, không còn publish): {retired_legacy}")
        if screener is not None:
            screener_changed = copy_screener_master_projection(screener_source)
            log(f"Screener master projection: {'đã materialize' if screener_changed else 'không đổi'} ({len(screener['cards'])} cards).")
        if home_summary is not None:
            home_summary_changed = copy_dashboard_home_summary(home_summary_source)
            log(f"Dashboard Home summary: {'đã materialize' if home_summary_changed else 'không đổi'} ({home_summary['denominator']} mã).")
        cockpit_changed = copy_current_decision_cockpit(cockpit_source)
        log(f"Current decision cockpit: {'đã materialize' if cockpit_changed else 'không đổi'} (phiên {cockpit['session']}).")
        write_build_manifest(manifest, screener_js_content)
        update_asset_versions(str(manifest["build_id"]))
        if not companion_plan.omitted:
            written = dashboard_session_companions.apply_session_companions(WEB_ROOT, companion_plan)
            log("Session companions written before release-smoke: " + ", ".join(written))
        validate_json_artifacts()
        whitelist = build_whitelist()
        if retired_legacy:
            whitelist = sorted(set(whitelist) | {retired_legacy})
        if args.include_trusted_subset:
            whitelist = sorted(set(whitelist) | set(trusted_subset_contract.TRUSTED_SUBSET_ARTIFACTS))
        whitelist = dashboard_session_companions.extend_whitelist(
            whitelist, companion_plan, web_root=WEB_ROOT, require_exist=not companion_plan.omitted,
        )
        # Final egress includes already-present presentation artifacts and trusted
        # subsets, not only the files copied by this invocation.
        from stocklookup_core.acquisition.vietstock_policy import publication_bytes
        for relative in whitelist:
            public_copy = WEB_ROOT / relative
            if public_copy.is_file() and public_copy.suffix in {".json", ".js", ".md"}:
                raw = public_copy.read_bytes()
                safe = publication_bytes(raw, public_copy.suffix)
                if safe != raw:
                    atomic_write_file(public_copy, safe)
    except (OSError, ValueError, json.JSONDecodeError, csv.Error,
            dashboard_session_companions.DashboardSessionCompanionError) as exc:
        return fail(str(exc))

    smoke_rc = run_release_smoke_tests()
    if smoke_rc != 0:
        return fail(f"tests/release-smoke.test.js failed with exit code {smoke_rc}; "
                     "no git mutation performed")

    if args.include_trusted_subset:
        trusted_report = trusted_subset_contract.verify_trusted_subset(WEB_ROOT)
        for line in trusted_report.render():
            log(line)
        if not trusted_report.ready:
            return fail("full trusted-subset verification failed; no git mutation performed")

    ok, diff_check = git("diff", "--check", "--", *whitelist)
    if not ok:
        return fail(f"git diff --check thất bại: {diff_check}")
    ok, status = git("status", "--porcelain", "--", *whitelist)
    if not ok:
        return fail(f"git status thất bại: {status}")
    changed = [line for line in status.splitlines() if line]
    log(f"Whitelist hợp lệ: {len(whitelist)} file; thay đổi: {len(changed)}.")
    for line in changed:
        log(f"  {line}")
    if not changed:
        log("Không có thay đổi; exit 0, không commit/push.")
        return 0
    return publish_live(
        whitelist,
        branch,
        required_release_paths=(trusted_subset_contract.TRUSTED_SUBSET_ARTIFACTS
                                if args.include_trusted_subset else ()),
    )


if __name__ == "__main__":
    raise SystemExit(main())
