"""OptimizeCommand — look for a withdrawal rate, which is a study with a grid of rates."""

from __future__ import annotations

import argparse
from dataclasses import replace
from decimal import Decimal

from fbf.cli.api_client import api_client
from fbf.cli.commands.base import BaseCommand, ExecutionContext
from fbf.cli.commands.run_command import add_study_arguments, print_run, warn_without_supervisor
from fbf.cli.error_handling import CommandError, ExitCode
from fbf.cli.study_file import definition_text, read_study

# From 0 to 10 % in steps of 0.001: D048 of fbf-core has the reasons.
_RATES = tuple(Decimal(step).scaleb(-3) for step in range(101))


class OptimizeCommand(BaseCommand):
    name = "optimize"
    help_text = "Send a study with withdrawal rates from 0 to 10 %%, to find the highest safe one"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        add_study_arguments(parser)

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        config = read_study(args.study_file)
        if config.experiments is not None:
            raise CommandError(
                "optimize replaces the withdrawal rates, and this study fixes one in each of its "
                "experiments",
                ExitCode.VALIDATION_ERROR,
            )
        config = replace(config, withdrawal_policy_values=_RATES)
        client = api_client(context)
        run = client.create_run(definition_text(config, args.initial_capital))
        print_run(run)
        print(f"When it is completed: fbf highest-rates {run['uuid']} --target 0.95")
        warn_without_supervisor(client, [run])
        return ExitCode.SUCCESS
