"""Black-box tests of validation against fbf-api."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from fbf.core import StudyConfiguration, StudyDefinition, count_configurations
from fbf.core.domain import Currency, Money

from fbf.cli.error_handling import ExitCode
from fbf.cli.study_file import load_yaml
from tests.conftest import RunCli
from tests.support import FakeService


def test_validate_whole_output_and_body(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    study = "examples/studies/multi_policy.yaml"
    service.answer(
        "POST",
        "/estimates",
        {
            "study_name": "Multi-Policy Comparison",
            "simulations": 900,
            "run_bytes": 300 * 2**20,
            "batch_units": 300,
            "batch_bytes": 200 * 2**20,
            "batches": 3,
            "workers": 4,
        },
    )

    assert cli("validate", study) == ExitCode.SUCCESS
    assert capsys.readouterr().out.splitlines() == [
        "Study:          Multi-Policy Comparison",
        "Configurations: 3",
        "Simulations:    900",
        "Batches:        3",
        "Workers:        4",
        "Memory:         200.0 MiB per worker",
        "Validation: PASSED",
    ]
    assert len(service.requests) == 1
    request = service.requests[0]
    assert request.path == "/estimates"
    assert request.method == "POST"
    config = StudyConfiguration.from_mapping(load_yaml(Path(study)))
    assert count_configurations(config) == 3
    assert StudyDefinition.from_text(request.body.decode()) == StudyDefinition(
        config,
        Money(Decimal(1000000), Currency.EUR),
    )


def test_refused_study(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.refuse("POST", "/estimates", 422, "the study cannot run")

    assert cli("validate", "examples/studies/basic_minimal.yaml") == ExitCode.VALIDATION_ERROR
    captured = capsys.readouterr()
    assert "the study cannot run" in captured.err
    assert "PASSED" not in captured.out
