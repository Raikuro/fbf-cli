"""Tests for the optimize command."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from fbf.core import StudyConfiguration, StudyDefinition
from fbf.core.domain import Currency, Money

from fbf.cli.error_handling import ExitCode
from fbf.cli.study_file import load_yaml
from tests.conftest import RunCli
from tests.support import UUID, FakeService, run_answer

STUDY = (
    Path(__file__).resolve().parents[2] / "examples" / "studies" / "optimize_swr.yaml"
)


def test_sends_all_rates_and_keeps_the_study(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("POST", "/runs", run_answer(), 202)

    assert cli("optimize", STUDY, "--initial-capital", "2500000.5") == ExitCode.SUCCESS

    (request,) = service.requests
    definition = StudyDefinition.from_text(request.body.decode())
    original = StudyConfiguration.from_mapping(load_yaml(STUDY))
    assert definition == StudyDefinition(
        replace(
            original,
            withdrawal_policy_values=tuple(Decimal(i).scaleb(-3) for i in range(101)),
        ),
        Money(Decimal("2500000.5"), Currency.EUR),
    )
    grid = definition.config.withdrawal_policy_values
    assert len(grid) == 101
    assert grid[0] == Decimal("0.000")
    assert grid[50] == Decimal("0.050")
    assert grid[100] == Decimal("0.100")
    assert capsys.readouterr().out.splitlines()[-1] == (
        f"When it is completed: fbf highest-rates {UUID} --target 0.95"
    )


def test_refuses_a_study_with_explicit_experiments(
    service: FakeService, cli: RunCli, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    study = tmp_path / "study.yaml"
    study.write_text(
        "metadata: {name: Fixed}\n"
        "cohorts: {horizon_years: [30]}\n"
        "allocation_policy: {type: ConstantAllocationPolicy, equity_allocation: [0.75]}\n"
        "withdrawal_policy: {type: FixedRealWithdrawalPolicy}\n"
        "experiments:\n"
        "  - {id: one, withdrawal_rate: 0.04, final_value_target: 0}\n",
        encoding="utf-8",
    )
    assert cli("optimize", study) == ExitCode.VALIDATION_ERROR
    assert "this study fixes one in each" in capsys.readouterr().err
    assert service.requests == []
