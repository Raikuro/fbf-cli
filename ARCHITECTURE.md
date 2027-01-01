# FBF CLI Architecture

This document describes what the CLI owns, where its boundary with the service is, and how its
settings are resolved. The simulation engine is described in
`fbf-core/ARCHITECTURE.md`, and the service in `fbf-core/api/ARCHITECTURE.md`.

---

## 1. Place in the System

The code of FBF is in three Git repositories, with the service and Core in the same one, and the research data in a fourth one,
[`fbf-data`](https://github.com/Raikuro/fbf-data). This is the part that the CLI uses:

```
            HTTP
fbf-cli ───────────► fbf-api ──► PostgreSQL
                        │
                        └──► fbf-core
```

* `fbf-api` runs and stores the studies. The CLI has no other way to run one
  ([D009](docs/DECISIONS.md#d009-only-a-client-of-fbf-api)).
* The CLI does not import or install Core. The service reads each study and calculates its
  results. From them the CLI only derives what it prints, such as a success rate from a count.
* The CLI does not import `fbf-api`: they share only the HTTP routes. It neither imports nor
  calls `fbf-ui`.

---

## 2. Responsibilities

`fbf-cli` owns:

* **Entry points:** the `fbf` and `sim-retire` console scripts.
* **Command dispatch:** each command is a `BaseCommand` registered in `COMMANDS`.
* **The HTTP client** of `fbf-api`, in `api_client.py`, with the types of its answers.
* **The YAML format:** `study_file.py` reads the file and turns it into JSON, with dates as ISO
  text, and refuses the values that JSON has no type for, such as binary data. The service checks
  the content, also that each number is finite, and does not know the format.
* **Presentation:** tables, the order of `compare`, error messages, exported files, and exit codes. `fbf-api` writes the
  CSV of a summary and of the simulations, and `export` saves those bytes.
* **The CLI settings file**, `fbf-cli.toml` (section 5).

It must not run or store studies, wait for a run, or hold simulation arithmetic and domain
logic.

---

## 3. Service Boundary

The CLI uses the HTTP routes of `fbf-api`, and nothing of Core. `run`, `validate`, and
`optimize` send the study to `POST /definitions`, and then the definition that it gives to
`/runs` or `/estimates`. `tests/contract/test_cli_boundaries.py` checks that neither the package
nor its tests import `fbf.core`.

---

## 4. Exit Codes

`fbf.cli.error_handling.ExitCode` is the public contract for scripts:

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | the request cannot be done, such as an unknown run, one in another state, or an output file that cannot be written |
| 2 | invalid arguments or study definition, also when `fbf-api` refuses it |
| 3 | the settings file cannot be used |
| 4 | `fbf-api` does not answer, or fails |
| 130 | interrupted |

---

## 5. Settings

The settings are in `fbf-cli.toml` at the root of the repository, kept in Git. Its only
setting is `api.url`, the address of `fbf-api`, by default `http://127.0.0.1:8765`.

* The CLI finds the file from the location of its package, not from the current directory.
  An installation without a checkout has no file and uses the defaults
  ([D010](docs/DECISIONS.md#d010-settings-in-a-file-of-the-repository)).
* `--config FILE` selects another file. The CLI expands `~`, and the file must exist.
* An unknown name, a value that is not an http or https URL, or a file that cannot be read
  or parsed ends every command with code 3 before it does anything else. `--version` and no
  command do not read the file.
* `fbf config list` and `fbf config get api.url` print the effective settings.
  `fbf config validate` checks the file. Edit the file to change a setting.
