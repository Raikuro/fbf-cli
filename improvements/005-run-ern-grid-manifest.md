# 005 - `run` Rejects the ERN Grid without a Cohort Manifest

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-28
- **Related:** none

## Motivation

`fbf run examples/studies/ern_grid.yaml`, also with `--dry-run`, fails with "No such file
or directory: cohort_manifest_part3.json", while `validate` accepts the same study.

`run_command.py` treats any fixed-real-withdrawal study whose rates include 3.25 %,
3.5 %, and 4 % as ERN Part 3 and reads the manifest from the data directory. Core does
not distribute that file: its tests build it at run time.

## Proposal

Decide whether `run` should build the manifest through a public Core API, or use the
generic planner for these studies.

## Risks

The Part 3 plan and the generic plan may differ in cohorts or metadata. A new Core API
needs approval in `fbf-core`.

## Tests

A dry run of the example with the distributed ERN data directory.

## Acceptance criteria

- [ ] The example runs with the distributed data directory.
- [ ] `validate` and `run` accept the same studies.
