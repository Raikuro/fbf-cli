"""Black-box tests of status and run-control commands."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.conftest import RunCli
from tests.support import UUID, FakeService, definition_answer, run_answer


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
        ("queued", []),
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
    (request,) = service.requests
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


_WARNING = "No supervisor is running, so no study advances. Start it with: fbf-api work"


@pytest.mark.parametrize("command", ["status", "list"])
@pytest.mark.parametrize(
    ("state", "supervisor_running", "warned"),
    [
        ("queued", False, True),
        ("running", False, True),
        ("running", True, False),
        ("paused", False, False),
        ("completed", False, False),
    ],
)
def test_a_run_that_should_advance_warns_without_a_supervisor(
    command: str,
    state: str,
    supervisor_running: bool,
    warned: bool,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.supervisor_running = supervisor_running
    run = run_answer(state=state)
    service.answer("GET", f"/runs/{UUID}", run)
    service.answer("GET", "/runs", {"runs": [run], "next": None})

    assert cli(command, *([UUID] if command == "status" else [])) == ExitCode.SUCCESS
    assert (capsys.readouterr().out.splitlines()[-1] == _WARNING) == warned


@pytest.mark.parametrize("command", ["run", "optimize"])
def test_a_sent_study_warns_without_a_supervisor(
    command: str, service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.supervisor_running = False
    service.answer("POST", "/definitions", definition_answer())
    service.answer("POST", "/runs", run_answer(), 202)
    study = Path(__file__).parents[2] / "examples" / "studies" / "basic_minimal.yaml"

    assert cli(command, study) == ExitCode.SUCCESS
    assert capsys.readouterr().out.splitlines()[-1] == _WARNING


@pytest.mark.parametrize("output", ["json", "csv"])
def test_a_list_for_programs_has_no_warning(
    output: str, service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.supervisor_running = False
    service.answer("GET", "/runs", {"runs": [run_answer(state="running")], "next": None})

    assert cli("list", "--format", output) == ExitCode.SUCCESS
    captured = capsys.readouterr()
    assert "supervisor" not in captured.out + captured.err


@pytest.mark.parametrize(
    ("status", "answer"), [(500, {"error": {"code": "x", "message": "broken"}}), (200, [])]
)
def test_a_failure_to_ask_for_the_supervisor_is_not_one_of_the_command(
    status: int,
    answer: object,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("GET", f"/runs/{UUID}", run_answer(state="running"))
    service.answer("GET", "/health", answer, status)

    assert cli("status", UUID) == ExitCode.SUCCESS
    captured = capsys.readouterr()
    assert "State:          running" in captured.out
    assert captured.err == ""


def _type(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


@pytest.mark.parametrize("state", ["completed", "failed", "cancelled"])
@pytest.mark.parametrize("answer", ["y\n", " YES\n", None])
def test_delete(
    state: str,
    answer: str | None,
    service: FakeService,
    cli: RunCli,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("GET", f"/runs/{UUID}", run_answer(state=state))
    service.answer("DELETE", f"/runs/{UUID}", b"", 204)
    _type(monkeypatch, answer or "")

    assert cli("delete", UUID, *([] if answer else ["--yes"])) == ExitCode.SUCCESS
    assert [request.method for request in service.requests] == ["GET", "DELETE"]
    output = capsys.readouterr().out
    assert output.endswith(f"Deleted run {UUID}\n")
    assert ("Test study" in output and "[y/N]" in output) == bool(answer)


@pytest.mark.parametrize(
    ("answer", "code"),
    [("\n", ExitCode.SUCCESS), ("no\n", ExitCode.SUCCESS), ("", ExitCode.ERROR)],
)
def test_delete_without_a_confirmation_deletes_nothing(
    answer: str,
    code: ExitCode,
    service: FakeService,
    cli: RunCli,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("GET", f"/runs/{UUID}", run_answer(state="completed"))
    _type(monkeypatch, answer)

    assert cli("delete", UUID) == code
    assert [request.method for request in service.requests] == ["GET"]
    captured = capsys.readouterr()
    assert ("--yes" in captured.err) if code else ("Nothing was deleted" in captured.out)


@pytest.mark.parametrize("state", ["queued", "running", "paused"])
def test_delete_an_active_run_says_how_to_end_it(
    state: str, service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("GET", f"/runs/{UUID}", run_answer(state=state))

    assert cli("delete", UUID, "--yes") == ExitCode.ERROR
    assert [request.method for request in service.requests] == ["GET"]
    error = capsys.readouterr().err
    assert f"is {state}" in error
    assert f"fbf cancel {UUID}" in error


def test_delete_shows_the_refusal_of_the_service(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("GET", f"/runs/{UUID}", run_answer(state="failed"))
    service.refuse("DELETE", f"/runs/{UUID}", 409, "it was resumed")

    assert cli("delete", UUID, "--yes") == ExitCode.ERROR
    captured = capsys.readouterr()
    assert "it was resumed" in captured.err
    assert "Deleted" not in captured.out


def test_delete_without_an_answer_says_that_it_may_have_worked(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("GET", f"/runs/{UUID}", run_answer(state="failed"))
    service.answer("DELETE", f"/runs/{UUID}", None)

    assert cli("delete", UUID, "--yes") == ExitCode.SERVICE_ERROR
    assert "The run may have been deleted" in capsys.readouterr().err
