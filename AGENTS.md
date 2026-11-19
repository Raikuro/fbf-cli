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
   - `fbf.core.study`, `fbf.core.execution`, `fbf.core.optimization`, `fbf.core.persistence` (Tier 2)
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

Run every command below from a clean checkout **before** committing to `fbf-cli`.
A change that does not pass every step is not committed.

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

## Commit Governance

### Phase completion vs. commit authorization

A phase is **not complete until its final commit has been created successfully**.

However, completing the implementation work does **not** give the agent implicit
permission to create that commit.

The required workflow is:

1. Implement the approved scope.
2. Run all required validation and quality gates.
3. Review the final diff and confirm that only the approved phase scope is included.
4. Prepare the repository for the final phase commit.
5. **Stop and request explicit user authorization to create the commit.**
6. Do not run `git commit` before that authorization is given.
7. After explicit authorization, create **exactly one commit for the phase**.
8. Verify the commit hash and that the working tree is clean.
9. Only then report the phase as `COMPLETE`.

The states must remain distinct:

* **Implementation complete** — all planned changes are implemented.
* **Validation complete** — all required quality gates pass.
* **Ready for commit** — final diff reviewed and approved in scope.
* **Phase complete** — final commit successfully created.

Before authorization, report:

> `PHASE X READY FOR COMMIT — AWAITING AUTHORIZATION`

Do **not** report:

> `PHASE X COMPLETE`

until the commit actually exists.

### One-commit-per-phase rule

Each phase is an atomic delivery unit and must produce **exactly one final commit**.

Do not create intermediate commits for individual tasks, fixes, tests,
documentation changes, or sub-phases unless explicitly authorized otherwise.

If corrections are required before the final commit:

* modify the working tree;
* rerun the relevant validation;
* do not create an intermediate/corrective commit.

### Explicit commit authorization

Immediately before creating the final phase commit, explicitly ask the user
for authorization.

The request must state:

* which phase is being committed;
* the exact scope/files included;
* validation results;
* that the working tree is ready;
* that exactly one commit will be created.

For example:

> Phase X implementation and validation are complete. The final diff contains
> only the approved Phase X scope, all quality gates pass, and the working
> tree is ready. May I create the single final Phase X commit?

Do not interpret generic instructions such as "finish Phase X", "close Phase X",
or "continue" as implicit permission to commit.

Only an explicit authorization to create the commit permits `git commit`.

After authorization, create the single commit, verify its hash and clean
working tree, and only then declare the phase complete.

This policy applies to all future phases unless explicitly overridden by the user.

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
| What technical work remains?          | TODO.md                      |
| How is the repository used?           | README.md                    |
| How should contributors modify it?    | AGENTS.md                    |
| Core architectural rationale          | fbf-core docs/DESIGN.md      |

### Lifecycle

* **Durable** — changes only when architecture or enduring guidance changes:
  ARCHITECTURE.md.
* **Operational** — changes as the active project changes: TODO.md, README.md.
* **Behavioral** — changes when engineering rules change: AGENTS.md.
* **Temporary** — should generally not exist in the repository: implementation
  reports, task handoffs, session notes, progress snapshots, benchmark dumps,
  investigation logs.

### Principles

* Documentation describes durable knowledge: architectural intent, boundaries,
  invariants, rationale, constraints, rejected alternatives.
* Code and tests are authoritative for implemented behaviour.
* Do not maintain volatile facts (test counts, commit counts, current branch,
  benchmark numbers). Prefer durable statements.
* Do not copy knowledge across files. Link to the canonical source.
* The project is tool-agnostic. Do not reference specific AI products, agents,
  models, or historical AI workflows.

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

### Technical TODOs

`TODO.md` is the canonical register of unresolved technical work in this
repository. Only add an item when **all** of the following are true:

- the issue is reproducible or otherwise verified;
- it represents genuinely unfinished technical work;
- it has continuing value beyond the current task or session;
- it cannot be considered merely an implementation detail or temporary
  workaround;
- the item is specific enough that another contributor can understand what
  needs to be resolved.

Do **not** add:

- session notes, troubleshooting history, or agent reasoning;
- failed commands, temporary environment problems, or installation retries;
- already-resolved problems;
- speculative future improvements or generic "nice to have" ideas;
- observations that have no actionable consequence.

**Distinguish "discovered issue" from "implementation incident."** A failed
command or workaround during a task is not, by itself, evidence of a
repository defect. Investigate the apparent problem before recording it.
If the issue is a genuine unresolved defect, record it in `TODO.md` in
concise, tool-agnostic terms. Do not copy the investigation narrative.

Remove items once resolved. Remove obsolete or superseded items. Do not
create additional TODO lists, task journals, session notes, or competing
roadmaps.
