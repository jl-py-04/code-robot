"""Bounded ingress for one Code Robot UI worker; no source logging."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from ipaddress import ip_address
from time import monotonic

from starlette.types import ASGIApp, Message, Receive, Scope, Send

CLIENT_HEADER = b"x-code-robot-client-ip"
MAX_CLIENTS = 2_048
CLIENT_IDLE_SECONDS = 600.0

MAX_HTTP = 128
MAX_HTTP_PER_IP = 64
MAX_UPLOADS = 2
UPLOAD_TIMEOUT_SECONDS = 30.0

MAX_SOCKETS = 16
MAX_SOCKETS_PER_IP = 4
MAX_WS_MESSAGE_BYTES = 65_536


@dataclass(slots=True)
class _Bucket:
    rate: float
    capacity: float
    tokens: float
    updated: float

    @classmethod
    def full(cls, rate: float, capacity: float, now: float) -> "_Bucket":
        return cls(rate, capacity, capacity, now)

    def take(self, now: float) -> bool:
        self.tokens = min(
            self.capacity,
            self.tokens + max(0.0, now - self.updated) * self.rate,
        )
        self.updated = now

        if self.tokens < 1:
            return False

        self.tokens -= 1
        return True


@dataclass(slots=True)
class _Client:
    seen: float
    requests: _Bucket
    uploads: _Bucket
    handshakes: _Bucket
    messages: _Bucket
    http: int = 0
    sockets: int = 0


def _client_ip(scope: Scope) -> str | None:
    """Trust only one Caddy-overwritten literal IP from a loopback peer."""
    peer = scope.get("client")
    values = [
        value
        for name, value in scope.get("headers", [])
        if name.lower() == CLIENT_HEADER
    ]

    if not peer or len(values) != 1:
        return None

    try:
        peer_ip = ip_address(peer[0])
        peer_ip = getattr(peer_ip, "ipv4_mapped", None) or peer_ip
        raw = values[0].decode("ascii")

        if not peer_ip.is_loopback or "%" in raw:
            return None

        address = ip_address(raw)
        return str(getattr(address, "ipv4_mapped", None) or address)

    except (ValueError, UnicodeError):
        return None


class ProductionLimits:
    """Pure ASGI middleware. Requires exactly one UI worker/event loop."""

    def __init__(
        self,
        app: ASGIApp,
        clock: Callable[[], float] = monotonic,
    ):
        self.app = app
        self.clock = clock
        now = clock()

        self.requests = _Bucket.full(50, 600, now)  # 3000/min, burst 600.
        self.uploads = _Bucket.full(1, 6, now)  # 60/min, burst 6.
        self.handshakes = _Bucket.full(2, 16, now)  # 120/min, burst 16.
        self.messages = _Bucket.full(20, 100, now)  # 1200/min, burst 100.

        self.clients: dict[str, _Client] = {}
        self.next_cleanup = now + 60
        self.http = 0
        self.upload_count = 0
        self.sockets = 0

    def _client(self, identity: str, now: float) -> _Client | None:
        if now >= self.next_cleanup:
            # Idle time exceeds every per-client bucket's full refill time.
            self.clients = {
                key: value
                for key, value in self.clients.items()
                if (
                    value.http
                    or value.sockets
                    or now - value.seen < CLIENT_IDLE_SECONDS
                )
            }
            self.next_cleanup = now + 60

        client = self.clients.get(identity)

        if client is None:
            if len(self.clients) >= MAX_CLIENTS:
                return None

            client = _Client(
                now,
                _Bucket.full(5, 120, now),  # 300/min, burst 120.
                _Bucket.full(1 / 6, 3, now),  # 10/min, burst 3.
                _Bucket.full(1 / 6, 4, now),  # 10/min, burst 4.
                _Bucket.full(2, 20, now),  # 120/min, burst 20.
            )
            self.clients[identity] = client

        client.seen = now
        return client

    @staticmethod
    async def _reject(scope: Scope, send: Send, status: int) -> None:
        if scope["type"] == "websocket":
            # ASGI denial before accept normally produces HTTP 403.
            await send({"type": "websocket.close", "code": 1013})
            return

        body = b"Request rejected. Please try again later."
        headers = [
            (b"content-type", b"text/plain; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
        ]

        if status in {429, 503}:
            headers.append(
                (b"retry-after", b"6" if status == 429 else b"1")
            )

        await send({
            "type": "http.response.start",
            "status": status,
            "headers": headers,
        })
        await send({"type": "http.response.body", "body": body})

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        kind = scope["type"]

        if kind not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return

        now = self.clock()

        if not self.requests.take(now):
            await self._reject(scope, send, 429)
            return

        identity = _client_ip(scope)

        if identity is None:
            await self._reject(scope, send, 403)
            return

        client = self._client(identity, now)

        if client is None or not client.requests.take(now):
            await self._reject(scope, send, 429)
            return

        if kind == "websocket":
            if (
                not client.handshakes.take(now)
                or not self.handshakes.take(now)
            ):
                await self._reject(scope, send, 429)
                return

            if (
                self.sockets >= MAX_SOCKETS
                or client.sockets >= MAX_SOCKETS_PER_IP
            ):
                await self._reject(scope, send, 503)
                return

            # No await between checking a slot and booking it.
            self.sockets += 1
            client.sockets += 1

            try:
                await self._websocket(client, scope, receive, send)
            finally:
                self.sockets -= 1
                client.sockets -= 1

            return

        path = scope.get("path", "")
        upload = path == "/_upload" or path.startswith("/_upload/")

        if self.http >= MAX_HTTP or client.http >= MAX_HTTP_PER_IP:
            await self._reject(scope, send, 503)
            return

        if upload:
            if self.upload_count >= MAX_UPLOADS:
                await self._reject(scope, send, 503)
                return

            if (
                not self.uploads.take(now)
                or not client.uploads.take(now)
            ):
                await self._reject(scope, send, 429)
                return

        self.http += 1
        client.http += 1
        self.upload_count += int(upload)

        try:
            if upload:
                await self._upload(scope, receive, send)
            else:
                await self.app(scope, receive, send)
        finally:
            self.http -= 1
            client.http -= 1
            self.upload_count -= int(upload)

    async def _upload(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        response_started = False

        async def track_response(message: Message) -> None:
            nonlocal response_started

            if message["type"] == "http.response.start":
                response_started = True

            await send(message)

        # Absolute deadline includes receiving and processing the upload.
        deadline = asyncio.timeout(UPLOAD_TIMEOUT_SECONDS)

        try:
            async with deadline:
                await self.app(scope, receive, track_response)
        except TimeoutError:
            if not deadline.expired() or response_started:
                # Preserve app errors and terminate already-started responses.
                raise

            await self._reject(scope, send, 408)

    async def _websocket(
        self,
        client: _Client,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        closed = False
        close_code = 1000
        send_lock = asyncio.Lock()

        async def limited_send(message: Message) -> None:
            nonlocal closed, close_code

            async with send_lock:
                if closed:
                    return

                if message["type"] == "websocket.close":
                    closed = True
                    close_code = message.get("code", 1000)

                await send(message)

        async def limited_receive() -> Message:
            nonlocal closed, close_code

            if closed:
                return {
                    "type": "websocket.disconnect",
                    "code": close_code,
                }

            message = await receive()

            if message["type"] == "websocket.disconnect":
                closed = True
                close_code = message.get("code", 1000)
                return message

            if message["type"] != "websocket.receive":
                return message

            now = self.clock()
            client.seen = now
            text = message.get("text")
            data = message.get("bytes")

            too_large = (
                len(data) > MAX_WS_MESSAGE_BYTES
                if data is not None
                else text is not None
                and (
                    len(text) > MAX_WS_MESSAGE_BYTES
                    or len(text.encode("utf-8")) > MAX_WS_MESSAGE_BYTES
                )
            )

            code = 1009 if too_large else 1008

            if (
                too_large
                or not self.messages.take(now)
                or not client.messages.take(now)
            ):
                await limited_send({
                    "type": "websocket.close",
                    "code": code,
                })
                return {
                    "type": "websocket.disconnect",
                    "code": code,
                }

            return message

        await self.app(scope, limited_receive, limited_send)