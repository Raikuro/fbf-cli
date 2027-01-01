# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** the service moved to the folder `api` of `fbf-core` (card 054 there). Before, every statement of the documents was checked (card 055 of `fbf-core`), and the CLI works without Core.
- **In progress:** nothing.
- **Waiting for the owner:** nothing.
- **Next step:** nothing approved. The order of work of the repositories is in
  `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The `.venv` and CI use Python 3.14, the only version that is tested. CI runs only for releases (D007).
- `tests/integration/test_real_service.py` takes about 10 seconds and needs Docker and `../fbf-core/api/.venv`.
