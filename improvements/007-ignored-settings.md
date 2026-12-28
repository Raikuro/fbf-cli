# 007 - Commands Ignore the Database Path and the Output Settings

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-28
- **Related:** none

## Motivation

Several settings are accepted and then have no effect:

- `database.path` in the configuration file, which `config validate` even requires.
  `run`, `compare`, `optimize`, `list`, and `export` always use
  `~/.sim-retire/studies.db` (`_DEFAULT_DB_PATH` in each command).
- `output.default_format` and `output.default_directory`. Only `run` reads them, together
  with its `--format` and `--output-dir` flags, and it never uses the result.
- `--output-dir` of `optimize`.
- `logging` and `execution` in the configuration file.
- `--resume` of `run`. Improvement 008 adds a real one.

## Proposal

Resolve the database path through `load_configuration` in one shared place. Remove the
flags and values that no command needs.

## Risks

Users who set the value would start to see a different database.

## Tests

Set the value in a temporary file and check that `run`, `list`, and `export` use it.

## Acceptance criteria

- [ ] Every command that opens the database uses the configured path.
- [ ] No configuration value is accepted and then ignored.
