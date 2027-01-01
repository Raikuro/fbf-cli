"""Black-box tests of HTTP failures and the API client."""

from __future__ import annotations

import json
import socket
import threading
from decimal import Decimal
from pathlib import Path
from uuid import UUID as Uuid

import pytest

from fbf.cli.api_client import ApiClient, HighestRatesAnswer, ServiceError
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.conftest import RunCli
from tests.support import UUID, FakeService, definition_answer, run_answer

_RUN = Uuid(UUID)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


def _raw_server(
    answer: bytes | None, first: bytes | None = None
) -> tuple[str, threading.Thread, socket.socket]:
    """Send these bytes and close, or never answer until the client leaves.

    ``first`` answers an earlier request, on a connection of its own.
    """
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    address = f"http://127.0.0.1:{server.getsockname()[1]}"

    def serve() -> None:
        if first is not None:
            earlier, _ = server.accept()
            with earlier:
                # The whole request, so that closing does not reset the connection.
                received = b""
                while not received.endswith(b"}"):
                    received += earlier.recv(4096)
                earlier.sendall(first)
        connection, _ = server.accept()
        with connection:
            if answer is not None:
                connection.recv(4096)
                connection.sendall(answer)
            while answer is None and connection.recv(4096):
                pass

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    return address, thread, server


