# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** the settings are in `fbf-cli.toml`, and none is ignored (card 007, D010).
- **In progress:** nothing.
- **Waiting for the owner:** approval of card [010](improvements/010-compare-memory.md). The review of the studies is
  done, and recommends it for the default ranking.
- **Next step:** nothing here. The order of work of the repositories is in `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
- `tests/integration/test_real_service.py` takes about 10 seconds and needs Docker and the `.venv` of `../fbf-api`.
