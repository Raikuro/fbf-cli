"""Tests of the configured API address."""

from __future__ import annotations

from pathlib import Path

import pytest

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.support import UUID, FakeService, run_answer


def test_final_slash_works(
    tmp_path: Path,
    service: FakeService,
) -> None:
    config = tmp_path / "fbf-cli.toml"
    config.write_text(f'api.url = "{service.url}/"\n', encoding="utf-8")
    service.answer("GET", f"/runs/{UUID}", run_answer())

    assert main(["--config", str(config), "status", UUID]) == ExitCode.SUCCESS
    assert len(service.requests) == 1


@pytest.mark.parametrize(
    "line",
    [
        'api.url = "ftp://x"',
        'api.url = "localhost:8765"',
        'api.url = "http://"',
        'api.url = "http://x:abc"',
        "api.url = 5",
        'api.url = ["http://x"]',
        'api.url = "not-a-url"',
        'api.url = "http://host/a b"',
        'api.url = "http://höst"',
        'api.url = "text"',
        'api.url = "5"',
    ],
)
@pytest.mark.parametrize("command", [["status", UUID], ["config", "validate"]])
def test_wrong_api_url(
    line: str,
    command: list[str],
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "bad.toml"
    config.write_text(line + "\n", encoding="utf-8")

    assert main(["--config", str(config), *command]) == ExitCode.CONFIGURATION_ERROR
    err = capsys.readouterr().err
    assert str(config) in err
    assert "api.url" in err
    assert service.requests == []


@pytest.mark.parametrize(
    "text",
    [
        'api = ["http://127.0.0.1:8765"]\n',
        'api = "text"\n',
    ],
)
@pytest.mark.parametrize("command", [["status", UUID], ["config", "validate"]])
def test_api_is_not_a_table(
    text: str,
    command: list[str],
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "bad-api.toml"
    config.write_text(text, encoding="utf-8")

    assert main(["--config", str(config), *command]) == ExitCode.CONFIGURATION_ERROR
    assert str(config) in capsys.readouterr().err
    assert service.requests == []


def test_default_address(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "empty.toml"
    config.write_text("", encoding="utf-8")

    assert main(["--config", str(config), "config", "get", "api.url"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:8765\n"
