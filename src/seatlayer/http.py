"""The transport: auth, idempotency, retry, and error mapping.

Deliberately built on the standard library. A server SDK that drags in a dependency
tree becomes a supply-chain surface for every customer who installs it, and this
client needs nothing ``urllib`` cannot do.
"""

from __future__ import annotations

import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from typing import Any

from ._connections import ConnectionPool, Request, build_opener
from ._retry import (
    FIRST_READ_TIMEOUT,
    SHORTEST_TRY,
    Repeat,
    answer_wait,
    failure_wait,
    is_retryable_status,
    never_sent,
)
from .errors import SeatLayerConnectionError, SeatLayerError, error_from_response

DEFAULT_BASE_URL = "https://api.seatlayer.io"
DEFAULT_MAX_RETRIES = 5
DEFAULT_TIMEOUT = 30.0
DEFAULT_TOTAL_TIMEOUT = 60.0

#: The API's own charset for Idempotency-Key.
IDEMPOTENCY_KEY_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,128}")

USER_AGENT = "seatlayer-python"


def assert_valid_idempotency_key(key: str) -> None:
    if not IDEMPOTENCY_KEY_PATTERN.fullmatch(key):
        raise ValueError(
            f"Invalid Idempotency-Key {key!r}: allowed characters are "
            "A-Z a-z 0-9 . _ : - and the length must be 1-128."
        )


