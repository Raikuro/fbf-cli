"""The command that sends a study."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import UUID, FakeService, definition_answer, run_answer

STUDIES = sorted((Path(__file__).resolve().parents[2] / "examples" / "studies").glob("*.yaml"))


@pytest.mark.parametrize("study", STUDIES, ids=lambda path: path.name)
def test_sends_the_definition_and_prints_the_run(
    study: Path, service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("POST", "/definitions", definition_answer())
    service.answer("POST", "/runs", run_answer(), 202)

    assert cli("run", study, "--initial-capital", "2500000.5") == ExitCode.SUCCESS

    read, sent = service.requests
    assert read.headers["Content-Type"] == "application/json"
    assert json.loads(read.body) == {
        "study": yaml.safe_load(study.read_text(encoding="utf-8")),
        "initial_wealth": "2500000.5",
        "search_rates": False,
    }
    # The definition goes to the run as the service wrote it.
    assert sent.path == "/runs"
    assert sent.headers["Content-Type"] == "application/json"
    assert sent.body == definition_answer()["definition"].encode()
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
    ["missing", "directory", "yaml", "list", "set", "utf8"],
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
    elif kind == "set":
        path = tmp_path / "set.yaml"
        path.write_text("loans: !!set {a: null}\n", encoding="utf-8")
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


@pytest.mark.parametrize("capital", ["abc", "NaN", "Infinity", "0", "-5"])
def test_initial_capital_errors_do_not_send(
    capital: str,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli(
        "run", "examples/studies/basic_minimal.yaml", f"--initial-capital={capital}"
    ) == ExitCode.VALIDATION_ERROR
    assert service.requests == []
    assert "--initial-capital must be a number" in capsys.readouterr().err


def test_service_refuses_study(
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service.answer("POST", "/definitions", definition_answer())
    service.refuse("POST", "/runs", 422, "the study cannot run")

    assert cli("run", "examples/studies/basic_minimal.yaml") == ExitCode.VALIDATION_ERROR
    assert len(service.requests) == 2
    assert "the study cannot run" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["run", "validate", "optimize"])
def test_a_study_that_the_service_cannot_read_is_invalid(
    command: str, service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    message = "cohorts must be a mapping"
    service.refuse("POST", "/definitions", 400, message, "invalid_definition")
    study = "examples/studies/basic_minimal.yaml"

    assert cli(command, study) == ExitCode.VALIDATION_ERROR
    assert capsys.readouterr().err == f"ERROR: Invalid study in {study}: {message}\n"
    assert [request.path for request in service.requests] == ["/definitions"]


def test_a_refusal_that_is_not_of_the_study_keeps_its_words(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.refuse("POST", "/definitions", 413, "the body is too large", "payload_too_large")

    assert cli("run", "examples/studies/basic_minimal.yaml") == ExitCode.VALIDATION_ERROR
    assert capsys.readouterr().err == "ERROR: the body is too large\n"


def test_study_files_relative_absolute_hash_and_unknown(
    tmp_path: Path,
    service: FakeService,
    cli: RunCli,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    cpi = data / "cpi.csv"
    cpi.write_bytes(b"date,value\n2020-01-01,1\n")
    absolute = tmp_path / "absolute.csv"
    absolute.write_bytes(b"absolute")
    study = tmp_path / "own.yaml"
    study.write_text(
        "dataset:\n"
        "  files:\n"
        "    cpi: data/cpi.csv\n"
        "    equity: " + str(absolute) + "\n"
        "    bonds: " + ("a" * 64) + "\n"
        "    unknown: unknown.csv\n"
        "    count: 3\n",
        encoding="utf-8",
    )
    service.answer("POST", "/definitions", definition_answer())

    assert cli("validate", study) == ExitCode.SUCCESS

    uploads = [request for request in service.requests if request.path == "/files"]
    assert len(uploads) == 2
    assert all(request.headers["Content-Type"] == "text/csv" for request in uploads)
    definition = next(request for request in service.requests if request.path == "/definitions")
    sent_files = json.loads(definition.body)["study"]["dataset"]["files"]
    assert sent_files["cpi"] == hashlib.sha256(cpi.read_bytes()).hexdigest()
    assert sent_files["equity"] == hashlib.sha256(b"absolute").hexdigest()
    assert sent_files["bonds"] == "a" * 64
    assert sent_files["unknown"] == "unknown.csv"
    assert sent_files["count"] == 3


def test_study_file_sent_once(
    tmp_path: Path,
    service: FakeService,
    cli: RunCli,
) -> None:
    cpi = tmp_path / "cpi.csv"
    cpi.write_bytes(b"same")
    study = tmp_path / "own.yaml"
    study.write_text(
        "dataset:\n"
        "  files:\n"
        "    cpi: cpi.csv\n"
        "    equity: ./cpi.csv\n",
        encoding="utf-8",
    )
    service.answer("POST", "/definitions", definition_answer())

    assert cli("validate", study) == ExitCode.SUCCESS

    uploads = [request for request in service.requests if request.path == "/files"]
    assert len(uploads) == 1
    definition = next(request for request in service.requests if request.path == "/definitions")
    sent_files = json.loads(definition.body)["study"]["dataset"]["files"]
    assert sent_files["cpi"] == sent_files["equity"] == hashlib.sha256(b"same").hexdigest()


@pytest.mark.parametrize("kind", ["missing", "directory", "unreadable"])
def test_study_file_location_errors(
    kind: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    study = tmp_path / "own.yaml"
    if kind == "missing":
        study.write_text("dataset:\n  files:\n    cpi: data/cpi.csv\n", encoding="utf-8")
        expected = "dataset.files.cpi: file not found: data/cpi.csv"
    elif kind == "directory":
        (tmp_path / "data").mkdir()
        study.write_text("dataset:\n  files:\n    cpi: data\n", encoding="utf-8")
        expected = "dataset.files.cpi: is a directory: data"
    else:
        file = tmp_path / "bad.csv"
        file.write_bytes(b"bad")
        study.write_text("dataset:\n  files:\n    cpi: bad.csv\n", encoding="utf-8")

        def unreadable(self: Path) -> bytes:
            raise PermissionError("denied")

        monkeypatch.setattr("fbf.cli.study_file.Path.read_bytes", unreadable)
        expected = "dataset.files.cpi: unreadable file: bad.csv"

    assert cli("validate", study) == ExitCode.VALIDATION_ERROR
    assert service.requests == []
    assert expected in capsys.readouterr().err


def test_study_file_invalid_file_refusal(
    tmp_path: Path,
    service: FakeService,
    cli: RunCli,
    capsys: pytest.CaptureFixture[str],
) -> None:
    file = tmp_path / "bad.csv"
    file.write_bytes(b"bad")
    study = tmp_path / "own.yaml"
    study.write_text("dataset:\n  files:\n    cpi: bad.csv\n", encoding="utf-8")
    service.refuse("POST", "/files", 400, "not a CSV file", "invalid_file")

    assert cli("validate", study) == ExitCode.VALIDATION_ERROR
    assert capsys.readouterr().err == (
        "ERROR: dataset.files.cpi: bad.csv: not a CSV file\n"
    )
    assert [request.path for request in service.requests] == ["/files"]


def test_study_without_dataset_files_sends_no_file(
    tmp_path: Path,
    service: FakeService,
    cli: RunCli,
) -> None:
    study = tmp_path / "own.yaml"
    study.write_text("dataset:\n  name: example\n", encoding="utf-8")
    service.answer("POST", "/definitions", definition_answer())

    assert cli("validate", study) == ExitCode.SUCCESS
    assert "/files" not in [request.path for request in service.requests]