@pytest.mark.parametrize("command", ["status", "run"])
def test_nothing_listens(
    command: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    port = _free_port()
    config = tmp_path / "closed.toml"
    config.write_text(f'api.url = "http://127.0.0.1:{port}"\n', encoding="utf-8")
    arguments = (
        [command, "examples/studies/basic_minimal.yaml"]
        if command == "run"
        else [command, UUID]
    )

    assert main(["--config", str(config), *arguments]) == ExitCode.SERVICE_ERROR

    stderr = capsys.readouterr().err
    assert f"http://127.0.0.1:{port}" in stderr
    assert "docker compose up -d --wait" in stderr
    assert "fbf-api work" in stderr
    assert "fbf-api serve" in stderr
    if command == "run":
        assert "run may exist" not in stderr


@pytest.mark.parametrize("command", ["status", "run"])
def test_service_closes_without_answer(
    command: str,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if command == "status":
        service.answer("GET", f"/runs/{UUID}", None)
        arguments = (command, UUID)
    else:
        service.answer("POST", "/definitions", definition_answer())
        service.answer("POST", "/runs", None)
        arguments = (command, "examples/studies/basic_minimal.yaml")

    assert cli(*arguments) == ExitCode.SERVICE_ERROR

    stderr = capsys.readouterr().err
    assert "fbf-api does not answer at" in stderr
    if command == "run":
        assert "The run may exist" in stderr
        assert "fbf list" in stderr
    else:
        assert "run may exist" not in stderr
        assert "fbf list" not in stderr


def test_answer_cut_short_has_no_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    address, thread, server = _raw_server(
        b"HTTP/1.1 200 OK\r\nContent-Length: 999\r\n\r\n{}"
    )
    config = tmp_path / "cut-short-config.toml"
    config.write_text(f'api.url = "{address}"\n', encoding="utf-8")
    try:
        assert main(["--config", str(config), "status", UUID]) == ExitCode.SERVICE_ERROR
        stderr = capsys.readouterr().err
        assert "fbf-api does not answer at" in stderr
        assert "Traceback" not in stderr
    finally:
        thread.join(timeout=1)
        server.close()


def test_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("fbf.cli.api_client._TIMEOUT_SECONDS", 0.2)
    address, thread, server = _raw_server(None)
    config = tmp_path / "timeout-config.toml"
    config.write_text(f'api.url = "{address}"\n', encoding="utf-8")
    try:
        assert main(["--config", str(config), "status", UUID]) == ExitCode.SERVICE_ERROR
        assert "timed out" in capsys.readouterr().err
    finally:
        thread.join(timeout=1)
        server.close()


def test_run_timeout_may_exist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("fbf.cli.api_client._TIMEOUT_SECONDS", 0.2)
    body = json.dumps(definition_answer()).encode()
    headers = f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode()
    address, thread, server = _raw_server(None, first=headers + body)
    config = tmp_path / "run-timeout-config.toml"
    config.write_text(f'api.url = "{address}"\n', encoding="utf-8")
    try:
        assert main(
            ["--config", str(config), "run", "examples/studies/basic_minimal.yaml"]
        ) == ExitCode.SERVICE_ERROR
        stderr = capsys.readouterr().err
        assert "fbf-api does not answer at" in stderr
        assert "The run may exist" in stderr
    finally:
        thread.join(timeout=1)
        server.close()


@pytest.mark.parametrize(
    ("status", "exit_code"),
    [
        (400, ExitCode.VALIDATION_ERROR),
        (422, ExitCode.VALIDATION_ERROR),
        (404, ExitCode.ERROR),
        (409, ExitCode.ERROR),
        (500, ExitCode.SERVICE_ERROR),
        (503, ExitCode.SERVICE_ERROR),
    ],
)
def test_service_envelope(
    status: int,
    exit_code: ExitCode,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.refuse("GET", f"/runs/{UUID}", status, f"service said {status}")

    assert cli("status", UUID) == exit_code
    assert f"service said {status}" in capsys.readouterr().err


@pytest.mark.parametrize(
    "answer",
    [
        b"<html>not api</html>",
        [],
        {"error": "x"},
    ],
)
def test_bad_service_answer(
    answer: object,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("GET", f"/runs/{UUID}", answer, 502)

    assert cli("status", UUID) == ExitCode.SERVICE_ERROR
    assert "does not look like fbf-api" in capsys.readouterr().err


def test_non_json_200(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("GET", f"/runs/{UUID}", b"plain text")

    assert cli("status", UUID) == ExitCode.SERVICE_ERROR
    assert "does not look like fbf-api" in capsys.readouterr().err


@pytest.mark.parametrize("proxy", ["http_proxy", "HTTP_PROXY"])
def test_proxy_does_not_change_local_service(
    proxy: str,
    monkeypatch: pytest.MonkeyPatch,
    service: FakeService,
    cli: RunCli,
) -> None:
    port = _free_port()
    monkeypatch.setenv(proxy, f"http://127.0.0.1:{port}")
    service.answer("GET", f"/runs/{UUID}", run_answer())

    assert cli("status", UUID) == ExitCode.SUCCESS


@pytest.mark.parametrize("state", [None, "running"])
def test_runs_three_pages(
    state: str | None,
    service: FakeService,
) -> None:
    pages = [
        {"runs": [run_answer(uuid="1" * 36)], "next": "2" * 36},
        {"runs": [run_answer(uuid="2" * 36)], "next": "3" * 36},
        {"runs": [run_answer(uuid="3" * 36)], "next": None},
    ]
    for page in pages:
        service.answer("GET", "/runs", page)
    client = ApiClient(service.url)

    assert [run["uuid"] for run in client.runs(state)] == [
        "1" * 36,
        "2" * 36,
        "3" * 36,
    ]
    assert [request.query for request in service.requests] == [
        {"limit": "200", **({"state": state} if state is not None else {})},
        {"limit": "200", "before": "2" * 36, **({"state": state} if state is not None else {})},
        {"limit": "200", "before": "3" * 36, **({"state": state} if state is not None else {})},
    ]


def test_outcomes_three_pages(service: FakeService) -> None:
    pages = [
        {"complete": False, "outcomes": [], "next": "1,2"},
        {"complete": False, "outcomes": [], "next": "3,4"},
        {"complete": True, "outcomes": [], "next": None},
    ]
    for page in pages:
        service.answer("GET", f"/runs/{UUID}/outcomes", page)
    client = ApiClient(service.url)

    assert len(list(client.outcomes(_RUN))) == 3
    assert [request.query for request in service.requests] == [
        {"limit": "10000"},
        {"limit": "10000", "after": "1,2"},
        {"limit": "10000", "after": "3,4"},
    ]


def test_highest_rates_path_and_query(service: FakeService) -> None:
    service.answer(
        "GET",
        f"/runs/{UUID}/highest-rates",
        {"target": "0.95", "cohorts": 1, "rates": []},
    )
    client = ApiClient(service.url)

    expected: HighestRatesAnswer = {"target": "0.95", "cohorts": 1, "rates": []}
    assert client.highest_rates(_RUN, Decimal("0.95")) == expected
    (request,) = service.requests
    assert request.path == f"/runs/{UUID}/highest-rates"
    assert request.query == {"target": "0.95"}


def test_trajectories_path_and_query(service: FakeService) -> None:
    service.answer(
        "GET",
        f"/runs/{UUID}/trajectories",
        {"configuration_index": 2, "first_cohort": 3, "cohorts": []},
    )
    client = ApiClient(service.url)

    assert client.trajectories(_RUN, 2, 3, 4)["configuration_index"] == 2
    (request,) = service.requests
    assert request.path == f"/runs/{UUID}/trajectories"
    assert request.query == {
        "configuration_index": "2",
        "first_cohort": "3",
        "cohorts": "4",
    }


def test_asks_again_when_the_service_is_busy(
    service: FakeService, cli: RunCli, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("fbf.cli.api_client.time.sleep", waits.append)
    service.headers["Retry-After"] = "5"
    service.refuse("GET", f"/runs/{UUID}", 503, "busy")
    service.refuse("GET", f"/runs/{UUID}", 503, "busy")
    service.answer("GET", f"/runs/{UUID}", run_answer())

    assert cli("status", UUID) == ExitCode.SUCCESS
    assert waits == [5, 5]


def test_stops_asking_a_service_that_is_always_busy(
    service: FakeService,
    cli: RunCli,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("fbf.cli.api_client.time.sleep", lambda _: None)
    monkeypatch.setattr("fbf.cli.api_client._BUSY_ATTEMPTS", 3)
    service.headers["Retry-After"] = "5"
    service.refuse("GET", f"/runs/{UUID}", 503, "too many requests are waiting")

    assert cli("status", UUID) == ExitCode.SERVICE_ERROR
    assert len(service.requests) == 4
    assert "too many requests are waiting" in capsys.readouterr().err


def test_csv_asks_again_when_the_service_is_busy(
    service: FakeService, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("fbf.cli.api_client.time.sleep", waits.append)
    service.headers["Retry-After"] = "5"
    service.refuse("GET", f"/runs/{UUID}/outcomes.csv", 503, "too many exports are running")
    service.answer("GET", f"/runs/{UUID}/outcomes.csv", b"a\n1\n")

    assert b"".join(ApiClient(service.url).csv(_RUN, "outcomes")) == b"a\n1\n"
    assert waits == [5]


def test_csv_with_a_length_that_is_cut_is_an_error() -> None:
    address, thread, server = _raw_server(
        b"HTTP/1.1 200 OK\r\nContent-Type: text/csv\r\nContent-Length: 999\r\n\r\na\n"
    )
    try:
        with pytest.raises(ServiceError, match="did not send the whole file"):
            list(ApiClient(address).csv(_RUN, "summary"))
    finally:
        thread.join(timeout=1)
        server.close()
