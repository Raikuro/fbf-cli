# 003 - Restore Compatibility with Current Core

- **Status:** done
- **Version:** 0.1
- **Priority:** high (suggested)
- **Created:** 2026-12-27 (found while adopting the workflow)
- **Related:** none

## Motivation

`main` does not pass its gate against current `fbf-core` `main`:

- **On committed `main` (91cb99a):** `mypy --strict src` reports 17 errors in 4
  files, and 8 of 18 test files fail. Most failures are
  `fbf.core.study.builder has no attribute 'load_canonical_dataset'`.
- **With the uncommitted changes in the primary checkout:** 1 mypy error and 17
  failed tests, with 303 passing. The mypy error is that `compare_command.py`
  passes `list[str]` where `StrategyComparator` expects
  `Sequence[MetricDefinition]`. The failures are in the `compare` and
  `optimize` command tests.

## Resolution

- The uncommitted changes, which require a data directory and use Core's current
  dataset preparation, were committed.
- `compare` declares a direction for each metric (Core D003): success rate and
  final wealth are maximized, and drawdown is minimized.
- The synthetic test dataset has a CPI observation for every month, which Core
  now requires.

## Acceptance criteria

- [x] `tools/check.sh` passes on `main` against Core `main`.
