"""Tests for RunCommand — YAML experiment definition execution."""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fbf.core.domain import AssetClass, Dataset, MarketSnapshot
from fbf.core.domain.model.money import Currency, Money
from fbf.core.execution.pipeline.simulation import SimulationResult
from fbf.core.execution.result import ResearchExecutionResult
from fbf.core.study.plan import ResearchPlan

from fbf.cli.commands import COMMANDS
from fbf.cli.commands.run_command import RunCommand, _resolve_workers_arg
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from tests.fixtures.cli_harness import patch_cli_dataset

# ---------------------------------------------------------------------------
# Test dataset factory
# ---------------------------------------------------------------------------


def _make_snapshot(d: date) -> MarketSnapshot:
    equity = AssetClass(id="equity", name="", description="")
    bond = AssetClass(id="bond", name="", description="")
    return MarketSnapshot(
        date=d,
        index_levels={equity: Decimal("100.00"), bond: Decimal("100.00")},
        inflation=Decimal("0.00"),
        inflation_cumulative=Decimal("0.00"),
        is_ath=True,
        is_underwater=False,
        running_ath=Decimal("100.00"),
    )


def _make_dataset(num_months: int, start_year: int = 1871) -> Dataset:
    snapshots = []
    year = start_year
    month = 1
    for _ in range(num_months):
        snapshots.append(_make_snapshot(date(year, month, 1)))
        month += 1
        if month > 12:
            month = 1
            year += 1
    return Dataset(snapshots=snapshots, frequency="monthly")


# ---------------------------------------------------------------------------
# YAML template
# ---------------------------------------------------------------------------

_VALID_YAML = """\
metadata:
  name: "Test Study"
  version: "1.0"
  description: "A test study for execution"

dataset:
  identifier: "TEST_DATASET"

cohorts:
  horizon_years: [30]

allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.50, 0.75]

withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""

# Single-config, single-horizon study: exactly one unit per cohort, so every
# derivation group is a singleton and ``derived_results == 0``.  Reference
# still evaluates such plans through the canonical engine, exactly as before.
_VALID_SINGLE_UNIT_YAML = """\
metadata:
  name: "Test Single Unit Study"
  version: "1.0"
dataset:
  identifier: "TEST_DATASET"
cohorts:
  horizon_years: [30]
allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.75]
withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""

# Multi-horizon grid study: every cohort carries two horizons whose datasets
# are identity prefixes of the longest, so ``derived_results > 0`` and the
    # default routes to the Reference executor.
_VALID_GRID_YAML = """\
metadata:
  name: "Test Grid Study"
  version: "1.0"
  description: "A multi-horizon grid study for execution"

dataset:
  identifier: "TEST_DATASET"

cohorts:
  horizon_years: [3, 4]

allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.75]

withdrawal_policy:
  type: "FixedRealWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_dataset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    patch_cli_dataset(monkeypatch, tmp_path, _make_dataset(500))


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _write_yaml(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestRunCommand:
    def test_dry_run_exits_zero(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--dry-run", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Study:" in out
        assert "Cohorts:" in out
        assert "Parameters:" in out
        assert "Policies:" in out
        assert "Total Units:" in out
        assert "DRY RUN" in out

    def test_missing_file_exits_two(
        self,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        rc = main(["run", str(tmp_path / "nonexistent_study.yaml")])
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out
        assert "not found" in out.lower()

    def test_invalid_yaml_syntax_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "bad_syntax.yaml", "{invalid: yaml: [broken}")
        rc = main(["run", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out
        assert "Invalid YAML" in out

    def test_invalid_yaml_not_a_mapping_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "scalar.yaml", "just a string")
        rc = main(["run", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out

    def test_invalid_dataset_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out

    def test_invalid_experiment_definition_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        patch_cli_dataset(monkeypatch, tmp_path, _make_dataset(5))

        yaml_content = """\
metadata:
  name: "Test"
dataset:
  identifier: "TEST"
cohorts:
  horizon_years: [30]
allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.50]
withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""
        study_file = _write_yaml(tmp_path / "study.yaml", yaml_content)
        rc = main(["run", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR

    def test_dry_run_prints_plan_details(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--dry-run", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out

        assert "Test Study" in out
        assert "v1.0" in out
        assert "monthly rolling" in out
        assert "simulations" in out
        assert "allocation" in out
        assert "withdrawal" in out
        assert "No simulations executed" in out

    def test_help_text(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main(["run", "--help"])
        assert exc_info.value.code == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "run" in out.lower()
        assert "study_file" in out
        assert "--dry-run" in out
        assert "--workers" in out
        assert "--equity-allocation" not in out
        assert "--withdrawal-rate" not in out
        assert "--horizon-years" not in out

    def test_command_registered(self) -> None:
        assert "run" in COMMANDS
        assert COMMANDS["run"] is RunCommand

    def test_dry_run_without_version(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        yaml_content = """\
metadata:
  name: "No Version Study"
dataset:
  identifier: "TEST"
cohorts:
  horizon_years: [30]
allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.50]
withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""
        study_file = _write_yaml(tmp_path / "study.yaml", yaml_content)
        rc = main(["run", "--dry-run", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "No Version Study" in out
        assert "DRY RUN" in out


class TestRunCommandWorkers:
    def test_workers_1_dry_run(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--dry-run", "--workers", "1", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "DRY RUN" in out

    def test_workers_4_dry_run(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--dry-run", "--workers", "4", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "DRY RUN" in out


class TestResolveWorkersArg:
    """Direct unit tests for the CLI ``--workers`` value resolver."""

    def test_max_resolves_to_every_logical_cpu(self) -> None:
        assert _resolve_workers_arg("max") == (os.cpu_count() or 1)

    def test_max_is_case_insensitive(self) -> None:
        assert _resolve_workers_arg("MAX") == (os.cpu_count() or 1)
        assert _resolve_workers_arg("  Max ") == (os.cpu_count() or 1)

    def test_positive_integer_passes_through(self) -> None:
        assert _resolve_workers_arg("1") == 1
        assert _resolve_workers_arg("16") == 16
        assert _resolve_workers_arg(" 8 ") == 8

    def test_zero_and_negative_integers_rejected(self) -> None:
        with pytest.raises(ValueError):
            _resolve_workers_arg("0")
        with pytest.raises(ValueError):
            _resolve_workers_arg("-1")

    def test_non_numeric_values_rejected(self) -> None:
        with pytest.raises(ValueError):
            _resolve_workers_arg("abc")
        with pytest.raises(ValueError):
            _resolve_workers_arg("")
        with pytest.raises(ValueError):
            _resolve_workers_arg("3.5")


class TestRunCommandEdgeCases:
    def test_horizon_negative_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        yaml_content = """\
metadata:
  name: "Test"
dataset:
  identifier: "TEST"
cohorts:
  horizon_years: [-5]
allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.50]
withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""
        study_file = _write_yaml(tmp_path / "study.yaml", yaml_content)
        rc = main(["run", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out

    def test_empty_policies_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        yaml_content = """\
metadata:
  name: "Test"
dataset:
  identifier: "TEST"
cohorts:
  horizon_years: [30]
allocation_policy: {}
withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""
        study_file = _write_yaml(tmp_path / "study.yaml", yaml_content)
        rc = main(["run", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out


def _make_fake_simulation_result() -> SimulationResult:
    """Build a SimulationResult that satisfies the validation comparison."""
    from tests.fixtures.core_factories import make_simulation_result

    return make_simulation_result(
        success=True,
        final_wealth=Decimal("1000000"),
        months_simulated=360,
    )


def _make_fake_executor_result(plan: ResearchPlan, **kwargs: object) -> ResearchExecutionResult:
    """Build a ResearchExecutionResult that satisfies the completion summary."""
    from datetime import date

    from fbf.core.execution.pipeline.simulation import (
        ExperimentDefinition as EngineExperimentDefinition,
        ExperimentRun,
        SimulationResult,
        SimulationStatistics,
        SimulationTimeline,
    )
    from fbf.core.execution.pipeline.simulation_context import SimulationContext

    units = plan.units
    results = tuple(
        SimulationResult(
            timeline=SimulationTimeline(monthly_results=()),
            statistics=SimulationStatistics(
                final_wealth=Money(Decimal("1000000"), Currency.EUR),
                max_drawdown=0.0,
                success=True,
                failure_month=None,
                failure_state=None,
                months_simulated=360,
                execution_time_seconds=0.01,
            ),
        )
        for _ in units
    )
    contexts = tuple(
        SimulationContext(
            experiment_name="fake",
            cohort="c",
            start_date=date(2000, 1, 1),
            horizon_months=360,
            initial_wealth=Money(Decimal("1000000"), Currency.EUR),
            initial_portfolio=unit.initial_portfolio,
            dataset=unit.dataset,
            allocation_policy=unit.allocation_policy,
            withdrawal_policy=unit.withdrawal_policy,
        )
        for unit in units
    )
    engine_def = EngineExperimentDefinition(
        name=plan.experiment_definition.name,
        description="fake",
        simulation_contexts=contexts,
    )
    return ResearchExecutionResult(
        plan=plan,
        experiment_result=ExperimentRun(definition=engine_def, simulation_results=results),
    )


class TestExecutionModeSelection:
    """The CLI selects an exact execution mode explicitly and rejects
    incompatible combinations rather than silently picking one.

    Reference is the sole reference execution strategy: the default
    (no flag) and ``--reference`` both route through the Reference
    executor for every plan, derivable or not.  ``--fast-path`` is a
    separate opt-in."""

    def _capture(
        self, monkeypatch: pytest.MonkeyPatch, capture: dict[str, object], parallel: bool
    ) -> None:
        import fbf.core.execution.strategies.parallel_executor as pe

        if parallel:

            def fake_parallel(
                plan: ResearchPlan,
                max_workers: int,
                simulation_executor: object = None,
                **kwargs: object,
            ) -> ResearchExecutionResult:
                capture["executor"] = simulation_executor
                capture["workers"] = max_workers
                return _make_fake_executor_result(plan, **kwargs)

            monkeypatch.setattr(pe, "parallel_execute", fake_parallel)
        else:

            def fake_sequential(
                plan: ResearchPlan,
                simulation_executor: object = None,
                **kwargs: object,
            ) -> ResearchExecutionResult:
                capture["executor"] = simulation_executor
                return _make_fake_executor_result(plan, **kwargs)

            monkeypatch.setattr(pe, "sequential_execute", fake_sequential)

    def _capture_reference(
        self, monkeypatch: pytest.MonkeyPatch, capture: dict[str, object]
    ) -> None:
        """Capture the public dispatch used by the default/``--reference`` path.

        The CLI delegates strategy selection to ``execute_study_plan`` with
        ``ExecutionStrategy.AUTO``; Reference is the default strategy.
        """
        import fbf.core.execution as execution
        from fbf.core.execution import ExecutionOptions

        def fake_execute_study_plan(
            built: Any,
            *,
            options: ExecutionOptions | None = None,
            **kwargs: object,
        ) -> ResearchExecutionResult:
            assert options is not None
            capture["strategy"] = options.strategy
            capture["workers"] = options.workers
            plan = built.plan
            return _make_fake_executor_result(plan, **kwargs)

        monkeypatch.setattr(execution, "execute_study_plan", fake_execute_study_plan)

    def test_default_single_horizon_plan_uses_reference_executor(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A single-config, single-horizon plan without any flag routes through
        the Reference executor: Reference is the sole reference
        strategy, so non-derivable plans run through the same dispatch (each
        unit evaluated through the canonical engine inside the executor)."""
        from fbf.core.execution import ExecutionStrategy

        capture: dict[str, object] = {}
        self._capture_reference(monkeypatch, capture)
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_SINGLE_UNIT_YAML)
        rc = main(["run", "--no-persist", str(study_file)])
        assert rc == ExitCode.SUCCESS
        assert capture["strategy"] is ExecutionStrategy.AUTO

    def test_default_derivable_grid_uses_reference_executor(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A multi-horizon grid without any flag routes through the Reference
        executor by default (it benefits from horizon derivation)."""
        from fbf.core.execution import ExecutionStrategy

        capture: dict[str, object] = {}
        self._capture_reference(monkeypatch, capture)
        study_file = _write_yaml(tmp_path / "grid.yaml", _VALID_GRID_YAML)
        rc = main(["run", "--no-persist", str(study_file)])
        assert rc == ExitCode.SUCCESS
        assert capture["strategy"] is ExecutionStrategy.AUTO

    def test_reference_uses_reference_executor(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """--reference selects ReferenceSimulationExecutor."""
        from fbf.core.execution import ExecutionStrategy

        capture: dict[str, object] = {}
        self._capture_reference(monkeypatch, capture)
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--reference", "--no-persist", str(study_file)])
        assert rc == ExitCode.SUCCESS
        assert capture["strategy"] is ExecutionStrategy.AUTO

    def test_fast_path_remains_separate_opt_in(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """--fast-path still selects the fast-path executor, independently."""
        from fbf.core.execution.strategies.fast_path import FastPathSimulationExecutor

        capture: dict[str, object] = {}
        self._capture(monkeypatch, capture, parallel=False)
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--fast-path", "--no-persist", str(study_file)])
        assert rc == ExitCode.SUCCESS
        assert isinstance(capture["executor"], FastPathSimulationExecutor)

    def test_reference_conflicts_with_fast_path(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Fast-path + reference is rejected explicitly at pre-flight."""
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(
            ["run", "--reference", "--fast-path", "--no-persist", str(study_file)]
        )
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "--reference" in out
        assert "--fast-path" in out

    def test_reference_workers_parallel_preserved(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """With --workers N, slice dispatch passes the Reference executor + N."""
        from fbf.core.execution import ExecutionStrategy

        capture: dict[str, object] = {}
        self._capture_reference(monkeypatch, capture)
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(
            [
                "run",
                "--reference",
                "--workers",
                "3",
                "--no-persist",
                str(study_file),
            ]
        )
        assert rc == ExitCode.SUCCESS
        assert capture["strategy"] is ExecutionStrategy.AUTO
        assert capture["workers"] == 3

    def test_reference_reports_coverage(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The completion summary reports reference derivation counts."""
        import fbf.core.execution.strategies.reference as ref

        monkeypatch.setattr(ref, "parallel_execute", _make_fake_executor_result)
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--reference", "--no-persist", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Reference:" in out
        assert "Horizon Groups:" in out
        assert "Longest Path:" in out
        assert "Month-Work:" in out


class TestPersistenceControls:
    def test_summary_only_conflicts_with_persist(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--summary-only", "--persist-study", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        assert "--summary-only" in capsys.readouterr().out

    def test_fast_path_conflicts_with_persist(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """F1: --fast-path must not silently persist empty timelines."""
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--fast-path", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        out = capsys.readouterr().out
        assert "--fast-path" in out

    def test_fast_path_with_no_persist_reports_coverage(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """F6: the completion summary reports fast-path vs reference coverage."""
        import unittest.mock

        import fbf.core.execution.strategies.parallel_executor as pe

        repo_cls = unittest.mock.Mock()
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)
        monkeypatch.setattr(pe, "sequential_execute", _make_fake_executor_result)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--fast-path", "--no-persist", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Fast Path:" in out
        assert "Reference Path:" in out
        repo_cls.assert_not_called()

    def test_validate_requires_fast_path(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """F7: --validate without --fast-path is a pre-flight error."""
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--validate", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        assert "--fast-path" in capsys.readouterr().out

    def test_fast_path_validate_runs_and_reports(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """F7: --fast-path --validate runs the pre-flight and reports coverage."""
        import unittest.mock

        import fbf.core.execution.strategies.fast_path as fp
        import fbf.core.execution.strategies.parallel_executor as pe

        repo_cls = unittest.mock.Mock()
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)
        monkeypatch.setattr(pe, "sequential_execute", _make_fake_executor_result)
        monkeypatch.setattr(
            fp,
            "select_validation_units",
            lambda plan, max_units=8: tuple(plan.units[:2]),
        )
        monkeypatch.setattr(
            fp,
            "evaluate_closed_form",
            lambda ctx: _make_fake_simulation_result(),
        )
        monkeypatch.setattr(
            fp,
            "_evaluate_workbook_scr_path",
            lambda ctx: (Decimal("0"), True, Decimal("1000000"), None),
        )

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(
            [
                "run",
                "--fast-path",
                "--validate",
                "--no-persist",
                str(study_file),
            ]
        )
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Validation:" in out
        assert "fast-path unit(s)" in out
        repo_cls.assert_not_called()

    def test_no_persist_skips_database(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        import unittest.mock

        import fbf.core.execution.strategies.reference as ref

        repo_cls = unittest.mock.Mock()
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)
        monkeypatch.setattr(ref, "parallel_execute", _make_fake_executor_result)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--no-persist", "--summary-only", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Units Run:" in out
        repo_cls.assert_not_called()

    def test_default_persists(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        import unittest.mock

        import fbf.core.execution.strategies.parallel_executor as pe

        attempt = unittest.mock.Mock()
        attempt.result_id = "res-1"
        attempt.attempt_id = "att-1"

        repo_cls = unittest.mock.Mock()
        repo = unittest.mock.Mock()
        repo.save_experiment.return_value = "exp-1"
        repo.save_plan.return_value = "plan-1"
        repo.begin_execution.return_value = attempt
        repo.append_execution_slice.return_value = attempt
        repo_cls.return_value = repo
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)
        monkeypatch.setattr(pe, "sequential_execute", _make_fake_executor_result)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--workers", "1", str(study_file)])
        assert rc == ExitCode.SUCCESS
        repo_cls.assert_called_once()
        repo.save_experiment.assert_called_once()
        repo.save_plan.assert_called_once()
        repo.begin_execution.assert_called_once()
        repo.append_execution_slice.assert_called_once()
        repo.complete_execution.assert_called_once()
        repo.save_execution_result.assert_not_called()

    def test_persist_requests_timeline_materialization(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Persisted runs must request full timelines from the iterator."""
        import unittest.mock

        import fbf.core.execution as execution
        from fbf.core.execution import ExecutionSlice

        attempt = unittest.mock.Mock()
        attempt.result_id = "res-1"
        attempt.attempt_id = "att-1"

        repo = unittest.mock.Mock()
        repo.save_experiment.return_value = "exp-1"
        repo.save_plan.return_value = "plan-1"
        repo.begin_execution.return_value = attempt
        repo.append_execution_slice.return_value = attempt
        repo_cls = unittest.mock.Mock(return_value=repo)
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)

        captured: dict[str, object] = {}

        def fake_iter(built: Any, *, options: Any = None, **kwargs: Any) -> Any:
            assert options is not None
            captured["materialize_timeline"] = options.materialize_timeline
            captured["summary_only"] = options.summary_only
            plan = built.plan
            yield ExecutionSlice(
                start_index=0,
                result=_make_fake_executor_result(plan, **kwargs),
            )

        monkeypatch.setattr(execution, "iter_execute_study_plan", fake_iter)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--workers", "1", str(study_file)])
        assert rc == ExitCode.SUCCESS
        assert captured["materialize_timeline"] is True
        assert captured["summary_only"] is False

    def test_duplicate_study_emits_note_not_persistence_warning(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """A re-run that already exists reports a NOTE, not a misleading
        ``Persistence failed`` warning, and still exits SUCCESS."""
        import unittest.mock

        import fbf.core.execution.strategies.parallel_executor as pe
        from fbf.core.persistence.studies.sqlite.errors import DuplicateStudyError

        repo = unittest.mock.Mock()
        repo.save_experiment.side_effect = DuplicateStudyError(
            "Experiment already exists with name 'X' and revision '1.0'"
        )
        repo_cls = unittest.mock.Mock(return_value=repo)
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)
        monkeypatch.setattr(pe, "sequential_execute", _make_fake_executor_result)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--workers", "1", str(study_file)])
        assert rc == ExitCode.SUCCESS
        captured = capsys.readouterr()
        assert "WARNING: Persistence failed" not in captured.out + captured.err
        assert "Experiment already exists with this name/revision" in (
            captured.out + captured.err
        )
        repo.begin_execution.assert_not_called()

    def test_persist_appends_multiple_slices_in_order(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A plan larger than the slice target appends contiguous slices."""
        import unittest.mock

        import fbf.core.execution.strategies.parallel_executor as pe

        patch_cli_dataset(monkeypatch, tmp_path, _make_dataset(1200))

        attempt = unittest.mock.Mock()
        attempt.result_id = "res-1"
        attempt.attempt_id = "att-1"

        repo = unittest.mock.Mock()
        repo.save_experiment.return_value = "exp-1"
        repo.save_plan.return_value = "plan-1"
        repo.begin_execution.return_value = attempt
        repo.append_execution_slice.return_value = attempt
        repo_cls = unittest.mock.Mock(return_value=repo)
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)
        monkeypatch.setattr(pe, "parallel_execute", _make_fake_executor_result)

        yaml_content = """\
metadata:
  name: "Test Slice Study"
  version: "1.0"
dataset:
  identifier: "TEST_DATASET"
cohorts:
  horizon_years: [5]
allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.50, 0.75]
withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""
        study_file = _write_yaml(tmp_path / "study.yaml", yaml_content)
        rc = main(["run", "--workers", "2", str(study_file)])
        assert rc == ExitCode.SUCCESS
        calls = repo.append_execution_slice.call_args_list
        assert len(calls) >= 2
        starts = [call.args[2] for call in calls]
        lengths = [len(call.args[3]) for call in calls]
        expected_starts = []
        offset = 0
        for length in lengths:
            expected_starts.append(offset)
            offset += length
        assert starts == expected_starts
        assert len(starts) == len(set(starts))
        assert offset == repo.begin_execution.call_args.args[1]
        repo.complete_execution.assert_called_once()

    def test_streaming_append_failure_warns_and_keeps_result(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """An append failure is reported but does not discard the execution."""
        import unittest.mock

        import fbf.core.execution.strategies.parallel_executor as pe

        attempt = unittest.mock.Mock()
        attempt.result_id = "res-1"
        attempt.attempt_id = "att-1"

        repo = unittest.mock.Mock()
        repo.save_experiment.return_value = "exp-1"
        repo.save_plan.return_value = "plan-1"
        repo.begin_execution.return_value = attempt
        repo.append_execution_slice.side_effect = RuntimeError("disk full")
        repo_cls = unittest.mock.Mock(return_value=repo)
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)
        monkeypatch.setattr(pe, "sequential_execute", _make_fake_executor_result)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--workers", "1", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "WARNING: Persistence failed" in out
        repo.fail_execution.assert_called_once()
        repo.complete_execution.assert_not_called()

    def test_streaming_execution_failure_marks_attempt_failed(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A failed execution transitions the in-flight attempt to failed."""
        import unittest.mock

        import fbf.core.execution.strategies.parallel_executor as pe

        attempt = unittest.mock.Mock()
        attempt.result_id = "res-1"
        attempt.attempt_id = "att-1"

        repo = unittest.mock.Mock()
        repo.save_experiment.return_value = "exp-1"
        repo.save_plan.return_value = "plan-1"
        repo.begin_execution.return_value = attempt
        repo_cls = unittest.mock.Mock(return_value=repo)
        monkeypatch.setattr("fbf.cli.commands.run_command.SQLiteRepository", repo_cls)

        def _boom(plan: ResearchPlan, **kwargs: object) -> ResearchExecutionResult:
            raise RuntimeError("engine exploded")

        monkeypatch.setattr(pe, "sequential_execute", _boom)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML)
        rc = main(["run", "--workers", "1", str(study_file)])
        assert rc == ExitCode.ERROR
        repo.fail_execution.assert_called_once()
        repo.complete_execution.assert_not_called()

    def test_progress_display_silent_on_non_tty(self) -> None:
        import io

        from fbf.cli.progress import ProgressDisplay

        stream = io.StringIO()
        display = ProgressDisplay(total=10, stream=stream)
        assert display.enabled is False
        display.update(5, 10)
        display.finish()
        assert stream.getvalue() == ""
