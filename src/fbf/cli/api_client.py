"""HTTP client for the fbf-api service."""

from __future__ import annotations

import contextlib
import json
import time
from collections.abc import Callable, Iterator, Sequence
from decimal import Decimal
from http.client import HTTPException, HTTPResponse, IncompleteRead
from typing import TYPE_CHECKING, Any, TypedDict, cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener
from uuid import UUID

from fbf.cli.error_handling import CommandError, ExitCode

if TYPE_CHECKING:
    from fbf.cli.commands.base import ExecutionContext

# The service opens the whole study before it answers.
_TIMEOUT_SECONDS = 120
# For a question that a command can do without.
_HINT_TIMEOUT_SECONDS = 5
# How many times to ask again when the service is busy and says how long to wait.
_BUSY_ATTEMPTS = 60
# How many times to read the list of runs, which starts again if a run is deleted meanwhile.
_LIST_ATTEMPTS = 3
_CHUNK_BYTES = 64 * 1024
_HOW_TO_START = """\
To start it, in the checkout of fbf-core:
  docker compose up -d --wait
  fbf-api work    # in one terminal
  fbf-api serve   # in another terminal
If it has another address, set api.url in fbf-cli.toml."""


class DefinitionAnswer(TypedDict):
    definition: str
    definition_hash: str
    study_name: str
    configurations: int
    study: dict[str, Any]


class EstimateAnswer(TypedDict):
    study_name: str
    simulations: int
    run_bytes: int
    batch_units: int
    batch_bytes: int
    batches: int
    workers: int


class MemoryAnswer(TypedDict):
    units: int
    run_bytes: int
    batch_units: int
    batch_bytes: int


class RunAnswer(TypedDict):
    uuid: str
    study_name: str
    definition_hash: str
    data_hash: str
    core_version: str
    state: str
    units: int
    batches_total: int
    batches_completed: int
    estimate: MemoryAnswer
    workers: int
    created_at: str
    started_at: str | None
    finished_at: str | None
    error: str | None


class RunPageAnswer(TypedDict):
    runs: list[RunAnswer]
    next: str | None


class ConfigurationAnswer(TypedDict):
    configuration_index: int
    parameters: dict[str, int | bool | str]
    simulations: int
    successes: int
    lowest_final_wealth: str | None
    median_final_wealth: str | None
    mean_final_wealth: str | None
    highest_final_wealth: str | None
    worst_drawdown: float | None
    mean_max_drawdown: float | None
    currency: str


class ResultsAnswer(TypedDict):
    complete: bool
    cohorts: int
    configurations: list[ConfigurationAnswer]


class HighestRateAnswer(TypedDict):
    parameters: dict[str, int | bool | str]
    withdrawal_rate: str | None
    next_rate: str | None
    configuration_index: int | None
    simulations: int
    successes: int | None


class HighestRatesAnswer(TypedDict):
    target: str
    cohorts: int
    rates: list[HighestRateAnswer]


class OutcomeFields(TypedDict):
    configuration_index: int
    cohort_index: int
    success: bool
    failure_month: int | None
    failure_state: str | None
    final_wealth: str
    max_drawdown: float | None
    months_simulated: int


class OutcomeAnswer(OutcomeFields):
    cohort_date: str


class OutcomePageAnswer(TypedDict):
    complete: bool
    outcomes: list[OutcomeAnswer]
    next: str | None


class MonthAnswer(TypedDict):
    date: str
    wealth: str
    withdrawal: str | None
    drawdown: float | None
    equity_weight: str | None
    loan: str | None
    net_worth: str | None


class CohortAnswer(TypedDict):
    cohort_index: int
    cohort_date: str
    outcome: OutcomeFields
    months: list[MonthAnswer]


class TrajectoriesAnswer(TypedDict):
    configuration_index: int
    first_cohort: int
    cohorts: list[CohortAnswer]


class ServiceError(CommandError):
    """The service did not answer, or refused the request."""

    code = ""  # of the error that the service answered


class _NotFound(ServiceError):
    """The service does not have what the request names."""


def _does_not_look_like_the_service(url: str, status: int) -> ServiceError:
    return ServiceError(
        f"{url} does not look like fbf-api (HTTP {status}).", ExitCode.SERVICE_ERROR
    )


def _refusal(url: str, status: int, raw: bytes) -> ServiceError:
    """Return the error for an answer that is not 2xx."""
    try:
        answer = json.loads(raw)["error"]
        message, code = str(answer["message"]), str(answer["code"])
    except (ValueError, LookupError, TypeError):
        return _does_not_look_like_the_service(url, status)
    error = _error(status, message)
    error.code = code
    return error


