"""Tree-walking interpreter for the Tiny language.

This is the independent oracle for the bytecode VM: it executes the
AST directly with its own scoping and control flow, sharing only the
value semantics in :mod:`tinyvm.semantics`. If the compiler or VM
miscompiles anything, the two engines disagree — and the test suite
runs every bundled program through both.

Scoping mirrors the compiler exactly: top-level ``let`` in ``<main>``
declares a global; a ``let`` inside a block is block-local; a
function body shares its outermost scope with its parameters;
assignment writes the nearest enclosing declaration, falling back to
globals. Falling off the end of a function returns 0.
"""

from . import nodes
from .errors import CallDepthError, CompileError, StepLimitError, TinyRuntimeError
from .semantics import apply_binary, format_value, require_bool, require_int

DEFAULT_STEP_LIMIT = 1_000_000
# Python recursion is used per Tiny call, so the interpreter's depth
# cap is lower than the VM's. Programs within this depth agree.
DEFAULT_MAX_DEPTH = 200


class _ReturnSignal(Exception):
    def __init__(self, value) -> None:
        self.value = value


class _Env:
    """A lexical scope: a dict of names plus a parent link."""

    def __init__(self, parent=None) -> None:
        self.values: dict = {}
        self.parent = parent

    def declare(self, name: str, value, node) -> None:
        if name in self.values:
            raise CompileError(
                f"variable {name!r} is already declared in this scope", node.line, node.column
            )
        self.values[name] = value

    def lookup(self, name: str):
        env = self
        while env is not None:
            if name in env.values:
                return env.values[name], True
            env = env.parent
        return None, False

    def assign(self, name: str, value) -> bool:
        env = self
        while env is not None:
            if name in env.values:
                env.values[name] = value
                return True
            env = env.parent
        return False


class Interpreter:
    """Executes a parsed :class:`nodes.Program` directly."""

    def __init__(
        self,
        program: nodes.Program,
        step_limit: int = DEFAULT_STEP_LIMIT,
        max_depth: int = DEFAULT_MAX_DEPTH,
    ) -> None:
        self._program = program
        self._step_limit = step_limit
        self._max_depth = max_depth
        self._functions: dict[str, nodes.FuncDef] = {}
        for func in program.functions:
            if func.name in self._functions:
                raise CompileError(f"duplicate function {func.name!r}", func.line, func.column)
            if len(set(func.params)) != len(func.params):
                raise CompileError(
                    f"duplicate parameter name in function {func.name!r}", func.line, func.column
                )
            self._functions[func.name] = func
        self._globals = _Env()
        self._output: list[str] = []
        self._steps = 0
        self._depth = 0

    def run(self) -> tuple:
        """Run ``<main>`` and return the tuple of printed lines."""
        main_env = _Env(parent=self._globals)
        for stmt in self._program.statements:
            self._exec(stmt, main_env, top_level=True)
        return tuple(self._output)

    # -- helpers ---------------------------------------------------------

    def _step(self) -> None:
        self._steps += 1
        if self._steps > self._step_limit:
            raise StepLimitError(
                f"step limit of {self._step_limit} exceeded (possible infinite loop)"
            )

    # -- statements ---------------------------------------------------------

    def _exec_block(self, statements: tuple, env: _Env) -> None:
        child = _Env(parent=env)
        for stmt in statements:
            self._exec(stmt, child, top_level=False)

    def _exec(self, stmt, env: _Env, top_level: bool) -> None:
        self._step()
        if isinstance(stmt, nodes.Let):
            value = self._eval(stmt.value, env)
            if top_level and env.parent is self._globals:
                # A top-level let in <main> declares a global, matching
                # the compiler's STORE_GLOBAL.
                if stmt.name in self._globals.values:
                    raise CompileError(
                        f"global variable {stmt.name!r} is already declared",
                        stmt.line,
                        stmt.column,
                    )
                self._globals.values[stmt.name] = value
            else:
                env.declare(stmt.name, value, stmt)
            return
        if isinstance(stmt, nodes.Assign):
            value = self._eval(stmt.value, env)
            if not env.assign(stmt.name, value):
                raise CompileError(
                    f"assignment to undeclared variable {stmt.name!r}", stmt.line, stmt.column
                )
            return
        if isinstance(stmt, nodes.Print):
            self._output.append(format_value(self._eval(stmt.value, env)))
            return
        if isinstance(stmt, nodes.If):
            if require_bool(self._eval(stmt.condition, env), "condition"):
                self._exec_block(stmt.then_block, env)
            elif stmt.else_block:
                self._exec_block(stmt.else_block, env)
            return
        if isinstance(stmt, nodes.While):
            while require_bool(self._eval(stmt.condition, env), "condition"):
                self._step()
                self._exec_block(stmt.body, env)
            return
        if isinstance(stmt, nodes.Return):
            raise _ReturnSignal(self._eval(stmt.value, env))
        if isinstance(stmt, nodes.ExprStmt):
            self._eval(stmt.value, env)
            return
        raise AssertionError(f"unknown statement {stmt!r}")

    # -- expressions ---------------------------------------------------------

    def _eval(self, expr, env: _Env):
        self._step()
        if isinstance(expr, nodes.IntLit):
            return expr.value
        if isinstance(expr, nodes.BoolLit):
            return expr.value
        if isinstance(expr, nodes.Var):
            value, found = env.lookup(expr.name)
            if not found:
                raise CompileError(f"undefined variable {expr.name!r}", expr.line, expr.column)
            return value
        if isinstance(expr, nodes.Unary):
            operand = self._eval(expr.operand, env)
            if expr.op == "-":
                return -require_int(operand, "operand of unary '-'")
            return not require_bool(operand, "operand of '!'")
        if isinstance(expr, nodes.Binary):
            if expr.op == "&&":
                left = require_bool(self._eval(expr.left, env), "left operand of '&&'")
                if not left:
                    return False
                return require_bool(self._eval(expr.right, env), "right operand of '&&'")
            if expr.op == "||":
                left = require_bool(self._eval(expr.left, env), "left operand of '||'")
                if left:
                    return True
                return require_bool(self._eval(expr.right, env), "right operand of '||'")
            left = self._eval(expr.left, env)
            right = self._eval(expr.right, env)
            return apply_binary(expr.op, left, right)
        if isinstance(expr, nodes.Call):
            return self._call(expr, env)
        raise AssertionError(f"unknown expression {expr!r}")

    def _call(self, expr: nodes.Call, env: _Env):
        func = self._functions.get(expr.name)
        if func is None:
            raise CompileError(f"undefined function {expr.name!r}", expr.line, expr.column)
        if len(expr.args) != len(func.params):
            raise CompileError(
                f"function {expr.name!r} takes {len(func.params)} argument(s), "
                f"got {len(expr.args)}",
                expr.line,
                expr.column,
            )
        if self._depth >= self._max_depth:
            raise CallDepthError(f"maximum call depth of {self._max_depth} exceeded")
        args = [self._eval(arg, env) for arg in expr.args]
        call_env = _Env(parent=self._globals)
        for name, value in zip(func.params, args):
            call_env.values[name] = value
        self._depth += 1
        try:
            for stmt in func.body:
                self._exec(stmt, call_env, top_level=False)
        except _ReturnSignal as signal:
            return signal.value
        finally:
            self._depth -= 1
        return 0  # falling off the end returns 0, like the VM


def interpret(
    program: nodes.Program,
    step_limit: int = DEFAULT_STEP_LIMIT,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> tuple:
    """Interpret a parsed program and return its printed lines."""
    return Interpreter(program, step_limit=step_limit, max_depth=max_depth).run()
