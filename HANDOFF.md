# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** the CLI is only a client of `fbf-api` (card 008, D009). It does not run or store studies.
- **In progress:** nothing.
- **Waiting for the owner:** whether a malformed configuration file must end every command with an error
  ([007](improvements/007-ignored-settings.md)), and card
  [010](improvements/010-compare-memory.md), which is only proposed.
- **Next step:** [007](improvements/007-ignored-settings.md), which now has only what is left. The order of work of
  the repositories is in `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
- `tests/integration/test_real_service.py` takes about 10 seconds and needs Docker and the `.venv` of `../fbf-api`.
