"""AST → stack-machine bytecode compiler for the Tiny language.

Features:
- constant pool per function (deduplicated, in first-use order),
- local slots with lexical block scoping (slots are reused when a
  block exits), top-level ``let`` declarations become globals,
- jump patching for ``if`` / ``while`` and short-circuit ``&&`` / ``||``,
- compile-time checks with source spans: undefined variables and
  functions, wrong argument counts, redeclaration in one scope,
  duplicate functions/parameters, ``return`` outside a function.
"""

from . import bytecode as bc
from . import nodes
from .errors import CompileError


class _FunctionCompiler:
    """Compiles one function body (or ``<main>``) to bytecode."""

    def __init__(self, compiler: "Compiler", name: str, params: tuple, is_main: bool) -> None:
        self._compiler = compiler
        self._name = name
        self._is_main = is_main
        self._instructions: list[list] = []  # [opcode, arg] mutable for patching
        self._constants: list = []
        self._constant_index: dict = {}
        self._scopes: list[dict] = [{}]  # name -> slot, innermost last
        self._next_slot = 0
        self._local_names: list[str] = []
        for param in params:
            self._declare(param, None)

    # -- emission helpers ------------------------------------------------

    def _emit(self, opcode: str, arg=None) -> int:
        self._instructions.append([opcode, arg])
        return len(self._instructions) - 1

    def _patch(self, index: int, target: int) -> None:
        self._instructions[index][1] = target

    def _here(self) -> int:
        return len(self._instructions)

    def _constant(self, value) -> int:
        # Booleans and ints must not collide in the pool (True == 1).
        key = (type(value), value)
        if key not in self._constant_index:
            self._constant_index[key] = len(self._constants)
            self._constants.append(value)
        return self._constant_index[key]

    # -- scope helpers -----------------------------------------------------

    def _declare(self, name: str, node) -> int:
        scope = self._scopes[-1]
        if name in scope:
            line = node.line if node is not None else 1
            column = node.column if node is not None else 1
            raise CompileError(f"variable {name!r} is already declared in this scope", line, column)
        slot = self._next_slot
        self._next_slot += 1
        scope[name] = slot
        while len(self._local_names) <= slot:
            self._local_names.append("")
        self._local_names[slot] = name
        return slot

    def _resolve_local(self, name: str):
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        return None

    def _push_scope(self) -> int:
        self._scopes.append({})
        return self._next_slot

    def _pop_scope(self, saved_next_slot: int) -> None:
        self._scopes.pop()
        self._next_slot = saved_next_slot

    # -- statements --------------------------------------------------------

    def compile_block(self, statements: tuple) -> None:
        saved = self._push_scope()
        for stmt in statements:
            self.compile_statement(stmt)
        self._pop_scope(saved)

    def compile_statement(self, stmt) -> None:
        if isinstance(stmt, nodes.Let):
            self.compile_expr(stmt.value)
            if self._is_main and len(self._scopes) == 1:
                slot = self._compiler.declare_global(stmt.name, stmt)
                self._emit(bc.STORE_GLOBAL, slot)
            else:
                slot = self._declare(stmt.name, stmt)
                self._emit(bc.STORE_LOCAL, slot)
            return
        if isinstance(stmt, nodes.Assign):
            self.compile_expr(stmt.value)
            slot = self._resolve_local(stmt.name)
            if slot is not None:
                self._emit(bc.STORE_LOCAL, slot)
                return
            gslot = self._compiler.global_slot(stmt.name)
            if gslot is not None:
                self._emit(bc.STORE_GLOBAL, gslot)
                return
            raise CompileError(f"assignment to undeclared variable {stmt.name!r}", stmt.line, stmt.column)
        if isinstance(stmt, nodes.Print):
            self.compile_expr(stmt.value)
            self._emit(bc.PRINT)
            return
        if isinstance(stmt, nodes.If):
            self.compile_expr(stmt.condition)
            jump_false = self._emit(bc.JUMP_IF_FALSE, None)
            self.compile_block(stmt.then_block)
            if stmt.else_block:
                jump_end = self._emit(bc.JUMP, None)
                self._patch(jump_false, self._here())
                self.compile_block(stmt.else_block)
                self._patch(jump_end, self._here())
            else:
                self._patch(jump_false, self._here())
            return
        if isinstance(stmt, nodes.While):
            loop_start = self._here()
            self.compile_expr(stmt.condition)
            jump_false = self._emit(bc.JUMP_IF_FALSE, None)
            self.compile_block(stmt.body)
            self._emit(bc.JUMP, loop_start)
            self._patch(jump_false, self._here())
            return
        if isinstance(stmt, nodes.Return):
            if self._is_main:
                raise CompileError("'return' outside a function", stmt.line, stmt.column)
            self.compile_expr(stmt.value)
            self._emit(bc.RETURN)
            return
        if isinstance(stmt, nodes.ExprStmt):
            self.compile_expr(stmt.value)
            self._emit(bc.POP)
            return
        raise AssertionError(f"unknown statement {stmt!r}")

    # -- expressions ---------------------------------------------------------

    def compile_expr(self, expr) -> None:
        if isinstance(expr, nodes.IntLit):
            self._emit(bc.LOAD_CONST, self._constant(expr.value))
            return
        if isinstance(expr, nodes.BoolLit):
            self._emit(bc.LOAD_CONST, self._constant(expr.value))
            return
        if isinstance(expr, nodes.Var):
            slot = self._resolve_local(expr.name)
            if slot is not None:
                self._emit(bc.LOAD_LOCAL, slot)
                return
            gslot = self._compiler.global_slot(expr.name)
            if gslot is not None:
                self._emit(bc.LOAD_GLOBAL, gslot)
                return
            raise CompileError(f"undefined variable {expr.name!r}", expr.line, expr.column)
        if isinstance(expr, nodes.Unary):
            self.compile_expr(expr.operand)
            self._emit(bc.NEG if expr.op == "-" else bc.NOT)
            return
        if isinstance(expr, nodes.Binary):
            if expr.op == "&&":
                self._compile_and(expr)
                return
            if expr.op == "||":
                self._compile_or(expr)
                return
            self.compile_expr(expr.left)
            self.compile_expr(expr.right)
            self._emit(bc.BINOP_TO_OPCODE[expr.op])
            return
        if isinstance(expr, nodes.Call):
            index = self._compiler.function_index(expr.name, expr)
            expected = self._compiler.function_arity(expr.name)
            if len(expr.args) != expected:
                raise CompileError(
                    f"function {expr.name!r} takes {expected} argument(s), got {len(expr.args)}",
                    expr.line,
                    expr.column,
                )
            for arg in expr.args:
                self.compile_expr(arg)
            self._emit(bc.CALL, (index, len(expr.args)))
            return
        raise AssertionError(f"unknown expression {expr!r}")

    def _compile_and(self, expr: nodes.Binary) -> None:
        # left; JUMP_IF_FALSE -> false; right; JUMP -> end; false: LOAD false; end:
        self.compile_expr(expr.left)
        jump_false = self._emit(bc.JUMP_IF_FALSE, None)
        self.compile_expr(expr.right)
        jump_end = self._emit(bc.JUMP, None)
        self._patch(jump_false, self._here())
        self._emit(bc.LOAD_CONST, self._constant(False))
        self._patch(jump_end, self._here())

    def _compile_or(self, expr: nodes.Binary) -> None:
        # left; JUMP_IF_TRUE -> true; right; JUMP -> end; true: LOAD true; end:
        self.compile_expr(expr.left)
        jump_true = self._emit(bc.JUMP_IF_TRUE, None)
        self.compile_expr(expr.right)
        jump_end = self._emit(bc.JUMP, None)
        self._patch(jump_true, self._here())
        self._emit(bc.LOAD_CONST, self._constant(True))
        self._patch(jump_end, self._here())

    def finish(self, params: tuple) -> bc.Code:
        if self._is_main:
            self._emit(bc.HALT)
        else:
            # Falling off the end of a function returns 0.
            self._emit(bc.LOAD_CONST, self._constant(0))
            self._emit(bc.RETURN)
        return bc.Code(
            name=self._name,
            params=params,
            constants=tuple(self._constants),
            local_names=tuple(self._local_names),
            instructions=tuple((op, arg) for op, arg in self._instructions),
        )


