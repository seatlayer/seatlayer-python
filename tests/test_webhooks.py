"""Webhook verification — the piece integrations most often get wrong."""

from __future__ import annotations

import hashlib
import hmac
import json
import time

import pytest

from seatlayer import WebhookVerificationError, verify_timed_webhook, verify_webhook

SECRET = "whsec_test"


def sign(payload: str, secret: str = SECRET) -> str:
    digest = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_accepts_a_correctly_signed_delivery() -> None:
    payload = json.dumps({"type": "booking.created", "occurrenceId": "occ_1"})
    event = verify_webhook(payload, sign(payload), SECRET)
    assert event["type"] == "booking.created"


def test_accepts_bytes_which_is_what_raw_body_parsers_give_you() -> None:
    payload = json.dumps({"ok": True})
    assert verify_webhook(payload.encode(), sign(payload), SECRET) == {"ok": True}


def test_rejects_a_reserialised_body() -> None:
    # The classic integration bug: re-dumping the parsed body reorders keys and
    # the bytes no longer match what was signed.
    original = '{"a":1,"b":2}'
    reserialised = json.dumps(json.loads('{"b":2,"a":1}'))
    with pytest.raises(WebhookVerificationError):
        verify_webhook(reserialised, sign(original), SECRET)


def test_rejects_wrong_secret() -> None:
    payload = '{"ok":true}'
    with pytest.raises(WebhookVerificationError, match="did not match"):
        verify_webhook(payload, sign(payload, "whsec_other"), SECRET)


def test_rejects_missing_header() -> None:
    with pytest.raises(WebhookVerificationError, match="Missing X-SeatLayer-Signature"):
        verify_webhook("{}", None, SECRET)


def test_rejects_unknown_scheme() -> None:
    with pytest.raises(WebhookVerificationError, match="Unsupported signature format"):
        verify_webhook("{}", "md5=abc", SECRET)


def test_rejects_truncated_signature() -> None:
    payload = '{"ok":true}'
    with pytest.raises(WebhookVerificationError):
        verify_webhook(payload, sign(payload)[:20], SECRET)


def test_requires_a_secret() -> None:
    with pytest.raises(WebhookVerificationError, match="signing secret is required"):
        verify_webhook("{}", sign("{}"), "")


def test_reports_verified_but_unparseable_body_distinctly() -> None:
    payload = "not json"
    with pytest.raises(WebhookVerificationError, match="not valid JSON"):
        verify_webhook(payload, sign(payload), SECRET)


def sign_timed(payload: str, sent_at: int, secret: str = SECRET) -> str:
    digest = hmac.new(secret.encode(), f"{sent_at}.{payload}".encode(), hashlib.sha256).hexdigest()
    return f"t={sent_at},v1={digest}"


def test_timed_accepts_a_delivery_sent_now() -> None:
    payload = json.dumps({"occurrenceId": "occ_1", "name": "Zoë"})
    now = int(time.time())
    assert verify_timed_webhook(payload, sign_timed(payload, now), SECRET)["name"] == "Zoë"
    assert verify_timed_webhook(payload.encode(), sign_timed(payload, now - 240), SECRET)
    # A signature version added to the header later must not stop today's check.
    assert verify_timed_webhook(payload, sign_timed(payload, now) + ",v2=abc", SECRET)


def test_timed_rejects_an_old_delivery_sent_again() -> None:
    payload = json.dumps({"occurrenceId": "occ_1"})
    now = int(time.time())
    for sent_at in (now - 400, now + 400):
        with pytest.raises(WebhookVerificationError, match="more than 300 seconds"):
            verify_timed_webhook(payload, sign_timed(payload, sent_at), SECRET)
    assert verify_timed_webhook(
        payload, sign_timed(payload, now - 400), SECRET, tolerance_seconds=600
    )


def test_timed_rejects_a_changed_time_body_or_secret() -> None:
    payload = json.dumps({"occurrenceId": "occ_1"})
    now = int(time.time())
    old = sign_timed(payload, now - 4000)
    fresh = f"t={now},{old.split(',')[1]}"
    for body, header, secret in (
        (payload, fresh, SECRET),
        (payload + " ", sign_timed(payload, now), SECRET),
        (payload, sign_timed(payload, now), "whsec_other"),
    ):
        with pytest.raises(WebhookVerificationError, match="did not match"):
            verify_timed_webhook(body, header, secret)


@pytest.mark.parametrize("header", [None, "", "sha256=abc", "t=1,v1=xyz", "v1=" + "a" * 64])
def test_timed_rejects_a_missing_or_malformed_header(header: str | None) -> None:
    with pytest.raises(WebhookVerificationError):
        verify_timed_webhook("{}", header, SECRET)


def test_a_signature_with_other_characters_is_refused_not_a_crash() -> None:
    with pytest.raises(WebhookVerificationError, match="did not match"):
        verify_webhook("{}", "sha256=é", SECRET)
