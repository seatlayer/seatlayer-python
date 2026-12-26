"""When a call goes out again while the API is slow or away, and when it must not."""

from __future__ import annotations

import io
import json
import socket
import urllib.error
from collections.abc import Callable
from typing import Any

import pytest

import seatlayer.http as transport
from seatlayer import SeatLayer, SeatLayerConnectionError, SeatLayerError, SeatLayerRateLimitError
from seatlayer._connections import ConnectionPool, Request, build_opener
from seatlayer._retry import NeverConnected, never_sent

Answer = Any
AWAY: Answer = (503, {"error": "unavailable"})
LOST: Answer = ConnectionResetError("connection reset")
REFUSED: Answer = ConnectionRefusedError("connection refused")
RUNNING: Answer = (409, {"error": "idempotency_in_progress"}, "1")
EVENTS: Answer = (200, {"events": []})


class Sent:
    def __init__(self, request: Any, timeout: float) -> None:
        self.key = request.get_header("Idempotency-key")
        self.body = json.loads(request.data) if request.data else None
        self.timeout = timeout


def sdk_with(*answers: Answer, **options: Any) -> tuple[SeatLayer, list[Sent]]:
    """A client whose tries get these answers: an exception, or status, body, Retry-After."""
    queue = list(answers)
    sent: list[Sent] = []

    def send(request: Any, timeout: float) -> Any:
        sent.append(Sent(request, timeout))
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, body, *retry_after = answer
        content = io.BytesIO(json.dumps(body).encode())
        if status >= 400:
            headers: Any = {"Retry-After": retry_after[0]} if retry_after else {}
            raise urllib.error.HTTPError(request.full_url, status, "error", headers, content)
        response: Any = content
        response.status = status
        return response

    return SeatLayer("sk_test_abc", transport=send, **options), sent


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Runs every wait at once and records how long each one would have been."""
    recorded: list[float] = []
    monkeypatch.setattr(transport.time, "sleep", recorded.append)
    return recorded


class TestTheApiIsAwayForAMoment:
    def test_five_tries_over_about_seven_seconds(self, waits: list[float]) -> None:
        sdk, sent = sdk_with(AWAY, REFUSED, LOST, AWAY, EVENTS)
        assert sdk.events.list() == {"events": []}
        assert len(sent) == 5
        for wait, least in zip(waits, (0.5, 1.0, 2.0, 4.0), strict=True):
            assert least <= wait <= least * 1.25

    def test_the_last_failure_comes_back(self) -> None:
        sdk, sent = sdk_with(AWAY, AWAY, AWAY, AWAY, (502, {}))
        with pytest.raises(SeatLayerError) as caught:
            sdk.events.list()
        assert caught.value.status == 502
        assert len(sent) == 5

    def test_no_try_starts_without_time_for_it(self, waits: list[float]) -> None:
        sdk, sent = sdk_with(AWAY, total_timeout=1.2)
        with pytest.raises(SeatLayerError):
            sdk.events.list()
        assert len(sent) == 1
        assert waits == []

    def test_a_rate_limit_may_pass_the_default_total_but_never_a_chosen_one(
        self, waits: list[float]
    ) -> None:
        sdk, sent = sdk_with((429, {}, "60"), EVENTS)
        sdk.events.list()
        assert waits[0] >= 60
        assert len(sent) == 2

        sdk, sent = sdk_with((429, {}, "60"), total_timeout=60)
        with pytest.raises(SeatLayerRateLimitError):
            sdk.events.list()
        assert len(sent) == 1

    def test_the_first_try_of_a_read_is_short(self) -> None:
        sdk, sent = sdk_with(TimeoutError("timed out"), EVENTS)
        sdk.events.list()
        assert [round(one.timeout) for one in sent] == [5, 30]

        sdk, sent = sdk_with(EVENTS, max_retries=1)
        sdk.events.list()
        assert [round(one.timeout) for one in sent] == [30]

    def test_changes_and_downloads_get_the_full_time(self) -> None:
        sdk, sent = sdk_with((200, {"ok": True}), (200, "a,b"))
        sdk.events.close("ev_1")
        sdk.orders.export_event_orders_csv("ev_1")
        assert [round(one.timeout) for one in sent] == [30, 30]


class TestAChangeThatCouldHappenTwice:
    @pytest.mark.parametrize("answer", [LOST, AWAY, (500, {}), (408, {})])
    def test_is_sent_once(self, answer: Answer) -> None:
        sdk, sent = sdk_with(answer)
        with pytest.raises((SeatLayerError, SeatLayerConnectionError)):
            sdk.inventory.block("ev_1", ["A-1"])
        assert len(sent) == 1

    def test_is_sent_again_when_the_api_did_nothing(self) -> None:
        sdk, sent = sdk_with(REFUSED, (429, {}, "1"), (200, {"ok": True}))
        sdk.inventory.block("ev_1", ["A-1"])
        assert len(sent) == 3

    def test_only_a_connection_that_never_opened_counts_as_not_sent(self) -> None:
        assert never_sent(NeverConnected("timed out"))
        assert never_sent(urllib.error.URLError(socket.gaierror(-2, "Name not known")))
        assert not never_sent(TimeoutError("timed out"))
        assert not never_sent(LOST)

    def test_a_real_socket_that_refuses_or_drops(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("no_proxy", "127.0.0.1")
        with socket.create_server(("127.0.0.1", 0)) as server:
            url = f"http://127.0.0.1:{server.getsockname()[1]}/"
            with pytest.raises(OSError) as dropped:
                # Connects, sends, and never gets an answer.
                build_opener(ConnectionPool()).open(Request(url), timeout=0.2)
        assert not never_sent(dropped.value)
        with pytest.raises(OSError) as refused:
            build_opener(ConnectionPool()).open(Request(url), timeout=0.2)
        assert never_sent(refused.value)


class TestARefund:
    def test_is_sent_again_with_one_key(self) -> None:
        sdk, sent = sdk_with(LOST, AWAY, (200, {"ok": True}))
        sdk.orders.refund_event_order("ev_1", "ord_1")
        assert len(sent) == 3
        assert sent[0].key
        assert {one.key for one in sent} == {sent[0].key}

    def test_waits_for_the_first_try_when_that_one_is_still_running(
        self, waits: list[float]
    ) -> None:
        sdk, sent = sdk_with(LOST, *[RUNNING] * 5, (200, {"ok": True}))
        assert sdk.orders.refund_event_order("ev_1", "ord_1") == {"ok": True}
        assert len(sent) == 7
        assert all(wait >= 1 for wait in waits[1:])

    def test_gives_the_server_error_back_not_the_key_it_left_open(self) -> None:
        sdk, sent = sdk_with((500, {"error": "internal"}), RUNNING)
        with pytest.raises(SeatLayerError) as caught:
            sdk.orders.refund_event_order("ev_1", "ord_1")
        assert (caught.value.status, caught.value.code) == (500, "internal")
        assert len(sent) == 2

    def test_is_not_sent_again_when_the_api_says_so(self) -> None:
        sdk, sent = sdk_with((502, {"error": "refund_unknown", "retryable": False}))
        with pytest.raises(SeatLayerError, match="refund_unknown"):
            sdk.orders.refund_event_order("ev_1", "ord_1")
        assert len(sent) == 1

    @pytest.mark.parametrize("answer", [AWAY, LOST])
    def test_names_its_key_on_the_error(self, answer: Answer) -> None:
        sdk, sent = sdk_with(answer, max_retries=1)
        with pytest.raises((SeatLayerError, SeatLayerConnectionError)) as caught:
            sdk.orders.refund_event_order("ev_1", "ord_1")
        assert caught.value.idempotency_key == sent[0].key  # type: ignore[attr-defined]


class TestAHold:
    HELD: Answer = (201, {"ok": True, "holdId": "h_1", "expiresAt": 1, "items": []})

    def test_is_sent_again_with_a_key_of_its_own(self) -> None:
        sdk, sent = sdk_with(LOST, self.HELD, self.HELD, AWAY, self.HELD)
        assert sdk.inventory.hold("ev_1", labels=["A-1"])["holdId"] == "h_1"
        sdk.inventory.hold("ev_1", labels=["A-1"], idempotency_key="order-1")
        sdk.inventory.hold_best_available("ev_1", 2)
        keys = [one.body["idempotencyKey"] for one in sent]
        assert keys[0] == keys[1]
        assert keys[3] == keys[4]
        assert len(set(keys)) == 3
        assert [one.key for one in sent] == [None, None, "order-1", None, None]

    def test_that_replaces_another_hold_is_sent_once(self) -> None:
        sdk, sent = sdk_with(LOST)
        with pytest.raises(SeatLayerConnectionError):
            sdk.inventory.hold("ev_1", labels=["A-1"], replace_hold_id="h_0")
        assert [one.body for one in sent] == [{"labels": ["A-1"], "replaceHoldId": "h_0"}]

    def test_is_released_again_when_the_answer_got_lost(self) -> None:
        sdk, sent = sdk_with(LOST, (200, {"ok": True, "released": []}))
        assert sdk.inventory.release("ev_1", ["A-1"], "h_1")["ok"] is True
        assert sent[0].body == sent[1].body


def test_a_booking_that_a_lost_try_made_still_names_its_objects() -> None:
    repeated: Answer = (200, {"ok": True, "booked": [], "alreadyBooked": ["A-1"]})
    sdk, sent = sdk_with(LOST, repeated, repeated)
    booking = sdk.inventory.book("ev_1", labels=["A-1"], booking_ref="order-1")
    assert booking["booked"] == ["A-1"]
    assert len(sent) == 2
    # Without a lost try the answer is passed on as it is.
    assert sdk.inventory.book("ev_1", labels=["A-1"], booking_ref="order-1")["booked"] == []


@pytest.mark.parametrize(
    "call",
    [
        lambda sdk: sdk.seasons.book_season_hold("sea_1", "sop_1", "book-1", "order-1"),
        lambda sdk: sdk.seasons.cancel_season_booking(
            "sea_1", "book-1", "cancel-1", "order-1", "pa_1", "release"
        ),
        lambda sdk: sdk.seasons.commit_season_renewal_offer(
            "sea_1", "sro_1", "commit-1", "order-1", "order-1", "pa_1"
        ),
        lambda sdk: sdk.performance_groups.book_hold("pg_1", "pgh_1", "book-1", "order-1"),
    ],
    ids=["season booking", "season cancel", "renewal", "run booking"],
)
def test_a_season_or_run_booking_goes_out_again_under_its_action_id(
    call: Callable[[SeatLayer], Any],
) -> None:
    sdk, sent = sdk_with(LOST, (503, {"error": "temporarily_unavailable"}), (200, {}))
    call(sdk)
    assert len(sent) == 3
    assert sent[0].body == sent[1].body == sent[2].body


def test_an_answer_that_arrives_drop_by_drop_ends_at_the_time_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import threading

    monkeypatch.setenv("no_proxy", "127.0.0.1")
    done = threading.Event()
    with socket.create_server(("127.0.0.1", 0)) as server:

        def drip() -> None:
            connection, _ = server.accept()
            with connection:
                connection.recv(65536)
                connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n")
                while not done.wait(0.05):
                    try:
                        connection.sendall(b" ")
                    except OSError:
                        return

        thread = threading.Thread(target=drip)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.getsockname()[1]}/"
            with pytest.raises(TimeoutError):
                build_opener(ConnectionPool()).open(Request(url), timeout=0.3)
        finally:
            done.set()
            thread.join()
