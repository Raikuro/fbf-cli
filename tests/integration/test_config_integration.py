"""Integration tests of the settings file through the public CLI."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.support import UUID, FakeService

_COMMANDS = [["status", UUID], ["config", "validate"]]


def _run_bad(
    path: Path,
    arguments: list[str],
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> str:
    capsys.readouterr()
    code = main(["--config", str(path), *arguments])
    assert code == ExitCode.CONFIGURATION_ERROR
    err = capsys.readouterr().err
    assert str(path) in err
    assert service.requests == []
    return err


@pytest.mark.parametrize("arguments", _COMMANDS)
@pytest.mark.parametrize(
    ("name", "text", "messages"),
    [
        ("malformed", "api.url = [", ["TOML"]),
        ("huge-number", "api.url = " + "1" * 5000, ["TOML"]),
        ("nested", "api.url = " + "[" * 100_000, ["nested too deeply"]),
        (
            "unknown-top",
            'output = "x"\n',
            ["has an unknown setting, 'output'. The settings are: api.url"],
        ),
        (
            "database",
            '[database]\nurl = "http://127.0.0.1:8765"\n',
            ["has an unknown setting, 'database'. The settings are: api.url"],
        ),
        (
            "unknown-api",
            '[api]\nurl = "http://127.0.0.1:8765"\nport = 8765\n',
            ["has an unknown setting, 'api.port'. The settings are: api.url"],
        ),
        (
            "api-text",
            'api = "text"\n',
            ["api must be a table"],
        ),
    ],
)
def test_unusable_file_content(
    name: str,
    text: str,
    messages: list[str],
    arguments: list[str],
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / f"{name}.toml"
    path.write_text(text, encoding="utf-8")
    err = _run_bad(path, arguments, service, capsys)
    for message in messages:
        assert message in err


@pytest.mark.parametrize("arguments", _COMMANDS)
def test_file_that_is_not_utf8(
    arguments: list[str],
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "not-utf8.toml"
    path.write_bytes(b"\xff\xfe")
    err = _run_bad(path, arguments, service, capsys)
    assert "UTF-8" in err


@pytest.mark.parametrize("arguments", _COMMANDS)
def test_directory_as_settings_file(
    arguments: list[str],
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "settings-dir"
    path.mkdir()
    err = _run_bad(path, arguments, service, capsys)
    assert "directory" in err


@pytest.mark.parametrize("arguments", _COMMANDS)
def test_missing_explicit_file(
    arguments: list[str],
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "missing.toml"
    err = _run_bad(path, arguments, service, capsys)
    assert "does not exist" in err


@pytest.mark.parametrize("path", ["bad\0path", "~no-such-user-of-fbf/settings.toml"])
def test_path_that_cannot_be_used(
    path: str,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["--config", path, "status", UUID]) == ExitCode.CONFIGURATION_ERROR
    assert path in capsys.readouterr().err
    assert service.requests == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read any file")
@pytest.mark.parametrize("arguments", _COMMANDS)
def test_unreadable_file(
    arguments: list[str],
    tmp_path: Path,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "unreadable.toml"
    path.write_text('api.url = "http://127.0.0.1:8765"\n', encoding="utf-8")
    path.chmod(0)
    try:
        err = _run_bad(path, arguments, service, capsys)
        assert "cannot be read" in err
    finally:
        path.chmod(0o600)


def test_config_flag_with_validate(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "selected.toml"
    path.write_text('api.url = "http://127.0.0.1:9000"\n', encoding="utf-8")
    assert main(["--config", str(path), "config", "validate"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "Configuration is valid\n"


def test_config_flag_with_missing_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "missing.toml"
    assert main(["--config", str(path), "config", "list"]) == ExitCode.CONFIGURATION_ERROR
    assert str(path) in capsys.readouterr().err


def test_help_documents_the_default_settings_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as raised:
        main(["--help"])
    assert raised.value.code == ExitCode.SUCCESS
    out = capsys.readouterr().out
    assert "--config CONFIG" in out
    assert "fbf-cli.toml" in out


@pytest.mark.parametrize("action", ["get", "validate", "list"])
def test_config_subcommand_help(
    action: str,
) -> None:
    with pytest.raises(SystemExit) as raised:
        main(["config", action, "--help"])
    assert raised.value.code == ExitCode.SUCCESS


def test_config_subcommands_operate_on_the_selected_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "selected.toml"
    path.write_text('api.url = "http://127.0.0.1:9000"\n', encoding="utf-8")
    assert main(["--config", str(path), "config", "get", "api.url"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:9000\n"
    assert main(["--config", str(path), "config", "list"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:9000\n"
    assert main(["--config", str(path), "config", "validate"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "Configuration is valid\n"


def test_config_commands_do_not_change_the_file(tmp_path: Path) -> None:
    path = tmp_path / "fbf-cli.toml"
    text = '# Comment kept.\napi.url = "http://127.0.0.1:9000"\n'
    path.write_text(text, encoding="utf-8")
    for arguments in (
        ["config", "list"],
        ["config", "get", "api.url"],
        ["config", "validate"],
    ):
        assert main(["--config", str(path), *arguments]) == ExitCode.SUCCESS
    assert path.read_text(encoding="utf-8") == text
