# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** `compare` shows the worst and the mean maximum drawdown in two columns
  (card 009).
- **In progress:** nothing.
- **Waiting for the owner:** nothing. Every open card is approved.
- **Next step:** follow the order of work of the three repositories in
  `../fbf-core/docs/ROADMAP.md`. Here it continues with
  [005](improvements/005-run-ern-grid-manifest.md), which needs `fbf-core` card 009 first.

## Known test failures

None.

## Environment notes

- `superagente-web` must be cloned next to this repository.
- Quotas are in `../AGENT_AVAILABILITY.md`, outside Git. Read it before calling any
  implementer.
- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
