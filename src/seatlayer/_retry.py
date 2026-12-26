"""When a call goes out again, and how long it waits first.

Kept apart from the transport so the rules can be read in one place. Every SeatLayer
server SDK follows the same ones.
"""

from __future__ import annotations

import random
import socket
import urllib.error
from typing import Literal

#: What a repeat of the call can do.
#:
#: - ``read``: nothing. A read changes nothing.
#: - ``replay``: nothing. The API answers a known ``Idempotency-Key`` with the first answer.
#: - ``safe``: nothing. The request itself names what it did: a ``booking_ref``, a hold's
#:   own key, the hold to release.
#: - ``once``: it could happen twice, so it is sent again only when the API certainly did
#:   not act on it.
Repeat = Literal["read", "replay", "safe", "once"]

#: The wait before the second try, in seconds. It doubles with every further try.
FIRST_WAIT = 0.5
LONGEST_BACKOFF = 8.0
#: A rate limit that names no wait.
RATE_LIMIT_WAIT = 1.0

#: The longest ``Retry-After`` the client sleeps through on its own, in seconds. A
#: rate-limit window rolls over within a minute. A longer wait goes back to the caller as
#: the error, which carries the number, instead of blocking a request handler for it.
MAX_RATE_LIMIT_WAIT = 60.0
MAX_UNAVAILABLE_WAIT = 10.0

#: The first try of a read gets this long, then a second one goes out with the full time
#: limit. A server that is just starting can keep one request waiting for many seconds
#: while it answers the next one at once.
FIRST_READ_TIMEOUT = 5.0
#: A try with less time than this left is not worth starting.
SHORTEST_TRY = 1.0


class NeverConnected(OSError):
    """The connection could not be opened, so no byte of the request reached the API."""


def is_retryable_status(status: int) -> bool:
    return status == 429 or status == 408 or 500 <= status < 600


def _with_jitter(seconds: float) -> float:
    """Up to a quarter longer, at most a second.

    Clients that failed at the same moment must not come back at the same moment.
    """
    return seconds + random.random() * min(seconds / 4, 1.0)


def _backoff(failures: int) -> float:
    return min(LONGEST_BACKOFF, FIRST_WAIT * float(2 ** (failures - 1)))


def failure_wait(failures: int) -> float:
    """The wait after ``failures`` tries that got no usable answer."""
    return _with_jitter(_backoff(failures))


def answer_wait(status: int, failures: int, retry_after: float | None) -> float | None:
    """The wait after an answer that may be tried again.

    ``None`` when the API asked for more than the client waits.
    """
    own = _backoff(failures)
    if retry_after is None:
        return _with_jitter(max(RATE_LIMIT_WAIT, own) if status == 429 else own)
    if retry_after > (MAX_RATE_LIMIT_WAIT if status == 429 else MAX_UNAVAILABLE_WAIT):
        return None
    return _with_jitter(max(retry_after, own))


def never_sent(failure: BaseException) -> bool:
    """True only when the request certainly never went out. An unknown failure is not that."""
    if isinstance(failure, urllib.error.URLError) and isinstance(failure.reason, OSError):
        failure = failure.reason
    return isinstance(failure, (NeverConnected, ConnectionRefusedError, socket.gaierror))
