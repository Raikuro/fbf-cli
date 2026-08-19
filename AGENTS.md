# AGENTS.md — fbf-cli Architecture Guide

This is the standalone `fbf-cli` repository.

## Layer Invariants
1. `fbf-cli` depends exclusively on the public Core API (`fbf.core`).
2. No Core internals (`fbf.core.execution.pipeline.steps`, `fbf.core.study.internal`, etc.) may be imported.
3. YAML loading is owned entirely by `fbf.cli.loaders`.
