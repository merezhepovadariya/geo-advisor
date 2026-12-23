"""Dependencies may only point inwards: interface/infrastructure -> application -> domain."""

import ast
from pathlib import Path

import pytest

import geo_advisor

ROOT = Path(geo_advisor.__file__).parent
STANDARD_LIBRARY_ONLY = {"collections", "dataclasses", "enum", "functools", "math", "typing"}
ALLOWED = {
    "domain": {"geo_advisor.domain"},
    "application": {"geo_advisor.domain", "geo_advisor.application"},
}


def imports_of(file: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
    return found


@pytest.mark.parametrize("layer", ALLOWED)
def test_inner_layers_know_nothing_about_outer_ones(layer):
    for file in (ROOT / layer).glob("*.py"):
        for module in imports_of(file):
            allowed = module.split(".")[0] in STANDARD_LIBRARY_ONLY or any(
                module.startswith(prefix) for prefix in ALLOWED[layer]
            )
            assert allowed, f"{file.name} must not import {module}"
