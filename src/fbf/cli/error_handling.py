"""Exit codes and error formatting."""

from __future__ import annotations

import sys
from enum import IntEnum


class ExitCode(IntEnum):
    SUCCESS = 0
    ERROR = 1
    VALIDATION_ERROR = 2
    CONFIGURATION_ERROR = 3
    SERVICE_ERROR = 4
    INTERRUPTED = 130


class CommandError(Exception):
    """A failure that ends the command with a message and an exit code."""

    def __init__(self, message: str, exit_code: ExitCode) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def format_error(message: str, exit_code: ExitCode = ExitCode.ERROR) -> str:
    return f"ERROR: {message}"


def handle_exception(exception: Exception) -> int:
    print(format_error(str(exception)), file=sys.stderr)
    return exception.exit_code if isinstance(exception, CommandError) else ExitCode.ERROR
