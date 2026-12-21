"""Bulk-safe DNSE OpenAPI market-data request boundary -- full-fidelity twin of
``dnse_market_data.request_capability``.

WHY A SEPARATE FUNCTION INSTEAD OF REUSING ``request_capability``
    ``dnse_market_data.request_capability`` is a *qualification-probe* tool: its
    result is meant to be safe to print, log, and drop into a Markdown
    evidence file, so it runs every response through ``_bound_large_lists``,
    which replaces any list longer than 20 items with a
    ``{"list_truncated": True, "sample_first": [...5], "sample_last": [...2]}``
    summary. That is the right behavior for a human-readable probe result and
    the wrong one for raw ingestion: a paginated ``/market/instruments`` page
    (up to ~100 rows) or an OHLC window (dozens to hundreds of bars) would be
    silently reduced to 7 sample rows before it ever reached the raw lake --
    an evidence-redaction gap already hit once before in this project (see
    ``operations-review/dnse-bid-ask-foreign-flow-qualification-20260810``,
    "20-item evidence-redaction truncation trap"). This module exists so bulk
    ingestion can never repeat that mistake structurally: it shares the exact
    same allowlist, auth, and GET-only contract as ``dnse_market_data.py``
    (imported, not duplicated), but returns the complete, untruncated response
    body under the key ``body`` -- a different key name from
    ``request_capability``'s ``body_redacted`` on purpose, so the two are
    never accidentally interchangeable.

WHAT IS AND ISN'T REDACTED HERE
    Request headers, the signature, and the API key/secret are still never
    part of the returned result (matching ``request_capability``), and a
    transport exception is still collapsed to ``safe_error_code`` only, never
    its message. But the *response body* itself is returned exactly as the
    provider sent it, with no key-based redaction pass either: every endpoint
    reachable through ``MARKET_DATA_ENDPOINTS`` is a read-only public
    market-data GET (never account/order/position data), a signed HTTP
    request's signature is never echoed back into a JSON response body, and
    the raw lake's own contract (``market_data_contracts.RawObservation``)
    requires unmodified provenance -- redacting the payload here would
    silently corrupt the one thing raw retention promises to preserve.

Zero automatic retries, exactly like ``request_capability``: a caller doing
bulk work owns its own retry/backoff policy (see ``market_raw_lake.py`` /
``tools/bulk_ingest_dnse_raw.py``), so a transient failure is reported once
per call, not retried invisibly underneath the orchestrator counting attempts.
"""
from __future__ import annotations

import math
import re
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urlsplit

from stocklookup_core.acquisition.dnse_access import BASE_URL, auth_headers, safe_error_code
from stocklookup_core.acquisition.dnse_market_data import MARKET_DATA_ENDPOINTS, DnseProbeError, resolve_endpoint

PROVIDER = "DNSE"
PROVIDER_INTERFACE_VERSION = "dnse_openapi_rest_unversioned_2026"

__all__ = [
    "DnseProbeError",
    "MARKET_DATA_ENDPOINTS",
    "PROVIDER",
    "PROVIDER_INTERFACE_VERSION",
    "ThreadLocalSessionPool",
    "fetch_capability_raw",
    "is_retryable",
    "resolve_endpoint",
]


def _default_request_get(*args: Any, **kwargs: Any) -> Any:
    import requests

    return requests.get(*args, **kwargs)


def _request_origin(url: Any) -> tuple[str, str] | None:
    if not isinstance(url, str) or not url:
        return None
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return None
    return (parts.scheme.lower(), parts.netloc.lower())


def _response_reusable_origin(response: Any, origin: tuple[str, str] | None) -> tuple[str, str] | None:
    if origin is None:
        return None
    headers = getattr(response, "headers", None)
    conn_header = ""
    if headers is not None:
        try:
            raw_conn = headers.get("Connection")
        except AttributeError:
            raw_conn = None
        if isinstance(raw_conn, str):
            conn_header = raw_conn.lower()
    if "close" in conn_header:
        return None
    raw_resp = getattr(response, "raw", None)
    if getattr(raw_resp, "version", None) == 10 and "keep-alive" not in conn_header:
        return None
    return origin


def _iter_exception_chain(exc: BaseException) -> list[BaseException]:
    nodes: list[BaseException] = []
    seen: set[int] = set()
    stack: list[BaseException] = [exc]
    while stack:
        cur = stack.pop()
        if id(cur) in seen:
            continue
        seen.add(id(cur))
        nodes.append(cur)
        reason = getattr(cur, "reason", None)
        if isinstance(reason, BaseException):
            stack.append(reason)
        for arg in getattr(cur, "args", ()):
            if isinstance(arg, BaseException):
                stack.append(arg)
        if cur.__cause__ is not None:
            stack.append(cur.__cause__)
        if cur.__context__ is not None:
            stack.append(cur.__context__)
    return nodes


