# FBF CLI Architecture

`fbf-cli` is the command-line frontend of the FIRE Backtesting Framework. It sends studies
to `fbf-api` and prints what the service answers. This document describes what the CLI owns,
where its boundaries with the service and with Core are, and how its settings are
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

* `fbf-api` runs and stores the studies. The CLI has no other way to run one (D009).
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
* **The CLI settings file**, `fbf-cli.toml` (section 5).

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
| 3 | the settings file cannot be used |
| 4 | `fbf-api` does not answer, or fails |
| 130 | interrupted |

---

## 5. Settings

The settings are in `fbf-cli.toml` at the root of the repository, kept in Git. Its only
setting is `api.url`, the address of `fbf-api`, by default `http://127.0.0.1:8765`.

* The CLI finds the file from the location of its package, not from the current directory.
  An installation without a checkout has no file and uses the defaults.
* `--config FILE` selects another file. The CLI expands `~`, and the file must exist.
* Nothing under the home directory is read or written.
* An unknown name, a value that is not an http or https URL, or a file that cannot be read
  or parsed ends every command with code 3 before it does anything else. `--version` and no
  command do not read the file.
* `fbf config list` and `fbf config get api.url` print the effective settings.
  `fbf config validate` checks the file. Edit the file to change a setting.
