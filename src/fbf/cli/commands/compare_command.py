"""CompareCommand — rank the configurations of a completed run."""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
from uuid import UUID

from fbf.core.optimization import (
    EvaluationResult,
    MetricAggregation,
    MetricDefinition,
    MetricDirection,
    RankingRule,
    StrategyComparator,
    StrategyComparisonReport,
)

from fbf.cli.api_client import OutcomeAnswer
from fbf.cli.commands.base import (
    BaseCommand,
    ExecutionContext,
    parameter_text,
    parameter_texts,
    print_fields,
    print_table,
)
from fbf.cli.commands.config_command import api_client
from fbf.cli.error_handling import CommandError, ExitCode

_METRICS = {
    "Success rate": MetricDefinition("success_rate", MetricDirection.MAXIMIZE),
    "Mean final wealth": MetricDefinition("final_wealth", MetricDirection.MAXIMIZE),
    "Worst drawdown": MetricDefinition(
        "worst_drawdown", MetricDirection.MINIMIZE, MetricAggregation.WORST
    ),
    "Mean max drawdown": MetricDefinition(
        "mean_max_drawdown", MetricDirection.MINIMIZE, MetricAggregation.MEAN
    ),
}
_RANKING = RankingRule(primary_metric="success_rate", tie_breakers=["final_wealth"])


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


def _evaluation(label: str, outcome: OutcomeAnswer) -> EvaluationResult:
    drawdown = None if outcome["max_drawdown"] is None else Decimal(str(outcome["max_drawdown"]))
    return EvaluationResult(
        label=label,
        metrics={
            "success_rate": Decimal(outcome["success"]),
            "final_wealth": Decimal(outcome["final_wealth"]),
            "worst_drawdown": drawdown,
            "mean_max_drawdown": drawdown,
        },
        provenance={"cohort": [outcome["cohort_date"]], "parameter_config": [label]},
    )


def _format_metric(name: str, value: Decimal | None, currency: str) -> str:
    if value is None:
        return "N/A"
    if name == "final_wealth":
        return f"{'€' if currency == 'EUR' else currency + ' '}{value:,.0f}"
    return f"{value if name == 'success_rate' else -abs(value):.1%}"


def _print_report(report: StrategyComparisonReport, currency: str) -> None:
    for group, labels in report.ranking.items():
        print(f"\nGroup: {group}")
        print_table(
            ("Rank", "Strategy", *_METRICS),
            [
                (
                    str(rank),
                    label,
                    *(
                        _format_metric(
                            metric.name,
                            report.aggregated_metrics[group][label].get(metric.name),
                            currency,
                        )
                        for metric in _METRICS.values()
                    ),
                )
                for rank, label in enumerate(labels, start=1)
            ],
        )
    print("\nDiagnostics:")
    for group in report.ranking:
        for name, value in report.diagnostics.get(group, {}).items():
            print(f"  {name}: {value}")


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
            choices=["global", "cohort", "parameter_config"],
            default="global",
            help="Make one ranking for each of these (default: global)",
        )

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        client = api_client(context)
        results = client.results(args.uuid)
        if not results["complete"]:
            raise CommandError(f"run {args.uuid} is not completed", ExitCode.ERROR)
        labels = {
            item["configuration_index"]: ";".join(parameter_texts(item["parameters"]))
            for item in results["configurations"]
            if all(_matches(item["parameters"].get(name), value) for name, value in args.filters)
        }
        if len(labels) < 2:
            raise CommandError(
                f"a comparison needs two configurations, and {len(labels)} match",
                ExitCode.VALIDATION_ERROR,
            )
        run = client.run(args.uuid)
        evaluations: dict[str, list[EvaluationResult]] = {label: [] for label in labels.values()}
        for page in client.outcomes(args.uuid):
            for outcome in page["outcomes"]:
                label = labels.get(outcome["configuration_index"])
                if label is not None:
                    evaluations[label].append(_evaluation(label, outcome))

        comparator = StrategyComparator(metrics=list(_METRICS.values()), ranking_rule=_RANKING)
        report = comparator.compare(evaluations, group_by=args.group_by)
        print_fields(
            {
                "Run": run["uuid"],
                "Study": run["study_name"],
                "Strategies": str(len(labels)),
                "Group by": args.group_by,
            }
        )
        _print_report(report, results["configurations"][0]["currency"])
        return ExitCode.SUCCESS
