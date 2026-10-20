"""Shared Core-domain construction factories for CLI tests.

These factories build Core domain objects (Dataset, MarketSnapshot, etc.)
that CLI tests need as inputs. They are Centralized here to avoid
duplication across test files and to isolate Core construction from
CLI assertion logic.

CLI tests should use these factories to create inputs, then verify
CLI behaviour (output formatting, error handling, exit codes) without
needing to know Core's internal construction details.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fbf.core.domain.model.asset import AssetClass
from fbf.core.domain.model.dataset import Dataset
from fbf.core.domain.model.market_snapshot import MarketSnapshot
from fbf.core.domain.model.money import Currency, Money
from fbf.core.domain.model.portfolio import Portfolio
from fbf.core.domain.policies import ConstantAllocationPolicy, ConstantWithdrawalPolicy
from fbf.core.execution.pipeline.simulation import (
    SimulationResult,
    SimulationStatistics,
    SimulationTimeline,
)
from fbf.core.persistence.studies.sqlite import (
    AllocationPolicyCodec,
    PersistenceReconstructionContext,
    SimulationResultCodec,
    WithdrawalPolicyCodec,
)
from fbf.core.study.internal.cohort.specification import CohortSpecification
from fbf.core.study.internal.parameter.configuration import ParameterConfiguration
from fbf.core.study.plan import PlannedSimulationUnit

_NULL_PORTFOLIO = Portfolio(holdings=())
_DEFAULT_ASSET = AssetClass(id="equity", name="", description="")
_BOND_ASSET = AssetClass(id="bond", name="", description="")


def make_snapshot(d: date, asset: AssetClass | None = None) -> MarketSnapshot:
    """Create a minimal MarketSnapshot for the given date."""
    asset = asset or _DEFAULT_ASSET
    return MarketSnapshot(
        date=d,
        index_levels={asset: Decimal("100.00"), _BOND_ASSET: Decimal("100.00")},
        inflation=Decimal("0.00"),
        inflation_cumulative=Decimal("0.00"),
        is_ath=True,
        is_underwater=False,
        running_ath=Decimal("100.00"),
    )


def make_dataset(num_months: int, start_year: int = 1871) -> Dataset:
    """Create a minimal Dataset with *num_months* flat-return snapshots."""
    snapshots = []
    year = start_year
    month = 1
    for _ in range(num_months):
        snapshots.append(make_snapshot(date(year, month, 1)))
        month += 1
        if month > 12:
            month = 1
            year += 1
    return Dataset(snapshots=snapshots, frequency="monthly")


def make_simulation_result(
    success: bool,
    final_wealth: Decimal,
    max_drawdown: float = 0.0,
    failure_month: int | None = None,
    months_simulated: int = 360,
) -> SimulationResult:
    """Create a minimal SimulationResult for testing CLI output formatting."""
    return SimulationResult(
        timeline=SimulationTimeline(monthly_results=()),
        statistics=SimulationStatistics(
            final_wealth=Money(final_wealth, Currency.EUR),
            max_drawdown=max_drawdown,
            success=success,
            failure_month=failure_month,
            failure_state=None,
            months_simulated=months_simulated,
            execution_time_seconds=0.1,
        ),
    )


class StaticDatasetLoader:
    """Dataset loader that always returns one in-memory dataset."""

    def __init__(self, dataset: Dataset) -> None:
        self._dataset = dataset

    def load(self) -> Dataset:
        return self._dataset


def make_persistence_context(dataset: Dataset) -> PersistenceReconstructionContext:
    """Build a persistence context backed by a synthetic dataset."""
    return PersistenceReconstructionContext(
        dataset_loader=StaticDatasetLoader(dataset),
        policy_codecs={
            ("allocation", "AllocationPolicy"): AllocationPolicyCodec(),
            ("withdrawal", "WithdrawalPolicy"): WithdrawalPolicyCodec(),
        },
        simulation_result_codec=SimulationResultCodec(),
    )


def make_plan_unit(
    param_value: str,
    dataset: Dataset | None = None,
) -> PlannedSimulationUnit:
    """Create a minimal PlannedSimulationUnit for testing CLI orchestration."""
    if dataset is None:
        dataset = make_dataset(400)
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
