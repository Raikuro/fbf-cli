"""Installed-only dataset discovery through the CLI (Phase 2 closure, 2.8).

Proves the ``--data-dir`` flag drives real dataset discovery/execution from a
self-contained external Dataset Directory (the exact installed-only
deployment scenario): no repository, no repo ``data/`` directory.  The
dataset bundle is written inline following the documented contract
(fbf-core ``DATASETS.md``); nothing here depends on committed data.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main

_STUDY_YAML = """\
metadata:
  name: "CLI installed-only discovery"
  version: "1.0"
  description: "Exercise --data-dir against an external dataset bundle"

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


def _snapshot(year: int, month: int, level: Decimal) -> dict[str, object]:
    return {
        "date": f"{year:04d}-{month:02d}-01",
        "index_levels": {"equity": str(level), "bond": str(level / Decimal("2"))},
        "inflation": "0.00",
        "inflation_cumulative": "1.00",
        "is_ath": True,
        "is_underwater": False,
        "running_ath": str(level),
    }


def _write_bundle(data_dir: Path, identifier: str = "synthetic_ret") -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    level = Decimal("100.00")
    snapshots = []
    for i in range(40):
        year, month = 2000 + i // 12, i % 12 + 1
        snapshots.append(_snapshot(year, month, level))
    payload = {
        "version": "V1",
        "frequency": "monthly",
        "snapshots": snapshots,
    }
    path = data_dir / f"{identifier}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _study(tmp_path: Path, identifier: str = "synthetic_ret") -> Path:
    path = tmp_path / "study.yaml"
    path.write_text(_STUDY_YAML.replace("synthetic_ret", identifier), encoding="utf-8")
    return path


class TestInstalledOnlyDatasetDiscovery:
    def test_validate_passes_with_external_bundle(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path / "bundle")
        study = _study(tmp_path)

        rc = main(["--data-dir", str(bundle.parent), "validate", str(study)])

        assert rc == ExitCode.SUCCESS

    def test_unknown_identifier_is_validation_error(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path / "bundle")
        study = _study(tmp_path, identifier="NOT_PRESENT")

        rc = main(["--data-dir", str(bundle.parent), "validate", str(study)])

        assert rc == ExitCode.VALIDATION_ERROR

    def test_missing_dataset_directory_is_validation_error(self, tmp_path: Path) -> None:
        study = _study(tmp_path)

        rc = main(["--data-dir", str(tmp_path / "missing"), "validate", str(study)])

        assert rc == ExitCode.VALIDATION_ERROR

    def test_no_data_dir_does_not_fall_back_to_repo_path(self, tmp_path: Path) -> None:
        study = _study(tmp_path)

        rc = main(["validate", str(study)])

        assert rc == ExitCode.VALIDATION_ERROR
