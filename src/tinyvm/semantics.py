"""Shared value semantics for both Tiny engines.

The bytecode VM and the tree-walking interpreter must agree exactly,
so every operation that could differ (integer division rounding,
type strictness, value formatting) lives here once and is used by
both.

Tiny has two value types: integers and booleans. They are distinct —
a boolean is never accepted where an integer is required, even though
Python's ``bool`` subclasses ``int``.
"""

from .errors import TinyRuntimeError


def is_int(value) -> bool:
    return type(value) is int


def is_bool(value) -> bool:
    return type(value) is bool


def type_name(value) -> str:
    if is_bool(value):
        return "bool"
    if is_int(value):
        return "int"
    return type(value).__name__


def require_int(value, what: str) -> int:
    if not is_int(value):
        raise TinyRuntimeError(f"{what} needs an int, got {type_name(value)}")
    return value


def require_bool(value, what: str) -> bool:
    if not is_bool(value):
        raise TinyRuntimeError(f"{what} needs a bool, got {type_name(value)}")
    return value


def trunc_div(a: int, b: int) -> int:
    """Integer division truncating toward zero (C-style)."""
    if b == 0:
        raise TinyRuntimeError("division by zero")
    quotient = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        quotient = -quotient
    return quotient


def trunc_mod(a: int, b: int) -> int:
    """Remainder matching :func:`trunc_div`: ``a == trunc_div(a,b)*b + trunc_mod(a,b)``."""
    if b == 0:
        raise TinyRuntimeError("modulo by zero")
    return a - trunc_div(a, b) * b


def apply_binary(op: str, left, right):
    """Evaluate a non-short-circuit binary operator."""
    if op in ("+", "-", "*", "/", "%", "<", "<=", ">", ">="):
        a = require_int(left, f"left operand of {op!r}")
        b = require_int(right, f"right operand of {op!r}")
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            return trunc_div(a, b)
        if op == "%":
            return trunc_mod(a, b)
        if op == "<":
            return a < b
        if op == "<=":
            return a <= b
        if op == ">":
            return a > b
        return a >= b
    if op in ("==", "!="):
        if type(left) is not type(right):
            raise TinyRuntimeError(
                f"cannot compare {type_name(left)} with {type_name(right)} using {op!r}"
            )
        return (left == right) if op == "==" else (left != right)
    raise AssertionError(f"unknown operator {op!r}")


def format_value(value) -> str:
    """How ``print`` renders a value: ``true``/``false`` or decimal int."""
    if is_bool(value):
        return "true" if value else "false"
    return str(value)
