# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** redundant tests removed, and documentation reduced to the current state
  with rules against unbounded growth (`AGENTS.md`, Documentation). The examples now use
  the ERN dataset directory.
- **In progress:** nothing.
- **Waiting for the owner:** approval of the defects found while running the examples,
  first of all [004](improvements/004-compare-identical-metrics.md): `compare` shows the
  same metrics for every strategy.
- **Next step:** follow the order of work of the three repositories in
  `../fbf-core/docs/ROADMAP.md`. Here it starts with
  [004](improvements/004-compare-identical-metrics.md).

## Known test failures

None.

## Environment notes

- `superagente-web` must be cloned next to this repository.
- Quotas are in `../AGENT_AVAILABILITY.md`, outside Git. Read it before calling any
  implementer.
- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
