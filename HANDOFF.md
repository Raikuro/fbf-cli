# Handoff

Where things stand, newest entry first. The coordinator updates this file at the
end of each block and always before stopping. The entry format is in
[`docs/TEMPLATES.md`](docs/TEMPLATES.md).

## 2026-12-27: workflow adopted, gate passing on `main`

- **Done:** the shared agent workflow (D005) and compatibility with current Core
  ([improvement 003](improvements/003-current-core-compatibility.md)). The full
  gate passes.
- **CI:** runs only for releases (D006). The version is `0.1.0.dev0`.
- **In progress:** nothing.
- **Waiting for the owner:** nothing. The scratch scripts were deleted
  ([improvement 002](improvements/002-root-scratch-scripts.md)).
- **Environment notes:** the `.venv` uses Python 3.14, while CI uses 3.13.
- **Next step:** the owner chooses the next improvement.
