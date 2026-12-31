# 011 - Review the Architecture and Its Weak Points

- **Status:** done
- **Version:** unassigned
- **Priority:** low
- **Created:** 2026-12-31
- **Related:** `fbf-core` 048, `ARCHITECTURE.md`

## Motivation

The owner asked for it on 2026-12-31. These are places to look at, not confirmed defects.

## Proposal

Review the client against its boundaries. Each confirmed weak point becomes a card or a decision. Start with:

- `src/fbf/cli/api_client.py` and `src/fbf/ui/orchestration/api_client.py` in `fbf-ui` are two clients of the same service,
  of about 290 lines each. A change of the service must be made in both.
- The types of the answers are written by hand in each client. Nothing compares them with those of `fbf-api` except the
  tests against the real service.
- CI and the installation use the `main` branch of Core, not a fixed version.

## Acceptance criteria

- [x] Each point above is confirmed with evidence, or discarded with the reason
- [x] Each confirmed one has a card or a decision

## Resolution

Reviewed on 2026-12-31. The two clients stay separate (D009). Their 14 shared types are equal to those of the service today.
The version of Core is fixed at the first release (D007). Card 012 came out of the review of `fbf-api`.
