"""Bounded content-addressed cache for pure official-PDF text extraction.

Only parser output is cached. Source admission, proof replay, knowledge cutoffs and
all decision-session logic remain outside this module and must run on every use.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
from typing import Any, Callable, Mapping, MutableMapping, Sequence


SCHEMA_VERSION = "official_document_parse_cache/v1"
CACHE_DIRECTORY = "official-document-parse-v1"
MAX_ENTRIES = 128
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_ENTRY_BYTES = 32 * 1024 * 1024
_SHA256 = re.compile(r"[0-9a-f]{64}")


class DocumentParseCacheError(ValueError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def extraction_code_identity() -> str:
    """Bind cache adoption to the exact extraction implementation bytes."""
    return _sha256(Path(__file__).read_bytes())


def resolve_cache_root() -> Path | None:
    """Resolve beneath the existing mutable runtime role, never a sealed session."""
    from runtime_paths import RUNTIME_ROOT_ENV, workspace_profile

    profile = workspace_profile()
    if profile:
        runtime = Path(profile["paths"]["runtime"])
    else:
        configured = os.environ.get(RUNTIME_ROOT_ENV, "").strip()
        if not configured:
            return None
        runtime = Path(configured).expanduser().resolve()
    return runtime / "evidence-cache" / CACHE_DIRECTORY


def build_cache_key(*, document_sha256: str, parser_version: str,
                    extraction_identity: str, relevant_config_digest: str) -> str:
    inputs = {
        "document_sha256": document_sha256,
        "parser": "pypdf",
        "parser_version": parser_version,
        "extraction_code_identity": extraction_identity,
        "relevant_config_digest": relevant_config_digest,
    }
    if (not _SHA256.fullmatch(document_sha256)
            or not _SHA256.fullmatch(extraction_identity)
            or not _SHA256.fullmatch(relevant_config_digest)
            or not isinstance(parser_version, str) or not parser_version):
        raise DocumentParseCacheError("CACHE_KEY_INPUT_INVALID")
    return _sha256(_canonical(inputs))


def _key_inputs(*, document_sha256: str, parser_version: str,
                extraction_identity: str, relevant_config_digest: str) -> dict[str, str]:
    return {
        "document_sha256": document_sha256,
        "parser": "pypdf",
        "parser_version": parser_version,
        "extraction_code_identity": extraction_identity,
        "relevant_config_digest": relevant_config_digest,
    }


def _strict_json(raw: bytes) -> Any:
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise DocumentParseCacheError("CACHE_DUPLICATE_KEY")
            value[key] = item
        return value

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(
                              DocumentParseCacheError("CACHE_NON_FINITE")))
    except (UnicodeError, ValueError, RecursionError) as exc:
        if isinstance(exc, DocumentParseCacheError):
            raise
        raise DocumentParseCacheError("CACHE_JSON_INVALID") from exc


def _validated_pages(value: Any, required_pages: Sequence[int]) -> dict[int, str]:
    required = tuple(sorted(set(required_pages)))
    if (not required or len(required) > 4096
            or any(type(page) is not int or page < 1 for page in required)
            or not isinstance(value, Mapping)
            or set(value) != {str(page) for page in required}):
        raise DocumentParseCacheError("CACHE_PAGE_SET_INVALID")
    pages = {}
    for page in required:
        text = value[str(page)]
        if not isinstance(text, str):
            raise DocumentParseCacheError("CACHE_PAGE_TEXT_INVALID")
        pages[page] = text
    return pages


def _load_entry(path: Path, *, key: str, expected_inputs: Mapping[str, str],
                required_pages: Sequence[int]) -> dict[int, str]:
    raw = path.read_bytes()
    if len(raw) > MAX_ENTRY_BYTES:
        raise DocumentParseCacheError("CACHE_ENTRY_TOO_LARGE")
    entry = _strict_json(raw)
    if not isinstance(entry, dict) or set(entry) != {
            "schema_version", "cache_key", "key_inputs", "pages", "content_sha256"}:
        raise DocumentParseCacheError("CACHE_SCHEMA_INVALID")
    if (entry["schema_version"] != SCHEMA_VERSION or entry["cache_key"] != key
            or entry["key_inputs"] != dict(expected_inputs)):
        raise DocumentParseCacheError("CACHE_IDENTITY_MISMATCH")
    content = {name: entry[name] for name in entry if name != "content_sha256"}
    if not _SHA256.fullmatch(str(entry["content_sha256"])) or _sha256(_canonical(content)) != entry["content_sha256"]:
        raise DocumentParseCacheError("CACHE_CONTENT_DIGEST_MISMATCH")
    return _validated_pages(entry["pages"], required_pages)


def _record(metrics: MutableMapping[str, int] | None, name: str) -> None:
    if metrics is not None:
        metrics[name] = int(metrics.get(name, 0)) + 1


def _extract_pdf_pages(document_bytes: bytes, required_pages: Sequence[int]) -> dict[int, str]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(document_bytes))
    required = tuple(sorted(set(required_pages)))
    if any(page > len(reader.pages) for page in required):
        raise DocumentParseCacheError("DOCUMENT_PAGE_OUT_OF_RANGE")
    return {page: reader.pages[page - 1].extract_text() or "" for page in required}


def _prune(cache_root: Path, *, incoming_bytes: int) -> bool:
    try:
        entries = [path for path in cache_root.glob("*.json")
                   if _SHA256.fullmatch(path.stem) and path.is_file()]
        rows = sorted(((path.stat().st_mtime_ns, path.name, path, path.stat().st_size)
                       for path in entries), key=lambda item: (item[0], item[1]))
        total = sum(row[3] for row in rows)
        while rows and (len(rows) >= MAX_ENTRIES or total + incoming_bytes > MAX_TOTAL_BYTES):
            _, _, path, size = rows.pop(0)
            path.unlink()
            total -= size
        return len(rows) < MAX_ENTRIES and total + incoming_bytes <= MAX_TOTAL_BYTES
    except OSError:
        return False


def _write_immutable(path: Path, payload: bytes) -> bool:
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        return True
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise


def load_or_extract_document_pages(*, document_bytes: bytes, document_sha256: str,
        required_pages: Sequence[int], relevant_config_digest: str, cache_root: Path | None,
        parser_version: str | None = None, extraction_identity: str | None = None,
        extractor: Callable[[bytes, Sequence[int]], Mapping[int, str]] | None = None,
        metrics: MutableMapping[str, int] | None = None) -> dict[int, str]:
    """Return exact parser pages; a miss or corrupt entry always reparses."""
    if _sha256(document_bytes) != document_sha256:
        raise DocumentParseCacheError("DOCUMENT_DIGEST_MISMATCH")
    if parser_version is None:
        import pypdf
        parser_version = str(pypdf.__version__)
    identity = extraction_identity or extraction_code_identity()
    key = build_cache_key(document_sha256=document_sha256, parser_version=parser_version,
                          extraction_identity=identity,
                          relevant_config_digest=relevant_config_digest)
    inputs = _key_inputs(document_sha256=document_sha256, parser_version=parser_version,
                         extraction_identity=identity,
                         relevant_config_digest=relevant_config_digest)
    destination = Path(cache_root) / f"{key}.json" if cache_root is not None else None
    if destination is not None and destination.is_file() and not destination.is_symlink():
        try:
            pages = _load_entry(destination, key=key, expected_inputs=inputs,
                                required_pages=required_pages)
            _record(metrics, "hits")
            return pages
        except (OSError, DocumentParseCacheError, TypeError, KeyError):
            _record(metrics, "corrupt_misses")
    else:
        _record(metrics, "misses")

    parsed = (extractor or _extract_pdf_pages)(document_bytes, required_pages)
    pages = _validated_pages({str(page): text for page, text in parsed.items()}, required_pages)
    if destination is None:
        _record(metrics, "write_bypasses")
        return pages
    if destination.exists():
        _record(metrics, "write_bypasses")
        return pages
    content = {
        "schema_version": SCHEMA_VERSION,
        "cache_key": key,
        "key_inputs": inputs,
        "pages": {str(page): pages[page] for page in sorted(pages)},
    }
    entry = {**content, "content_sha256": _sha256(_canonical(content))}
    payload = _canonical(entry) + b"\n"
    if len(payload) > MAX_ENTRY_BYTES:
        _record(metrics, "write_bypasses")
        return pages
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if _prune(destination.parent, incoming_bytes=len(payload)) and _write_immutable(destination, payload):
            _record(metrics, "writes")
        else:
            _record(metrics, "write_bypasses")
    except OSError:
        _record(metrics, "write_bypasses")
    return pages


def _validated_native_projection(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != {
            "artifact_identity", "fact_candidates_empty", "p3f13_panel_facts_empty",
            "page_text_by_number"}:
        raise DocumentParseCacheError("CACHE_NATIVE_PROJECTION_INVALID")
    pages = value["page_text_by_number"]
    if (not isinstance(value["artifact_identity"], str)
            or type(value["fact_candidates_empty"]) is not bool
            or type(value["p3f13_panel_facts_empty"]) is not bool
            or not isinstance(pages, Mapping) or len(pages) > 4096
            or any(not isinstance(key, str) or not key.isdigit() or int(key) < 1
                   or not isinstance(text, str) for key, text in pages.items())):
        raise DocumentParseCacheError("CACHE_NATIVE_PROJECTION_INVALID")
    return {
        "artifact_identity": value["artifact_identity"],
        "fact_candidates_empty": value["fact_candidates_empty"],
        "p3f13_panel_facts_empty": value["p3f13_panel_facts_empty"],
        "page_text_by_number": dict(pages),
    }


def _load_native_projection(path: Path, *, key: str,
                            expected_inputs: Mapping[str, str]) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) > MAX_ENTRY_BYTES:
        raise DocumentParseCacheError("CACHE_ENTRY_TOO_LARGE")
    entry = _strict_json(raw)
    if not isinstance(entry, dict) or set(entry) != {
            "schema_version", "cache_key", "key_inputs", "output_kind", "projection",
            "content_sha256"}:
        raise DocumentParseCacheError("CACHE_SCHEMA_INVALID")
    if (entry["schema_version"] != SCHEMA_VERSION or entry["cache_key"] != key
            or entry["key_inputs"] != dict(expected_inputs)
            or entry["output_kind"] != "native_verification_projection"):
        raise DocumentParseCacheError("CACHE_IDENTITY_MISMATCH")
    content = {name: entry[name] for name in entry if name != "content_sha256"}
    if not _SHA256.fullmatch(str(entry["content_sha256"])) or _sha256(_canonical(content)) != entry["content_sha256"]:
        raise DocumentParseCacheError("CACHE_CONTENT_DIGEST_MISMATCH")
    return _validated_native_projection(entry["projection"])


def load_or_build_native_projection(*, document_bytes: bytes, document_sha256: str,
        relevant_config_digest: str, cache_root: Path | None,
        builder: Callable[[], Mapping[str, Any]], parser_version: str | None = None,
        extraction_identity: str | None = None,
        metrics: MutableMapping[str, int] | None = None) -> dict[str, Any]:
    """Cache the session-independent native-extractor verification projection."""
    if _sha256(document_bytes) != document_sha256:
        raise DocumentParseCacheError("DOCUMENT_DIGEST_MISMATCH")
    if parser_version is None:
        import pypdf
        parser_version = str(pypdf.__version__)
    identity = extraction_identity or extraction_code_identity()
    key = build_cache_key(document_sha256=document_sha256, parser_version=parser_version,
                          extraction_identity=identity,
                          relevant_config_digest=relevant_config_digest)
    inputs = _key_inputs(document_sha256=document_sha256, parser_version=parser_version,
                         extraction_identity=identity,
                         relevant_config_digest=relevant_config_digest)
    destination = Path(cache_root) / f"{key}.json" if cache_root is not None else None
    if destination is not None and destination.is_file() and not destination.is_symlink():
        try:
            projection = _load_native_projection(destination, key=key, expected_inputs=inputs)
            _record(metrics, "native_hits")
            return projection
        except (OSError, DocumentParseCacheError, TypeError, KeyError):
            _record(metrics, "native_corrupt_misses")
    else:
        _record(metrics, "native_misses")
    projection = _validated_native_projection(builder())
    if destination is None:
        _record(metrics, "native_write_bypasses")
        return projection
    if destination.exists():
        _record(metrics, "native_write_bypasses")
        return projection
    content = {
        "schema_version": SCHEMA_VERSION,
        "cache_key": key,
        "key_inputs": inputs,
        "output_kind": "native_verification_projection",
        "projection": projection,
    }
    entry = {**content, "content_sha256": _sha256(_canonical(content))}
    payload = _canonical(entry) + b"\n"
    if len(payload) > MAX_ENTRY_BYTES:
        _record(metrics, "native_write_bypasses")
        return projection
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if _prune(destination.parent, incoming_bytes=len(payload)) and _write_immutable(destination, payload):
            _record(metrics, "native_writes")
        else:
            _record(metrics, "native_write_bypasses")
    except OSError:
        _record(metrics, "native_write_bypasses")
    return projection
