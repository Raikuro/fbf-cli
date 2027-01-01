"""Black-box tests of validation against fbf-api."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import FakeService, definition_answer


def test_validate_whole_output_and_body(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    study = "examples/studies/multi_policy.yaml"
    service.answer("POST", "/definitions", definition_answer(configurations=1234))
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
        "Configurations: 1,234",
        "Simulations:    900",
        "Batches:        3",
        "Workers:        4",
        "Memory:         200.0 MiB per worker",
        "Validation: PASSED",
    ]
    read, estimate = service.requests
    assert (read.method, read.path) == ("POST", "/definitions")
    assert json.loads(read.body) == {
        "study": yaml.safe_load(Path(study).read_text(encoding="utf-8")),
        "initial_wealth": "1000000",
        "search_rates": False,
    }
    assert (estimate.method, estimate.path) == ("POST", "/estimates")
    assert estimate.body == definition_answer()["definition"].encode()


def test_refused_study(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("POST", "/definitions", definition_answer())
    service.refuse("POST", "/estimates", 422, "the study cannot run")

    assert cli("validate", "examples/studies/basic_minimal.yaml") == ExitCode.VALIDATION_ERROR
    captured = capsys.readouterr()
    assert "the study cannot run" in captured.err
    assert "PASSED" not in captured.out
