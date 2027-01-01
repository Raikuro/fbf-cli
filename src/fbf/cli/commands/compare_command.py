"""CompareCommand — rank the configurations of a completed run."""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
from uuid import UUID

from fbf.cli.api_client import ApiClient, ConfigurationAnswer, OutcomeAnswer, api_client
from fbf.cli.commands.base import (
    BaseCommand,
    ExecutionContext,
    add_start_argument,
    parameter_text,
    parameter_texts,
    print_fields,
    print_table,
    start_fields,
)
from fbf.cli.error_handling import CommandError, ExitCode

_METRICS = {
    "Success rate": "success_rate",
    "Mean final wealth": "final_wealth",
    "Worst drawdown": "worst_drawdown",
    "Mean max drawdown": "mean_max_drawdown",
}

type _Figures = dict[str, Decimal | None]  # of one strategy, by metric
type _Groups = dict[str, dict[str, _Figures]]  # of each strategy of a ranking, by group


def _filter(text: str) -> tuple[str, str]:
    name, _, value = text.partition("=")
    if not name or not value:
        raise argparse.ArgumentTypeError(f"'{text}' is not name=value")
    return name, value


def _matches(value: int | bool | str | None, wanted: str) -> bool:
    """Compare numbers by value, so that 0.6 is 0.60, and anything else as text."""
    if value is None:  # the configuration does not have this parameter
        return False
    text = parameter_text(value)
    try:
        return Decimal(text) == Decimal(wanted)
    except InvalidOperation:
        return text == wanted


def _decimal(value: str | float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _configuration_figures(item: ConfigurationAnswer) -> _Figures:
    """Return the figures of all the simulations, which the service has already calculated."""
    return {
        "success_rate": Decimal(item["successes"]) / Decimal(item["simulations"]),
        "final_wealth": _decimal(item["mean_final_wealth"]),
        "worst_drawdown": _decimal(item["worst_drawdown"]),
        "mean_max_drawdown": _decimal(item["mean_max_drawdown"]),
    }


def _cohort_figures(
    client: ApiClient, uuid: UUID, labels: dict[int, str], *, whole_run: bool
) -> _Groups:
    """Read the simulations of the chosen configurations, and group them by cohort."""
    simulations: dict[str, list[OutcomeAnswer]] = {label: [] for label in labels.values()}
    for index in [None] if whole_run else labels:
        for page in client.outcomes(uuid, index):
            for outcome in page["outcomes"]:
                simulations[labels[outcome["configuration_index"]]].append(outcome)
    groups: _Groups = {}
    for label, outcomes in simulations.items():
        for outcome in outcomes:
            drawdown = _decimal(outcome["max_drawdown"])
            groups.setdefault(outcome["cohort_date"], {})[label] = {
                "success_rate": Decimal(outcome["success"]),
                "final_wealth": Decimal(outcome["final_wealth"]),
                "worst_drawdown": drawdown,
                "mean_max_drawdown": drawdown,
            }
    return groups


def _ranked(figures: dict[str, _Figures]) -> list[str]:
    """Order strategies by success rate, then final wealth, both highest first, then name."""

    def key(label: str) -> tuple[tuple[bool, Decimal], tuple[bool, Decimal], str]:
        # A figure that is not known goes after every known one.
        success, wealth = (
            (value is None, Decimal(0) if value is None else -value)
            for value in (figures[label]["success_rate"], figures[label]["final_wealth"])
        )
        return success, wealth, label

    return sorted(figures, key=key)


def _format_metric(name: str, value: Decimal | None, currency: str) -> str:
    if value is None:
        return "N/A"
    if name == "final_wealth":
        return f"{'€' if currency == 'EUR' else currency + ' '}{value:,.0f}"
    return f"{value if name == 'success_rate' else -abs(value):.2%}"


def _print_report(groups: _Groups, currency: str, *, diagnostics: bool) -> None:
    for group, figures in groups.items():
        print(f"\nGroup: {group}")
        print_table(
            ("Rank", "Strategy", *_METRICS),
            [
                (
                    str(rank),
                    label,
                    *(
                        _format_metric(metric, figures[label][metric], currency)
                        for metric in _METRICS.values()
                    ),
                )
                for rank, label in enumerate(_ranked(figures), start=1)
            ],
        )
    if not diagnostics:
        return
    print("\nDiagnostics:")
    for figures in groups.values():
        for label, values in figures.items():
            for metric, value in values.items():
                if value is not None:  # one simulation gave it
                    print(f"  {label}:{metric}:count: 1")


class CompareCommand(BaseCommand):
    name = "compare"
    help_text = "Rank the configurations of a completed run"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("uuid", type=UUID, help="UUID of the run")
        parser.add_argument(
            "--strategy",
            type=_filter,
            action="append",
            default=[],
            dest="filters",
            metavar="NAME=VALUE",
            help="Compare only the configurations with this parameter. If repeated, all must match",
        )
        parser.add_argument(
            "--group-by",
            choices=["global", "cohort"],
            default="global",
            help="Make one ranking for each of these (default: global)",
        )
        add_start_argument(parser)

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        if args.start and args.group_by == "cohort":
            raise CommandError(
                "--start cannot be used with --group-by cohort, which ranks each cohort alone",
                ExitCode.VALIDATION_ERROR,
            )
        client = api_client(context)
        results = client.results(args.uuid, args.start)
        if not results["complete"]:
            raise CommandError(f"run {args.uuid} is not completed", ExitCode.ERROR)
        chosen = {
            ";".join(parameter_texts(item["parameters"])): item
            for item in results["configurations"]
            if all(_matches(item["parameters"].get(name), value) for name, value in args.filters)
        }
        if len(chosen) < 2:
            raise CommandError(
                f"a comparison needs two configurations, and {len(chosen)} match",
                ExitCode.VALIDATION_ERROR,
            )
        run = client.run(args.uuid)
        by_cohort = args.group_by == "cohort"
        if by_cohort:
            labels = {item["configuration_index"]: label for label, item in chosen.items()}
            groups = _cohort_figures(client, args.uuid, labels, whole_run=not args.filters)
        else:
            groups = {
                "global": {label: _configuration_figures(item) for label, item in chosen.items()}
            }

        print_fields(
            {
                "Run": run["uuid"],
                "Study": run["study_name"],
                **(start_fields(args.start, results["cohorts"]) if args.start else {}),
                "Strategies": str(len(chosen)),
                "Simulations": (
                    None if by_cohort else str(sum(item["simulations"] for item in chosen.values()))
                ),
                "Group by": args.group_by,
            }
        )
        # The figures of a global ranking come calculated, so there is nothing to count.
        _print_report(groups, results["configurations"][0]["currency"], diagnostics=by_cohort)
        return ExitCode.SUCCESS
