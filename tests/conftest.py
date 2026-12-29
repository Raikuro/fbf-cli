from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from threading import Thread

import pytest

from fbf.cli.main import main
from tests.support import FakeService

type RunCli = Callable[..., int]


@pytest.fixture
def service() -> Iterator[FakeService]:
    with FakeService() as service:
        thread = Thread(target=service.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        yield service
        service.shutdown()
        thread.join()


@pytest.fixture
def cli(service: FakeService, tmp_path: Path) -> RunCli:
    """Run the CLI with the address of the fake service in its settings file."""
    settings = tmp_path / "fbf-cli.toml"
    settings.write_text(f'api.url = "{service.url}"\n', encoding="utf-8")
    return lambda *arguments: main(["--config", str(settings), *map(str, arguments)])
