"""Tests for the optimize command."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import UUID, FakeService, definition_answer, run_answer

STUDY = (
    Path(__file__).resolve().parents[2] / "examples" / "studies" / "optimize_swr.yaml"
)


def test_asks_for_the_rates_of_a_search_and_keeps_the_study(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("POST", "/definitions", definition_answer())
    service.answer("POST", "/runs", run_answer(), 202)

    assert cli("optimize", STUDY, "--initial-capital", "2500000.5") == ExitCode.SUCCESS

    read, sent = service.requests
    assert json.loads(read.body) == {
        "study": yaml.safe_load(STUDY.read_text(encoding="utf-8")),
        "initial_wealth": "2500000.5",
        "search_rates": True,
    }
    assert sent.body == definition_answer()["definition"].encode()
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
    message = "optimize replaces the withdrawal rates, and this study fixes one in each"
    service.refuse("POST", "/definitions", 400, message, "search_with_experiments")

    assert cli("optimize", study) == ExitCode.VALIDATION_ERROR
    assert capsys.readouterr().err == f"ERROR: {message}\n"
    assert [request.path for request in service.requests] == ["/definitions"]
