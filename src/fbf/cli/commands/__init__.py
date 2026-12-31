"""Command registry."""

from fbf.cli.commands.base import BaseCommand
from fbf.cli.commands.compare_command import CompareCommand
from fbf.cli.commands.config_command import ConfigCommand
from fbf.cli.commands.export_command import ExportCommand
from fbf.cli.commands.highest_rates_command import HighestRatesCommand
from fbf.cli.commands.list_command import ListCommand
from fbf.cli.commands.optimize_command import OptimizeCommand
from fbf.cli.commands.results_command import ResultsCommand
from fbf.cli.commands.run_command import RunCommand
from fbf.cli.commands.run_control_commands import (
    CancelCommand,
    DeleteCommand,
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
    "delete": DeleteCommand,
    "optimize": OptimizeCommand,
    "highest-rates": HighestRatesCommand,
    "compare": CompareCommand,
    "list": ListCommand,
    "results": ResultsCommand,
    "export": ExportCommand,
}
