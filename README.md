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
* `fbf-core[numba]`
* `pyyaml >= 6.0`

---

## Quick Start

```bash
# Validate a study file
fbf validate examples/studies/basic_minimal.yaml

# Run a study
fbf run examples/studies/basic_minimal.yaml

# Optimise SWR
fbf optimize examples/studies/ern_grid.yaml

# Show saved studies
fbf list
```

---

## Development

```bash
# One-time setup (assumes fbf-core already installed or editable)
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e "../fbf-core"          # or: pip install fbf-core
pip install -e ".[dev]"

tools/check.sh             # lint, type check, and full test suite
```

How work is organized is described in [docs/WORKFLOW.md](./docs/WORKFLOW.md).
External agent CLI routing and commands are in
[docs/AGENT_CLIS.md](./docs/AGENT_CLIS.md). The current state is in
[HANDOFF.md](./HANDOFF.md), and open work is in
[improvements/](./improvements/README.md).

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
├── tests/
│   ├── unit/                        # per-command unit tests
│   ├── integration/                 # end-to-end workflow tests
│   ├── e2e/                         # CLI harness black-box tests
│   ├── benchmarks/                  # performance tests
│   └── contract/                    # architectural boundary assertions
├── examples/
│   └── studies/                     # sample YAML study configurations
├── docs/                            # workflow, templates, decisions, roadmap
├── improvements/                    # open work, one card per item
├── tools/                           # worktree, test, and quality-gate scripts
├── .claude/agents/                  # agent definitions
├── ARCHITECTURE.md
├── AGENTS.md
├── HANDOFF.md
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
