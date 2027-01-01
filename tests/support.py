"""A fake fbf-api over real HTTP."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qsl, urlsplit

UUID = "11111111-1111-4111-8111-111111111111"


@dataclass(frozen=True)
class ReceivedRequest:
    method: str
    path: str
    query: dict[str, str]
    headers: Message
    body: bytes
    target: str  # as received, with the query, whose names can be repeated


class Cut(bytes):
    """The first bytes of an answer that is not sent whole."""


class FakeService(ThreadingHTTPServer):
    """Give the answers of a test, and keep the requests received."""

    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.requests: list[ReceivedRequest] = []
        self.headers: dict[str, str] = {}  # sent with every answer
        self.supervisor_running = True
        self.answers: dict[tuple[str, str], list[tuple[int, Any]]] = {}

    def answer(self, method: str, path: str, body: Any, status: int = 200) -> None:
        """Add an answer to a route. The last one is repeated.

        ``bytes`` are sent as they are, ``None`` closes the connection without an answer, and
        anything else is sent as JSON. The ``bytes`` of a ``.csv`` route are a CSV, and ``Cut``
        ones are the start of a chunked body that never ends.
        """
        self.answers.setdefault((method, path), []).append((status, body))

    def refuse(
        self, method: str, path: str, status: int, message: str, code: str = "some_code"
    ) -> None:
        """Add an error in the envelope of the service."""
        self.answer(method, path, {"error": {"code": code, "message": message}}, status)


class _Handler(BaseHTTPRequestHandler):
    server: FakeService

    def _serve(self) -> None:
        parts = urlsplit(self.path)
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        route = (self.command, parts.path)
        answer: Any
        if route == ("GET", "/health") and route not in self.server.answers:
            # Many commands also ask this, so it is not one of the requests of a test.
            status, answer = 200, {"supervisor_running": self.server.supervisor_running}
        elif route == ("POST", "/files") and route not in self.server.answers:
            self.server.requests.append(
                ReceivedRequest(*route, dict(parse_qsl(parts.query)), self.headers, body, self.path)
            )
            status, answer = 200, {"sha256": hashlib.sha256(body).hexdigest()}
        elif route == ("POST", "/estimates") and route not in self.server.answers:
            self.server.requests.append(
                ReceivedRequest(*route, dict(parse_qsl(parts.query)), self.headers, body, self.path)
            )
            status, answer = 200, {
                "study_name": "Test study",
                "simulations": 1,
                "run_bytes": 1,
                "batch_units": 1,
                "batch_bytes": 1,
                "batches": 1,
                "workers": 1,
            }
        else:
            self.server.requests.append(
                ReceivedRequest(*route, dict(parse_qsl(parts.query)), self.headers, body, self.path)
            )
            answers = self.server.answers[route]
            status, answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if answer is None:
            return
        raw = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
        chunked = isinstance(answer, Cut)
        if chunked:
            self.protocol_version = "HTTP/1.1"  # chunks do not exist in 1.0
            self.close_connection = True
        self.send_response(status)
        if parts.path.endswith(".csv") and status == 200:
            self.send_header("Content-Type", "text/csv; charset=utf-8")
        if chunked:
            self.send_header("Transfer-Encoding", "chunked")
            raw = f"{len(raw):x}\r\n".encode() + raw + b"\r\n"
        else:
            self.send_header("Content-Length", str(len(raw)))
        for name, value in self.server.headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_POST = do_DELETE = _serve

    def log_message(self, format: str, *args: Any) -> None:
        pass


def run_answer(**changes: Any) -> dict[str, Any]:
    """Return the answer of a run that has just been created, with some changes."""
    return {
        "uuid": UUID,
        "study_name": "Test study",
        "definition_hash": "d" * 64,
        "data_hash": "e" * 64,
        "core_version": "0.1.0.dev0",
        "state": "queued",
        "units": 1739,
        "batches_total": 8,
        "batches_completed": 0,
        "estimate": {
            "units": 1739,
            "run_bytes": 300 * 2**20,
            "batch_units": 218,
            "batch_bytes": 200 * 2**20,
        },
        "workers": 4,
        "created_at": "2026-12-29T10:00:00+00:00",
        "started_at": None,
        "finished_at": None,
        "error": None,
    } | changes


def definition_answer(**changes: Any) -> dict[str, Any]:
    """Return what the service says of a study that it has read."""
    return {
        "definition": '{\n  "the": "definition as the service writes it \u20ac"\n}',
        "definition_hash": "d" * 64,
        "study_name": "Test study",
        "configurations": 3,
        "study": {},
    } | changes
