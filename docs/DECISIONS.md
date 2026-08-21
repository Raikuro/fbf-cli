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

## Fast-Path Cannot Persist

**Decision:** `--fast-path` cannot be combined with `--persist-study`.
Returns a validation error if both are specified.

**Why:** Fast path produces empty per-month timelines. Persistence is the
CLI default. Consumers would get empty data silently.

**Alternatives rejected:** Generating real timelines in fast path — rejected
because the additional complexity is not justified for an opt-in
approximate mode.

**Consequence:** Valid fast-path combinations are `--fast-path --no-persist`
and `--fast-path --summary-only`.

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

**Decision:** Chaining group key extended to include `initial_wealth` and
`initial_portfolio`. Dataset prefix verification uses object identity (`is`).

**Why:** A key limited to `(start_date, equity_allocation, withdrawal_rate)`
silently merged contexts with different datasets or wealth levels.

**Alternatives rejected:** Value-based series comparison — rejected due to
52% overhead; identity-based check costs only 2.9%.

**Consequence:** Contexts differing in dataset, wealth, or portfolio never
cross-derive. Legitimate prefix patterns still chain correctly.
