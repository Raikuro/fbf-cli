"""ExportCommand — write the results of a completed run to a file.

The service writes the CSV of the simulations and of the summary, and the command saves it as it
arrives: a run can have millions of lines. The other files are written here, row by row.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, TextIO
from uuid import UUID

from fbf.cli.api_client import ApiClient, ConfigurationAnswer, api_client
from fbf.cli.commands.base import BaseCommand, ExecutionContext, parameter_text, print_fields
from fbf.cli.error_handling import CommandError, ExitCode

_COHORTS_PER_REQUEST = 100  # the most that the service gives

type _Row = Mapping[str, Any]


def _check_all_received(uuid: UUID, received: int, expected: int) -> None:
    """Refuse an incomplete export: the run can be deleted while it is read."""
    if received != expected:
        raise CommandError(
            f"fbf-api gave {received:,} of the {expected:,} simulations of run {uuid}",
            ExitCode.ERROR,
        )


def _outcomes(client: ApiClient, uuid: UUID, chosen: list[ConfigurationAnswer]) -> Iterator[_Row]:
    parameters = _parameter_columns(chosen)
    only = chosen[0]["configuration_index"] if len(chosen) == 1 else None
    received = 0
    for page in client.outcomes(uuid, only):
        received += len(page["outcomes"])
        for outcome in page["outcomes"]:
            index = outcome["configuration_index"]
            yield {
                "configuration_index": index,
                **parameters[index],
                "cohort_index": outcome["cohort_index"],
                "cohort_date": outcome["cohort_date"],
                "success": outcome["success"],
                "failure_month": outcome["failure_month"],
                "failure_state": outcome["failure_state"],
                "final_wealth": outcome["final_wealth"],
                "max_drawdown": outcome["max_drawdown"],
                "months_simulated": outcome["months_simulated"],
            }
    _check_all_received(uuid, received, sum(item["simulations"] for item in chosen))


def _summary(client: ApiClient, uuid: UUID, chosen: list[ConfigurationAnswer]) -> Iterator[_Row]:
    parameters = _parameter_columns(chosen)
    for item in chosen:
        simulations, successes = item["simulations"], item["successes"]
        yield {
            "configuration_index": item["configuration_index"],
            **parameters[item["configuration_index"]],
            "simulations": simulations,
            "successes": successes,
            "success_rate": round(successes / simulations, 4) if simulations else None,
            "lowest_final_wealth": item["lowest_final_wealth"],
            "median_final_wealth": item["median_final_wealth"],
            "highest_final_wealth": item["highest_final_wealth"],
            "currency": item["currency"],
        }


def _months(client: ApiClient, uuid: UUID, chosen: list[ConfigurationAnswer]) -> Iterator[_Row]:
    (item,) = chosen
    total = item["simulations"]  # one for each cohort, because the run is completed
    received = 0
    for first in range(0, total, _COHORTS_PER_REQUEST):
        count = min(_COHORTS_PER_REQUEST, total - first)
        answer = client.trajectories(uuid, item["configuration_index"], first, count)
        received += len(answer["cohorts"])
        for cohort in answer["cohorts"]:
            for month in cohort["months"]:
                yield {
                    "cohort_index": cohort["cohort_index"],
                    "cohort_date": cohort["cohort_date"],
                    **month,
                }
    _check_all_received(uuid, received, total)


_ROWS = {"outcomes": _outcomes, "summary": _summary, "months": _months}


def _parameter_columns(chosen: list[ConfigurationAnswer]) -> dict[int, _Row]:
    """Return the parameters of each configuration, and ``None`` for those of others."""
    names = dict.fromkeys(name for item in chosen for name in item["parameters"])
    return {
        item["configuration_index"]: {name: item["parameters"].get(name) for name in names}
        for item in chosen
    }


def _write_csv(file: TextIO, rows: Iterator[_Row]) -> int:
    writer = csv.writer(file, lineterminator="\n")
    count = 0
    for count, row in enumerate(rows, start=1):
        if count == 1:
            writer.writerow(row)
        writer.writerow("" if value is None else parameter_text(value) for value in row.values())
    return count


def _save_csv(path: Path, chunks: Iterator[bytes]) -> int:
    """Save the CSV of the service, and return its number of rows."""
    lines = 0
    with path.open("wb") as file:
        for chunk in chunks:
            file.write(chunk)
            lines += chunk.count(b"\n")  # no value has a line break
    return lines - 1  # the header


def _write_json(file: TextIO, rows: Iterator[_Row], header: dict[str, str]) -> int:
    file.write(json.dumps(header, ensure_ascii=False)[:-1] + ', "rows": [')
    count = 0
    for count, row in enumerate(rows, start=1):
        file.write("\n" if count == 1 else ",\n")
        file.write(json.dumps(row, ensure_ascii=False))
    file.write("\n]}\n")
    return count


class ExportCommand(BaseCommand):
    name = "export"
    help_text = "Write the results of a completed run to a CSV or JSON file"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("uuid", type=UUID, help="UUID of the run")
        parser.add_argument(
            "--data",
            choices=list(_ROWS),
            default="outcomes",
            help="One row for each simulation (outcomes, the default), for each configuration "
            "(summary), or for each month of one configuration (months)",
        )
        parser.add_argument(
            "--configuration",
            type=int,
            metavar="INDEX",
            help="Only this configuration. The summary has the indexes",
        )
        parser.add_argument(
            "--format", choices=["csv", "json"], default="csv", help="File format (default: csv)"
        )
        parser.add_argument(
            "--output",
            type=Path,
            default=Path("results"),
            help="File, or directory if it has no suffix (default: ./results/)",
        )

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        if args.data == "months" and args.configuration is None:
            raise CommandError("--data months needs --configuration", ExitCode.VALIDATION_ERROR)
        client = api_client(context)
        results = client.results(args.uuid)
        if not results["complete"]:
            raise CommandError(f"run {args.uuid} is not completed", ExitCode.ERROR)
        chosen = [
            item
            for item in results["configurations"]
            if args.configuration in (None, item["configuration_index"])
        ]
        if not chosen:
            raise CommandError(
                f"run {args.uuid} has no configuration {args.configuration}",
                ExitCode.VALIDATION_ERROR,
            )
        path: Path = args.output
        if path.is_dir() or not path.suffix:
            path = path / f"{args.uuid}_{args.data}.{args.format}"
        path = path.resolve()  # to write where a link points, and keep the link
        # A failure halfway must not leave half a file, nor change an older one.
        temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                if args.format == "csv" and args.data != "months":
                    chunks = client.csv(args.uuid, args.data, args.configuration)
                    count = _save_csv(temporary, chunks)
                else:
                    with temporary.open("w", encoding="utf-8", newline="") as file:
                        rows = _ROWS[args.data](client, args.uuid, chosen)
                        if args.format == "csv":
                            count = _write_csv(file, rows)
                        else:
                            header = {
                                "run": str(args.uuid),
                                "study_name": client.run(args.uuid)["study_name"],
                                "data": args.data,
                            }
                            count = _write_json(file, rows, header)
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        except OSError as error:
            raise CommandError(f"Cannot write {path}: {error.strerror}", ExitCode.ERROR) from error
        print_fields({"Output": str(path), "Rows": f"{count:,}"})
        return ExitCode.SUCCESS
