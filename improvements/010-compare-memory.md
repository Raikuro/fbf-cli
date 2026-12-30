# 010 - Compare Large Runs with Less Memory

- **Status:** done
- **Version:** unassigned
- **Priority:** low
- **Created:** 2026-12-29
- **Related:** D009; `fbf-api` 006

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

## Decided by the owner

`--group-by cohort` stays, but not as the default. The default is `global`, as today.

## Review of the studies

Done on 2026-12-30, with the text of the eight articles that `fbf-core` reproduces.

**No article ranks configurations for each start month.** What they compare is:

| Comparison | Articles |
|---|---|
| Configurations by their success rate over all the start months | Parts 1, 2, 3, 19, 20, 42 |
| The same, only for the start months with a high or low CAPE | Parts 3, 19, 20, 42 |
| The withdrawal **rate** of each start month, for two to four strategies, in a chart or a small table | Parts 1, 2, 19 |
| The lowest budget of each decade | Part 42 |
| One start month, month by month | Parts 49, 52 |

The first is what `compare` does by default. The third needs a search for the rate of each start month, which is another
calculation, and not a ranking of the simulations of a run.

**Large studies exist.** The simulations of a study are at most its configurations by its start months:

| Study | Configurations | Simulations, at most | Memory of `compare` today |
|---|---:|---:|---:|
| Success grid of Parts 1 to 3 | 3,780 | 6,573,420 | about 7.4 GB |
| Part 2 | 450 | 782,550 | about 0.9 GB |
| Part 20 | 320 | 556,480 | about 0.6 GB |
| The others | 6 to 180 | 10,434 to 313,020 | below 0.4 GB |

The memory is calculated from the 1.28 GB measured with 1,130,000 simulations.

**Conclusion:** the owner approved the card on 2026-12-30, for the default ranking, which is the comparison of the articles and the one that fails with their
largest study. `--group-by cohort` stays as it is: no study needs it to be cheaper.

## Proposal

- The default grouping ranks what the database calculates for each configuration in `/runs/{uuid}/results`
  (`fbf-api` 006). No simulation is read.
- `--strategy` then costs nothing: it chooses among those configurations.
- `--group-by cohort` still reads the simulations, but asks only for the configurations that `--strategy` chooses.

## Risks

It needs `fbf-api` 006. `StrategyComparator` of Core ranks simulations, so it may need to accept figures that are
already calculated.

## Tests

The ranking of a run is the same before and after.

## Acceptance criteria

- [x] Comparing a run with a million simulations needs less than 200 MB.

## Resolution

Done on 2026-12-30. `StrategyComparator` did not change: it receives one result for each configuration, with the figures
already calculated. Measured with a fake service, the ranking of 3,780 configurations with 6,573,420 simulations takes 66 MB.
With a real service, the rankings of two runs are the same as before, with each grouping and with a filter. The
section "Diagnostics" stays only with `--group-by cohort`; the others show the number of simulations.
