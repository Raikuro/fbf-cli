"""CLI entry point — parser, dispatch, and error handling."""

from __future__ import annotations

import argparse
import sys
from importlib.metadata import version

from fbf.cli.commands import COMMANDS
from fbf.cli.commands.base import ExecutionContext
from fbf.cli.error_handling import ExitCode, handle_exception
from fbf.cli.settings import load_settings


def _get_version() -> str:
    try:
        return version("fbf-cli")
    except Exception:
        return "0.1.0.dev0"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fbf",
        description="FIRE Backtesting Framework CLI",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Print version and exit",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to the settings file (default: fbf-cli.toml in the repository)",
    )
    subparsers = parser.add_subparsers(dest="command", title="Commands")
    for name, cmd_cls in sorted(COMMANDS.items()):
        sub = subparsers.add_parser(name, help=cmd_cls.help_text)
        cmd_cls().configure_parser(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.version:
        print(_get_version())
        return ExitCode.SUCCESS

    if args.command is None:
        parser.print_help()
        return ExitCode.SUCCESS

    cmd_cls = COMMANDS.get(args.command)
    if cmd_cls is None:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        return ExitCode.VALIDATION_ERROR

    try:
        context = ExecutionContext(settings=load_settings(args.config))
        return cmd_cls().execute(context, args)
    except KeyboardInterrupt:
        print(file=sys.stderr)
        return ExitCode.INTERRUPTED
    except Exception as exc:
        return handle_exception(exc)
