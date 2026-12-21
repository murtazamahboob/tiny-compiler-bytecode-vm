"""AST node definitions for the Tiny language.

Nodes are frozen dataclasses. Every node carries the source position
(``line`` / ``column``, 1-based) of the token that started it, which
the compiler uses for span-accurate error messages.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    line: int
    column: int


# --- expressions -----------------------------------------------------


@dataclass(frozen=True)
class IntLit(Node):
    value: int


@dataclass(frozen=True)
class BoolLit(Node):
    value: bool


@dataclass(frozen=True)
class Var(Node):
    name: str


@dataclass(frozen=True)
class Unary(Node):
    op: str  # "-" or "!"
    operand: Node


@dataclass(frozen=True)
class Binary(Node):
    op: str  # + - * / % == != < <= > >= && ||
    left: Node
    right: Node


@dataclass(frozen=True)
class Call(Node):
    name: str
    args: tuple


# --- statements ------------------------------------------------------


@dataclass(frozen=True)
class Let(Node):
    name: str
    value: Node


@dataclass(frozen=True)
class Assign(Node):
    name: str
    value: Node


@dataclass(frozen=True)
class Print(Node):
    value: Node


@dataclass(frozen=True)
class If(Node):
    condition: Node
    then_block: tuple
    else_block: tuple  # empty when there is no else branch


@dataclass(frozen=True)
class While(Node):
    condition: Node
    body: tuple


@dataclass(frozen=True)
class Return(Node):
    value: Node


@dataclass(frozen=True)
class ExprStmt(Node):
    value: Node


# --- top level -------------------------------------------------------


@dataclass(frozen=True)
class FuncDef(Node):
    name: str
    params: tuple  # tuple[str, ...]
    body: tuple  # tuple of statements


@dataclass(frozen=True)
class Program(Node):
    functions: tuple  # tuple[FuncDef, ...]
    statements: tuple  # top-level statements, run as "<main>"
