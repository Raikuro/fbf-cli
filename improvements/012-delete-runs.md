# 012 - Delete Runs, and Check That an Export Is Whole

- **Status:** done
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** `fbf-api` 008

## Motivation

`fbf-api` can delete a run, but the CLI has no command for it. An export also does not check that it received every
simulation, which can now happen if the run is deleted meanwhile.

## Proposal

`fbf delete <run>`, which asks for confirmation unless `--yes` is given. `fbf export` compares the rows with the simulations of the run.

## Acceptance criteria

- [x] The command deletes a run that has ended, and explains the refusal of an active one
- [x] An incomplete export is an error and leaves no file

## Resolution

`fbf delete` asks first, unless `--yes` is given, and says how to end an active run. `fbf export` is an error, without a file,
if simulations are missing. `fbf list` starts again if a run is deleted between two pages.