class HttpClient:
    def __init__(
        self,
        secret_key: str,
        base_url: str = DEFAULT_BASE_URL,
        max_retries: int = DEFAULT_MAX_RETRIES,
        timeout: float = DEFAULT_TIMEOUT,
        transport: Callable[..., Any] | None = None,
        total_timeout: float | None = None,
    ) -> None:
        if not secret_key:
            raise ValueError("A SeatLayer secret key is required.")
        # Caught here rather than as a 401 three round-trips later. The pk_ case
        # gets its own message: it is the one people paste by mistake.
        if secret_key.startswith("pk_"):
            raise ValueError(
                "That is a publishable key. The server SDK needs a secret key "
                "(sk_live_… or sk_test_…)."
            )
        if not secret_key.startswith("sk_"):
            raise ValueError("A SeatLayer secret key starts with sk_live_ or sk_test_.")

        # Imported here because the package imports this module before it has a version.
        from . import __version__

        self._user_agent = f"{USER_AGENT}/{__version__}"
        self._secret_key = secret_key
        self.base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._timeout = timeout
        self._total_timeout = (
            max(DEFAULT_TOTAL_TIMEOUT, timeout) if total_timeout is None else total_timeout
        )
        # A rate-limit wait adds to the default total limit, never to one the caller chose.
        self._waits_out_rate_limits = total_timeout is None
        self._connections = ConnectionPool()
        self._opener = build_opener(self._connections)
        self._transport = transport or self._open
        self.mode = (
            "test"
            if secret_key.startswith("sk_test_")
            else "live"
            if secret_key.startswith("sk_live_")
            else "unknown"
        )

    def _open(self, request: urllib.request.Request, timeout: float) -> Any:
        return self._opener.open(request, timeout=timeout)

    def close(self) -> None:
        """Close the connections kept open for the next request."""
        self._connections.close()

    def request(
        self,
        method: str,
        path: str,
        query: dict[str, Any] | None = None,
        body: Any = None,
        raw_body: bytes | bytearray | memoryview | None = None,
        content_type: str | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Send a raw request.

        A read is sent again when it fails. A change is sent once, because the SDK
        cannot know that an unknown operation is safe to repeat.
        """
        result, _ = self._request(
            method,
            path,
            query=query,
            body=body,
            raw_body=raw_body,
            content_type=content_type,
            idempotency_key=idempotency_key,
            repeat="read" if method.upper() in ("GET", "HEAD") else "once",
        )
        return result

    def post_with_header_replay(
        self,
        path: str,
        query: dict[str, Any] | None = None,
        body: Any = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Internal typed-operation path for mutations backed by exact replay."""
        return self.mutation_with_header_replay(
            "POST", path, query=query, body=body, idempotency_key=idempotency_key
        )

    def mutation_with_header_replay(
        self,
        method: str,
        path: str,
        query: dict[str, Any] | None = None,
        body: Any = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Internal typed-operation path for non-POST exact replay mutations."""
        result, _ = self._request(
            method,
            path,
            query=query,
            body=body,
            idempotency_key=idempotency_key,
            repeat="replay",
        )
        return result

    def post_safe_to_repeat(
        self, path: str, body: Any = None, idempotency_key: str | None = None
    ) -> tuple[Any, bool]:
        """Internal typed-operation path for a mutation whose body names what it does.

        The API does it once however often it arrives. The second value says that it was
        sent more than once: the answer may then be about the earlier try.
        """
        return self._request(
            "POST", path, body=body, idempotency_key=idempotency_key, repeat="safe"
        )

    def get_text(
        self,
        path: str,
        query: dict[str, Any] | None = None,
        accept: str = "text/csv",
    ) -> str:
        """Internal typed-operation path for reads whose success body is text, such as CSV.

        Errors still arrive as JSON and map to the usual error classes.
        """
        text, _ = self._request("GET", path, query=query, repeat="read", text_accept=accept)
        return str(text)

    def _request(
        self,
        method: str,
        path: str,
        *,
        repeat: Repeat,
        query: dict[str, Any] | None = None,
        body: Any = None,
        raw_body: bytes | bytearray | memoryview | None = None,
        content_type: str | None = None,
        idempotency_key: str | None = None,
        text_accept: str | None = None,
    ) -> tuple[Any, bool]:
        """The answer, and whether the request was sent more than once."""
        method = method.upper()
        url = self.base_url + path
        if query:
            filtered = {k: v for k, v in query.items() if v is not None}
            if filtered:
                url += "?" + urllib.parse.urlencode(filtered)

        headers = {
            "Authorization": f"Bearer {self._secret_key}",
            # A text read still accepts JSON: that is how its errors arrive.
            "Accept": f"{text_accept}, application/json" if text_accept else "application/json",
            "User-Agent": self._user_agent,
        }
        if body is not None and raw_body is not None:
            raise ValueError("body and raw_body are mutually exclusive")
        payload = None
        if raw_body is not None:
            payload = bytes(raw_body)
            headers["Content-Type"] = content_type or "application/octet-stream"
        elif body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        key = None
        if repeat == "replay" or (repeat != "read" and idempotency_key is not None):
            key = idempotency_key or str(uuid.uuid4())
            assert_valid_idempotency_key(key)
            # Generated once before the loop, so every try carries one key.
            headers["Idempotency-Key"] = key
        replay_key = key if repeat == "replay" else None

        total_tries = max(1, self._max_retries)
        deadline = time.monotonic() + self._total_timeout
        sent = 0
        # Tries that got no usable answer. An answer that the first try is still running
        # is not one.
        failures = 0
        still_running = 0
        crashed: SeatLayerError | None = None
        while True:
            sent += 1
            last_try = failures >= total_tries - 1
            timeout = min(self._timeout, max(0.001, deadline - time.monotonic()))
            # A long download is not cut short: it is being answered.
            if repeat == "read" and sent == 1 and not last_try and text_accept is None:
                timeout = min(timeout, FIRST_READ_TIMEOUT)
            request = Request(url, data=payload, headers=headers, method=method)
            request.reuse_connection = repeat != "once"
            rate_limited = False
            failure: SeatLayerError | SeatLayerConnectionError
            try:
                with self._transport(request, timeout) as response:
                    raw = response.read()
                    if text_accept is not None:
                        return raw.decode("utf-8"), sent > 1
                    if response.status == 204 or not raw:
                        return None, sent > 1
                    try:
                        return json.loads(raw), sent > 1
                    except ValueError as cause:
                        raise SeatLayerConnectionError(
                            f"{method} {path} answered {response.status} "
                            "with a body that is not JSON.",
                            idempotency_key=replay_key,
                        ) from cause
            except urllib.error.HTTPError as http_error:
                error_body = _error_body(http_error)
                retry_after = _parse_retry_after(http_error.headers, error_body)
                # typeshed types HTTPError.status as Optional; a None here would
                # silently take the non-retryable branch, so pin it to a real code.
                status = http_error.status if http_error.status is not None else 500
                failure = error = error_from_response(
                    status,
                    error_body,
                    http_error.headers.get("X-Request-ID"),
                    1.0 if retry_after is None else retry_after,
                    idempotency_key=replay_key,
                )
                origin = None
                if (
                    repeat == "replay"
                    and status == 409
                    and error.code == "idempotency_in_progress"
                ):
                    # An earlier try is still running, and its answer will be this call's
                    # answer. After a 500 nothing is running any more: the 500 is the news.
                    if crashed is not None:
                        raise crashed from None
                    still_running += 1
                    wait = answer_wait(status, min(still_running, 4), retry_after)
                else:
                    failures += 1
                    if status == 500:
                        crashed = error
                    rate_limited = status == 429
                    again = (
                        not last_try
                        and is_retryable_status(status)
                        # A refused call did nothing. After any other failure a call that
                        # could happen twice is not repeated.
                        and (repeat != "once" or rate_limited)
                        # The API knows when even the same key must not be sent again.
                        and not (repeat == "replay" and error_body.get("retryable") is False)
                    )
                    wait = answer_wait(status, failures, retry_after) if again else None
            except (http.client.HTTPException, OSError) as cause:
                # HTTPException is not an OSError: it is what an answer cut half-way
                # through raises.
                failure = SeatLayerConnectionError(
                    f"Request to {method} {path} failed: {cause}", idempotency_key=replay_key
                )
                origin = cause
                failures += 1
                again = not last_try and (repeat != "once" or never_sent(cause))
                wait = failure_wait(failures) if again else None

            if wait is None:
                raise failure from origin
            if rate_limited and self._waits_out_rate_limits:
                deadline += wait
            elif deadline - time.monotonic() - wait < SHORTEST_TRY:
                raise failure from origin
            time.sleep(wait)

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Any:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> Any:
        return self.request("PUT", path, **kwargs)

    def put_raw(
        self,
        path: str,
        raw_body: bytes | bytearray | memoryview,
        content_type: str = "application/octet-stream",
    ) -> Any:
        return self.request(
            "PUT", path, raw_body=raw_body, content_type=content_type
        )

    def patch(self, path: str, **kwargs: Any) -> Any:
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Any:
        return self.request("DELETE", path, **kwargs)


def _error_body(answer: urllib.error.HTTPError) -> dict[str, Any]:
    """The JSON of an error answer. A cut or non-JSON body still has its status."""
    try:
        raw = answer.read()
        body = json.loads(raw) if raw else {}
    except (http.client.HTTPException, OSError, ValueError):
        return {}
    return body if isinstance(body, dict) else {}


def _parse_retry_after(headers: Any, body: dict[str, Any]) -> float | None:
    """Seconds the server asked for, or ``None`` when it did not say."""
    header = headers.get("Retry-After") if headers else None
    if header:
        try:
            seconds = float(str(header))
            if seconds >= 0:
                return seconds
        except (TypeError, ValueError):
            pass
    # Fall back to the JSON field for routes that predate the headers.
    field = body.get("retryAfterSeconds")
    if isinstance(field, (int, float)) and field >= 0:
        return float(field)
    return None


def quote(value: str) -> str:
    """Percent-encode a path segment, including slashes."""
    return urllib.parse.quote(str(value), safe="")
