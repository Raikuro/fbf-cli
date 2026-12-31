# 012 - Delete Runs, and Check That an Export Is Whole

- **Status:** proposed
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

- [ ] The command deletes a run that has ended, and explains the refusal of an active one
- [ ] An incomplete export is an error and leaves no file
