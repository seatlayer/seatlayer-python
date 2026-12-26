"""The SeatLayer client.

Secret-key only. This package must never run anywhere a ticket buyer can reach it —
browser surfaces get short-lived scoped tokens minted via ``sessions``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .guests import Guests
from .http import DEFAULT_BASE_URL, DEFAULT_MAX_RETRIES, DEFAULT_TIMEOUT, HttpClient
from .resources import (
    Channels,
    Charts,
    Customers,
    Events,
    EventSeries,
    Holders,
    Inventory,
    Orders,
    PerformanceGroups,
    Seasons,
    Sessions,
    Templates,
    Webhooks,
    Workspaces,
)


class SeatLayer:
    def __init__(
        self,
        secret_key: str,
        base_url: str = DEFAULT_BASE_URL,
        max_retries: int = DEFAULT_MAX_RETRIES,
        timeout: float = DEFAULT_TIMEOUT,
        transport: Callable[..., Any] | None = None,
        total_timeout: float | None = None,
    ) -> None:
        """Create a client.

        ``max_retries`` is the most times one call is sent, the first included; ``1`` turns
        repeats off. ``timeout`` is the limit of one try in seconds; the first try of a read
        gets at most 5. ``total_timeout`` is the limit of the whole call, with every try and
        wait: 60 seconds, or ``timeout`` when that is longer. Only the wait a 429 asks for
        may go past that default; a limit you set is never passed.
        """
        self._http = HttpClient(
            secret_key=secret_key,
            base_url=base_url,
            max_retries=max_retries,
            timeout=timeout,
            transport=transport,
            total_timeout=total_timeout,
        )
        #: ``"test"`` or ``"live"``, derived from the key prefix.
        self.mode = self._http.mode

        self.charts = Charts(self._http)
        self.templates = Templates(self._http)
        self.events = Events(self._http)
        self.inventory = Inventory(self._http)
        self.performance_groups = PerformanceGroups(self._http)
        self.seasons = Seasons(self._http)
        self.holders = Holders(self._http)
        self.customers = Customers(self._http)
        self.guests = Guests(self._http)
        self.orders = Orders(self._http)
        self.event_series = EventSeries(self._http)
        self.channels = Channels(self._http)
        self.sessions = Sessions(self._http)
        self.webhooks = Webhooks(self._http)
        self.workspaces = Workspaces(self._http)

    def ready(self, deep: bool = False) -> Any:
        """Dependency-aware readiness probe. ``deep=True`` also checks the services behind it."""
        return self._http.get("/health/ready", query={"deep": 1 if deep else None})

    def retrieve_me(self) -> Any:
        """Check the secret key and read the organization, mode and scopes it belongs to."""
        return self._http.get("/v1/me")

    def close(self) -> None:
        """Close the connections kept open between requests.

        Optional: they also close on their own when the client is no longer used.
        """
        self._http.close()

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        """Escape hatch for surface this SDK does not wrap yet.

        Reads retain transient retries. Raw mutations are deliberately
        single-attempt because their replay contract is unknown to the SDK.
        """
        return self._http.request(method, path, **kwargs)
