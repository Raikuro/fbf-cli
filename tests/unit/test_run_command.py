"""The command that sends a study."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from fbf.core import StudyConfiguration, StudyDefinition
from fbf.core.domain import Currency, Money
from fbf.core.study import load_yaml

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import UUID, FakeService, run_answer

STUDIES = sorted((Path(__file__).resolve().parents[2] / "examples" / "studies").glob("*.yaml"))


@pytest.mark.parametrize("study", STUDIES, ids=lambda path: path.name)
def test_sends_the_definition_and_prints_the_run(
    study: Path, service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("POST", "/runs", run_answer(), 202)

    assert cli("run", study, "--initial-capital", "2500000.5") == ExitCode.SUCCESS

    (request,) = service.requests
    assert request.headers["Content-Type"] == "application/json"
    assert StudyDefinition.from_text(request.body.decode()) == StudyDefinition(
        StudyConfiguration.from_yaml(load_yaml(study)),
        Money(Decimal("2500000.5"), Currency.EUR),
    )
    assert capsys.readouterr().out.splitlines() == [
        f"Run:            {UUID}",
        "Study:          Test study",
        "State:          queued",
        "Simulations:    1,739",
        "Batches:        8",
        "Workers:        4",
        "Memory:         200.0 MiB per worker",
        f"Follow it with: fbf status {UUID}",
    ]


@pytest.mark.parametrize(
    "kind",
    ["missing", "directory", "yaml", "list", "no_cohorts", "utf8"],
)
def test_study_file_errors_do_not_send(
    kind: str,
    tmp_path: Path,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if kind == "missing":
        path = tmp_path / "missing.yaml"
    elif kind == "directory":
        path = tmp_path / "study-dir"
        path.mkdir()
    elif kind == "yaml":
        path = tmp_path / "wrong.yaml"
        path.write_text("cohorts:\n  horizon_years: [\n", encoding="utf-8")
    elif kind == "list":
        path = tmp_path / "list.yaml"
        path.write_text("- one\n- two\n", encoding="utf-8")
    elif kind == "no_cohorts":
        path = tmp_path / "no-cohorts.yaml"
        path.write_text(
            "metadata:\n  name: Missing cohorts\n"
            "allocation_policy:\n"
            "  type: ConstantAllocationPolicy\n"
            "  equity_allocation: [0.75]\n",
            encoding="utf-8",
        )
    else:
        path = tmp_path / "not-utf8.yaml"
        path.write_bytes(b"metadata:\n  name: \xff\n")

    assert cli("run", path) == ExitCode.VALIDATION_ERROR
    assert service.requests == []
    stderr = capsys.readouterr().err
    if kind == "missing":
        assert "Study file not found" in stderr
    elif kind == "directory":
        assert "Cannot read the study file" in stderr
    elif kind == "yaml":
        assert "Invalid YAML" in stderr
        assert "line 3" in stderr
    elif kind == "list":
        assert "Invalid YAML" in stderr or "Invalid study" in stderr
    else:
        assert "Invalid study" in stderr


@pytest.mark.parametrize("capital", ["abc", "NaN", "Infinity"])
def test_initial_capital_errors_do_not_send(
    capital: str,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli(
        "run",
        "examples/studies/basic_minimal.yaml",
        "--initial-capital",
        capital,
    ) == ExitCode.VALIDATION_ERROR
    assert service.requests == []
    assert "--initial-capital must be a number" in capsys.readouterr().err


def test_service_refuses_study(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.refuse("POST", "/runs", 422, "the study cannot run")

    assert cli("run", "examples/studies/basic_minimal.yaml") == ExitCode.VALIDATION_ERROR
    assert len(service.requests) == 1
    assert "the study cannot run" in capsys.readouterr().err
