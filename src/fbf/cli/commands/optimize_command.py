"""OptimizeCommand — look for a withdrawal rate, which is a study with a grid of rates."""

from __future__ import annotations

import argparse

from fbf.cli.api_client import api_client
from fbf.cli.commands.base import BaseCommand, ExecutionContext
from fbf.cli.commands.run_command import (
    add_study_arguments,
    define_study,
    print_run,
    warn_without_supervisor,
)
from fbf.cli.error_handling import ExitCode


class OptimizeCommand(BaseCommand):
    name = "optimize"
    help_text = "Send a study with withdrawal rates from 0 to 10 %%, to find the highest safe one"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        add_study_arguments(parser)

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        client = api_client(context)
        study = define_study(client, args, search_rates=True)
        run = client.create_run(study["definition"])
        print_run(run)
        print(f"When it is completed: fbf highest-rates {run['uuid']} --target 0.95")
        warn_without_supervisor(client, [run])
        return ExitCode.SUCCESS
