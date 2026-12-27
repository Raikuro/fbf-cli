"""Tests for ListCommand — query and display stored studies.

CLI tests mock the Core persistence boundary (_fetch_studies) and verify
CLI output formatting, argument passing, and error handling.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from fbf.cli.commands import COMMANDS
from fbf.cli.commands.list_command import ListCommand, StudyInfo
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

# ---------------------------------------------------------------------------
# Controlled study data (the Core boundary return value)
# ---------------------------------------------------------------------------

_STUDIES: list[StudyInfo] = [
    StudyInfo(
        study_id="study-abc123",
        name="Part 19 Glidepaths",
        version="1.0",
        status="completed",
        units=1728,
        created_at="2026-07-20T12:00:00Z",
    ),
    StudyInfo(
        study_id="study-def456",
        name="Part 40 De-risking",
        version="1.0",
        status="completed",
        units=864,
        created_at="2026-07-19T12:00:00Z",
    ),
    StudyInfo(
        study_id="study-ghi789",
        name="Dynamic Withdrawals",
        version="1.0",
        status="failed",
        units=2160,
        created_at="2026-07-18T12:00:00Z",
    ),
]

_COMPLETED_STUDIES = [s for s in _STUDIES if s.status == "completed"]
_FAILED_STUDIES = [s for s in _STUDIES if s.status == "failed"]

_PENDING_STUDIES: list[StudyInfo] = [
    StudyInfo(
        study_id="study-pending-001",
        name="Pending Study Alpha",
        version="1.0",
        status="pending",
        units=500,
        created_at="2026-07-25T12:00:00Z",
    ),
    StudyInfo(
        study_id="study-pending-002",
        name="Pending Study Beta",
        version="1.0",
        status="pending",
        units=0,
        created_at="2026-07-26T12:00:00Z",
    ),
]


def _mock_fetch(studies: list[StudyInfo]) -> MagicMock:
    """Create a mock _fetch_studies that returns controlled data."""
    return MagicMock(return_value=studies)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def isolate_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "fbf.cli.commands.list_command._DEFAULT_DB_PATH",
        str(tmp_path / "studies.db"),
    )


@pytest.fixture
def mock_fetch_three() -> MagicMock:
    return _mock_fetch(_STUDIES)


@pytest.fixture
def mock_fetch_empty() -> MagicMock:
    return _mock_fetch([])


@pytest.fixture
def mock_fetch_completed() -> MagicMock:
    return _mock_fetch(_COMPLETED_STUDIES)


@pytest.fixture
def mock_fetch_failed() -> MagicMock:
    return _mock_fetch(_FAILED_STUDIES)


@pytest.fixture
def mock_fetch_pending() -> MagicMock:
    return _mock_fetch(_PENDING_STUDIES)


@pytest.fixture
def mock_db_error() -> MagicMock:
    import sqlite3
    return MagicMock(side_effect=sqlite3.OperationalError("database is locked"))


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestListCommand:
    def test_default_table_output(
        self, mock_fetch_three: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_three)
        rc = main(["list"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Study ID" in out
        assert "Part 19 Glidepaths" in out
        assert "Part 40 De-risking" in out
        assert "Dynamic Withdrawals" in out
        assert "Total: 3 studies" in out

    def test_json_output(
        self, mock_fetch_three: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_three)
        rc = main(["list", "--format", "json"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert '"study_id": "study-abc123"' in out
        assert '"total": 3' in out

    def test_csv_output(
        self, mock_fetch_three: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_three)
        rc = main(["list", "--format", "csv"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert out.startswith("study_id,name,version,status,units,created_at")
        assert "study-abc123,Part 19 Glidepaths,1.0,completed,1728" in out

    def test_filter_by_status_completed(
        self, mock_fetch_completed: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_completed)
        rc = main(["list", "--status", "completed"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Part 19 Glidepaths" in out
        assert "Part 40 De-risking" in out
        assert "Total: 2 studies" in out

    def test_filter_by_status_failed(
        self, mock_fetch_failed: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_failed)
        rc = main(["list", "--status", "failed"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Dynamic Withdrawals" in out
        assert "Total: 1 stud" in out

    def test_filter_by_status_pending(
        self, mock_fetch_pending: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_pending)
        rc = main(["list", "--status", "pending"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Pending Study Alpha" in out
        assert "Pending Study Beta" in out
        assert "Total: 2 studies" in out

    def test_sort_by_name(
        self, mock_fetch_three: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_three)
        rc = main(["list", "--sort", "name"])
        assert rc == ExitCode.SUCCESS
        mock_fetch_three.assert_called_once()
        args = mock_fetch_three.call_args
        assert args[0][2] == "name"

    def test_no_studies_exist(
        self, mock_fetch_empty: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_empty)
        rc = main(["list"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "No studies found" in out

    def test_database_unreachable(
        self, mock_db_error: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_db_error)
        rc = main(["list"])
        assert rc == ExitCode.ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out

    def test_help_text(self, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main(["list", "--help"])
        assert exc_info.value.code == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "list" in out.lower()
        assert "--format" in out
        assert "--status" in out
        assert "--sort" in out

    def test_command_registered(self) -> None:
        assert "list" in COMMANDS
        assert COMMANDS["list"] is ListCommand

    def test_no_matching_status_prints_no_studies(
        self, mock_fetch_empty: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_empty)
        rc = main(["list", "--status", "pending"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "No studies found" in out


class TestListCommandEdgeCases:
    def test_pending_status_from_planned_db_value(
        self, mock_fetch_pending: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_pending)
        rc = main(["list", "--status", "pending", "--format", "json"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert '"status": "pending"' in out
        assert '"total": 2' in out

    def test_table_format_shows_commas_in_units(
        self, mock_fetch_three: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_three)
        rc = main(["list", "--format", "table"])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "1,728" in out
        assert "2,160" in out

    def test_sort_by_status(
        self, mock_fetch_three: MagicMock, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr("fbf.cli.commands.list_command._fetch_studies", mock_fetch_three)
        rc = main(["list", "--sort", "status"])
        assert rc == ExitCode.SUCCESS
        mock_fetch_three.assert_called_once()
        args = mock_fetch_three.call_args
        assert args[0][2] == "status"