def _error(status: int, message: str) -> ServiceError:
    if status == 404:
        return _NotFound(message, ExitCode.ERROR)
    if status in (400, 413, 422):
        return ServiceError(message, ExitCode.VALIDATION_ERROR)
    return ServiceError(message, ExitCode.SERVICE_ERROR if status >= 500 else ExitCode.ERROR)


class _Busy(ServiceError):
    """The service refused the request for now, and said when to ask again."""

    def __init__(self, message: str, seconds: int) -> None:
        super().__init__(message, ExitCode.SERVICE_ERROR)
        self.seconds = seconds


class ApiClient:
    """The routes of fbf-api that the CLI uses."""

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")
        # The service is on this computer, where a proxy of the environment has no place.
        self._opener = build_opener(ProxyHandler({}))

    def _request(
        self,
        method: str,
        path: str,
        json_text: str | None = None,
        *,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        return _when_free(
            lambda: self._request_once(
                method, path, json_text, content=content, content_type=content_type
            )
        )

    def _request_once(
        self,
        method: str,
        path: str,
        json_text: str | None,
        timeout: float | None = None,
        *,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        try:
            with self._open(
                method,
                path,
                json_text,
                timeout,
                content=content,
                content_type=content_type,
            ) as response:
                status = response.status
                raw = response.read()
        except (HTTPException, OSError) as error:  # the request was already sent
            raise self._lost(method, path, error) from error
        if status == 204:
            return None
        try:
            return json.loads(raw)
        except ValueError as error:
            raise _does_not_look_like_the_service(self._base_url, status) from error

    def _open(
        self,
        method: str,
        path: str,
        json_text: str | None = None,
        timeout: float | None = None,
        *,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> HTTPResponse:
        """Send a request, and return the answer before its body is read."""
        url = self._base_url
        body = content if content is not None else (
            None if json_text is None else json_text.encode()
        )
        request = Request(url + path, data=body, method=method)
        if body is not None:
            request.add_header(
                "Content-Type",
                content_type if content_type is not None else "application/json",
            )
        try:
            response = self._opener.open(request, timeout=timeout or _TIMEOUT_SECONDS)
        except HTTPError as error:
            with contextlib.suppress(HTTPException, OSError):
                refusal = _refusal(url, error.code, error.read())
                wait = error.headers.get("Retry-After", "")
                if error.code == 503 and wait.isdecimal():
                    raise _Busy(str(refusal), int(wait)) from error
                raise refusal from error
            raise _does_not_look_like_the_service(url, error.code) from error
        except URLError as error:  # it could not connect, or send the request
            raise ServiceError(
                f"fbf-api does not answer at {url}. {error.reason}\n{_HOW_TO_START}",
                ExitCode.SERVICE_ERROR,
            ) from error
        except (HTTPException, OSError) as error:  # the request was already sent
            raise self._lost(method, path, error) from error
        return cast(HTTPResponse, response)

    def _lost(self, method: str, path: str, error: Exception) -> ServiceError:
        """Return the error for a request that was sent and got no whole answer."""
        message = f"fbf-api does not answer at {self._base_url}. {error}"
        if (method, path) == ("POST", "/runs"):
            message += "\nThe run may exist. See the runs with: fbf list"
        if method == "DELETE":
            message += "\nThe run may have been deleted. See the runs with: fbf list"
        return ServiceError(message, ExitCode.SERVICE_ERROR)

    def _pages(self, path: str, query: dict[str, str | int], cursor: str) -> Iterator[Any]:
        """Follow ``next``, which goes back to the service in the parameter ``cursor``."""
        while True:
            page = self._request("GET", f"{path}?{urlencode(query)}")
            yield page
            if page["next"] is None:
                return
            query[cursor] = page["next"]

    def has_no_supervisor(self) -> bool:
        """Say whether the service knows that nothing is running its studies."""
        answer = self._request_once("GET", "/health", None, _HINT_TIMEOUT_SECONDS)
        return isinstance(answer, dict) and answer.get("supervisor_running") is False

    def define(
        self, study: dict[str, Any], initial_wealth: str, *, search_rates: bool = False
    ) -> DefinitionAnswer:
        """Read a study, and return its definition and what the service understood of it."""
        body = {"study": study, "initial_wealth": initial_wealth, "search_rates": search_rates}
        return cast(DefinitionAnswer, self._request("POST", "/definitions", json.dumps(body)))

    def send_file(self, content: bytes) -> str:
        """Send CSV bytes to the service and return their SHA-256 hash."""
        answer = self._request(
            "POST", "/files", content=content, content_type="text/csv"
        )
        if not isinstance(answer, dict):
            raise _does_not_look_like_the_service(self._base_url, 200)
        sha256 = answer.get("sha256")
        if not isinstance(sha256, str):
            raise _does_not_look_like_the_service(self._base_url, 200)
        return sha256

    def create_run(self, definition: str) -> RunAnswer:
        return cast(RunAnswer, self._request("POST", "/runs", definition))

    def estimate(self, definition: str) -> EstimateAnswer:
        return cast(EstimateAnswer, self._request("POST", "/estimates", definition))

    def run(self, uuid: UUID) -> RunAnswer:
        return cast(RunAnswer, self._request("GET", f"/runs/{uuid}"))

    def pause(self, uuid: UUID) -> RunAnswer:
        return cast(RunAnswer, self._request("POST", f"/runs/{uuid}/pause"))

    def resume(self, uuid: UUID) -> RunAnswer:
        return cast(RunAnswer, self._request("POST", f"/runs/{uuid}/resume"))

    def cancel(self, uuid: UUID) -> RunAnswer:
        return cast(RunAnswer, self._request("POST", f"/runs/{uuid}/cancel"))

    def delete(self, uuid: UUID) -> None:
        self._request("DELETE", f"/runs/{uuid}")

    def runs(self, state: str | None = None) -> list[RunAnswer]:
        """Return every run, newest first."""
        attempts = _LIST_ATTEMPTS
        while True:
            query: dict[str, str | int] = {"limit": 200}
            if state is not None:
                query["state"] = state
            pages: Iterator[RunPageAnswer] = self._pages("/runs", query, "before")
            try:
                return [run for page in pages for run in page["runs"]]
            except _NotFound:  # the last run of a page was deleted before asking for the next one
                attempts -= 1
                if not attempts:
                    raise

    def results(self, uuid: UUID, start: Sequence[str] = ()) -> ResultsAnswer:
        """``start`` are conditions on the market at the start, which choose the cohorts."""
        path = f"/runs/{uuid}/results"
        if start:
            path += f"?{urlencode({'start': start}, doseq=True)}"
        return cast(ResultsAnswer, self._request("GET", path))

    def highest_rates(
        self, uuid: UUID, target: Decimal, start: Sequence[str] = ()
    ) -> HighestRatesAnswer:
        query = urlencode({"target": target, "start": start}, doseq=True)
        path = f"/runs/{uuid}/highest-rates?{query}"
        return cast(HighestRatesAnswer, self._request("GET", path))

    def outcomes(
        self, uuid: UUID, configuration_index: int | None = None
    ) -> Iterator[OutcomePageAnswer]:
        """Yield every page of the simulations, by configuration and cohort."""
        query: dict[str, str | int] = {"limit": 10_000}
        if configuration_index is not None:
            query["configuration_index"] = configuration_index
        return self._pages(f"/runs/{uuid}/outcomes", query, "after")

    def csv(
        self, uuid: UUID, data: str, configuration_index: int | None = None
    ) -> Iterator[bytes]:
        """Yield in chunks the CSV of the ``summary`` or the ``outcomes`` of a completed run.

        Raises ``ServiceError``, also after some chunks, if the file does not arrive whole.
        """
        path = f"/runs/{uuid}/{data}.csv"
        if configuration_index is not None:
            path += f"?{urlencode({'configuration_index': configuration_index})}"
        with _when_free(lambda: self._open("GET", path)) as response:
            if response.headers.get_content_type() != "text/csv":
                raise _does_not_look_like_the_service(self._base_url, response.status)
            try:
                while chunk := response.read(_CHUNK_BYTES):
                    yield chunk
                # A body with a length ends without an error when it is cut.
                if response.length:
                    raise IncompleteRead(b"", response.length)
            except (HTTPException, OSError) as error:
                raise ServiceError(
                    f"fbf-api did not send the whole file. {error}", ExitCode.SERVICE_ERROR
                ) from error

    def trajectories(
        self, uuid: UUID, configuration_index: int, first_cohort: int, cohorts: int
    ) -> TrajectoriesAnswer:
        """Return the months of at most 100 cohorts of one configuration."""
        query = urlencode(
            {
                "configuration_index": configuration_index,
                "first_cohort": first_cohort,
                "cohorts": cohorts,
            }
        )
        return cast(TrajectoriesAnswer, self._request("GET", f"/runs/{uuid}/trajectories?{query}"))


def _when_free[Answer](ask: Callable[[], Answer]) -> Answer:
    """Ask again while the service says that it is busy, and how long to wait."""
    for _ in range(_BUSY_ATTEMPTS):
        try:
            return ask()
        except _Busy as busy:
            time.sleep(busy.seconds)
    return ask()


def api_client(context: ExecutionContext) -> ApiClient:
    """Return a client for the service of the settings."""
    return ApiClient(context.settings.api_url)
