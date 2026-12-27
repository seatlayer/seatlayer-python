# SeatLayer Python SDK: seat booking, reserved seating and season ticket API

[![CI](https://github.com/seatlayer/seatlayer-python/actions/workflows/ci.yml/badge.svg)](https://github.com/seatlayer/seatlayer-python/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/seatlayer.svg)](https://pypi.org/project/seatlayer/)
[![Python](https://img.shields.io/pypi/pyversions/seatlayer.svg)](https://pypi.org/project/seatlayer/)
[![License: MIT](https://img.shields.io/badge/license-MIT-111827.svg)](LICENSE)

Add reserved seating and season tickets to a Django, FastAPI or Flask backend with `seatlayer`,
SeatLayer's official Python SDK. Your views read what a buyer holds with the real prices, book it
under your own order id and verify SeatLayer's signed webhooks; the package uses only the standard
library and runs on Python 3.10 and newer.

## What SeatLayer is

SeatLayer is reserved-seat ticketing and seating software: organizers sell with hosted checkout,
a box office, door check-in and season tickets, and platforms add the same seat maps, with 3D
seat views, through the SeatLayer SDK and API. One chart drives the 2D map, the 3D venue and the
view from each seat (3D for venues up to 60,000 seats; the 2D map benchmarked at 200,000 seats).

[Website](https://seatlayer.io/) · [For developers](https://seatlayer.io/developers/) ·
[Season tickets](https://seatlayer.io/season-tickets/) · [Pricing](https://seatlayer.io/pricing/) ·
[Live demo](https://seatlayer.io/demo/)

[`seatlayer` on PyPI](https://pypi.org/project/seatlayer/) ·
[Python server SDK guide](https://docs.seatlayer.io/server-sdk/python/) ·
[SeatLayer SDK and API overview](https://seatlayer.io/developers/) ·
[SeatLayer JavaScript seat map SDK](https://www.npmjs.com/package/@seatlayer/js) ·
[Server API reference](https://docs.seatlayer.io/server-api/events/)

> **Server-side only.** This package authenticates with your secret key. Never run it anywhere a
> ticket buyer can reach. Browser surfaces get short-lived, origin-bound tokens that you mint here.

**How it works:** the buyer picks and holds seats in your website or app with your public key. Your server then reads the hold, takes the payment through your own provider, and books the seats with this SDK and your secret key.

**Start here:** [Quickstart](https://docs.seatlayer.io/start/quickstart/) · [Holds and checkout](https://docs.seatlayer.io/buyer-sdk/holds-and-checkout/) · [Python server SDK guide](https://docs.seatlayer.io/server-sdk/python/) · [SDK catalog](https://docs.seatlayer.io/sdk-catalog.json) · [Pricing](https://seatlayer.io/pricing/): 100 sold seats free every month, then 10¢ down to 5¢ per sold seat. No subscription, and purchased credits never expire. Test mode is free.

## Install the Python seat booking SDK

```bash
pip install seatlayer
```

Requires Python 3.10 or newer. No runtime dependencies.

### Versions

From 1.0.0 on, a 1.x update can add calls, options and answer fields, but it never removes or
renames one, so your code keeps working. An update may drop a Python version that its makers no
longer support.

**Coming from 0.x?** Put `seatlayer>=1.0,<2` in your requirements. A range such as `~=0.13` does not
reach it. The [changelog](https://github.com/seatlayer/seatlayer-python/blob/main/CHANGELOG.md) says
what to check in your code.

## Quick start

```python
import os
from seatlayer import SeatLayer

seatlayer = SeatLayer(os.environ["SEATLAYER_SECRET_KEY"])

# 1. Provision a venue from the public template catalog as a new draft chart.
# Replace this placeholder with a template id from your catalog.
chart = seatlayer.templates.instantiate_template("your-published-template")["meta"]
seatlayer.charts.publish(chart["id"])

# 2. Create an event on it.
event = seatlayer.events.create(
    chart_id=chart["id"], name="Spring Gala",
    currency="EUR",  # omit to inherit the workspace currency
    region="western-europe",  # India: "asia-pacific"
)["meta"]

# 3. Sell four seats over the phone.
held = seatlayer.inventory.hold_best_available(event["key"], qty=4)
# … take payment against held["items"], which carry authoritative prices …
seatlayer.inventory.book(event["key"], hold_id=held["holdId"], booking_ref="order-8842")
```

## Event hosting region

Pass `region` to `events.create` based on the **event venue**, not your API server or office.
It controls the initial placement of the Event's live inventory; an existing Event
cannot be moved later. Omit it to inherit the workspace default (`western-europe` for new accounts).
Set that default with `workspaces.create(..., default_region=...)` or
`workspaces.update(workspace_id, default_region=...)`; changing it affects only future Events.

- `western-europe`, `eastern-europe`, `north-america-east`, `north-america-west`, `south-america`
- `asia-pacific`, `northeast-asia`, `southeast-asia`, `oceania`, `africa`, `middle-east`

The hint is best effort, not a data-residency guarantee. See the
[full Event region guide](https://docs.seatlayer.io/server-api/event-regions/).

Nullable event-create fields distinguish omission from an explicit reset: passing, for example,
`venue=None` sends JSON `null`; leaving `venue` out sends no field.

## Test vs live

Keys carry their own mode. `sk_test_…` keys can only touch test-mode events and `sk_live_…` only
live ones; crossing them returns `403 mode_mismatch`, surfaced as `SeatLayerAuthError` with
`is_mode_mismatch`.

```python
seatlayer = SeatLayer(os.environ["SEATLAYER_SECRET_KEY"])
if os.environ.get("ENV") == "production" and seatlayer.mode != "live":
    raise RuntimeError("Refusing to boot production against test-mode seating data.")
```

## Season tickets (Fixed Renewable Seasons)

`seatlayer.seasons` has all 104 season operations: seasons and their packages, dates and
package prices (per price type: `adult`, `child`, `concession`, `senior`, `student`), sales
windows, checkout tests, buyer sessions and booking, holder imports and the holder list,
season orders, renewals (offers, quotes, intents, checkouts and hosted renewal links), date
changes and cancellations, season seats, bulk refunds with their jobs, sales and seat reports,
CSV exports, audit and support export.

Before you open sales, run one test hold, booking and cancellation with their
webhooks, then call `validate_season_buyer_rehearsal(season_key)`. It finds those
test records itself, so it takes no body. With your own checkout, until a test like this or a checkout test has passed, opening sales answers with a `checkout_test_missing` warning. A
season hold lists each date's seat, category and quantity but no price: when you
run your own checkout, you set the package price and take the payment, and you
issue the tickets.

```python
checked = seatlayer.seasons.validate_season(
    source_performance_group_keys=["pg_subscription_run"],
)
draft = seatlayer.seasons.create_season(
    "2027 subscription",
    source_performance_group_keys=["pg_subscription_run"],
    idempotency_key="season-create-2027",
)["season"]
activation = seatlayer.seasons.activate_season(draft["key"], draft["revision"])
```

A `202` answer means the work was accepted and is still running: keep the returned
operation id (`lifecycleOperation.operationId`) and poll
`retrieve_season_lifecycle` until it finishes. Bookings, cancellations and renewal
commits are sent once by the SDK, so give each one your own
stable id; sending the same id again is safe. A buyer session is sent once too, and repeating it is not safe: if its answer is lost, revoke what was created and
create one new session.

When SeatLayer takes the season's payments, renew a holder with no hosted page: read the price
with `retrieve_season_renewal_quote`, then start a checkout and send the holder to
`payment["url"]`. For a renewal taken by phone or at the box office, record the holder's intent
with `create_season_renewal_intent` before you commit the offer. A decline can carry the holder's
reason.

```python
quote = seatlayer.seasons.retrieve_season_renewal_quote(season_key, offer_id)
if quote["problem"] is None:
    started = seatlayer.seasons.create_season_renewal_checkout(
        season_key,
        offer_id,
        "https://tickets.yourclub.example/renewed",
        idempotency_key=f"renew-{offer_id}",
    )
    redirect(started["payment"]["url"])

seatlayer.holders.decline_holder_renewal_offer("holder_123", offer_id, reason="Moving away")
```

### Season seats

Season seats are the seats a season sets aside on every date before its sales open. A season
buyer's hold then doesn't have to ask each date, and single-ticket buyers see those seats as
unavailable. They are off for every season until you pass `inventory_mode="block"` to
`create_season` or `update_season`. The season needs one package, and its sales must not have
opened.

```python
seatlayer.seasons.update_season(season_key, expected_revision=revision, inventory_mode="block")

job = seatlayer.seasons.set_aside_season_block(
    season_key,
    expected_revision=revision,
    keep_for_single_tickets={"sectionIds": ["sec_family"]},
)["job"]
while job["state"] in ("planning", "running"):
    time.sleep(2)
    job = seatlayer.seasons.retrieve_season_bulk_job(season_key, job["jobId"])["job"]
block = seatlayer.seasons.retrieve_season_block(season_key)["block"]

# Release unsold season seats to single sale. Leave out `at` to release now.
seatlayer.seasons.release_season_block(
    season_key,
    expected_revision=block["revision"],
    scope={"all": True},
    at="2026-12-01T09:00:00Z",
)
```

- On an active season, block mode turns on by itself once every date has the seats, and
  `season.block.ready` is sent once. On a draft, `publish_season` turns it on.
  `season.block.released` is sent once a release has run.
- In block mode, a date cancel (`create_season_amendment`, kind `"cancel"`) or
  `mark_season_performance_past` first takes the date off every season seat. Until that finishes
  the answer is a `202`: check it with `is_season_date_leave_pending(answer)`
  (`from seatlayer import is_season_date_leave_pending`), then send the same request again after
  `Retry-After`.
- Refusals come through `SeatLayerError` with `code`, and nothing changes. For example
  `409 season_block_packages` (more than one package), `409 season_block_on_sale` (sales have
  opened), or `409 block_not_ready` from `open_season_sales` before block mode is on.
- A partner's seat on a date (one a sales channel sells there) stays out of the block. It is
  listed in `block["notFreeOnEveryDate"]` with reason `channel`.

The [Season seats docs](https://docs.seatlayer.io/server-api/seasons/#season-seats) list every refusal.

## Holders, orders, sales settings and event series

Three more resources sit next to `seasons`: `holders` (season ticket holders, their tickets and
transfers, and `list_customers`), `orders` (orders SeatLayer took through its own checkout, across
events and seasons, and one event's orders), and `event_series` (runs of dated events made from one
schedule). An event's sales settings (checkout choice, payment gateway, sales readiness and
transitions, booking fee, discount codes) are on `events`. Method names are the snake_case
operation ids, as on `seasons`.

```python
holders = seatlayer.seasons.list_season_holders("sea_2027", status="active", limit=50)
tickets = seatlayer.holders.list_holder_tickets("holder_123", season_key="sea_2027")

orders = seatlayer.orders.list_orders(season_key="sea_2027", status="confirmed")
seatlayer.orders.refund_event_order("ev_1", "ord_1", idempotency_key="refund-ord_1")
csv_text = seatlayer.orders.export_event_orders_csv("ev_1")   # the CSV as a str

series = seatlayer.event_series.create_event_series(
    "Hamlet",
    "chart_1",
    {"rule": "weekly", "from": "2026-11-03", "count": 6, "times": ["19:30"]},
    timezone="Europe/London",
    dry_run=True,   # answer the dates, create nothing
)
```

The three CSV exports (`seasons.export_season_holders_csv`, `seasons.export_season_orders_csv`,
`orders.export_event_orders_csv`) return the CSV text. `seasons.delete_season_plan` and
`events.delete_event_discount_code` return `None`. If you run your own checkout, your store stays
the order record; these order operations cover sales SeatLayer took.

## Book reserved seats from Python

**Buyer picks seats in the browser.** Your frontend holds them; your backend confirms the price and
books. Never price from what the browser sent you: `retrieve_hold` is authoritative.

```python
hold = seatlayer.inventory.retrieve_hold(event_key, hold_id)
currencies = {item["currency"] for item in hold["items"]}
if len(currencies) != 1:
    raise ValueError("A hold must use one currency")
currency = currencies.pop()
total = sum(item["unitPrice"] * item.get("quantity", 1) for item in hold["items"])
# … charge `total` in `currency` …
seatlayer.inventory.book(event_key, hold_id=hold_id, booking_ref=charge.id)
```

**Your backend picks the seats.** Phone orders, box office, comps.

```python
# Payment already taken: book outright, so nothing is stranded if a second call fails.
seatlayer.inventory.book_best_available(event_key, qty=2, booking_ref="phone-1183")

# Or name the seats yourself.
seatlayer.inventory.box_office_book(event_key, labels=["A-1", "A-2"], booking_ref="comp-14")
```

## Guest lists and prices

Put named guests on an event and give each one a personal link to choose their seats.
`seatlayer.guests` adds them one by one, from a file or from a tool that sends you rows, gives them
seats, and tells you what changed. The event says who may book: `guests` (only the people on its
list) or `both` (guests choose first, then everyone), with SeatLayer checkout or free bookings.

```python
event = seatlayer.events.create(
    chart_id,
    name="Members evening",
    booking_mode="free",
    who_can_book="guests",
)["meta"]

seatlayer.guests.add_event_guests(
    event["key"],
    [{"name": "Sarah", "email": "sarah@example.com", "seatsAllowed": 2}],
    send="email",   # SeatLayer emails each new guest their link
)

chosen = seatlayer.guests.list_event_guests(event["key"], status="chosen")["guests"]
```

Change what an event's tickets cost, or give single seats their own price. The revision you last
read stops two writers overwriting each other.

```python
pricing = seatlayer.events.retrieve_event_pricing(event_key)
seatlayer.events.update_event_pricing(
    event_key,
    expected_revision=pricing["revision"],
    categories=[{"key": "stalls", "price": 45}, {"key": "balcony", "price": 30}],   # every category, once
)
```

`seatlayer.events` also has group discounts (`replace_event_group_discounts`), group bookings
(`update_event_group_bookings`), and the tickets scanned at the door (`list_event_check_ins`).
`inventory.list_booking_changes` lists each new booking and cancellation once, and
`inventory.put_up_for_resale` puts a booked seat back on the market.
`customers.create_customer_handoff` signs your own members in to their SeatLayer pages.

## Private and partner sales

Channels split event inventory into explicit allocations. A channel id is
reporting/routing metadata, not browser authority. Authenticate the buyer in
your backend and mint a short-lived token restricted to the event, origin, and
allowed allocations:

```python
access = seatlayer.channels.create_buyer_access_session(
    event_key,
    channel_ids=["chn_partner_a"],
    include_public=False,
    allowed_origin="https://tickets.example",
)
# Return access["token"] to the in-memory buyerAccessTokenProvider only.
```

Never log or persist the returned `bse_…` bearer. Allocation setup, previews,
pause/archive controls, audit-safe session listing, and channel reports are on
`seatlayer.channels`.

## Listing and pagination

`list()` returns one page plus a `nextCursor`. When you want everything, `list_all()` pages for you
and yields as it goes. It is a generator rather than a list, because the point of paginating is to *not*
hold an unbounded result set in memory.

```python
# One page, your own paging.
page = seatlayer.events.list(limit=50)
page["events"]
page.get("nextCursor")   # absent once exhausted

# Or let the SDK walk it.
for event in seatlayer.events.list_all():
    sync(event)
```

Listing events includes live availability `counts` by default, which costs the server one
round-trip **per event**. `list_all()` turns them off automatically, since walking a whole catalogue is
exactly when you don't want that, and you can control it explicitly:

```python
seatlayer.events.list(limit=50, counts=False)
```

To list only the dates of one event series, pass `series_key="ser_1"` to `list()` or `list_all()`.

## Keeping a hold alive

When an order takes longer than the checkout window (an invoice, a phone sale), extend rather than
release and re-hold. Releasing first hands the seats to whoever is racing for them in between.

```python
from seatlayer import SeatLayerConflictError

try:
    seatlayer.inventory.extend_hold(event_key, hold_id, ttl_ms=10 * 60_000)
except SeatLayerConflictError:
    # Gone, expired, or at its renewal cap: the buyer has to re-pick.
    ...
```

## Embedding the control room

Your secret key never reaches a browser. Mint a scoped token instead.

```python
session = seatlayer.sessions.create_manage_session(
    event_key,
    allowed_origin="https://box-office.yourplatform.com",
    capabilities=["event:view", "event:block"],
    expires_in_seconds=3600,
)
```

`capabilities` is **required** by this SDK even though the raw API safely defaults an omitted list
to view-only (`event:view`). Keeping the argument required makes browser authority visible at every
call site. Grant the smallest set the page needs.

The full set, all opt-in:

| Capability | Grants |
|---|---|
| `event:view` | Read the seat map and its live states |
| `event:block` | Block and unblock seats |
| `event:cancel` | Cancel a booking by its reference and put the seats back on sale; refunds nobody |
| `event:reports` | Read sales and availability reports |
| `event:channels:view` | Read sales channels and their allocations |
| `event:channels:manage` | Create, pause and archive channels; rotate access links |
| `event:orders:read` | Read the orders SeatLayer's checkout took |
| `event:refund` | Refund an order SeatLayer's checkout took, through its payment gateway |
| `event:tickets:send` | Send the tickets of an order SeatLayer's checkout took |
| `event:door:view` | Read the door list |
| `event:door:checkin` | Check tickets in and out |
| `event:boxoffice` | Use SeatLayer's box office screen |
| `event:categories:manage` | Change which category (ticket type) seats sell as, for this event only |
| `event:tables:manage` | Change whether a free table is sold whole or by the seat, for this event only |

The two `event:channels:*` capabilities are **not** in the default (a token minted before sales
channels existed must not silently acquire channel authority), so ask for them explicitly if the
page manages channels.

The same pattern embeds the Designer in your own UI:

```python
chart = seatlayer.charts.create(name="Riverside Theatre")["meta"]
designer = seatlayer.sessions.create_designer_session(
    workspace_id=workspace_id,
    chart_id=chart["id"],
    allowed_origin="https://app.yourplatform.com",
    authority="edit",
)
# The API response is an envelope; hand designer["session"]["token"] to the embed.
```

You can name both by your own ids instead: `workspace={"externalRef": "club_42"}` and
`chart={"externalRef": "main-ground"}`. The first call with a new id makes them.

For safe-mode embeds, pass `mode="safe"` with `safe_mode_options`; feature policy is passed with
`features` and the returned settings live under `designer["session"]`.

## Webhooks

Subscription responses use the API envelopes exactly: `list()` returns `{"subs": [...]}`,
`create()` returns `{"sub": ..., "secret": ...}` (the secret is shown once), and `update()`
returns `{"sub": ...}`. `WebhookEventName` lists the event names this version
knows. A name that is newer than your version works too: pass it as a string.

Verify every delivery against the **raw** body. Re-serialising it changes the bytes and
verification will fail.

```python
import os

from flask import request
from seatlayer import verify_timed_webhook, WebhookVerificationError

@app.post("/webhooks/seatlayer")
def seatlayer_webhook():
    try:
        event = verify_timed_webhook(
            request.get_data(),                                 # raw bytes, not request.json
            request.headers.get("X-SeatLayer-Timed-Signature"),
            os.environ["SEATLAYER_WEBHOOK_SECRET"],
        )
    except WebhookVerificationError:
        return "", 401

    # SeatLayer sends an event again when your endpoint did not answer, so
    # ignore an occurrenceId you have already handled.
    if already_processed(event["occurrenceId"]):
        return "", 200

    handle(event)
    return "", 200
```

Django: pass `request.body`. FastAPI: pass `await request.body()`.

`verify_timed_webhook` refuses a delivery signed more than five minutes ago, so a captured one
cannot be sent to you again later. Set another limit with `tolerance_seconds`. `verify_webhook`
still checks the older `X-SeatLayer-Signature` header, which has no time in it.
`webhooks.send_test(webhook_id)` sends a test delivery to your address and returns what it answered.

## Errors

```python
from seatlayer import SeatLayerAuthError, SeatLayerConflictError, SeatLayerRateLimitError

try:
    seatlayer.inventory.hold_best_available(event_key, qty=6)
except SeatLayerConflictError as error:
    if error.is_sold_out:
        return show_alternative_dates()      # a business outcome, not a bug
    raise
except SeatLayerRateLimitError as error:
    return retry_after(error.retry_after_seconds)
except SeatLayerAuthError as error:
    if error.is_mode_mismatch:
        raise RuntimeError("Test key pointed at a live event (or the reverse.)") from error
    raise
```

Every error carries `status`, `code`, `body`, and `request_id`. Quote the request id in support
requests.

## Reliability

**When the API is slow or away.** The SDK sends a call again after a dropped connection, a time-out,
and a 408, 429 or 5xx answer. By default it sends it up to five times and waits about 0.5, 1, 2 and
4 seconds in between, or as long as `Retry-After` says (up to 60 seconds after a 429, up to 10 after
other answers). The first try of a read gets 5 seconds, because a server that is just starting can
keep one request waiting while it answers the next one at once. Every other try gets `timeout`, and
the whole call `total_timeout`. Only the wait a 429 asks for may go past the default total; a total
you set yourself is never passed.

**What is safe to send again.**

| Call | After a lost answer or a 5xx |
| --- | --- |
| Reads | Sent again |
| The 52 changes with exact header replay (below), refunds among them | Sent again with the same `Idempotency-Key`. While the first try is still running, the SDK waits for its answer |
| `inventory.hold`, `inventory.hold_best_available` | Sent again with a key made for that call, so you get the hold the first try made. A hold with `replace_hold_id` is sent once |
| `inventory.book`, `inventory.box_office_book` | Sent again: one `booking_ref` books each seat once |
| `seasons.book_season_hold`, `performance_groups.book_hold`, `seasons.commit_season_renewal_offer`, `seasons.cancel_season_booking` | Sent again: your action id names the booking, the renewal or the cancel, so it is made once |
| `inventory.release` | Sent again |
| Every other change, and `request` with a change | Sent once |

A change that is sent once still goes out again when it never reached the API (the connection was
refused) and after a 429, because the API did nothing in both cases.

**When every try fails.** You get the last failure: a `SeatLayerError` with the API's `status` and
`code`, or a `SeatLayerConnectionError` when there was no usable answer. After a
`SeatLayerConnectionError` or a 5xx the change may still have been made. For the 52 changes the
error has `idempotency_key`: send the same call with `idempotency_key=error.idempotency_key` to
finish it. For a booking send the same `booking_ref` again, and for a season or run booking the same
action id too. For any other change, read the state first.

**Exact header replay.** Fifty-two mutations use it: `charts.create`, `charts.copy`,
`templates.instantiate_template`, `events.create`, `workspaces.create`,
`performance_groups.create`; on `seasons`, `create_season`, `update_season`, `delete_season`,
`create_season_plan`, `update_season_plan`, `delete_season_plan`, `publish_season`,
`replace_season_package_prices`, `replace_season_standing_areas`, `replace_season_tables`,
`create_season_channel`, `attach_season_plan_performance`, `delete_season_plan_performance`,
`create_season_performances`, `attach_season_performances`, `delete_season_performance`,
`mark_season_performance_past`, `create_season_checkout_test`, `duplicate_season_to_live`,
`create_season_holder_import`, `create_season_holder_import_from_season`,
`create_season_renewal_offers`, `create_season_amendment`, `refund_season_order`,
`cancel_season_order`, `cancel_season_order_date`, `refund_season_performance`,
`release_season_lapsed_offers`, `create_season_renewal_checkout`, `set_aside_season_block`, and
`release_season_block`; `holders.update_holder`, `holders.create_holder_transfer`,
`holders.create_holder_return`, and `holders.create_holder_renewal_checkout`;
`orders.refund_event_order` and `orders.cancel_event_order`; `event_series.create_event_series`,
`event_series.add_event_series_dates`, and `event_series.update_event_series`; `events.copy`; and
`guests.add_event_guests`, `guests.import_event_guests`, `guests.send_event_guest_links`,
`guests.remind_event_guests`, and `guests.give_event_guests_to_partner`. The SDK generates one
`Idempotency-Key` (or uses yours) and reuses it for every attempt.

```python
SeatLayer(
    os.environ["SEATLAYER_SECRET_KEY"],
    max_retries=5,       # the most times one call is sent; 1 turns repeats off
    timeout=30.0,        # seconds, one try
    total_timeout=60.0,  # seconds, the whole call with every try and wait
)
```

## Escape hatch

For surface this SDK does not wrap yet. Raw reads are sent again like any read. Raw changes are sent
once, because the SDK cannot know that an unknown operation is safe to repeat:

```python
seatlayer.request("POST", "/v1/events/ev_1/some-new-route", body={...})
```

## API surface

The client exposes these resources. Performance Groups cover runs, sessions, holds, and bookings;
Seasons cover catalogue, plan, performance, price, sales, checkout-test, buyer-session, booking,
holder, order, renewal, occurrence, reporting, export, outbox, and support operations.

| Resource | Methods |
| --- | --- |
| `charts` | `list` `list_all` `create` `retrieve` `update` `delete` `copy` `archive` `unarchive` `publish` `create_panorama_manifest_job` `retrieve_panorama_manifest_job` |
| `templates` | `instantiate_template` |
| `events` | `list` `list_all` `create` `retrieve` `retrieve_configuration_binding` `update_configuration_binding` `update` `delete` `update_poster` `delete_poster` `update_chart` `close` `reopen` `archive` `list_ticket_releases` `update_ticket_releases` `close_ticket_release` `retrieve_hold_ttl` `update_hold_ttl` `retrieve_report` `retrieve_log` `retrieve_event_buyer_checkout` `replace_event_buyer_checkout` `retrieve_event_payment_gateway` `replace_event_payment_gateway` `retrieve_event_sales_readiness` `preflight_event_sales` `transition_event_sales` `retrieve_event_booking_fee` `replace_event_booking_fee` `list_event_discount_codes` `create_event_discount_code` `update_event_discount_code` `end_event_discount_code` `delete_event_discount_code` `unarchive` `end` `copy` `retrieve_event_pricing` `update_event_pricing` `list_seat_prices` `update_seat_prices` `delete_seat_prices` `list_event_group_discounts` `replace_event_group_discounts` `retrieve_event_group_bookings` `update_event_group_bookings` `list_event_groups` `send_group_leader_link` `list_event_check_ins` |
| `guests` | `add_event_guests` `list_event_guests` `retrieve_event_guest` `update_event_guest` `delete_event_guest` `rotate_event_guest_link` `import_event_guests` `retrieve_event_guest_summary` `export_event_guests_csv` `retrieve_event_guest_groups` `replace_event_guest_groups` `create_event_guest_party` `update_event_guest_party` `delete_event_guest_party` `delete_event_guest_party_member` `send_event_guest_links` `remind_event_guests` `release_event_guest_seats` `replace_event_guest_seats` `give_event_guest_seats` `give_event_guests_best_seats` `give_event_guests_to_partner` `list_event_guest_history` `list_event_guest_sources` `create_event_guest_source` `update_event_guest_source` `delete_event_guest_source` `retrieve_event_guest_source_sample` `rotate_event_guest_source_hook` `list_guest_events` |
| `inventory` | `hold` `hold_best_available` `book_best_available` `extend_hold` `retrieve_hold` `release` `book` `box_office_book` `unbook` `list_bookings` `retrieve_booking` `block` `unblock` `unblock_all` `retrieve_availability` `update_availability` `block_best_available` `put_up_for_resale` `remove_from_resale` `list_resale_listings` `retrieve_resale_summary` `list_booking_changes` |
| `channels` | `list_channels` `create_channel` `update_channel` `update_assignments` `list_allocation` `retrieve_access_preview` `retrieve_report` `pause` `unpause` `archive` `create_buyer_access_session` `list_buyer_access_sessions` `revoke_buyer_access_session` `create_access_link` `list_access_links` `rotate_access_link` `revoke_access_link` |
| `sessions` | `create_manage_session` `revoke_manage_session` `create_designer_session` `revoke_designer_session` |
| `webhooks` | `list` `create` `update` `delete` `list_deliveries` `send_test` `rotate_secret` `replay_delivery` |
| `workspaces` | `list` `create` `retrieve` `update` |
| `performance_groups` | `list` `create` `retrieve` `delete` `activate` `close` `retrieve_lifecycle` `create_buyer_access_session` `list_buyer_access_sessions` `revoke_buyer_access_session` `retrieve_hold` `book_hold` `retrieve_booking` `update` |
| `seasons` | 104 operations for catalogue and Plan lifecycle, performances, package prices, standing areas, whole tables, sales channels and their private links, sales windows, checkout tests, buyer access and booking, holder imports, holders, season orders, renewals, hosted renewals and renewal checkouts, occurrence amendments, returns and reclaims, bulk refunds, lapsed offer release and jobs, reports, CSV exports, audit, outbox, and support export |
| `holders` | `list_customers` `retrieve_holder` `update_holder` `revoke_holder_sessions` `list_holder_seasons` `list_holder_tickets` `retrieve_holder_ticket` `create_holder_transfer` `list_holder_transfers` `cancel_holder_transfer` `accept_holder_transfer` `create_holder_return` `create_holder_renewal_checkout` `decline_holder_renewal_offer` |
| `customers` | `create_customer_handoff` `revoke_customer_handoffs` |
| `orders` | `list_orders` `retrieve_order` `list_order_tickets` `list_event_orders` `retrieve_event_order` `export_event_orders_csv` `refund_event_order` `cancel_event_order` `resend_event_order_tickets` |
| `event_series` | `create_event_series` `list_event_series` `retrieve_event_series` `add_event_series_dates` `update_event_series` |

The client itself has `retrieve_me()`, which checks the key and reads what it belongs to, and
`ready()`.

Full reference: [SeatLayer server API events](https://docs.seatlayer.io/server-api/events/)

### Deliberately not in this SDK

Some API surface is intentionally unwrapped, not merely pending:

- **Payment gateways.** A gateway is set up in the SeatLayer dashboard, not through this SDK. Once
  it is set up, `events.replace_event_payment_gateway` assigns it to an event.
- **Realtime seat updates.** Live seat changes reach buyers through the seat map itself. There is
  no server-side live feed; a server reads the current state with `events.retrieve_report()` and
  `inventory.retrieve_availability()`.

Neither of these two (setting up a gateway, a server-side live feed) is part of the public API, so
`request()` does not support them either.

## Frequently asked questions

### What does the SeatLayer API do for a ticketing platform?

SeatLayer gives your Python backend one API for seating charts, live seat holds, booking, box office
sales and season tickets, with official SDKs in Node.js, Python, PHP, Java, Go, Ruby and .NET.
Buyers pick seats on the same SeatLayer map on the web, iOS, Android, Flutter and React Native, and
your server books what they hold with your own order id, so a retried booking never sells a seat
twice. You pay only for sold seats: 100 a month are free, then 10¢ down to 5¢ a seat, with no
subscription, and holds and test mode cost nothing. Its measured results are under Scale evidence
below.

### How much does the SeatLayer API cost?

Building and testing is free: test mode has no time limit, needs no card and uses no credits. Live,
with your own checkout, you pay one credit per confirmed sold seat: the first 100 sold seats each
month are free, then 10¢ down to 5¢ a seat, with no subscription, and purchased credits never
expire. Designing charts, showing the map, holds and releases never use a credit. An event that
sells through SeatLayer's checkout costs $0.50 per ticket instead, and your first 25 tickets are
free.

### How do I book seats from Python?

Create a client with your secret key, read the buyer's hold with `inventory.retrieve_hold` to get
the real seats and prices, take the payment, then call
`inventory.book(event_key, hold_id=..., booking_ref=...)` with your own order id as `booking_ref`.
For phone orders, the box office and comps, `inventory.book_best_available` picks and books the best available seats in one call, with no browser involved. Keep that `booking_ref` for the order: it finds the
booking again in `inventory.list_bookings` and cancels it with `inventory.unbook`.

### How do I stop two buyers taking the same seat?

In the SeatLayer picker, a buyer's seats are held when they go to checkout; with the headless `SeatingChart`, your page calls `hold()`. The hold keeps those seats for that buyer for a set time, which you can change
per event, and every other buyer sees them taken. Your server reads the hold with
`inventory.retrieve_hold`, charges from the prices it returns rather than anything the browser sent,
and books it; `inventory.extend_hold` gives a slow checkout more time without letting the seats go.
If a booking call times out, check `inventory.list_bookings` for that `booking_ref`, or repeat the exact same
booking with the same hold and `booking_ref`: seats already booked under it are not sold again,
though the repeat can return an empty booked list.

### Can I use my own payment provider?

Yes. Nothing in this SDK takes a payment: your server charges the hold's total through the provider
you already use, then books the seats with your order id as `booking_ref`, and SeatLayer never
touches the money. If you would rather SeatLayer run the checkout for an event
(`events.replace_event_buyer_checkout`), buyers pay through one of 14 payment gateways, including
Stripe, PayPal and Square, straight into your own account.

### How do I sell season tickets and renewals through an API?

The season API is in this SDK: `seatlayer.seasons` has all 104 season operations. You create a season
from its dates with `create_season`, the buyer chooses one seat in the browser `SeasonPicker` and
the season hold takes it on every date at once, and your server books it with `book_season_hold`;
for the next season, `create_season_renewal_offers` offers each holder the same seat.
`set_aside_season_block` sets season seats aside on every date before sales open, and with your own
checkout each season seat uses one SDK credit per date, like any other sold seat.

### Is there a Python API for ticket seat maps?

Yes. Buyers pick seats on the SeatLayer seat map in their browser or app, and the `seatlayer`
package lets your Django, FastAPI or Flask backend create events on your seating charts, read what a
buyer holds, book it and sell season tickets. The client is synchronous and uses only the standard
library, so call it from Django views or from plain `def` routes in FastAPI. To verify a webhook,
pass the raw body: `request.body` in Django, `await request.body()` in an `async def` FastAPI
route, `request.get_data()` in Flask.

## Continue your Python integration

- [Follow the Python server SDK guide](https://docs.seatlayer.io/server-sdk/python/)
  for installation, authentication, and the full hold-to-booking flow.
- [Handle errors, retries, and safe booking repeats](https://docs.seatlayer.io/server-sdk/reliability/)
  before connecting a production order flow.
- [Verify SeatLayer webhooks](https://docs.seatlayer.io/server-sdk/webhooks/)
  to react to holds, expiry, and bookings on your server.
- [Browse the SeatLayer server API reference](https://docs.seatlayer.io/server-api/events/)
  for every endpoint behind this SDK.
- [Generate clients from the SeatLayer OpenAPI description](https://docs.seatlayer.io/openapi.json)
  or explore the raw API surface.
- [Point AI coding agents at the SeatLayer docs index](https://docs.seatlayer.io/llms.txt)
  (`llms.txt`) for an agent-readable map of the documentation.
- [Explore every SeatLayer SDK on GitHub](https://github.com/seatlayer)
  across web, mobile, and server.
- [Season ticket API guide](https://seatlayer.io/guides/season-ticket-api/): build a season end to end.
- [Box office](https://seatlayer.io/box-office/): sell at the counter from the same live seats.
- [SDK and API overview](https://seatlayer.io/developers/) and [pricing](https://seatlayer.io/pricing/).

### Other SeatLayer SDKs

| Surface | Package or source |
| --- | --- |
| JavaScript | [`@seatlayer/js`](https://www.npmjs.com/package/@seatlayer/js) |
| React | [`@seatlayer/react`](https://www.npmjs.com/package/@seatlayer/react) |
| Vue | [`@seatlayer/vue`](https://www.npmjs.com/package/@seatlayer/vue) |
| Angular | [`@seatlayer/angular`](https://www.npmjs.com/package/@seatlayer/angular) |
| React Native | [`@seatlayer/react-native`](https://www.npmjs.com/package/@seatlayer/react-native) |
| iOS | [`seatlayer-ios`](https://github.com/seatlayer/seatlayer-ios) |
| Flutter | [`seatlayer`](https://pub.dev/packages/seatlayer) |
| Android | [`seatlayer-android`](https://github.com/seatlayer/seatlayer-android) |
| Node.js (server) | [`@seatlayer/server`](https://www.npmjs.com/package/@seatlayer/server) |
| Python (server) | [`seatlayer`](https://pypi.org/project/seatlayer/) (this package) |
| PHP (server) | [`seatlayer/seatlayer-php`](https://packagist.org/packages/seatlayer/seatlayer-php) |
| Ruby (server) | [`seatlayer`](https://rubygems.org/gems/seatlayer) |
| .NET (server) | [`SeatLayer`](https://www.nuget.org/packages/SeatLayer) |
| Java (server) | [`io.seatlayer:seatlayer-java`](https://central.sonatype.com/artifact/io.seatlayer/seatlayer-java) |
| Go (server) | [`github.com/seatlayer/seatlayer-go`](https://pkg.go.dev/github.com/seatlayer/seatlayer-go) |

## Scale evidence

Benchmarked on public 100,000-, 150,000- and 200,000-seat venue fixtures on 15 September 2026: 200,000 seats chart-ready in 1.95 s, desktop, local production build. For stadium-size on-sales, SeatLayer Enterprise adds a virtual waiting room inside your own page. In a full-scale benchmark on 15 December 2026, 100,000 buyers arrived for one 36,000-seat event within 11 minutes, with zero server errors. Method, fixtures and run files: https://github.com/seatlayer/seatlayer-performance. Live 200,000-seat stadium demo: https://app.seatlayer.io/demo/play/century-stadium-200k.

## Development

```bash
pip install -e ".[dev]"
ruff check src tests && mypy && pytest -q
```

## License

MIT
