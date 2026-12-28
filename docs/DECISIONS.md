# CLI Architectural Decisions

Compact records of decisions whose rationale should be preserved. Core
architectural decisions are documented in `fbf-core/docs/DECISIONS.md`.

---

## Decision Index

Cite decisions by number. New decisions are appended with the heading
`## Dnnn. <Title>` and a row here. Earlier headings keep their original text so
existing links still work.

| No. | Decision |
|---|---|
| D001 | [CLI Framework: argparse over click](#cli-framework-argparse-over-click) |
| D002 | [Compare and Optimize Persist Summary-Grade Results](#compare-and-optimize-persist-summary-grade-results) |
| D003 | [Generic Grid Per-Cell Output](#generic-grid-per-cell-output) |
| D004 | [Grouping Key Hardening](#grouping-key-hardening) |
| D005 | [D005. Adopt the Shared Agent Workflow](#d005-adopt-the-shared-agent-workflow) |
| D006 | [D006. Delegate Implementation to Free-Tier Agent CLIs](#d006-delegate-implementation-to-free-tier-agent-clis) |
| D007 | [D007. Run CI Only for Releases and Use Development Versions](#d007-run-ci-only-for-releases-and-use-development-versions) |
| D008 | [D008. Reference the General Instructions from a Separate Repository](#d008-reference-the-general-instructions-from-a-separate-repository) |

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

---

## D005. Adopt the Shared Agent Workflow

**Context:** The FBF repositories had different, partly conflicting rules for
commits, open work, and project state. The owner chose one way of working for
all of them.

**Decision:** Follow `docs/WORKFLOW.md`. Work happens in one
worktree and branch per task, with small commits, and the coordinator integrates.
Decisions are numbered, open work lives in `improvements/`, and the current state
lives in `HANDOFF.md`. Agent roles and models are defined in `.claude/agents/`.

This replaces:

- one commit per phase, with authorization for each commit;
- `TODO.md` as the register of open work;
- the ban on naming AI tools and on handoffs, only for the workflow files.

**Alternatives rejected:** Linking to one copy outside the repositories. Each
repository is cloned on its own, so its rules must travel with it.

**Consequences and limits:** `docs/WORKFLOW.md` and `docs/TEMPLATES.md` are
identical in the three repositories and must change together. Rewriting history,
tagging, and publishing still need the owner's explicit authorization.

**Tests:** None. This decision changes process, not product behaviour.

---

## D006. Delegate Implementation to Free-Tier Agent CLIs

**Context:** The owner chose Claude Code to coordinate work and external agent
CLIs to implement assignments, using their free tiers.

**Decision:** Claude Code is the coordinator. External agent CLIs implement
assignments using the routing and free-tier rules in
`docs/AGENT_CLIS.md`. The coordinator reviews their diffs,
runs the gate, and commits. For external CLIs, this supersedes D005's
worker-commit rule and agent-model rules. `docs/AGENT_CLIS.md` is a third shared
file alongside `docs/WORKFLOW.md` and `docs/TEMPLATES.md`.

**Alternatives rejected:** Claude subagents as default implementers, because
the owner wants external CLIs to implement (they remain the last resort);
Gemini CLI, retired for individual accounts; paid tiers.

**Consequences and limits:** Never buy credits, enable paid overage, add a
payment method, or switch to a paid API key. When a quota runs out, use the
next CLI in the routing table. Only when every external quota is used up may the
coordinator run Claude subagents, following the repository rules.
Routing is provisional and must be updated with evidence from real assignments.
Availability is tracked in the owner-editable register because some CLIs give
no reset time. Gemini CLI was rejected; the Gemini API free tier is wanted
instead and awaits the owner's key.

**Tests:** None. This decision changes process, not product behaviour.

---

## D007. Run CI Only for Releases and Use Development Versions

**Context:** Every push started a GitHub Actions run that repeated the local gate,
and following those runs cost agent tokens. The packages also declared version
`0.1.0`, as if it were already released.

**Decision:** Tests run locally during development and on GitHub only for releases.
`.github/workflows/ci.yml` runs on `v*` tags and by manual start (`workflow_dispatch`), not on pushes or pull requests.
All three packages stay at `0.1.0.dev0` until the owner releases 0.1.0.

**Alternatives rejected:** The literal `0.1.0-SNAPSHOT`, because it is not a valid
Python version and the package would not build.

**Consequences and limits:** Between releases nothing checks Python 3.13 or a clean
environment automatically, so a problem there appears only at release time. Start
the workflow by hand after a risky dependency or packaging change.

**Tests:** The package builds and reports `0.1.0.dev0`.

---

## D008. Reference the General Instructions from a Separate Repository

**Context:** The three FBF repositories each kept an identical copy of the general
instructions. Every change had to be made three times, and other projects or
computers could not reuse them.

**Decision:** `WORKFLOW.md`, `TEMPLATES.md`, and `AGENT_CLIS.md` live only in the
private repository `Raikuro/superagente-web`, cloned next to this one.
[`AGENTS.md`](../AGENTS.md) references it and keeps the rules specific to this
repository. This supersedes the shared-copy rule in D005 and D006; the rest of
both decisions stands. References to `docs/WORKFLOW.md`, `docs/TEMPLATES.md`, and
`docs/AGENT_CLIS.md` in earlier decisions now mean the files there.

**Alternatives rejected:** A Git submodule, because it adds a pinned commit to
update in every repository and breaks public clones. Moving `.claude/agents/` and
`tools/` too, because Claude Code reads agents from the project and the quality
gate must work in a public clone.

**Consequences and limits:** Reading a file costs the same tokens wherever it is,
and work across repositories now reads one copy instead of three. Public
contributors cannot see the general instructions, so `AGENTS.md` must be enough on
its own. The reference is not pinned: a change there applies to every project at
once.

**Tests:** None. This decision changes process, not product behaviour.
