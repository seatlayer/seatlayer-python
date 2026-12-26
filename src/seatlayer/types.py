"""Public wire-contract types shared by the server SDK resources."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

WebhookEventName = Literal[
    "seat.booked",
    "seat.released",
    "seat.blocked",
    "hold.expired",
    "hold.created",
    "hold.extended",
    "event.created",
    "event.soldout",
    "object.resale.listed",
    "object.resale.unlisted",
    "object.resale.sold",
    "customer.created",
    "customer.email_changed",
    "customer.email_news_removed",
    "order.paid",
    "order.refunded",
    "order.cancelled",
    "season.ticket.transfer_sent",
    "season.ticket.transferred",
    "season.ticket.transfer_cancelled",
    "season.ticket.issued",
    "season.ticket.voided",
    "season.structure.activated",
    "season.structure.closed",
    "season.structure.archived",
    "season.plan.published",
    "season.plan.superseded",
    "season.sales.opened",
    "season.sales.paused",
    "season.sales.ended",
    "season.hold.committed",
    "season.hold.released",
    "season.hold.expired",
    "season.booking.confirmed",
    "season.booking.cancelled",
    "season.booking.emergency_requested",
    "season.occurrence.returned",
    "season.occurrence.reclaimed",
    "season.renewal.offered",
    "season.renewal.intent_received",
    "season.renewal.renewed",
    "season.renewal.declined",
    "season.renewal.lapsed",
    "season.renewal.released",
    "season.operation.partial_terminal",
    "season.amendment.applied",
    "season.performance.added",
    "season.performance.removed",
    "season.performance.past",
    "season.performance.postponed",
    "season.performance.cancelled",
    "season.performance.rescheduled",
    "season.bulk_action.completed",
    "season.block.ready",
    "season.block.released",
    "season.order.paid",
    "season.order.refunded",
    "series.created",
    "series.dates_added",
    "guest.added",
    "guest.seat_chosen",
    "guest.seat_changed",
    "guest.released",
    "guest.removed",
    "ticket.checked_in",
]

ManageCapability = Literal[
    "event:view",
    "event:block",
    "event:categories:manage",
    "event:tables:manage",
    "event:cancel",
    "event:reports",
    "event:channels:view",
    "event:channels:manage",
    "event:orders:read",
    "event:refund",
    "event:tickets:send",
    "event:door:view",
    "event:door:checkin",
    "event:boxoffice",
]

TicketReleaseAction = Literal["buy", "apply", "invoice"]


class ChannelPriceOverride(TypedDict):
    """A sales channel's own price for one ticket type."""

    categoryKey: str
    tierId: str | None
    price: float


class _DiscountCodeTicketTypeOptional(TypedDict, total=False):
    tierId: str | None


class DiscountCodeTicketType(_DiscountCodeTicketTypeOptional):
    """A ticket type a discount code works for; without ``tierId``, every tier of the category."""

    categoryKey: str


class TemplateInstantiateRequest(TypedDict, total=False):
    name: str
    workspaceId: str
    editedDoc: dict[str, Any]
    version: int
    sha256: str


class _TicketReleaseOptional(TypedDict, total=False):
    consumed: int
    remaining: int | None


class TicketRelease(_TicketReleaseOptional):
    id: str
    position: int
    name: str
    categoryKey: str | None
    price: float
    previousPrice: float | None
    quota: int | None
    startsAt: int | None
    endsAt: int | None
    action: TicketReleaseAction
    actionUrl: str | None
    soldOutAt: int | None


class _TicketReleaseReplaceOptional(TypedDict, total=False):
    id: str | None
    categoryKey: str | None
    previousPrice: float | None
    quota: int | None
    startsAt: int | None
    endsAt: int | None
    action: TicketReleaseAction
    actionUrl: str | None


class TicketReleaseReplaceInput(_TicketReleaseReplaceOptional):
    name: str
    price: float


class TicketReleaseList(TypedDict):
    releases: list[TicketRelease]


class EventConfigurationRef(TypedDict):
    """Exact immutable Event configuration version."""

    id: str
    version: int


EventConfigurationBindingAudit = TypedDict(
    "EventConfigurationBindingAudit",
    {
        "id": str,
        "from": EventConfigurationRef | None,
        "to": EventConfigurationRef | None,
        "revision": int,
        "actor": str,
        "createdAt": int,
    },
)


class EventConfigurationBinding(TypedDict):
    """Current exact binding and its complete audit history."""

    configuration: EventConfigurationRef | None
    revision: int
    changedBy: str | None
    changedAt: int | None
    audit: list[EventConfigurationBindingAudit]


class InventoryItemSuite(TypedDict):
    id: str
    name: str


class _InventoryItemOptional(TypedDict, total=False):
    quantity: int
    bookingMode: Literal["individual", "whole", "variable"]
    capacity: int
    minOccupancy: int
    maxOccupancy: int
    channelId: str | None
    accessSource: Literal["public", "promoter", "partner", "hosted_link", "staff_override"]
    releaseId: str | None
    channelPricingVersion: int | None
    suite: InventoryItemSuite


class InventoryItem(_InventoryItemOptional):
    label: str
    objectId: str
    objectType: Literal["seat", "booth", "ga", "table"]
    categoryKey: str
    tierId: str | None
    unitPrice: float
    currency: str


class _HoldInspectionOptional(TypedDict, total=False):
    accessSessionId: str | None
    accessSource: Literal["public", "promoter", "partner", "hosted_link", "staff_override"]
    buyerRef: str | None
    partnerRef: str | None


