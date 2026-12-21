"""Stack-machine bytecode VM for the Tiny language, from scratch.

Each call frame has its own operand stack and local slots; frames
live on an explicit list, so Tiny recursion never touches Python's
call stack. Execution is bounded two ways: a step limit (one step =
one executed instruction) and a maximum call depth — an infinite
loop or runaway recursion raises a clean error instead of hanging.
"""

from dataclasses import dataclass, field

from . import bytecode as bc
from .errors import CallDepthError, StepLimitError, TinyRuntimeError
from .semantics import apply_binary, format_value, require_bool, require_int

DEFAULT_STEP_LIMIT = 1_000_000
DEFAULT_MAX_DEPTH = 1_000

_OPCODE_TO_SYMBOL = {
    bc.ADD: "+",
    bc.SUB: "-",
    bc.MUL: "*",
    bc.DIV: "/",
    bc.MOD: "%",
    bc.EQ: "==",
    bc.NE: "!=",
    bc.LT: "<",
    bc.LE: "<=",
    bc.GT: ">",
    bc.GE: ">=",
}


@dataclass
class _Frame:
    code: bc.Code
    ip: int = 0
    stack: list = field(default_factory=list)
    locals: list = field(default_factory=list)


@dataclass(frozen=True)
class RunResult:
    output: tuple  # tuple[str, ...] — one entry per print statement
    steps: int     # instructions executed


class VM:
    """Executes a :class:`bc.CompiledProgram`."""

    def __init__(
        self,
        program: bc.CompiledProgram,
        step_limit: int = DEFAULT_STEP_LIMIT,
        max_depth: int = DEFAULT_MAX_DEPTH,
    ) -> None:
        self._program = program
        self._step_limit = step_limit
        self._max_depth = max_depth
        self._globals: list = [0] * len(program.global_names)
        self._output: list[str] = []
        self._steps = 0

    def run(self) -> RunResult:
        main = self._program.functions[0]
        frames: list[_Frame] = [self._new_frame(main, [])]
        while frames:
            frame = frames[-1]
            if frame.ip >= len(frame.code.instructions):
                raise TinyRuntimeError(f"ran off the end of {frame.code.name!r} without RETURN/HALT")
            opcode, arg = frame.code.instructions[frame.ip]
            frame.ip += 1
            self._steps += 1
            if self._steps > self._step_limit:
                raise StepLimitError(
                    f"step limit of {self._step_limit} exceeded in {frame.code.name!r} "
                    "(possible infinite loop)"
                )
            self._execute(frames, frame, opcode, arg)
        return RunResult(output=tuple(self._output), steps=self._steps)

    def _new_frame(self, code: bc.Code, args: list) -> _Frame:
        locals_ = [0] * max(len(code.local_names), len(args))
        for i, value in enumerate(args):
            locals_[i] = value
        return _Frame(code=code, locals=locals_)

    def _execute(self, frames: list, frame: _Frame, opcode: str, arg) -> None:
        stack = frame.stack
        if opcode == bc.LOAD_CONST:
            stack.append(frame.code.constants[arg])
        elif opcode == bc.LOAD_LOCAL:
            stack.append(frame.locals[arg])
        elif opcode == bc.STORE_LOCAL:
            frame.locals[arg] = stack.pop()
        elif opcode == bc.LOAD_GLOBAL:
            stack.append(self._globals[arg])
        elif opcode == bc.STORE_GLOBAL:
            self._globals[arg] = stack.pop()
        elif opcode == bc.POP:
            stack.pop()
        elif opcode in _OPCODE_TO_SYMBOL:
            right = stack.pop()
            left = stack.pop()
            stack.append(apply_binary(_OPCODE_TO_SYMBOL[opcode], left, right))
        elif opcode == bc.NEG:
            stack.append(-require_int(stack.pop(), "operand of unary '-'"))
        elif opcode == bc.NOT:
            stack.append(not require_bool(stack.pop(), "operand of '!'"))
        elif opcode == bc.JUMP:
            frame.ip = arg
        elif opcode == bc.JUMP_IF_FALSE:
            if not require_bool(stack.pop(), "condition"):
                frame.ip = arg
        elif opcode == bc.JUMP_IF_TRUE:
            if require_bool(stack.pop(), "condition"):
                frame.ip = arg
        elif opcode == bc.CALL:
            func_idx, argc = arg
            if len(frames) >= self._max_depth:
                raise CallDepthError(f"maximum call depth of {self._max_depth} exceeded")
            args = stack[len(stack) - argc :] if argc else []
            if argc:
                del stack[len(stack) - argc :]
            frames.append(self._new_frame(self._program.functions[func_idx], list(args)))
        elif opcode == bc.RETURN:
            value = stack.pop() if stack else 0
            frames.pop()
            if frames:
                frames[-1].stack.append(value)
        elif opcode == bc.PRINT:
            self._output.append(format_value(stack.pop()))
        elif opcode == bc.HALT:
            frames.clear()
        else:  # pragma: no cover - compiler only emits known opcodes
            raise TinyRuntimeError(f"unknown opcode {opcode!r}")


def run_compiled(
    program: bc.CompiledProgram,
    step_limit: int = DEFAULT_STEP_LIMIT,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> RunResult:
    """Run a compiled program on the VM and return its output."""
    return VM(program, step_limit=step_limit, max_depth=max_depth).run()
