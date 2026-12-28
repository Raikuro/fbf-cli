# Handoff

Where things stand, newest entry first. The coordinator updates this file at the
end of each block and always before stopping. The entry format is in
`../superagente-web/docs/TEMPLATES.md`.

## 2026-12-28: general instructions moved out

- **Done:** the workflow, templates, and agent CLI guide now live only in the
  private repository `superagente-web` (D008). No product code changed.
- **In progress:** nothing.
- **Waiting for the owner:** as in the entry below.
- **Environment notes:** `superagente-web` must be cloned next to this repository.
- **Next step:** as in the entry below.

## 2026-12-27: implementation moves to external agent CLIs

- **Done:** Claude Code coordinates and free-tier CLIs implement (D006). Routing,
  commands, and limits are in `../superagente-web/docs/AGENT_CLIS.md`. GitHub
  Discussions are enabled. No product code changed.
- **In progress:** nothing.
- **Waiting for the owner:** trust the `rtk` hook in an interactive
  `codex` session.
- **Environment notes:** quotas are in `../AGENT_AVAILABILITY.md`, outside Git.
  Read it before calling any implementer. The notes in the entry below still
  apply.
- **Next step:** as in the entry below.

## 2026-12-27: workflow adopted, gate passing on `main`

- **Done:** the shared agent workflow (D005) and compatibility with current Core
  ([improvement 003](improvements/003-current-core-compatibility.md)). The full
  gate passes.
- **CI:** runs only for releases (D007). The version is `0.1.0.dev0`.
- **In progress:** nothing.
- **Waiting for the owner:** nothing. The scratch scripts were deleted
  ([improvement 002](improvements/002-root-scratch-scripts.md)).
- **Environment notes:** the `.venv` uses Python 3.14, while CI uses 3.13.
- **Next step:** the owner chooses the next improvement.
