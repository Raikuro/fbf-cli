# 010 - Compare Large Runs with Less Memory

- **Status:** proposed
- **Version:** unassigned
- **Priority:** low
- **Created:** 2026-12-29
- **Related:** D009

## Motivation

`compare` reads every simulation and keeps an `EvaluationResult` of Core for each one, of about 1.1 KB.
Measured on 2026-12-29 with a fake service:

| Simulations | Grouping | Time | Memory |
|---:|---|---:|---:|
| 300,000 | `global` | 8 to 13 s | 390 MB |
| 300,000 | `cohort` | - | 945 MB, and 1.5 million lines of output |
| 1,130,000 | `global` | 22 s | 1.28 GB |

By extrapolation, 3,780 configurations with every cohort would need about 9 GB. The command that ran
the study itself had the same cost.

`--strategy` also reads the simulations of the configurations that it leaves out.

## Proposal

Let the database calculate the mean wealth and the drawdowns of each configuration in
`/runs/{uuid}/results`, which already has the successes, and rank those. Decide first whether anybody uses
`--group-by cohort`: without it, no simulation has to be read. Until then, `--strategy` can ask for each
configuration when it chooses a few.

## Risks

It changes `fbf-api` and maybe `StrategyComparator` of Core.

## Tests

The ranking of a run is the same before and after.

## Acceptance criteria

- [ ] Comparing a run with a million simulations needs less than 200 MB.
