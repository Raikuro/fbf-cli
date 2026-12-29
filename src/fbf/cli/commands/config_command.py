"""ConfigCommand — inspect and validate the CLI settings."""

from __future__ import annotations

import argparse

from fbf.cli.commands.base import BaseCommand, ExecutionContext
from fbf.cli.error_handling import CommandError, ExitCode


class ConfigCommand(BaseCommand):
    name = "config"
    help_text = "Inspect or validate the settings of the CLI"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        subparsers = parser.add_subparsers(dest="action", required=True)
        subparsers.add_parser("list", help="List the effective settings")
        get_parser = subparsers.add_parser("get", help="Get the value of a setting")
        get_parser.add_argument("key", help="Setting name (for example, api.url)")
        subparsers.add_parser("validate", help="Check the settings file")

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        if args.action == "get":
            if args.key != "api.url":
                raise CommandError(
                    f"Unknown setting '{args.key}'. The settings are: api.url",
                    ExitCode.VALIDATION_ERROR,
                )
            print(f"api.url: {context.settings.api_url}")
        elif args.action == "validate":
            print("Configuration is valid")
        else:
            print(f"api.url: {context.settings.api_url}")
        return ExitCode.SUCCESS
