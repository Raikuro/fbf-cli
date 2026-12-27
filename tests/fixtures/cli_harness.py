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
    """Replace the ERN dataset preparation with an in-memory dataset."""
    from types import SimpleNamespace

    monkeypatch.setattr(
        "fbf.core.study.builder.prepare_ern_dataset",
        lambda *_args, **_kwargs: SimpleNamespace(dataset=dataset, metadata=None),
    )


def patch_cli_dataset(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, dataset: Dataset
) -> None:
    """Prepare a CLI invocation with both a data directory and dataset."""
    inject_data_dir(monkeypatch, data_dir)
    patch_canonical_dataset(monkeypatch, dataset)


def write_canonical_bundle(data_dir: Path) -> None:
    """Write a minimal canonical ERN dataset bundle to ``data_dir``.

    The series are synthetic (constant returns); the intent is to exercise the
    real dataset loader and the persistence reconstruction path, not ERN
    semantics.  Coverage follows Core's historical window so plans can be
    built and reloaded end to end.
    """
    rows = ["date,value"]
    year, month = 1871, 2
    while (year, month) <= (2026, 6):
        rows.append(f"{year}-{month:02d}-01,0.005")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    text = "\n".join(rows) + "\n"
    for filename in ("spx_tr_real.csv", "spx_tr.csv", "bond_10y_tr_real.csv"):
        (data_dir / filename).write_text(text, encoding="utf-8")
    # Core requires a CPI observation for every month, plus the preceding one.
    cpi_text = text.replace(",0.005", ",1.0").replace(
        "date,value\n", "date,value\n1871-01-01,1.0\n"
    )
    (data_dir / "cpi.csv").write_text(cpi_text, encoding="utf-8")
