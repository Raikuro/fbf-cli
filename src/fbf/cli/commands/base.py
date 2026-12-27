"""Base command contract and execution context."""

from __future__ import annotations

import argparse
from dataclasses import dataclass


@dataclass(frozen=True)
class ExecutionContext:
    verbose: bool = False
    debug: bool = False
    data_dir: str | None = None
    config_file: str | None = None


def require_data_dir(context: ExecutionContext) -> str:
    """Return the configured dataset directory or raise a validation error."""
    if context.data_dir is None:
        raise ValueError(
            "A Dataset Directory is required; pass --data-dir explicitly."
        )
    return context.data_dir


class BaseCommand:
    name: str = ""
    help_text: str = ""

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        pass

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        raise NotImplementedError
