"""Settings of the CLI, read from a TOML file."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from fbf.cli.error_handling import CommandError, ExitCode

DEFAULT_SETTINGS_FILE = Path(__file__).resolve().parents[3] / "fbf-cli.toml"
DEFAULT_API_URL = "http://127.0.0.1:8765"
_API_URL_ERROR = "api.url must be an http or https URL"


@dataclass(frozen=True, slots=True)
class Settings:
    api_url: str = DEFAULT_API_URL


def _is_api_url(value: object) -> bool:
    if (
        not isinstance(value, str)
        or not value.isascii()
        or not value.isprintable()
        or " " in value
    ):
        return False
    try:
        parts = urlsplit(value)
        return parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port != 0
    except ValueError:  # such as a port that is not a number
        return False


def _unknown_setting(path: Path, name: str) -> CommandError:
    return CommandError(
        f"{path} has an unknown setting, '{name}'. The settings are: api.url",
        ExitCode.CONFIGURATION_ERROR,
    )


def _settings_path(explicit: str | None) -> Path:
    if explicit is None:
        return DEFAULT_SETTINGS_FILE
    try:
        return Path(explicit).expanduser()
    except RuntimeError as error:
        raise CommandError(
            f"{explicit}: cannot expand '~': {error}", ExitCode.CONFIGURATION_ERROR
        ) from error
    except ValueError as error:
        raise CommandError(
            f"{explicit}: invalid path: {error}", ExitCode.CONFIGURATION_ERROR
        ) from error


def _from_data(path: Path, data: dict[str, object]) -> Settings:
    for name in data:
        if name != "api":
            raise _unknown_setting(path, name)
    api = data.get("api", {})
    if not isinstance(api, dict):
        raise CommandError(f"{path}: api must be a table", ExitCode.CONFIGURATION_ERROR)
    for name in api:
        if name != "url":
            raise _unknown_setting(path, f"api.{name}")
    url = api.get("url", DEFAULT_API_URL)
    if isinstance(url, str) and _is_api_url(url):
        return Settings(api_url=url)
    raise CommandError(f"{path}: {_API_URL_ERROR}", ExitCode.CONFIGURATION_ERROR)


def load_settings(explicit: str | None) -> Settings:
    path = _settings_path(explicit)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        if explicit is None:
            return Settings()
        raise CommandError(f"{path} does not exist", ExitCode.CONFIGURATION_ERROR) from error
    except IsADirectoryError as error:
        raise CommandError(f"{path} is a directory", ExitCode.CONFIGURATION_ERROR) from error
    except PermissionError as error:
        raise CommandError(
            f"{path} cannot be read: {error.strerror or error}",
            ExitCode.CONFIGURATION_ERROR,
        ) from error
    except UnicodeDecodeError as error:
        raise CommandError(f"{path} is not UTF-8 text", ExitCode.CONFIGURATION_ERROR) from error
    except ValueError as error:
        raise CommandError(
            f"{path} is not a valid path: {error}", ExitCode.CONFIGURATION_ERROR
        ) from error
    except OSError as error:
        raise CommandError(
            f"{path} cannot be read: {error.strerror or error}",
            ExitCode.CONFIGURATION_ERROR,
        ) from error
    try:
        data = tomllib.loads(text)
    except ValueError as error:  # also a number with too many digits
        raise CommandError(
            f"{path} is not valid TOML: {error}", ExitCode.CONFIGURATION_ERROR
        ) from error
    except RecursionError as error:
        raise CommandError(f"{path} is nested too deeply", ExitCode.CONFIGURATION_ERROR) from error
    return _from_data(path, data)
