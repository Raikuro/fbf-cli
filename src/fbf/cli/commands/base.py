"""Base command contract and execution context."""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ExecutionContext:
    verbose: bool = False
    debug: bool = False
    config_file: str | None = None


class BaseCommand:
    name: str = ""
    help_text: str = ""

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        pass

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        raise NotImplementedError


def print_fields(fields: Mapping[str, str | None]) -> None:
    """Print aligned lines, without those that have no value."""
    for name, value in fields.items():
        if value is not None:
            print(f"{name + ':':<16}{value}")


def print_table(headers: Sequence[str], rows: Iterable[Sequence[str]]) -> None:
    """Print aligned columns."""
    table = [headers, *rows]
    widths = [max(map(len, column)) for column in zip(*table, strict=True)]
    for index, row in enumerate(table):
        print(" │ ".join(map(str.ljust, row, widths)).rstrip())
        if index == 0:
            print("─┼─".join("─" * width for width in widths))


def parameter_texts(parameters: Mapping[str, int | bool | str]) -> list[str]:
    """Return each parameter of a configuration as ``name=value``."""
    return [f"{name}={parameter_text(value)}" for name, value in parameters.items()]


def parameter_text(value: int | bool | str) -> str:
    """Return a value as it is in JSON, with ``true`` and ``false`` for the booleans."""
    return str(value).lower() if isinstance(value, bool) else str(value)
