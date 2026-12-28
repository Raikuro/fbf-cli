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
| Runtime dependencies | `fbf-core[numba]`, `pyyaml>=6.0` |
| Python requirement | ≥ 3.13 |
| Console entry points | `fbf`, `sim-retire` |

---

## Absolute Rules

1. **Never import Core internals (Tier 3).** CLI production code may only import:
   - `fbf.core` (Tier 1 root facade)
   - `fbf.core.domain`, `fbf.core.domain.model`, `fbf.core.domain.policies` (Tier 2)
   - `fbf.core.study`, `fbf.core.execution`, `fbf.core.optimization`, `fbf.core.persistence`, `fbf.core.research` (Tier 2)
   - **Forbidden:** `fbf.core.study.internal`, `fbf.core.execution.pipeline.steps`, and all other Tier 3 paths.
2. **Never copy or re-implement Core business logic** in CLI.
   If the CLI needs a calculation, it belongs in `fbf-core`.
3. **Core owns YAML parsing.** `fbf.core.study.builder.load_yaml` performs the
   actual parsing. CLI declares the required `pyyaml` runtime dependency so
   that Core's lazy import can succeed.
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
| Plan orchestration | `from fbf.core.execution import execute_plan` |
| Study internals | **Forbidden** — use `fbf.core.study` facade exports instead |

### Test-level Tier-3 access

CLI **tests** may import a small set of Core Tier-3 modules (fixtures,
persistence round-trips, strategy-equivalence contracts). That set is explicit
and documented in `tests/contract/test_cli_boundaries.py`
(`_ALLOWED_TEST_TIER3_MODULES`). **Never** extend that list without a
justification, and **never** use any Tier-3 module in CLI production code.

---

## Quality Gate

Run from the task's worktree before handing over a branch:

```bash
tools/check.sh                      # lint, types, then every test file (-j 2)
tools/check.sh tests/contract       # lint and types with selected tests
tools/run-tests.sh -j 4 tests/unit  # tests only
```

`tools/check.sh` runs `ruff check src tests`, `mypy --strict src`, and
`tools/run-tests.sh`, and stops at the first failure. The test runner writes one
log per file to `build/test-logs/` and retries failures once. Both scripts test
this checkout's `src/`, even though the shared `.venv` has an editable install
of the primary checkout. A bare `pytest` in a worktree would test the primary
checkout instead.

For CI and releases, also validate against the *installed* `fbf-core` wheel
(Absolute Rule 7), not a local source checkout.

For changes to commands, also run the affected command and check its output, exit
code, and error handling.

---

## How Work Is Done

