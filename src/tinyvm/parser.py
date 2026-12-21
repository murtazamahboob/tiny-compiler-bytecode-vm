"""Recursive-descent parser for the Tiny language.

Grammar (``;`` terminates simple statements)::

    program     := (funcdef | statement)*
    funcdef     := "fn" IDENT "(" [IDENT ("," IDENT)*] ")" block
    statement   := "let" IDENT "=" expr ";"
                 | IDENT "=" expr ";"
                 | "print" expr ";"
                 | "if" "(" expr ")" block ["else" block]
                 | "while" "(" expr ")" block
                 | "return" expr ";"
                 | expr ";"
    block       := "{" statement* "}"
    expr        := logic_or
    logic_or    := logic_and ("||" logic_and)*
    logic_and   := equality ("&&" equality)*
    equality    := comparison (("==" | "!=") comparison)*
    comparison  := additive (("<" | "<=" | ">" | ">=") additive)*
    additive    := multiplicative (("+" | "-") multiplicative)*
    multiplicative := unary (("*" | "/" | "%") unary)*
    unary       := ("-" | "!") unary | call
    call        := primary ["(" [expr ("," expr)*] ")"]   (IDENT callee only)
    primary     := INT | "true" | "false" | IDENT | "(" expr ")"

All parse errors raise :class:`CompileError` with the position of the
offending token.
"""

from . import nodes
from .errors import CompileError
from .lexer import Token, tokenize


class Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self._tokens = tokens
        self._pos = 0

    # -- token helpers ---------------------------------------------------

    def _peek(self) -> Token:
        return self._tokens[self._pos]

    def _peek2(self) -> Token:
        nxt = min(self._pos + 1, len(self._tokens) - 1)
        return self._tokens[nxt]

    def _advance(self) -> Token:
        tok = self._tokens[self._pos]
        if tok.kind != "EOF":
            self._pos += 1
        return tok

    def _expect(self, kind: str) -> Token:
        tok = self._peek()
        if tok.kind != kind:
            self._fail(f"expected {kind!r} but found {self._describe(tok)}", tok)
        return self._advance()

    @staticmethod
    def _describe(tok: Token) -> str:
        if tok.kind == "EOF":
            return "end of input"
        return repr(tok.text)

    @staticmethod
    def _fail(message: str, tok: Token) -> None:
        raise CompileError(message, tok.line, tok.column)

    # -- entry point -----------------------------------------------------

    def parse_program(self) -> nodes.Program:
        first = self._peek()
        functions: list[nodes.FuncDef] = []
        statements: list[nodes.Node] = []
        while self._peek().kind != "EOF":
            if self._peek().kind == "fn":
                functions.append(self._parse_funcdef())
            else:
                statements.append(self._parse_statement())
        return nodes.Program(first.line, first.column, tuple(functions), tuple(statements))

    def _parse_funcdef(self) -> nodes.FuncDef:
        fn_tok = self._expect("fn")
        name_tok = self._expect("IDENT")
        self._expect("(")
        params: list[str] = []
        if self._peek().kind != ")":
            params.append(self._expect("IDENT").text)
            while self._peek().kind == ",":
                self._advance()
                params.append(self._expect("IDENT").text)
        self._expect(")")
        body = self._parse_block()
        return nodes.FuncDef(fn_tok.line, fn_tok.column, name_tok.text, tuple(params), body)

    def _parse_block(self) -> tuple:
        self._expect("{")
        body: list[nodes.Node] = []
        while self._peek().kind != "}":
            if self._peek().kind == "EOF":
                self._fail("unterminated block: expected '}'", self._peek())
            body.append(self._parse_statement())
        self._expect("}")
        return tuple(body)

    # -- statements ------------------------------------------------------

    def _parse_statement(self) -> nodes.Node:
        tok = self._peek()
        if tok.kind == "let":
            self._advance()
            name = self._expect("IDENT")
            self._expect("=")
            value = self._parse_expr()
            self._expect(";")
            return nodes.Let(tok.line, tok.column, name.text, value)
        if tok.kind == "print":
            self._advance()
            value = self._parse_expr()
            self._expect(";")
            return nodes.Print(tok.line, tok.column, value)
        if tok.kind == "if":
            self._advance()
            self._expect("(")
            condition = self._parse_expr()
            self._expect(")")
            then_block = self._parse_block()
            else_block: tuple = ()
            if self._peek().kind == "else":
                self._advance()
                else_block = self._parse_block()
            return nodes.If(tok.line, tok.column, condition, then_block, else_block)
        if tok.kind == "while":
            self._advance()
            self._expect("(")
            condition = self._parse_expr()
            self._expect(")")
            body = self._parse_block()
            return nodes.While(tok.line, tok.column, condition, body)
        if tok.kind == "return":
            self._advance()
            value = self._parse_expr()
            self._expect(";")
            return nodes.Return(tok.line, tok.column, value)
        if tok.kind == "IDENT" and self._peek2().kind == "=":
            name = self._advance()
            self._advance()  # "="
            value = self._parse_expr()
            self._expect(";")
            return nodes.Assign(name.line, name.column, name.text, value)
        value = self._parse_expr()
        self._expect(";")
        return nodes.ExprStmt(value.line, value.column, value)

    # -- expressions -----------------------------------------------------

    def _parse_expr(self) -> nodes.Node:
        return self._parse_or()

    def _binary_level(self, sub, ops: tuple) -> nodes.Node:
        left = sub()
        while self._peek().kind in ops:
            op_tok = self._advance()
            right = sub()
            left = nodes.Binary(op_tok.line, op_tok.column, op_tok.kind, left, right)
        return left

    def _parse_or(self) -> nodes.Node:
        return self._binary_level(self._parse_and, ("||",))

    def _parse_and(self) -> nodes.Node:
        return self._binary_level(self._parse_equality, ("&&",))

    def _parse_equality(self) -> nodes.Node:
        return self._binary_level(self._parse_comparison, ("==", "!="))

    def _parse_comparison(self) -> nodes.Node:
        return self._binary_level(self._parse_additive, ("<", "<=", ">", ">="))

    def _parse_additive(self) -> nodes.Node:
        return self._binary_level(self._parse_multiplicative, ("+", "-"))

    def _parse_multiplicative(self) -> nodes.Node:
        return self._binary_level(self._parse_unary, ("*", "/", "%"))

    def _parse_unary(self) -> nodes.Node:
        tok = self._peek()
        if tok.kind in ("-", "!"):
            self._advance()
            operand = self._parse_unary()
            return nodes.Unary(tok.line, tok.column, tok.kind, operand)
        return self._parse_call()

    def _parse_call(self) -> nodes.Node:
        node = self._parse_primary()
        if self._peek().kind == "(":
            if not isinstance(node, nodes.Var):
                self._fail("only a named function can be called", self._peek())
            self._advance()
            args: list[nodes.Node] = []
            if self._peek().kind != ")":
                args.append(self._parse_expr())
                while self._peek().kind == ",":
                    self._advance()
                    args.append(self._parse_expr())
            self._expect(")")
            return nodes.Call(node.line, node.column, node.name, tuple(args))
        return node

    def _parse_primary(self) -> nodes.Node:
        tok = self._peek()
        if tok.kind == "INT":
            self._advance()
            return nodes.IntLit(tok.line, tok.column, int(tok.text))
        if tok.kind == "true":
            self._advance()
            return nodes.BoolLit(tok.line, tok.column, True)
        if tok.kind == "false":
            self._advance()
            return nodes.BoolLit(tok.line, tok.column, False)
        if tok.kind == "IDENT":
            self._advance()
            return nodes.Var(tok.line, tok.column, tok.text)
        if tok.kind == "(":
            self._advance()
            inner = self._parse_expr()
            self._expect(")")
            return inner
        self._fail(f"expected an expression but found {self._describe(tok)}", tok)
        raise AssertionError("unreachable")  # for type checkers


def parse(source: str) -> nodes.Program:
    """Lex and parse *source* into a :class:`nodes.Program`."""
    return Parser(tokenize(source)).parse_program()
