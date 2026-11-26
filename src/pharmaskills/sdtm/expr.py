# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Restricted expression language for the ``expr`` DSL operation.

Parsed with ``ast`` and interpreted by a whitelist walker. There is no ``eval``, no attribute
access, no subscripts, no comprehension, no lambda, no imports and no I/O. Supported:

* literals (numbers, strings, True, False, None)
* names (columns or previously derived variables); a missing/null name is ``None``
* arithmetic ``+ - * / // % **`` (None propagates), unary minus and ``not``
* comparisons, ``and`` / ``or``, ``x if cond else y``
* whitelisted functions (see ``FUNCTIONS``)
"""

from __future__ import annotations

import ast
import math
import operator
from collections.abc import Callable, Mapping
from typing import Any

from pharmaskills.sdtm import dates

MAX_EXPR_LENGTH = 500
MAX_NODES = 200


class ExprError(ValueError):
    """The expression is syntactically invalid or uses a forbidden construct."""


def _none_safe(fn: Callable[..., Any]) -> Callable[..., Any]:
    def wrapper(*args: Any) -> Any:
        if any(a is None for a in args):
            return None
        return fn(*args)

    return wrapper


def _substr(s: Any, start: Any, length: Any = None) -> Any:
    text = str(s)
    i = int(start)
    return text[i:] if length is None else text[i : i + int(length)]


def _coalesce(*args: Any) -> Any:
    for a in args:
        if a is not None and a != "":
            return a
    return None


def _isnull(x: Any) -> bool:
    return x is None or x == ""


def _to_num(x: Any) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


FUNCTIONS: dict[str, Callable[..., Any]] = {
    "floor": _none_safe(math.floor),
    "ceil": _none_safe(math.ceil),
    "round": _none_safe(lambda x, n=0: round(float(x), int(n))),
    "abs": _none_safe(abs),
    "min": _none_safe(min),
    "max": _none_safe(max),
    "upper": _none_safe(lambda s: str(s).upper()),
    "lower": _none_safe(lambda s: str(s).lower()),
    "trim": _none_safe(lambda s: str(s).strip()),
    "len": _none_safe(lambda s: len(str(s))),
    "substr": _none_safe(_substr),
    "concat": lambda *a: "".join("" if x is None else str(x) for x in a),
    "coalesce": _coalesce,
    "isnull": _isnull,
    "num": _to_num,
    "str": _none_safe(str),
    "fmt": _none_safe(lambda x: f"{float(x):.6g}"),
    "years_between": _none_safe(dates.years_between),
    "days_between": _none_safe(dates.days_between),
    "study_day": _none_safe(dates.study_day),
}

_BINOPS: dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_CMPOPS: dict[type, Callable[[Any, Any], bool]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


class Expression:
    """A parsed, validated expression that can be evaluated against a variable mapping."""

    def __init__(self, source: str) -> None:
        if len(source) > MAX_EXPR_LENGTH:
            raise ExprError(f"expression longer than {MAX_EXPR_LENGTH} characters")
        try:
            tree = ast.parse(source.strip(), mode="eval")
        except SyntaxError as exc:
            raise ExprError(f"syntax error: {exc.msg}") from exc
        self.source = source
        self._root = tree.body
        self.names: set[str] = set()
        self._validate(tree)

    def _validate(self, tree: ast.AST) -> None:
        count = 0
        for node in ast.walk(tree):
            count += 1
            if count > MAX_NODES:
                raise ExprError("expression too complex")
            if isinstance(node, ast.Expression | ast.Load):
                continue
            if isinstance(node, ast.Constant):
                if not isinstance(node.value, int | float | str | bool | type(None)):
                    raise ExprError("unsupported literal")
            elif isinstance(node, ast.Name):
                self.names.add(node.id)
            elif isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
                continue
            elif isinstance(node, ast.operator):
                if type(node) not in _BINOPS:
                    raise ExprError(f"operator {type(node).__name__} is not allowed")
            elif isinstance(node, ast.UnaryOp):
                if not isinstance(node.op, ast.USub | ast.UAdd | ast.Not):
                    raise ExprError("unary operator not allowed")
            elif isinstance(node, ast.USub | ast.UAdd | ast.Not | ast.BoolOp | ast.And | ast.Or):
                continue
            elif isinstance(node, ast.Compare):
                if any(type(op) not in _CMPOPS for op in node.ops):
                    raise ExprError("comparison operator not allowed")
            elif isinstance(node, ast.cmpop):
                if type(node) not in _CMPOPS:
                    raise ExprError("comparison operator not allowed")
            elif isinstance(node, ast.IfExp):
                continue
            elif isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
                    raise ExprError("only whitelisted functions may be called")
                if node.keywords:
                    raise ExprError("keyword arguments are not allowed")
            else:
                raise ExprError(f"{type(node).__name__} is not allowed in expressions")
        # function names are not variables
        self.names -= set(FUNCTIONS)

    def evaluate(self, variables: Mapping[str, Any]) -> Any:
        return self._eval(self._root, variables)

    def _eval(self, node: ast.AST, env: Mapping[str, Any]) -> Any:
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return env.get(node.id)
        if isinstance(node, ast.UnaryOp):
            val = self._eval(node.operand, env)
            if isinstance(node.op, ast.Not):
                return None if val is None else (not val)
            if val is None:
                return None
            return -val if isinstance(node.op, ast.USub) else +val
        if isinstance(node, ast.BinOp):
            left, right = self._eval(node.left, env), self._eval(node.right, env)
            if left is None or right is None:
                return None
            if isinstance(node.op, ast.Add) and (isinstance(left, str) or isinstance(right, str)):
                return f"{left}{right}"
            if isinstance(left, str) or isinstance(right, str):
                return None  # no string repetition or other string arithmetic (memory abuse)
            if isinstance(node.op, ast.Pow) and abs(right) > 64:
                return None
            try:
                return _BINOPS[type(node.op)](left, right)
            except (ZeroDivisionError, TypeError, OverflowError, ValueError):
                return None
        if isinstance(node, ast.BoolOp):
            vals = [self._eval(v, env) for v in node.values]
            if isinstance(node.op, ast.And):
                return all(bool(v) for v in vals)
            return any(bool(v) for v in vals)
        if isinstance(node, ast.Compare):
            left = self._eval(node.left, env)
            for op, comp in zip(node.ops, node.comparators, strict=True):
                right = self._eval(comp, env)
                if left is None or right is None:
                    if isinstance(op, ast.Eq | ast.NotEq):
                        ok = _CMPOPS[type(op)](left, right)
                    else:
                        return None
                else:
                    try:
                        ok = _CMPOPS[type(op)](left, right)
                    except TypeError:
                        return None
                if not ok:
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            cond = self._eval(node.test, env)
            return self._eval(node.body if cond else node.orelse, env)
        if isinstance(node, ast.Call):
            assert isinstance(node.func, ast.Name)
            args = [self._eval(a, env) for a in node.args]
            try:
                return FUNCTIONS[node.func.id](*args)
            except (ValueError, TypeError, OverflowError):
                return None
        raise ExprError(f"cannot evaluate {type(node).__name__}")  # pragma: no cover


def parse_expression(source: str) -> Expression:
    return Expression(source)
