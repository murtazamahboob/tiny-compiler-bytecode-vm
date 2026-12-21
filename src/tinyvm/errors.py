"""Error types for the Tiny compiler and VM.

Every error raised while lexing, parsing or compiling carries the
source position (line and column, both 1-based) that caused it, so a
malformed program points at the exact character that is wrong.
Runtime errors carry the name of the function that was executing.
"""


class TinyError(Exception):
    """Base class for all Tiny errors."""


class CompileError(TinyError):
    """Raised by the lexer, parser or compiler for a bad program."""

    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(f"{line}:{column}: {message}")
        self.message = message
        self.line = line
        self.column = column


class TinyRuntimeError(TinyError):
    """Raised while a program runs (division by zero, type error, ...)."""


class StepLimitError(TinyRuntimeError):
    """Raised when a program exceeds its step budget.

    Both engines (the bytecode VM and the tree-walking interpreter)
    count steps and raise this instead of hanging on an infinite loop.
    """


class CallDepthError(TinyRuntimeError):
    """Raised when function calls nest deeper than the allowed depth."""
