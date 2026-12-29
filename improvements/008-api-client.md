# 008 - Use fbf-api to Run Studies

- **Status:** done
- **Version:** unassigned
- **Priority:** high
- **Created:** 2026-12-28
- **Related:** improvement 007; fbf-api D006; fbf-core improvement 019

## Motivation
`run`, `compare`, and `optimize` each run and store studies in the CLI process. Closing the
terminal loses the run. After a failed run, the same study cannot be stored again, because
its name and revision already exist. The Part 3 route of `run` ends without storing
anything and without saying so.

## Proposal
Make the CLI a client of `fbf-api`, with no local mode. `run` sends the study, prints the run
UUID and the memory estimate, and ends. Add commands to read the state of a UUID, cancel, and
resume. `list` and `export` read from the API.

Whether to wait is not a choice of the CLI: the API is the gateway and always answers at once.

## Risks
- The CLI stops working without the service. The error must say how to start it.
- Scripts that read results from the output of `run` will break. They must ask for them later.

## Tests
- Unit and integration tests against a test API. Article results are tested only in fbf-core.

## Acceptance criteria
- [x] The CLI contains no code to run or store studies
- [x] `run` returns the UUID without waiting for the result
- [x] A run continues after the terminal closes
- [x] An interrupted run can be resumed from the CLI
- [x] D002, which describes storage in the CLI, is deleted

## Resolution
Done on 2026-12-29: D009 in `docs/DECISIONS.md`. `tests/integration/test_real_service.py` sends a study to a real
service with no worker, pauses and resumes it, and compares the results with those of Core.
