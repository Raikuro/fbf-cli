# fbf-cli

Command-line interface of the FIRE Backtesting Framework (FBF).

`fbf-cli` is a client, over HTTP, of `fbf-api`, the service that runs the studies in the
background and stores their results. It reads YAML studies, sends their content to the service,
and prints or exports what the service answers. It does not interpret or run studies itself, and
does not need `fbf-core`.

---

## Features

| Command | Description |
|---------|-------------|
| `fbf validate <study.yaml>` | Check a study and show its size and memory, without running it |
| `fbf run <study.yaml>` | Send a study, print the UUID of its run, and end |
| `fbf status <uuid>` | Show the state and progress of a run |
| `fbf pause`, `resume`, `cancel <uuid>` | Stop a run for a while, continue it, or end it for good |
| `fbf delete <uuid>` | Delete a run that has ended, with its results. It asks first, unless `--yes` is given |
| `fbf list` | List the runs |
| `fbf results <uuid>` | Show the success rate of each configuration |
| `fbf compare <uuid>` | Rank the configurations of a completed run |
| `fbf export <uuid>` | Write the simulations, the summary, or the months to CSV or JSON |
| `fbf optimize <study.yaml>` | Send a study with withdrawal rates from 0 to 10 % |
| `fbf highest-rates <uuid>` | Show the highest rate that reaches a target |
| `fbf config` | Inspect or validate the CLI settings |

Both `fbf` and `sim-retire` are registered as console entry points.

---

## Installation

| Needs | For |
|---|---|
| Python 3.14 or later | |
| PyYAML | Reading the studies |
| A running [`fbf-api`](https://github.com/Raikuro/fbf-core#readme) | Every command that uses the service |

The package is not published yet, so install it from a checkout:

```bash
python3 -m venv .venv
source .venv/bin/activate      # fish: source .venv/bin/activate.fish
pip install -e .
```

---

## Quick Start

Start `fbf-api` first, as its [README](https://github.com/Raikuro/fbf-core#readme) explains. The service has the data.

```bash
fbf validate examples/studies/multi_policy.yaml
fbf run examples/studies/multi_policy.yaml   # prints the UUID of the run
fbf status <uuid>                            # repeat it until the run is completed
fbf compare <uuid>                           # only of a completed run
```

`compare` and `highest-rates` can take only the cohorts that start in one state of the market, with
`--start`, which can be repeated. Quote the condition, because a shell reads `<` and `>` as redirections:

```bash
fbf compare <uuid> --start "cape>20"
fbf highest-rates <uuid> --start "cape<=20" --start "drawdown>0.1"
```

[`fbf-api`](https://github.com/Raikuro/fbf-core#readme) gives the conditions. `compare --start` does not work with
`--group-by cohort`.

If the service is not at `http://127.0.0.1:8765`, edit `api.url` in
[`fbf-cli.toml`](./fbf-cli.toml).

More examples are in [examples/EXAMPLES.md](./examples/EXAMPLES.md).

A study can replace whole series of the data of the service with its own CSV files, in `dataset.files`:
`equity`, `bonds`, `cpi`, `cape`, and `ffr`. What it does not name comes from the current data. Paths are
relative to the study file:

```yaml
dataset:
  files:
    equity: data_2017/equity.csv
    bonds: data_2017/bonds.csv
    cpi: data_2017/cpi.csv
```

---

## Development

In the environment of the installation:

```bash
pip install -e ".[dev]"
tools/check.sh             # lint, type check, and full test suite
```

Rules for contributors are in [AGENTS.md](./AGENTS.md). The current state is in
[HANDOFF.md](./HANDOFF.md), and open work is in
[improvements/](./improvements/README.md).

---

## Repository Layout

```
fbf-cli/
├── fbf-cli.toml                     # settings of the CLI
├── src/
│   └── fbf/
│       └── cli/
│           ├── __init__.py          # public CLI facade
│           ├── main.py              # entry point and argument dispatch
│           ├── settings.py          # load fbf-cli.toml
│           ├── api_client.py        # HTTP client of fbf-api
│           ├── study_file.py        # YAML studies to the JSON that is sent
│           ├── error_handling.py    # exit codes and the errors that end a command
│           ├── py.typed             # PEP 561 marker
│           └── commands/            # one module for each command, or small group
├── tests/
│   ├── unit/                        # tests of each module, with a fake service over HTTP
│   ├── integration/                 # settings files, and a real fbf-api
│   └── contract/                    # architectural boundary assertions
├── examples/
│   └── studies/                     # sample YAML study configurations
├── docs/                            # decisions and roadmap
├── improvements/                    # open work, one card per item
├── tools/                           # worktree, test, and quality-gate scripts
├── ARCHITECTURE.md
├── AGENTS.md
├── HANDOFF.md
└── pyproject.toml
```

---

## Architecture

See [ARCHITECTURE.md](./ARCHITECTURE.md): the boundary with the service, exit codes, and settings.

---

## License

MIT. See [LICENSE](./LICENSE).
