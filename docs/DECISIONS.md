# CLI Architectural Decisions

The decisions, accepted limitations, and rejected alternatives in force today. Core
decisions are in `fbf-core/docs/DECISIONS.md`.

This document does not grow with history. When a decision changes, rewrite its record
in place. When it no longer applies, delete it. Git keeps the old text.

---

## Decision Index

Cite decisions by number. A new decision takes the next number, D009, with the heading
`## Dnnn. <Title>` and a row here. Numbers of deleted decisions are not reused.

| No. | Decision |
|---|---|
| D001 | [CLI Framework: argparse over click](#cli-framework-argparse-over-click) |
| D002 | [Compare and Optimize Persist Summary-Grade Results](#compare-and-optimize-persist-summary-grade-results) |
| D003 | [Generic Grid Per-Cell Output](#generic-grid-per-cell-output) |
| D005 | [D005. Adopt the Shared Agent Workflow](#d005-adopt-the-shared-agent-workflow) |
| D007 | [D007. Run CI Only for Releases and Use Development Versions](#d007-run-ci-only-for-releases-and-use-development-versions) |

---

## CLI Framework: argparse over click

**Decision:** Use `argparse` for CLI command dispatch.

**Why:** Zero external dependencies, sufficient for the required feature set
(subcommand dispatch, global options, help), simpler dependency management.
All commands share a consistent interface through `BaseCommand.configure_parser()`.

**Alternatives rejected:** `click` / `typer` — more features (nested
subcommands, shell completion) but adds a runtime dependency.

---

## Compare and Optimize Persist Summary-Grade Results

**Decision:** `compare` and `optimize` persist aggregate execution
statistics (success/failure counts, final wealth, drawdown) without per-month
timelines. `run --persist-study` is the only command that materializes and
stores full per-month timelines.

**Why:** The single Numba execution path produces empty timelines unless
timeline materialization is explicitly requested, and both commands render
only aggregate metrics. No CLI consumer (`list`, `export`) reads per-month
timelines from a stored comparison or optimization. Requesting whole-plan
timeline materialization for comparison/optimization grids would be infeasible
at research scale and is bounded by the `max_materialized_units` safety guard.
Both commands therefore encode the summary-only contract explicitly through
`ExecutionOptions.summary_only=True`, which is fail-closed: if timeline
materialization ever defaults on, the mutually exclusive options raise instead
of silently persisting whole-plan timelines.

**Alternatives rejected:** Materializing whole-plan timelines for
compare/optimize — infeasible at grid scale and would trip the
`max_materialized_units` guard.

**Consequence:** Persisted compare/optimize results round-trip as
summary-grade results (statistics only). Use `run --persist-study` when full
monthly trajectories are required.

---

## Generic Grid Per-Cell Output

**Decision:** Cell keys are derived from all parameter names in the unit
configuration. The ERN axes come first; other axes follow in sorted order.

**Why:** A fixed three-axis output would merge units that differ on a fourth axis into
one cell.

**Consequence:** Grid output works for any number of axes.

---

## D005. Adopt the Shared Agent Workflow

**Decision:** The general way of working lives only in the private repository
`Raikuro/superagente-web`, cloned next to this one. [`AGENTS.md`](../AGENTS.md)
references it, holds the rules specific to this repository, and wins where they
differ. Claude Code coordinates: it reviews diffs, runs the gate, and commits.
External agent CLIs implement assignments on their free tiers; Claude subagents are
the last resort.

**Why:** One copy serves every project and computer. The owner wants external CLIs to
implement.

**Alternatives rejected:** A copy in each repository, because every change must then be
repeated. A Git submodule, because it needs a pinned commit in every repository and
breaks public clones. Moving `.claude/agents/` and `tools/` out, because Claude Code
reads agents from the project and the gate must work in a public clone. Paid tiers.

**Consequence:** Never buy credits, enable paid overage, add a payment method, or
switch to a paid API key. Public contributors cannot see the general guides, so
`AGENTS.md` must be enough on its own. The reference is not pinned: a change there
applies to every project at once. Rewriting history, tagging, and publishing need the
owner's explicit authorization.

---

## D007. Run CI Only for Releases and Use Development Versions

**Decision:** Tests run locally during development and on GitHub only for releases:
`.github/workflows/ci.yml` runs on `v*` tags and by manual start, not on pushes or
pull requests. The three FBF packages stay at `0.1.0.dev0` until the owner releases
0.1.0.

**Why:** Running CI on every push repeats the local gate and costs agent tokens. A
development version does not claim to be released.

**Alternatives rejected:** `0.1.0-SNAPSHOT`, because it is not a valid Python version.

**Consequence:** Between releases nothing checks Python 3.13 or a clean environment
automatically. Start the workflow by hand after a risky dependency or packaging change.
