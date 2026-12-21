"""Agreement tests: the VM and the tree-walking interpreter must
produce identical output (and identical failures) on every program.
"""

import pytest

from tinyvm import PROGRAMS, compile_source, interpret, parse, run_compiled
from tinyvm.cli import run_demo
from tinyvm.errors import StepLimitError, TinyRuntimeError


@pytest.mark.parametrize("name", sorted(PROGRAMS))
def test_bundled_programs_agree(name):
    source, expected = PROGRAMS[name]
    vm_output = run_compiled(compile_source(source)).output
    interp_output = interpret(parse(source))
    assert vm_output == expected
    assert interp_output == expected


EXTRA_PROGRAMS = [
    "print 2 + 3 * 4 - 1;",
    "let a = 5; let b = a * a; print b - a;",
    "fn sq(x) { return x * x; } print sq(9) + sq(3);",
    "let i = 0; let s = 0; while (i < 100) { s = s + i; i = i + 1; } print s;",
    "print 10 > 5 && 3 < 4 || false;",
    "print !(1 == 1);",
    "fn is_even(n) { return n % 2 == 0; } print is_even(7); print is_even(8);",
    "let x = 1; if (x == 1) { let x = 9; print x; } print x;",
    "fn ack(m, n) { if (m == 0) { return n + 1; } if (n == 0) { return ack(m - 1, 1); } return ack(m - 1, ack(m, n - 1)); } print ack(2, 3);",
    "print -5 * -2 + -1;",
    "let total = 0; fn add_to(v) { total = total + v; return total; } print add_to(3); print add_to(4);",
]


@pytest.mark.parametrize("source", EXTRA_PROGRAMS)
def test_extra_programs_agree(source):
    vm_output = run_compiled(compile_source(source)).output
    interp_output = interpret(parse(source))
    assert vm_output == interp_output


def test_both_engines_reject_division_by_zero():
    source = "print 1 / 0;"
    with pytest.raises(TinyRuntimeError):
        run_compiled(compile_source(source))
    with pytest.raises(TinyRuntimeError):
        interpret(parse(source))


def test_both_engines_stop_infinite_loops():
    source = "while (true) { let x = 1; }"
    with pytest.raises(StepLimitError):
        run_compiled(compile_source(source), step_limit=5000)
    with pytest.raises(StepLimitError):
        interpret(parse(source), step_limit=5000)


def test_demo_is_deterministic():
    assert run_demo() == run_demo()
