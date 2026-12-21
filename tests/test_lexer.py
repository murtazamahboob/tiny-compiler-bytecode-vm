"""Lexer tests: token kinds, positions, comments, bad characters."""

import pytest

from tinyvm import tokenize
from tinyvm.errors import CompileError


def kinds(source):
    return [t.kind for t in tokenize(source)]


def test_keywords_and_identifiers():
    assert kinds("let total = 42;") == ["let", "IDENT", "=", "INT", ";", "EOF"]
    assert kinds("fn f() { return true; }")[:4] == ["fn", "IDENT", "(", ")"]
    assert kinds("if else while print false") == ["if", "else", "while", "print", "false", "EOF"]


def test_two_char_operators_win_over_one_char():
    assert kinds("a == b != c <= d >= e && f || g") == [
        "IDENT", "==", "IDENT", "!=", "IDENT", "<=", "IDENT", ">=",
        "IDENT", "&&", "IDENT", "||", "IDENT", "EOF",
    ]
    assert kinds("a = b < c > d") == ["IDENT", "=", "IDENT", "<", "IDENT", ">", "IDENT", "EOF"]


def test_positions_are_1_based():
    tokens = tokenize("let x = 1;\n  print x;")
    by_text = {t.text: t for t in tokens if t.text}
    assert (by_text["let"].line, by_text["let"].column) == (1, 1)
    assert (by_text["print"].line, by_text["print"].column) == (2, 3)
    assert (by_text["1"].line, by_text["1"].column) == (1, 9)


def test_line_comments_are_skipped():
    assert kinds("let x = 1; // set x\nprint x;") == [
        "let", "IDENT", "=", "INT", ";", "print", "IDENT", ";", "EOF",
    ]


def test_underscore_identifiers():
    tokens = tokenize("let _my_var2 = 1;")
    assert tokens[1].kind == "IDENT" and tokens[1].text == "_my_var2"


def test_unexpected_character_reports_span():
    with pytest.raises(CompileError) as excinfo:
        tokenize("let x = 1;\nprint x @ 2;")
    assert excinfo.value.line == 2
    assert excinfo.value.column == 9
    assert "@" in excinfo.value.message


def test_empty_source_is_just_eof():
    assert kinds("") == ["EOF"]
    assert kinds("  \n // only a comment\n") == ["EOF"]
