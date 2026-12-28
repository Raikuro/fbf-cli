"""Tests for CompareCommand — compare generated parameter configurations."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fbf.core.domain.model.asset import AssetClass
from fbf.core.domain.model.dataset import Dataset
from fbf.core.domain.model.market_snapshot import MarketSnapshot
from fbf.core.domain.model.money import Currency, Money
from fbf.core.domain.model.portfolio import Portfolio
from fbf.core.domain.policies import ConstantAllocationPolicy, ConstantWithdrawalPolicy
from fbf.core.execution.pipeline.simulation import (
    ExperimentDefinition as EngineExperimentDefinition,
    ExperimentRun as EngineExperimentRun,
    SimulationResult,
    SimulationStatistics,
    SimulationTimeline,
)
from fbf.core.execution.pipeline.simulation_context import SimulationContext
from fbf.core.execution.result import ResearchExecutionResult
from fbf.core.study.internal.cohort.specification import CohortSpecification
from fbf.core.study.internal.experiment.definition import (
    ExperimentDefinition as ResearchExperimentDefinition,
)
from fbf.core.study.internal.parameter.configuration import ParameterConfiguration
from fbf.core.study.plan import PlannedSimulationUnit, ResearchPlan

from fbf.cli.commands import COMMANDS
from fbf.cli.commands.compare_command import (
    CompareCommand,
    _canonical_param_key,
    _config_matches,
    _extract_evaluation_results,
    _format_metric,
    _parse_strategy_filter,
)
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
# Simulation result factory
# ---------------------------------------------------------------------------

_NULL_PORTFOLIO = Portfolio(holdings=())
_ASSET = AssetClass(id="test", name="Test", description="")


def _make_simulation_result(
    success: bool,
    final_wealth: Decimal,
    max_drawdown: float | None = 0.0,
) -> SimulationResult:
    return SimulationResult(
        timeline=SimulationTimeline(monthly_results=()),
        statistics=SimulationStatistics(
            final_wealth=Money(final_wealth, Currency.EUR),
            max_drawdown=max_drawdown,
            success=success,
            failure_month=None,
            failure_state=None,
            months_simulated=360,
            execution_time_seconds=0.1,
        ),
    )


# ---------------------------------------------------------------------------
# ResearchPlan + ResearchExecutionResult factory
# ---------------------------------------------------------------------------


def _make_plan_unit(
    param_value: str,
    dataset: Dataset | None = None,
) -> PlannedSimulationUnit:
    if dataset is None:
        dataset = _make_dataset(400)
    return PlannedSimulationUnit(
        cohort=CohortSpecification(start_date=date(1871, 1, 1), id="1871-01-01"),
        parameter_config=ParameterConfiguration(
            values={"equity_allocation": param_value}
        ),
        allocation_policy=ConstantAllocationPolicy(Decimal(param_value)),
        withdrawal_policy=ConstantWithdrawalPolicy(Decimal("0.04")),
        initial_portfolio=_NULL_PORTFOLIO,
        dataset=dataset,
    )


def _make_research_plan(
    equity_values: list[Decimal],
    name: str = "test",
) -> ResearchPlan:
    full_dataset = _make_dataset(400)
    # Single cohort at origin; slice once for horizon=360
    sliced_dataset = full_dataset.slice(date(1871, 1, 1), 360)
    experiment_def = ResearchExperimentDefinition(
        name=name,
        description=f"Test: {name}",
        dataset=full_dataset,
        horizon_months=360,
        initial_wealth=Money(Decimal("1000000"), Currency.EUR),
        cohorts=(
            CohortSpecification(start_date=date(1871, 1, 1), id="1871-01-01"),
        ),
        allocation_policies=(ConstantAllocationPolicy(Decimal("0.75")),),
        withdrawal_policies=(ConstantWithdrawalPolicy(Decimal("0.04")),),
    )
    units = tuple(
        _make_plan_unit(param_value=str(v), dataset=sliced_dataset)
        for v in equity_values
    )
    return ResearchPlan(experiment_definition=experiment_def, units=units)


def _make_execution_result(
    plan: ResearchPlan,
    outcomes: Sequence[tuple[bool, Decimal, float | None]],
) -> ResearchExecutionResult:
    contexts = []
    for unit in plan.units:
        cohort_id = unit.cohort.id
        assert cohort_id is not None
        contexts.append(
            SimulationContext(
                experiment_name="test",
                cohort=cohort_id,
                start_date=unit.cohort.start_date,
                horizon_months=360,
                initial_wealth=Money(Decimal("1000000"), Currency.EUR),
                initial_portfolio=unit.initial_portfolio,
                dataset=_make_dataset(400),
                allocation_policy=unit.allocation_policy,
                withdrawal_policy=unit.withdrawal_policy,
            )
        )
    engine_def = EngineExperimentDefinition(
        name="test",
        description="test",
        simulation_contexts=tuple(contexts),
    )
    sim_results = tuple(
        _make_simulation_result(success, fw, dd)
        for success, fw, dd in outcomes
    )
    engine_run = EngineExperimentRun(
        definition=engine_def,
        simulation_results=sim_results,
    )
    return ResearchExecutionResult(plan=plan, experiment_result=engine_run)


# ---------------------------------------------------------------------------
# YAML templates
# ---------------------------------------------------------------------------

_VALID_YAML_TWO_STRATEGIES = """\
metadata:
  name: "Compare Test Study"
  version: "1.0"
  description: "A test study for comparison"

