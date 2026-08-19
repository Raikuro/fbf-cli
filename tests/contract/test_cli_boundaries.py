"""Architectural boundary contract tests for fbf-cli."""

import ast
import os

import fbf.cli


def test_cli_only_imports_public_core_api() -> None:
    """Asserts that fbf-cli NEVER imports internal private Core modules."""
    src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../src"))

    allowed_core_modules = {
        "fbf.core",
        "fbf.core.domain",
        "fbf.core.domain.model",
        "fbf.core.domain.policies",
        "fbf.core.study",
        "fbf.core.execution",
        "fbf.core.optimization",
        "fbf.core.persistence",
    }

    for root, _, files in os.walk(src_dir):
        for f in files:
            if f.endswith(".py"):
                p = os.path.join(root, f)
                with open(p, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read(), filename=p)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name.startswith("fbf.core"):
                                assert alias.name in allowed_core_modules, (
                                    f"CLI imports non-public Core detail in {p}:{node.lineno}:"
                                    f" {alias.name}"
                                )
                    elif isinstance(node, ast.ImportFrom):
                        mod = node.module or ""
                        if mod.startswith("fbf.core"):
                            assert mod in allowed_core_modules, (
                                f"CLI imports non-public Core detail in {p}:{node.lineno}: {mod}"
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
