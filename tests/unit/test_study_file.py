"""A YAML study as the JSON that is sent to the service."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest

from fbf.cli.error_handling import CommandError, ExitCode
from fbf.cli.study_file import read_study


def _read(tmp_path: Path, text: str) -> dict[str, Any]:
    path = tmp_path / "study.yaml"
    path.write_text(text, encoding="utf-8")
    return read_study(str(path))


def _sent(tmp_path: Path, value: str) -> str:
    """Return the JSON that is sent for a value written in YAML."""
    return json.dumps(_read(tmp_path, f"x: {value}\n")["x"])


@pytest.mark.parametrize(
    ("yaml_value", "json_value"),
    [
        # A quoted number keeps every digit, and a plain one is the float that YAML reads.
        ("'0.04000000000000000000000000000001'", '"0.04000000000000000000000000000001"'),
        ("0.04000000000000000000000000000001", "0.04"),
        ("4e-2", '"4e-2"'),  # YAML 1.1 reads it as a text
        ("4.0e-2", "0.04"),
        ("1.0e-7", "1e-07"),
        ("9007199254740993", "9007199254740993"),
        ("123456789012345678901234567890123", "123456789012345678901234567890123"),
        (".inf", "Infinity"),
        ("-.inf", "-Infinity"),
        ("yes", "true"),
        ("null", "null"),
        ("2016-12-01", '"2016-12-01"'),
        ("[{start_date: 1960-01-31}]", '[{"start_date": "1960-01-31"}]'),
    ],
)
def test_sends_each_value_as_yaml_reads_it(
    yaml_value: str, json_value: str, tmp_path: Path
) -> None:
    assert _sent(tmp_path, yaml_value) == json_value


def test_sends_not_a_number(tmp_path: Path) -> None:
    assert math.isnan(_read(tmp_path, "x: .nan\n")["x"])


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("1: 2\n", "the study has a key that is not text: 1"),
        ("a: {b: [{true: 1}]}\n", "a.b[0] has a key that is not text: True"),
        ("metadata: {name: !!binary aGVsbG8=}\n", "metadata.name is binary data"),
        ("loans: !!set {a: null}\n", "loans is a set"),
        ("experiments: !!omap [{a: 1}]\n", "experiments[0] is a pair"),
        (
            "cohorts: {start_date: 1960-01-01 10:00:00}\n",
            "cohorts.start_date must be a date without a time component",
        ),
        ("a: &a [*a]\n", "maximum recursion depth"),
        ("a: 0x" + "f" * 5000 + "\n", "integer string conversion"),
        (
            "a: &a [x,x,x,x,x,x,x,x,x,x]\n"
            + "".join(
                f"{name}: &{name} [{','.join([f'*{other}'] * 10)}]\n"
                for other, name in zip("abcdefg", "bcdefgh", strict=True)
            ),
            "the study is too large",
        ),
        (
            "a: &a [[],[],[],[],[],[],[],[],[],[]]\n"
            + "".join(
                f"{name}: &{name} [{','.join([f'*{other}'] * 10)}]\n"
                for other, name in zip("abcdefg", "bcdefgh", strict=True)
            ),
            "the study is too large",
        ),
    ],
    ids=["int-key", "nested-key", "binary", "set", "pairs", "datetime", "recursive", "long-int",
         "aliases", "empty-aliases"],
)
def test_refuses_what_json_cannot_hold(text: str, reason: str, tmp_path: Path) -> None:
    with pytest.raises(CommandError) as error:
        _read(tmp_path, text)

    assert error.value.exit_code == ExitCode.VALIDATION_ERROR
    assert str(error.value).startswith(f"Invalid study in {tmp_path / 'study.yaml'}: ")
    assert reason in str(error.value)
