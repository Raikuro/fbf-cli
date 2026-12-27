# 001 - Part 3 Imports Break the Core Boundary

- **Status:** done
- **Version:** 0.1
- **Priority:** not set
- **Created:** 2026-12-27 (migrated from `TODO.md`)
- **Related:** none

## Motivation

`TODO.md` recorded that `run_command.py` imported the Tier 3 modules
`fbf.core.research.part3_pipeline` and `fbf.core.research.part3_planner`, which
made `test_cli_only_imports_public_core_api` fail.

## Resolution

The item was already resolved when it was migrated. Core lists
`fbf.core.research` as Tier 2, the CLI imports Part 3 only from there, and
`tests/contract/test_cli_boundaries.py` passes on `main` (91cb99a).

## Acceptance criteria

- [x] The CLI uses an approved Core entry point.
- [x] The contract suite passes.