def _is_stale_keepalive_error(exc: BaseException) -> bool:
    """Return True only for pre-response connection-drop errors typical of a
    server closing an idle keep-alive socket.

    Matches only:
    - ``requests.exceptions.ConnectionError`` wrapping ``RemoteDisconnected``,
      ``urllib3.exceptions.ProtocolError``, ``ConnectionResetError``, or
      ``BrokenPipeError``;
    - ``requests.exceptions.SSLError`` indicating an unexpected EOF.

    Explicitly excludes timeouts (including ``ConnectTimeout``, which subclasses
    ``ConnectionError``), proxy errors, HTTP status errors, ``ChunkedEncodingError``,
    any exception carrying a ``response``, ``IncompleteRead``, new-connection /
    DNS failures, and TLS certificate verification failures.
    """
    import http.client
    import ssl
    import requests.exceptions as req_exc

    def u3(node, *names):
        # urllib3 is reached only through requests (not a declared dependency):
        # match its exception classes by module and name over the MRO.
        return any(cls.__module__.startswith("urllib3") and cls.__name__ in names
                   for cls in type(node).__mro__)

    if isinstance(
        exc,
        (req_exc.Timeout, req_exc.ProxyError, req_exc.HTTPError, req_exc.ChunkedEncodingError),
    ):
        return False
    if getattr(exc, "response", None) is not None:
        return False

    chain = _iter_exception_chain(exc)
    for node in chain:
        if isinstance(
            node,
            (TimeoutError, http.client.IncompleteRead, ssl.SSLCertVerificationError),
        ) or u3(node, "TimeoutError", "NewConnectionError", "NameResolutionError", "IncompleteRead"):
            return False

    if isinstance(exc, req_exc.SSLError):
        for node in chain:
            if isinstance(node, ssl.SSLEOFError):
                return True
            if isinstance(node, ssl.SSLError):
                if getattr(node, "errno", None) == ssl.SSL_ERROR_EOF:
                    return True
                reason = getattr(node, "reason", None)
                if isinstance(reason, str) and "EOF" in reason.upper():
                    return True
                text = str(node).upper()
                if "UNEXPECTED_EOF_WHILE_READING" in text or "EOF OCCURRED IN VIOLATION OF PROTOCOL" in text:
                    return True
        return bool(re.search(r"\bEOF\b|UNEXPECTED_EOF", str(exc), re.IGNORECASE))

    if isinstance(exc, req_exc.ConnectionError):
        return any(
            isinstance(node, (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError))
            or u3(node, "ProtocolError")
            for node in chain
        )

    return False


