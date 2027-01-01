from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import UUID, Cut, FakeService, run_answer


def _results(complete: bool = True, simulations: int = 2) -> dict[str, Any]:
    return {
        "complete": complete,
        "configurations": [
            {
                "configuration_index": 0,
                "parameters": {
                    "horizon_years": 30,
                    "equity_allocation": "0.75",
                    "withdrawal_rate": "0.04",
                },
                "simulations": simulations,
                "successes": 2 if simulations else 0,
                "lowest_final_wealth": "100.00",
                "median_final_wealth": "150.00",
                "highest_final_wealth": "200.00",
                "currency": "EUR",
            }
        ],
    }


def _outcome(index: int = 0, cohort: int = 0) -> dict[str, Any]:
    return {
        "configuration_index": index,
        "cohort_index": cohort,
        "cohort_date": "2026-01-01",
        "success": True,
        "failure_month": None,
        "failure_state": None,
        "final_wealth": "123.45",
        "max_drawdown": 0.1,
        "months_simulated": 360,
    }


def test_export_outcomes_csv(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Larger than a chunk, so it arrives in several.
    sent = b"configuration_index,final_wealth\n" + b"0,123.45\n" * 20_000
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}/outcomes.csv", sent)
    csv_path = tmp_path / "outcomes.csv"

    assert cli("export", UUID, "--output", csv_path) == ExitCode.SUCCESS
    assert "Rows:           20,000" in capsys.readouterr().out
    assert csv_path.read_bytes() == sent
    assert [request.path for request in service.requests] == [
        f"/runs/{UUID}/results",
        f"/runs/{UUID}/outcomes.csv",
    ]
    assert service.requests[-1].query == {}


def test_export_summary(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    sent = b"configuration_index,success_rate\n0,1.0\n"
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}/summary.csv", sent)

    assert cli("export", UUID, "--data", "summary", "--output", str(tmp_path)) == ExitCode.SUCCESS
    assert (tmp_path / f"{UUID}_summary.csv").read_bytes() == sent
    assert "Rows:           1" in capsys.readouterr().out


def test_export_one_configuration_as_csv(
    service: FakeService, cli: RunCli, tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}/outcomes.csv", b"configuration_index\n0\n")

    assert cli("export", UUID, "--configuration", 0, "--output", tmp_path) == ExitCode.SUCCESS
    assert service.requests[-1].query == {"configuration_index": "0"}


@pytest.mark.parametrize(
    ("answer", "status"),
    [(Cut(b"configuration_index\n0\n"), 200), (b"<html>not the service</html>", 502)],
)
def test_export_of_a_csv_that_fails_writes_no_file(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    answer: bytes,
    status: int,
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}/outcomes.csv", answer, status)
    path = tmp_path / "old.csv"
    path.write_text("keep me")

    assert cli("export", UUID, "--output", path) == ExitCode.SERVICE_ERROR
    message = "did not send the whole file" if status == 200 else "does not look like fbf-api"
    assert message in capsys.readouterr().err
    assert path.read_text() == "keep me"
    assert not list(tmp_path.glob(".*"))


def test_export_outcomes_json(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results(simulations=1))
    service.answer("GET", f"/runs/{UUID}", run_answer(study_name='A, "Study"'))
    service.answer(
        "GET",
        f"/runs/{UUID}/outcomes",
        {"complete": True, "outcomes": [_outcome()], "next": None},
    )
    path = tmp_path / "outcomes.json"
    assert cli("export", UUID, "--format", "json", "--output", path) == ExitCode.SUCCESS
    data = json.loads(path.read_text())
    assert data["run"] == UUID
    assert data["study_name"] == 'A, "Study"'
    assert data["data"] == "outcomes"
    (row,) = data["rows"]
    assert row["success"] is True
    assert row["failure_month"] is None
    assert row["final_wealth"] == "123.45"


def test_export_months_250_cohorts(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results(simulations=250))
    service.answer("GET", f"/runs/{UUID}", run_answer())
    for first in (0, 100, 200):
        cohorts = [
            {
                "cohort_index": first + offset,
                "cohort_date": f"2026-{offset + 1:02d}-01",
                "outcome": {
                    "configuration_index": 0,
                    "cohort_index": first + offset,
                    "success": True,
                    "failure_month": None,
                    "failure_state": None,
                    "final_wealth": "100",
                    "max_drawdown": None,
                    "months_simulated": 1,
                },
                "months": [
                    {
                        "date": "2026-01-01",
                        "wealth": "100.00",
                        "withdrawal": "1.00",
                        "drawdown": None,
                        "equity_weight": "0.75",
                        "loan": None,
                        "net_worth": "99.00",
                    }
                ],
            }
            for offset in range(100 if first < 200 else 50)
        ]
        service.answer(
            "GET",
            f"/runs/{UUID}/trajectories",
            {
                "configuration_index": 0,
                "first_cohort": first,
                "cohorts": cohorts,
            },
        )

    assert cli(
        "export",
        UUID,
        "--data",
        "months",
        "--configuration",
        "0",
        "--format",
        "json",
        "--output",
        str(tmp_path),
    ) == ExitCode.SUCCESS
    data = json.loads((tmp_path / f"{UUID}_months.json").read_text())
    assert len(data["rows"]) == 250
    trajectory_requests = [
        request for request in service.requests if request.path.endswith("/trajectories")
    ]
    assert [request.query["first_cohort"] for request in trajectory_requests] == ["0", "100", "200"]
    assert [request.query["cohorts"] for request in trajectory_requests] == ["100", "100", "50"]
    assert "Rows:           250" in capsys.readouterr().out


