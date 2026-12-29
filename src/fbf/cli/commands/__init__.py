"""Command registry."""

from fbf.cli.commands.base import BaseCommand
from fbf.cli.commands.compare_command import CompareCommand
from fbf.cli.commands.config_command import ConfigCommand
from fbf.cli.commands.highest_rates_command import HighestRatesCommand
from fbf.cli.commands.optimize_command import OptimizeCommand
from fbf.cli.commands.run_command import RunCommand
from fbf.cli.commands.run_control_commands import (
    CancelCommand,
    PauseCommand,
    ResumeCommand,
    StatusCommand,
)
from fbf.cli.commands.validate_command import ValidateCommand

COMMANDS: dict[str, type[BaseCommand]] = {
    "config": ConfigCommand,
    "run": RunCommand,
    "validate": ValidateCommand,
    "status": StatusCommand,
    "pause": PauseCommand,
    "resume": ResumeCommand,
    "cancel": CancelCommand,
    "optimize": OptimizeCommand,
    "highest-rates": HighestRatesCommand,
    "compare": CompareCommand,
}
