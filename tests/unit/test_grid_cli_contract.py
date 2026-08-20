"""Black-box grid-output contracts relocated from the former Core test file.

These assertions belong to CLI: they validate command selection and observable
terminal output, while Core keeps the underlying chaining-equivalence tests.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fbf.core.domain import AssetClass, Dataset, MarketSnapshot
from fbf.core.persistence.studies.sqlite import DefaultDatasetResolver

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

_GRID_YAML = """\
metadata:
  name: "Grid CLI Contract"
dataset:
  identifier: "TEST_GRID"
cohorts:
  horizon_years: [3, 4]
allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.5]
withdrawal_policy:
  type: "FixedRealWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""

_SINGLE_YAML = _GRID_YAML.replace("[3, 4]", "[4]")


def _dataset(months: int = 96) -> Dataset:
    equity = AssetClass(id="equity", name="", description="")
    bond = AssetClass(id="bond", name="", description="")
    snapshots = []
    year, month = 2000, 1
    for _ in range(months):
        snapshots.append(
            MarketSnapshot(
                date=date(year, month, 1),
                index_levels={equity: Decimal("100"), bond: Decimal("100")},
                inflation=Decimal("0"),
                inflation_cumulative=Decimal("0"),
                is_ath=True,
                is_underwater=False,
                running_ath=Decimal("100"),
            )
        )
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return Dataset(snapshots=snapshots, frequency="monthly", version="1.0")


@pytest.fixture
def grid_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(DefaultDatasetResolver, "resolve", lambda _self, _id: _dataset())
    path = tmp_path / "grid.yaml"
    path.write_text(_GRID_YAML, encoding="utf-8")
    return path


def _run(path: Path, *flags: str) -> int:
    return main(["run", *flags, "--workers", "1", "--no-persist", "--summary-only", str(path)])


def test_fast_path_grid_prints_chaining_and_per_cell(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file, "--fast-path") == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Fast Path:" in output
    assert "Chained Groups:" in output
    assert "Per-Cell Results (grid):" in output
    assert "horizon_years=3" in output and "horizon_years=4" in output


def test_default_grid_reports_reference_chaining(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file) == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Reference Chained:" in output
    assert "Longest Path:" in output
    assert "Per-Cell Results (grid):" in output


def test_default_single_horizon_reports_reference_chaining(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    grid_file.write_text(_SINGLE_YAML, encoding="utf-8")
    assert _run(grid_file) == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Reference Chained:" in output
    assert "Chained Groups:" in output


def test_grid_cell_layout_keeps_ern_axes_first(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file) == ExitCode.SUCCESS
    cells = [line for line in capsys.readouterr().out.splitlines() if line.startswith("cell: ")]
    assert len(cells) == 2
    for cell in cells:
        names = [part.split("=", 1)[0] for part in cell.split()[1:4]]
        assert names == ["equity_allocation", "withdrawal_rate", "horizon_years"]


def test_explicit_reference_chained_grid_has_same_public_summary(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file, "--reference-chained") == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Reference Chained:" in output
    assert "Month-Work:" in output
    assert "Per-Cell Results (grid):" in output


def test_reference_chained_and_fast_path_are_rejected(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file, "--reference-chained", "--fast-path") == ExitCode.VALIDATION_ERROR
    output = capsys.readouterr().out
    assert "--reference-chained" in output and "--fast-path" in output


def test_default_and_explicit_reference_chained_emit_identical_cells(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file) == ExitCode.SUCCESS
    default_cells = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("cell: ")
    ]
    assert _run(grid_file, "--reference-chained") == ExitCode.SUCCESS
    explicit_cells = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("cell: ")
    ]
    assert explicit_cells == default_cells
