# 006 - `validate` Prints PASSED for an Invalid Study

- **Status:** proposed
- **Version:** unassigned
- **Priority:** medium
- **Created:** 2026-12-28
- **Related:** none

## Motivation

When the study definition is invalid, `fbf validate` prints the error and exits with
code 2, but its last line is "Validation: PASSED". `validate_command.py` calls
`_print_verdict` with an empty `errors` list in both failure branches.

## Proposal

Add the error to `errors` before printing the verdict.

## Risks

No additional risks identified.

## Tests

Check the verdict line in the tests for an invalid definition and an invalid dataset.

## Acceptance criteria

- [ ] The verdict is FAILED whenever the exit code is not 0.
