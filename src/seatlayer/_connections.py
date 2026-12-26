"""Kept-open connections for ``urllib``.

``urllib`` opens a new TLS connection for every request, which costs a server that
reads a few things per page more time than the reads themselves. These handlers
keep the connection open between requests and ask for compressed answers. They leave
everything else to ``urllib``: proxies, redirects, certificates.
"""

from __future__ import annotations

import gzip
import http.client
import io
import os
import threading
import time
import urllib.request
import urllib.response
from collections.abc import Callable
from typing import Any

from ._retry import NeverConnected

#: An idle connection older than this is closed instead of used. Firewalls and NATs
#: drop idle ones silently, and the request on it would then hang until its timeout.
MAX_IDLE_SECONDS = 60.0
#: Idle connections kept per host. Threads that need more open their own.
MAX_IDLE_CONNECTIONS = 10
#: Opening a connection takes well under a second; one that takes this long will not open.
CONNECT_TIMEOUT = 10.0

_Key = tuple[Any, ...]


class Request(urllib.request.Request):
    """A request that says whether it may use a connection that was used before.

    The server can close an idle connection just as a request goes out on it, and the
    client then cannot tell whether that request was carried out. Only a request that is
    safe to send again may take that chance; any other gets a new connection.
    """

    reuse_connection = False


class ConnectionPool:
    """Idle connections, shared by every thread that uses the client."""

    def __init__(self) -> None:
        self._idle: dict[_Key, list[tuple[float, http.client.HTTPConnection]]] = {}
        self._lock = threading.Lock()
        self._pid = os.getpid()

    def take(self, key: _Key) -> http.client.HTTPConnection | None:
        with self._lock:
            if self._pid != os.getpid():
                # A forked worker must not write to its parent's connections.
                self._idle = {}
                self._pid = os.getpid()
            idle = self._idle.get(key, [])
            while idle:
                since, connection = idle.pop()
                if time.monotonic() - since <= MAX_IDLE_SECONDS:
                    return connection
                connection.close()
        return None

    def give(self, key: _Key, connection: http.client.HTTPConnection) -> None:
        with self._lock:
            idle = self._idle.setdefault(key, [])
            if self._pid == os.getpid() and len(idle) < MAX_IDLE_CONNECTIONS:
                idle.append((time.monotonic(), connection))
                return
        connection.close()

    def close(self) -> None:
        with self._lock:
            idle, self._idle = self._idle, {}
        for connections in idle.values():
            for _, connection in connections:
                connection.close()


class _PooledConnection:
    """What ``urllib`` drives as a one-request connection, backed by the pool."""

    #: ``urllib`` closes the socket it finds here after every answer; there is none to find.
    sock = None

    def __init__(
        self,
        pool: ConnectionPool,
        connection_class: Callable[..., http.client.HTTPConnection],
        reuse: bool,
        host: str,
        **options: Any,
    ) -> None:
        self._pool = pool
        self._reuse = reuse
        self._connection_class = connection_class
        self._host = host
        self._options = options
        # The time limit of the whole exchange, not of each wait for the next bytes.
        self._deadline = time.monotonic() + float(options.pop("timeout"))
        self._key: _Key = (connection_class, host)
        self._tunnel: tuple[str, dict[str, str]] | None = None
        self._debug_level = 0

    def set_debuglevel(self, level: int) -> None:
        self._debug_level = level

    def set_tunnel(self, host: str, port: int | None = None,
                   headers: dict[str, str] | None = None) -> None:
        self._tunnel = (host, headers or {})
        self._key += (host,)

    def request(self, method: str, url: str, body: Any = None,
                headers: dict[str, str] | None = None, **options: Any) -> None:
        # Sent from `getresponse`, which is where a dead connection shows itself.
        sent = {**(headers or {}), "Connection": "keep-alive", "Accept-Encoding": "gzip"}
        self._send = (method, url, body, sent, options)

    def getresponse(self) -> Any:
        idle = self._pool.take(self._key) if self._reuse else None
        if idle is not None:
            try:
                return self._exchange(idle)
            except (TimeoutError, http.client.IncompleteRead):
                raise
            except (http.client.HTTPException, OSError):
                # The server had closed it while it was idle. Ask again on a new one.
                pass
        connection = self._connection_class(
            self._host, timeout=min(self._time_left(), CONNECT_TIMEOUT), **self._options
        )
        connection.set_debuglevel(self._debug_level)
        if self._tunnel is not None:
            connection.set_tunnel(self._tunnel[0], headers=self._tunnel[1])
        try:
            connection.connect()
        except OSError as cause:
            connection.close()
            raise NeverConnected(str(cause)) from cause
        return self._exchange(connection)

    def _time_left(self) -> float:
        left = self._deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("timed out")
        return left

    def _read(self, connection: http.client.HTTPConnection,
              response: http.client.HTTPResponse) -> bytes:
        """The whole answer, within the time limit even when it arrives drop by drop."""
        chunks = []
        while True:
            left = self._time_left()
            if connection.sock is not None:
                connection.sock.settimeout(left)
            chunk = response.read1(65536)
            if not chunk:
                break
            chunks.append(chunk)
        content = b"".join(chunks)
        if response.length:
            raise http.client.IncompleteRead(content, response.length)
        # Nothing is left to read. This tells the connection that it is free again.
        response.read()
        return content

    def _exchange(self, connection: http.client.HTTPConnection) -> Any:
        method, url, body, headers, options = self._send
        try:
            if connection.sock is not None:
                connection.sock.settimeout(self._time_left())
            connection.request(method, url, body, headers, **options)
            response = connection.getresponse()
            keep = not response.will_close
            try:
                # Read to the end here: a connection is free for the next request only then.
                content = self._read(connection, response)
                if response.headers.get("Content-Encoding") == "gzip":
                    content = gzip.decompress(content)
            except http.client.IncompleteRead:
                # A cut error answer still has its status, which says more than the cut does.
                if response.status < 400:
                    raise
                content, keep = b"", False
        except BaseException:
            connection.close()
            raise
        if not keep:
            connection.close()
        else:
            self._pool.give(self._key, connection)
        answer: Any = urllib.response.addinfourl(
            io.BytesIO(content), response.headers, url, response.status
        )
        answer.reason = response.reason
        return answer

    def close(self) -> None:
        """Nothing to do: `_exchange` closes or keeps the real connection."""


class _HTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, pool: ConnectionPool) -> None:
        super().__init__()
        self._pool = pool

    def do_open(self, http_class: Any, req: Any, **options: Any) -> Any:
        return super().do_open(_pooled(self._pool, http_class, req), req, **options)


class _HTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, pool: ConnectionPool) -> None:
        super().__init__()
        self._pool = pool

    def do_open(self, http_class: Any, req: Any, **options: Any) -> Any:
        return super().do_open(_pooled(self._pool, http_class, req), req, **options)


def _pooled(pool: ConnectionPool, http_class: Any, req: Any) -> Any:
    reuse = bool(getattr(req, "reuse_connection", False))

    def connect(host: str, **options: Any) -> _PooledConnection:
        return _PooledConnection(pool, http_class, reuse, host, **options)

    return connect


def build_opener(pool: ConnectionPool) -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_HTTPHandler(pool), _HTTPSHandler(pool))
