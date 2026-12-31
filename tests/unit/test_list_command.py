from __future__ import annotations

import csv
import io
import json
from typing import Any

import pytest

from fbf.cli.error_handling import ExitCode
from tests.conftest import RunCli
from tests.support import FakeService, run_answer


def _run(name: str, created: str, **changes: Any) -> dict[str, Any]:
    return run_answer(study_name=name, created_at=created, **changes)


def test_list_formats_pages_and_filter(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    first = _run('A, "quoted" study', "2026-12-29T10:00:00+00:00")
    second = _run("Second", "2026-12-28T09:30:00+00:00", uuid="222")
    service.answer("GET", "/runs", {"runs": [first], "next": "cursor"}, 200)
    service.answer("GET", "/runs", {"runs": [second], "next": None}, 200)

    assert cli("list", "--format", "json", "--state", "all") == ExitCode.SUCCESS
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["total"] == 2
    assert data["runs"][0]["uuid"] == first["uuid"]
    assert captured.err == ""
    assert service.requests[0].query == {"limit": "200"}
    assert service.requests[1].query == {"limit": "200", "before": "cursor"}


def test_list_table(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer(
        "GET",
        "/runs",
        {"runs": [_run("Named", "2026-12-29T11:07:00+01:00")], "next": None},
    )
    assert cli("list") == ExitCode.SUCCESS
    output = capsys.readouterr().out
    assert "Run  " in output
    assert "Named" in output
    assert "2026-12-29 10:07" in output


def test_list_csv_empty_and_filter(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer(
        "GET",
        "/runs",
        {"runs": [_run('A, "quoted" study', "2026-12-29T10:00:00+00:00")], "next": None},
    )
    assert cli("list", "--format", "csv", "--state", "failed") == ExitCode.SUCCESS
    captured = capsys.readouterr()
    rows = list(csv.DictReader(io.StringIO(captured.out)))
    assert rows[0]["study_name"] == 'A, "quoted" study'
    assert service.requests[0].query == {"limit": "200", "state": "failed"}


def test_list_empty_json_and_csv(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("GET", "/runs", {"runs": [], "next": None})
    assert cli("list", "--format", "json") == ExitCode.SUCCESS
    assert json.loads(capsys.readouterr().out) == {"runs": [], "total": 0}

    assert cli("list", "--format", "csv") == ExitCode.SUCCESS
    captured = capsys.readouterr()
    assert len(list(csv.DictReader(io.StringIO(captured.out)))) == 0


def test_list_without_runs(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    service.answer("GET", "/runs", {"runs": [], "next": None})
    assert cli("list") == ExitCode.SUCCESS
    assert capsys.readouterr().out == "No runs found\n"


def _pages_with_a_deleted_run(service: FakeService, times: int) -> None:
    for _ in range(times):
        service.answer(
            "GET", "/runs", {"runs": [_run("Gone", "2026-12-29T10:00:00+00:00")], "next": "gone"}
        )
        service.refuse("GET", "/runs", 404, "there is no run gone")


def test_list_starts_again_if_a_run_is_deleted_between_two_pages(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    _pages_with_a_deleted_run(service, times=1)
    left = _run("Left", "2026-12-28T10:00:00+00:00")
    service.answer("GET", "/runs", {"runs": [left], "next": None})

    assert cli("list", "--format", "json") == ExitCode.SUCCESS
    assert [run["study_name"] for run in json.loads(capsys.readouterr().out)["runs"]] == ["Left"]
    assert "before" not in service.requests[-1].query


def test_list_does_not_start_again_forever(
    service: FakeService, cli: RunCli, capsys: pytest.CaptureFixture[str]
) -> None:
    _pages_with_a_deleted_run(service, times=4)

    assert cli("list") == ExitCode.ERROR
    assert "there is no run gone" in capsys.readouterr().err
    assert len(service.requests) == 6
