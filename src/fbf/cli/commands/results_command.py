"""ResultsCommand — print how many simulations of each configuration failed."""

from __future__ import annotations

import argparse
from uuid import UUID

from fbf.cli.commands.base import BaseCommand, ExecutionContext, parameter_texts
from fbf.cli.commands.config_command import api_client
from fbf.cli.error_handling import ExitCode

_FIRST_PARAMETERS = ("equity_allocation", "withdrawal_rate", "horizon_years")


def _order(name: str) -> tuple[int, str]:
    known = name in _FIRST_PARAMETERS
    return _FIRST_PARAMETERS.index(name) if known else len(_FIRST_PARAMETERS), name


class ResultsCommand(BaseCommand):
    name = "results"
    help_text = "Show the success rate of each configuration of a run"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("uuid", type=UUID, help="UUID of the run")

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        results = api_client(context).results(args.uuid)
        if not results["complete"]:
            print("The run is not completed: these results are partial.")
        for item in results["configurations"]:
            names = sorted(item["parameters"], key=_order)
            parameters = {name: item["parameters"][name] for name in names}
            run, successes = item["simulations"], item["successes"]
            print(
                " ".join(["cell:", *parameter_texts(parameters)]),
                f"units_run={run} units_failed={run - successes}",
                f"success_rate={f'{successes / run:.4f}' if run else 'N/A'}",
            )
        return ExitCode.SUCCESS
