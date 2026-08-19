# fbf-cli

Command-line interface and presentation frontend for the FIRE Backtesting
Framework (`fbf`).

---

## Overview

`fbf-cli` provides the user-facing entry points, command dispatch, YAML study
loading, and human-readable output formatting. It consumes `fbf-core` as a
normal Python package dependency and adds `pyyaml` for study-file parsing.

---

## Features

| Command | Description |
|---------|-------------|
| `fbf run <study.yaml>` | Execute a study: run all cohorts, show summary, optionally persist results |
| `fbf validate <study.yaml>` | Validate YAML configuration without executing |
| `fbf compare <study.yaml>` | Compare multiple withdrawal strategies |
| `fbf optimize <study.yaml>` | Optimise for maximum safe withdrawal rate |
| `fbf list` | List saved studies from the study repository |
| `fbf export <study-id>` | Export study results to CSV or JSON |
| `fbf config` | Inspect or update CLI configuration |

Both `fbf` and `sim-retire` are registered as console entry points.

---

## Installation

```bash
pip install fbf-cli          # installs fbf-core and pyyaml automatically
```

### Requirements

* Python ≥ 3.13
* `fbf-core >= 0.1.0, < 0.2.0`
* `pyyaml >= 6.0`

---

## Quick Start

```bash
# Validate a study file
fbf validate examples/studies/sample_study.yaml

# Run a study
fbf run examples/studies/sample_study.yaml

# Optimise SWR
fbf optimize examples/studies/optimise_swr.yaml

# Show saved studies
fbf list
```

---

## Development

```bash
# One-time setup (assumes fbf-core already installed or editable)
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e /path/to/fbf-core          # or: pip install fbf-core
pip install -e ".[dev]"

pytest                     # run all 312 tests
mypy --strict src          # type check
ruff check src tests       # lint
```

---

## Repository Layout

```
fbf-cli/
├── src/
│   └── fbf/
│       └── cli/
│           ├── __init__.py          # public CLI facade
│           ├── main.py              # entry point and argument dispatch
│           ├── error_handling.py    # ExitCode enum and error formatting
│           ├── progress.py          # progress display utilities
│           ├── py.typed             # PEP 561 marker
│           ├── commands/            # sub-command implementations
│           │   ├── base.py
│           │   ├── run_command.py
│           │   ├── validate_command.py
│           │   ├── compare_command.py
│           │   ├── optimize_command.py
│           │   ├── list_command.py
│           │   ├── export_command.py
│           │   └── config_command.py
│           ├── presentation/        # output formatters, table renderers
│           └── loaders/             # YAML loaders and study-file parsers
├── tests/
│   ├── unit/                        # per-command unit tests
│   ├── integration/                 # end-to-end workflow tests
│   ├── e2e/                         # CLI harness black-box tests
│   ├── benchmarks/                  # performance tests
│   └── contract/                    # architectural boundary assertions
├── examples/
│   └── studies/                     # sample YAML study configurations
├── ARCHITECTURE.md
├── AGENTS.md
└── pyproject.toml
```

---

## Architecture

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the full system architecture
including API tiers, import rules, dependency direction, and layer isolation
invariants.

---

## License

MIT — see `pyproject.toml`.
