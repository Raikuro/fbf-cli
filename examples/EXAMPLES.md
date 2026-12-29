# Examples

Studies to run from the repository root. Each file explains its own configuration.

The CLI sends them to `fbf-api`, which must be running and has the data: see its
[README](../../fbf-api/README.md).

| Study | Shows |
|---|---|
| [`basic_minimal.yaml`](studies/basic_minimal.yaml) | one allocation and one withdrawal rate |
| [`sweep_equity_allocation.yaml`](studies/sweep_equity_allocation.yaml) | a sweep over equity allocations |
| [`multi_policy.yaml`](studies/multi_policy.yaml) | several allocations to compare |
| [`optimize_swr.yaml`](studies/optimize_swr.yaml) | the search for the safe withdrawal rate |
| [`ern_grid.yaml`](studies/ern_grid.yaml) | the full ERN grid, more than 300,000 simulations |

## Commands

`run` and `optimize` print the UUID of the run, which the other commands need.

```bash
# Check a study, and see its size and memory
fbf validate examples/studies/multi_policy.yaml

# Run it. The command ends at once
fbf run examples/studies/multi_policy.yaml

# Follow it, stop it for a while, and continue it
fbf status <uuid>
fbf pause <uuid>
fbf resume <uuid>

# When it is completed: success rates, a ranking, and a file with every simulation
fbf results <uuid>
fbf compare <uuid>
fbf export <uuid>

# The months of one configuration
fbf export <uuid> --data months --configuration 0

# Find the safe withdrawal rate
fbf optimize examples/studies/optimize_swr.yaml
fbf highest-rates <uuid> --target 0.95

# Check a configuration file
fbf config validate --file examples/configs/config.yaml
```

## Known defects

- [Only the address of the service has an effect in the configuration file](../improvements/007-ignored-settings.md).
