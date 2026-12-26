"""The transport against a real socket: cut answers, waits, and kept-open connections."""

from __future__ import annotations

import gzip
import io
import re
import socket
import threading
import urllib.error
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

import seatlayer
import seatlayer.http as transport
from seatlayer import (
    SeatLayer,
    SeatLayerConflictError,
    SeatLayerConnectionError,
    SeatLayerError,
    SeatLayerRateLimitError,
)

OK = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 13\r\n\r\n{\"events\":[]}"
CUT = b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n{\"events\":"
CUT_CONFLICT = b"HTTP/1.1 409 Conflict\r\nContent-Length: 100\r\n\r\n{\"error\":"


class Server:
    """Answers with ``answer(connection, request)``; ``None`` drops the connection."""

    def __init__(self, answer: Callable[[int, int], bytes | None]) -> None:
        self.answer = answer
        #: ``(connection number, "METHOD path")`` for every request that arrived.
        self.requests: list[tuple[int, str]] = []
        self._socket = socket.create_server(("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{self._socket.getsockname()[1]}"
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        number = 0
        while True:
            try:
                connection, _ = self._socket.accept()
            except OSError:
                return
            number += 1
            threading.Thread(target=self._serve, args=(connection, number), daemon=True).start()

    def _serve(self, connection: socket.socket, number: int) -> None:
        with connection, connection.makefile("rb") as stream:
            while line := stream.readline():
                length = 0
                while header := stream.readline().strip().lower():
                    if header.startswith(b"content-length:"):
                        length = int(header.split(b":")[1])
                stream.read(length)
                self.requests.append((number, line.decode().rsplit(" ", 1)[0]))
                answer = self.answer(number, len(self.requests))
                if answer is None:
                    return
                connection.sendall(answer)
                if answer in (CUT, CUT_CONFLICT):
                    return

    def close(self) -> None:
        self._socket.close()


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., tuple[SeatLayer, Server]]]:
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    servers: list[tuple[SeatLayer, Server]] = []

    def start(answer: Callable[[int, int], bytes | None]) -> tuple[SeatLayer, Server]:
        server = Server(answer)
        servers.append((SeatLayer("sk_test_abc", base_url=server.url), server))
        return servers[-1]

    yield start
    for sdk, server in servers:
        sdk.close()
        server.close()


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Runs every wait at once and records how long each one would have been."""
    recorded: list[float] = []
    monkeypatch.setattr(transport.time, "sleep", recorded.append)
    return recorded


def answering(*answers: tuple[int, dict[str, str]]) -> tuple[SeatLayer, list[Any]]:
    queue = list(answers)
    sent: list[Any] = []

    def send(request: Any, timeout: float) -> Any:
        sent.append(request)
        status, headers = queue.pop(0)
        if status >= 400:
            raise urllib.error.HTTPError(
                request.full_url, status, "error", headers, io.BytesIO(b"{}")  # type: ignore[arg-type]
            )
        response: Any = io.BytesIO(b'{"events":[]}')
        response.status = status
        return response

    return SeatLayer("sk_test_abc", transport=send), sent


class TestCutAnswers:
    def test_a_read_is_retried(self, serve: Any, waits: list[float]) -> None:
        sdk, server = serve(lambda connection, count: CUT if count == 1 else OK)
        assert sdk.events.list() == {"events": []}
        assert len(server.requests) == 2

    def test_a_mutation_is_a_connection_error_and_sent_once(self, serve: Any) -> None:
        sdk, server = serve(lambda connection, count: CUT)
        with pytest.raises(SeatLayerConnectionError):
            sdk.events.close("gala")
        assert server.requests == [(1, "POST /v1/events/gala/close")]

    def test_a_cut_error_keeps_its_status(self, serve: Any) -> None:
        sdk, _ = serve(lambda connection, count: CUT_CONFLICT)
        with pytest.raises(SeatLayerConflictError):
            sdk.events.close("gala")

    def test_a_success_that_is_not_json(self, serve: Any) -> None:
        sdk, _ = serve(lambda *_: b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\n<html>")
        with pytest.raises(SeatLayerConnectionError, match="not JSON"):
            sdk.events.close("gala")


def test_reads_a_compressed_answer(serve: Any) -> None:
    body = gzip.compress('{"name":"Zürich"}'.encode())
    head = f"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: {len(body)}\r\n\r\n"
    sdk, _ = serve(lambda *_: head.encode() + body)
    assert sdk.ready() == {"name": "Zürich"}


class TestKeptOpenConnections:
    def test_reads_share_one_connection(self, serve: Any) -> None:
        sdk, server = serve(lambda *_: OK)
        for _ in range(3):
            sdk.events.list()
        assert [connection for connection, _ in server.requests] == [1, 1, 1]

    def test_a_read_on_a_connection_the_server_closed_asks_again(
        self, serve: Any, waits: list[float]
    ) -> None:
        sdk, server = serve(lambda connection, count: None if count == 2 else OK)
        sdk.events.list()
        assert sdk.events.list() == {"events": []}
        assert [connection for connection, _ in server.requests] == [1, 1, 2]
        assert waits == []

    def test_a_mutation_never_goes_out_on_a_used_connection(self, serve: Any) -> None:
        sdk, server = serve(lambda *_: OK)
        sdk.events.list()
        sdk.events.close("gala")
        sdk.events.delete("gala")
        assert [connection for connection, _ in server.requests] == [1, 2, 3]

    def test_threads_do_not_share_a_connection_in_use(self, serve: Any) -> None:
        together = threading.Barrier(4)

        def answer(connection: int, count: int) -> bytes:
            together.wait(timeout=5)
            return OK

        sdk, server = serve(answer)
        results: list[Any] = []
        threads = [
            threading.Thread(target=lambda: results.append(sdk.events.list())) for _ in range(4)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert results == [{"events": []}] * 4
        assert sorted(connection for connection, _ in server.requests) == [1, 2, 3, 4]


class TestRetryAfter:
    def test_waits_what_a_503_asks_for(self, waits: list[float]) -> None:
        sdk, sent = answering((503, {"Retry-After": "5"}), (200, {}))
        sdk.events.list()
        assert len(waits) == 1
        assert 5.0 <= waits[0] <= 6.0
        assert len(sent) == 2

    def test_gives_a_long_503_wait_back_at_once(self, waits: list[float]) -> None:
        sdk, sent = answering((503, {"Retry-After": "600"}))
        with pytest.raises(SeatLayerError):
            sdk.events.list()
        assert waits == []
        assert len(sent) == 1

    def test_waits_up_to_a_minute_for_a_rate_limit(self, waits: list[float]) -> None:
        sdk, _ = answering((429, {"Retry-After": "60"}), (200, {}))
        sdk.events.list()
        assert len(waits) == 1
        assert 60.0 <= waits[0] <= 61.0

        sdk, sent = answering((429, {"Retry-After": "3600"}))
        with pytest.raises(SeatLayerRateLimitError) as caught:
            sdk.events.list()
        assert caught.value.retry_after_seconds == 3600.0
        assert len(sent) == 1


def test_an_idempotency_key_ending_in_a_line_break_is_refused() -> None:
    sdk, sent = answering()
    with pytest.raises(ValueError, match="Invalid Idempotency-Key"):
        sdk.events.create("c_1", idempotency_key="order-1\n")
    assert sent == []


def test_the_user_agent_carries_the_package_version() -> None:
    sdk, sent = answering((200, {}))
    sdk.ready()
    project = (Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    version = re.search(r'^version = "(.+)"$', project, re.MULTILINE)
    assert version is not None
    assert seatlayer.__version__ == version.group(1)
    assert sent[0].get_header("User-agent") == f"seatlayer-python/{version.group(1)}"
