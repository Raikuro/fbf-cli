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

## Decided by the owner (2026-12-29)

Review the studies before deciding whether to do this card. `--group-by cohort` looks worth keeping, but not
as the default. It is not the default today: that is `global`.

## Review of the studies

First search, on 2026-12-29, only in the documents and example studies of `fbf-core` and in the UI documents, not in
the articles: none ranks configurations for each cohort. The nearest are two charts of Part 20 (1.2 and 2.4 in
`ERN_METHODOLOGY.md`), which compare the withdrawal **rate** of each cohort, and have their own calculation. The largest article
study has 3,780 configurations.

Still to do: read the articles for comparisons by start date, and see which studies are large enough to need this card.

## Proposal

If the review confirms it:

- The default grouping ranks what the database calculates for each configuration, such as the mean wealth and the
  drawdowns, in `/runs/{uuid}/results`, which already has the successes. No simulation is read.
- `--group-by cohort` stays as an option that reads the simulations, one group at a time if the order of
  `/outcomes` allows it.
- `--strategy` asks only for the configurations that it chooses.

## Risks

It changes `fbf-api` and maybe `StrategyComparator` of Core.

## Tests

The ranking of a run is the same before and after.

## Acceptance criteria

- [ ] Comparing a run with a million simulations needs less than 200 MB.