class ThreadLocalSessionPool:
    """Thread-local ``requests.Session`` pool for bounded DNSE connection reuse.

    Each worker thread lazily initializes and reuses a single ``requests.Session``
    mounted with ``HTTPAdapter(pool_connections=1, pool_maxsize=1, max_retries=0)``
    by default (one thread-local session serves one request at a time).

    Zero urllib3 automatic retries are configured. Because per-call
    ``requests.get`` never reuses sockets, ``get()`` retries an idempotent GET
    **at most once** on a fresh session only when a prior keep-alive response
    for the same origin left a reusable connection candidate and the call
    failed before any response with a stale-keep-alive error
    (``ConnectionError`` wrapping ``RemoteDisconnected``/``ProtocolError``/
    ``ConnectionResetError``/``BrokenPipeError``, or ``SSLError`` with EOF).
    Trade-off: reuse is tracked per thread-local session by origin and response
    ``Connection`` header rather than inspecting urllib3 private pool internals,
    so if urllib3's own pre-send drop check already opened a fresh socket and
    that socket immediately failed with one of those exact exceptions before any
    response, ``get()`` may still perform that single fresh retry.

    Call ``close()`` (or use as a context manager) only after all worker threads
    using the pool have joined, as ``batch()`` and ``all_batches()`` do.
    """

    def __init__(
        self,
        *,
        pool_connections: int = 1,
        pool_maxsize: int = 1,
        session_factory: Callable[[], Any] | None = None,
        max_requests_per_second: float | None = None,
    ) -> None:
        if pool_connections <= 0 or pool_maxsize <= 0:
            raise ValueError("POSITIVE_POOL_SIZE_REQUIRED")
        if max_requests_per_second is not None and not max_requests_per_second > 0:
            raise ValueError("POSITIVE_REQUEST_RATE_REQUIRED")
        # Pool-wide pacing: DNSE publishes no rate limit, and reuse removes the
        # handshake cost that used to space requests out (about 6 req/s per call).
        self._min_interval = 0.0 if max_requests_per_second is None else 1.0 / float(max_requests_per_second)
        self._pace_lock = threading.Lock()
        self._next_slot = 0.0
        self._pool_connections = int(pool_connections)
        self._pool_maxsize = int(pool_maxsize)
        self._session_factory = session_factory
        self._local = threading.local()
        self._lock = threading.Lock()
        self._sessions: list[Any] = []
        self._closed = False

    def _build_session(self) -> Any:
        if self._session_factory is not None:
            return self._session_factory()
        import requests
        from requests.adapters import HTTPAdapter

        import http.cookiejar

        session = requests.Session()
        # Per-call requests.get never carried cookies between requests; block the jar so reuse changes only the
        # connection, never what is sent.
        session.cookies.set_policy(http.cookiejar.DefaultCookiePolicy(allowed_domains=[]))
        session.mount(
            "https://",
            HTTPAdapter(
                pool_connections=self._pool_connections,
                pool_maxsize=self._pool_maxsize,
                max_retries=0,
            ),
        )
        session.mount(
            "http://",
            HTTPAdapter(
                pool_connections=self._pool_connections,
                pool_maxsize=self._pool_maxsize,
                max_retries=0,
            ),
        )
        return session

    def _session_with_origin(self) -> tuple[Any, tuple[str, str] | None]:
        with self._lock:
            if self._closed:
                raise RuntimeError("SESSION_POOL_CLOSED")
            sess = getattr(self._local, "session", None)
            if sess is not None:
                return sess, getattr(self._local, "reusable_origin", None)
        sess = self._build_session()
        with self._lock:
            if self._closed:
                try:
                    sess.close()
                except Exception:
                    pass
                raise RuntimeError("SESSION_POOL_CLOSED")
            self._sessions.append(sess)
            self._local.session = sess
            self._local.reusable_origin = None
            return sess, None

    def session(self) -> Any:
        sess, _ = self._session_with_origin()
        return sess

    def _set_reusable_origin(self, origin: tuple[str, str] | None) -> None:
        with self._lock:
            if not self._closed:
                self._local.reusable_origin = origin

    def _replace_thread_session(self, old_sess: Any) -> Any:
        fresh = self._build_session()
        with self._lock:
            if self._closed:
                try:
                    fresh.close()
                except Exception:
                    pass
                raise RuntimeError("SESSION_POOL_CLOSED")
            try:
                self._sessions.remove(old_sess)
            except ValueError:
                pass
            self._sessions.append(fresh)
            self._local.session = fresh
            self._local.reusable_origin = None
        try:
            old_sess.close()
        except Exception:
            pass
        return fresh

    def _pace(self) -> None:
        if self._min_interval <= 0:
            return
        with self._pace_lock:
            now = time.monotonic()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self._min_interval
        if slot > now:
            time.sleep(slot - now)

    def get(self, *args: Any, **kwargs: Any) -> Any:
        url = args[0] if args else kwargs.get("url", "")
        origin = _request_origin(url)
        sess, prev_origin = self._session_with_origin()
        may_be_reused = origin is not None and prev_origin == origin
        self._pace()
        try:
            response = sess.get(*args, **kwargs)
        except Exception as exc:
            self._set_reusable_origin(None)
            if not (may_be_reused and _is_stale_keepalive_error(exc)):
                raise
            fresh = self._replace_thread_session(sess)
            self._pace()
            response = fresh.get(*args, **kwargs)
            self._set_reusable_origin(_response_reusable_origin(response, origin))
            return response
        self._set_reusable_origin(_response_reusable_origin(response, origin))
        return response

    __call__ = get

    def close(self) -> None:
        """Close every created session and mark the pool closed.

        Must only be called after all worker threads using the pool have
        joined (as ``batch()`` and ``all_batches()`` guarantee by shutting down
        their ``ThreadPoolExecutor`` with ``wait=True`` before calling
        ``close()``).
        """
        with self._lock:
            if self._closed and not self._sessions:
                return
            self._closed = True
            sessions = list(self._sessions)
            self._sessions.clear()
            self._local = threading.local()
        for sess in sessions:
            try:
                sess.close()
            except Exception:
                pass

    def __enter__(self) -> ThreadLocalSessionPool:
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()


