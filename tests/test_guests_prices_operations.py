"""The calls added in 0.11.0: each sends exactly the request its contract describes."""

from __future__ import annotations

import io
import json
import urllib.error
from collections.abc import Callable
from typing import Any

import pytest

from seatlayer import SeatLayer, SeatLayerError

Case = tuple[Callable[[SeatLayer], Any], str, str, Any, str | None]

CASES: dict[str, Case] = {
    "retrieve_me": (
        lambda sdk: sdk.retrieve_me(),
        "GET",
        "/v1/me",
        None,
        None,
    ),
    "create_panorama_manifest_job": (
        lambda sdk: sdk.charts.create_panorama_manifest_job(
            "c/1",
            text="scope,key\n",
            format="csv",
            expected_updated_at=1798848000000,
        ),
        "POST",
        "/v1/charts/c%2F1/panorama-manifests",
        {"text": "scope,key\n", "format": "csv", "expectedUpdatedAt": 1798848000000},
        None,
    ),
    "retrieve_panorama_manifest_job": (
        lambda sdk: sdk.charts.retrieve_panorama_manifest_job("c/1", "job/1"),
        "GET",
        "/v1/charts/c%2F1/panorama-manifests/job%2F1",
        None,
        None,
    ),
    "copy_event": (
        lambda sdk: sdk.events.copy(
            "ev a/1",
            name="New name",
            slug="gala-2",
            starts_at=None,
            copy_blocks=False,
            copy_channels=True,
            idempotency_key="copy-event-1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/duplicate",
        {
            "name": "New name",
            "slug": "gala-2",
            "startsAt": None,
            "copyBlocks": False,
            "copyChannels": True,
        },
        "copy-event-1",
    ),
    "end_event": (
        lambda sdk: sdk.events.end("ev a/1"),
        "POST",
        "/v1/events/ev%20a%2F1/end",
        None,
        None,
    ),
    "unarchive_event": (
        lambda sdk: sdk.events.unarchive("ev a/1"),
        "POST",
        "/v1/events/ev%20a%2F1/unarchive",
        None,
        None,
    ),
    "retrieve_event_pricing": (
        lambda sdk: sdk.events.retrieve_event_pricing("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/pricing",
        None,
        None,
    ),
    "update_event_pricing": (
        lambda sdk: sdk.events.update_event_pricing(
            "ev a/1",
            expected_revision=7,
            categories=[
                {"key": "std", "price": 30},
                {"key": "vip", "price": None},
                {
                    "key": "circle",
                    "tiers": [{"id": "adult", "price": 40}, {"id": "child", "price": 20.5}],
                },
            ],
        ),
        "PUT",
        "/v1/events/ev%20a%2F1/pricing",
        {
            "expectedRevision": 7,
            "categories": [
                {"key": "std", "price": 30},
                {"key": "vip", "price": None},
                {
                    "key": "circle",
                    "tiers": [{"id": "adult", "price": 40}, {"id": "child", "price": 20.5}],
                },
            ],
        },
        None,
    ),
    "list_seat_prices": (
        lambda sdk: sdk.events.list_seat_prices("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/seat-prices",
        None,
        None,
    ),
    "update_seat_prices": (
        lambda sdk: sdk.events.update_seat_prices(
            "ev a/1",
            expected_revision=7,
            set=[
                {"labels": ["A-1", "A-2"], "price": 0},
                {"labels": ["B-1"], "tiers": {"adult": 150}},
            ],
            clear=["C-1"],
        ),
        "PATCH",
        "/v1/events/ev%20a%2F1/seat-prices",
        {
            "expectedRevision": 7,
            "set": [
                {"labels": ["A-1", "A-2"], "price": 0},
                {"labels": ["B-1"], "tiers": {"adult": 150}},
            ],
            "clear": ["C-1"],
        },
        None,
    ),
    "delete_seat_prices": (
        lambda sdk: sdk.events.delete_seat_prices("ev a/1", expected_revision=7),
        "DELETE",
        "/v1/events/ev%20a%2F1/seat-prices",
        {"expectedRevision": 7},
        None,
    ),
    "list_event_group_discounts": (
        lambda sdk: sdk.events.list_event_group_discounts("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/group-discounts",
        None,
        None,
    ),
    "replace_event_group_discounts": (
        lambda sdk: sdk.events.replace_event_group_discounts(
            "ev a/1",
            group_discounts=[
                {"minTickets": 4, "kind": "percent", "percent": 10},
                {
                    "id": "gd_1",
                    "minTickets": 10,
                    "kind": "amount",
                    "amountMinor": 1000,
                    "ticketTypes": [
                        {"categoryKey": "stalls", "tierId": None},
                        {"categoryKey": "circle", "tierId": "adult"},
                    ],
                    "startsAt": 1798848000000,
                    "endsAt": None,
                },
            ],
        ),
        "PUT",
        "/v1/events/ev%20a%2F1/group-discounts",
        {
            "groupDiscounts": [
                {"minTickets": 4, "kind": "percent", "percent": 10},
                {
                    "id": "gd_1",
                    "minTickets": 10,
                    "kind": "amount",
                    "amountMinor": 1000,
                    "ticketTypes": [
                        {"categoryKey": "stalls", "tierId": None},
                        {"categoryKey": "circle", "tierId": "adult"},
                    ],
                    "startsAt": 1798848000000,
                    "endsAt": None,
                },
            ],
        },
        None,
    ),
    "retrieve_event_group_bookings": (
        lambda sdk: sdk.events.retrieve_event_group_bookings("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/group-bookings",
        None,
        None,
    ),
    "update_event_group_bookings": (
        lambda sdk: sdk.events.update_event_group_bookings(
            "ev a/1",
            enabled=True,
            min_seats=10,
            max_seats=30,
            first_payment_percent=None,
            pay_by_days=14,
            max_unpaid_seats=0,
        ),
        "PUT",
        "/v1/events/ev%20a%2F1/group-bookings",
        {
            "enabled": True,
            "minSeats": 10,
            "maxSeats": 30,
            "firstPaymentPercent": None,
            "payByDays": 14,
            "maxUnpaidSeats": 0,
        },
        None,
    ),
    "list_event_groups": (
        lambda sdk: sdk.events.list_event_groups("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/group-bookings/groups",
        None,
        None,
    ),
    "send_group_leader_link": (
        lambda sdk: sdk.events.send_group_leader_link("ev a/1", "grp/1"),
        "POST",
        "/v1/events/ev%20a%2F1/group-bookings/groups/grp%2F1/new-link",
        None,
        None,
    ),
    "list_event_check_ins": (
        lambda sdk: sdk.events.list_event_check_ins("ev a/1", cursor="c/1", limit=10),
        "GET",
        "/v1/events/ev%20a%2F1/check-ins?cursor=c%2F1&limit=10",
        None,
        None,
    ),
    "block_best_available": (
        lambda sdk: sdk.inventory.block_best_available(
            "ev a/1",
            qty=3,
            release_at=1798848000000,
            block_ref="offer-1",
            category_key="stalls",
            zone_id="zone-1",
            near_labels=["A-1"],
            prefer_aisle=True,
            accessibility=["step-free"],
            channel_ids=["ch_1"],
            ignore_channel_restrictions=True,
            reason="Reseat",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/best-available-block",
        {
            "qty": 3,
            "releaseAt": 1798848000000,
            "blockRef": "offer-1",
            "categoryKey": "stalls",
            "zoneId": "zone-1",
            "nearLabels": ["A-1"],
            "preferAisle": True,
            "accessibility": ["step-free"],
            "channelIds": ["ch_1"],
            "ignoreChannelRestrictions": True,
            "reason": "Reseat",
        },
        None,
    ),
    "put_up_for_resale": (
        lambda sdk: sdk.inventory.put_up_for_resale(
            "ev a/1",
            objects=["A-1", "A-2"],
            listing_id="listing-1",
        ),
        "PUT",
        "/v1/events/ev%20a%2F1/actions/put-up-for-resale",
        {"objects": ["A-1", "A-2"], "listingId": "listing-1"},
        None,
    ),
    "remove_from_resale": (
        lambda sdk: sdk.inventory.remove_from_resale("ev a/1", objects=["A-1", "A-2"]),
        "PUT",
        "/v1/events/ev%20a%2F1/actions/remove-from-resale",
        {"objects": ["A-1", "A-2"]},
        None,
    ),
    "list_resale_listings": (
        lambda sdk: sdk.inventory.list_resale_listings("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/resale-listings",
        None,
        None,
    ),
    "retrieve_resale_summary": (
        lambda sdk: sdk.inventory.retrieve_resale_summary("ev a/1", since=1798848000000),
        "GET",
        "/v1/events/ev%20a%2F1/resale-summary?since=1798848000000",
        None,
        None,
    ),
    "list_inventory_booking_changes": (
        lambda sdk: sdk.inventory.list_booking_changes("ev a/1", after=41, limit=10),
        "GET",
        "/v1/events/ev%20a%2F1/booking-changes?after=41&limit=10",
        None,
        None,
    ),
    "rotate_webhook_secret": (
        lambda sdk: sdk.webhooks.rotate_secret("wh/1"),
        "POST",
        "/v1/webhooks/wh%2F1/rotate-secret",
        None,
        None,
    ),
    "replay_webhook_delivery": (
        lambda sdk: sdk.webhooks.replay_delivery("wh/1", "del/1"),
        "POST",
        "/v1/webhooks/wh%2F1/deliveries/del%2F1/retry",
        None,
        None,
    ),
    "update_performance_group": (
        lambda sdk: sdk.performance_groups.update(
            "pg/1",
            expected_revision=7,
            name="New name",
            external_ref=None,
            selection_mode="same_seat",
            audience="public",
            sales_state="open",
            checkout_mode="integrator",
        ),
        "PATCH",
        "/v1/performance-groups/pg%2F1",
        {
            "expectedRevision": 7,
            "name": "New name",
            "externalRef": None,
            "selectionMode": "same_seat",
            "audience": "public",
            "salesState": "open",
            "checkoutMode": "integrator",
        },
        None,
    ),
    "create_customer_handoff": (
        lambda sdk: sdk.customers.create_customer_handoff(
            email="priya@example.com",
            name="New name",
            member_id="8821",
            return_path="/spring-gala",
            host="tickets.example.com",
        ),
        "POST",
        "/v1/customer-handoffs",
        {
            "email": "priya@example.com",
            "name": "New name",
            "memberId": "8821",
            "returnPath": "/spring-gala",
            "host": "tickets.example.com",
        },
        None,
    ),
    "revoke_customer_handoffs": (
        lambda sdk: sdk.customers.revoke_customer_handoffs(
            member_id="8821",
            email="priya@example.com",
        ),
        "POST",
        "/v1/customer-handoffs/revoke",
        {"memberId": "8821", "email": "priya@example.com"},
        None,
    ),
    "add_event_guests": (
        lambda sdk: sdk.guests.add_event_guests(
            "ev a/1",
            guests=[
                {
                    "name": "Sarah Mitchell",
                    "email": "sarah@example.com",
                    "phone": "+44 20 7946 0000",
                    "group": "Diamond",
                    "seatsAllowed": 2,
                    "language": "ko",
                    "reference": "CRM-1",
                    "party": "table 4",
                    "partyChooser": True,
                    "seats": ["H-14-25"],
                    "extra": {"Country": "Korea"},
                    "partner": "porg_1",
                    "dates": ["2027-02-01"],
                },
                {"name": "Alex Kim", "email": "alex@example.com", "phone": None, "dates": None},
            ],
            send="none",
            idempotency_key="add-event-guests-1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests",
        {
            "guests": [
                {
                    "name": "Sarah Mitchell",
                    "email": "sarah@example.com",
                    "phone": "+44 20 7946 0000",
                    "group": "Diamond",
                    "seatsAllowed": 2,
                    "language": "ko",
                    "reference": "CRM-1",
                    "party": "table 4",
                    "partyChooser": True,
                    "seats": ["H-14-25"],
                    "extra": {"Country": "Korea"},
                    "partner": "porg_1",
                    "dates": ["2027-02-01"],
                },
                {"name": "Alex Kim", "email": "alex@example.com", "phone": None, "dates": None},
            ],
            "send": "none",
        },
        "add-event-guests-1",
    ),
    "list_event_guests": (
        lambda sdk: sdk.guests.list_event_guests(
            "ev a/1",
            status="not_chosen",
            group="Diamond",
            source="api",
            party="pty_1",
            q="sar ah",
            changed=True,
            given_by_team=True,
            in_party=True,
            back_in_source="pending",
            partner="none",
            dates_chosen="some",
            date="2027-02-01",
            limit=10,
            cursor="c/1",
        ),
        "GET",
        (
            "/v1/events/ev%20a%2F1/guests?status=not_chosen&group=Diamond&source=api&"
            "party=pty_1&q=sar+ah&changed=1&givenByTeam=1&inParty=1&backInSource=pending&"
            "partner=none&datesChosen=some&date=2027-02-01&limit=10&cursor=c%2F1"
        ),
        None,
        None,
    ),
    "retrieve_event_guest": (
        lambda sdk: sdk.guests.retrieve_event_guest("ev a/1", "gst/1"),
        "GET",
        "/v1/events/ev%20a%2F1/guests/gst%2F1",
        None,
        None,
    ),
    "update_event_guest": (
        lambda sdk: sdk.guests.update_event_guest(
            "ev a/1",
            "gst/1",
            name="New name",
            email="priya@example.com",
            phone=None,
            group="Diamond",
            seats_allowed=2,
            language=None,
            extra={"Country": None, "Diet": "vegan"},
            partner=None,
            dates=["ev_1"],
        ),
        "PATCH",
        "/v1/events/ev%20a%2F1/guests/gst%2F1",
        {
            "name": "New name",
            "email": "priya@example.com",
            "phone": None,
            "group": "Diamond",
            "seatsAllowed": 2,
            "language": None,
            "extra": {"Country": None, "Diet": "vegan"},
            "partner": None,
            "dates": ["ev_1"],
        },
        None,
    ),
    "delete_event_guest": (
        lambda sdk: sdk.guests.delete_event_guest("ev a/1", "gst/1"),
        "DELETE",
        "/v1/events/ev%20a%2F1/guests/gst%2F1",
        None,
        None,
    ),
    "rotate_event_guest_link": (
        lambda sdk: sdk.guests.rotate_event_guest_link("ev a/1", "gst/1"),
        "POST",
        "/v1/events/ev%20a%2F1/guests/gst%2F1/link",
        None,
        None,
    ),
    "import_event_guests": (
        lambda sdk: sdk.guests.import_event_guests(
            "ev a/1",
            rows=[
                {
                    "name": "Sarah Mitchell",
                    "email": "sarah@example.com",
                    "phone": "+44 20 7946 0000",
                    "group": "Diamond",
                    "seatsAllowed": 2,
                    "language": "ko",
                    "reference": "CRM-1",
                    "party": "table 4",
                    "partyChooser": True,
                    "seats": ["H-14-25"],
                    "extra": {"Country": "Korea"},
                    "partner": "porg_1",
                    "dates": ["2027-02-01"],
                },
                {"name": "Alex Kim", "email": "alex@example.com", "phone": None, "dates": None},
            ],
            remove_missing=True,
            send="none",
            dry_run=True,
            file_name="guests.xlsx",
            idempotency_key="import-event-guests-1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests/import",
        {
            "rows": [
                {
                    "name": "Sarah Mitchell",
                    "email": "sarah@example.com",
                    "phone": "+44 20 7946 0000",
                    "group": "Diamond",
                    "seatsAllowed": 2,
                    "language": "ko",
                    "reference": "CRM-1",
                    "party": "table 4",
                    "partyChooser": True,
                    "seats": ["H-14-25"],
                    "extra": {"Country": "Korea"},
                    "partner": "porg_1",
                    "dates": ["2027-02-01"],
                },
                {"name": "Alex Kim", "email": "alex@example.com", "phone": None, "dates": None},
            ],
            "removeMissing": True,
            "send": "none",
            "dryRun": True,
            "fileName": "guests.xlsx",
        },
        "import-event-guests-1",
    ),
    "retrieve_event_guest_summary": (
        lambda sdk: sdk.guests.retrieve_event_guest_summary("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/guests/summary",
        None,
        None,
    ),
    "export_event_guests_csv": (
        lambda sdk: sdk.guests.export_event_guests_csv("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/guests.csv",
        None,
        None,
    ),
    "retrieve_event_guest_groups": (
        lambda sdk: sdk.guests.retrieve_event_guest_groups("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/guest-groups",
        None,
        None,
    ),
    "replace_event_guest_groups": (
        lambda sdk: sdk.guests.replace_event_guest_groups(
            "ev a/1",
            groups=[
                {
                    "group": "Diamond",
                    "seatTypes": ["vip"],
                    "seatsEach": 2,
                    "opensAt": 1798848000000,
                },
                {"group": None, "seatTypes": None, "seatsEach": 1},
            ],
        ),
        "PUT",
        "/v1/events/ev%20a%2F1/guest-groups",
        {
            "groups": [
                {
                    "group": "Diamond",
                    "seatTypes": ["vip"],
                    "seatsEach": 2,
                    "opensAt": 1798848000000,
                },
                {"group": None, "seatTypes": None, "seatsEach": 1},
            ],
        },
        None,
    ),
    "create_event_guest_party": (
        lambda sdk: sdk.guests.create_event_guest_party(
            "ev a/1",
            guest_ids=["gst_1", "gst_2"],
            chooser_id="gst_1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/parties",
        {"guestIds": ["gst_1", "gst_2"], "chooserId": "gst_1"},
        None,
    ),
    "update_event_guest_party": (
        lambda sdk: sdk.guests.update_event_guest_party("ev a/1", "pty/1", chooser_id="gst_1"),
        "PATCH",
        "/v1/events/ev%20a%2F1/parties/pty%2F1",
        {"chooserId": "gst_1"},
        None,
    ),
    "delete_event_guest_party": (
        lambda sdk: sdk.guests.delete_event_guest_party("ev a/1", "pty/1"),
        "DELETE",
        "/v1/events/ev%20a%2F1/parties/pty%2F1",
        None,
        None,
    ),
    "delete_event_guest_party_member": (
        lambda sdk: sdk.guests.delete_event_guest_party_member("ev a/1", "pty/1", "gst/1"),
        "DELETE",
        "/v1/events/ev%20a%2F1/parties/pty%2F1/members/gst%2F1",
        None,
        None,
    ),
    "send_event_guest_links": (
        lambda sdk: sdk.guests.send_event_guest_links(
            "ev a/1",
            filter={"status": "not_chosen", "group": "Diamond", "changed": 1},
            idempotency_key="send-event-guest-links-1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests/send",
        {"filter": {"status": "not_chosen", "group": "Diamond", "changed": 1}},
        "send-event-guest-links-1",
    ),
    "remind_event_guests": (
        lambda sdk: sdk.guests.remind_event_guests(
            "ev a/1",
            filter={"status": "not_chosen", "group": "Diamond", "changed": 1},
            idempotency_key="remind-event-guests-1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests/reminders",
        {"filter": {"status": "not_chosen", "group": "Diamond", "changed": 1}},
        "remind-event-guests-1",
    ),
    "release_event_guest_seats": (
        lambda sdk: sdk.guests.release_event_guest_seats("ev a/1", "gst/1"),
        "POST",
        "/v1/events/ev%20a%2F1/guests/gst%2F1/release",
        None,
        None,
    ),
    "replace_event_guest_seats": (
        lambda sdk: sdk.guests.replace_event_guest_seats(
            "ev a/1",
            "gst/1",
            seats=["H-14-25", "H-14-26"],
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests/gst%2F1/move",
        {"seats": ["H-14-25", "H-14-26"]},
        None,
    ),
    "give_event_guest_seats": (
        lambda sdk: sdk.guests.give_event_guest_seats(
            "ev a/1",
            "gst/1",
            seats=["H-14-25", "H-14-26"],
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests/gst%2F1/seats",
        {"seats": ["H-14-25", "H-14-26"]},
        None,
    ),
    "give_event_guests_best_seats": (
        lambda sdk: sdk.guests.give_event_guests_best_seats(
            "ev a/1",
            filter={"status": "not_chosen", "group": "Diamond", "changed": 1},
            cursor="c/1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests/seat",
        {"filter": {"status": "not_chosen", "group": "Diamond", "changed": 1}, "cursor": "c/1"},
        None,
    ),
    "give_event_guests_to_partner": (
        lambda sdk: sdk.guests.give_event_guests_to_partner(
            "ev a/1",
            guest_ids=["gst_1", "gst_2"],
            partner=None,
            dry_run=True,
            idempotency_key="give-event-guests-to-partner-1",
        ),
        "POST",
        "/v1/events/ev%20a%2F1/guests/partner",
        {"guestIds": ["gst_1", "gst_2"], "partner": None, "dryRun": True},
        "give-event-guests-to-partner-1",
    ),
    "list_event_guest_history": (
        lambda sdk: sdk.guests.list_event_guest_history("ev a/1", "gst/1"),
        "GET",
        "/v1/events/ev%20a%2F1/guests/gst%2F1/history",
        None,
        None,
    ),
    "list_event_guest_sources": (
        lambda sdk: sdk.guests.list_event_guest_sources("ev a/1"),
        "GET",
        "/v1/events/ev%20a%2F1/guest-sources",
        None,
        None,
    ),
    "create_event_guest_source": (
        lambda sdk: sdk.guests.create_event_guest_source("ev a/1", kind="hook", check="signature"),
        "POST",
        "/v1/events/ev%20a%2F1/guest-sources",
        {"kind": "hook", "check": "signature"},
        None,
    ),
    "update_event_guest_source": (
        lambda sdk: sdk.guests.update_event_guest_source(
            "ev a/1",
            "src/1",
            state="paused",
            check="signature",
            mapping={
                "email": "answers.email",
                "firstName": "answers.first",
                "lastName": "answers.last",
                "extra": {"Country": "answers.country"},
                "cancel": {"path": "status", "value": "cancelled"},
            },
        ),
        "PATCH",
        "/v1/events/ev%20a%2F1/guest-sources/src%2F1",
        {
            "state": "paused",
            "check": "signature",
            "mapping": {
                "email": "answers.email",
                "firstName": "answers.first",
                "lastName": "answers.last",
                "extra": {"Country": "answers.country"},
                "cancel": {"path": "status", "value": "cancelled"},
            },
        },
        None,
    ),
    "delete_event_guest_source": (
        lambda sdk: sdk.guests.delete_event_guest_source("ev a/1", "src/1"),
        "DELETE",
        "/v1/events/ev%20a%2F1/guest-sources/src%2F1",
        None,
        None,
    ),
    "retrieve_event_guest_source_sample": (
        lambda sdk: sdk.guests.retrieve_event_guest_source_sample("ev a/1", "src/1"),
        "GET",
        "/v1/events/ev%20a%2F1/guest-sources/src%2F1/sample",
        None,
        None,
    ),
    "rotate_event_guest_source_hook": (
        lambda sdk: sdk.guests.rotate_event_guest_source_hook("ev a/1", "src/1"),
        "POST",
        "/v1/events/ev%20a%2F1/guest-sources/src%2F1/rotate-hook",
        None,
        None,
    ),
    "list_guest_events": (
        lambda sdk: sdk.guests.list_guest_events(event="guest.added", event_key="ev_1", limit=10),
        "GET",
        "/v1/guest-events?event=guest.added&eventKey=ev_1&limit=10",
        None,
        None,
    ),
}


class Answer(io.BytesIO):
    def __init__(self, status: int, body: bytes) -> None:
        super().__init__(body)
        self.status = status


def client(answers: list[tuple[int, bytes]], calls: list[Any]) -> SeatLayer:
    def transport(request: Any, timeout: float) -> Any:
        calls.append(request)
        status, body = answers.pop(0)
        if status >= 400:
            raise urllib.error.HTTPError(
                request.full_url, status, "error", {}, io.BytesIO(body)  # type: ignore[arg-type]
            )
        return Answer(status, body)

    return SeatLayer("sk_test_abc", transport=transport)


@pytest.mark.parametrize("name", CASES)
def test_sends_the_request_its_contract_describes(name: str) -> None:
    call, method, path, body, key = CASES[name]
    calls: list[Any] = []
    call(client([(200, b"{}")], calls))

    (request,) = calls
    assert request.get_method() == method
    assert request.full_url == f"https://api.seatlayer.io{path}"
    assert (json.loads(request.data) if request.data else None) == body
    assert request.get_header("Idempotency-key") == key


def test_an_unset_argument_is_not_sent_and_none_is_sent_as_null() -> None:
    calls: list[Any] = []
    sdk = client([(200, b"{}")] * 3, calls)
    sdk.guests.update_event_guest("ev_1", "gst_1", name="Sarah")
    sdk.guests.update_event_guest("ev_1", "gst_1", group=None, seats_allowed=None)
    sdk.events.copy("ev_1")
    assert json.loads(calls[0].data) == {"name": "Sarah"}
    assert json.loads(calls[1].data) == {"group": None, "seatsAllowed": None}
    assert calls[2].data is None
    assert calls[2].get_header("Idempotency-key")


def test_returns_the_csv_as_text_and_nothing_for_204() -> None:
    sdk = client([(200, b"name,email\nSarah,sarah@example.com\n"), (204, b"")], [])
    assert sdk.guests.export_event_guests_csv("ev_1") == "name,email\nSarah,sarah@example.com\n"
    assert sdk.guests.delete_event_guest("ev_1", "gst_1") is None  # type: ignore[func-returns-value]


def test_retries_a_guest_batch_with_one_key_and_never_a_new_secret() -> None:
    calls: list[Any] = []
    sdk = client([(503, b"{}"), (201, b"{}")], calls)
    sdk.guests.add_event_guests("ev_1", [{"name": "Sarah", "email": "sarah@example.com"}])
    keys = [request.get_header("Idempotency-key") for request in calls]
    assert len(keys) == 2
    assert keys[0] == keys[1]

    for run in (
        lambda sdk: sdk.guests.create_event_guest_source("ev_1", "hook"),
        lambda sdk: sdk.webhooks.rotate_secret("wh_1"),
        lambda sdk: sdk.customers.create_customer_handoff("priya@example.com"),
        lambda sdk: sdk.events.update_seat_prices("ev_1", 1, clear=["A-1"]),
    ):
        calls = []
        with pytest.raises(SeatLayerError):
            run(client([(503, b"{}"), (200, b"{}")], calls))
        assert len(calls) == 1
