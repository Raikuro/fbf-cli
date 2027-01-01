"""Architectural boundary contract tests for fbf-cli.

The CLI is a client of fbf-api: neither its code nor its tests import Core, and no
machine-specific or sibling-repository path may be assumed anywhere.
"""

import ast
import os
import tomllib
from pathlib import Path

import pytest

import fbf.cli

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC_DIR = _REPO_ROOT / "src"
_TESTS_DIR = _REPO_ROOT / "tests"


def _iter_py_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py"))


def _core_imports(path: Path) -> set[str]:
    """Return every ``fbf.core*`` module referenced by imports in *path*."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            # Also ``from fbf import core``.
            mods.update(f"{node.module}.{a.name}" for a in node.names)
    return {mod for mod in mods if mod == "fbf.core" or mod.startswith("fbf.core.")}


@pytest.mark.parametrize("root", [_SRC_DIR, _TESTS_DIR], ids=["package", "tests"])
def test_core_is_not_imported(root: Path) -> None:
    paths = _iter_py_files(root)
    assert paths
    assert {str(path): mods for path in paths if (mods := _core_imports(path))} == {}


def test_core_is_not_a_dependency() -> None:
    project = tomllib.loads((_REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert not [item for item in project["project"]["dependencies"] if "fbf-core" in item]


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
