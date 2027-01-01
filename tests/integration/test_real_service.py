"""The commands against a real fbf-api, with its supervisor and an empty PostgreSQL.

It needs Docker and an installed checkout of fbf-api next to this repository, or in ``FBF_API_DIR``.
"""

from __future__ import annotations

import csv
import json
import os
import socket
import subprocess
import time
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path

import fbf.core
import pytest
from fbf.core import (
    StudyConfiguration,
    StudyDefinition,
    cohort_start_states,
    open_study,
    run_cohort_batch,
)
from fbf.core.domain import Currency, Money

from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from fbf.cli.study_file import load_yaml

_REPOSITORY = Path(__file__).resolve().parents[2]
_DATA_DIR = Path(fbf.core.__file__).resolve().parents[3] / "data" / "inputs" / "ern"
# 132 cohorts: some fail, and their months need two requests.
_STUDY = """\
metadata: {name: Three portfolios}
cohorts: {horizon_years: [30], start_date: 1960-01-01, end_date: 1970-12-01}
allocation_policy: {type: ConstantAllocationPolicy, equity_allocation: [0.60, 0.75, 0.90]}
withdrawal_policy: {type: FixedRealWithdrawalPolicy, withdrawal_rate: [0.04]}
"""
_DEADLINE_SECONDS = 60


def _service_checkout() -> Path:
    if configured := os.environ.get("FBF_API_DIR"):
        return Path(configured).resolve()
    # The primary checkout, also from a worktree, which is next to it.
    return _REPOSITORY.parent / "fbf-api"


_SERVICE = _service_checkout()
if not (_SERVICE / ".venv" / "bin" / "fbf-api").exists() or not _DATA_DIR.is_dir():
    pytest.skip(
        "needs checkouts of fbf-api and fbf-core, and the data of tools/fetch_data.py in fbf-core",
        allow_module_level=True,
    )

# Every line of its input is a command of fbf-api to start. All end when the input is closed, which
# also happens if the tests are killed.
_SERVICE_SCRIPT = """
export FBF_API_DATABASE_URL="$FBF_API_TEST_DATABASE_URL"
while read -r command; do fbf-api "$command" & done
kill $(jobs -p); wait
"""


class Service:
    def __init__(self, directory: Path) -> None:
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        self.log = directory / "service.log"
        self.config = directory / "fbf-cli.toml"
        self.config.write_text(f'api.url = "http://127.0.0.1:{port}"\n')
        settings = directory / "fbf-api.toml"
        settings.write_text(
            f"data_dir = {json.dumps(str(_DATA_DIR))}\nport = {port}\n"
            "memory_limit_mb = 1024\nmax_workers = 2\n"
        )
        environment = os.environ | {
            "FBF_API_CONFIG": str(settings),
            "PATH": f"{_SERVICE / '.venv' / 'bin'}:{os.environ['PATH']}",
            # Not the one of the tests, which has the CLI.
            "PYTHONPATH": os.environ.get("FBF_CORE_SRC", ""),
        }
        with self.log.open("wb") as log:
            self.process = subprocess.Popen(
                [_SERVICE / "tools" / "test-database.sh", "bash", "-c", _SERVICE_SCRIPT],
                stdin=subprocess.PIPE,
                stdout=log,
                stderr=log,
                env=environment,
                text=True,
            )

    def start(self, command: str) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(f"{command}\n")
        self.process.stdin.flush()

    def stop(self) -> None:
        self.process.communicate(timeout=_DEADLINE_SECONDS)

    def cli(self, *arguments: object) -> int:
        return main(["--config", str(self.config), *map(str, arguments)])

    def wait_until(self, condition: Callable[[], bool]) -> None:
        end = time.monotonic() + _DEADLINE_SECONDS
        while not condition():
            assert time.monotonic() < end, self.log.read_text()
            assert self.process.poll() is None, self.log.read_text()
            time.sleep(0.1)


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    service = Service(tmp_path)
    try:
        yield service
    finally:
        service.stop()


def _field(output: str, name: str) -> str:
    (value,) = [
        line.partition(":")[2].strip()
        for line in output.splitlines()
        if line.startswith(f"{name}:")
    ]
    return value


