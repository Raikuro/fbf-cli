# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** `validate` prints "Validation: FAILED" on every error exit (card 006).
  Before it, `compare` was fixed (card 004); comparisons printed earlier are wrong, but
  stored results are not affected.
- **In progress:** nothing.
- **Waiting for the owner:** nothing. Every open card is approved.
- **Next step:** follow the order of work of the three repositories in
  `../fbf-core/docs/ROADMAP.md`. Here it starts with
  [009](improvements/009-worst-and-mean-drawdown.md), which changes `fbf-core` first.

## Known test failures

None.

## Environment notes

- `superagente-web` must be cloned next to this repository.
- Quotas are in `../AGENT_AVAILABILITY.md`, outside Git. Read it before calling any
  implementer.
- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
