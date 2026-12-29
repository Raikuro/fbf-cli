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
| D007 | [D007. CI Trigger and Development Version](#d007-ci-trigger-and-development-version) |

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

## D007. CI Trigger and Development Version

**Decision:** `.github/workflows/ci.yml` runs on `v*` tags and by manual start, not on
pushes or pull requests. The three FBF packages stay at `0.1.0.dev0` until the owner
releases 0.1.0.

**Why:** The shared way of working (H003 in `superagente-web`) runs CI only for releases,
because the local gate already checks each change.

**Consequence:** Between releases nothing checks Python 3.13 or a clean environment
automatically. Start the workflow by hand after a risky dependency or packaging change.
