"""Guest lists: the people invited to an event and how they choose their seats."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .http import HttpClient, quote
from .resources import _UNSET, _fields, _Unset


class Guests:
    """Guest lists: links, parties, groups and seats, and the tools guests come from.

    Turn an event into a guest-list event with ``who_can_book`` on ``events.create``.
    Guest lists need an event on SeatLayer checkout or a free one.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def _path(self, event_key: str, suffix: str) -> str:
        return f"/v1/events/{quote(event_key)}{suffix}"

    def add_event_guests(
        self,
        event_key: str,
        guests: Sequence[dict[str, Any]],
        send: str | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Add up to 1,000 guests to an event's guest list, or update them.

        The same email or the same reference is the same guest, never a second one. Rows
        that changed nothing come back in ``problems``. Retried safely with one
        Idempotency-Key.

        ``send`` is ``"email"`` or ``"none"``. ``send`` decides whether SeatLayer emails new
        guests their link; left out, the event's own setting decides.

        Each of ``guests`` takes ``name``, ``email``, and optionally ``phone``, ``group``,
        ``seatsAllowed``, ``language``, ``reference``, ``party``, ``partyChooser``,
        ``seats``, ``extra``, ``partner``, ``dates``.
        """
        body = _fields((
            ("guests", guests),
            ("send", send),
        ))
        return self._http.post_with_header_replay(
            self._path(event_key, "/guests"),
            body=body,
            idempotency_key=idempotency_key,
        )

    def list_event_guests(
        self,
        event_key: str,
        status: str | None = None,
        group: str | None = None,
        source: str | None = None,
        party: str | None = None,
        q: str | None = None,
        changed: bool = False,
        given_by_team: bool = False,
        in_party: bool = False,
        back_in_source: str | None = None,
        partner: str | None = None,
        dates_chosen: str | None = None,
        date: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """List an event's guests, one page at a time.

        ``status`` is ``"invited"``, ``"opened"``, ``"chosen"``, ``"cancelled"`` or
        ``"not_chosen"``. ``back_in_source`` is ``"pending"``. ``dates_chosen`` is
        ``"all"``, ``"some"`` or ``"none"``.
        """
        return self._http.get(
            self._path(event_key, "/guests"),
            query={
                "status": status,
                "group": group,
                "source": source,
                "party": party,
                "q": q,
                "changed": 1 if changed else None,
                "givenByTeam": 1 if given_by_team else None,
                "inParty": 1 if in_party else None,
                "backInSource": back_in_source,
                "partner": partner,
                "datesChosen": dates_chosen,
                "date": date,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def retrieve_event_guest(self, event_key: str, guest_id: str) -> Any:
        """Read one guest."""
        return self._http.get(self._path(event_key, f"/guests/{quote(guest_id)}"))

    def update_event_guest(
        self,
        event_key: str,
        guest_id: str,
        name: str | None = None,
        email: str | None = None,
        phone: str | None | _Unset = _UNSET,
        group: str | None | _Unset = _UNSET,
        seats_allowed: int | None | _Unset = _UNSET,
        language: str | None | _Unset = _UNSET,
        extra: dict[str, str | None] | None = None,
        partner: str | None | _Unset = _UNSET,
        dates: Sequence[str] | None | _Unset = _UNSET,
    ) -> Any:
        """Change a guest's details.

        A new email address gives the guest a new link, and the old one stops. Sent once.

        Pass ``None`` to clear a value, or for ``partner`` to take the guest back.
        """
        body = _fields((
            ("name", name),
            ("email", email),
            ("extra", extra),
        ), (
            ("phone", phone),
            ("group", group),
            ("seatsAllowed", seats_allowed),
            ("language", language),
            ("partner", partner),
            ("dates", dates),
        ))
        return self._http.patch(self._path(event_key, f"/guests/{quote(guest_id)}"), body=body)

    def delete_event_guest(self, event_key: str, guest_id: str) -> None:
        """Remove a guest: their seats are freed and their link stops. Sent once."""
        self._http.delete(self._path(event_key, f"/guests/{quote(guest_id)}"))

    def rotate_event_guest_link(self, event_key: str, guest_id: str) -> Any:
        """Give a guest a new link; the old one stops working. Sent once."""
        return self._http.post(self._path(event_key, f"/guests/{quote(guest_id)}/link"))

    def import_event_guests(
        self,
        event_key: str,
        rows: Sequence[dict[str, Any]],
        remove_missing: bool | None = None,
        send: str | None = None,
        dry_run: bool | None = None,
        file_name: str | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Import a guest file's rows, or check them first.

        With ``dry_run`` the answer says what the rows would do, and nothing changes. When
        the answer has ``pending``, send the same rows again with a new key. Retried safely
        with one Idempotency-Key.

        ``send`` is ``"email"`` or ``"none"``. ``send`` decides whether SeatLayer emails new
        guests their link; left out, the event's own setting decides.

        Each of ``rows`` takes ``name``, ``email``, and optionally ``phone``, ``group``,
        ``seatsAllowed``, ``language``, ``reference``, ``party``, ``partyChooser``,
        ``seats``, ``extra``, ``partner``, ``dates``.
        """
        body = _fields((
            ("rows", rows),
            ("removeMissing", remove_missing),
            ("send", send),
            ("dryRun", dry_run),
            ("fileName", file_name),
        ))
        return self._http.post_with_header_replay(
            self._path(event_key, "/guests/import"),
            body=body,
            idempotency_key=idempotency_key,
        )

    def retrieve_event_guest_summary(self, event_key: str) -> Any:
        """Count an event's guests by state, source and group."""
        return self._http.get(self._path(event_key, "/guests/summary"))

    def export_event_guests_csv(self, event_key: str) -> str:
        """Download an event's guest list as CSV."""
        return self._http.get_text(self._path(event_key, "/guests.csv"))

    def retrieve_event_guest_groups(self, event_key: str) -> Any:
        """Read where each guest group may sit."""
        return self._http.get(self._path(event_key, "/guest-groups"))

    def replace_event_guest_groups(self, event_key: str, groups: Sequence[dict[str, Any]]) -> Any:
        """Replace where each guest group may sit.

        A group left out has no rule afterwards. Sent once.

        Each of ``groups`` takes ``group``, ``seatTypes``, ``seatsEach``, and optionally
        ``opensAt``.
        """
        return self._http.put(self._path(event_key, "/guest-groups"), body={"groups": groups})

    def create_event_guest_party(
        self,
        event_key: str,
        guest_ids: Sequence[str],
        chooser_id: str,
    ) -> Any:
        """Make a party of guests who choose together. Sent once."""
        return self._http.post(
            self._path(event_key, "/parties"),
            body={"guestIds": guest_ids, "chooserId": chooser_id},
        )

    def update_event_guest_party(self, event_key: str, party_id: str, chooser_id: str) -> Any:
        """Let another person in a party choose. Sent once."""
        return self._http.patch(
            self._path(event_key, f"/parties/{quote(party_id)}"),
            body={"chooserId": chooser_id},
        )

    def delete_event_guest_party(self, event_key: str, party_id: str) -> None:
        """End a party; each person then chooses alone. Sent once."""
        self._http.delete(self._path(event_key, f"/parties/{quote(party_id)}"))

    def delete_event_guest_party_member(self, event_key: str, party_id: str, guest_id: str) -> None:
        """Take a guest out of a party. Sent once."""
        self._http.delete(
            self._path(event_key, f"/parties/{quote(party_id)}/members/{quote(guest_id)}"),
        )

    def send_event_guest_links(
        self,
        event_key: str,
        guest_ids: Sequence[str] | None = None,
        filter: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Email guests their links now.

        Name the guests by id or by filter. A send bigger than the daily email allowance
        goes out over the next days. Retried safely with one Idempotency-Key.

        ``filter`` takes ``status``, ``group``, ``source``, ``party``, ``q``, ``changed``,
        ``givenByTeam``, ``inParty``, ``backInSource``, ``partner``; ``changed``,
        ``givenByTeam`` and ``inParty`` are ``1``.
        """
        body = _fields((
            ("guestIds", guest_ids),
            ("filter", filter),
        ))
        return self._http.post_with_header_replay(
            self._path(event_key, "/guests/send"),
            body=body,
            idempotency_key=idempotency_key,
        )

    def remind_event_guests(
        self,
        event_key: str,
        guest_ids: Sequence[str] | None = None,
        filter: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Remind guests who have not chosen.

        A guest gets at most one reminder a week. Retried safely with one Idempotency-Key.

        ``filter`` takes ``status``, ``group``, ``source``, ``party``, ``q``, ``changed``,
        ``givenByTeam``, ``inParty``, ``backInSource``, ``partner``; ``changed``,
        ``givenByTeam`` and ``inParty`` are ``1``.
        """
        body = _fields((
            ("guestIds", guest_ids),
            ("filter", filter),
        ))
        return self._http.post_with_header_replay(
            self._path(event_key, "/guests/reminders"),
            body=body,
            idempotency_key=idempotency_key,
        )

    def release_event_guest_seats(self, event_key: str, guest_id: str) -> Any:
        """Free a guest's seats, so they choose again. Sent once."""
        return self._http.post(self._path(event_key, f"/guests/{quote(guest_id)}/release"))

    def replace_event_guest_seats(self, event_key: str, guest_id: str, seats: Sequence[str]) -> Any:
        """Move a guest to other seats in one step. Sent once."""
        return self._http.post(
            self._path(event_key, f"/guests/{quote(guest_id)}/move"),
            body={"seats": seats},
        )

    def give_event_guest_seats(self, event_key: str, guest_id: str, seats: Sequence[str]) -> Any:
        """Give one guest these seats. Seats the guest already has are kept. Sent once."""
        return self._http.post(
            self._path(event_key, f"/guests/{quote(guest_id)}/seats"),
            body={"seats": seats},
        )

    def give_event_guests_best_seats(
        self,
        event_key: str,
        guest_ids: Sequence[str] | None = None,
        filter: dict[str, Any] | None = None,
        cursor: str | None = None,
    ) -> Any:
        """Give the best free seats to guests who have none.

        One call works through 50 guests at most. While ``next`` is not null, call again
        with it as ``cursor``. Sent once.

        ``filter`` takes ``status``, ``group``, ``source``, ``party``, ``q``, ``changed``,
        ``givenByTeam``, ``inParty``, ``backInSource``, ``partner``; ``changed``,
        ``givenByTeam`` and ``inParty`` are ``1``.
        """
        body = _fields((
            ("guestIds", guest_ids),
            ("filter", filter),
            ("cursor", cursor),
        ))
        return self._http.post(self._path(event_key, "/guests/seat"), body=body)

    def give_event_guests_to_partner(
        self,
        event_key: str,
        guest_ids: Sequence[str],
        partner: str | None,
        dry_run: bool | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        """Give guests to a partner, or take them back.

        A guest in a party brings the whole party. With ``dry_run`` nothing changes. Retried
        safely with one Idempotency-Key.

        Pass ``None`` for ``partner`` to take the guests back.
        """
        body = _fields((
            ("guestIds", guest_ids),
            ("dryRun", dry_run),
        ), (
            ("partner", partner),
        ))
        return self._http.post_with_header_replay(
            self._path(event_key, "/guests/partner"),
            body=body,
            idempotency_key=idempotency_key,
        )

    def list_event_guest_history(self, event_key: str, guest_id: str) -> Any:
        """List what happened to a guest, and who did it."""
        return self._http.get(self._path(event_key, f"/guests/{quote(guest_id)}/history"))

    def list_event_guest_sources(self, event_key: str) -> Any:
        """List where an event's guests come from."""
        return self._http.get(self._path(event_key, "/guest-sources"))

    def create_event_guest_source(self, event_key: str, kind: str, check: str | None = None) -> Any:
        """Make a hook address another tool sends guests to.

        The secret is returned once. Sent once.

        ``kind`` is ``"hook"``. ``check`` is ``"signature"``, ``"token"`` or ``"secret"``.
        """
        body = _fields((
            ("kind", kind),
            ("check", check),
        ))
        return self._http.post(self._path(event_key, "/guest-sources"), body=body)

    def update_event_guest_source(
        self,
        event_key: str,
        source_id: str,
        state: str | None = None,
        check: str | None = None,
        mapping: dict[str, Any] | None = None,
    ) -> Any:
        """Pause or resume a source, change how its calls are checked, or match its fields.

        Sent once.

        ``state`` is ``"active"`` or ``"paused"``. ``check`` is ``"signature"``, ``"token"``
        or ``"secret"``.

        ``mapping`` takes ``email``, and optionally ``reference``, ``name``, ``firstName``,
        ``lastName``, ``group``, ``language``, ``seatsAllowed``, ``extra``, ``cancel``.
        """
        body = _fields((
            ("state", state),
            ("check", check),
            ("mapping", mapping),
        ))
        return self._http.patch(
            self._path(event_key, f"/guest-sources/{quote(source_id)}"),
            body=body,
        )

    def delete_event_guest_source(self, event_key: str, source_id: str) -> Any:
        """Stop a source for good; its guests stay on the list. Sent once."""
        return self._http.delete(self._path(event_key, f"/guest-sources/{quote(source_id)}"))

    def retrieve_event_guest_source_sample(self, event_key: str, source_id: str) -> Any:
        """Read the first message a tool sent, to match its fields."""
        return self._http.get(self._path(event_key, f"/guest-sources/{quote(source_id)}/sample"))

    def rotate_event_guest_source_hook(self, event_key: str, source_id: str) -> Any:
        """Give a hook address a new address and secret. The secret is returned once. Sent once."""
        return self._http.post(
            self._path(event_key, f"/guest-sources/{quote(source_id)}/rotate-hook"),
        )

    def list_guest_events(
        self,
        event: str | None = None,
        event_key: str | None = None,
        limit: int | None = None,
    ) -> Any:
        """List recent guest changes, as webhooks send them.

        ``event`` is ``"guest.added"``, ``"guest.seat_chosen"``, ``"guest.seat_changed"``,
        ``"guest.released"`` or ``"guest.removed"``.
        """
        return self._http.get(
            "/v1/guest-events",
            query={"event": event, "eventKey": event_key, "limit": limit},
        )
