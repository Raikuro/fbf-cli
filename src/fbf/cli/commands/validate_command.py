"""ValidateCommand — ask fbf-api whether it can run a study, without running it."""

from __future__ import annotations

import argparse

from fbf.cli.api_client import api_client
from fbf.cli.commands.base import BaseCommand, ExecutionContext, print_fields
from fbf.cli.commands.run_command import add_study_arguments, define_study
from fbf.cli.error_handling import ExitCode


class ValidateCommand(BaseCommand):
    name = "validate"
    help_text = "Check a study and show its size and memory, without running it"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        add_study_arguments(parser)

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        client = api_client(context)
        study = define_study(client, args)
        estimate = client.estimate(study["definition"])
        print_fields(
            {
                "Study": estimate["study_name"],
                "Configurations": f"{study['configurations']:,}",
                "Simulations": f"{estimate['simulations']:,}",
                "Batches": f"{estimate['batches']:,}",
                "Workers": f"{estimate['workers']:,}",
                "Memory": f"{estimate['batch_bytes'] / 2**20:,.1f} MiB per worker",
            }
        )
        print("Validation: PASSED")
        return ExitCode.SUCCESS
