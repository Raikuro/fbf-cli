# 007 - Settings in the Repository, and None Ignored

- **Status:** done
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-28
- **Related:** D009; fbf-api D008

## Motivation

The only setting that a command reads is `api.url`. The others are accepted and have no effect:

- `output.default_format`, `output.default_directory`, and `logging.level`. `config validate` even
  requires them, so a file with only a correct `api.url` is reported as wrong.
- `execution`, any unknown name, and an old `database` section.
- `--verbose` and `--debug`.

The file is `~/.sim-retire/config.yaml`, outside the repository. A malformed one is ignored in silence. Now it
chooses the service that receives a study, so a mistake in it can send the study to the default address. A path
that is a directory or cannot be read ends with code 1 instead of 3.

## Decided by the owner (2026-12-29)

The CLI does not read files outside its repository on its own. Its settings are in a file of the repository.

## Proposal

- One settings file at the root of this repository, kept in Git, with a comment for each setting, like
  `fbf-api.toml`. Nothing under the home directory is read or written, also by `config set`.
- Find it from the location of the package, not from the current directory, which can be any. An installation
  without a checkout has no file and uses the defaults.
- Paths that the user writes in a command are not affected: the study, `--output`, and `--config`, which the
  tests use to choose another file.
- Keep only the settings that a command uses, and report any other name, as `fbf-api` does. `export` could take
  its format and directory from the file; otherwise remove them.
- A file that exists and cannot be used ends every command with code 3.
- Update section 5 of `ARCHITECTURE.md`, and record the decision. Remove `examples/configs/` if the new file
  replaces it, and what is left without use, such as `Configuration.to_dict`.

## Risks

- An existing `~/.sim-retire/config.yaml` stops having effect. It is not deleted.
- `config set` changes a file that Git keeps, and loses its comments if it writes the YAML again. Consider
  removing `config set`: editing the file is enough.

## Tests

Set each value in a temporary file and check what the commands do with it. Malformed, unreadable, and missing
files, with `status` and with `config validate`.

## Acceptance criteria

- [x] No command reads or writes a file outside the repository that the user did not name.
- [x] No configuration value or global option is accepted and then ignored.
- [x] A file with only `api.url` is valid.
- [x] A malformed file is never ignored in silence.

## Resolution

D010. The file is `fbf-cli.toml`, with only `api.url`. Removed: `config set`, `config validate --file`, which repeated
`--config`, `--verbose`, and `--debug`. `export` keeps its options and takes nothing from the file.
