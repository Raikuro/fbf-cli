"""RunCommand — load, execute, and persist a research study."""

from __future__ import annotations

import argparse
import contextlib
import os
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml
from fbf.core import load_canonical_dataset
from fbf.core.domain import Currency, Money
from fbf.core.execution import ExecutionStrategy
from fbf.core.persistence import (
    DuplicateStudyError,
    ExperimentIdentity,
    RepositoryError,
    SQLiteRepository,
    create_persistence_context,
)
from fbf.core.research.part3_pipeline import execute_part3_pipeline
from fbf.core.research.part3_planner import (
    Part3PlannerConfig,
    load_manifest,
    materialize_part3_plan,
)
from fbf.core.study import (
    OmyStudyConfiguration,
    StudyConfiguration,
    build_omy_study_plan,
    build_study_plan,
    load_yaml,
)

from fbf.cli.commands.base import BaseCommand, ExecutionContext
from fbf.cli.commands.config_command import load_configuration
from fbf.cli.error_handling import ExitCode

_DEFAULT_INITIAL_WEALTH = Money(Decimal("1000000"), Currency.EUR)
_DEFAULT_DB_PATH = "~/.sim-retire/studies.db"

# Historical field order for the per-cell grid output: the three ERN axes keep
# their original relative order so existing ERN cell lines stay byte-identical.
# Any additional parameter axis is appended afterwards in sorted order.
_GRID_CELL_PARAMETER_ORDER = ("equity_allocation", "withdrawal_rate", "horizon_years")

# Conservative per-unit estimate used ONLY by the dry-run preview. Measured
# reference throughput on the ERN 360-month slice is ~0.027-0.03 s/unit with a
# single worker; the constant is set higher (0.05) so the dry-run preview is an
# upper bound rather than an optimistic promise. It is deliberately separate
# from the LIVE ETA, which is computed from observed throughput as units
# actually complete (see cli.progress.ProgressDisplay).
_DRY_RUN_SECONDS_PER_UNIT = 0.05


def _mark_persistence_failed(repo: SQLiteRepository, attempt: Any, error: str) -> None:
    """Best-effort transition of an in-flight attempt to ``failed``."""
    with contextlib.suppress(Exception):
        repo.fail_execution(attempt.result_id, attempt.attempt_id, error)


def _format_duration(seconds: float) -> str:
    """Format a duration in seconds to a human-readable string."""
    if seconds < 60:
        return f"{seconds:.0f}s"
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"
    hours = minutes // 60
    minutes = minutes % 60
    return f"{hours}h {minutes}m {secs}s"


def _format_cohort_range(cohorts: Any) -> str:
    """Format the cohort date range for dry-run output."""
    start = min(c.start_date for c in cohorts)
    end = max(c.start_date for c in cohorts)
    return f"{start.year}-{end.year}"


def _estimate_execution_time(total_units: int, workers: int) -> str:
    """Estimate execution time based on unit count and worker count.

    Uses the conservative dry-run constant (an upper bound) — live execution
    reports an observed-throughput ETA instead. See ``_DRY_RUN_SECONDS_PER_UNIT``.
    """
    est_seconds = (total_units * _DRY_RUN_SECONDS_PER_UNIT) / max(workers, 1)
    return _format_duration(est_seconds)


def _resolve_workers_arg(value: str) -> int:
    """Resolve the ``--workers`` argument to an integer worker count.

    Accepts ``'max'`` (case-insensitive) for every available logical CPU, or a
    positive integer.  Raises ``ValueError`` for anything else so the CLI exits
    with a validation error instead of passing an invalid count downstream.
    """
    text = value.strip()
    if text.lower() == "max":
        return os.cpu_count() or 1
    try:
        workers = int(text)
    except ValueError:
        raise ValueError(f"--workers must be a positive integer or 'max', got {value!r}") from None
    if workers <= 0:
        raise ValueError(f"--workers must be a positive integer or 'max', got {value!r}")
    return workers


