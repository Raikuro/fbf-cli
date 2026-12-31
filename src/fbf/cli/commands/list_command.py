"""ListCommand — show the runs that fbf-api has."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from typing import Any

from fbf.cli.api_client import RunAnswer, api_client
from fbf.cli.commands.base import BaseCommand, ExecutionContext, print_table
from fbf.cli.commands.run_command import warn_without_supervisor
from fbf.cli.error_handling import ExitCode

_STATES = ("queued", "running", "paused", "completed", "failed", "cancelled")
_FIELDS = (
    "uuid",
    "study_name",
    "state",
    "simulations",
    "batches_completed",
    "batches_total",
    "created_at",
)


def _table_row(run: RunAnswer) -> tuple[str, ...]:
    total = run["batches_total"]
    return (
        run["uuid"],
        run["study_name"],
        run["state"],
        f"{run['units']:,}",
        f"{100 * run['batches_completed'] // total if total else 0} %",
        f"{datetime.fromisoformat(run['created_at']).astimezone(UTC):%Y-%m-%d %H:%M}",
    )


class ListCommand(BaseCommand):
    name = "list"
    help_text = "List the runs, newest first"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "--format",
            choices=["table", "json", "csv"],
            default="table",
            help="Output format (default: table)",
        )
        parser.add_argument(
            "--state", choices=["all", *_STATES], default="all", help="Only the runs in this state"
        )

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        state = None if args.state == "all" else args.state
        client = api_client(context)
        runs = [run for page in client.runs(state) for run in page["runs"]]
        if args.format == "table":
            if runs:
                headers = ("Run", "Study", "State", "Simulations", "Progress", "Created (UTC)")
                print_table(headers, map(_table_row, runs))
                warn_without_supervisor(client, runs)
            else:
                print("No runs found")
            return ExitCode.SUCCESS

        rows: list[dict[str, Any]] = [
            {name: run["units"] if name == "simulations" else run.get(name) for name in _FIELDS}
            for run in runs
        ]
        if args.format == "json":
            print(json.dumps({"runs": rows, "total": len(rows)}, indent=2, ensure_ascii=False))
        else:
            writer = csv.DictWriter(sys.stdout, _FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        return ExitCode.SUCCESS
