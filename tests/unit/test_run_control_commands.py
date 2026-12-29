"""Black-box tests of status and run-control commands."""

from __future__ import annotations

from pathlib import Path

import pytest

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.conftest import RunCli
from tests.support import UUID, FakeService, run_answer


def test_status_in_progress_whole_output(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer(
        "GET",
        f"/runs/{UUID}",
        run_answer(
            state="running",
            batches_completed=3,
            started_at="2026-12-29T10:05:00+00:00",
        ),
    )

    assert cli("status", UUID) == ExitCode.SUCCESS
    assert capsys.readouterr().out.splitlines() == [
        f"Run:            {UUID}",
        "Study:          Test study",
        "State:          running",
        "Simulations:    1,739",
        "Batches:        8",
        "Workers:        4",
        "Memory:         200.0 MiB per worker",
        "Progress:       3 of 8 batches (37 %)",
        "Created:        2026-12-29T10:00:00+00:00",
        "Started:        2026-12-29T10:05:00+00:00",
    ]


@pytest.mark.parametrize(
    ("state", "last_lines"),
    [
        ("queued", ["It waits for a worker. If it does not start, check that "
                    "\"fbf-api work\" is running."]),
        ("running", []),
        ("paused", [f"Continue it with: fbf resume {UUID}"]),
        ("completed", []),
        ("cancelled", []),
        ("failed", ["Error:          data disappeared", f"Continue it with: fbf resume {UUID}"]),
    ],
)
def test_status_states(
    state: str,
    last_lines: list[str],
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer(
        "GET",
        f"/runs/{UUID}",
        run_answer(state=state, error="data disappeared" if state == "failed" else None),
    )

    assert cli("status", UUID) == ExitCode.SUCCESS
    lines = capsys.readouterr().out.splitlines()
    if last_lines:
        assert lines[-len(last_lines):] == last_lines
    else:
        assert f"Continue it with: fbf resume {UUID}" not in lines


@pytest.mark.parametrize(
    ("command", "path", "state"),
    [
        ("pause", "pause", "paused"),
        ("resume", "resume", "running"),
        ("cancel", "cancel", "cancelled"),
    ],
)
def test_control_command(
    command: str,
    path: str,
    state: str,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("POST", f"/runs/{UUID}/{path}", run_answer(state=state))

    assert cli(command, UUID) == ExitCode.SUCCESS
    assert len(service.requests) == 1
    request = service.requests[0]
    assert request.method == "POST"
    assert request.path == f"/runs/{UUID}/{path}"
    assert f"State:          {state}" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["pause", "resume", "cancel"])
def test_control_409(
    command: str,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.refuse("POST", f"/runs/{UUID}/{command}", 409, "run state changed")

    assert cli(command, UUID) == ExitCode.ERROR
    assert len(service.requests) == 1
    assert "run state changed" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["status", "pause", "resume", "cancel"])
def test_invalid_uuid(
    command: str,
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "fbf-cli.toml"
    config.write_text('api.url = "http://127.0.0.1:8765"\n', encoding="utf-8")

    with pytest.raises(SystemExit) as raised:
        main(["--config", str(config), command, "not-a-uuid"])

    assert raised.value.code == 2
    assert service.requests == []
    assert capsys.readouterr().err