def test_export_months_requires_configuration(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli("export", UUID, "--data", "months") == ExitCode.VALIDATION_ERROR
    assert service.requests == []
    assert "needs --configuration" in capsys.readouterr().err


def test_export_unfinished(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results(complete=False))
    path = tmp_path / "old.csv"
    path.write_text("older")
    assert cli("export", UUID, "--output", path) == ExitCode.ERROR
    assert "not completed" in capsys.readouterr().err
    assert path.read_text() == "older"


def test_export_bad_index(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results())
    assert (
        cli("export", UUID, "--configuration", "99", "--output", tmp_path)
        == ExitCode.VALIDATION_ERROR
    )
    assert "has no configuration 99" in capsys.readouterr().err


def test_export_service_failure_keeps_old_file(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}", run_answer())
    service.answer(
        "GET",
        f"/runs/{UUID}/outcomes",
        {"complete": True, "outcomes": [_outcome()], "next": "after"},
    )
    service.refuse(
        "GET",
        f"/runs/{UUID}/outcomes",
        500,
        "second page failed",
    )
    path = tmp_path / "old.csv"
    path.write_text("keep me")

    assert cli("export", UUID, "--format", "json", "--output", path) == ExitCode.SERVICE_ERROR
    assert "second page failed" in capsys.readouterr().err
    assert path.read_text() == "keep me"
    assert not list(tmp_path.glob(".*"))


def test_unknown_run(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.refuse("GET", f"/runs/{UUID}/results", 404, "run not found")
    assert cli("export", UUID) == ExitCode.ERROR
    assert "run not found" in capsys.readouterr().err


def test_export_one_configuration_of_a_study_with_different_parameters(
    service: FakeService, cli: RunCli, tmp_path: Path
) -> None:
    results = _results(simulations=1)
    other = results["configurations"][0] | {
        "configuration_index": 1,
        "parameters": {"glidepath_duration": 10},
    }
    results["configurations"].append(other)
    service.answer("GET", f"/runs/{UUID}/results", results)
    service.answer("GET", f"/runs/{UUID}", run_answer())
    for outcomes in ([_outcome(0), _outcome(1)], [_outcome(1)]):
        page = {"complete": True, "outcomes": outcomes, "next": None}
        service.answer("GET", f"/runs/{UUID}/outcomes", page)
    path = tmp_path / "rows.json"

    assert cli("export", UUID, "--format", "json", "--output", path) == ExitCode.SUCCESS
    rows = json.loads(path.read_text())["rows"]
    assert [row["glidepath_duration"] for row in rows] == [None, 10]
    assert [row["horizon_years"] for row in rows] == [30, None]

    assert (
        cli("export", UUID, "--format", "json", "--output", path, "--configuration", 1)
        == ExitCode.SUCCESS
    )
    # The service chooses the simulations, and the CLI does not read the others.
    assert service.requests[-1].query == {"limit": "10000", "configuration_index": "1"}


def test_export_where_it_cannot_write(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}/outcomes.csv", b"configuration_index\n0\n")
    tmp_path.joinpath("file").write_text("not a directory")

    assert cli("export", UUID, "--output", tmp_path / "file" / "rows.csv") == ExitCode.ERROR
    assert "Cannot write" in capsys.readouterr().err


def test_export_to_a_directory_with_a_suffix_and_through_a_link(
    service: FakeService, cli: RunCli, tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}/summary.csv", b"configuration_index\n0\n")
    directory = tmp_path / "results.d"
    directory.mkdir()
    assert cli("export", UUID, "--data", "summary", "--output", directory) == ExitCode.SUCCESS
    written = directory / f"{UUID}_summary.csv"
    expected = written.read_text()

    written.write_text("older")
    link = tmp_path / "link.csv"
    link.symlink_to(written)
    assert cli("export", UUID, "--data", "summary", "--output", link) == ExitCode.SUCCESS
    assert link.is_symlink()
    assert written.read_text() == expected


def test_export_with_simulations_missing_writes_nothing(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    service.answer("GET", f"/runs/{UUID}/results", _results())
    service.answer("GET", f"/runs/{UUID}", run_answer())
    outcomes = {"complete": True, "outcomes": [_outcome()], "next": None}
    service.answer("GET", f"/runs/{UUID}/outcomes", outcomes)
    months = {"configuration_index": 0, "first_cohort": 0, "cohorts": []}
    service.answer("GET", f"/runs/{UUID}/trajectories", months)

    for data, received in (("outcomes", 1), ("months", 0)):
        arguments = ("export", UUID, "--data", data, "--configuration", 0, "--format", "json",
                     "--output", tmp_path)
        assert cli(*arguments) == ExitCode.ERROR
        assert f"gave {received} of the 2 simulations" in capsys.readouterr().err
    assert not list(tmp_path.glob("*.json")) + list(tmp_path.glob(".*"))
