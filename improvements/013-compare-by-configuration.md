# 013 - A Comparison That Ranks Each Strategy Alone

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-31
- **Related:** `fbf-core` 054, 058

## Motivation

`fbf compare --group-by parameter_config` groups by the label of the strategy, which is also what it ranks (`compare_command.py:75,102`).
So each group has one strategy, and every rank is 1. The option answers no question.

## Proposal

Remove the option. `global` ranks all the strategies, and `cohort` ranks them in each cohort. The `Evaluator` of the comparator of
Core loses its last reason to exist (`fbf-core` 058).

## Risks

- It is a public option, but nothing is published.

## Acceptance criteria

- [ ] `--group-by` offers only groupings with more than one strategy
- [ ] The help and the documents agree
