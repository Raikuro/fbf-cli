"""Test harness helpers for CLI invocations against synthetic datasets."""

from __future__ import annotations

import argparse
import importlib
from dataclasses import replace
from pathlib import Path

import pytest
from fbf.core.domain.model.dataset import Dataset

from fbf.cli.commands.base import ExecutionContext

_CLI_MAIN = importlib.import_module("fbf.cli.main")


def inject_data_dir(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path
) -> None:
    """Give CLI invocations an explicit data directory when none is supplied."""
    original = _CLI_MAIN._create_context

    def _create_context(args: argparse.Namespace) -> ExecutionContext:
        context: ExecutionContext = original(args)
        if context.data_dir is None:
            return replace(context, data_dir=str(data_dir))
        return context

    monkeypatch.setattr(_CLI_MAIN, "_create_context", _create_context)


def patch_canonical_dataset(
    monkeypatch: pytest.MonkeyPatch, dataset: Dataset
) -> None:
    """Replace the canonical CSV loader with an in-memory dataset."""
    monkeypatch.setattr(
        "fbf.core.study.builder.load_canonical_dataset",
        lambda _data_dir: dataset,
    )


def patch_cli_dataset(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, dataset: Dataset
) -> None:
    """Prepare a CLI invocation with both a data directory and dataset."""
    inject_data_dir(monkeypatch, data_dir)
    patch_canonical_dataset(monkeypatch, dataset)
