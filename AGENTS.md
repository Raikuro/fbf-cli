# AGENTS.md — fbf-cli Agent Guide

This is the standalone `fbf-cli` repository.
It contains the command-line interface, command implementations, YAML loaders,
and presentation layer for the FIRE Backtesting Framework.

---

## Repository Identity

| Property | Value |
|----------|-------|
| Package name | `fbf-cli` |
| Root namespace | `fbf.cli` |
| Runtime dependencies | `fbf-core>=0.1.0,<0.2.0`, `pyyaml>=6.0` |
| Python requirement | ≥ 3.13 |
| Test suite | 318 tests (unit / integration / e2e / benchmarks / contract) |
| Console entry points | `fbf`, `sim-retire` |

---

## Absolute Rules

1. **Never import Core internals (Tier 3).** CLI production code may only import:
   - `fbf.core` (Tier 1 root facade)
   - `fbf.core.domain`, `fbf.core.domain.model`, `fbf.core.domain.policies` (Tier 2)
   - `fbf.core.study`, `fbf.core.execution`, `fbf.core.optimization`, `fbf.core.persistence` (Tier 2)
   - **Forbidden:** `fbf.core.study.internal`, `fbf.core.execution.pipeline.steps`, and all other Tier 3 paths.
2. **Never copy or re-implement Core business logic** in CLI.
   If the CLI needs a calculation, it belongs in `fbf-core`.
3. **All YAML loading is owned by `fbf.cli.loaders` or commands.**
   Core may not own a `pyyaml` runtime dependency.
4. **No legacy imports** (`engine.*`, `research.*`, `infrastructure.*`, old `cli.*`) may appear
   in any production source file.
5. **Core must not import CLI.** Never reference `fbf.cli` from within `fbf-core`.
6. **`monkeypatch.setattr` in tests must use fully qualified `fbf.cli.*` paths**, never bare `cli.*`.
7. **Validate against the installed `fbf-core` wheel**, not a local source checkout, when running
   clean-environment CI gates.

---

## Core API Access Reference

| What you need | How to import |
|---------------|--------------|
| Study config & build | `from fbf.core.study.builder import StudyConfiguration, build_study_plan, load_yaml` |
| Execute a plan | `from fbf.core import execute_study_plan` |
| Optimise SWR | `from fbf.core import optimize_study_swr` |
| Domain types | `from fbf.core.domain.model.money import Money, Currency` |
| Policy types | `from fbf.core.domain.policies import ...` |
| Persistence | `from fbf.core.persistence.studies.sqlite.sqlite_repository import SQLiteRepository` |
| Execution strategies | `from fbf.core.execution.strategies.parallel_executor import parallel_execute` |
| Study internals | **Forbidden** — use `fbf.core.study` facade exports instead |

### Test-level Tier-3 access

CLI **tests** may import a small set of Core Tier-3 modules (fixtures,
persistence round-trips, strategy-equivalence contracts). That set is explicit
and documented in `tests/contract/test_cli_boundaries.py`
(`_ALLOWED_TEST_TIER3_MODULES`). **Never** extend that list without a
justification, and **never** use any Tier-3 module in CLI production code.

---

## Quality Gate

Run every command below from a clean checkout **before** committing to `fbf-cli`.
This is the reproducible Phase 2 closure gate (2.10). A change that does not
pass every step is not committed.

```bash
# 1. Lint — must report "All checks passed!"
ruff check src tests

# 2. Type check — must report "Success: no issues found in N source files"
mypy --strict src

# 3. Full test suite — must be 0 failed
pytest -p no:cacheprovider

# 4. Boundary contract — tier discipline + no machine/sibling paths
pytest tests/contract/

# 5. Clean-environment gate (CI / release only):
#    validate against the *installed* fbf-core wheel (see Absolute Rule 7),
#    not a local source checkout.
```

`ruff` runs with `--fix` for auto-applicable findings, but the final state must
be clean under the plain `ruff check src tests` form above.

---

## Common Tasks

### Run the full test suite
```bash
pytest
```

### Run type checking
```bash
mypy --strict src
```

### Run linting (auto-fix)
```bash
ruff check src tests --fix
```

### Run only boundary contract tests
```bash
pytest tests/contract/
```

### Run end-to-end CLI harness tests
```bash
pytest tests/e2e/
```

### Build the distribution wheel
```bash
python -m build --wheel
```

---

## Adding a New Sub-Command

1. Create `src/fbf/cli/commands/<name>_command.py` implementing `BaseCommand`.
2. Register the command class in `src/fbf/cli/commands/__init__.py` (`COMMANDS` dict).
3. Write black-box unit tests in `tests/unit/test_<name>_command.py`.
4. Update `fbf --help` output (auto-generated from `argparse` if properly registered).
5. Run `mypy --strict src` and `ruff check src tests` before committing.

---

## Adding a New CLI Test

* Unit tests (per-command): `tests/unit/test_<command>_command.py`
* Integration tests (multi-command workflows): `tests/integration/`
* E2E tests (full subprocess harness): `tests/e2e/`
* Boundary contract tests: `tests/contract/`

---

## Breaking API Changes in fbf-core

When `fbf-core` releases a new minor version (e.g. `0.1.x` → `0.2.0`), update
the version pin in `pyproject.toml`:

```toml
dependencies = [
    "fbf-core>=0.2.0,<0.3.0",
    ...
]
```

Then run the full CLI test suite to verify compatibility before updating the pin.
