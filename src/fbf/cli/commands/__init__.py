"""Command registry."""

from fbf.cli.commands.base import BaseCommand
from fbf.cli.commands.compare_command import CompareCommand
from fbf.cli.commands.config_command import ConfigCommand
from fbf.cli.commands.export_command import ExportCommand
from fbf.cli.commands.list_command import ListCommand
from fbf.cli.commands.optimize_command import OptimizeCommand
from fbf.cli.commands.run_command import RunCommand
from fbf.cli.commands.validate_command import ValidateCommand

COMMANDS: dict[str, type[BaseCommand]] = {
    "validate": ValidateCommand,
    "run": RunCommand,
    "list": ListCommand,
    "export": ExportCommand,
    "optimize": OptimizeCommand,
    "compare": CompareCommand,
    "config": ConfigCommand,
}
