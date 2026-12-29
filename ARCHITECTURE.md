# FBF CLI Architecture

`fbf-cli` is the command-line frontend of the FIRE Backtesting Framework. It sends studies
to `fbf-api` and prints what the service answers. This document describes what the CLI owns,
where its boundaries with the service and with Core are, and how its configuration is
resolved. The simulation engine is described in `fbf-core/ARCHITECTURE.md`, and the service
in `fbf-api/ARCHITECTURE.md`.

---

## 1. Place in the System

FBF has four standalone Git repositories, cloned side by side. There is no parent
repository.

```
            HTTP
fbf-cli ───────────► fbf-api ──► PostgreSQL
   │                    │
   └──► fbf-core ◄──────┘
```

* `fbf-api` runs and stores the studies. The CLI has no other way to run one (D002).
* The CLI uses Core only to read YAML studies, to write their definition, and to rank
  configurations. Core never imports the CLI and works without it.
* The CLI does not import `fbf-api`: they share only the HTTP routes. It neither imports nor
  calls `fbf-ui`.
* The packages are versioned and released together, so the CLI declares
  `fbf-core[numba]` without a version pin. Breaking changes are coordinated across the
  repositories.

---

## 2. Responsibilities

`fbf-cli` owns:

* **Entry points:** the `fbf` and `sim-retire` console scripts.
* **Command dispatch:** each command is a `BaseCommand` registered in `COMMANDS`.
* **The HTTP client** of `fbf-api`, in `api_client.py`, with the types of its answers.
* **The YAML dependency:** the CLI declares `pyyaml` so that Core's optional
  `load_yaml` can run. Core owns the parsing.
* **Presentation:** tables, error messages, exported files, and exit codes.
* **The CLI configuration file** (section 5).

It must not contain:

* code that runs or stores studies, or waits for a run;
* simulation arithmetic or domain logic, including copies of Core logic;
* imports of Core internal modules (Tier 3).

---

## 3. Core API Boundary

Core defines three access tiers in `fbf-core/ARCHITECTURE.md`. The CLI uses them as
follows:

| Tier | Modules | CLI production code | CLI tests |
|------|---------|---|---|
| 1 | `fbf.core` | allowed | allowed |
| 2 | `fbf.core.domain`, `.domain.model`, `.domain.policies`, `.study`, `.optimization`, `.research` | allowed | allowed |
| 3 | every other Core module | forbidden | only the documented allow-list |

`tests/contract/test_cli_boundaries.py` enforces these rules and holds the allow-list.

---

## 4. Exit Codes

`fbf.cli.error_handling.ExitCode` is the public contract for scripts:

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | the request cannot be done, such as an unknown run or one in another state |
| 2 | invalid arguments or study definition |
| 3 | invalid configuration file |
| 4 | `fbf-api` does not answer, or fails |
| 130 | interrupted |

---

## 5. Configuration Resolution

```
CLI flags  >  configuration file  >  built-in defaults
```

* Precedence applies per value, so a file may set only some values.
* CLI flags affect only the current invocation and never change the file.
* The file is `~/.sim-retire/config.yaml`, or the path given with `--config`.
* If the file is missing or malformed, commands use the built-in defaults. Only
  `config` reports the problem.
* `api.url` is the address of `fbf-api`, by default `http://127.0.0.1:8765`. If it is not an
  http or https URL, the commands that need it end with code 3.

This is the intended contract. Only `api.url` is applied; for the others see
[improvement 007](improvements/007-ignored-settings.md).
