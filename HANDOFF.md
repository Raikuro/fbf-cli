# Handoff

Where things stand, newest entry first. The coordinator updates this file at the
end of each block and always before stopping. The entry format is in
[`docs/TEMPLATES.md`](docs/TEMPLATES.md).

## 2026-12-27: implementation moves to external agent CLIs

- **Done:** Claude Code coordinates and free-tier CLIs implement (D006). Routing,
  commands, and limits are in [`docs/AGENT_CLIS.md`](docs/AGENT_CLIS.md). GitHub
  Discussions are enabled. No product code changed.
- **In progress:** nothing.
- **Waiting for the owner:** a Google AI Studio key, entered with
  `opencode auth login`, to enable the Gemini API; and what to do with the untracked scratch scripts in the
  primary checkout ([improvement 002](improvements/002-root-scratch-scripts.md)).
- **Environment notes:** quotas are in `../AGENT_AVAILABILITY.md`, outside Git.
  Read it before calling any implementer. The notes in the entry below still
  apply.
- **Next step:** as in the entry below.

## 2026-12-27: workflow adopted, gate passing on `main`

- **Done:** the shared agent workflow (D005) and compatibility with current Core
  ([improvement 003](improvements/003-current-core-compatibility.md)). The full
  gate passes.
- **In progress:** nothing.
- **Waiting for the owner:** what to do with the untracked scratch scripts in the
  primary checkout ([improvement 002](improvements/002-root-scratch-scripts.md)).
- **Environment notes:** the `.venv` uses Python 3.14, while CI uses 3.13.
- **Next step:** resolve improvement 002.
