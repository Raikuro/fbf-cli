"""Tests for the highest-rates command."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlsplit

import pytest

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import UUID, FakeService


def test_normal_answer(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer(
        "GET",
        f"/runs/{UUID}/highest-rates",
        {
            "target": "0.95",
            "rates": [
                {
                    "parameters": {"equity_allocation": "0.75"},
                    "withdrawal_rate": "0.043",
                    "next_rate": "0.044",
                    "configuration_index": 0,
                    "simulations": 100,
                    "successes": 95,
                }
            ],
        },
    )
    assert cli("highest-rates", UUID) == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert output.splitlines() == [
        "Target: 95% of the cohorts",
        "",
        "Parameters             │ Highest rate │ Survived",
        "───────────────────────┼──────────────┼─────────",
        "equity_allocation=0.75 │ 4.3%         │ 95.00%",
    ]
    assert service.requests[0].query == {"target": "0.95"}


@pytest.mark.parametrize("target", ["0", "-0.5", "1.1", "0.1234567", "NaN", "many"])
def test_wrong_target_makes_no_request(target: str, service: FakeService, cli: RunCli) -> None:
    with pytest.raises(SystemExit) as error:
        cli("highest-rates", UUID, f"--target={target}")
    assert error.value.code == ExitCode.VALIDATION_ERROR
    assert service.requests == []


def test_run_not_completed_returns_error(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.refuse(
        "GET",
        f"/runs/{UUID}/highest-rates",
        409,
        "The run is not completed",
    )
    assert cli("highest-rates", UUID) == ExitCode.ERROR
    assert "The run is not completed" in capsys.readouterr().err


def test_null_rate_and_unbounded_rate(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer(
        "GET",
        f"/runs/{UUID}/highest-rates",
        {
            "target": "0.95",
            "rates": [
                {
                    "parameters": {},
                    "withdrawal_rate": None,
                    "next_rate": "0.001",
                    "configuration_index": 0,
                    "simulations": 100,
                    "successes": None,
                },
                {
                    "parameters": {"horizon": 30},
                    "withdrawal_rate": "0.100",
                    "next_rate": None,
                    "configuration_index": 1,
                    "simulations": 20,
                    "successes": 20,
                },
            ],
        },
    )
    assert cli("highest-rates", UUID) == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert [[cell.strip() for cell in line.split("│")] for line in output.splitlines()[4:]] == [
        ["all", "none", "N/A"],
        ["horizon=30", ">= 10%", "100.00%"],
    ]


def test_a_start_chooses_the_cohorts(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    rate = {
        "parameters": {},
        "withdrawal_rate": "0.04",
        "next_rate": "0.041",
        "configuration_index": 0,
        "simulations": 416,
        "successes": 400,
    }
    service.answer(
        "GET",
        f"/runs/{UUID}/highest-rates",
        {"target": "0.95", "cohorts": 416, "rates": [rate]},
    )

    assert cli("highest-rates", UUID, "--start", "cape>20", "--start", "cape<30") == (
        ExitCode.SUCCESS
    )

    assert parse_qsl(urlsplit(service.requests[0].target).query) == [
        ("target", "0.95"),
        ("start", "cape>20"),
        ("start", "cape<30"),
    ]
    assert capsys.readouterr().out.splitlines()[:4] == [
        "Target: 95% of the cohorts",
        "Start:          cape>20 and cape<30",
        "Cohorts:        416",
        "",
    ]


@pytest.mark.parametrize("command", ["compare", "highest-rates"])
def test_the_help_says_to_quote_a_start(
    command: str, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        cli(command, "--help")
    text = " ".join(capsys.readouterr().out.split())
    assert '--start "cape>20"' in text
    assert "Quote it" in text