dataset:
  identifier: "TEST_DATASET"

cohorts:
  horizon_years: [30]

allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.60, 0.75]

withdrawal_policy:
  type: "FixedRealWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""

_VALID_YAML_THREE_STRATEGIES = """\
metadata:
  name: "Compare Test Study"
  version: "1.0"
  description: "A test study for comparison"

dataset:
  identifier: "TEST_DATASET"

cohorts:
  horizon_years: [30]

allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.50, 0.60, 0.75]

withdrawal_policy:
  type: "FixedRealWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""

_VALID_YAML_TWO_AXES = """\
metadata:
  name: "Compare Test Study"
  version: "1.0"

dataset:
  identifier: "TEST_DATASET"

cohorts:
  horizon_years: [30]

allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.60, 0.75]

withdrawal_policy:
  type: "FixedRealWithdrawalPolicy"
  withdrawal_rate: [0.04, 0.05]
"""

_VALID_YAML_SINGLE_STRATEGY = """\
metadata:
  name: "Compare Test Study"
  version: "1.0"

dataset:
  identifier: "TEST_DATASET"

cohorts:
  horizon_years: [30]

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


def _generate_outcomes(plan: ResearchPlan) -> list[tuple[bool, Decimal, float]]:
    outcomes = []
    for i in range(len(plan.units)):
        if i % 2 == 0:
            outcomes.append((True, Decimal("1200000"), 0.283))
        else:
            outcomes.append((True, Decimal("1100000"), 0.321))
    return outcomes


