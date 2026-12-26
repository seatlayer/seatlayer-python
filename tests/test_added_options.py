"""Options added to existing calls in 0.11.0: each is sent as its contract describes."""

from __future__ import annotations

import json
from typing import Any

import pytest
from test_guests_prices_operations import Case, client

CASES: dict[str, Case] = {
    "create_event": (
        lambda sdk: sdk.events.create(
            "c_1",
            sales_close_at="2027-03-01T18:00:00+01:00",
            auto_end_at=1798848000000,
            who_can_book="guests",
            booking_mode="free",
            buyer_checkout="seatlayer",
            idempotency_key="event-1",
        ),
        "POST",
        "/v1/events",
        {
            "chartId": "c_1",
            "salesCloseAt": "2027-03-01T18:00:00+01:00",
            "autoEndAt": 1798848000000,
            "whoCanBook": "guests",
            "bookingMode": "free",
            "buyerCheckout": "seatlayer",
        },
        "event-1",
    ),
    "replace_event_booking_fee": (
        lambda sdk: sdk.events.replace_event_booking_fee(
            "ev_1",
            100,
            {
                "percentBp": 500,
                "lowestMinor": 150,
                "types": [
                    {"categoryKey": "stalls", "tierId": "child", "fixedMinor": 0, "percentBp": 0}
                ],
            },
        ),
        "PUT",
        "/v1/events/ev_1/booking-fee",
        {
            "bookingFeeMinor": 100,
            "bookingFeeRule": {
                "percentBp": 500,
                "lowestMinor": 150,
                "types": [
                    {"categoryKey": "stalls", "tierId": "child", "fixedMinor": 0, "percentBp": 0}
                ],
            },
        },
        None,
    ),
    "create_event_discount_code": (
        lambda sdk: sdk.events.create_event_discount_code(
            "ev_1",
            "EARLY",
            "percent",
            percent=10,
            ticket_types=[{"categoryKey": "stalls", "tierId": "adult"}],
            min_tickets=4,
            once_per_customer=True,
        ),
        "POST",
        "/v1/events/ev_1/discount-codes",
        {
            "code": "EARLY",
            "kind": "percent",
            "percent": 10,
            "ticketTypes": [{"categoryKey": "stalls", "tierId": "adult"}],
            "minTickets": 4,
            "oncePerCustomer": True,
        },
        None,
    ),
    "update_event_discount_code": (
        lambda sdk: sdk.events.update_event_discount_code(
            "ev_1", "code_1", ticket_types=None, min_tickets=None, once_per_customer=False
        ),
        "PATCH",
        "/v1/events/ev_1/discount-codes/code_1",
        {"ticketTypes": None, "minTickets": None, "oncePerCustomer": False},
        None,
    ),
    "hold_best_available": (
        lambda sdk: sdk.inventory.hold_best_available(
            "ev_1",
            2,
            near_labels=["A-1"],
            prefer_aisle=True,
            accessibility=["wheelchair"],
            idempotency_key="hold-1",
        ),
        "POST",
        "/v1/events/ev_1/best-available",
        {
            "qty": 2,
            "nearLabels": ["A-1"],
            "preferAisle": True,
            "accessibility": ["wheelchair"],
        },
        "hold-1",
    ),
    "book_best_available": (
        lambda sdk: sdk.inventory.book_best_available(
            "ev_1",
            2,
            "order-1",
            near_labels=["A-1"],
            prefer_aisle=True,
            accessibility=["wheelchair"],
            idempotency_key="book-1",
        ),
        "POST",
        "/v1/events/ev_1/best-available-book",
        {
            "qty": 2,
            "bookingRef": "order-1",
            "nearLabels": ["A-1"],
            "preferAisle": True,
            "accessibility": ["wheelchair"],
        },
        "book-1",
    ),
    "book": (
        lambda sdk: sdk.inventory.book(
            "ev_1",
            labels=["A-1", "A-2"],
            booking_ref="order-1",
            block_ref="offer-1",
            idempotency_key="book-2",
        ),
        "POST",
        "/v1/events/ev_1/book",
        {"labels": ["A-1", "A-2"], "bookingRef": "order-1", "blockRef": "offer-1"},
        "book-2",
    ),
    "block": (
        lambda sdk: sdk.inventory.block("ev_1", ["A-1"], reason="House seats"),
        "POST",
        "/v1/events/ev_1/block",
        {"labels": ["A-1"], "reason": "House seats"},
        None,
    ),
    "list_bookings": (
        lambda sdk: sdk.inventory.list_bookings(
            "ev_1", channel="public", from_=1798848000000, to=1798848000001
        ),
        "GET",
        "/v1/events/ev_1/bookings?channel=public&from=1798848000000&to=1798848000001",
        None,
        None,
    ),
    "update_channel": (
        lambda sdk: sdk.channels.update_channel(
            "ev_1",
            "ch_1",
            price_overrides=[{"categoryKey": "stalls", "tierId": None, "price": 25}],
            expected_pricing_version=3,
            sales_end_at=None,
        ),
        "PATCH",
        "/v1/events/ev_1/channels/ch_1",
        {
            "priceOverrides": [{"categoryKey": "stalls", "tierId": None, "price": 25}],
            "expectedPricingVersion": 3,
            "salesEndAt": None,
        },
        None,
    ),
    "create_designer_session": (
        lambda sdk: sdk.sessions.create_designer_session(
            "ws_1", "c_1", "https://app.example", locale="de"
        ),
        "POST",
        "/v1/designer/sessions",
        {
            "workspaceId": "ws_1",
            "chartId": "c_1",
            "allowedOrigin": "https://app.example",
            "locale": "de",
        },
        None,
    ),
    "send_test": (
        lambda sdk: sdk.webhooks.send_test("wh/1"),
        "POST",
        "/v1/webhooks/wh%2F1/verify",
        None,
        None,
    ),
    "create_performance_group": (
        lambda sdk: sdk.performance_groups.create(
            "Run",
            ["ev_1", "ev_2"],
            inclusion_mode="flexible_dates",
            selection_mode="per_performance",
            audience="public",
            checkout_mode="seatlayer",
            idempotency_key="run-1",
        ),
        "POST",
        "/v1/performance-groups",
        {
            "name": "Run",
            "eventKeys": ["ev_1", "ev_2"],
            "inclusionMode": "flexible_dates",
            "selectionMode": "per_performance",
            "audience": "public",
            "checkoutMode": "seatlayer",
        },
        "run-1",
    ),
    "validate_season": (
        lambda sdk: sdk.seasons.validate_season(["ev_1", "ev_2"], workspace_id="ws_1"),
        "POST",
        "/v1/seasons/validate",
        {"eventKeys": ["ev_1", "ev_2"], "workspaceId": "ws_1"},
        None,
    ),
    "create_season": (
        lambda sdk: sdk.seasons.create_season(
            "2027", ["ev_1", "ev_2"], workspace_id="ws_1", idempotency_key="season-1"
        ),
        "POST",
        "/v1/seasons",
        {"name": "2027", "eventKeys": ["ev_1", "ev_2"], "workspaceId": "ws_1"},
        "season-1",
    ),
    "update_season": (
        lambda sdk: sdk.seasons.update_season(
            "se_1", 2, single_tickets_at="2027-03-01T18:00:00+01:00", idempotency_key="season-2"
        ),
        "PATCH",
        "/v1/seasons/se_1",
        {"expectedRevision": 2, "singleTicketsAt": "2027-03-01T18:00:00+01:00"},
        "season-2",
    ),
    "create_season_buyer_access_session": (
        lambda sdk: sdk.seasons.create_season_buyer_access_session(
            "se_1",
            "https://app.example",
            True,
            plan_activation_id="pa_1",
            purpose="rehearsal",
            buyer_email="sarah@example.com",
            buyer_name=None,
            channel_ids=["chn_1"],
        ),
        "POST",
        "/v1/seasons/se_1/buyer-access-sessions",
        {
            "allowedOrigin": "https://app.example",
            "includePublic": True,
            "planActivationId": "pa_1",
            "purpose": "rehearsal",
            "buyerEmail": "sarah@example.com",
            "buyerName": None,
            "channelIds": ["chn_1"],
        },
        None,
    ),
    "create_season_amendment": (
        lambda sdk: sdk.seasons.create_season_amendment(
            "se_1",
            "ev_1",
            "reschedule",
            starts_at=1798848000000,
            plan_activation_id="pa_1",
            notify_customers=True,
            idempotency_key="amend-1",
        ),
        "POST",
        "/v1/seasons/se_1/amendments",
        {
            "eventKey": "ev_1",
            "kind": "reschedule",
            "startsAt": 1798848000000,
            "planActivationId": "pa_1",
            "notifyCustomers": True,
        },
        "amend-1",
    ),
    "create_season_holder_import_from_season": (
        lambda sdk: sdk.seasons.create_season_holder_import_from_season(
            "se_1", "se_0", "pa_1", package_map={"pa_0": "pa_1"}, idempotency_key="import-1"
        ),
        "POST",
        "/v1/seasons/se_1/imports/from-season",
        {
            "sourceSeasonId": "se_0",
            "successorPlanActivationId": "pa_1",
            "packageMap": {"pa_0": "pa_1"},
        },
        "import-1",
    ),
    "create_season_performances": (
        lambda sdk: sdk.seasons.create_season_performances(
            "se_1",
            "Match {n}",
            "Europe/London",
            "dates",
            dates=[1798848000000],
            attach_to_plan_keys=["plan_1"],
            notify_customers=True,
            idempotency_key="dates-1",
        ),
        "POST",
        "/v1/seasons/se_1/performances",
        {
            "titlePattern": "Match {n}",
            "timezone": "Europe/London",
            "repeat": "dates",
            "dates": [1798848000000],
            "attachToPlanKeys": ["plan_1"],
            "notifyCustomers": True,
        },
        "dates-1",
    ),
    "attach_season_plan_performance": (
        lambda sdk: sdk.seasons.attach_season_plan_performance(
            "se_1", "plan_1", "ev_1", notify_customers=True, idempotency_key="attach-1"
        ),
        "POST",
        "/v1/seasons/se_1/plans/plan_1/performances",
        {"eventKey": "ev_1", "notifyCustomers": True},
        "attach-1",
    ),
    "delete_season_plan_performance": (
        lambda sdk: sdk.seasons.delete_season_plan_performance(
            "se_1", "plan_1", "ev_1", notify_customers=True, idempotency_key="detach-1"
        ),
        "DELETE",
        "/v1/seasons/se_1/plans/plan_1/performances/ev_1?notifyCustomers=true",
        None,
        "detach-1",
    ),
    "list_season_occurrences": (
        lambda sdk: sdk.seasons.list_season_occurrences("se_1", "pa_1"),
        "GET",
        "/v1/seasons/se_1/occurrences?planActivationId=pa_1",
        None,
        None,
    ),
    "list_season_outbox": (
        lambda sdk: sdk.seasons.list_season_outbox("se_1", state="undelivered", cursor="c1"),
        "GET",
        "/v1/seasons/se_1/outbox?state=undelivered&cursor=c1",
        None,
        None,
    ),
    "list_orders": (
        lambda sdk: sdk.orders.list_orders(email="sarah@example.com", number="78541876"),
        "GET",
        "/v1/orders?email=sarah%40example.com&number=78541876",
        None,
        None,
    ),
    "update_event_series": (
        lambda sdk: sdk.event_series.update_event_series(
            "ev_1",
            sales_open_at="2027-03-01T18:00:00+01:00",
            website="on",
            idempotency_key="series-1",
        ),
        "PATCH",
        "/v1/event-series/ev_1",
        {"salesOpenAt": "2027-03-01T18:00:00+01:00", "website": "on"},
        "series-1",
    ),
    "ready": (
        lambda sdk: sdk.ready(deep=True),
        "GET",
        "/health/ready?deep=1",
        None,
        None,
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_sends_the_option_its_contract_describes(name: str) -> None:
    call, method, path, body, key = CASES[name]
    calls: list[Any] = []
    call(client([(200, b"{}")], calls))

    (request,) = calls
    assert request.get_method() == method
    assert request.full_url == f"https://api.seatlayer.io{path}"
    sent = json.loads(request.data) if request.data else None
    if name == "hold_best_available":
        assert sent.pop("idempotencyKey"), "a hold carries a key made for that call"
    assert sent == body
    if key is not None:
        assert request.get_header("Idempotency-key") == key


def test_a_new_option_left_out_is_not_sent() -> None:
    calls: list[Any] = []
    sdk = client([(200, b"{}")] * 5, calls)
    sdk.events.create("c_1")
    sdk.events.replace_event_booking_fee("ev_1", None)
    sdk.inventory.block("ev_1", ["A-1"])
    sdk.channels.update_channel("ev_1", "ch_1", name="Members")
    sdk.seasons.delete_season_plan_performance("se_1", "plan_1", "ev_1")
    assert [json.loads(request.data) for request in calls[:4]] == [
        {"chartId": "c_1"},
        {"bookingFeeMinor": None},
        {"labels": ["A-1"]},
        {"name": "Members"},
    ]
    assert "?" not in calls[4].full_url
