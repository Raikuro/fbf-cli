# 002 - Scratch Scripts at the Repository Root

- **Status:** done
- **Version:** 0.1
- **Priority:** not set
- **Created:** 2026-12-27 (migrated from `TODO.md`)
- **Related:** none

## Motivation

`ruff check src tests` passes, but `ruff check .` is blocked by untracked
scratch scripts at the root of the primary checkout: `fix_*.py` and
`remove_duplicate.py`. Their ownership and purpose have not been established.

**Outcome (2026-12-27):** deleted with the owner's approval. All seven were one-off
edits to `run_command.py`; the code they searched for no longer exists there.

## Proposal

Ask the owner whether to delete them or move them outside the repository.

## Risks

They are untracked, so deletion cannot be undone. Do not touch them until the
owner confirms.

## Tests

`ruff check .` runs cleanly in the primary checkout.

## Acceptance criteria

- [x] The owner has decided what happens to each script.
- [x] `ruff check .` passes in the primary checkout.
