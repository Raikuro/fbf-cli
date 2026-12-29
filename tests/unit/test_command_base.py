"""Tests for BaseCommand and ExecutionContext."""

from __future__ import annotations

import argparse

import pytest

from fbf.cli.commands.base import BaseCommand, ExecutionContext
from fbf.cli.settings import Settings


class TestBaseCommand:
    def test_execute_raises_not_implemented(self) -> None:
        cmd = BaseCommand()
        ctx = ExecutionContext(settings=Settings())
        args = argparse.Namespace()
        with pytest.raises(NotImplementedError):
            cmd.execute(ctx, args)

    def test_configure_parser_is_noop_by_default(self) -> None:
        cmd = BaseCommand()
        parser = argparse.ArgumentParser()
        cmd.configure_parser(parser)
        assert True  # No exception means it's a no-op

    def test_name_and_help_text_default_to_empty(self) -> None:
        assert BaseCommand.name == ""
        assert BaseCommand.help_text == ""


class TestExecutionContext:
    def test_construction(self) -> None:
        settings = Settings(api_url="http://127.0.0.1:9000")
        ctx = ExecutionContext(settings=settings)
        assert ctx.settings == settings

    def test_frozen_immutable(self) -> None:
        ctx = ExecutionContext(settings=Settings())
        with pytest.raises(AttributeError):
            ctx.settings = Settings()  # type: ignore[misc]
