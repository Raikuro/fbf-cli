# Improvements

One card per idea, task, or known defect. This is the only register of open
work. Copy the card format from `TEMPLATES.md` in the `superagente-web` repository.

Statuses: `proposed`, `approved`, `in progress`, `done`, `discarded`. Anyone may
propose a card; the owner approves it. A discarded card links to the decision
that explains why.

Delete a card once it is `done` or `discarded`; Git keeps its text. Numbers are not
reused. The next number is 009.

| No. | Improvement | Status | Priority | Version |
|---|---|---|---|---|
| 004 | [`compare` shows the same metrics for every strategy](004-compare-identical-metrics.md) | approved | high | unassigned |
| 005 | [`run` rejects the ERN grid without a cohort manifest](005-run-ern-grid-manifest.md) | approved | medium | unassigned |
| 006 | [`validate` prints PASSED for an invalid study](006-validate-verdict.md) | approved | medium | unassigned |
| 007 | [Commands ignore the database path and the output settings](007-ignored-settings.md) | approved | medium | unassigned |
| 008 | [Use fbf-api to Run Studies](008-api-client.md) | approved | high | unassigned |
