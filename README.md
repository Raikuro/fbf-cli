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

The packages are not published yet. Install both from sibling checkouts:

```bash
pip install -e ../fbf-core
pip install -e .
```

### Requirements

* Python ≥ 3.13
* `fbf-core[numba]`
* `pyyaml >= 6.0`

---

## Quick Start

The CLI has no built-in dataset: point `--data-dir` at one, such as the ERN data in a
sibling `fbf-core` checkout.

```bash
DATA=../fbf-core/data/inputs/ern

fbf --data-dir "$DATA" validate examples/studies/basic_minimal.yaml
fbf --data-dir "$DATA" run examples/studies/basic_minimal.yaml
fbf --data-dir "$DATA" optimize examples/studies/optimize_swr.yaml
fbf list
```

More examples are in [examples/EXAMPLES.md](./examples/EXAMPLES.md).

---

## Development

```bash
# One-time setup
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e ../fbf-core
pip install -e ".[dev]"

tools/check.sh             # lint, type check, and full test suite
```

Rules for contributors and agents are in [AGENTS.md](./AGENTS.md). The current state is in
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
│   ├── benchmarks/                  # performance tests
│   └── contract/                    # architectural boundary assertions
├── examples/
│   ├── configs/                     # sample CLI configuration
│   └── studies/                     # sample YAML study configurations
├── docs/                            # decisions and roadmap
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

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the architecture,
including the Core boundary, exit codes, and configuration precedence.

---

## License

MIT — see `pyproject.toml`.
