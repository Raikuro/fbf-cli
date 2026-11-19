"""FIRE Backtesting Framework (FBF) Command-Line Interface."""

from __future__ import annotations

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

__version__ = "0.2.0"

__all__ = ["main", "ExitCode", "__version__"]
