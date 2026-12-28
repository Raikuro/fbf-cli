# FBF CLI Architecture

`fbf-cli` is the command-line frontend of the FIRE Backtesting Framework. It turns
arguments and YAML study files into calls to `fbf-core` and prints the results. This
document describes what the CLI owns, where its boundary with Core is, and how its
configuration is resolved. The simulation engine is described in
`fbf-core/ARCHITECTURE.md`.

---

## 1. Place in the System

FBF has three standalone Git repositories, cloned side by side. There is no parent
repository.

```
fbf-cli ──┐
          ├──► fbf-core ──► Python standard library
fbf-ui  ──┘
```

* Dependencies point only towards Core. Core never imports the CLI and works without
  it.
* The CLI and the UI are peers. Neither imports nor calls the other.
* The three packages are versioned and released together, so the CLI declares
  `fbf-core[numba]` without a version pin. Breaking Core API changes are coordinated
  across the repositories.

---

## 2. Responsibilities

`fbf-cli` owns:

* **Entry points:** the `fbf` and `sim-retire` console scripts.
* **Command dispatch:** `run`, `validate`, `compare`, `optimize`, `list`, `export`, and
  `config`. Each is a `BaseCommand` registered in `COMMANDS`.
* **The YAML dependency:** the CLI declares `pyyaml` so that Core's optional
  `load_yaml` can run. Core owns the parsing.
* **Presentation:** tables, progress, error messages, output files, and exit codes.
* **The CLI configuration file** (section 5).

It must not contain:

* simulation arithmetic or domain logic, including copies of Core logic;
* imports of Core internal modules (Tier 3).

---

## 3. Core API Boundary

Core defines three access tiers in `fbf-core/ARCHITECTURE.md`. The CLI uses them as
follows:

| Tier | Modules | CLI production code | CLI tests |
|------|---------|---|---|
| 1 | `fbf.core` | allowed | allowed |
| 2 | `fbf.core.domain`, `.domain.model`, `.domain.policies`, `.study`, `.execution`, `.optimization`, `.persistence`, `.research` | allowed | allowed |
| 3 | every other Core module | forbidden | only the documented allow-list |

`tests/contract/test_cli_boundaries.py` enforces these rules and holds the allow-list.

---

## 4. Exit Codes

`fbf.cli.error_handling.ExitCode` is the public contract for scripts:

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | execution error |
| 2 | invalid arguments or study definition |
| 3 | invalid configuration file |
| 4 | database error |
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

This is the intended contract. Several values are not applied yet; see
[improvement 007](improvements/007-ignored-settings.md).
