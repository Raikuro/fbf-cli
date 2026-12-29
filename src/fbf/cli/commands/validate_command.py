"""ValidateCommand — ask fbf-api whether it can run a study, without running it."""

from __future__ import annotations

import argparse

from fbf.core import count_configurations

from fbf.cli.commands.base import BaseCommand, ExecutionContext, print_fields
from fbf.cli.commands.config_command import api_client
from fbf.cli.commands.run_command import add_study_arguments
from fbf.cli.error_handling import ExitCode
from fbf.cli.study_file import definition_text, read_study


class ValidateCommand(BaseCommand):
    name = "validate"
    help_text = "Check a study and show its size and memory, without running it"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        add_study_arguments(parser)

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        config = read_study(args.study_file)
        estimate = api_client(context).estimate(definition_text(config, args.initial_capital))
        print_fields(
            {
                "Study": estimate["study_name"],
                "Configurations": f"{count_configurations(config):,}",
                "Simulations": f"{estimate['simulations']:,}",
                "Batches": f"{estimate['batches']:,}",
                "Workers": f"{estimate['workers']:,}",
                "Memory": f"{estimate['batch_bytes'] / 2**20:,.1f} MiB per worker",
            }
        )
        print("Validation: PASSED")
        return ExitCode.SUCCESS
