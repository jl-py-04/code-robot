"""Fourteen ingress-limit and factory tests; never import the real Reflex app."""

import asyncio
import os
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route, WebSocketRoute

from code_robot_ui import production_limits as limits
from code_robot_ui import upload_limits


class Clock:
    value = 0.0

    def __call__(self):
        return self.value


def scope(kind="http", identity="203.0.113.1", path="/", peer="127.0.0.1"):
    return {
        "type": kind,
        "asgi": {"version": "3.0", "spec_version": "2.5"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "server": ("localhost", 8021),
        "client": (peer, 12345),
        "headers": [(limits.CLIENT_HEADER, identity.encode("ascii"))],
        "subprotocols": [],
    }


async def ok(app_scope, receive, send):
    await send({"type": "http.response.start", "status": 204, "headers": []})
    await send({"type": "http.response.body", "body": b""})


async def call(app, app_scope, incoming=(), fail_send=False):
    messages = []
    queue = list(incoming)
    reads = 0

    async def receive():
        nonlocal reads
        reads += 1
        if not queue:
            raise AssertionError("Unexpected body/frame read")
        return queue.pop(0)

    async def send(message):
        if fail_send:
            raise OSError("Disconnected")
        messages.append(message)

    await app(app_scope, receive, send)
    return messages, reads


class LimitsTests(unittest.IsolatedAsyncioTestCase):
    async def test_stalled_upload_deadline_releases_both_slots_and_recovers(self):
        entered = 0
        cancelled = 0
        responses = [[], []]

        async def stall(app_scope, receive, send):
            nonlocal entered, cancelled
            entered += 1
            try:
                await receive()
            finally:
                cancelled += 1

        async def slow_receive():
            await asyncio.Event().wait()
            raise AssertionError("Unreachable")

        middleware = limits.ProductionLimits(stall, Clock())

        async def run_upload(number):
            async def collect(message):
                responses[number].append(message)

            await middleware(scope(path="/_upload"), slow_receive, collect)

        with patch.object(limits, "UPLOAD_TIMEOUT_SECONDS", 0.02):
            await asyncio.gather(run_upload(0), run_upload(1))
        self.assertEqual((entered, cancelled), (2, 2))
        self.assertEqual([messages[0]["status"] for messages in responses], [408, 408])
        self.assertEqual(middleware.http, 0)
        self.assertEqual(middleware.upload_count, 0)
        self.assertTrue(all(client.http == 0 for client in middleware.clients.values()))
        middleware.app = ok
        messages, _ = await call(middleware, scope(path="/_upload"))
        self.assertEqual(messages[0]["status"], 204)

    async def test_upload_deadline_after_headers_does_not_send_second_response(self):
        async def stall(app_scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await asyncio.Event().wait()

        middleware = limits.ProductionLimits(stall, Clock())
        messages = []

        async def collect(message):
            messages.append(message)

        async def no_receive():
            raise AssertionError("Unexpected body read")

        with patch.object(limits, "UPLOAD_TIMEOUT_SECONDS", 0.02):
            with self.assertRaises(TimeoutError):
                await middleware(scope(path="/_upload"), no_receive, collect)
        self.assertEqual(
            messages,
            [{"type": "http.response.start", "status": 200, "headers": []}],
        )
        self.assertEqual(middleware.http, 0)
        self.assertEqual(middleware.upload_count, 0)

    async def test_upload_preserves_unrelated_application_timeout(self):
        async def fail(app_scope, receive, send):
            raise TimeoutError("Application timeout")

        middleware = limits.ProductionLimits(fail, Clock())
        with self.assertRaisesRegex(TimeoutError, "Application timeout"):
            await call(middleware, scope(path="/_upload"))
        self.assertEqual(middleware.http, 0)
        self.assertEqual(middleware.upload_count, 0)

    async def test_only_dedicated_single_valid_ip_from_loopback_is_trusted(self):
        middleware = limits.ProductionLimits(ok, Clock())
        for value in (
            b"203.0.113.1, 203.0.113.2",
            b"[::1]",
            b"1.2.3.4:5",
            b"fe80::1%eth0",
            b"bad",
            b"\xff",
        ):
            candidate = scope()
            candidate["headers"] = [(limits.CLIENT_HEADER, value)]
            self.assertEqual((await call(middleware, candidate))[0][0]["status"], 403)
        for candidate in (scope(peer="192.0.2.10"), scope()):
            candidate["headers"].append((limits.CLIENT_HEADER, b"192.0.2.1"))
            self.assertEqual((await call(middleware, candidate))[0][0]["status"], 403)
        candidate = scope(peer="192.0.2.10")
        self.assertEqual((await call(middleware, candidate))[0][0]["status"], 403)
        candidate = scope()
        candidate["headers"] = [(b"x-forwarded-for", b"203.0.113.1")]
        self.assertEqual((await call(middleware, candidate))[0][0]["status"], 403)
        candidate = scope(identity="::ffff:203.0.113.1")
        self.assertEqual((await call(middleware, candidate))[0][0]["status"], 204)
        self.assertIn("203.0.113.1", middleware.clients)

    async def test_upload_budget_refills_and_denial_never_reads_body(self):
        clock = Clock()
        middleware = limits.ProductionLimits(ok, clock)
        for _ in range(3):
            self.assertEqual(
                (await call(middleware, scope(path="/_upload/")))[0][0]["status"],
                204,
            )
        messages, reads = await call(middleware, scope(path="/_upload"))
        self.assertEqual(messages[0]["status"], 429)
        self.assertEqual(reads, 0)
        self.assertIn((b"retry-after", b"6"), messages[0]["headers"])
        clock.value = 6.01
        self.assertEqual(
            (await call(middleware, scope(path="/_upload")))[0][0]["status"], 204
        )

    async def test_global_rate_applies_across_ip_addresses(self):
        middleware = limits.ProductionLimits(ok, Clock())
        for number in range(int(middleware.requests.capacity)):
            candidate = scope(identity=f"198.18.{number // 256}.{number % 256}")
            self.assertEqual((await call(middleware, candidate))[0][0]["status"], 204)
        messages, reads = await call(middleware, scope(identity="198.19.0.1"))
        self.assertEqual(messages[0]["status"], 429)
        self.assertEqual(reads, 0)

    async def test_bounded_registry_expires_only_idle_clients(self):
        clock = Clock()
        middleware = limits.ProductionLimits(ok, clock)
        with patch.object(limits, "MAX_CLIENTS", 2):
            await call(middleware, scope(identity="203.0.113.1"))
            await call(middleware, scope(identity="203.0.113.2"))
            middleware.clients["203.0.113.1"].sockets = 1
            self.assertEqual(
                (await call(middleware, scope(identity="203.0.113.3")))[0][0]["status"],
                429,
            )
            clock.value = 601
            self.assertEqual(
                (await call(middleware, scope(identity="203.0.113.3")))[0][0]["status"],
                204,
            )
            self.assertIn("203.0.113.1", middleware.clients)
            self.assertNotIn("203.0.113.2", middleware.clients)
            self.assertEqual(len(middleware.clients), 2)

    async def test_http_and_upload_slots_release_on_cancellation(self):
        entered = 0

        async def hold(app_scope, receive, send):
            nonlocal entered
            entered += 1
            await asyncio.Event().wait()

        for count, path in ((limits.MAX_HTTP, "/"), (limits.MAX_UPLOADS, "/_upload")):
            entered = 0
            middleware = limits.ProductionLimits(hold, Clock())
            tasks = [
                asyncio.create_task(
                    call(
                        middleware,
                        scope(
                            identity=(
                                f"203.0.113.{number // limits.MAX_HTTP_PER_IP + 1}"
                            ),
                            path=path,
                        ),
                    )
                )
                for number in range(count)
            ]
            try:
                await asyncio.sleep(0)
                self.assertEqual(entered, count)
                messages, reads = await call(
                    middleware, scope(identity="203.0.113.99", path=path)
                )
                self.assertEqual(messages[0]["status"], 503)
                self.assertEqual(reads, 0)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
            self.assertEqual(middleware.http, 0)
            self.assertEqual(middleware.upload_count, 0)
            self.assertTrue(
                all(client.http == 0 for client in middleware.clients.values())
            )

    async def test_socket_slots_release_on_cancellation_and_send_error(self):
        async def hold(app_scope, receive, send):
            await asyncio.Event().wait()

        middleware = limits.ProductionLimits(hold, Clock())
        tasks = [
            asyncio.create_task(
                call(
                    middleware,
                    scope("websocket", identity=f"203.0.113.{number // 4 + 1}"),
                )
            )
            for number in range(16)
        ]
        try:
            await asyncio.sleep(0)
            self.assertEqual(middleware.sockets, 16)
            middleware.clock.value = 1.0  # Refill handshake budget; test the slot cap.
            messages, reads = await call(
                middleware, scope("websocket", identity="203.0.113.99")
            )
            self.assertEqual(messages, [{"type": "websocket.close", "code": 1013}])
            self.assertEqual(reads, 0)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        self.assertEqual(middleware.sockets, 0)
        self.assertTrue(
            all(client.sockets == 0 for client in middleware.clients.values())
        )

        async def accept(app_scope, receive, send):
            await send({"type": "websocket.accept"})

        middleware.app = accept
        with self.assertRaises(OSError):
            await call(
                middleware,
                scope("websocket", identity="203.0.113.100"),
                fail_send=True,
            )
        self.assertEqual(middleware.sockets, 0)

    async def test_websocket_text_and_binary_budget_and_single_close(self):
        for key, value in (("text", "2"), ("bytes", b"2")):
            seen = []

            async def consume(app_scope, receive, send):
                await receive()
                await send({"type": "websocket.accept"})
                for _ in range(22):
                    message = await receive()
                    seen.append(message)
                    if message["type"] == "websocket.disconnect":
                        await send({"type": "websocket.send", "text": "late"})
                        await send({"type": "websocket.close", "code": 1000})
                        break
                self.assertEqual((await receive())["type"], "websocket.disconnect")

            middleware = limits.ProductionLimits(consume, Clock())
            incoming = [{"type": "websocket.connect"}] + [
                {"type": "websocket.receive", key: value} for _ in range(21)
            ]
            messages, _ = await call(middleware, scope("websocket"), incoming)
            self.assertEqual(
                len([
                    message
                    for message in seen
                    if message["type"] == "websocket.receive"
                ]),
                20,
            )
            self.assertEqual(
                messages,
                [
                    {"type": "websocket.accept"},
                    {"type": "websocket.close", "code": 1008},
                ],
            )
            self.assertEqual(middleware.sockets, 0)

    async def test_websocket_multibyte_size_limit(self):
        async def consume(app_scope, receive, send):
            await receive()
            await send({"type": "websocket.accept"})
            self.assertEqual(
                await receive(), {"type": "websocket.disconnect", "code": 1009}
            )

        middleware = limits.ProductionLimits(consume, Clock())
        messages, _ = await call(
            middleware,
            scope("websocket"),
            [
                {"type": "websocket.connect"},
                {"type": "websocket.receive", "text": "\u20ac" * 32_000},
            ],
        )
        self.assertEqual(messages[-1], {"type": "websocket.close", "code": 1009})

    async def test_fastapi_transformer_mount_keeps_body_and_websocket_limits(self):
        async def upload(request: Request):
            await request.body()
            return Response(status_code=204)

        async def socket(websocket):
            await websocket.accept()
            await websocket.receive_text()
            await websocket.receive_text()

        inner = Starlette(
            routes=[
                Route("/_upload", upload, methods=["POST"]),
                WebSocketRoute("/_event", socket),
            ]
        )
        outer = FastAPI(
            max_body_size=8, docs_url=None, redoc_url=None, openapi_url=None
        )
        outer.add_middleware(limits.ProductionLimits, clock=Clock())
        outer.mount("", inner)  # Same wrapping order used by Reflex 0.11.
        http = scope(path="/_upload")
        http["headers"].append((b"content-length", b"9"))
        messages, _ = await call(
            outer,
            http,
            [{"type": "http.request", "body": b"123456789", "more_body": False}],
        )
        self.assertEqual(messages[0]["status"], 413)
        # Header denial proves WS scopes cross the outer middleware as well.
        ws = scope("websocket", path="/_event")
        ws["headers"] = []
        messages, reads = await call(outer, ws)
        self.assertEqual(messages, [{"type": "websocket.close", "code": 1013}])
        self.assertEqual(reads, 0)

    async def test_factory_defaults_to_disabled_without_proxy_header(self):
        async def home(request: Request):
            return Response(status_code=200)

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CODE_ROBOT_PRODUCTION_LIMITS", None)
            with patch.object(upload_limits, "MAX_UPLOAD_REQUEST_BYTES", 8):
                outer = upload_limits.create_upload_api()
        outer.mount("", Starlette(routes=[Route("/", home, methods=["GET"])]))

        candidate = scope()
        candidate["method"] = "GET"
        candidate["headers"] = []
        messages, reads = await call(outer, candidate)
        self.assertEqual(messages[0]["status"], 200)
        self.assertEqual(reads, 0)

    async def test_factory_enabled_enforces_identity_upload_rate_and_body_size(self):
        async def home(request: Request):
            return Response(status_code=200)

        async def upload(request: Request):
            await request.body()
            return Response(status_code=200)

        with patch.dict(os.environ, {"CODE_ROBOT_PRODUCTION_LIMITS": "1"}):
            with patch.object(upload_limits, "MAX_UPLOAD_REQUEST_BYTES", 8):
                outer = upload_limits.create_upload_api()
        outer.mount(
            "",
            Starlette(
                routes=[
                    Route("/", home, methods=["GET"]),
                    Route("/_upload", upload, methods=["POST"]),
                ]
            ),
        )

        candidate = scope()
        candidate["method"] = "GET"
        candidate["headers"] = []
        messages, reads = await call(outer, candidate)
        self.assertEqual(messages[0]["status"], 403)
        self.assertEqual(reads, 0)

        candidate = scope()
        candidate["method"] = "GET"
        messages, reads = await call(outer, candidate)
        self.assertEqual(messages[0]["status"], 200)
        self.assertEqual(reads, 0)

        for _ in range(3):
            messages, _ = await call(
                outer,
                scope(path="/_upload"),
                [{"type": "http.request", "body": b"", "more_body": False}],
            )
            self.assertEqual(messages[0]["status"], 200)
        messages, reads = await call(outer, scope(path="/_upload"))
        self.assertEqual(messages[0]["status"], 429)
        self.assertEqual(reads, 0)

        # A fresh identity reaches the existing body guard despite the burst above.
        candidate = scope(path="/_upload", identity="203.0.113.2")
        candidate["headers"].append((b"content-length", b"9"))
        messages, _ = await call(
            outer,
            candidate,
            [{"type": "http.request", "body": b"123456789", "more_body": False}],
        )
        self.assertEqual(messages[0]["status"], 413)


if __name__ == "__main__":
    unittest.main()
