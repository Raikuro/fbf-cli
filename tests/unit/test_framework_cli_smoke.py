"""CLI smoke coverage relocated from the former mixed integration suite."""

from __future__ import annotations

import pytest

from fbf.cli.commands import COMMANDS
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main


def test_cli_help_succeeds() -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])
    assert exc_info.value.code == ExitCode.SUCCESS


def test_cli_version_succeeds(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == ExitCode.SUCCESS


def test_cli_unknown_command_exits_two() -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["nonexistent-command"])
    assert exc_info.value.code == ExitCode.VALIDATION_ERROR


@pytest.mark.parametrize(
    "command",
    ["validate", "run", "list", "export", "optimize", "compare", "config"],
)
def test_command_registered(command: str) -> None:
    assert command in COMMANDS
