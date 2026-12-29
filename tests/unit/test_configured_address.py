"""Tests of the configured API address."""

from __future__ import annotations

from pathlib import Path

import pytest

from fbf.cli.commands.config_command import Configuration
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.support import UUID, FakeService, run_answer


def test_final_slash_works(
    tmp_path: Path,
    service: FakeService,
) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(f"api:\n  url: {service.url}/\n", encoding="utf-8")
    service.answer("GET", f"/runs/{UUID}", run_answer())

    assert main(["--config", str(config), "status", UUID]) == ExitCode.SUCCESS
    assert len(service.requests) == 1


@pytest.mark.parametrize(
    "yaml_value",
    [
        "ftp://x",
        "localhost:8765",
        "http://",
        "http://x:abc",
        "5",
        "null",
        "[http://x]",
        "not-a-url",
        "http://host/a b",
        "http://höst",
    ],
)
def test_wrong_api_url(
    yaml_value: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "bad.yaml"
    config.write_text(f"api:\n  url: {yaml_value}\n", encoding="utf-8")

    assert main(["--config", str(config), "status", UUID]) == ExitCode.CONFIGURATION_ERROR
    assert "api.url" in capsys.readouterr().err


@pytest.mark.parametrize(
    "yaml_value",
    ["ftp://x", "localhost:8765", "http://", "http://x:abc", "5", "null", "[http://x]",
     "text"],
)
def test_config_validate_wrong_api_url(
    yaml_value: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "bad.yaml"
    config.write_text(
        "api:\n"
        f"  url: {yaml_value}\n"
        "output:\n"
        "  default_format: csv\n"
        "  default_directory: ./results\n"
        "execution:\n"
        "  default_timeout: 4\n"
        "logging:\n"
        "  level: INFO\n"
        "  file: ~/.sim-retire/sim-retire.log\n",
        encoding="utf-8",
    )

    assert main(["config", "validate", "--file", str(config)]) == ExitCode.CONFIGURATION_ERROR
    captured = capsys.readouterr()
    assert "api.url" in captured.out


def test_api_as_list_or_text(tmp_path: Path) -> None:
    for text in ("api:\n  - http://127.0.0.1:8765\n", "api: text\n"):
        config = tmp_path / "bad-api.yaml"
        config.write_text(text, encoding="utf-8")
        assert main(["--config", str(config), "status", UUID]) == ExitCode.CONFIGURATION_ERROR


def test_default_address() -> None:
    assert Configuration(api={}, output={}, execution={}, logging={}).api_url == (
        "http://127.0.0.1:8765"
    )
