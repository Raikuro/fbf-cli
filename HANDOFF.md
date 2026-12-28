# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** `run` builds every study through `build_study_plan`, and `compare --strategy`
  accepts studies with mixed configurations (card 005).
- **In progress:** nothing.
- **Waiting for the owner:** nothing. Every open card is approved.
- **Next step:** follow the order of work of the three repositories in
  `../fbf-core/docs/ROADMAP.md`. It continues in `fbf-core`; the next card here is
  [008](improvements/008-api-client.md), which waits for `fbf-core` card 017.

## Known test failures

None.

## Environment notes

- `superagente-web` must be cloned next to this repository.
- Quotas are in `../AGENT_AVAILABILITY.md`, outside Git. Read it before calling any
  implementer.
- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