def _print_grid_per_cell_results(
    plan: Any,
    sim_results: Any,
) -> None:
    """Print one result block per parameter configuration for a grid study.

    Groups the executed per-unit statistics by the unit's ``parameter_config``
    and prints one machine-parseable block per configuration.  The per-cell
    values come from the actual execution statistics (``SimulationStatistics``),
    not from the plan or the expected oracle.

    The block layout is a stable key=value line, one per parameter
    configuration, so a future black-box E2E harness can parse it:
    ``cell: equity_allocation=1.0 withdrawal_rate=0.03 horizon_years=30
    units_run=1739 units_failed=123 success_rate=0.9293``.

    The cell key/label is derived from ALL parameter axes of the configuration
    rather than a hard-coded ERN triple, so grids with additional axes (e.g.
    ``glidepath_duration``) are aggregated per full configuration instead of
    silently merging units that differ only on the extra axis.  The three ERN
    axes keep their historical field order (``equity_allocation``,
    ``withdrawal_rate``, ``horizon_years``) so existing ERN cell lines are
    byte-identical; any additional axes are appended afterwards in sorted order.
    """
    from collections import defaultdict

    from fbf.core.study import ParameterConfiguration, ParameterScalar

    CellKey = tuple[ParameterScalar | None, ...]
    cell_units: dict[CellKey, list[Any]] = defaultdict(list)
    cell_labels: dict[CellKey, str] = {}

    def _ordered_names(config: ParameterConfiguration) -> tuple[str, ...]:
        names = config.names()
        ordered = tuple(n for n in _GRID_CELL_PARAMETER_ORDER if n in names)
        ordered += tuple(n for n in names if n not in ordered)
        return ordered

    for unit, result in zip(plan.units, sim_results, strict=True):
        config: ParameterConfiguration = unit.parameter_config
        names = _ordered_names(config)
        key: CellKey = tuple(config.get(name) for name in names)
        cell_units[key].append(result)
        if key not in cell_labels:
            parts = [f"{name}={config.get(name)}" for name in names]
            cell_labels[key] = " ".join(parts)

    print()
    print("Per-Cell Results (grid):")
    for key in cell_units:
        results = cell_units[key]
        units_run = len(results)
        units_failed = sum(1 for r in results if not r.statistics.success)
        success_rate = (units_run - units_failed) / units_run if units_run else 0.0
        print(
            f"cell: {cell_labels[key]} "
            f"units_run={units_run} units_failed={units_failed} "
            f"success_rate={success_rate:.4f}"
        )