The general way of working is in the private repository
[`Raikuro/superagente-web`](https://github.com/Raikuro/superagente-web), cloned
next to this one:

* `../superagente-web/docs/WORKFLOW.md`: roles, work cycle, integration, releases
* `../superagente-web/docs/AGENT_CLIS.md`: external agent CLIs
* `../superagente-web/docs/TEMPLATES.md`: formats

If it is missing, run `gh repo clone Raikuro/superagente-web ../superagente-web`.
Without access, the rules in this file are enough to contribute. Read only the
document the task needs. This file wins where they differ. Read
[`HANDOFF.md`](HANDOFF.md) before starting.

### Worktrees and commits

* One worktree and branch per task: `tools/create-worktree.sh <task>`. `main` is
  only for integration and stays clean.
* Workers make small steps on their own branch. External CLI workers do not
  commit; the coordinator reviews and commits. Only the coordinator merges to
  `main` and pushes, once the owner has approved the task and the gate shows no
  new failures.
* Never amend, rebase, force-push, or otherwise rewrite shared history without
  the owner's explicit authorization. The same applies to tags and releases.
* Never use `git stash`.
* At most two or three agents build or test at once across all FBF
  repositories. Run the full suite alone.
* When a change spans repositories, integrate `fbf-core` first, then test each
  consumer against it.
* The version is in `pyproject.toml` and in the package's `__version__`; change
  both together.
* Consumers test against the primary Core checkout by default. To test against
  a Core worktree, set `FBF_CORE_SRC=../fbf-core_wt_<task>/src`.

### Language

Repository content is in English, including file and folder names, comments, and
commits. Talk to the owner in Spanish. Files are UTF-8.

### Prohibited

* Showing or copying secrets, or committing private data (`private_data/`,
  `.env_agents`).
* Killing processes or deleting files that are not yours.
* Weakening or deleting tests to make them pass.

### If the owner says STOP (or PARA)

Stop. Record the state in `HANDOFF.md` and do nothing else first.

---

## Adding a New Sub-Command

1. Create `src/fbf/cli/commands/<name>_command.py` implementing `BaseCommand`.
2. Register the command class in `src/fbf/cli/commands/__init__.py` (`COMMANDS` dict).
3. Write black-box unit tests in `tests/unit/test_<name>_command.py`.
4. Update `fbf --help` output (auto-generated from `argparse` if properly registered).
5. Run `tools/check.sh` with the affected tests before committing.

---

## Adding a New CLI Test

* Unit tests (per-command): `tests/unit/test_<command>_command.py`
* Integration tests (multi-command workflows): `tests/integration/`
* Boundary contract tests: `tests/contract/`

### E2E / Oracle Tests

The heavyweight E2E/oracle tests (ERN SWR replication, full-grid validation) live
in `fbf-core/tests/oracle/`, not in this repository. The `tests/e2e/` directory
here contains only the `CliHarness` subprocess wrapper used by fbf-core's oracle
tests. Do not add heavyweight E2E workloads to fbf-cli — they belong in fbf-core.

See `fbf-core/AGENTS.md` → "Heavyweight E2E / Oracle Tests" for the invocation
hierarchy and environment variable gating.

---

## Internal Core Dependency

Core, CLI, and UI are developed together and have not been published. The CLI
declares an unpinned `fbf-core[numba]` dependency and local development uses an
editable Core checkout:

```toml
dependencies = [
    "fbf-core[numba]",
    ...
]
```

Install Core from the sibling checkout before installing CLI development
dependencies:

```bash
pip install -e ../fbf-core
pip install -e ".[dev]"
```

Run the full CLI test suite against the local Core before coordinating a
release.

---

## Documentation

### Authority

| Question                              | Authority                    |
|---------------------------------------|------------------------------|
| What does the code currently do?      | Code + tests                 |
| What is the intended architecture?    | ARCHITECTURE.md              |
| Why was a significant alternative rejected? | docs/DECISIONS.md    |
| What work remains?                    | improvements/                |
| What is planned for each version?     | docs/ROADMAP.md              |
| Where do things stand?                | HANDOFF.md                   |
| How do we work?                       | `superagente-web` repository (private) |
| How is the repository used?           | README.md                    |
| How should contributors modify it?    | AGENTS.md                    |
| Core architectural rationale          | fbf-core docs/DESIGN.md      |

### Lifecycle

* **Durable** — changes only when architecture or enduring guidance changes:
  ARCHITECTURE.md.
* **Operational** — changes as the active project changes: HANDOFF.md,
  docs/ROADMAP.md, improvements/, README.md.
* **Behavioral** — changes when engineering rules change: AGENTS.md.
* **Temporary** — should generally not exist in the repository: implementation
  reports, session notes, progress snapshots, benchmark dumps, investigation
  logs. Current state goes in HANDOFF.md.

### Principles

* Documentation describes durable knowledge: architectural intent, boundaries,
  invariants, rationale, constraints, rejected alternatives.
* Code and tests are authoritative for implemented behaviour.
* Do not maintain volatile facts (test counts, commit counts, current branch,
  benchmark numbers). Prefer durable statements.
* Do not copy knowledge across files. Link to the canonical source.
* Product documentation is tool-agnostic. Only the workflow files (AGENTS.md,
  CLAUDE.md, docs/DECISIONS.md, HANDOFF.md, .claude/) may refer to AI products,
  agents, or models.

---

## Engineering Rules

### Repository state

* Inspect the actual repository state before making changes.
* Do not rely on conversational context as a substitute for inspecting files,
  tests, Git state, or configuration.
* Respect repository boundaries.

### Specification divergence

If implementation reveals behaviour or an API that conflicts with the stated
specification or architectural documentation, **stop and identify the
discrepancy**. Do not silently redefine the intended behaviour.

### YAGNI

Do not introduce abstractions, extension points, hooks, strategies, callbacks,
or generic interfaces solely for hypothetical future consumers. A current
requirement or explicitly approved architectural need must justify them.

### Validation

Changes must be validated against the resulting repository state. Run the
appropriate tests and quality gates for the affected area before committing.

### Documentation discipline

Documentation should describe durable knowledge. Do not create task reports,
session notes, progress snapshots, or duplicate documentation merely to record
that work was performed. If temporary implementation knowledge has continuing
value, extract it into the appropriate canonical document; otherwise delete it
when the task is complete.

### Reference over duplicate

Do not copy knowledge across files. Link to the canonical source instead. If
code and documentation disagree, correct the code or propose a documentation
update.

### No residual knowledge

Temporary insights gained during implementation must be migrated to permanent
documentation before completion. No knowledge should exist only in a
transient context.

### Open work

`improvements/` is the only register of open work. Record the owner's ideas
immediately. Record a defect only when it is reproducible, genuinely
unresolved, and specific enough for another contributor to act on.

A failed command or workaround during a task is not, by itself, evidence of a
defect; investigate before recording it. Do not record session notes,
environment problems, or agent reasoning as cards. Mark cards `done` or
`discarded` rather than deleting them.

---

## Past Failures

| What happened | Rule |
|---|---|
| A shared editable install makes a bare `pytest` in a worktree import the primary checkout | Run tests through `tools/run-tests.sh` |
