"""V-AUTO collection stop and public egress boundary; V-OWNER private research.

Retained files are unchanged. The automated switch never grants public rights.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, build_opener

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "vietstock_collection.json"
REASON = "VIETSTOCK_AUTOMATED_COLLECTION_DISABLED_TERMS_OF_USE"
RETENTION_LABEL = "LOCAL_READ_ONLY_RESTRICTED_NO_PUBLICATION"
OWNER_GRANT = "HL_OWNER_20261129_VIETSTOCK_OWNER_ACCOUNT_PERSONAL_RESEARCH"
OWNER_ATTRIBUTION = "Vietstock Finance (Owner personal account)"
OWNER_RESTRICTION = "Owner personal research; no public redistribution; no raw-file export; no automated high-frequency collection"


def owner_finance_provider(value: Any) -> bool:
    return isinstance(value, str) and value.upper().replace(" ", "_") in {
        "VIETSTOCK", "VIETSTOCKOWNER", "VIETSTOCK_FINANCE_STANDARD", "VIETSTOCK_FINANCE"}


def owner_research_labels() -> dict[str, Any]:
    """Labels for existing structured imports, never a collection permission."""
    return {"tier": "PROVIDER_RESEARCH", "attribution": OWNER_ATTRIBUTION,
            "rights_grant_ids": [OWNER_GRANT], "restriction": OWNER_RESTRICTION,
            "retained_data_policy": "OWNER_PERSONAL_RESEARCH_NO_PUBLIC_REDISTRIBUTION"}


def contains_raw_export(value: Any) -> bool:
    """Known raw/bulk payload containers are forbidden in a private research view."""
    if isinstance(value, Mapping):
        return any(str(key).lower() in {
            "observations", "raw_files", "raw_file", "raw_bytes", "file_bytes", "raw_content",
            "raw_rows", "statement_tables", "bulk_statement_tables", "statement_cells", "cells",
        } or contains_raw_export(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(contains_raw_export(item) for item in value)
    return False
_INDEPENDENT_OFFICIAL_ROUTE = "OWNER_APPROVED_OFFICIAL_ISSUER_RESEARCH_NOT_VIETSTOCK"
# Retained mirror provenance is documented in docs/vcb_fy2024_banking_identity_qualification.md.
# This identifies old records that omit the hosting URL; hash equality grants no rights.
_RESTRICTED_LEGACY_DOCUMENT_SHA256 = frozenset({
    "63498215e56d0d61a6c27c161913395cdbac45a027017b308301b771e27aa104",
})


def automated_collection_enabled() -> bool:
    """Only a literal JSON true enables collection; missing/invalid fails closed."""
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        return isinstance(config, dict) and config.get("automated_collection_enabled") is True
    except (OSError, UnicodeError, ValueError):
        return False


_NON_STR_SCALARS = frozenset((int, float, bool, type(None)))


def _has_vietstock_text(text: str) -> bool:
    u = text.upper()
    return "VIETSTOCK" in u and "VIETSTOCK" in u.replace(_INDEPENDENT_OFFICIAL_ROUTE, "").replace(REASON, "")


def contains_vietstock(value: Any) -> bool:
    """Recognize source names, finance identifiers, locators and nested lineage.

    The existing independent-official rights route and our reason code are
    metadata, not Vietstock provenance. Do not quarantine those by substring.
    """
    t = type(value)
    if t is str:
        return _has_vietstock_text(value)
    if t in _NON_STR_SCALARS:
        return False
    if t is dict:
        for key, item in value.items():
            if _has_vietstock_text(key) if type(key) is str else contains_vietstock(key):
                return True
            it = type(item)
            if _has_vietstock_text(item) if it is str else (it not in _NON_STR_SCALARS and contains_vietstock(item)):
                return True
        return False
    if t is list or t is tuple:
        for item in value:
            it = type(item)
            if _has_vietstock_text(item) if it is str else (it not in _NON_STR_SCALARS and contains_vietstock(item)):
                return True
        return False
    if isinstance(value, str):
        return _has_vietstock_text(value)
    if isinstance(value, Mapping):
        return any(contains_vietstock(key) or contains_vietstock(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(contains_vietstock(item) for item in value)
    return False


def collection_disabled_reason(source: Any) -> str | None:
    if isinstance(source, Mapping):
        return next((reason for item in source.items() for value in item
                     if (reason := collection_disabled_reason(value))), None)
    if isinstance(source, (list, tuple)):
        return next((reason for value in source if (reason := collection_disabled_reason(value))), None)
    if isinstance(source, str) and urlsplit(source).scheme.lower() in {"http", "https"}:
        # URL paths/query text on independent official hosts are not source identity.
        host = (urlsplit(source).hostname or "").lower().rstrip(".")
        restricted = host == "vietstock.vn" or host.endswith(".vietstock.vn")
        return REASON if restricted and not automated_collection_enabled() else None
    return REASON if contains_vietstock(source) and not automated_collection_enabled() else None


class VietstockCollectionDisabled(OSError):
    """A source-local skip, including when an independent URL redirects here."""

    def __init__(self) -> None:
        super().__init__(REASON)


class _CollectionRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if collection_disabled_reason(newurl):
            fp.close()
            raise VietstockCollectionDisabled()
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def guarded_urlopen(request: Any, *, timeout: float, context: Any = None) -> Any:
    """Local urllib opener: admit the initial URL and every redirect before I/O."""
    url = request if isinstance(request, str) else request.full_url
    if collection_disabled_reason(url):
        raise VietstockCollectionDisabled()
    handlers = [_CollectionRedirectHandler()]
    if context is not None:
        handlers.append(HTTPSHandler(context=context))
    return build_opener(*handlers).open(request, timeout=timeout)


def restricted_retained_record(record: Mapping[str, Any]) -> bool:
    if contains_vietstock(record):
        return True
    independent = (
        record.get("rights_route") == _INDEPENDENT_OFFICIAL_ROUTE
        and record.get("acquisition_route") == "INDEPENDENT_OFFICIAL_SOURCE"
        and record.get("rights_status") == "RESEARCH_AND_AI_READING_APPROVED"
    )
    digest = str(record.get("sha256") or record.get("document_sha256") or "").lower()
    if digest in _RESTRICTED_LEGACY_DOCUMENT_SHA256 and not independent:
        return True
    for value in record.values():
        if isinstance(value, Mapping) and restricted_retained_record(value):
            return True
        if isinstance(value, (list, tuple)) and any(
            isinstance(item, Mapping) and restricted_retained_record(item) for item in value
        ):
            return True
    return False


def unavailable_source() -> dict[str, Any]:
    """Status only: never include retained figures, titles, issuer lists or locators."""
    return {"availability": "UNAVAILABLE", "reason_codes": [REASON],
            "retained_data_policy": RETENTION_LABEL, "replacement_provider": None}


def publication_bytes(raw: bytes, suffix: str) -> bytes:
    """Status-only egress view of a restricted JSON/JS/Markdown artifact.

    Call only for presentation copies, never to rewrite retained source evidence.
    Ordinary bytes are returned exactly; the collection switch cannot open egress.
    """
    if suffix.lower() not in {".json", ".js", ".md"}:
        return raw
    text = raw.decode("utf-8-sig", errors="replace")
    marked = contains_vietstock(text)
    known_mirror = any(digest in text for digest in _RESTRICTED_LEGACY_DOCUMENT_SHA256)
    if not marked and not known_mirror:
        return raw
    if suffix.lower() == ".json":
        try:
            payload = json.loads(text)
        except ValueError:
            payload = None
        if not marked and isinstance(payload, Mapping) and not restricted_retained_record(payload):
            return raw
    status = json.dumps(unavailable_source(), sort_keys=True, separators=(",", ":"))
    if suffix.lower() == ".js":
        # Preserve the fallback's global name, but none of its original payload.
        match = re.match(r"\s*(window\.[A-Za-z_$][A-Za-z0-9_$]*)\s*=", text)
        name = match.group(1) if match else "window.STOCKLOOKUP_RESTRICTED_SOURCE_STATUS"
        return f"{name} = {status};\n".encode("utf-8")
    if suffix.lower() == ".md":
        return f"UNAVAILABLE: {REASON}\n\n{RETENTION_LABEL}\n".encode("utf-8")
    return (status + "\n").encode("utf-8")


def guarded_source_get(url: str, *, get: Any, headers: Mapping[str, str]) -> tuple[int, Mapping[str, str], bytes, str]:
    """The tuple fetchers' existing contract, with admission before every HTTP hop."""
    current = url
    for _ in range(6):
        reason = collection_disabled_reason(current)
        if reason:
            return 0, {"X-StockLookup-Unavailable-Reason": reason}, b"", current
        response = get(current, timeout=(5, 15), headers=headers, allow_redirects=False)
        if not (response.is_redirect or response.is_permanent_redirect):
            try:
                return response.status_code, dict(response.headers), response.content, response.url
            finally:
                response.close()
        location = response.headers.get("Location")
        response.close()
        if not location:
            break
        current = urljoin(current, location)
    return 0, {}, b"", current


def filter_news_frame(frame: Any) -> Any:
    """Return a consumer copy; the database/CSV and caller's frame stay untouched."""
    mask = [not contains_vietstock(row) for row in frame.to_dict("records")]
    result = frame.loc[mask].copy()
    result.attrs["restricted_source_status"] = unavailable_source()
    return result
