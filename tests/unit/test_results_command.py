from __future__ import annotations

import pytest

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import UUID, FakeService


def test_results_partial_and_parameter_order(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer(
        "GET",
        f"/runs/{UUID}/results",
        {
            "complete": False,
            "configurations": [
                {
                    "configuration_index": 0,
                    "parameters": {
                        "z_axis": 2,
                        "horizon_years": 30,
                        "equity_allocation": 0.75,
                        "withdrawal_rate": 0.04,
                    },
                    "simulations": 1739,
                    "successes": 1616,
                    "lowest_final_wealth": None,
                    "median_final_wealth": None,
                    "highest_final_wealth": None,
                    "currency": "EUR",
                },
                {
                    "configuration_index": 1,
                    "parameters": {
                        "horizon_years": 30,
                        "equity_allocation": 0.75,
                        "withdrawal_rate": 0.04,
                    },
                    "simulations": 0,
                    "successes": 0,
                    "lowest_final_wealth": None,
                    "median_final_wealth": None,
                    "highest_final_wealth": None,
                    "currency": "EUR",
                },
            ],
        },
    )

    assert cli("results", UUID) == ExitCode.SUCCESS
    captured = capsys.readouterr()
    assert captured.out.splitlines()[0] == (
        "The run is not completed: these results are partial."
    )
    assert "equity_allocation=0.75 withdrawal_rate=0.04 horizon_years=30 z_axis=2" in captured.out
    assert "units_run=1739 units_failed=123 success_rate=0.9293" in captured.out
    assert "units_run=0 units_failed=0 success_rate=N/A" in captured.out
    assert captured.err == ""