def test_a_study_from_its_file_to_its_exported_results(
    service: Service, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def output(*arguments: object) -> str:
        capsys.readouterr()
        code = service.cli(*arguments)
        captured = capsys.readouterr()
        assert code == ExitCode.SUCCESS, captured.err
        return captured.out

    def state(uuid: str) -> str:
        state = _field(output("status", uuid), "State")
        assert state != "failed", service.log.read_text()
        return state

    file = tmp_path / "study.yaml"
    file.write_text(_STUDY)
    service.start("serve")
    service.wait_until(lambda: service.cli("list") == ExitCode.SUCCESS)

    assert "Validation: PASSED" in output("validate", file)

    # No supervisor is running, so the run waits, and nothing here depends on this process.
    sent = output("run", file)
    assert "No supervisor is running" in sent
    run = _field(sent, "Run")
    assert _field(output("pause", run), "State") == "paused"
    assert _field(output("resume", run), "State") == "queued"
    cancelled = _field(output("run", file), "Run")
    assert _field(output("cancel", cancelled), "State") == "cancelled"
    assert service.cli("resume", cancelled) == ExitCode.ERROR
    assert service.cli("export", run, "--output", tmp_path / "early") == ExitCode.ERROR
    assert not list(tmp_path.glob("early/*"))
    search = _field(output("optimize", file), "Run")

    service.start("work")
    service.wait_until(lambda: state(run) == state(search) == "completed")

    listed = json.loads(output("list", "--format", "json"))["runs"]
    assert {item["uuid"]: item["state"] for item in listed} == {
        run: "completed",
        cancelled: "cancelled",
        search: "completed",
    }

    # What Core says of the same study, without the service.
    config = StudyConfiguration.from_mapping(load_yaml(file))
    capital = Money(Decimal(1000000), Currency.EUR)
    study = open_study(StudyDefinition(config, capital), str(_DATA_DIR))
    outcomes = run_cohort_batch(study, range(len(study.cohorts))).outcomes
    failed = [
        sum(not item.success for item in outcomes if item.configuration_index == index)
        for index in range(3)
    ]

    assert len(study.cohorts) == 132
    assert any(failed)

    cells = output("results", run).splitlines()
    assert len(cells) == 3
    for count, cell in zip(failed, cells, strict=True):
        assert f" units_failed={count} " in cell

    exported = tmp_path / "outcomes.csv"
    output("export", run, "--output", exported)
    with exported.open(newline="") as table:
        rows = {
            (int(row["configuration_index"]), int(row["cohort_index"])): row["final_wealth"]
            for row in csv.DictReader(table)
        }
    assert rows == {
        (item.configuration_index, item.cohort_index): str(item.final_wealth.amount)
        for item in outcomes
    }

    summary = tmp_path / "summary.csv"
    assert "Rows:           3" in output("export", run, "--data", "summary", "--output", summary)
    with summary.open(newline="") as table:
        assert [int(row["successes"]) for row in csv.DictReader(table)] == [
            132 - count for count in failed
        ]

    months = tmp_path / "months.json"
    output("export", run, "--data", "months", "--configuration", 1, "--format", "json",
           "--output", months)
    cohorts = {row["cohort_index"] for row in json.loads(months.read_text())["rows"]}
    assert cohorts == set(range(len(study.cohorts)))

    comparison = output("compare", run)
    assert "equity_allocation=0.6" in comparison
    for count in failed:
        assert f"{Decimal(132 - count) / 132:.2%}" in comparison

    rates = output("highest-rates", search, "--target", "0.95")
    assert rates.count("equity_allocation=") == 3
    assert "%" in rates

    # The cohorts that start in one state of the market, as Core gives it.
    chosen = [
        index for index, start in enumerate(cohort_start_states(study)) if start.drawdown > 0
    ]
    assert 0 < len(chosen) < 132
    group = output("compare", run, "--start", "drawdown>0")
    assert _field(group, "Cohorts") == str(len(chosen))
    assert _field(group, "Simulations") == str(3 * len(chosen))
    for index in range(3):
        survived = sum(
            item.success
            for item in outcomes
            if item.configuration_index == index and item.cohort_index in chosen
        )
        assert f"{Decimal(survived) / len(chosen):.2%}" in group
    group = output("highest-rates", search, "--start", "drawdown>0")
    assert _field(group, "Cohorts") == str(len(chosen))
    assert service.cli("compare", run, "--start", "cape>900") == ExitCode.VALIDATION_ERROR
    assert "no cohort of the run matches cape>900" in capsys.readouterr().err

    output("delete", run, "--yes")
    assert service.cli("status", run) == ExitCode.ERROR
    left = json.loads(output("list", "--format", "json"))["runs"]
    assert {item["uuid"] for item in left} == {cancelled, search}
