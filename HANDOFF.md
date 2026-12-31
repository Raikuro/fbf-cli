# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** review of the architecture and of the documents.
- **In progress:** nothing.
- **Waiting for the owner:** approval of card 012.
- **Next step:** nothing approved is left here. The order of work of the repositories is in
  `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
- `tests/integration/test_real_service.py` takes about 10 seconds and needs Docker and the `.venv` of `../fbf-api`.
