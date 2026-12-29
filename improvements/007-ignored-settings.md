# 007 - Make Every Setting Count

- **Status:** approved
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-28
- **Related:** D009

## Motivation

The only setting that a command reads is `api.url`. The others are accepted and have no effect:

- `output.default_format`, `output.default_directory`, and `logging.level`. `config validate` even
  requires them, so a file with only a correct `api.url` is reported as wrong.
- `execution`, any unknown name, and an old `database` section.
- `--verbose` and `--debug`.

A file that is malformed is ignored in silence, as `ARCHITECTURE.md` says. Now the file chooses the service
that receives a study, so a mistake in it can send the study to the default address. A path that is a
directory or cannot be read ends with code 1 instead of 3.

## Proposal

- Keep only the settings that a command uses, and report any other name.
- `export` could take its format and directory from `output`; otherwise remove them.
- A file that exists and cannot be used ends every command with code 3. A file that does not exist still
  means the defaults. This changes section 5 of `ARCHITECTURE.md` and needs the approval of the owner.
- Remove what is left without use, such as `Configuration.to_dict`.

## Risks

A file with old settings would be reported until they are removed from it.

## Tests

Set each value in a temporary file and check what the commands do with it. Malformed, unreadable, and missing
files, with `status` and with `config validate`.

## Acceptance criteria

- [ ] No configuration value or global option is accepted and then ignored.
- [ ] A file with only `api.url` is valid.
- [ ] A malformed file is never ignored in silence.
