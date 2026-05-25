"""
Parse uploaded checker Python source to find the main check_* function and its parameters.
Function name must start with 'check_'; must have a card-like parameter; we detect proxy etc.
"""
import ast
from dataclasses import dataclass
from typing import Optional


# Param names that count as "card" (first positional after self in our context)
CARD_PARAM_NAMES = frozenset({"card", "cc", "cc_full", "cc_full_str", "cc_str", "cc_line"})

# Params we treat as "facilities" for display (proxy, timeout, etc.)
FACILITY_PARAM_NAMES = frozenset({"proxy", "timeout", "session", "headers"})


@dataclass
class CheckFunctionInfo:
    """Result of discovering the main check function in uploaded source."""
    name: str
    param_names: list[str]
    is_async: bool
    has_card_param: bool
    facilities: list[str]


def _get_param_names(node: ast.AST) -> list[str]:
    """Return list of parameter names (no *args/**kwargs names)."""
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return []
    names = []
    for a in node.args.args:
        if isinstance(a.arg, str):
            names.append(a.arg)
    if node.args.vararg:
        names.append(node.args.vararg.arg if isinstance(node.args.vararg, ast.arg) else "*args")
    if node.args.kwarg:
        names.append(node.args.kwarg.arg if isinstance(node.args.kwarg, ast.arg) else "**kwargs")
    return names


def discover_check_function(source: str, command_name: str) -> Optional[CheckFunctionInfo]:
    """
    Find a function whose name starts with 'check_' (prefer check_<command_name>)
    and has at least one card-like parameter. Return its name, param list, and facilities.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None

    candidates: list[tuple[ast.AST, int]] = []

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not node.name.startswith("check_"):
            continue
        params = _get_param_names(node)
        has_card = any(p in CARD_PARAM_NAMES for p in params) or (len(params) >= 1)
        if not has_card:
            continue
        is_async = isinstance(node, ast.AsyncFunctionDef)
        priority = 0 if node.name == f"check_{command_name}" else 1
        candidates.append((node, priority))

    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[1], x[0].name))
    node = candidates[0][0]
    params = _get_param_names(node)
    has_card = any(p in CARD_PARAM_NAMES for p in params) or bool(params)
    facilities = [p for p in params if p in FACILITY_PARAM_NAMES]
    return CheckFunctionInfo(
        name=node.name,
        param_names=params,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        has_card_param=has_card,
        facilities=facilities,
    )
