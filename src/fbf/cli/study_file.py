"""Read YAML studies, and write the definitions that fbf-api receives."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml
from fbf.core import StudyConfiguration, StudyDefinition
from fbf.core.domain import Currency, Money

from fbf.cli.error_handling import CommandError, ExitCode


def _invalid(message: str) -> CommandError:
    return CommandError(message, ExitCode.VALIDATION_ERROR)


def load_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML file whose root is a mapping."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise yaml.YAMLError(f"expected a mapping at the root, got {type(data).__name__}")
    return data


def read_study(path: str) -> StudyConfiguration:
    """Read the configuration of a YAML study."""
    try:
        return StudyConfiguration.from_mapping(load_yaml(Path(path)))
    except FileNotFoundError as error:
        raise _invalid(f"Study file not found: {path}") from error
    except OSError as error:
        raise _invalid(f"Cannot read the study file {path}: {error.strerror}") from error
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        line = "" if mark is None else f", line {mark.line + 1}"
        raise _invalid(f"Invalid YAML in {path}{line}") from error
    except (ValueError, TypeError, RecursionError) as error:
        raise _invalid(f"Invalid study in {path}: {error}") from error


def definition_text(config: StudyConfiguration, initial_capital: str) -> str:
    """Return the body that fbf-api expects, with the capital in EUR."""
    try:
        capital = Decimal(initial_capital)
    except InvalidOperation:
        capital = Decimal("NaN")
    if not capital.is_finite() or capital <= 0:
        raise _invalid(f"--initial-capital must be a number above 0, not '{initial_capital}'")
    try:
        return StudyDefinition(config, Money(capital, Currency.EUR)).to_text()
    except (ValueError, TypeError) as error:
        raise _invalid(f"Invalid study: {error}") from error
