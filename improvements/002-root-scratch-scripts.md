# 002 - Scratch Scripts at the Repository Root

- **Status:** proposed
- **Version:** unassigned
- **Priority:** not set
- **Created:** 2026-12-27 (migrated from `TODO.md`)
- **Related:** none

## Motivation

`ruff check src tests` passes, but `ruff check .` is blocked by untracked
scratch scripts at the root of the primary checkout: `fix_*.py` and
`remove_duplicate.py`. Their ownership and purpose have not been established.

## Proposal

Ask the owner whether to delete them or move them outside the repository.

## Risks

They are untracked, so deletion cannot be undone. Do not touch them until the
owner confirms.

## Tests

`ruff check .` runs cleanly in the primary checkout.

## Acceptance criteria

- [ ] The owner has decided what happens to each script.
- [ ] `ruff check .` passes in the primary checkout.
