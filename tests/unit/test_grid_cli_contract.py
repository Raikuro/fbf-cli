"""Black-box grid-output contracts relocated from the former Core test file.

These assertions belong to CLI: they validate command selection and observable
terminal output, while Core keeps the underlying derivation-equivalence tests.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fbf.core.domain import AssetClass, Dataset, MarketSnapshot

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.fixtures.cli_harness import patch_cli_dataset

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
    return Dataset(snapshots=snapshots, frequency="monthly")


@pytest.fixture
def grid_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    patch_cli_dataset(monkeypatch, tmp_path, _dataset())
    path = tmp_path / "grid.yaml"
    path.write_text(_GRID_YAML, encoding="utf-8")
    return path


def _run(path: Path, *flags: str) -> int:
    return main(["run", *flags, "--workers", "1", "--no-persist", "--summary-only", str(path)])


def test_grid_prints_backend_and_per_cell(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file) == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Backend:        FAST (Numba)" in output
    assert "Per-Cell Results (grid):" in output
    assert "horizon_years=3" in output and "horizon_years=4" in output


def test_default_grid_reports_fast_backend(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file) == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Backend:        FAST (Numba)" in output
    assert "Per-Cell Results (grid):" in output


def test_default_single_horizon_reports_fast_backend(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    grid_file.write_text(_SINGLE_YAML, encoding="utf-8")
    assert _run(grid_file) == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Backend:        FAST (Numba)" in output


def test_grid_cell_layout_keeps_ern_axes_first(
    grid_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(grid_file) == ExitCode.SUCCESS
    cells = [line for line in capsys.readouterr().out.splitlines() if line.startswith("cell: ")]
    assert len(cells) == 2
    for cell in cells:
        names = [part.split("=", 1)[0] for part in cell.split()[1:4]]
        assert names == ["equity_allocation", "withdrawal_rate", "horizon_years"]


@pytest.mark.parametrize("flag", ["--reference", "--fast-path", "--validate"])
def test_removed_execution_mode_flags_are_rejected(
    grid_file: Path, flag: str
) -> None:
    with pytest.raises(SystemExit) as excinfo:
        _run(grid_file, flag)
    assert excinfo.value.code == 2
