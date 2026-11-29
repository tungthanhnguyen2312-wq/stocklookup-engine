"""Vietstock collection stop and retained-source publication boundary.

No retained files are modified. Collection permission does not grant distribution
permission: retained Vietstock material remains local and read-only even after a
licensed operator enables collection.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "vietstock_collection.json"
REASON = "VIETSTOCK_AUTOMATED_COLLECTION_DISABLED_TERMS_OF_USE"
RETENTION_LABEL = "LOCAL_READ_ONLY_RESTRICTED_NO_PUBLICATION"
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


def contains_vietstock(value: Any) -> bool:
    """Recognize source names, finance identifiers, locators and nested lineage.

    The existing independent-official rights route and our reason code are
    metadata, not Vietstock provenance. Do not quarantine those by substring.
    """
    if isinstance(value, str):
        cleaned = value.upper().replace(_INDEPENDENT_OFFICIAL_ROUTE, "").replace(REASON, "")
        return "VIETSTOCK" in cleaned
    if isinstance(value, Mapping):
        return any(contains_vietstock(key) or contains_vietstock(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(contains_vietstock(item) for item in value)
    return False


def collection_disabled_reason(source: Any) -> str | None:
    return REASON if contains_vietstock(source) and not automated_collection_enabled() else None


def restricted_retained_record(record: Mapping[str, Any]) -> bool:
    if contains_vietstock(record):
        return True
    independent = (
        record.get("rights_route") == _INDEPENDENT_OFFICIAL_ROUTE
        and record.get("acquisition_route") == "INDEPENDENT_OFFICIAL_SOURCE"
        and record.get("rights_status") == "RESEARCH_AND_AI_READING_APPROVED"
    )
    digest = str(record.get("sha256") or record.get("document_sha256") or "").lower()
    return digest in _RESTRICTED_LEGACY_DOCUMENT_SHA256 and not independent


def unavailable_source() -> dict[str, Any]:
    """Status only: never include retained figures, titles, issuer lists or locators."""
    return {"availability": "UNAVAILABLE", "reason_codes": [REASON],
            "retained_data_policy": RETENTION_LABEL, "replacement_provider": None}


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
