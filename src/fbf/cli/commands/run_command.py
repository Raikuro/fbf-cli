"""RunCommand — send a study to fbf-api, which runs it in the background."""

from __future__ import annotations

import argparse
from collections.abc import Iterable
from contextlib import suppress

from fbf.cli.api_client import ApiClient, RunAnswer, ServiceError, api_client
from fbf.cli.commands.base import BaseCommand, ExecutionContext, print_fields
from fbf.cli.error_handling import ExitCode
from fbf.cli.study_file import definition_text, read_study


def add_study_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the arguments of the commands that send a study."""
    parser.add_argument("study_file", help="Path to the YAML study")
    parser.add_argument(
        "--initial-capital",
        default="1000000",
        help="Starting portfolio value in EUR (default: 1000000)",
    )


def print_run(run: RunAnswer) -> None:
    """Print what is known about a run since it is created."""
    print_fields(
        {
            "Run": run["uuid"],
            "Study": run["study_name"],
            "State": run["state"],
            "Simulations": f"{run['units']:,}",
            "Batches": f"{run['batches_total']:,}",
            "Workers": f"{run['workers']:,}",
            "Memory": f"{run['estimate']['batch_bytes'] / 2**20:,.1f} MiB per worker",
        }
    )


def warn_without_supervisor(client: ApiClient, runs: Iterable[RunAnswer]) -> None:
    """Say it if one of the runs should advance and there is no supervisor."""
    if not any(run["state"] in ("queued", "running") for run in runs):
        return
    # The command has already done its work, so a failure here is not its failure.
    with suppress(ServiceError):
        if client.has_no_supervisor():
            print("No supervisor is running, so no study advances. Start it with: fbf-api work")


class RunCommand(BaseCommand):
    name = "run"
    help_text = "Send a study to fbf-api, and end without waiting for it"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        add_study_arguments(parser)

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        text = definition_text(read_study(args.study_file), args.initial_capital)
        client = api_client(context)
        run = client.create_run(text)
        print_run(run)
        print(f"Follow it with: fbf status {run['uuid']}")
        warn_without_supervisor(client, [run])
        return ExitCode.SUCCESS
