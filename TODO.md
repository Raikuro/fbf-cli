# Technical TODOs

## CLI production imports Tier 3 Part 3 research modules

`src/fbf/cli/commands/run_command.py` imports
`fbf.core.research.part3_pipeline` and `fbf.core.research.part3_planner`.
These modules are Tier 3 under `ARCHITECTURE.md` §4 and `AGENTS.md` Absolute
Rule 1. The imports cause
`tests/contract/test_cli_boundaries.py::test_cli_only_imports_public_core_api`
to fail.

These imports predate the current dataset/API reconciliation and are unrelated
to it. Resolving them requires a separate contract decision: either Core
publishes an approved Tier 1/2 Part 3 entry point, or the CLI/Core boundary
explicitly classifies Part 3 as a supported consumer surface. Until that
decision, the violation is accepted as pre-existing technical debt.

## Repository-wide Ruff check blocked by scratch scripts

`ruff check src tests` passes, but `ruff check .` is blocked by pre-existing
untracked `fix_*.py` scratch scripts at the repository root. Their ownership
and intended disposition have not been established, so they remain untouched.

Review the ownership and purpose of these scripts, then remove or relocate
them outside the repository so repository-wide Ruff can run cleanly. Do not
delete or move them until ownership and disposition are confirmed.
