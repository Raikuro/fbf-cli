# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** `fbf run` and the other commands send the data files that a study names in `dataset.files` (card 064 of `fbf-core`). They need `fbf-api` with `POST /files`.
- **In progress:** nothing.
- **Waiting for the owner:** nothing.
- **Next step:** nothing approved. The order of work of the repositories is in
  `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The `.venv` and CI use Python 3.14, the only version that is tested. CI runs only for releases (D007).
- `tests/integration/test_real_service.py` takes about 10 seconds and needs Docker and `../fbf-core/.venv`.
