"""Bytecode representation and disassembler for the Tiny VM.

An instruction is an ``(opcode, arg)`` pair. ``arg`` is ``None`` for
instructions that take no operand. A compiled program is a tuple of
:class:`Code` objects — one per function, with ``<main>`` first.
"""

from dataclasses import dataclass

# Opcodes (kept as plain strings so disassembly needs no mapping table).
LOAD_CONST = "LOAD_CONST"      # arg: index into the constant pool
LOAD_LOCAL = "LOAD_LOCAL"      # arg: local slot
STORE_LOCAL = "STORE_LOCAL"    # arg: local slot
LOAD_GLOBAL = "LOAD_GLOBAL"    # arg: global slot
STORE_GLOBAL = "STORE_GLOBAL"  # arg: global slot
POP = "POP"
ADD = "ADD"
SUB = "SUB"
MUL = "MUL"
DIV = "DIV"
MOD = "MOD"
NEG = "NEG"
NOT = "NOT"
EQ = "EQ"
NE = "NE"
LT = "LT"
LE = "LE"
GT = "GT"
GE = "GE"
JUMP = "JUMP"                      # arg: target instruction index
JUMP_IF_FALSE = "JUMP_IF_FALSE"    # arg: target; pops the condition
JUMP_IF_TRUE = "JUMP_IF_TRUE"      # arg: target; pops the condition
CALL = "CALL"                      # arg: (function index, argument count)
RETURN = "RETURN"
PRINT = "PRINT"
HALT = "HALT"

BINOP_TO_OPCODE = {
    "+": ADD,
    "-": SUB,
    "*": MUL,
    "/": DIV,
    "%": MOD,
    "==": EQ,
    "!=": NE,
    "<": LT,
    "<=": LE,
    ">": GT,
    ">=": GE,
}


@dataclass(frozen=True)
class Code:
    """One compiled function (or ``<main>``)."""

    name: str
    params: tuple          # parameter names, in order
    constants: tuple       # int/bool literal pool
    local_names: tuple     # slot index -> variable name (for disassembly)
    instructions: tuple    # tuple[(opcode, arg), ...]


@dataclass(frozen=True)
class CompiledProgram:
    """A whole compiled program: functions plus the global name table."""

    functions: tuple   # tuple[Code, ...]; functions[0] is <main>
    global_names: tuple  # global slot index -> variable name

    def function_index(self, name: str) -> int:
        for i, code in enumerate(self.functions):
            if code.name == name:
                return i
        raise KeyError(name)


def _format_arg(code: Code, program: CompiledProgram, opcode: str, arg) -> str:
    if arg is None:
        return ""
    if opcode == LOAD_CONST:
        return f"{arg} ({code.constants[arg]!r})"
    if opcode in (LOAD_LOCAL, STORE_LOCAL):
        name = code.local_names[arg] if arg < len(code.local_names) else "?"
        return f"{arg} ({name})"
    if opcode in (LOAD_GLOBAL, STORE_GLOBAL):
        name = program.global_names[arg] if arg < len(program.global_names) else "?"
        return f"{arg} ({name})"
    if opcode == CALL:
        func_idx, argc = arg
        return f"{program.functions[func_idx].name} argc={argc}"
    return str(arg)


def disassemble(program: CompiledProgram) -> str:
    """Render *program* as human-readable bytecode text."""
    lines: list[str] = []
    for code in program.functions:
        params = ", ".join(code.params)
        lines.append(f"== {code.name}({params}) ==")
        lines.append(f"   constants: {list(code.constants)!r}")
        lines.append(f"   locals: {list(code.local_names)!r}")
        for offset, (opcode, arg) in enumerate(code.instructions):
            suffix = _format_arg(code, program, opcode, arg)
            lines.append(f"   {offset:4d}  {opcode:<14} {suffix}".rstrip())
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
