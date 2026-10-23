"""Installed-only dataset discovery through the CLI (Phase 2 closure, 2.8).

Proves the ``--data-dir`` flag drives real dataset loading/validation from a
self-contained external Dataset Directory (the exact installed-only
deployment scenario): no repository, no repo ``data/`` directory.  The
directory is written inline following the canonical CSV contract documented in
fbf-core ``DATASETS.md``; nothing here depends on committed data.
"""

from __future__ import annotations

from pathlib import Path

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

_STUDY_YAML = """\
metadata:
  name: "CLI installed-only discovery"
  version: "1.0"
  description: "Exercise --data-dir against an external dataset directory"

dataset:
  identifier: "synthetic_ret"

cohorts:
  horizon_years: [1]

allocation_policy:
  type: "ConstantAllocationPolicy"
  equity_allocation: [1.0]

withdrawal_policy:
  type: "FixedRealWithdrawalPolicy"
  withdrawal_rate: [0.04]
"""

_CANONICAL_FILES = (
    "spx_tr_real.csv",
    "spx_tr.csv",
    "bond_10y_tr_real.csv",
    "cpi.csv",
)


def _write_bundle(data_dir: Path, *, missing: str | None = None) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    for filename in _CANONICAL_FILES:
        if filename == missing:
            continue
        rows = ["date,value"]
        level = 100.0
        year, month = 1871, 2
        while (year, month) <= (2026, 12):
            rows.append(f"{year:04d}-{month:02d}-01,{level:.2f}")
            level += 1.0
            month += 1
            if month == 13:
                year, month = year + 1, 1
        (data_dir / filename).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return data_dir


def _study(tmp_path: Path) -> Path:
    path = tmp_path / "study.yaml"
    path.write_text(_STUDY_YAML, encoding="utf-8")
    return path


class TestInstalledOnlyDatasetDiscovery:
    def test_validate_passes_with_external_directory(self, tmp_path: Path) -> None:
        data_dir = _write_bundle(tmp_path / "bundle")
        study = _study(tmp_path)

        rc = main(["--data-dir", str(data_dir), "validate", str(study)])

        assert rc == ExitCode.SUCCESS

    def test_missing_canonical_file_is_validation_error(self, tmp_path: Path) -> None:
        data_dir = _write_bundle(
            tmp_path / "bundle", missing="bond_10y_tr_real.csv"
        )
        study = _study(tmp_path)

        rc = main(["--data-dir", str(data_dir), "validate", str(study)])

        assert rc == ExitCode.VALIDATION_ERROR

    def test_missing_dataset_directory_is_validation_error(self, tmp_path: Path) -> None:
        study = _study(tmp_path)

        rc = main(["--data-dir", str(tmp_path / "missing"), "validate", str(study)])

        assert rc == ExitCode.VALIDATION_ERROR

    def test_no_data_dir_does_not_fall_back_to_repo_path(self, tmp_path: Path) -> None:
        study = _study(tmp_path)

        rc = main(["validate", str(study)])

        assert rc == ExitCode.VALIDATION_ERROR
