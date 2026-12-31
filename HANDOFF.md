# Handoff

Where things stand now. The coordinator rewrites this file at the end of each block and
always before stopping. It holds one current state, not a log: Git keeps earlier ones.

- **Done last:** review of the architecture and of the documents.
- **In progress:** nothing.
- **Waiting for the owner:** nothing.
- **Next step:** card 012, approved, together with card 017 of `fbf-ui`. The order of work of the repositories is in
  `../fbf-core/docs/ROADMAP.md`.

## Known test failures

None.

## Environment notes

- The `.venv` uses Python 3.14, while CI uses 3.13 and runs only for releases (D007).
- `tests/integration/test_real_service.py` takes about 10 seconds and needs Docker and the `.venv` of `../fbf-api`.
