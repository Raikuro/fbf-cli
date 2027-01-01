"""The commands against a real fbf-api, with its supervisor and an empty PostgreSQL.

It needs Docker, and a checkout of fbf-core next to this repository with its service installed.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import socket
import subprocess
import time
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path

import pytest

from fbf.cli.api_client import ApiClient
from fbf.cli.error_handling import ExitCode
from fbf.cli.main import main
from fbf.cli.study_file import read_study

_REPOSITORY = Path(__file__).resolve().parents[2]
# FBF_CORE_SRC is the src of another checkout of fbf-core, whose service is tested.
_CORE = (
    Path(os.environ["FBF_CORE_SRC"]).resolve().parent
    if os.environ.get("FBF_CORE_SRC")
    else _REPOSITORY.parent / "fbf-core"
)
_DATA_DIR = _CORE / "data" / "inputs" / "ern"
# 132 cohorts: some fail, and their months need two requests.
_STUDY = """\
metadata: {name: Three portfolios}
cohorts: {horizon_years: [30], start_date: 1960-01-01, end_date: 1970-12-01}
allocation_policy: {type: ConstantAllocationPolicy, equity_allocation: [0.60, 0.75, 0.90]}
withdrawal_policy: {type: FixedRealWithdrawalPolicy, withdrawal_rate: [0.04]}
"""
# What Core gives for that study without the service: the failed cohorts of each portfolio, the
# final wealth of every simulation, and those of the cohorts that start below the peak.
_COHORTS = 132
_FAILED = [26, 15, 14]
_OUTCOMES_SHA256 = "ffbac7c27528f465029e8bb70d57734e6cfe8e04e315cbf511ed6cbc286d6945"
_COHORTS_BELOW_THE_PEAK = 94
_SURVIVED_BELOW_THE_PEAK = [82, 90, 89]
# The hashes of the definitions that the CLI wrote with its own Core, with 1,000,000 EUR.
_EXAMPLE_HASHES = {
    "basic_minimal.yaml": "2ac0a6948497d8ce67567a872d3d37bd75335ef1ab8b49bc4733e22516efd663",
    "ern_grid.yaml": "55f3be10f81d67ea11ba95e6e298d9f1cafa181a710627e01d0a095f1244d98f",
    "multi_policy.yaml": "95c4da5da67d3b9508f9ab22792801fa22d26bd0f74b9a38535d0f533aaf5a0c",
    "optimize_swr.yaml": "5b051e24a5ba28ff711d61c235adbdb6fb50b40dc4853a04e78bda583e63b04b",
    "sweep_equity_allocation.yaml":
        "f2b6c27c2f96fbe3fe1c47011a506255f1b355c63136dce8728ef0dbd5536b63",
}
_ODD_VALUES = {
    "rate: ['0.04000000000000000000000000000001', '0.1234567890123456789012345678']":
        "7e7ca27b3426872b546e6107f89cb4ff61821c3a7003cdc30360136145713981",
    "rate: [0.04000000000000000000000000000001, 0.1234567890123456789]":
        "c4a3e12bb41afb594173aedcac665b236bedebde7a247d3bd03f44a0290e967c",
    "rate: [4e-2, '4E-2', 1.0e-7, 4.0e-2]":
        "87e1d0fa8dba35b096c489795f5edc39a1fbb4b0ee1e72a37d525543023053f7",
}
_ODD_STUDY = """\
metadata: {name: x}
cohorts: {horizon_years: [30]}
allocation_policy: {type: ConstantAllocationPolicy, equity_allocation: [0.75]}
withdrawal_policy: {type: FixedRealWithdrawalPolicy, withdrawal_RATES}
"""
_DEADLINE_SECONDS = 60


# A worktree of fbf-core uses the environment of the primary checkout, unless it has its own.
_COMMANDS = next(
    (
        commands
        for checkout in (_CORE, _REPOSITORY.parent / "fbf-core")
        if (commands := checkout / ".venv" / "bin").joinpath("fbf-api").exists()
    ),
    None,
)
if _COMMANDS is None or not _DATA_DIR.is_dir():
    pytest.skip(
        "needs a checkout of fbf-core with .venv and the data of tools/fetch_data.py",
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
        self.url = f"http://127.0.0.1:{port}"
        self.config.write_text(f'api.url = "{self.url}"\n')
        settings = directory / "fbf-api.toml"
        settings.write_text(
            f"data_dir = {json.dumps(str(_DATA_DIR))}\nport = {port}\n"
            "memory_limit_mb = 1024\nmax_workers = 2\n"
        )
        environment = os.environ | {
            "FBF_API_CONFIG": str(settings),
            "PATH": f"{_COMMANDS}:{os.environ['PATH']}",
            # Not the one of the tests, which has the CLI.
            "PYTHONPATH": str(_CORE / "src"),
        }
        with self.log.open("wb") as log:
            self.process = subprocess.Popen(
                [_CORE / "tools" / "test-database.sh", "bash", "-c", _SERVICE_SCRIPT],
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

    cells = output("results", run).splitlines()
    assert len(cells) == 3
    for count, cell in zip(_FAILED, cells, strict=True):
        assert f" units_failed={count} " in cell

    exported = tmp_path / "outcomes.csv"
    output("export", run, "--output", exported)
    with exported.open(newline="") as table:
        rows = sorted(
            (int(row["configuration_index"]), int(row["cohort_index"]), row["final_wealth"])
            for row in csv.DictReader(table)
        )
    assert len(rows) == 3 * _COHORTS
    written = "".join(f"{index},{cohort},{wealth}\n" for index, cohort, wealth in rows)
    assert hashlib.sha256(written.encode()).hexdigest() == _OUTCOMES_SHA256

    summary = tmp_path / "summary.csv"
    assert "Rows:           3" in output("export", run, "--data", "summary", "--output", summary)
    with summary.open(newline="") as table:
        assert [int(row["successes"]) for row in csv.DictReader(table)] == [
            _COHORTS - count for count in _FAILED
        ]

    months = tmp_path / "months.json"
    output("export", run, "--data", "months", "--configuration", 1, "--format", "json",
           "--output", months)
    cohorts = {row["cohort_index"] for row in json.loads(months.read_text())["rows"]}
    assert cohorts == set(range(_COHORTS))

    comparison = output("compare", run)
    assert "equity_allocation=0.6" in comparison
    for count in _FAILED:
        assert f"{Decimal(_COHORTS - count) / _COHORTS:.2%}" in comparison

    rates = output("highest-rates", search, "--target", "0.95")
    assert rates.count("equity_allocation=") == 3
    assert "%" in rates

    # The cohorts that start in one state of the market.
    group = output("compare", run, "--start", "drawdown>0")
    assert _field(group, "Cohorts") == str(_COHORTS_BELOW_THE_PEAK)
    assert _field(group, "Simulations") == str(3 * _COHORTS_BELOW_THE_PEAK)
    for survived in _SURVIVED_BELOW_THE_PEAK:
        assert f"{Decimal(survived) / _COHORTS_BELOW_THE_PEAK:.2%}" in group
    group = output("highest-rates", search, "--start", "drawdown>0")
    assert _field(group, "Cohorts") == str(_COHORTS_BELOW_THE_PEAK)
    assert service.cli("compare", run, "--start", "cape>900") == ExitCode.VALIDATION_ERROR
    assert "no cohort of the run matches cape>900" in capsys.readouterr().err

    output("delete", run, "--yes")
    assert service.cli("status", run) == ExitCode.ERROR
    left = json.loads(output("list", "--format", "json"))["runs"]
    assert {item["uuid"] for item in left} == {cancelled, search}


def test_study_with_its_own_cpi_file(
    service: Service, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = _DATA_DIR / "cpi.csv"
    cpi = tmp_path / "cpi.csv"
    cpi.write_bytes(source.read_bytes())
    file = tmp_path / "own-data.yaml"
    file.write_text(_STUDY + "dataset:\n  files:\n    cpi: cpi.csv\n")

    service.start("serve")
    service.wait_until(lambda: service.cli("list") == ExitCode.SUCCESS)

    capsys.readouterr()
    assert service.cli("validate", file) == ExitCode.SUCCESS
    assert "Validation: PASSED" in capsys.readouterr().out

    sent = service.cli("run", file)
    assert sent == ExitCode.SUCCESS
    run = _field(capsys.readouterr().out, "Run")
    service.start("work")

    def completed() -> bool:
        capsys.readouterr()
        assert service.cli("status", run) == ExitCode.SUCCESS
        return _field(capsys.readouterr().out, "State") == "completed"

    service.wait_until(completed)

    summary = tmp_path / "summary.csv"
    assert service.cli("export", run, "--data", "summary", "--output", summary) == ExitCode.SUCCESS
    with summary.open(newline="") as table:
        assert list(csv.DictReader(table))


def test_reads_studies_as_core_does(
    service: Service, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    service.start("serve")
    service.wait_until(lambda: service.cli("list") == ExitCode.SUCCESS)
    client = ApiClient(service.url)

    def definition_hash(file: Path) -> str:
        return client.define(read_study(str(file)), "1000000")["definition_hash"]

    examples = sorted((_REPOSITORY / "examples" / "studies").glob("*.yaml"))
    assert {file.name: definition_hash(file) for file in examples} == _EXAMPLE_HASHES
    file = tmp_path / "study.yaml"
    for values, expected in _ODD_VALUES.items():
        file.write_text(_ODD_STUDY.replace("RATES", values))
        assert definition_hash(file) == expected, values

    # The refusals are those of Core, and the service does not store anything.
    for text, message in (
        ("metadata: {name: x}\n", "cohorts must be a mapping"),
        (
            _STUDY.replace("[0.04]", "[.inf]"),
            "withdrawal_policy.withdrawal_rate[0] must be non-negative and finite, got Infinity",
        ),
        (
            _STUDY.replace("[0.04]", "[.nan]"),
            "withdrawal_policy.withdrawal_rate[0] must be non-negative and finite, got NaN",
        ),
    ):
        file.write_text(text)
        capsys.readouterr()
        assert service.cli("validate", file) == ExitCode.VALIDATION_ERROR
        assert capsys.readouterr().err == f"ERROR: Invalid study in {file}: {message}\n"
    file.write_text(
        _STUDY.replace(", withdrawal_rate: [0.04]", "")
        + "experiments: [{id: one, withdrawal_rate: 0.04, final_value_target: 0}]\n"
    )
    assert service.cli("optimize", file) == ExitCode.VALIDATION_ERROR
    assert capsys.readouterr().err == (
        "ERROR: optimize replaces the withdrawal rates, and this study fixes one in each of its "
        "experiments\n"
    )
    capsys.readouterr()
    assert service.cli("list", "--format", "json") == ExitCode.SUCCESS
    assert json.loads(capsys.readouterr().out)["runs"] == []
