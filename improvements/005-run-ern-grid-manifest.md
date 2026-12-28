# 005 - `run` Rejects the ERN Grid without a Cohort Manifest

- **Status:** done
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

The same check also rejects `ern_part2.yaml` and `ern_part3_replication.yaml` of `fbf-core`
(verified on 2026-12-28).

Two more defects of the same kind, also verified on 2026-12-28:

- `run` builds one-more-year studies itself and leaves out the withdrawal base, so it takes
  withdrawals from the accumulated portfolio instead of the original $2M. In
  `ern_part42.yaml`, with 75 % equity and a 4 % rate, it gives 96.67 % success instead of
  95.62 %. `validate` and `compare` use `build_study_plan`, which does it right.
- `compare --strategy equity_allocation=0.6` on `ern_part19.yaml` ends with
  "ERROR: 'equity_allocation'": the filter assumes that every configuration has every parameter.

## Proposal

`run` calls `build_study_plan` for every study, like the other commands (`fbf-core` D043).
Remove the detection of Part 3 and of one-more-year studies, and the separate Part 3
execution, whose CAPE result was never shown. In `compare`, a configuration without the
filtered parameter does not match.

## Risks

The Part 42 results of `run` change, for the reason above.

## Tests

- A dry run of every shipped study with the distributed ERN data directory.
- `run` and `build_study_plan` give the same units for `ern_part42.yaml`.
- `compare --strategy` on a study with mixed configurations.

## Acceptance criteria

- [x] Every shipped study runs with the distributed data directory.
- [x] `validate` and `run` accept the same studies.
- [x] No command detects the kind of study.

## Resolution

`run` builds with `build_study_plan` and no longer runs Part 3 apart. On 2026-12-28 the full
`ern_grid.yaml` ran with the distributed data, and `ern_part42.yaml` gives 95.62 % at 75 %
equity and a 4 % rate. The other shipped studies were checked with a dry run.
