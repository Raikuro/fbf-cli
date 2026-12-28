# 009 - Show the Worst and the Mean Drawdown in `compare`

- **Status:** approved
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-28
- **Related:** `fbf-core` D002 (optional maximum drawdown)

## Motivation

The "Max Drawdown" column of `compare` is the mean of the maximum drawdowns of all
cohorts, which the title does not say. ERN publishes the worst one ("Worst Drawdown" in
Part 30, "Worst DD" in Part 63). Both are useful: the worst shows the extreme risk and can
be compared with ERN, and the mean shows what a typical cohort went through.

On `examples/studies/multi_policy.yaml`, on 2026-12-28:

| Equity | Mean | Worst |
|---:|---:|---:|
| 60 % | -31.6 % | -52.8 % |
| 75 % | -37.0 % | -65.0 % |
| 90 % | -41.9 % | -74.4 % |

## Proposal

- `fbf-core`: `StrategyComparator` only averages. Let each metric declare how it is
  aggregated, mean by default or worst. The worst value follows from the metric's
  direction: the highest for `MINIMIZE`, the lowest for `MAXIMIZE`.
- `fbf-cli`: replace the column with "Worst Drawdown" and "Mean Max Drawdown".

Integrate `fbf-core` first. The ranking does not use the drawdown and does not change.

## Risks

Scripts that read the printed table see one more column and a different title.

## Tests

- `fbf-core`: both aggregations in both directions, with unavailable values excluded and
  `None` when no value is usable.
- `fbf-cli`: on cohorts with different drawdowns, check both columns of each row, and `N/A`
  when the drawdown is unavailable.

## Acceptance criteria

- [ ] `compare` prints the worst and the mean drawdown, each with its own title.
- [ ] Unavailable drawdowns are excluded, not counted as zero.
- [ ] The ranking is the same as before.
