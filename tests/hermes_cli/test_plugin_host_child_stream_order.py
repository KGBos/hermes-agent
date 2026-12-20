"""The plugin host child takes the protocol streams after hermes_bootstrap.

``hermes_bootstrap`` can sync a pending dependency generation and ``os.execv`` a
relaunch into the store interpreter. ``main()`` must import it before duplicating
fd 0/1 for the wire and pointing fd 1 at stderr, or the relaunched child inherits
the redirected descriptors, never answers ``hello`` and the parent sees a closed
channel (secondary-profile routes then fail with 502).
"""
from __future__ import annotations

import ast
import inspect

from hermes_cli import plugin_host_child


def _main_statements() -> list[ast.stmt]:
    source = inspect.getsource(plugin_host_child.main)
    function = ast.parse(source).body[0]
    assert isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
    return function.body


def _ordered_calls(statements: list[ast.stmt]) -> list[str]:
    names = []
    for statement in statements:
        if isinstance(statement, ast.Import):
            names.extend(alias.name for alias in statement.names)
        elif isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Call):
            func = statement.value.func
            if isinstance(func, ast.Name):
                names.append(func.id)
    return names


def test_main_imports_hermes_bootstrap_before_taking_the_protocol_streams():
    names = _ordered_calls(_main_statements())
    assert "hermes_bootstrap" in names, names
    assert "_take_protocol_streams" in names, names
    assert names.index("hermes_bootstrap") < names.index("_take_protocol_streams"), names


def test_protocol_streams_are_a_separate_statement_from_the_bootstrap_import():
    """A single ``import hermes_bootstrap; take(...)`` would defeat the ordering."""
    statements = _main_statements()
    imports = [i for i, s in enumerate(statements)
               if isinstance(s, ast.Import) and any(a.name == "hermes_bootstrap" for a in s.names)]
    takes = [i for i, s in enumerate(statements)
             if isinstance(s, ast.Assign) and isinstance(s.value, ast.Call)
             and isinstance(s.value.func, ast.Name) and s.value.func.id == "_take_protocol_streams"]
    assert len(imports) == 1 and len(takes) == 1, (imports, takes)
    assert imports[0] < takes[0], (imports, takes)
