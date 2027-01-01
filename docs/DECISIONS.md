# CLI Architectural Decisions

The decisions, accepted limitations, and rejected alternatives in force today. Core
decisions are in `fbf-core/docs/DECISIONS.md`.

This document does not grow with history. When a decision changes, rewrite its record
in place. When it no longer applies, delete it. Git keeps the old text.

---

## Decision Index

Cite decisions by number. A new decision takes the next number, D011, with the heading
`## Dnnn. <Title>` and a row here. Numbers of deleted decisions are not reused.

| No. | Decision |
|---|---|
| D001 | [D001. CLI Framework: argparse over click](#d001-cli-framework-argparse-over-click) |
| D003 | [D003. Generic Grid Per-Cell Output](#d003-generic-grid-per-cell-output) |
| D007 | [D007. CI Trigger and Development Version](#d007-ci-trigger-and-development-version) |
| D009 | [D009. Only a Client of fbf-api](#d009-only-a-client-of-fbf-api) |
| D010 | [D010. Settings in a File of the Repository](#d010-settings-in-a-file-of-the-repository) |

---

## D001. CLI Framework: argparse over click

**Decision:** Use `argparse` for CLI command dispatch.

**Why:** Zero external dependencies, sufficient for the required feature set
(subcommand dispatch, global options, help), simpler dependency management.
All commands share a consistent interface through `BaseCommand.configure_parser()`.

**Alternatives rejected:** `click` / `typer` — more features (nested
subcommands, shell completion) but adds a runtime dependency.

---

## D003. Generic Grid Per-Cell Output

**Decision:** In the output of `results`, cell keys are derived from all parameter names in the unit
configuration. The ERN axes come first; other axes follow in sorted order.

**Why:** A fixed three-axis output would merge units that differ on a fourth axis into
one cell.

**Consequence:** Grid output works for any number of axes.

---

## D007. CI Trigger and Development Version

**Decision:** `.github/workflows/ci.yml` runs on `v*` tags and by manual start, not on
pushes or pull requests. The FBF packages stay at `0.1.0.dev0` until the owner
releases 0.1.0.

**Why:** The shared way of working (H003 in `superagente-web`) runs CI only for releases,
because the local gate already checks each change.

**Consequence:** Between releases nothing checks Python 3.13 or a clean environment
automatically. Start the workflow by hand after a risky dependency or packaging change.
CI has no service, so the real-service tests do not run there.

---

## D009. Only a Client of fbf-api

**Decision:** The CLI sends studies to `fbf-api` and reads its answers. It has no local mode, does not
wait for a run, has no data directory, and does not depend on `fbf-core`: it turns a YAML study into
JSON, and the service reads it (D014 of `fbf-api`). `validate` asks the service for an estimate.
`optimize` asks for the definition with the rates of a search, and `highest-rates` and `compare` read a
completed run. `compare` orders the figures that the service calculates for each configuration, by
success rate, then mean final wealth, then name, and reads simulations only with `--group-by cohort`. `export` saves the CSV of a summary and of the simulations as
the service writes it. The HTTP client uses only the standard library.

**Why:** A run in the CLI process ends with the terminal, and its results were in a database that no
other client used. One gateway gives one queue, one memory limit, and one place for the results.

**Alternatives rejected:** A local mode when the service does not answer, because there would be two
ways to run and store a study. Waiting for the result, because the service answers at once and a run can
take long. An HTTP library, because a few JSON requests do not need one. A package with the client that
`fbf-ui` also has: they share little more than the types of the answers, and each needs its own
retries, errors, and pages. It would be one more package to install and version.

**Consequence:** Without the service only `config` works, and the error says how to start it. Scripts
that read results from the output of `run` must ask for them when the run is completed.

---

## D010. Settings in a File of the Repository

**Decision:** The settings of the CLI are in `fbf-cli.toml` at the root of its repository, kept in
Git. The CLI does not read files outside its repository on its own. Its only setting is `api.url`.
`--config` selects another file only when the user names it. No setting or option is accepted and
then ignored. [`ARCHITECTURE.md`](../ARCHITECTURE.md#5-settings) says how the file is resolved.

**Why:** The settings are in one clear place, with the code that uses them. A mistake in them is reported
instead of sending a study to the default address.

**Alternatives rejected:** The home directory (`~/.sim-retire/config.yaml`), because the CLI would
read a file outside its repository on its own. The current directory, because it can be any
directory and the file would change with it. `config set`, because writing the file loses its
comments and changes a file that Git keeps; editing the file is enough.

**Consequence:** An installation without a checkout has no file and uses the defaults, or the file
that `--config` names.