@pytest.fixture
def mock_execute_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mock the single production plan orchestrator."""

    def _mock_execute_plan(plan: ResearchPlan, **kwargs: Any) -> ResearchExecutionResult:
        outcomes = _generate_outcomes(plan)
        return _make_execution_result(plan, outcomes)

    import fbf.core.execution as execution

    monkeypatch.setattr(execution, "execute_plan", _mock_execute_plan)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_yaml(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def _expected_metric_strings(
    outcomes: Sequence[tuple[bool, Decimal, float | None]],
) -> tuple[str, str, str, str]:
    count = Decimal(len(outcomes))
    success_rate = sum(
        (Decimal("1") if success else Decimal("0") for success, _, _ in outcomes),
        Decimal("0"),
    ) / count
    final_wealth = sum((wealth for _, wealth, _ in outcomes), Decimal("0")) / count
    drawdowns = [
        Decimal(str(drawdown))
        for _, _, drawdown in outcomes
        if drawdown is not None
    ]
    worst_drawdown = max(drawdowns) if drawdowns else None
    mean_max_drawdown = (
        sum(drawdowns, Decimal("0")) / Decimal(len(drawdowns))
        if drawdowns
        else None
    )
    return (
        _format_metric("success_rate", success_rate),
        _format_metric("final_wealth", final_wealth),
        _format_metric("worst_drawdown", worst_drawdown),
        _format_metric("mean_max_drawdown", mean_max_drawdown),
    )


def _parse_strategy_rows(output: str) -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    for line in output.splitlines():
        if "\u2502" not in line:
            continue
        cells = [cell.strip() for cell in line.split("\u2502")]
        if len(cells) == 6 and cells[0].isdigit():
            rows[cells[1]] = cells
    return rows


def _parse_diagnostics(output: str) -> dict[str, int]:
    diagnostics: dict[str, int] = {}
    for line in output.splitlines():
        stripped = line.strip()
        if ":count: " not in stripped:
            continue
        key, _, value = stripped.rpartition(": ")
        diagnostics[key] = int(value)
    return diagnostics


# ===================================================================
# Tests: Helper functions
# ===================================================================


class TestCanonicalParamKey:
    def test_single_axis(self) -> None:
        config = ParameterConfiguration(values={"equity_allocation": 0.75})
        assert _canonical_param_key(config) == "equity_allocation=0.75"

    def test_multi_axis_sorted(self) -> None:
        config = ParameterConfiguration(
            values={"equity_allocation": 0.75, "glidepath_duration": 10}
        )
        result = _canonical_param_key(config)
        parts = result.split(";")
        assert len(parts) == 2
        assert parts[0] == "equity_allocation=0.75"
        assert parts[1] == "glidepath_duration=10"

    def test_string_value(self) -> None:
        config = ParameterConfiguration(values={"type": "aggressive"})
        assert _canonical_param_key(config) == "type=aggressive"


class TestParseStrategyFilter:
    def test_numeric_value_parsed_as_float(self) -> None:
        assert _parse_strategy_filter("equity_allocation=0.75") == (
            "equity_allocation",
            0.75,
        )

    def test_string_value_kept(self) -> None:
        assert _parse_strategy_filter("type=aggressive") == ("type", "aggressive")

    def test_missing_equals_sign_raises(self) -> None:
        with pytest.raises(ValueError):
            _parse_strategy_filter("equity_allocation")

    def test_empty_value_raises(self) -> None:
        with pytest.raises(ValueError):
            _parse_strategy_filter("equity_allocation=")


class TestConfigMatches:
    def test_match_single_constraint(self) -> None:
        config = ParameterConfiguration(values={"equity_allocation": 0.75})
        assert _config_matches(config, [("equity_allocation", 0.75)])

    def test_mismatch_single_constraint(self) -> None:
        config = ParameterConfiguration(values={"equity_allocation": 0.60})
        assert not _config_matches(config, [("equity_allocation", 0.75)])

    def test_all_constraints_required(self) -> None:
        config = ParameterConfiguration(
            values={"equity_allocation": 0.75, "withdrawal_rate": 0.04}
        )
        constraints = [("equity_allocation", 0.75), ("withdrawal_rate", 0.05)]
        assert not _config_matches(config, constraints)

    def test_absent_parameter_does_not_match(self) -> None:
        config = ParameterConfiguration(values={"glidepath_duration": 10})
        assert not _config_matches(config, [("equity_allocation", 0.6)])


def test_strategy_filter_skips_glidepaths_without_equity_allocation(
    tmp_path: Path,
    mock_dataset: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    study = _write_yaml(
        tmp_path / "mixed.yaml",
        '''\
metadata: {name: "Mixed Configurations"}
dataset: {identifier: "TEST_DATASET"}
cohorts: {horizon_years: [3]}
allocation_policy:
  type: "GlidepathAllocationPolicy"
  configurations:
    - {type: "ConstantAllocationPolicy", equity_allocation: 0.6}
    - {start_equity: 0.6, end_equity: 0.8, slope: 0.002, mode: "passive"}
withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.03, 0.04]
''',
    )

    def execute(built: Any, **_: Any) -> ResearchExecutionResult:
        plan = built.plan
        return _make_execution_result(
            plan,
            [(True, Decimal("1200000"), 0.2)] * len(plan.units),
        )

    import fbf.core.execution as execution

    monkeypatch.setattr(execution, "execute_study_plan", execute)
    rc = main(["compare", str(study), "--strategy", "equity_allocation=0.6"])

    assert rc == ExitCode.SUCCESS
    output = capsys.readouterr().out
    rows = _parse_strategy_rows(output)
    assert len(rows) == 2
    assert all("equity_allocation=0.6" in label for label in rows)
    assert all("withdrawal_rate=" in label for label in rows)


class TestExtractEvaluationResults:
    def test_returns_only_units_matching_label(self) -> None:
        plan = _make_research_plan([Decimal("0.60"), Decimal("0.75"), Decimal("0.61")])
        outcomes = [
            (True, Decimal("1000000"), 0.1),
            (False, Decimal("500000"), 0.5),
            (True, Decimal("1500000"), 0.2),
        ]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert len(evaluations) == 1
        evaluation = evaluations[0]
        assert evaluation.metrics["success_rate"] == Decimal("0")
        assert evaluation.metrics["final_wealth"] == Decimal("500000")
        assert evaluation.metrics["worst_drawdown"] == Decimal("0.5")
        assert evaluation.metrics["mean_max_drawdown"] == Decimal("0.5")
        assert evaluation.provenance["parameter_config"] == ["equity_allocation=0.75"]

    def test_success_metric_true(self) -> None:
        plan = _make_research_plan([Decimal("0.75")])
        outcomes = [(True, Decimal("1000000"), 0.1)]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert evaluations[0].metrics["success_rate"] == Decimal("1")

    def test_success_metric_false(self) -> None:
        plan = _make_research_plan([Decimal("0.75")])
        outcomes = [(False, Decimal("500000"), 0.5)]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert evaluations[0].metrics["success_rate"] == Decimal("0")

    def test_final_wealth_metric(self) -> None:
        plan = _make_research_plan([Decimal("0.75")])
        outcomes = [(True, Decimal("1234567"), 0.1)]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert evaluations[0].metrics["final_wealth"] == Decimal("1234567")

    def test_drawdown_metrics(self) -> None:
        plan = _make_research_plan([Decimal("0.75")])
        outcomes = [(True, Decimal("1000000"), 0.283)]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert evaluations[0].metrics["worst_drawdown"] == Decimal("0.283")
        assert evaluations[0].metrics["mean_max_drawdown"] == Decimal("0.283")

    def test_unavailable_drawdown_preserved_as_none(self) -> None:
        plan = _make_research_plan([Decimal("0.75")])
        outcomes: list[tuple[bool, Decimal, float | None]] = [
            (True, Decimal("1000000"), None)
        ]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert evaluations[0].metrics["worst_drawdown"] is None
        assert evaluations[0].metrics["mean_max_drawdown"] is None

    def test_format_drawdown_metrics(self) -> None:
        assert _format_metric("worst_drawdown", Decimal("0.283")) == "-28.3%"
        assert _format_metric("mean_max_drawdown", Decimal("0.283")) == "-28.3%"

    def test_format_unavailable_metric_is_na(self) -> None:
        assert _format_metric("worst_drawdown", None) == "N/A"
        assert _format_metric("mean_max_drawdown", None) == "N/A"
        assert _format_metric("success_rate", None) == "N/A"
        assert _format_metric("final_wealth", None) == "N/A"

    def test_provenance_contains_cohort(self) -> None:
        plan = _make_research_plan([Decimal("0.75")])
        outcomes = [(True, Decimal("1000000"), 0.1)]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert "cohort" in evaluations[0].provenance
        assert len(evaluations[0].provenance["cohort"]) == 1

    def test_provenance_contains_parameter_config(self) -> None:
        plan = _make_research_plan([Decimal("0.75")])
        outcomes = [(True, Decimal("1000000"), 0.1)]
        result = _make_execution_result(plan, outcomes)
        evaluations = _extract_evaluation_results(
            "equity_allocation=0.75", plan, result
        )
        assert "parameter_config" in evaluations[0].provenance
        assert len(evaluations[0].provenance["parameter_config"]) == 1


# ===================================================================
# Tests: CompareCommand validation
# ===================================================================


class TestCompareCommandValidation:
    def test_missing_file_exits_two(
        self,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        rc = main(["compare", str(tmp_path / "nonexistent_study.yaml")])
        assert rc == ExitCode.VALIDATION_ERROR
        err = capsys.readouterr().err
        assert "ERROR" in err
        assert "not found" in err.lower()

    def test_invalid_yaml_syntax_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "bad_syntax.yaml", "{invalid: yaml: [broken}")
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        err = capsys.readouterr().err
        assert "ERROR" in err
        assert "Invalid YAML" in err

    def test_single_config_study_exits_two(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """A study without a parameter axis has a single configuration — not comparable."""
        study_file = _write_yaml(
            tmp_path / "study.yaml", _VALID_YAML_SINGLE_STRATEGY
        )
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.VALIDATION_ERROR
        err = capsys.readouterr().err
        assert "ERROR" in err
        assert "At least two configurations" in err

    def test_filter_narrows_to_one_config_exits_two(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(
            [
                "compare",
                str(study_file),
                "--strategy",
                "equity_allocation=0.75",
            ]
        )
        assert rc == ExitCode.VALIDATION_ERROR
        err = capsys.readouterr().err
        assert "ERROR" in err
        assert "At least two configurations" in err

    def test_malformed_strategy_filter_exits_two(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(
            [
                "compare",
                str(study_file),
                "--strategy",
                "equity_allocation",
            ]
        )
        assert rc == ExitCode.VALIDATION_ERROR
        err = capsys.readouterr().err
        assert "ERROR" in err
        assert "name=value" in err

    def test_non_numeric_capital_exits_two(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(
            [
                "compare",
                str(study_file),
                "--initial-capital",
                "not_a_number",
            ]
        )
        assert rc == ExitCode.VALIDATION_ERROR
        err = capsys.readouterr().err
        assert "ERROR" in err
        assert "not_a_number" in err

    def test_help_text(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main(["compare", "--help"])
        assert exc_info.value.code == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "compare" in out.lower()
        assert "study_file" in out
        assert "--strategy" in out
        assert "--group-by" in out
        assert "--initial-capital" in out
        assert "--withdrawal-policy" not in out

    def test_command_registered(self) -> None:
        assert "compare" in COMMANDS
        assert COMMANDS["compare"] is CompareCommand


# ===================================================================
# Tests: CompareCommand execution
# ===================================================================


class TestCompareCommandExecution:
    def test_two_strategies(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Strategy Comparison Complete" in out
        assert "equity_allocation=0.75" in out
        assert "equity_allocation=0.6" in out
        assert "Rank" in out

    def test_three_strategies(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(
            tmp_path / "study.yaml", _VALID_YAML_THREE_STRATEGIES
        )
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Strategy Comparison Complete" in out
        assert "Strategies:          3 (generated parameter configurations)" in out

    def test_header_reflects_configured_withdrawal_policy_type(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The comparison header names the configured policy, not a hardcoded label."""
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Withdrawal Policy:   Fixed Real 4%" in out

    def test_header_reflects_constant_withdrawal_policy_type(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """ConstantWithdrawalPolicy is labelled ``Constant``, not ``Fixed``."""
        yaml_content = """\
metadata:
  name: "Compare Test Study"
  version: "1.0"
  description: "A test study for comparison"

dataset:
  identifier: "TEST_DATASET"

cohorts:
  horizon_years: [30]

allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [0.60, 0.75]

withdrawal_policy:
  type: "ConstantWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""
        study_file = _write_yaml(tmp_path / "study.yaml", yaml_content)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Withdrawal Policy:   Constant 4%" in out

    def test_ranked_by_success_rate(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Each strategy is ranked on its own units, with varied outcomes."""

        counts: dict[str, int] = {}
        order: list[str] = []
        allocations: dict[str, float] = {}
        outcomes_by_label: dict[str, list[tuple[bool, Decimal, float]]] = {}

        def _mock_exec(plan: ResearchPlan, **kwargs: Any) -> ResearchExecutionResult:
            outcomes = []
            for unit in plan.units:
                label = _canonical_param_key(unit.parameter_config)
                if label not in counts:
                    counts[label] = 0
                    order.append(label)
                index = counts[label]
                counts[label] += 1
                allocation = float(unit.parameter_config.get("equity_allocation"))
                allocations[label] = allocation
                if allocation == 0.75:
                    success = index % 4 != 0
                    final_wealth = Decimal("1200000") + Decimal(index) * Decimal("1000")
                    max_drawdown = 0.20 + (index % 3) * 0.01
                else:
                    success = index % 4 == 0
                    final_wealth = Decimal("1000000") + Decimal(index) * Decimal("1000")
                    max_drawdown = 0.30 + (index % 3) * 0.01
                outcome = (success, final_wealth, max_drawdown)
                outcomes.append(outcome)
                outcomes_by_label.setdefault(label, []).append(outcome)
            return _make_execution_result(plan, outcomes)

        import fbf.core.execution as execution

        monkeypatch.setattr(execution, "execute_plan", _mock_exec)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out

        worse = next(label for label in order if allocations[label] == 0.6)
        better = next(label for label in order if allocations[label] == 0.75)
        assert order[0] == worse
        assert order.index(better) == 1

        rows = _parse_strategy_rows(out)
        assert set(rows) == {better, worse}
        assert rows[better][0] == "1"
        assert rows[worse][0] == "2"

        better_expected = _expected_metric_strings(outcomes_by_label[better])
        worse_expected = _expected_metric_strings(outcomes_by_label[worse])
        for better_value, worse_value in zip(
            better_expected, worse_expected, strict=True
        ):
            assert better_value != worse_value
        assert rows[better][2:] == list(better_expected)
        assert rows[worse][2:] == list(worse_expected)

        diagnostics = _parse_diagnostics(out)
        for label in (better, worse):
            for metric in (
                "success_rate",
                "final_wealth",
                "worst_drawdown",
                "mean_max_drawdown",
            ):
                assert diagnostics[f"{label}:{metric}:count"] == counts[label]

    def test_strategy_filter_excludes_other_configurations(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Filtered-out configurations do not affect the selected strategies."""
        counts: dict[str, int] = {}
        outcomes_by_label: dict[str, list[tuple[bool, Decimal, float]]] = {}

        def _mock_exec(plan: ResearchPlan, **kwargs: Any) -> ResearchExecutionResult:
            outcomes = []
            for unit in plan.units:
                label = _canonical_param_key(unit.parameter_config)
                index = counts.get(label, 0)
                counts[label] = index + 1
                withdrawal_rate = float(
                    unit.parameter_config.get("withdrawal_rate")
                )
                allocation = float(unit.parameter_config.get("equity_allocation"))
                if withdrawal_rate == 0.05:
                    outcome = (False, Decimal("1"), 0.99)
                elif allocation == 0.75:
                    outcome = (
                        index % 2 == 0,
                        Decimal("1200000") + Decimal(index) * Decimal("1000"),
                        0.20 + (index % 3) * 0.01,
                    )
                else:
                    outcome = (
                        index % 2 == 0,
                        Decimal("1000000") + Decimal(index) * Decimal("1000"),
                        0.30 + (index % 3) * 0.01,
                    )
                outcomes.append(outcome)
                outcomes_by_label.setdefault(label, []).append(outcome)
            return _make_execution_result(plan, outcomes)

        import fbf.core.execution as execution

        monkeypatch.setattr(execution, "execute_plan", _mock_exec)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_AXES)
        rc = main(
            [
                "compare",
                str(study_file),
                "--strategy",
                "withdrawal_rate=0.04",
            ]
        )
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out

        selected = [label for label in counts if "withdrawal_rate=0.04" in label]
        excluded = [label for label in counts if "withdrawal_rate=0.05" in label]
        assert len(selected) == 2
        assert len(excluded) == 2

        rows = _parse_strategy_rows(out)
        assert set(rows) == set(selected)
        diagnostics = _parse_diagnostics(out)
        for label in selected:
            assert rows[label][2:] == list(
                _expected_metric_strings(outcomes_by_label[label])
            )
            for metric in (
                "success_rate",
                "final_wealth",
                "worst_drawdown",
                "mean_max_drawdown",
            ):
                assert diagnostics[f"{label}:{metric}:count"] == counts[label]

    def test_worst_and_mean_drawdown_with_missing_values_and_ranking(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Drawdown columns exclude None and the ranking ignores drawdown."""
        counts: dict[str, int] = {}
        allocations: dict[str, float] = {}

        def _mock_exec(plan: ResearchPlan, **kwargs: Any) -> ResearchExecutionResult:
            outcomes: list[tuple[bool, Decimal, float | None]] = []
            for unit in plan.units:
                label = _canonical_param_key(unit.parameter_config)
                allocation = float(unit.parameter_config.get("equity_allocation"))
                allocations[label] = allocation
                index = counts.get(label, 0)
                counts[label] = index + 1
                drawdown: float | None
                if allocation == 0.75:
                    if index % 10 == 0:
                        drawdown = None
                    elif index % 10 == 1:
                        drawdown = 0.60
                    else:
                        drawdown = 0.20
                    outcome = (True, Decimal("1200000"), drawdown)
                else:
                    if index % 10 == 1:
                        drawdown = None
                    elif index % 10 == 2:
                        drawdown = 0.40
                    else:
                        drawdown = 0.10
                    outcome = (True, Decimal("1100000"), drawdown)
                outcomes.append(outcome)
            return _make_execution_result(plan, outcomes)

        import fbf.core.execution as execution

        monkeypatch.setattr(execution, "execute_plan", _mock_exec)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out

        better = next(label for label in counts if allocations[label] == 0.75)
        worse = next(label for label in counts if allocations[label] == 0.6)

        rows = _parse_strategy_rows(out)
        assert set(rows) == {better, worse}
        assert rows[better][0] == "1"
        assert rows[worse][0] == "2"
        assert rows[better][2:] == [
            "100.0%",
            "\u20ac1,200,000",
            "-60.0%",
            "-24.5%",
        ]
        assert rows[worse][2:] == [
            "100.0%",
            "\u20ac1,100,000",
            "-40.0%",
            "-13.4%",
        ]

    def test_strategy_with_all_drawdowns_none_prints_na(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A strategy without usable drawdowns shows N/A in both columns."""
        counts: dict[str, int] = {}
        allocations: dict[str, float] = {}

        def _mock_exec(plan: ResearchPlan, **kwargs: Any) -> ResearchExecutionResult:
            outcomes: list[tuple[bool, Decimal, float | None]] = []
            for unit in plan.units:
                label = _canonical_param_key(unit.parameter_config)
                allocation = float(unit.parameter_config.get("equity_allocation"))
                allocations[label] = allocation
                index = counts.get(label, 0)
                counts[label] = index + 1
                if allocation == 0.75:
                    drawdown: float | None = 0.25 if index % 2 == 0 else 0.35
                    outcome = (True, Decimal("1200000"), drawdown)
                else:
                    outcome = (True, Decimal("1100000"), None)
                outcomes.append(outcome)
            return _make_execution_result(plan, outcomes)

        import fbf.core.execution as execution

        monkeypatch.setattr(execution, "execute_plan", _mock_exec)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out

        with_drawdown = next(
            label for label in counts if allocations[label] == 0.75
        )
        without_drawdown = next(
            label for label in counts if allocations[label] == 0.6
        )

        rows = _parse_strategy_rows(out)
        assert set(rows) == {with_drawdown, without_drawdown}
        assert rows[without_drawdown][4] == "N/A"
        assert rows[without_drawdown][5] == "N/A"
        assert rows[with_drawdown][4] != "N/A"
        assert rows[with_drawdown][5] != "N/A"

    def test_global_group_by_default(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Group: global" in out
        assert "Total Evaluations Per Strategy:" in out

    def test_cohort_group_by(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(
            [
                "compare",
                str(study_file),
                "--group-by",
                "cohort",
            ]
        )
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Group: 1871-" in out

    def test_parameter_config_group_by(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(
            tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES
        )
        rc = main(
            [
                "compare",
                str(study_file),
                "--group-by",
                "parameter_config",
            ]
        )
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "equity_allocation" in out

    def test_workers_flag_is_rejected(
        self,
        tmp_path: Path,
        mock_dataset: None,
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        with pytest.raises(SystemExit) as excinfo:
            main(["compare", str(study_file), "--workers", "4"])
        assert excinfo.value.code == 2

    def test_custom_initial_capital(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(
            [
                "compare",
                str(study_file),
                "--initial-capital",
                "500000",
            ]
        )
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Strategy Comparison Complete" in out

    def test_execution_failure_exits_one(
        self,
        tmp_path: Path,
        mock_dataset: None,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def _mock_exec_fail(
            plan: ResearchPlan, **kwargs: Any
        ) -> ResearchExecutionResult:
            raise RuntimeError("Execution failed")

        import fbf.core.execution as execution

        monkeypatch.setattr(execution, "execute_plan", _mock_exec_fail)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.ERROR
        err = capsys.readouterr().err
        assert "Execution failed" in err


# ===================================================================
# Tests: Execution
# ===================================================================


class TestCompareCommandPlanDispatch:
    def test_requests_summary_grade_execution(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """compare requests summary-grade (no timelines) execution."""
        import fbf.core.execution as execution

        captured: dict[str, Any] = {}

        def _fake_execute_study_plan(
            built: Any, *, options: Any = None, **kwargs: Any
        ) -> ResearchExecutionResult:
            assert options is not None
            captured["materialize_timeline"] = options.materialize_timeline
            captured["summary_only"] = options.summary_only
            captured["progress_callback"] = options.progress_callback
            return _make_execution_result(built.plan, _generate_outcomes(built.plan))

        monkeypatch.setattr(execution, "execute_study_plan", _fake_execute_study_plan)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        assert captured["materialize_timeline"] is False
        assert captured["summary_only"] is True
        assert captured["progress_callback"] is None

    def test_executes_with_numba_executor(
        self,
        tmp_path: Path,
        mock_dataset: None,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Execution dispatches to a Numba executor, not a fallback."""
        import fbf.core.execution as execution
        from fbf.core.execution import NumbaSimulationExecutor

        captured: dict[str, Any] = {}

        def _fake_execute_plan(
            plan: ResearchPlan,
            simulation_executor: Any = None,
            **kwargs: Any,
        ) -> ResearchExecutionResult:
            captured["executor"] = simulation_executor
            return _make_execution_result(plan, _generate_outcomes(plan))

        def _fake_select_numba_executor(*args: Any, **kwargs: Any) -> Any:
            return NumbaSimulationExecutor()

        monkeypatch.setattr(execution, "execute_plan", _fake_execute_plan)
        monkeypatch.setattr(execution, "_select_numba_executor", _fake_select_numba_executor)

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        assert isinstance(captured["executor"], NumbaSimulationExecutor)


# ===================================================================
# Tests: StrategyComparator integration
# ===================================================================


class TestStrategyComparatorIntegration:
    def test_strategy_comparator_called_with_correct_types(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Rank" in out
        assert "Success Rate" in out
        assert "Mean Final Wealth" in out
        header_line = next(
            line for line in out.splitlines() if "Rank" in line and "Strategy" in line
        )
        header_cells = [cell.strip() for cell in header_line.split("\u2502")]
        assert "Worst Drawdown" in header_cells
        assert "Mean Max Drawdown" in header_cells
        assert "Max Drawdown" not in header_cells
        assert "Diagnostics" in out


# ===================================================================
# Tests: Persistence
# ===================================================================


class TestCompareCommandPersistence:
    def test_strategies_persist_to_database(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        db_path = str(tmp_path / "test_compare.db")
        monkeypatch.setattr(
            "fbf.cli.commands.compare_command._DEFAULT_DB_PATH", db_path
        )

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        # Verify database was created
        assert Path(db_path).exists()

    def test_persisted_result_is_summary_grade(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """compare persists aggregate statistics without per-month timelines."""
        from fbf.core.persistence import SQLiteRepository, create_persistence_context

        from tests.fixtures.cli_harness import (
            inject_data_dir,
            write_canonical_bundle,
        )

        write_canonical_bundle(tmp_path)
        inject_data_dir(monkeypatch, tmp_path)
        db_path = str(tmp_path / "test_compare_summary.db")
        monkeypatch.setattr(
            "fbf.cli.commands.compare_command._DEFAULT_DB_PATH", db_path
        )

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS

        repo = SQLiteRepository(db_path)
        experiment_id = repo.find_experiment_by_name("Compare Test Study")
        assert experiment_id is not None
        plan_id = repo.find_plan_by_experiment(experiment_id)
        assert plan_id is not None
        result_id = repo.find_result_by_plan(plan_id)
        assert result_id is not None

        context = create_persistence_context(str(tmp_path))
        loaded = repo.load_execution_result(result_id, context)
        assert loaded.results
        assert all(r.timeline.monthly_results == () for r in loaded.results)
        assert all(r.statistics.months_simulated >= 360 for r in loaded.results)

    def test_database_unreachable_does_not_crash(
        self,
        tmp_path: Path,
        mock_dataset: None,
        mock_execute_plan: None,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        db_path = str(tmp_path / "nonexistent_dir" / "studies.db")
        monkeypatch.setattr(
            "fbf.cli.commands.compare_command._DEFAULT_DB_PATH", db_path
        )

        study_file = _write_yaml(tmp_path / "study.yaml", _VALID_YAML_TWO_STRATEGIES)
        rc = main(["compare", str(study_file)])
        assert rc == ExitCode.SUCCESS
        err = capsys.readouterr().err
        assert "WARNING" in err or err == ""