class Compiler:
    """Compiles a parsed :class:`nodes.Program` to a :class:`bc.CompiledProgram`."""

    def __init__(self, program: nodes.Program) -> None:
        self._program = program
        self._signatures: dict[str, int] = {}  # name -> arity
        self._order: list[str] = []            # function names in index order
        self._globals: dict[str, int] = {}
        self._global_names: list[str] = []
        for func in program.functions:
            if func.name in self._signatures:
                raise CompileError(f"duplicate function {func.name!r}", func.line, func.column)
            if len(set(func.params)) != len(func.params):
                raise CompileError(f"duplicate parameter name in function {func.name!r}", func.line, func.column)
            self._signatures[func.name] = len(func.params)
            self._order.append(func.name)

    # -- lookups used by _FunctionCompiler --------------------------------

    def function_index(self, name: str, node) -> int:
        if name not in self._signatures:
            raise CompileError(f"undefined function {name!r}", node.line, node.column)
        return 1 + self._order.index(name)  # <main> is index 0

    def function_arity(self, name: str) -> int:
        return self._signatures[name]

    def global_slot(self, name: str):
        return self._globals.get(name)

    def declare_global(self, name: str, node) -> int:
        if name in self._globals:
            raise CompileError(f"global variable {name!r} is already declared", node.line, node.column)
        slot = len(self._global_names)
        self._globals[name] = slot
        self._global_names.append(name)
        return slot

    # -- entry point ---------------------------------------------------------

    def compile(self) -> bc.CompiledProgram:
        main_compiler = _FunctionCompiler(self, "<main>", (), is_main=True)
        for stmt in self._program.statements:
            main_compiler.compile_statement(stmt)
        codes = [main_compiler.finish(())]
        for func in self._program.functions:
            fn_compiler = _FunctionCompiler(self, func.name, func.params, is_main=False)
            # Function body shares the outermost scope with its parameters,
            # so a top-level `let` in the body cannot redeclare a parameter.
            for stmt in func.body:
                fn_compiler.compile_statement(stmt)
            codes.append(fn_compiler.finish(func.params))
        return bc.CompiledProgram(functions=tuple(codes), global_names=tuple(self._global_names))


def compile_program(program: nodes.Program) -> bc.CompiledProgram:
    """Compile a parsed program to bytecode."""
    return Compiler(program).compile()


def compile_source(source: str) -> bc.CompiledProgram:
    """Parse and compile *source* in one step."""
    from .parser import parse

    return compile_program(parse(source))
