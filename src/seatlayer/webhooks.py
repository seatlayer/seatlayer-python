"""Webhook signature verification.

The most security-sensitive thing an integrator writes by hand, and the two classic
mistakes are both easy to make and silent:

1. verifying against a re-serialised body (``json.dumps(request.json)``), which
   changes bytes and fails — or worse, gets "fixed" by skipping verification;
2. comparing signatures with ``==``, which leaks the expected value through timing.

So the SDK does it, takes the RAW body, and compares in constant time.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from typing import Any

# Anything after `v1` is ignored, so a later signature version can be added to the header.
_TIMED_SIGNATURE = re.compile(r"t=([0-9]{1,12}),v1=([0-9a-f]{64})(?:,.*)?")


class WebhookVerificationError(Exception):
    """The delivery did not come from SeatLayer. Respond 401; do not process it."""


def verify_webhook(payload: str | bytes, signature: str | None, secret: str) -> Any:
    """Verify a delivery and return its parsed payload.

    ``payload`` must be the raw request body — bytes or str, never a parsed dict.
    Flask: ``request.get_data()``. Django: ``request.body``. FastAPI: ``await request.body()``.

    NOTE ON REPLAY: this signature covers the body only, so a captured delivery stays
    valid. :func:`verify_timed_webhook` refuses an old one. With either, record each
    event's ``occurrenceId`` and ignore repeats: SeatLayer sends an event again when
    your endpoint did not answer.
    """
    if not secret:
        raise WebhookVerificationError("A webhook signing secret is required.")
    if not signature:
        raise WebhookVerificationError("Missing X-SeatLayer-Signature header.")

    scheme, _, provided = signature.partition("=")
    if scheme != "sha256" or not provided:
        raise WebhookVerificationError(
            f"Unsupported signature format {signature!r}; expected 'sha256=<hex>'."
        )
    return _verified(_body_bytes(payload), b"", provided, secret)


def verify_timed_webhook(
    payload: str | bytes,
    timed_signature: str | None,
    secret: str,
    tolerance_seconds: int = 300,
) -> Any:
    """Verify a delivery by its timed signature, and refuse one sent too long ago.

    ``timed_signature`` is the ``X-SeatLayer-Timed-Signature`` header, which every
    delivery carries. Call this instead of :func:`verify_webhook`. A delivery more than
    ``tolerance_seconds`` from your server's clock is refused, so someone who captured
    one cannot send it again later. A retry by SeatLayer is signed anew, so it passes.
    """
    if not secret:
        raise WebhookVerificationError("A webhook signing secret is required.")
    if not timed_signature:
        raise WebhookVerificationError("Missing X-SeatLayer-Timed-Signature header.")

    match = _TIMED_SIGNATURE.fullmatch(timed_signature)
    if match is None:
        raise WebhookVerificationError(
            f"Unsupported signature format {timed_signature!r}; "
            "expected 't=<unix seconds>,v1=<hex>'."
        )
    sent_at, provided = match.groups()
    event = _verified(_body_bytes(payload), f"{sent_at}.".encode(), provided, secret)
    if abs(time.time() - int(sent_at)) > tolerance_seconds:
        raise WebhookVerificationError(
            f"The delivery was sent more than {tolerance_seconds} seconds from this server's clock."
        )
    return event


def _body_bytes(payload: str | bytes) -> bytes:
    return payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)


def _verified(body: bytes, prefix: bytes, provided: str, secret: str) -> Any:
    """The parsed body, once ``provided`` is the HMAC of ``prefix`` and the body."""
    expected = hmac.new(secret.encode("utf-8"), prefix + body, hashlib.sha256).hexdigest()

    # compare_digest is constant time and handles length mismatch without leaking
    # which of the two failures occurred.
    if not hmac.compare_digest(expected.encode(), provided.encode()):
        raise WebhookVerificationError("Webhook signature did not match.")

    try:
        return json.loads(body)
    except ValueError as cause:
        raise WebhookVerificationError(
            f"Signature verified but the body is not valid JSON: {cause}"
        ) from cause
