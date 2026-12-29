"""Commands that read or change the state of one run."""

from __future__ import annotations

import argparse
from uuid import UUID

from fbf.cli.api_client import ApiClient, RunAnswer
from fbf.cli.commands.base import BaseCommand, ExecutionContext, print_fields
from fbf.cli.commands.config_command import api_client
from fbf.cli.commands.run_command import print_run
from fbf.cli.error_handling import ExitCode


def _print_status(run: RunAnswer) -> None:
    print_run(run)
    completed, total = run["batches_completed"], run["batches_total"]
    percentage = 100 * completed // total if total else 0
    print_fields(
        {
            "Progress": f"{completed:,} of {total:,} batches ({percentage} %)",
            "Created": run["created_at"],
            "Started": run["started_at"],
            "Finished": run["finished_at"],
            "Error": run["error"],
        }
    )
    if run["state"] == "queued":
        print('It waits for a worker. If it does not start, check that "fbf-api work" is running.')
    elif run["state"] in ("paused", "failed"):
        print(f"Continue it with: fbf resume {run['uuid']}")


class _RunCommand(BaseCommand):
    """A command that takes a run, asks the service once, and prints the state."""

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("uuid", type=UUID, help="UUID of the run")

    def ask(self, client: ApiClient, uuid: UUID) -> RunAnswer:
        raise NotImplementedError

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        _print_status(self.ask(api_client(context), args.uuid))
        return ExitCode.SUCCESS


class StatusCommand(_RunCommand):
    name = "status"
    help_text = "Show the state of a run"

    def ask(self, client: ApiClient, uuid: UUID) -> RunAnswer:
        return client.run(uuid)


class PauseCommand(_RunCommand):
    name = "pause"
    help_text = "Pause a run when its current batches end"

    def ask(self, client: ApiClient, uuid: UUID) -> RunAnswer:
        return client.pause(uuid)


class ResumeCommand(_RunCommand):
    name = "resume"
    help_text = "Continue a paused or failed run"

    def ask(self, client: ApiClient, uuid: UUID) -> RunAnswer:
        return client.resume(uuid)


class CancelCommand(_RunCommand):
    name = "cancel"
    help_text = "Cancel a run. This is final: it cannot be resumed"

    def ask(self, client: ApiClient, uuid: UUID) -> RunAnswer:
        return client.cancel(uuid)
