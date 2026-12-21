"""Tiny Compiler & Bytecode VM — a tiny language, compiled and run from scratch.

Public API:
- ``parse(source)`` — lex + parse to an AST
- ``compile_source(source)`` — parse + compile to bytecode
- ``run_compiled(program)`` — execute bytecode on the VM
- ``interpret(program)`` — execute the AST on the tree-walking oracle
- ``disassemble(program)`` — human-readable bytecode text
"""

from .bytecode import CompiledProgram, disassemble
from .compiler import compile_program, compile_source
from .errors import CallDepthError, CompileError, StepLimitError, TinyError, TinyRuntimeError
from .interpreter import interpret
from .lexer import tokenize
from .parser import parse
from .programs import PROGRAMS
from .vm import run_compiled

__all__ = [
    "PROGRAMS",
    "CallDepthError",
    "CompileError",
    "CompiledProgram",
    "StepLimitError",
    "TinyError",
    "TinyRuntimeError",
    "compile_program",
    "compile_source",
    "disassemble",
    "interpret",
    "parse",
    "run_compiled",
    "tokenize",
]
