"""Base command contract and execution context."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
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