def _retry_after_seconds(response: Any, *, allow_http_date: bool = False) -> float | None:
    """Return a usable Retry-After delay without retaining headers.

    The bulk caller applies its own configured sleep cap.  This boundary only
    exposes a finite, non-negative delta-seconds value, never an arbitrary
    response-header collection or a provider quota claim.
    """
    headers = getattr(response, "headers", None)
    raw = None
    try:
        raw = headers.get("Retry-After") if headers is not None else None
        value = float(str(raw).strip())
    except (AttributeError, TypeError, ValueError):
        if not allow_http_date or raw is None:
            return None
        from datetime import datetime, timezone
        from email.utils import parsedate_to_datetime

        try:
            when = parsedate_to_datetime(str(raw))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            value = max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None
    if not math.isfinite(value) or value < 0:
        return None
    return value


def fetch_capability_raw(
    capability: str,
    *,
    api_key: str,
    api_secret: str,
    symbol: str | None = None,
    query: Mapping[str, Any] | None = None,
    request_get: Callable[..., Any] | None = None,
    timeout: tuple[float, float] = (5.0, 15.0),
    retain_raw_bytes: bool = False,
) -> dict[str, Any]:
    """Issue exactly one signed, read-only GET call and return its full body.

    Returns a sanitized *metadata* envelope in every case (success, HTTP
    error, or transport failure) -- never raises. ``result["body"]`` is
    present only when ``ok`` is true and is the provider's response exactly
    as received (after JSON decoding), with no truncation or redaction.

    ``retain_raw_bytes`` (RECOVERY_REPLAY raw-retention contract): additionally
    return ``raw_bytes`` -- the exact HTTP response body bytes as received, for
    every HTTP response (any status) -- plus ``content_type``. The recovery
    caller persists and verifies those bytes before decoding them. This branch
    deliberately does not call ``response.json()`` or otherwise parse the body.
    Request headers, the signature and credentials are never returned. The
    default (``False``) behaviour is byte-for-byte unchanged for every other
    caller.
    """
    path = resolve_endpoint(capability, symbol)
    headers = auth_headers(api_key, api_secret, "GET", path)
    url = f"{BASE_URL}{path}"
    getter = request_get or _default_request_get
    started = time.monotonic()
    result: dict[str, Any] = {
        "capability": capability,
        "family": MARKET_DATA_ENDPOINTS[capability]["family"],
        "endpoint": path,
        "provider": PROVIDER,
        "provider_interface_version": PROVIDER_INTERFACE_VERSION,
        "query_sent": dict(query or {}),
    }
    try:
        response = getter(url, params=dict(query or {}), headers=headers, timeout=timeout)
        result["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
        status_code = int(response.status_code)
        result["http_status"] = status_code
        if retain_raw_bytes:
            raw = getattr(response, "content", None)
            result["raw_bytes"] = bytes(raw) if raw is not None else b""
            headers = getattr(response, "headers", None)
            try:
                result["content_type"] = headers.get("Content-Type") if headers is not None else None
            except AttributeError:
                result["content_type"] = None
        if status_code in (401, 403):
            result.update(ok=False, error_code="authentication_failed")
            return result
        if status_code == 429:
            result.update(ok=False, error_code="rate_limited")
            retry_after = _retry_after_seconds(response, allow_http_date=retain_raw_bytes)
            if retry_after is not None:
                result["retry_after_seconds"] = retry_after
            return result
        if status_code != 200:
            result.update(ok=False, error_code=f"http_status_{status_code}")
            if not retain_raw_bytes:
                try:
                    result["body"] = response.json()
                except Exception:
                    result["body_text_preview"] = str(getattr(response, "text", "") or "")[:2000]
            return result
        if retain_raw_bytes:
            result["ok"] = True
            return result
        result["ok"] = True
        result["body"] = response.json()
        return result
    except Exception as exc:  # noqa: BLE001 - record, never raise, transport failures
        result["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
        result.update(ok=False, error_code=f"request_failed_{safe_error_code(exc)}")
        return result


def is_retryable(result: Mapping[str, Any]) -> bool:
    """True for a transient failure a caller may reasonably retry.

    Deliberately excludes ``authentication_failed`` (retrying with the same
    credentials cannot succeed -- the whole run should stop, not retry) and
    any ``http_status_4xx`` other than 429 (a malformed request/unknown
    symbol will not change on retry). Only rate limiting and transport-level
    failures (timeouts, connection errors) are retryable.
    """
    if result.get("ok"):
        return False
    error_code = str(result.get("error_code", ""))
    return error_code == "rate_limited" or error_code.startswith("request_failed_")
