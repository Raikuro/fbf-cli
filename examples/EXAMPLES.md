# Examples

Studies to run from the repository root. Each file explains its own configuration.

The CLI has no built-in dataset. Point `--data-dir` at a dataset directory, such as the
ERN data in a sibling `fbf-core` checkout. The format is in `fbf-core/DATASETS.md`.

```bash
DATA=../fbf-core/data/inputs/ern
```

| Study | Shows |
|---|---|
| [`basic_minimal.yaml`](studies/basic_minimal.yaml) | one allocation and one withdrawal rate |
| [`sweep_equity_allocation.yaml`](studies/sweep_equity_allocation.yaml) | a sweep over equity allocations |
| [`multi_policy.yaml`](studies/multi_policy.yaml) | several allocations to compare |
| [`optimize_swr.yaml`](studies/optimize_swr.yaml) | the search for the safe withdrawal rate |
| [`ern_grid.yaml`](studies/ern_grid.yaml) | the full ERN grid, more than 300,000 units |

## Commands

```bash
# Check a definition
sim-retire --data-dir "$DATA" validate examples/studies/basic_minimal.yaml

# Show the plan without executing it
sim-retire --data-dir "$DATA" run --dry-run examples/studies/basic_minimal.yaml

# Execute it
sim-retire --data-dir "$DATA" run examples/studies/basic_minimal.yaml

# Compare all configurations
sim-retire --data-dir "$DATA" compare examples/studies/multi_policy.yaml

# Find the safe withdrawal rate
sim-retire --data-dir "$DATA" optimize examples/studies/optimize_swr.yaml

# Check a configuration file
sim-retire config validate --file examples/configs/config.yaml
```

Results are stored in `~/.sim-retire/studies.db`. Use `sim-retire list` to see them.

## Known defects

- [`compare` shows the same metrics for every strategy](../improvements/004-compare-identical-metrics.md).
- [`run` rejects `ern_grid.yaml`](../improvements/005-run-ern-grid-manifest.md); only
  `validate` works on it.
- [Most configuration values have no effect](../improvements/007-ignored-settings.md).
