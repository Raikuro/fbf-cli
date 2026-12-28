"""CLI compatibility checks for the studies shipped by CLI and Core."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import fbf.core
import fbf.core.execution as execution
import pytest
from fbf.core.domain import Currency, Money
from fbf.core.study import StudyConfiguration, build_study_plan, load_yaml

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

_CORE_CHECKOUT = Path(fbf.core.__file__).resolve().parents[3]
_DATA_DIR = _CORE_CHECKOUT / "data" / "inputs" / "ern"
_CORE_STUDIES = _CORE_CHECKOUT / "examples" / "studies"
if not _DATA_DIR.is_dir() or not _CORE_STUDIES.is_dir():
    pytest.skip(
        "Shipped-study integration requires an fbf-core checkout with "
        "data/inputs/ern and examples/studies; installed wheel detected.",
        allow_module_level=True,
    )

_REPO_STUDIES = Path(__file__).resolve().parents[2] / "examples" / "studies"
_STUDY_FILES = sorted(_REPO_STUDIES.glob("*.yaml")) + sorted(
    _CORE_STUDIES.glob("*.yaml")
)


@pytest.mark.parametrize(
    "study_file", _STUDY_FILES, ids=lambda path: f"{path.parents[2].name}/{path.name}"
)
def test_shipped_study_dry_run_succeeds(
    study_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["--data-dir", str(_DATA_DIR), "run", "--dry-run", str(study_file)])
    output = capsys.readouterr().out
    assert rc == ExitCode.SUCCESS
    assert "DRY RUN" in output


def test_part42_run_build_matches_study_builder(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    study_file = _CORE_STUDIES / "ern_part42.yaml"
    expected = build_study_plan(
        StudyConfiguration.from_yaml(load_yaml(study_file)),
        str(_DATA_DIR),
        Money(Decimal("1000000"), Currency.EUR),
    )
    captured: list[Any] = []

    def capture(built: Any, **_: Any) -> SimpleNamespace:
        captured.append(built)
        return SimpleNamespace(
            results=[SimpleNamespace(statistics=SimpleNamespace(success=False))
                     for _ in built.plan.units]
        )

    monkeypatch.setattr(execution, "execute_study_plan", capture)
    rc = main(
        [
            "--data-dir",
            str(_DATA_DIR),
            "run",
            "--no-persist",
            "--summary-only",
            str(study_file),
        ]
    )
    capsys.readouterr()
    assert rc == ExitCode.SUCCESS
    assert len(captured) == 1
    actual_units = captured[0].plan.units
    expected_units = expected.plan.units
    assert len(actual_units) == len(expected_units)
    mismatches = 0
    for actual, reference in zip(actual_units, expected_units, strict=True):
        if (
            actual.cohort != reference.cohort
            or actual.parameter_config != reference.parameter_config
            or actual.initial_portfolio != reference.initial_portfolio
            or actual.withdrawal_base != reference.withdrawal_base
        ):
            mismatches += 1
    assert mismatches == 0, f"{mismatches} of {len(expected_units)} units differ"