class HoldInspection(_HoldInspectionOptional):
    holdId: str
    status: Literal["active", "booked", "released", "expired"]
    expiresAt: int
    bookingRef: str | None
    eventKey: str | None
    mode: Literal["live", "test"]
    externalRef: str | None
    workspaceId: str | None
    items: list[InventoryItem]


class WebhookLastAnswer(TypedDict):
    status: int
    at: int


class WebhookSubscription(TypedDict):
    id: str
    url: str
    events: list[WebhookEventName]
    disabled: bool
    lastStatus: str | None
    lastAt: int | None
    createdAt: int
    mode: Literal["live", "test"] | None
    environment: str | None
    uptime7d: float | None
    status: Literal["active", "pending", "auto_paused", "paused"]
    verifiedAt: int | None
    pausedAt: int | None
    failingSince: int | None
    failedTries: int
    lastAnswer: WebhookLastAnswer | None


class WebhookList(TypedDict):
    subs: list[WebhookSubscription]


class _WebhookTestResultOptional(TypedDict, total=False):
    responseBody: str | None
    errorMessage: str


class WebhookTestResult(_WebhookTestResultOptional):
    status: int
    ok: bool
    event: str


class _WebhookTested(TypedDict, total=False):
    test: WebhookTestResult


class WebhookCreateEnvelope(_WebhookTested):
    sub: WebhookSubscription
    secret: str


class WebhookEnvelope(_WebhookTested):
    sub: WebhookSubscription


class WebhookTestEnvelope(TypedDict):
    sub: WebhookSubscription
    test: WebhookTestResult


class WebhookDelivery(TypedDict):
    id: str
    at: int
    event: WebhookEventName | Literal["ping"]
    ref: str | None
    status: int
    attempt: int
    maxAttempts: int
    willRetry: bool
    occurrenceId: str | None
    payload: Any | None
    responseBody: str | None
    errorMessage: str | None


class _WebhookDeliveryPageOptional(TypedDict, total=False):
    nextBefore: int


class WebhookDeliveryPage(_WebhookDeliveryPageOptional):
    deliveries: list[WebhookDelivery]


class ManageSession(TypedDict):
    id: str
    token: str
    expiresAt: int
    eventKey: str
    allowedOrigin: str
    capabilities: list[ManageCapability]


class _DesignerOwnIdOptional(TypedDict, total=False):
    name: str


class DesignerOwnIdInput(_DesignerOwnIdOptional):
    """A workspace or chart named by your own id; it is made when there is none yet."""

    externalRef: str


class DesignerPersonInput(TypedDict):
    """Who a Designer session is for, by your own id."""

    externalRef: str


class DesignerSafeModeOptionsInput(TypedDict, total=False):
    allowDeletingObjects: bool
    allowEditingAreaCapacity: bool


class DesignerSafeModeOptions(TypedDict):
    allowDeletingObjects: bool
    allowEditingAreaCapacity: bool


class DesignerSession(TypedDict):
    id: str
    token: str
    workspaceId: str
    chartId: str
    allowedOrigin: str
    authority: Literal["read-only", "edit", "publish"]
    canEdit: bool
    canPublish: bool
    mode: Literal["normal", "safe"]
    safeModeOptions: DesignerSafeModeOptions
    featurePolicy: dict[str, Any]
    expiresAt: int
    designerUrl: str


class DesignerSessionEnvelope(TypedDict):
    session: DesignerSession


AccessLinkState = Literal["active", "revoked", "rotated"]
AccessLinkStatus = Literal["active", "revoked", "rotated", "expired", "exhausted"]


class AccessLink(TypedDict):
    id: str
    channelId: str
    label: str | None
    includePublic: bool
    expiresAt: int
    maxRedemptions: int
    redemptions: int
    maxQuantity: int
    sessionTtlSeconds: int
    state: AccessLinkState
    status: AccessLinkStatus
    createdAt: int
    createdBy: str | None
    revokedAt: int | None
    lastRedeemedAt: int | None
    rotatedFrom: str | None
    rotatedTo: str | None


class AccessLinkListItem(AccessLink):
    activeSessions: int


class AccessLinkList(TypedDict):
    links: list[AccessLinkListItem]


class _AccessLinkRevealOptional(TypedDict, total=False):
    previous: AccessLink
    endedSessions: int


class AccessLinkReveal(_AccessLinkRevealOptional):
    link: AccessLink
    url: str
    capability: str
    revealedOnce: Literal[True]


class AccessLinkRevokeResult(TypedDict):
    ok: Literal[True]
    link: AccessLink
    endedSessions: int


class EventLogEntry(TypedDict):
    id: int
    at: int
    action: str
    labels: list[str]
    ref: str | None


class EventLogPage(TypedDict):
    entries: list[EventLogEntry]
    nextBefore: int | None


class SeasonSeatSelection(TypedDict, total=False):
    """Seats kept for single tickets, or released: sections, categories or seats."""

    sectionIds: list[str]
    categoryKeys: list[str]
    labels: list[str]


class SeasonBlockReleaseScope(TypedDict, total=False):
    """What a release covers: exactly one of ``all=True``, ``sectionIds``, ``categoryKeys`` or ``labels``."""

    all: Literal[True]
    sectionIds: list[str]
    categoryKeys: list[str]
    labels: list[str]


class SeasonDateLeavePending(TypedDict):
    """The ``202`` a season-seats season's date cancel or past date answers while the date leaves every season seat.

    It finishes by itself: send the same request again after ``Retry-After`` to read how it ended.
    Check for it with :func:`seatlayer.is_season_date_leave_pending`.
    """

    state: Literal["finishing"]
    code: Literal["block_date_leave_pending"]
    retryable: Literal[True]
    eventKey: str
    shardsLeft: list[int]
    shardCount: int
    message: str
