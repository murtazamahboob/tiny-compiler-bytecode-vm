"""Hand-written lexer for the Tiny language.

Turns source text into a list of tokens. Every token carries the
1-based line and column where it starts, so later stages can report
errors with exact source spans. Supports ``//`` line comments.
"""

from dataclasses import dataclass

from .errors import CompileError

KEYWORDS = {
    "let",
    "if",
    "else",
    "while",
    "print",
    "fn",
    "return",
    "true",
    "false",
}

TWO_CHAR = {"==", "!=", "<=", ">=", "&&", "||"}
ONE_CHAR = set("+-*/%<>=(){};!,")
WHITESPACE = " \t\r\n"


@dataclass(frozen=True)
class Token:
    kind: str  # "INT", "IDENT", "EOF", a keyword, or an operator/punctuator
    text: str
    line: int
    column: int


def tokenize(source: str) -> list[Token]:
    """Lex *source* into tokens, ending with a single EOF token."""
    tokens: list[Token] = []
    i = 0
    line = 1
    column = 1
    n = len(source)

    def advance(count: int = 1) -> None:
        nonlocal i, line, column
        for _ in range(count):
            if i < n and source[i] == "\n":
                line += 1
                column = 1
            else:
                column += 1
            i += 1

    while i < n:
        ch = source[i]
        if ch in WHITESPACE:
            advance()
            continue
        if source.startswith("//", i):
            while i < n and source[i] != "\n":
                advance()
            continue

        start_line, start_column = line, column

        if ch.isdigit():
            j = i
            while j < n and source[j].isdigit():
                j += 1
            text = source[i:j]
            advance(j - i)
            tokens.append(Token("INT", text, start_line, start_column))
            continue

        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            text = source[i:j]
            advance(j - i)
            kind = text if text in KEYWORDS else "IDENT"
            tokens.append(Token(kind, text, start_line, start_column))
            continue

        two = source[i : i + 2]
        if two in TWO_CHAR:
            advance(2)
            tokens.append(Token(two, two, start_line, start_column))
            continue

        if ch in ONE_CHAR:
            advance()
            tokens.append(Token(ch, ch, start_line, start_column))
            continue

        raise CompileError(f"unexpected character {ch!r}", start_line, start_column)

    tokens.append(Token("EOF", "", line, column))
    return tokens
