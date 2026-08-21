"""Tests for ExportCommand — export stored study results to file.

CLI tests mock the Core persistence boundary (SQLiteRepository.get_export_data)
and verify CLI output formatting, error handling, and exit codes.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from fbf.cli.commands import COMMANDS
from fbf.cli.commands.export_command import ExportCommand
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

# ---------------------------------------------------------------------------
# Controlled export data (the Core boundary return value)
# ---------------------------------------------------------------------------

_FULL_EXPORT_DATA: dict[str, Any] = {
    "study_id": "study-export-001",
    "name": "Export Test Study",
    "revision": "1.0",
    "created_at": "2026-07-25T12:00:00Z",
    "executed_at": "2026-07-25T13:00:00Z",
    "duration_seconds": 120.5,
    "total_units": 2,
    "success_count": 1,
    "failure_count": 1,
    "parameter_keys": ["equity_allocation"],
    "rows": [
        {
            "cohort_start_date": "2020-01-01",
            "equity_allocation": "0.75",
            "month_index": 0,
            "portfolio_value": "1000000",
            "withdrawal": "3333.33",
            "success": 1,
        },
        {
            "cohort_start_date": "2020-01-01",
            "equity_allocation": "0.75",
            "month_index": 1,
            "portfolio_value": "1020000",
            "withdrawal": "3333.33",
            "success": 1,
        },
        {
            "cohort_start_date": "2020-01-01",
            "equity_allocation": "0.75",
            "month_index": 2,
            "portfolio_value": "1200000",
            "withdrawal": "3333.33",
            "success": 1,
        },
        {
            "cohort_start_date": "2020-02-01",
            "equity_allocation": "0.50",
            "month_index": 0,
            "portfolio_value": "1000000",
            "withdrawal": "3333.33",
            "success": 0,
        },
        {
            "cohort_start_date": "2020-02-01",
            "equity_allocation": "0.50",
            "month_index": 1,
            "portfolio_value": "980000",
            "withdrawal": "3333.33",
            "success": 0,
        },
        {
            "cohort_start_date": "2020-02-01",
            "equity_allocation": "0.50",
            "month_index": 2,
            "portfolio_value": "800000",
            "withdrawal": "3333.33",
            "success": 0,
        },
    ],
}


def _mock_repo(export_data: dict[str, Any] | None = None) -> MagicMock:
    """Create a mock SQLiteRepository that returns controlled export data."""
    repo = MagicMock()
    repo.get_export_data.return_value = export_data
    return repo


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_repo_full() -> MagicMock:
    """Mock repository returning full export data."""
    return _mock_repo(_FULL_EXPORT_DATA)


@pytest.fixture
def mock_repo_no_results() -> MagicMock:
    """Mock repository returning None (no results found)."""
    return _mock_repo(None)


@pytest.fixture
def mock_repo_empty_rows() -> MagicMock:
    """Mock repository returning export data with no rows."""
    data = {**_FULL_EXPORT_DATA, "rows": []}
    return _mock_repo(data)


@pytest.fixture
def mock_repo_db_error() -> MagicMock:
    """Mock repository that raises PersistenceError on get_export_data."""
    from fbf.core.persistence import PersistenceError

    repo = MagicMock()
    repo.get_export_data.side_effect = PersistenceError("Database locked")
    return repo


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestExportCommand:
    def test_default_csv_export(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "export_out"
        rc = main(["export", "study-export-001", "--output", str(out_dir)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Exporting study-export-001" in out
        assert "Format: CSV" in out
        assert "Rows Written: 6" in out

        csv_path = out_dir / "study-export-001_export.csv"
        assert csv_path.exists()
        with open(csv_path) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 6
        assert rows[0]["cohort_start_date"] == "2020-01-01"
        assert rows[0]["month_index"] == "0"
        assert rows[0]["success"] == "1"

    def test_json_export_full(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "json_full"
        rc = main(["export", "study-export-001", "--format", "json", "--output", str(out_dir)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Format: JSON" in out
        assert "Metrics: full" in out

        json_path = out_dir / "study-export-001_export.json"
        assert json_path.exists()
        with open(json_path) as f:
            data = json.load(f)
        assert data["study_id"] == "study-export-001"
        assert data["name"] == "Export Test Study"
        assert data["total_units"] == 2
        assert data["success_rate"] == 0.5
        assert len(data["rows"]) == 6
        assert "parameter_keys" in data

    def test_json_export_summary(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "json_summary"
        rc = main(
            [
                "export",
                "study-export-001",
                "--format",
                "json",
                "--metrics",
                "summary",
                "--output",
                str(out_dir),
            ]
        )
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Metrics: summary" in out

        json_path = out_dir / "study-export-001_export.json"
        assert json_path.exists()
        with open(json_path) as f:
            data = json.load(f)
        assert data["study_id"] == "study-export-001"
        assert data["total_units"] == 2
        assert data["success_rate"] == 0.5
        assert "rows" not in data

    def test_export_with_output_path(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        output_file = tmp_path / "custom_output.csv"
        rc = main(["export", "study-export-001", "--output", str(output_file)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert str(output_file) in out
        assert output_file.exists()

    def test_study_not_found(
        self,
        mock_repo_no_results: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_no_results,
        )
        rc = main(["export", "nonexistent-study"])
        assert rc == ExitCode.ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out
        assert "nonexistent-study" in out

    def test_no_results(
        self,
        mock_repo_no_results: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_no_results,
        )
        rc = main(["export", "study-no-results"])
        assert rc == ExitCode.ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out

    def test_database_unreachable(
        self,
        mock_repo_db_error: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_db_error,
        )
        rc = main(["export", "study-abc123"])
        assert rc == ExitCode.DATABASE_ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out

    def test_help_text(self, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main(["export", "--help"])
        assert exc_info.value.code == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "export" in out.lower()
        assert "--format" in out
        assert "--output" in out
        assert "--metrics" in out
        assert "study_id" in out

    def test_command_registered(self) -> None:
        assert "export" in COMMANDS
        assert COMMANDS["export"] is ExportCommand

    def test_csv_content_is_valid(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "csv_validate"
        rc = main(["export", "study-export-001", "--format", "csv", "--output", str(out_dir)])
        assert rc == ExitCode.SUCCESS

        csv_path = out_dir / "study-export-001_export.csv"
        content = csv_path.read_text()
        assert content.startswith(
            "cohort_start_date,equity_allocation,month_index,portfolio_value,withdrawal,success"
        )
        lines = content.strip().splitlines()
        assert len(lines) == 7  # header + 6 data rows

    def test_json_content_is_valid(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "json_validate"
        rc = main(["export", "study-export-001", "--format", "json", "--output", str(out_dir)])
        assert rc == ExitCode.SUCCESS

        json_path = out_dir / "study-export-001_export.json"
        data = json.loads(json_path.read_text())
        assert data["study_id"] == "study-export-001"
        assert data["name"] == "Export Test Study"
        assert data["revision"] == "1.0"
        assert data["duration_seconds"] == 120.5
        assert data["total_units"] == 2
        assert data["success_count"] == 1
        assert data["failure_count"] == 1
        assert data["parameter_keys"] == ["equity_allocation"]

        rows = data["rows"]
        assert len(rows) == 6
        for r in rows:
            assert "cohort_start_date" in r
            assert "equity_allocation" in r
            assert "month_index" in r
            assert "portfolio_value" in r
            assert "withdrawal" in r
            assert "success" in r

    def test_csv_has_parameter_columns(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "csv_params"
        rc = main(["export", "study-export-001", "--format", "csv", "--output", str(out_dir)])
        assert rc == ExitCode.SUCCESS

        csv_path = out_dir / "study-export-001_export.csv"
        with open(csv_path) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert reader.fieldnames is not None
        assert "equity_allocation" in reader.fieldnames
        assert rows[0]["equity_allocation"] == "0.75"
        assert rows[3]["equity_allocation"] == "0.50"

    def test_json_output_contains_rows_object(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "json_rows"
        rc = main(
            [
                "export",
                "study-export-001",
                "--format",
                "json",
                "--metrics",
                "full",
                "--output",
                str(out_dir),
            ]
        )
        assert rc == ExitCode.SUCCESS

        json_path = out_dir / "study-export-001_export.json"
        data = json.loads(json_path.read_text())
        assert isinstance(data["rows"], list)
        assert len(data["rows"]) == 6
        row = data["rows"][0]
        assert row["cohort_start_date"] == "2020-01-01"
        assert row["month_index"] == 0
        assert row["success"] == 1

    def test_output_dir_created_automatically(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "new_dir" / "nested"
        assert not out_dir.exists()
        rc = main(["export", "study-export-001", "--output", str(out_dir)])
        assert rc == ExitCode.SUCCESS
        assert out_dir.exists()
        assert (out_dir / "study-export-001_export.csv").exists()


class TestExportEdgeCases:
    def test_empty_database(
        self,
        mock_repo_no_results: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_no_results,
        )
        rc = main(["export", "any-study"])
        assert rc == ExitCode.ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out

    def test_aggregated_metrics_shows_notice_and_falls_back(
        self,
        mock_repo_full: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_full,
        )
        out_dir = tmp_path / "aggregated"
        rc = main(
            [
                "export",
                "study-export-001",
                "--format",
                "json",
                "--metrics",
                "aggregated",
                "--output",
                str(out_dir),
            ]
        )
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "aggregated format not yet implemented" in out

        json_path = out_dir / "study-export-001_export.json"
        data = json.loads(json_path.read_text())
        assert "rows" in data

    def test_csv_empty_rows_not_written(
        self,
        mock_repo_empty_rows: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(
            "fbf.cli.commands.export_command.SQLiteRepository",
            lambda _db: mock_repo_empty_rows,
        )
        rc = main(["export", "study-empty"])
        assert rc == ExitCode.ERROR
        out = capsys.readouterr().out
        assert "ERROR" in out
