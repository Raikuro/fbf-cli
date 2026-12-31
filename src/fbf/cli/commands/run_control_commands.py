"""Commands that read or change the state of one run."""

from __future__ import annotations

import argparse
from uuid import UUID

from fbf.cli.api_client import ApiClient, RunAnswer, api_client
from fbf.cli.commands.base import BaseCommand, ExecutionContext, print_fields
from fbf.cli.commands.run_command import print_run, warn_without_supervisor
from fbf.cli.error_handling import CommandError, ExitCode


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
    if run["state"] in ("paused", "failed"):
        print(f"Continue it with: fbf resume {run['uuid']}")


class _RunCommand(BaseCommand):
    """A command that takes a run, asks the service once, and prints the state."""

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("uuid", type=UUID, help="UUID of the run")

    def ask(self, client: ApiClient, uuid: UUID) -> RunAnswer:
        raise NotImplementedError

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        client = api_client(context)
        run = self.ask(client, args.uuid)
        _print_status(run)
        warn_without_supervisor(client, [run])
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


class DeleteCommand(BaseCommand):
    name = "delete"
    help_text = "Delete a run that has ended, with its results. It cannot be undone"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("uuid", type=UUID, help="UUID of the run")
        parser.add_argument("--yes", action="store_true", help="Do not ask for confirmation")

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        client = api_client(context)
        run = client.run(args.uuid)
        if run["state"] in ("queued", "running", "paused"):
            raise CommandError(
                f"run {args.uuid} is {run['state']}, and only a run that has ended can be deleted. "
                f"To end it: fbf cancel {args.uuid}",
                ExitCode.ERROR,
            )
        if not args.yes:
            print_run(run)
            try:
                answer = input("Delete this run and its results? This cannot be undone. [y/N] ")
            except EOFError:
                print()
                raise CommandError(
                    "nobody confirmed it. To delete without a question, use --yes", ExitCode.ERROR
                ) from None
            if answer.strip().lower() not in ("y", "yes"):
                print("Nothing was deleted")
                return ExitCode.SUCCESS
        client.delete(args.uuid)
        print(f"Deleted run {args.uuid}")
        return ExitCode.SUCCESS
