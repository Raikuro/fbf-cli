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
