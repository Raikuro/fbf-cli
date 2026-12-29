"""The command that ranks the configurations of a run."""

from __future__ import annotations

from typing import Any

import pytest

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import UUID, FakeService, run_answer

_A = "equity_allocation=0.60;rebalance=true"
_B = "equity_allocation=0.75;rebalance=false"
_C = "equity_allocation=0.90;rebalance=true"


def _outcome(
    configuration: int, cohort: int, success: bool, wealth: str, drawdown: float | None
) -> dict[str, Any]:
    return {
        "configuration_index": configuration,
        "cohort_index": cohort,
        "cohort_date": f"195{cohort}-01-01",
        "success": success,
        "failure_month": None if success else 12,
        "failure_state": None if success else "depleted",
        "final_wealth": wealth,
        "max_drawdown": drawdown,
        "months_simulated": 360,
    }


@pytest.fixture
def run(service: FakeService) -> None:
    """Three configurations with two cohorts each, in two pages."""
    _answer_results(service)
    service.answer("GET", f"/runs/{UUID}", run_answer(study_name="Three portfolios"))
    pages = [
        [
            _outcome(0, 0, True, "1000000", 0.3),
            _outcome(0, 1, False, "0", None),
            _outcome(1, 0, True, "1400000", 0.2),
        ],
        [
            _outcome(1, 1, True, "1200000", 0.4),
            _outcome(2, 0, True, "3000000", None),
            _outcome(2, 1, True, "1000000.5", None),
        ],
    ]
    for page, following in zip(pages, ("1,0", None), strict=True):
        body = {"complete": True, "outcomes": page, "next": following}
        service.answer("GET", f"/runs/{UUID}/outcomes", body)


def _answer_results(service: FakeService, currency: str = "EUR", complete: bool = True) -> None:
    configurations = [("0.60", True), ("0.75", False), ("0.90", True)]
    service.answers.pop(("GET", f"/runs/{UUID}/results"), None)
    service.answer(
        "GET",
        f"/runs/{UUID}/results",
        {
            "complete": complete,
            "configurations": [
                {
                    "configuration_index": index,
                    "parameters": {"equity_allocation": equity, "rebalance": rebalance},
                    "currency": currency,
                }
                for index, (equity, rebalance) in enumerate(configurations)
            ],
        },
    )


def _rows(output: str) -> list[list[str]]:
    lines = [[cell.strip() for cell in line.split("│")] for line in output.splitlines()]
    return [cells for cells in lines if cells[0].isdigit()]


@pytest.mark.usefixtures("run")
def test_ranks_by_success_and_then_by_wealth(
    cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli("compare", UUID) == ExitCode.SUCCESS

    output = capsys.readouterr().out
    assert "Study:          Three portfolios" in output
    assert "Strategies:     3" in output
    # B and C survive both cohorts, and C ends with more. Its drawdowns are not known.
    assert _rows(output) == [
        ["1", _C, "100.00%", "€2,000,000", "N/A", "N/A"],
        ["2", _B, "100.00%", "€1,300,000", "-40.00%", "-30.00%"],
        ["3", _A, "50.00%", "€500,000", "-30.00%", "-30.00%"],
    ]


@pytest.mark.usefixtures("run")
def test_groups_by_cohort(cli: RunCli, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli("compare", UUID, "--group-by", "cohort") == ExitCode.SUCCESS

    output = capsys.readouterr().out
    assert [line for line in output.splitlines() if line.startswith("Group: ")] == [
        "Group: 1950-01-01",
        "Group: 1951-01-01",
    ]
    assert [(row[0], row[1], row[3]) for row in _rows(output)] == [
        ("1", _C, "€3,000,000"),
        ("2", _B, "€1,400,000"),
        ("3", _A, "€1,000,000"),
        ("1", _B, "€1,200,000"),
        ("2", _C, "€1,000,000"),
        ("3", _A, "€0"),
    ]


@pytest.mark.usefixtures("run")
def test_groups_by_configuration(cli: RunCli, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli("compare", UUID, "--group-by", "parameter_config") == ExitCode.SUCCESS

    assert sorted(row[1] for row in _rows(capsys.readouterr().out)) == [_A, _B, _C]


@pytest.mark.usefixtures("run")
@pytest.mark.parametrize("value", ["true", "0.6"])
def test_compares_only_what_the_filters_choose(
    value: str, service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    if value == "true":
        assert cli("compare", UUID, "--strategy", "rebalance=true") == ExitCode.SUCCESS
        assert [row[1] for row in _rows(capsys.readouterr().out)] == [_C, _A]
        return
    # The same number written in another way, together with a second filter.
    filters = ("--strategy", "equity_allocation=0.6", "--strategy", "rebalance=true")
    assert cli("compare", UUID, *filters) == ExitCode.VALIDATION_ERROR
    assert "and 1 match" in capsys.readouterr().err
    assert [request.path for request in service.requests] == [f"/runs/{UUID}/results"]


@pytest.mark.usefixtures("run")
def test_a_filter_with_an_unknown_name_matches_nothing(
    cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli("compare", UUID, "--strategy", "bonds=0.4") == ExitCode.VALIDATION_ERROR
    assert "and 0 match" in capsys.readouterr().err


@pytest.mark.parametrize("text", ["rebalance", "=1", "rebalance="])
def test_refuses_a_wrong_filter(text: str, service: FakeService, cli: RunCli) -> None:
    with pytest.raises(SystemExit) as error:
        cli("compare", UUID, "--strategy", text)
    assert error.value.code == ExitCode.VALIDATION_ERROR
    assert service.requests == []


@pytest.mark.usefixtures("run")
def test_shows_the_code_of_other_currencies(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    _answer_results(service, currency="USD")
    assert cli("compare", UUID) == ExitCode.SUCCESS
    assert _rows(capsys.readouterr().out)[0][3] == "USD 2,000,000"


def test_refuses_a_run_that_is_not_completed(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    _answer_results(service, complete=False)
    assert cli("compare", UUID) == ExitCode.ERROR
    assert "is not completed" in capsys.readouterr().err
    assert len(service.requests) == 1
