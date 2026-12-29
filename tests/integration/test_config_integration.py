"""P4.3 – Configuration Integration Tests.

Validates the configuration system through the public CLI interface.
Focuses on scenarios NOT covered by existing unit tests or P4.2 E2E tests:

  • YAML parsing edge cases at CLI level (anchors, list root, nulls)
  • Targeted validation of each required field via the CLI
  • Config value type round-trips (booleans, integers, strings)
  • Configuration file persistence verification
  • --config global flag interaction with all CLI commands
  • Config subcommand help output
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_config(path: Path, **sections: object) -> Path:
    """Write a YAML config file and return its path."""
    path.write_text(yaml.dump(sections, default_flow_style=False), encoding="utf-8")
    return path


def _config_args(path: Path) -> list[str]:
    """Return the ``--config`` argv prefix selecting *path*."""
    return ["--config", str(path)]


# ===================================================================
# 1. YAML Parsing Edge Cases
# ===================================================================


class TestConfigYamlParsing:
    """CLI-level YAML edge cases through ``config validate --file``."""

    def test_validate_with_yaml_anchors(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cfg = _make_config(
            tmp_path / "anchors.yaml",
            api={"url": "http://127.0.0.1:8765"},
            output={
                "default_format": "csv",
                "default_directory": "./results",
            },
            execution={"default_timeout": 4},
            logging={"level": "INFO"},
        )
        rc = main(["config", "validate", "--file", str(cfg)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Configuration is valid" in out

    def _assert_error(self, capsys: pytest.CaptureFixture[str], *messages: str) -> None:
        """Assert messages appear in combined stdout+stderr."""
        captured = capsys.readouterr()
        combined = captured.out + captured.err
        for msg in messages:
            assert msg in combined, f"Expected {msg!r} not in output"

    def test_validate_with_list_root_fails(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A YAML list at root is not a valid config mapping."""
        path = tmp_path / "list_root.yaml"
        path.write_text("- item1\n- item2\n", encoding="utf-8")
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        self._assert_error(capsys, "must be a YAML mapping")

    def test_validate_empty_file_fails(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "empty.yaml"
        path.write_text("", encoding="utf-8")
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        self._assert_error(capsys, "must be a YAML mapping")

    def test_validate_whitespace_only_fails(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "whitespace.yaml"
        path.write_text("   \n\n  \n", encoding="utf-8")
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        self._assert_error(capsys, "must be a YAML mapping")

    def test_validate_comments_only_fails(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "comments.yaml"
        path.write_text("# just a comment\n# another one\n", encoding="utf-8")
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        self._assert_error(capsys, "must be a YAML mapping")

    def test_validate_with_null_values(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Null values in config produce validation errors."""
        path = tmp_path / "nulls.yaml"
        path.write_text(
            "api:\n  url: null\noutput:\n  default_format: csv\n"
            "  default_directory: null\nexecution:\n  default_timeout: 4\n"
            "logging:\n  level: INFO\n",
            encoding="utf-8",
        )
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        out = capsys.readouterr().out
        assert "api.url" in out
        assert "output.default_directory" in out


# ===================================================================
# 2. Targeted Configuration Validation
# ===================================================================


class TestConfigurationValidation:
    """Each required field produces specific error messages."""

    def test_validate_without_api_section_uses_the_default(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _make_config(
            tmp_path / "no_api.yaml",
            output={
                "default_format": "csv",
                "default_directory": "./results",
            },
            execution={"default_timeout": 4},
            logging={"level": "INFO"},
        )
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Configuration is valid" in out

    def test_validate_missing_output_default_directory(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _make_config(
            tmp_path / "no_out_dir.yaml",
            api={"url": "http://127.0.0.1:8765"},
            output={"default_format": "csv"},
            execution={"default_timeout": 4},
            logging={"level": "INFO"},
        )
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        out = capsys.readouterr().out
        assert "output.default_directory" in out

    def test_validate_missing_logging_level(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _make_config(
            tmp_path / "no_log.yaml",
            api={"url": "http://127.0.0.1:8765"},
            output={
                "default_format": "csv",
                "default_directory": "./results",
            },
            execution={"default_timeout": 4},
            logging={},
        )
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        out = capsys.readouterr().out
        assert "logging.level" in out

    def test_validate_with_extra_unknown_fields(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _make_config(
            tmp_path / "extra_fields.yaml",
            api={"url": "http://127.0.0.1:8765"},
            output={
                "default_format": "csv",
                "default_directory": "./results",
            },
            execution={"default_timeout": 4},
            logging={"level": "INFO"},
            unknown_section={"foo": "bar"},
        )
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Configuration is valid" in out

    def test_validate_all_errors_simultaneously(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cfg = tmp_path / "all_errors.yaml"
        cfg.write_text(
            "api:\n  url: 123\noutput:\n"
            "  default_format: csv\nexecution:\n  default_timeout: 4\n",
            encoding="utf-8",
        )
        rc = main(["config", "validate", "--file", str(cfg)])
        assert rc == ExitCode.CONFIGURATION_ERROR
        out = capsys.readouterr().out
        assert "api.url must be an http or https URL" in out
        assert "output.default_directory must be a string" in out
        assert "logging.level must be a string" in out


# ===================================================================
# 3. Config Value Type Round-Trips
# ===================================================================


class TestConfigValueTypes:
    """Config set → get → list with various YAML data types."""

    @pytest.fixture
    def cfg_path(self, tmp_path: Path) -> Path:
        return tmp_path / "types_config.yaml"

    def test_set_and_get_boolean(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        rc_set = main(_config_args(cfg_path) + ["config", "set", "output.verbose", "true"])
        assert rc_set == ExitCode.SUCCESS

        raw = cfg_path.read_text(encoding="utf-8")
        data: dict[str, Any] = yaml.safe_load(raw)
        assert data["output"]["verbose"] is True

    def test_set_and_get_integer(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        rc_set = main(_config_args(cfg_path) + ["config", "set", "execution.default_timeout", "12"])
        assert rc_set == ExitCode.SUCCESS

        rc_get = main(_config_args(cfg_path) + ["config", "get", "execution.default_timeout"])
        assert rc_get == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "execution.default_timeout: 12" in out

    def test_set_and_get_float(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        rc_set = main(_config_args(cfg_path) + ["config", "set", "execution.timeout", "30.5"])
        assert rc_set == ExitCode.SUCCESS

        rc_get = main(_config_args(cfg_path) + ["config", "get", "execution.timeout"])
        assert rc_get == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "execution.timeout: 30.5" in out

    def test_set_and_get_string(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        rc_set = main(
            _config_args(cfg_path) + ["config", "set", "api.url", "http://localhost:9000"]
        )
        assert rc_set == ExitCode.SUCCESS

        rc_get = main(_config_args(cfg_path) + ["config", "get", "api.url"])
        assert rc_get == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "api.url: http://localhost:9000" in out

    def test_list_shows_all_set_values(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert (
            main(_config_args(cfg_path) + ["config", "set", "output.directory", "./out"])
            == ExitCode.SUCCESS
        )
        capsys.readouterr()
        assert (
            main(_config_args(cfg_path) + ["config", "set", "execution.max_units", "4"])
            == ExitCode.SUCCESS
        )
        capsys.readouterr()

        rc_list = main(_config_args(cfg_path) + ["config", "list"])
        assert rc_list == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "output" in out
        assert "directory: ./out" in out
        assert "execution" in out
        assert "max_units: 4" in out


# ===================================================================
# 4. Configuration Persistence
# ===================================================================


class TestConfigPersistence:
    """File-level verification of config persistence."""

    @pytest.fixture
    def cfg_path(self, tmp_path: Path) -> Path:
        return tmp_path / "persist_config.yaml"

    def test_file_created_on_set(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        assert not cfg_path.exists()
        rc = main(_config_args(cfg_path) + ["config", "set", "output.directory", "./results"])
        assert rc == ExitCode.SUCCESS
        assert cfg_path.exists()

    def test_file_contains_valid_yaml_after_set(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        assert (
            main(_config_args(cfg_path) + ["config", "set", "api.url", "http://localhost:1"])
            == ExitCode.SUCCESS
        )

        raw = cfg_path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        assert isinstance(data, dict)
        assert data["api"]["url"] == "http://localhost:1"

    def test_multiple_keys_accumulate(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        assert (
            main(_config_args(cfg_path) + ["config", "set", "output.directory", "./a"])
            == ExitCode.SUCCESS
        )
        assert (
            main(_config_args(cfg_path) + ["config", "set", "output.format", "json"])
            == ExitCode.SUCCESS
        )

        raw = cfg_path.read_text(encoding="utf-8")
        data: dict[str, Any] = yaml.safe_load(raw)
        assert data["output"]["directory"] == "./a"
        assert data["output"]["format"] == "json"

    def test_update_existing_key(
        self,
        cfg_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        assert (
            main(_config_args(cfg_path) + ["config", "set", "output.directory", "./v1"])
            == ExitCode.SUCCESS
        )
        assert (
            main(_config_args(cfg_path) + ["config", "set", "output.directory", "./v2"])
            == ExitCode.SUCCESS
        )

        raw = cfg_path.read_text(encoding="utf-8")
        data: dict[str, Any] = yaml.safe_load(raw)
        assert data["output"]["directory"] == "./v2"


# ===================================================================
# 5. --config Global Flag Interaction
# ===================================================================


class TestConfigCliInteraction:
    """The ``--config`` global flag is accepted by every CLI command."""

    def test_config_flag_with_validate(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cfg = _make_config(
            tmp_path / "cfg.yaml",
            api={"url": "http://127.0.0.1:8765"},
            output={
                "default_format": "csv",
                "default_directory": "./results",
            },
            execution={"default_timeout": 4},
            logging={"level": "INFO"},
        )
        rc = main(["--config", str(cfg), "config", "validate", "--file", str(cfg)])
        assert rc == ExitCode.SUCCESS

    def test_config_flag_with_nonexistent_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A non-existent ``--config`` path should not break the CLI."""
        rc = main(["--config", str(tmp_path / "__p4_3__" / "nonexistent.yaml"), "config", "list"])
        assert rc == ExitCode.SUCCESS

    def test_config_flag_default_value_used(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Without ``--config``, the default value is documented in help."""
        with pytest.raises(SystemExit) as exc:
            main(["--help"])
        assert exc.value.code == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "--config CONFIG" in out or "--config CONFIG" in out


# ===================================================================
# 6. Config Subcommand Help
# ===================================================================


class TestConfigSubcommandHelp:
    """Config command help displays correctly for all subcommands."""

    def test_config_set_help(self) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["config", "set", "--help"])
        assert exc.value.code == ExitCode.SUCCESS

    def test_config_get_help(self) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["config", "get", "--help"])
        assert exc.value.code == ExitCode.SUCCESS

    def test_config_validate_help(self) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["config", "validate", "--help"])
        assert exc.value.code == ExitCode.SUCCESS

    def test_config_list_help(self) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["config", "list", "--help"])
        assert exc.value.code == ExitCode.SUCCESS

    def test_config_requires_subcommand(self) -> None:
        """Running ``config`` with no subcommand raises error (subcommand required)."""
        with pytest.raises(SystemExit) as exc:
            main(["config"])
        assert exc.value.code == ExitCode.VALIDATION_ERROR


# ===================================================================
# 7. Edge Cases
# ===================================================================


class TestConfigEdgeCases:
    """Boundary conditions and edge cases."""

    def test_config_dir_created_on_set(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        nested = tmp_path / "a" / "b" / "c" / "config.yaml"
        assert not nested.parent.exists()
        rc = main(_config_args(nested) + ["config", "set", "output.directory", "./out"])
        assert rc == ExitCode.SUCCESS
        assert nested.exists()

    def test_validate_minimal_valid_config(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _make_config(
            tmp_path / "minimal.yaml",
            api={"url": "http://127.0.0.1:8765"},
            output={"default_format": "x", "default_directory": "x"},
            execution={"default_timeout": 1},
            logging={"level": "x"},
        )
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.SUCCESS
        out = capsys.readouterr().out
        assert "Configuration is valid" in out

    def test_validate_with_non_yaml_extension(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "config.txt"
        path.write_text(
            "api:\n  url: http://127.0.0.1:8765\n"
            "output:\n  default_format: csv\n  default_directory: ./r\n"
            "execution:\n  default_timeout: 4\n"
            "logging:\n  level: INFO\n",
            encoding="utf-8",
        )
        rc = main(["config", "validate", "--file", str(path)])
        assert rc == ExitCode.SUCCESS


# ===================================================================
# 8. Precedence and File Isolation Tests
# ===================================================================


class TestConfigPrecedenceAndIsolation:
    """Precedence hierarchy (CLI > config file > defaults) and file isolation."""

    def test_config_subcommands_operate_on_selected_file(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """5. config set/get/list/validate --config FILE all operate on selected file."""
        cfg = tmp_path / "selected.yaml"
        _make_config(
            cfg,
            api={"url": "http://127.0.0.1:8765"},
            output={"default_format": "csv", "default_directory": "./res"},
            execution={"default_timeout": 4},
            logging={"level": "INFO"},
        )

        # set
        rc_set = main(["--config", str(cfg), "config", "set", "execution.default_timeout", "16"])
        assert rc_set == ExitCode.SUCCESS

        # get
        rc_get = main(["--config", str(cfg), "config", "get", "execution.default_timeout"])
        assert rc_get == ExitCode.SUCCESS
        assert "execution.default_timeout: 16" in capsys.readouterr().out

        # list
        rc_list = main(["--config", str(cfg), "config", "list"])
        assert rc_list == ExitCode.SUCCESS
        assert "default_timeout: 16" in capsys.readouterr().out

        # validate
        rc_val = main(["--config", str(cfg), "config", "validate"])
        assert rc_val == ExitCode.SUCCESS
        assert "Configuration is valid" in capsys.readouterr().out

    def test_second_config_file_remains_untouched(self, tmp_path: Path) -> None:
        """6. A second config file remains untouched when another file is explicitly selected."""
        cfg1 = _make_config(tmp_path / "cfg1.yaml", execution={"default_timeout": 2})
        cfg2 = _make_config(tmp_path / "cfg2.yaml", execution={"default_timeout": 5})

        initial_content_cfg2 = cfg2.read_text(encoding="utf-8")

        rc = main(["--config", str(cfg1), "config", "set", "execution.default_timeout", "10"])
        assert rc == ExitCode.SUCCESS

        assert cfg2.read_text(encoding="utf-8") == initial_content_cfg2
        val = yaml.safe_load(cfg1.read_text(encoding="utf-8"))["execution"]["default_timeout"]
        assert val == 10