class RunCommand(BaseCommand):
    name = "run"
    help_text = "Execute a research study"

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("study_file", type=str, help="Path to YAML experiment definition")
        parser.add_argument(
            "--output-dir",
            type=str,
            default=None,
            help="Output directory (default: ./results/, or output.default_directory from config)",
        )
        parser.add_argument(
            "--workers",
            type=str,
            default=None,
            help=(
                "Number of parallel workers; 'max' uses every available logical "
                "CPU (default: config execution.default_workers or 1)"
            ),
        )
        parser.add_argument(
            "--format",
            choices=["csv", "json", "sqlite", "all"],
            default=None,
            help="Output format (default: csv, or output.default_format from config)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate plan without executing",
        )
        parser.add_argument(
            "--resume",
            type=str,
            default=None,
            help="Resume interrupted study ID",
        )
        persist_group = parser.add_mutually_exclusive_group()
        persist_group.add_argument(
            "--persist-study",
            dest="persist_study",
            action="store_true",
            default=True,
            help="Save study, plan and results to the database (default)",
        )
        persist_group.add_argument(
            "--no-persist",
            dest="persist_study",
            action="store_false",
            help="Execute without persisting any study, plan or result data",
        )
        parser.add_argument(
            "--summary-only",
            action="store_true",
            help="Keep only aggregate statistics in memory (strip per-month "
            "timelines); cannot be combined with --persist-study",
        )
        parser.add_argument(
            "--fast-path",
            action="store_true",
            help="Use the closed-form fast path for constant-allocation + "
            "fixed-real-withdrawal studies (results validated equivalent to the "
            "reference Decimal engine)",
        )
        parser.add_argument(
            "--reference",
            action="store_true",
            help="Explicitly use the Reference executor: reproduce the "
            "canonical Reference Decimal run for each family's longest horizon "
            "and derive shorter-horizon results from it bit-exactly. This is "
            "the default exact execution mode for plans that benefit from "
            "horizon derivation; the flag documents intent and preserves existing "
            "scripts (cannot be combined with --fast-path)",
        )
        parser.add_argument(
            "--validate",
            action="store_true",
            help="Run a deterministic sample of the fast-path execution through "
            "both the fast path and the canonical Decimal reference engine and "
            "fail loudly on any divergence; requires --fast-path",
        )
        parser.add_argument(
            "--profile",
            action="store_true",
            help="Collect and print execution phase timings and statistics",
        )

    def execute(self, context: ExecutionContext, args: argparse.Namespace) -> int:
        study_path = Path(args.study_file)

        # --- 0. Resolve config-driven execution defaults (CLI > config > defaults) --
        config = load_configuration(context)
        if args.workers is not None:
            try:
                args.workers = _resolve_workers_arg(args.workers)
            except ValueError as exc:
                print(f"ERROR: {exc}")
                return ExitCode.VALIDATION_ERROR
        else:
            args.workers = int(config.execution.get("default_workers", 1))
        args.format = args.format or str(config.output.get("default_format", "csv"))
        args.output_dir = args.output_dir or str(
            config.output.get("default_directory", "./results/")
        )

        # --- 1. Parse YAML ---------------------------------------------------
        try:
            data = load_yaml(study_path)
        except FileNotFoundError:
            print("ERROR: Study file not found")
            print(f"File: {study_path}")
            print()
            print("Suggestion: Check file path and ensure it exists.")
            return ExitCode.VALIDATION_ERROR
        except (yaml.YAMLError, ValueError) as exc:
            print("ERROR: Invalid YAML in study file")
            print(f"File: {study_path}")
            if hasattr(exc, "problem_mark") and exc.problem_mark is not None:
                print(f"Line: {exc.problem_mark.line + 1}")
            print()
            return ExitCode.VALIDATION_ERROR

        # --- 2. Interpret the study configuration ----------------------------
        try:
            study_config = StudyConfiguration.from_yaml(data)
        except (ValueError, TypeError) as exc:
            print(f"ERROR: Invalid study configuration: {exc}")
            return ExitCode.VALIDATION_ERROR

        # Detect Part 3 and OMY configurations early
        is_part3 = (
            study_config.allocation_policy_type == "ConstantAllocationPolicy"
            and study_config.withdrawal_policy_type == "FixedRealWithdrawalPolicy"
            and study_config.withdrawal_policy_values is not None
            and any(float(v) == 0.035 for v in study_config.withdrawal_policy_values)
            and any(float(v) == 0.0325 for v in study_config.withdrawal_policy_values)
            and any(float(v) == 0.04 for v in study_config.withdrawal_policy_values)
        )
        is_omy = study_config.omy_contribution_amount is not None

        # --- 3. Build the unified plan ----------------------------------------
        try:
            if is_omy:
                # OMY study (Part 42): build with accumulation phase
                omy_config = OmyStudyConfiguration(
                    base_config=study_config,
                    contribution_amount=Money(study_config.omy_contribution_amount, Currency.EUR),
                    equity_weight=study_config.omy_equity_weight,
                    bond_weight=study_config.omy_bond_weight,
                    original_initial_wealth=Money(
                        study_config.omy_original_initial_wealth, Currency.EUR
                    ),
                    fv_target_fraction=study_config.final_value_target_values[0]
                    if study_config.final_value_target_values
                    else Decimal("0"),
                )
                built = build_omy_study_plan(omy_config, context.data_dir)
            elif is_part3:
                # Part 3 study: use Part 3 planner and pipeline
                planner_config = Part3PlannerConfig(
                    equity_allocations=tuple(
                        Decimal(str(v)) for v in study_config.allocation_policy_values
                    ),
                    withdrawal_rates=tuple(
                        Decimal(str(v)) for v in study_config.withdrawal_policy_values
                    ),
                    horizon_years=study_config.horizon_years,
                    final_value_targets=study_config.final_value_target_values
                    if study_config.final_value_target_values
                    else (Decimal("0"),),
                    allocation_policy_type=study_config.allocation_policy_type,
                    withdrawal_policy_type=study_config.withdrawal_policy_type,
                )
                manifest_path = Path(context.data_dir) / "cohort_manifest_part3.json"
                manifest = load_manifest(manifest_path)
                trajectory = load_canonical_dataset(manifest_path.parent)
                part3_plan = materialize_part3_plan(
                    manifest, trajectory, planner_config, _DEFAULT_INITIAL_WEALTH
                )
                built = part3_plan
            else:
                built = build_study_plan(
                    study_config, context.data_dir, _DEFAULT_INITIAL_WEALTH
                )
        except (ValueError, TypeError, OSError, RepositoryError) as exc:
            print(f"ERROR: Cannot build study plan: {exc}")
            return ExitCode.VALIDATION_ERROR

        if is_part3:
            # Part3PlanResult has different attributes
            experiment_def = built.plan.experiment_definition
            plan = built.plan
            cohorts = built.cohorts
            param_configs = built.param_configs
        else:
            experiment_def = built.experiment_definition
            plan = built.plan
            cohorts = built.cohorts
            param_configs = built.param_configs

        total_units = len(plan)
        num_cohorts = len(cohorts)
        num_param_configs = len(param_configs)
        num_alloc = 1
        num_withd = 1

        # --- 4. Dry-run: print plan summary and exit --------------------------
        if args.dry_run:
            cohort_range = _format_cohort_range(cohorts)
            est_time = _estimate_execution_time(total_units, args.workers)
            param_names = ", ".join(param_configs[0].names()) if param_configs else "none"

            version_suffix = f" (v{study_config.version})" if study_config.version else ""
            print(f"Study:          {experiment_def.name}{version_suffix}")
            print(f"Cohorts:        {num_cohorts} (monthly rolling, {cohort_range})")
            print(f"Parameters:     {num_param_configs} (sweep: {param_names})")
            print(f"Policies:       {num_alloc} allocation x {num_withd} withdrawal")
            print(f"Total Units:    {total_units:,} simulations")
            print(f"Estimated Time: ~{est_time} ({args.workers} workers)")
            print()
            print("DRY RUN — No simulations executed.")
            return ExitCode.SUCCESS

        # --- 5. Execute study ------------------------------------------------
        workers = max(args.workers, 1)

        if args.persist_study and args.summary_only:
            print("ERROR: --summary-only cannot be combined with --persist-study")
            print("       Persisted results require full per-month timelines.")
            return ExitCode.VALIDATION_ERROR

        if args.fast_path and args.persist_study:
            print("ERROR: --fast-path cannot be combined with --persist-study")
            print("       The fast path produces summary-grade results without")
            print("       per-month timelines, so persisted results would be")
            print("       silently empty. Re-run with --no-persist or --summary-only.")
            return ExitCode.VALIDATION_ERROR

        if args.validate and not args.fast_path:
            print("ERROR: --validate requires --fast-path")
            print("       --validate compares the fast path against the canonical")
            print("       Decimal reference engine, so it is meaningless without it.")
            return ExitCode.VALIDATION_ERROR

        execution_mode_flags = []
        if args.fast_path:
            execution_mode_flags.append("--fast-path")
        if args.reference:
            execution_mode_flags.append("--reference")
        if len(execution_mode_flags) > 1:
            flags_text = " and ".join(execution_mode_flags)
            print("ERROR: execution-mode flags are mutually exclusive: " + flags_text)
            print("       Request exactly one; the default is Reference.")
            return ExitCode.VALIDATION_ERROR

        if args.validate:
            from fbf.core.execution import (
                FastPathValidationError,
                run_fast_path_validation,
            )

            try:
                sampled_units, _eligible_units = run_fast_path_validation(plan)
            except FastPathValidationError as exc:
                print("ERROR: " + str(exc))
                return ExitCode.VALIDATION_ERROR
            if sampled_units == 0:
                print("Validation:     skipped (no fast-path-eligible units)")
            else:
                print(
                    f"Validation:     OK ({sampled_units} fast-path unit(s) vs Decimal reference)"
                )

        from fbf.core.execution import ExecutionProfiler, NoOpProfiler

        from fbf.cli.progress import ProgressDisplay

        profiler = ExecutionProfiler() if getattr(args, "profile", False) else NoOpProfiler()
        progress = ProgressDisplay(total_units)
        start_time = time.perf_counter()

        persistence_note: str | None = None
        persistence_warning: str | None = None
        streamed_success_count: int | None = None
        research_result: Any = None

        # Detect Part 3 for execution path
        is_part3 = (
            study_config.allocation_policy_type == "ConstantAllocationPolicy"
            and study_config.withdrawal_policy_type == "FixedRealWithdrawalPolicy"
            and study_config.withdrawal_policy_values is not None
            and any(float(v) == 0.035 for v in study_config.withdrawal_policy_values)
            and any(float(v) == 0.0325 for v in study_config.withdrawal_policy_values)
            and any(float(v) == 0.04 for v in study_config.withdrawal_policy_values)
        )

        # --- 11a. Execute ----------------------------------------------------
        # Reference is the sole reference execution strategy: every
        # reference run (no flag, or ``--reference``) routes through the
        # Reference executor.  It materializes ~0.37 MiB of timeline
        # payload per unit, so whole-plan dispatch (~110 GiB for the ERN grid)
        # must never be handed to a single executor call — it goes through the
        # memory-safe cohort-slice dispatch instead.  Non-derivable plans (no
        # derived results) run through the same dispatch: each unit is evaluated
        # through the canonical Decimal engine inside the executor, so there is
        # no separate reference path.
        if is_part3:
            # Part 3 uses its own pipeline with CAPE regime aggregation
            from fbf.core.execution import ExecutionOptions

            exec_options = ExecutionOptions(
                strategy=ExecutionStrategy.AUTO if args.fast_path else ExecutionStrategy.SEQUENTIAL,
                workers=workers,
                summary_only=args.summary_only,
            )
            # For Part 3, we need the original Part3PlanResult, not the BuiltStudy
            # Re-materialize the Part 3 plan
            planner_config = Part3PlannerConfig(
                equity_allocations=tuple(
                    Decimal(str(v)) for v in study_config.allocation_policy_values
                ),
                withdrawal_rates=tuple(
                    Decimal(str(v)) for v in study_config.withdrawal_policy_values
                ),
                horizon_years=study_config.horizon_years,
                final_value_targets=study_config.final_value_target_values
                if study_config.final_value_target_values
                else (Decimal("0"),),
                allocation_policy_type=study_config.allocation_policy_type,
                withdrawal_policy_type=study_config.withdrawal_policy_type,
            )
            manifest_path = Path(context.data_dir) / "cohort_manifest_part3.json"
            manifest = load_manifest(manifest_path)
            trajectory = load_canonical_dataset(manifest_path.parent)
            part3_plan = materialize_part3_plan(
                manifest, trajectory, planner_config, _DEFAULT_INITIAL_WEALTH
            )
            try:
                part3_result = execute_part3_pipeline(part3_plan, exec_options)
                research_result = part3_result.execution
            except Exception as exc:
                progress.finish()
                elapsed = time.perf_counter() - start_time
                print(f"ERROR: Execution failed after {_format_duration(elapsed)}: {exc}")
                return ExitCode.ERROR

            # Part 3 execution complete - print summary and return
            progress.finish()
            elapsed = time.perf_counter() - start_time
            sim_results = research_result.results
            success_count = sum(1 for r in sim_results if r.statistics.success)
            failure_count = len(sim_results) - success_count
            print("\u2501" * 47)
            print("Execution Complete")
            print("\u2501" * 47)
            print(f"Status:         {'SUCCESS' if failure_count == 0 else 'COMPLETED WITH ERRORS'}")
            print(f"Units Run:      {len(sim_results):,}")
            print(f"Units Failed:   {failure_count:,}")
            if args.fast_path:
                from fbf.core.execution import (
                    expected_report,
                    fast_path_unit_counts,
                    reference_month_work,
                )
                fast_units, reference_units = fast_path_unit_counts(plan)
                print(f"Fast Path:      {fast_units:,} units (closed form)")
                print(f"Reference Path: {reference_units:,} units (fallback)")
                report = expected_report(plan)
                if report.groups:
                    print(f"Horizon Groups: {report.groups:,} families")
                    print(
                        f"Longest Path:   {report.longest_path_evaluations:,} "
                        f"evaluation(s) reused for {report.derived_results:,} derived unit(s)"
                    )
                print(
                    f"Month-Work:     {report.month_work:,} months "
                    f"/ {reference_month_work(plan):,} months (reference)"
                )
            if not args.fast_path:
                from fbf.core.execution import (
                    expected_reference_report,
                    reference_month_work,
                )
                ref_report = expected_reference_report(plan)
                print(f"Reference: {ref_report.logical_units:,} units")
                if ref_report.independent_evaluations:
                    print(
                        f"Direct Evaluations: {ref_report.independent_evaluations:,} units "
                        f"(non-prefix fallback)"
                    )
                if ref_report.groups:
                    print(f"Horizon Groups: {ref_report.groups:,} families")
                    print(
                        f"Longest Path:   {ref_report.longest_path_evaluations:,} "
                        f"evaluation(s) reused for {ref_report.derived_results:,} derived unit(s)"
                    )
                print(
                    f"Month-Work:     {ref_report.month_work:,} months "
                    f"/ {reference_month_work(plan):,} months (reference)"
                )
            print(f"Execution Time: {_format_duration(elapsed)}")
            return ExitCode.SUCCESS
        elif args.fast_path:
            from fbf.core.execution import FastPathSimulationExecutor

            simulation_executor = FastPathSimulationExecutor()
            if workers == 1:
                from fbf.core.execution import (
                    sequential_execute,
                )

                research_result = sequential_execute(
                    plan,
                    simulation_executor=simulation_executor,
                    progress_callback=progress.update,
                    summary_only=args.summary_only,
                    profiler=profiler,
                )
            else:
                from fbf.core.execution import (
                    parallel_execute,
                )

                research_result = parallel_execute(
                    plan,
                    max_workers=workers,
                    simulation_executor=simulation_executor,
                    progress_callback=progress.update,
                    summary_only=args.summary_only,
                    profiler=profiler,
                )
        else:
            # Default execution path (no --fast-path, no --reference, non-Part3):
            # auto-select the backend.  With --persist-study the plan is streamed
            # in cohort-aligned slices and each slice is appended as it completes;
            # otherwise the whole plan is executed in one call.
            from fbf.core.execution import (
                ExecutionOptions,
                execute_study_plan,
                iter_execute_study_plan,
            )

            exec_options = ExecutionOptions(
                strategy=ExecutionStrategy.AUTO,
                workers=workers,
                summary_only=args.summary_only,
                materialize_timeline=args.persist_study,
            )

            persistence_repo = None
            persistence_context = None
            persistence_attempt = None
            if args.persist_study:
                try:
                    db_path = Path(_DEFAULT_DB_PATH).expanduser()
                    db_path.parent.mkdir(parents=True, exist_ok=True)
                    repo = SQLiteRepository(str(db_path))
                    ctx = create_persistence_context(context.data_dir)
                    identity = ExperimentIdentity(
                        name=experiment_def.name, revision=study_config.version or "1.0"
                    )
                    experiment_id = repo.save_experiment(identity, experiment_def, ctx)
                    plan_id = repo.save_plan(plan, experiment_id, ctx)
                    attempt = repo.begin_execution(plan_id, total_units, ctx)
                except DuplicateStudyError:
                    persistence_note = (
                        "NOTE: Experiment already exists with this name/revision; "
                        "results were not persisted (existing study retained)."
                    )
                except Exception as exc:
                    persistence_warning = str(exc)
                else:
                    persistence_repo = repo
                    persistence_context = ctx
                    persistence_attempt = attempt

            if args.persist_study:
                streamed_success_count = 0
                try:
                    for chunk in iter_execute_study_plan(built, options=exec_options):
                        if (
                            persistence_repo is not None
                            and persistence_context is not None
                            and persistence_attempt is not None
                        ):
                            try:
                                persistence_attempt = persistence_repo.append_execution_slice(
                                    persistence_attempt.result_id,
                                    persistence_attempt.attempt_id,
                                    chunk.start_index,
                                    chunk.result.results,
                                    persistence_context,
                                )
                            except Exception as exc:
                                _mark_persistence_failed(
                                    persistence_repo, persistence_attempt, str(exc)
                                )
                                persistence_warning = str(exc)
                                persistence_repo = None
                                persistence_context = None
                                persistence_attempt = None
                        streamed_success_count += sum(
                            1 for r in chunk.result.results if r.statistics.success
                        )
                        del chunk
                    if (
                        persistence_repo is not None
                        and persistence_context is not None
                        and persistence_attempt is not None
                    ):
                        try:
                            persistence_repo.complete_execution(
                                persistence_attempt.result_id,
                                persistence_attempt.attempt_id,
                                time.perf_counter() - start_time,
                            )
                        except Exception as exc:
                            _mark_persistence_failed(
                                persistence_repo, persistence_attempt, str(exc)
                            )
                            persistence_warning = str(exc)
                except Exception as exc:
                    if persistence_repo is not None and persistence_attempt is not None:
                        _mark_persistence_failed(persistence_repo, persistence_attempt, str(exc))
                    progress.finish()
                    elapsed = time.perf_counter() - start_time
                    print(f"ERROR: Execution failed after {_format_duration(elapsed)}: {exc}")
                    return ExitCode.ERROR
            else:
                try:
                    research_result = execute_study_plan(built, options=exec_options)
                except Exception as exc:
                    progress.finish()
                    elapsed = time.perf_counter() - start_time
                    print(f"ERROR: Execution failed after {_format_duration(elapsed)}: {exc}")
                    return ExitCode.ERROR


        progress.finish()
        elapsed = time.perf_counter() - start_time

        if persistence_note is not None:
            print(persistence_note)
        if persistence_warning is not None:
            print(f"WARNING: Persistence failed (execution completed): {persistence_warning}")

        # --- 13. Print completion summary ------------------------------------
        if streamed_success_count is not None:
            sim_results = ()
            success_count = streamed_success_count
        else:
            sim_results = research_result.results
            success_count = sum(1 for r in sim_results if r.statistics.success)
        failure_count = total_units - success_count

        print("\u2501" * 47)
        print("Execution Complete")
        print("\u2501" * 47)
        print(f"Status:         {'SUCCESS' if failure_count == 0 else 'COMPLETED WITH ERRORS'}")
        print(f"Units Run:      {total_units:,}")
        print(f"Units Failed:   {failure_count:,}")
        if args.fast_path:
            from fbf.core.execution import (
                expected_report,
                fast_path_unit_counts,
                reference_month_work,
            )

            fast_units, reference_units = fast_path_unit_counts(plan)
            print(f"Fast Path:      {fast_units:,} units (closed form)")
            print(f"Reference Path: {reference_units:,} units (fallback)")
            report = expected_report(plan)
            if report.groups:
                print(f"Horizon Groups: {report.groups:,} families")
                print(
                    f"Longest Path:   {report.longest_path_evaluations:,} "
                    f"evaluation(s) reused for {report.derived_results:,} derived unit(s)"
                )
            print(
                f"Month-Work:     {report.month_work:,} months "
                f"/ {reference_month_work(plan):,} months (reference)"
            )
        else:
            # Default path (AUTO backend) or --reference: use Reference report
            from fbf.core.execution import (
                expected_reference_report,
                reference_month_work,
            )

            ref_report = expected_reference_report(plan)
            print(f"Reference: {ref_report.logical_units:,} units")
            if ref_report.independent_evaluations:
                print(
                    f"Direct Evaluations: {ref_report.independent_evaluations:,} units "
                    f"(non-prefix fallback)"
                )
            if ref_report.groups:
                print(f"Horizon Groups: {ref_report.groups:,} families")
                print(
                    f"Longest Path:   {ref_report.longest_path_evaluations:,} "
                    f"evaluation(s) reused for {ref_report.derived_results:,} derived unit(s)"
                )
            print(
                f"Month-Work:     {ref_report.month_work:,} months "
                f"/ {reference_month_work(plan):,} months (reference)"
            )
        print(f"Execution Time: {_format_duration(elapsed)}")

        # --- 14. Per-cell results ---------------------------------------------
        if args.summary_only and not args.persist_study:
            _print_grid_per_cell_results(plan, sim_results)

        if getattr(args, "profile", False):
            print()
            print(profiler.get_report().format())

        return ExitCode.SUCCESS
