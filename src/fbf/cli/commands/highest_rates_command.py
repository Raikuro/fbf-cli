"""HighestRatesCommand — the highest withdrawal rates of a run that reach a target."""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
from uuid import UUID

from fbf.cli.api_client import HighestRateAnswer, api_client
from fbf.cli.commands.base import (
    BaseCommand,
    ExecutionContext,
    add_start_argument,
    parameter_texts,
    print_fields,
    print_table,
    start_fields,
)
from fbf.cli.error_handling import ExitCode


def _target(text: str) -> Decimal:
    """Read a target with the limits of the service."""
    try:
        target = Decimal(text)
        if target.is_finite() and 0 < target <= 1 and target == round(target, 6):
            return target.normalize()
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError(
        f"'{text}' is not a number above 0 and up to 1, with at most 6 decimals"
    )


def _percentage(value: Decimal) -> str:
    return f"{(value * 100).normalize():f}%"


def _row(item: HighestRateAnswer) -> tuple[str, str, str]:
    parameters = " ".join(parameter_texts(item["parameters"])) or "all"
    if item["withdrawal_rate"] is None or item["successes"] is None:
        return parameters, "none", "N/A"
    # Without a higher rate that fails, the limit can be above those of the study.
    at_least = ">= " if item["next_rate"] is None else ""
    rate = at_least + _percentage(Decimal(item["withdrawal_rate"]))
    return parameters, rate, f"{Decimal(item['successes']) / item['simulations']:.2%}"


class HighestRatesCommand(BaseCommand):
    name = "highest-rates"
    help_text = "Show the highest withdrawal rates of a completed run that reach a target"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("uuid", type=UUID, help="UUID of the run")
        parser.add_argument(
            "--target",
            type=_target,
            default="0.95",
            help="Share of the cohorts that must survive, up to 1 (default: 0.95)",
        )
        add_start_argument(parser)

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        answer = api_client(context).highest_rates(args.uuid, args.target, args.start)
        print(f"Target: {_percentage(args.target)} of the cohorts")
        if args.start:
            print_fields(start_fields(args.start, answer["cohorts"]))
        print()
        print_table(("Parameters", "Highest rate", "Survived"), map(_row, answer["rates"]))
        return ExitCode.SUCCESS
