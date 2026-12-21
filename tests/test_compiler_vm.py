"""Compiler + VM tests: bytecode shape, execution, limits, errors."""

import pytest

from tinyvm import compile_source, disassemble, run_compiled
from tinyvm import bytecode as bc
from tinyvm.errors import CallDepthError, CompileError, StepLimitError, TinyRuntimeError


def run(source, **kwargs):
    return run_compiled(compile_source(source), **kwargs).output


def test_arithmetic_and_precedence():
    assert run("print 1 + 2 * 3;") == ("7",)
    assert run("print (1 + 2) * 3;") == ("9",)
    assert run("print 10 - 4 - 3;") == ("3",)  # left-associative


def test_truncating_division_and_modulo():
    assert run("print 7 / 2; print 7 % 2;") == ("3", "1")
    assert run("print -7 / 2; print -7 % 2;") == ("-3", "-1")
    assert run("print 7 / -2; print 7 % -2;") == ("-3", "1")


def test_division_by_zero_is_a_runtime_error():
    with pytest.raises(TinyRuntimeError, match="division by zero"):
        run("print 1 / 0;")
    with pytest.raises(TinyRuntimeError, match="modulo by zero"):
        run("print 1 % 0;")


def test_booleans_print_as_words():
    assert run("print true; print false; print 1 < 2;") == ("true", "false", "true")


def test_type_strictness():
    with pytest.raises(TinyRuntimeError):
        run("print true + 1;")  # bool is not an int
    with pytest.raises(TinyRuntimeError):
        run("print 1 == true;")  # cannot compare int with bool
    with pytest.raises(TinyRuntimeError):
        run("if (1) { print 1; }")  # condition must be bool


def test_short_circuit_skips_right_side():
    # The right side would divide by zero if evaluated.
    assert run("print false && (1 / 0 == 0);") == ("false",)
    assert run("print true || (1 / 0 == 0);") == ("true",)


def test_if_else_and_while():
    source = """
    let x = 0;
    let i = 0;
    while (i < 5) { x = x + i; i = i + 1; }
    if (x == 10) { print 1; } else { print 0; }
    print x;
    """
    assert run(source) == ("1", "10")


def test_block_scoping_and_shadowing():
    source = """
    let x = 1;
    if (true) { let x = 2; print x; }
    print x;
    """
    assert run(source) == ("2", "1")


def test_assignment_writes_nearest_enclosing():
    source = """
    fn f() {
      let total = 0;
      let i = 0;
      while (i < 3) { total = total + 2; i = i + 1; }
      return total;
    }
    print f();
    """
    assert run(source) == ("6",)


def test_globals_are_shared_with_functions():
    source = """
    let counter = 0;
    fn bump() { counter = counter + 1; return counter; }
    print bump();
    print bump();
    print counter;
    """
    assert run(source) == ("1", "2", "2")


def test_recursion_and_implicit_return():
    source = """
    fn count_down(n) {
      if (n > 0) { return count_down(n - 1); }
    }
    print count_down(50);
    """
    assert run(source) == ("0",)  # falls off the end -> 0


def test_step_limit_stops_infinite_loop():
    with pytest.raises(StepLimitError):
        run("while (true) { let x = 1; }", step_limit=5000)


def test_call_depth_limit():
    source = "fn f(n) { return f(n + 1); } print f(0);"
    with pytest.raises(CallDepthError):
        run(source, max_depth=50)


def test_compile_time_errors_have_spans():
    cases = [
        ("print missing;", "undefined variable"),
        ("print nope(1);", "undefined function"),
        ("fn f(a) { return a; } print f(1, 2);", "takes 1 argument"),
        ("let x = 1; let x = 2;", "already declared"),
        ("y = 3;", "undeclared variable"),
        ("return 1;", "outside a function"),
        ("fn f() { return 1; } fn f() { return 2; }", "duplicate function"),
        ("fn f(a, a) { return a; }", "duplicate parameter"),
    ]
    for source, fragment in cases:
        with pytest.raises(CompileError) as excinfo:
            compile_source(source)
        assert fragment in excinfo.value.message, source
        assert excinfo.value.line >= 1 and excinfo.value.column >= 1


def test_constant_pool_deduplicates_but_keeps_bool_and_int_apart():
    program = compile_source("print 1; print 1; print true; print 2;")
    main = program.functions[0]
    assert main.constants == (1, True, 2)


def test_disassembly_round_trips_constants():
    program = compile_source("fn f(n) { return n * 3 + 1; } print f(7);")
    text = disassemble(program)
    for code in program.functions:
        for constant in code.constants:
            assert repr(constant) in text
    assert "CALL" in text and "f argc=1" in text
    assert "RETURN" in text and "HALT" in text


def test_jump_targets_are_in_range():
    program = compile_source(
        "let i = 0; while (i < 3) { if (i == 1) { print i; } i = i + 1; }"
    )
    for code in program.functions:
        for opcode, arg in code.instructions:
            if opcode in (bc.JUMP, bc.JUMP_IF_FALSE, bc.JUMP_IF_TRUE):
                assert 0 <= arg <= len(code.instructions)


def test_step_count_is_reported_and_positive():
    result = run_compiled(compile_source("print 1;"))
    assert result.steps > 0
    assert result.output == ("1",)
