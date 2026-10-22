# CLI Architectural Decisions

Compact records of decisions whose rationale should be preserved. Core
architectural decisions are documented in `fbf-core/docs/DECISIONS.md`.

---

## CLI Framework: argparse over click

**Decision:** Use `argparse` for CLI command dispatch.

**Why:** Zero external dependencies, sufficient for the required feature set
(subcommand dispatch, global options, help), simpler dependency management.
All commands share a consistent interface through `BaseCommand.configure_parser()`.

**Alternatives rejected:** `click` / `typer` — more features (nested
subcommands, shell completion) but adds a runtime dependency.

**Consequence:** If advanced features are needed in future, migration
requires a new decision.

---

## Conservative Worker-Count Default

**Decision:** Implicit worker default is `min(8, os.cpu_count() or 1)` instead
of all logical CPUs.

**Why:** Auto-scaling to every CPU was aggressive for research workloads.

**Alternatives rejected:** Auto-scaling to all CPUs.

**Consequence:** Explicit overrides (`--workers N`) bypass this. The
configuration file may set a different default.

---

## Compare and Optimize Persist Summary-Grade Results

**Decision:** `compare` and `optimize` persist aggregate execution
statistics (success/failure counts, final wealth, drawdown) without per-month
timelines. `run --persist-study` is the only command that materializes and
stores full per-month timelines.

**Why:** The single FAST (Numba) backend produces empty timelines unless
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

**Decision:** Cell keys are derived from all parameter names in unit
configuration. Historical ERN axes are kept first; additional axes are
appended in canonical sorted order.

**Why:** Hardcoded 3-axis output silently collapsed units differing on a
4th axis into one cell — a correctness bug.

**Alternatives rejected:** Keeping hardcoded ERN 3-axis output.

**Consequence:** Generic grid output works for any number of axes. Pure
3-axis ERN grids remain byte-identical.

---

## Grouping Key Hardening

**Decision:** Group key extended to include `initial_wealth` and
`initial_portfolio`. Dataset prefix verification uses object identity (`is`).

**Why:** A key limited to `(start_date, equity_allocation, withdrawal_rate)`
silently merged contexts with different datasets or wealth levels.

**Alternatives rejected:** Value-based series comparison — rejected due to
52% overhead; identity-based check costs only 2.9%.

**Consequence:** Contexts differing in dataset, wealth, or portfolio never
cross-derive. Legitimate prefix patterns still derive correctly.
