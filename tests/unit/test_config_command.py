"""Black-box tests of the config command and the default settings file."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from fbf.cli import settings as settings_module
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.support import UUID, FakeService, run_answer


def _repository_address() -> str:
    """Return the address in the file of the repository, which anyone may edit."""
    text = settings_module.DEFAULT_SETTINGS_FILE.read_text(encoding="utf-8")
    address: str = tomllib.loads(text)["api"]["url"]
    return address


def test_repository_settings_file_is_loaded(capsys: pytest.CaptureFixture[str]) -> None:
    path = settings_module.DEFAULT_SETTINGS_FILE
    assert path == Path(__file__).resolve().parents[2] / "fbf-cli.toml"
    assert path.is_file()
    assert main(["config", "list"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == f"api.url: {_repository_address()}\n"
    assert main(["config", "validate"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "Configuration is valid\n"


def test_repository_file_works_from_another_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["config", "list"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == f"api.url: {_repository_address()}\n"


def test_list_and_get_print_effective_settings(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "fbf-cli.toml"
    config.write_text('api.url = "http://127.0.0.1:9000"\n', encoding="utf-8")
    assert main(["--config", str(config), "config", "list"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:9000\n"
    assert main(["--config", str(config), "config", "get", "api.url"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:9000\n"
    assert main(["--config", str(config), "config", "validate"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "Configuration is valid\n"


def test_empty_file_is_valid_and_gives_defaults(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "empty.toml"
    config.write_text("", encoding="utf-8")
    assert main(["--config", str(config), "config", "validate"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "Configuration is valid\n"
    assert main(["--config", str(config), "config", "list"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:8765\n"


def test_get_unknown_setting_lists_the_settings(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["config", "get", "output.format"]) == ExitCode.VALIDATION_ERROR
    err = capsys.readouterr().err
    assert "output.format" in err
    assert "api.url" in err


def test_config_set_is_refused() -> None:
    with pytest.raises(SystemExit) as raised:
        main(["config", "set", "api.url", "http://127.0.0.1:9000"])
    assert raised.value.code == ExitCode.VALIDATION_ERROR


def test_config_validate_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as raised:
        main(["config", "validate", "--file", str(tmp_path / "settings.toml")])
    assert raised.value.code == ExitCode.VALIDATION_ERROR


def test_config_requires_a_subcommand() -> None:
    with pytest.raises(SystemExit) as raised:
        main(["config"])
    assert raised.value.code == ExitCode.VALIDATION_ERROR


def test_default_file_is_used(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service: FakeService,
) -> None:
    config = tmp_path / "fbf-cli.toml"
    config.write_text(f'api.url = "{service.url}"\n', encoding="utf-8")
    monkeypatch.setattr("fbf.cli.settings.DEFAULT_SETTINGS_FILE", config)
    service.answer("GET", f"/runs/{UUID}", run_answer())
    assert main(["status", UUID]) == ExitCode.SUCCESS
    assert len(service.requests) == 1


def test_missing_default_file_gives_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("fbf.cli.settings.DEFAULT_SETTINGS_FILE", tmp_path / "missing.toml")
    assert main(["config", "list"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:8765\n"


@pytest.mark.parametrize("arguments", [["status", UUID], ["config", "validate"]])
def test_broken_default_file_is_an_error(
    arguments: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service: FakeService,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "bad.toml"
    config.write_text("api.url = [", encoding="utf-8")
    monkeypatch.setattr("fbf.cli.settings.DEFAULT_SETTINGS_FILE", config)
    assert main(arguments) == ExitCode.CONFIGURATION_ERROR
    assert str(config) in capsys.readouterr().err
    assert service.requests == []


def test_default_file_ignores_the_current_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service: FakeService,
) -> None:
    config = tmp_path / "fbf-cli.toml"
    config.write_text(f'api.url = "{service.url}"\n', encoding="utf-8")
    monkeypatch.setattr("fbf.cli.settings.DEFAULT_SETTINGS_FILE", config)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "fbf-cli.toml").write_text(
        'api.url = "http://127.0.0.1:1"\n', encoding="utf-8"
    )
    monkeypatch.chdir(elsewhere)
    service.answer("GET", f"/runs/{UUID}", run_answer())
    assert main(["status", UUID]) == ExitCode.SUCCESS
    assert len(service.requests) == 1


def test_home_settings_are_ignored_and_home_is_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    old = home / ".sim-retire"
    old.mkdir(parents=True)
    (old / "config.yaml").write_text(
        "api:\n  url: http://127.0.0.1:9999\n", encoding="utf-8"
    )
    before = {
        str(path.relative_to(home)): path.read_bytes()
        for path in home.rglob("*")
        if path.is_file()
    }
    monkeypatch.setenv("HOME", str(home))
    assert main(["config", "list"]) == ExitCode.SUCCESS
    out = capsys.readouterr().out
    assert "http://127.0.0.1:9999" not in out
    assert out == f"api.url: {_repository_address()}\n"
    after = {
        str(path.relative_to(home)): path.read_bytes()
        for path in home.rglob("*")
        if path.is_file()
    }
    assert after == before
    assert sorted(str(path.relative_to(home)) for path in home.rglob("*")) == [
        ".sim-retire",
        ".sim-retire/config.yaml",
    ]


def test_explicit_path_expands_home(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / "custom.toml").write_text(
        'api.url = "http://127.0.0.1:9001"\n', encoding="utf-8"
    )
    monkeypatch.setenv("HOME", str(home))
    assert main(["--config", "~/custom.toml", "config", "get", "api.url"]) == ExitCode.SUCCESS
    assert capsys.readouterr().out == "api.url: http://127.0.0.1:9001\n"


def test_empty_config_path_is_an_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["--config", "", "config", "list"]) == ExitCode.CONFIGURATION_ERROR
    assert capsys.readouterr().err
