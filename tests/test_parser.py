"""Parser tests: precedence, statement forms, span-accurate errors."""

import pytest

from tinyvm import nodes, parse
from tinyvm.errors import CompileError


def first_expr(source):
    program = parse(source)
    stmt = program.statements[0]
    assert isinstance(stmt, nodes.Print)
    return stmt.value


def test_operator_precedence():
    expr = first_expr("print 1 + 2 * 3;")
    assert isinstance(expr, nodes.Binary) and expr.op == "+"
    assert isinstance(expr.right, nodes.Binary) and expr.right.op == "*"


def test_comparison_binds_looser_than_addition():
    expr = first_expr("print 1 + 2 < 4 == true;")
    assert expr.op == "=="
    assert expr.left.op == "<"
    assert expr.left.left.op == "+"


def test_and_binds_tighter_than_or():
    expr = first_expr("print true || false && false;")
    assert expr.op == "||"
    assert expr.right.op == "&&"


def test_parentheses_override_precedence():
    expr = first_expr("print (1 + 2) * 3;")
    assert expr.op == "*"
    assert expr.left.op == "+"


def test_unary_operators():
    expr = first_expr("print -x;")
    assert isinstance(expr, nodes.Unary) and expr.op == "-"
    expr = first_expr("print !true;")
    assert isinstance(expr, nodes.Unary) and expr.op == "!"


def test_statement_forms():
    program = parse(
        "let x = 1; x = x + 1; if (x > 0) { print x; } else { print 0; } "
        "while (x < 10) { x = x + 1; }"
    )
    kinds = [type(s).__name__ for s in program.statements]
    assert kinds == ["Let", "Assign", "If", "While"]
    assert len(program.statements[2].else_block) == 1


def test_function_definition_and_call():
    program = parse("fn add(a, b) { return a + b; } print add(1, 2);")
    assert len(program.functions) == 1
    assert program.functions[0].params == ("a", "b")
    call = program.statements[0].value
    assert isinstance(call, nodes.Call) and call.name == "add" and len(call.args) == 2


def test_missing_semicolon_reports_span():
    with pytest.raises(CompileError) as excinfo:
        parse("let x = 1\nprint x;")
    assert excinfo.value.line == 2
    assert "';'" in excinfo.value.message


def test_unterminated_block_reports_error():
    with pytest.raises(CompileError) as excinfo:
        parse("if (true) { print 1;")
    assert "unterminated block" in excinfo.value.message


def test_missing_expression_reports_error():
    with pytest.raises(CompileError):
        parse("let x = ;")


def test_call_of_non_name_is_rejected():
    with pytest.raises(CompileError) as excinfo:
        parse("print (1)(2);")
    assert "only a named function" in excinfo.value.message


def test_nodes_carry_positions():
    program = parse("\n\n  print 1;")
    stmt = program.statements[0]
    assert (stmt.line, stmt.column) == (3, 3)
