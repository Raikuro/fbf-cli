"""Architectural boundary contract tests for fbf-cli.

Regression protection for the Phase 2 repository-independence audit
(closure item 2.9): production code may only use the approved Core package
boundary (Tier 1 / Tier 2); test code may additionally use an explicit,
documented allow-list of Core Tier-3 internals (never in production); and no
machine-specific or sibling-repository path may be assumed anywhere.
"""

import ast
import os
from pathlib import Path

import fbf.cli

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC_DIR = _REPO_ROOT / "src"
_TESTS_DIR = _REPO_ROOT / "tests"

# Tier 1 / Tier 2 Core modules (the approved production boundary, per
# fbf-core AGENTS.md "Public API Tiers").
_TIER12_CORE_MODULES = {
    "fbf.core",
    "fbf.core.domain",
    "fbf.core.domain.model",
    "fbf.core.domain.policies",
    "fbf.core.study",
    "fbf.core.execution",
    "fbf.core.optimization",
    "fbf.core.persistence",
}

# Documented, intentional test-level use of Core Tier-3 internals.
#
# Constraint: these modules may be imported by CLI *tests* only. They are
# never used by CLI production code (enforced by
# test_cli_only_imports_public_core_api).  Each entry is a deliberate test
# fixture/contract dependency, not an accidental boundary breach.
_ALLOWED_TEST_TIER3_MODULES = {
    # Concrete domain value objects constructed by CLI test fixtures.
    "fbf.core.domain.model.allocation",
    "fbf.core.domain.model.asset",
    "fbf.core.domain.model.dataset",
    "fbf.core.domain.model.market_snapshot",
    "fbf.core.domain.model.money",
    "fbf.core.domain.model.portfolio",
    # Comparison-result types for compare/optimize output contracts.
    "fbf.core.domain.optimizer.types",
    # Concrete policy implementations for study fixtures.
    "fbf.core.domain.policies.allocation_policy",
    "fbf.core.domain.policies.decisions",
    "fbf.core.domain.policies.withdrawal_policy",
    # Simulation result/timeline construction for persistence round-trips.
    "fbf.core.execution.pipeline.simulation",
    "fbf.core.execution.pipeline.simulation_context",
    "fbf.core.execution.result",
    # Fast-path / reference-chaining strategy equivalence contracts.
    "fbf.core.execution.strategies.fast_path",
    "fbf.core.execution.strategies.parallel_executor",
    "fbf.core.execution.strategies.reference_chaining",
    # SWR optimizer internals exercised by the optimize command tests.
    "fbf.core.optimization.swr_optimizer",
    # Persistence round-trip fixtures, schema assertions, and error mapping.
    "fbf.core.persistence.studies.sqlite",
    "fbf.core.persistence.studies.sqlite.codecs",
    "fbf.core.persistence.studies.sqlite.errors",
    "fbf.core.persistence.studies.sqlite.schema",
    "fbf.core.persistence.studies.sqlite.sqlite_repository",
    # Study-internal fixtures (cohorts, experiments, parameters, plan).
    "fbf.core.study.internal.cohort.specification",
    "fbf.core.study.internal.experiment.definition",
    "fbf.core.study.internal.parameter.configuration",
    "fbf.core.study.plan",
}


def _iter_py_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py"))


def _core_imports(path: Path) -> set[str]:
    """Return every ``fbf.core*`` module referenced by imports in *path*."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names if a.name.startswith("fbf.core"))
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(
            "fbf.core"
        ):
            mods.add(node.module)
    return mods


def test_cli_only_imports_public_core_api() -> None:
    """Asserts that fbf-cli NEVER imports internal private Core modules."""
    for p in _iter_py_files(_SRC_DIR):
        for mod in _core_imports(p):
            assert mod in _TIER12_CORE_MODULES, (
                f"CLI production code imports non-public Core detail in {p}: {mod}. "
                f"Only Tier 1 / Tier 2 Core modules are allowed (see fbf-core AGENTS.md)."
            )


def test_cli_tests_use_only_approved_core_boundary() -> None:
    """Test-level Core imports must be Tier 1/2 or explicitly documented Tier-3.

    Phase 2 identified that CLI tests imported Core Tier-3 internals.  This is
    acceptable for tests only if it is explicit and constrained: every test
    import must resolve to a Tier 1/2 module or to the documented allow-list
    ``_ALLOWED_TEST_TIER3_MODULES`` above.  Anything else fails here.
    """
    for p in _iter_py_files(_TESTS_DIR):
        for mod in _core_imports(p):
            if mod in _TIER12_CORE_MODULES:
                continue
            assert mod in _ALLOWED_TEST_TIER3_MODULES, (
                f"CLI test file {p} imports Core module {mod!r} that is neither "
                f"Tier 1/2 nor in the documented test-level Tier-3 allow-list. "
                f"Add it to _ALLOWED_TEST_TIER3_MODULES only if the use is "
                f"intentional and justified, or refactor the test to the public "
                f"Core boundary."
            )


def test_cli_has_no_machine_specific_or_sibling_paths() -> None:
    """No hardcoded machine paths or sibling-repository assumptions.

    CLI source and tests must run in any installed-only environment: no
    ``/tmp``/``/home``/``/Users``/``C:\\`` absolute paths (tests use
    ``tmp_path``), and no references to sibling repository trees.  An
    installed-only deployment has none of these.
    """
    banned_fragments = ("/tmp/", "/home/", "/Users/", "C:\\")
    offenders: list[str] = []
    self_file = Path(__file__).resolve()
    for root in (_SRC_DIR, _TESTS_DIR):
        for p in _iter_py_files(root):
            if p.resolve() == self_file:
                continue
            for line_no, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if any(fragment in line for fragment in banned_fragments):
                    offenders.append(f"{p}:{line_no}: {line.strip()}")
    assert offenders == [], (
        f"Machine-specific path(s) found in CLI: {offenders}. "
        f"Tests should use tmp_path; production must never hardcode paths."
    )


def test_cli_package_symbols() -> None:
    """Validates public facade symbols exposed by fbf.cli."""
    expected_symbols = {"main", "ExitCode", "__version__"}
    actual_symbols = set(fbf.cli.__all__)
    assert expected_symbols.issubset(
        actual_symbols
    ), f"Missing facade symbols: {expected_symbols - actual_symbols}"


def test_cli_has_no_engine_imports() -> None:
    """Asserts that no legacy engine/research/infrastructure imports remain in CLI."""
    src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../src"))
    legacy_prefixes = ("engine", "research", "infrastructure")
    for root, _, files in os.walk(src_dir):
        for f in files:
            if f.endswith(".py"):
                p = os.path.join(root, f)
                with open(p, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read(), filename=p)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            assert not any(alias.name.startswith(bad) for bad in legacy_prefixes), (
                                f"Legacy import in {p}:{node.lineno}: {alias.name}"
                            )
                    elif isinstance(node, ast.ImportFrom):
                        mod = node.module or ""
                        assert not any(mod.startswith(bad) for bad in legacy_prefixes), (
                            f"Legacy import in {p}:{node.lineno}: {mod}"
                        )
