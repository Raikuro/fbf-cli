# 004 - `compare` Shows the Same Metrics for Every Strategy

- **Status:** done
- **Version:** unassigned
- **Priority:** high
- **Created:** 2026-12-28
- **Related:** none

## Motivation

`fbf compare` gives every strategy the evaluations of all strategies, so all rows show
the same success rate, wealth, and drawdown, and the ranking means nothing.
Reproduce it with `examples/studies/multi_policy.yaml`: the three allocations report
the same values and the full unit count each.

`_extract_evaluation_results` in `src/fbf/cli/commands/compare_command.py` receives the
strategy label but keeps every unit whose key is in `configs_by_key`. The ranking test
replaces that function with a mock, so it does not see the defect.

## Proposal

Keep only the units whose configuration key equals the label.

## Risks

Comparisons printed earlier are wrong. Stored results are not affected: `compare`
persists the raw execution result.

## Tests

Run `compare` without mocking the extraction, on units whose results differ by
strategy, and check the metrics and the evaluation count of each row.

## Acceptance criteria

- [x] Each strategy reports only its own units.
- [x] A test fails if evaluations are mixed.

## Resolution

`_extract_evaluation_results` keeps only the units whose configuration key equals the
strategy label. The tests run `compare` without mocking the extraction and check the rank,
metrics, and evaluation count of each row. On `multi_policy.yaml` each strategy reports
its own 2,099 units and different wealth and drawdown.
