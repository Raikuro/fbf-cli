"""FIRE Backtesting Framework (FBF) Command-Line Interface."""

from __future__ import annotations

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

__version__ = "0.1.0.dev0"

__all__ = ["ExitCode", "__version__", "main"]
