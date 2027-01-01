"""Read YAML studies as the JSON that fbf-api reads, which checks them."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from fbf.cli.error_handling import CommandError, ExitCode

# The largest body that the service accepts. Aliases can make a short file far larger.
_MAX_CHARACTERS = 1024 * 1024


def _invalid(message: str) -> CommandError:
    return CommandError(message, ExitCode.VALIDATION_ERROR)


def load_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML file whose root is a mapping."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise yaml.YAMLError(f"expected a mapping at the root, got {type(data).__name__}")
    return data


def read_study(path: str) -> dict[str, Any]:
    """Read a YAML study as JSON holds it: its dates are ISO texts."""
    try:
        study: dict[str, Any] = _Converter().convert(load_yaml(Path(path)), "")
        return study
    except FileNotFoundError as error:
        raise _invalid(f"Study file not found: {path}") from error
    except OSError as error:
        raise _invalid(f"Cannot read the study file {path}: {error.strerror}") from error
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        line = "" if mark is None else f", line {mark.line + 1}"
        raise _invalid(f"Invalid YAML in {path}{line}") from error
    except (ValueError, RecursionError) as error:
        raise _invalid(f"Invalid study in {path}: {error}") from error


class _Converter:
    """Turn the values of YAML into those of JSON, naming the setting that JSON cannot hold."""

    def __init__(self) -> None:
        self._characters = 0

    def _count(self, characters: int) -> None:
        self._characters += characters
        if self._characters > _MAX_CHARACTERS:
            raise ValueError("the study is too large")

    def convert(self, value: object, setting: str) -> Any:
        name = setting or "the study"
        self._count(1)  # so that aliases of empty lists are limited too
        if isinstance(value, dict):
            for key in value:
                if not isinstance(key, str):
                    raise ValueError(f"{name} has a key that is not text: {key}")
                self._count(len(key))
            return {
                key: self.convert(item, f"{setting}.{key}" if setting else key)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [self.convert(item, f"{setting}[{i}]") for i, item in enumerate(value)]
        if isinstance(value, datetime):
            raise ValueError(f"{name} must be a date without a time component")
        if isinstance(value, date):
            value = value.isoformat()
        if value is None or isinstance(value, str | int | float):
            # Also refuses an integer with more digits than Python writes.
            self._count(len(str(value)))
            return value
        kinds: dict[type, str] = {bytes: "binary data", set: "a set", tuple: "a pair"}
        raise ValueError(f"{name} is {kinds.get(type(value), 'a value')}, which JSON cannot hold")


def initial_capital(text: str) -> str:
    """Return the capital of ``--initial-capital``, in EUR, as the service reads it."""
    try:
        capital = Decimal(text)
    except InvalidOperation:
        capital = Decimal("NaN")
    if not capital.is_finite() or capital <= 0:
        raise _invalid(f"--initial-capital must be a number above 0, not '{text}'")
    return str(capital)
