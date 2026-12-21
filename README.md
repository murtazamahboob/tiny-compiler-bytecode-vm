# Tiny Compiler & Bytecode VM — a Tiny Language, Compiled and Run from Scratch in Pure Python

A complete compiler pipeline built from scratch in pure stdlib Python: a hand-written lexer and recursive-descent parser for a tiny imperative language, an AST → stack-machine bytecode compiler, and a bytecode VM with call frames — plus a tree-walking interpreter over the same AST that acts as an independent oracle. The two engines must agree on every bundled program. Fully offline and deterministic — no dependencies, no API key.

## Features

- **Hand-written lexer** — integers, identifiers, keywords (`let if else while print fn return true false`), two-character operators, `//` line comments; every token carries a 1-based line/column span.
- **Recursive-descent parser** — full precedence ladder (`||` → `&&` → equality → comparison → additive → multiplicative → unary → call), functions with recursion, `if`/`else`, `while`, `print`; parse errors point at the offending token.
- **Bytecode compiler** — per-function constant pool (deduplicated, `1` and `true` kept apart), local slots with lexical block scoping and slot reuse, top-level `let` becomes a global, jump patching for branches/loops and short-circuit `&&`/`||`.
- **Compile-time checks with source spans** — undefined variables/functions, wrong argument counts, redeclaration in one scope, duplicate functions/parameters, `return` outside a function.
- **Stack-machine VM from scratch** — operand stack per frame, explicit call-frame list (Tiny recursion never touches Python's stack), step limit so infinite loops fail cleanly instead of hanging, maximum call depth.
- **Tree-walking interpreter as oracle** — executes the AST directly with its own scoping and control flow; the test suite requires VM output == interpreter output == hand-checked answers on every bundled program.
- **Disassembler** — readable bytecode with resolved constants, local/global names and call targets.
- **Strict two-type semantics** — integers and booleans are distinct (a bool is never an int), division truncates toward zero (C-style) with a matching modulo, conditions must be booleans.
- **Bundled programs with known outputs** — recursive factorial, Fibonacci two ways, Collatz steps for 27, FizzBuzz (words encoded as −1/−2/−3, since Tiny has no strings), Euclidean GCD with a global counter, prime counting by trial division.

## Example output

```text
=== Tiny Compiler & Bytecode VM — demo ===

factorial: VM == interpreter == expected: True
  output: 3628800, 1
fibonacci: VM == interpreter == expected: True
  output: 610, 6765
collatz: VM == interpreter == expected: True
  output: 111, 0
fizzbuzz: VM == interpreter == expected: True
  output: 1, 2, -1, 4, -2, -1, 7, 8, -1, -2, 11, -1, 13, 14, -3
gcd: VM == interpreter == expected: True
  output: 21, 3
primes: VM == interpreter == expected: True
  output: 15
```

Disassembly of the factorial program:

```text
== fact(n) ==
   constants: [1, 0]
   locals: ['n']
      0  LOAD_LOCAL     0 (n)
      1  LOAD_CONST     0 (1)
      2  LE
      3  JUMP_IF_FALSE  6
      4  LOAD_CONST     0 (1)
      5  RETURN
      6  LOAD_LOCAL     0 (n)
      7  LOAD_LOCAL     0 (n)
      8  LOAD_CONST     0 (1)
      9  SUB
     10  CALL           fact argc=1
     11  MUL
     12  RETURN
     13  LOAD_CONST     1 (0)
     14  RETURN
```

VM instruction counts per bundled program (benchmark):

```text
program      vm_steps  vm_output_lines  agree
factorial         118                2  True
fibonacci       20085                2  True
collatz          2284                2  True
fizzbuzz          427               15  True
gcd                66                2  True
primes           2554                1  True
```

## Installation

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt   # runtime is stdlib-only; installs pytest for tests
.venv/bin/pip install -e .                  # optional: provides the `tinyvm` command
```

Requires Python 3.10+. No runtime dependencies.

## Usage

```bash
python examples/demo.py          # every bundled program on both engines + disassembly
python examples/benchmark.py     # VM step counts vs interpreter agreement
tinyvm run prog.tiny             # compile and run a Tiny source file on the VM
tinyvm dis prog.tiny             # print its bytecode disassembly
tinyvm check prog.tiny           # run on both engines and compare outputs
python -m tinyvm demo            # same CLI without installing
```

A Tiny program looks like this:

```text
// Recursive factorial
fn fact(n) {
  if (n <= 1) {
    return 1;
  }
  return n * fact(n - 1);
}
print fact(10);
```

## How it works

1. **Lexer** (`lexer.py`) scans source into tokens with 1-based spans; `//` comments and whitespace are skipped, two-character operators win over one-character ones.
2. **Parser** (`parser.py`) builds an AST by recursive descent, one method per precedence level. Function definitions are collected separately; top-level statements form `<main>`.
3. **Compiler** (`compiler.py`) walks the AST per function: literals go into a deduplicated constant pool, `let` allocates a local slot (or a global at `<main>` top level), blocks push/pop scopes and reuse freed slots, and `if`/`while`/`&&`/`||` emit jumps whose targets are patched once known. Falling off the end of a function compiles to `LOAD_CONST 0; RETURN`.
4. **VM** (`vm.py`) runs the bytecode with an explicit frame list — each frame has its own operand stack, locals and instruction pointer. One step = one instruction; exceeding the step limit (default 1,000,000) or call depth (default 1,000) raises a clean error.
5. **Interpreter** (`interpreter.py`) walks the same AST with environment chains, mirroring the compiler's scoping exactly (top-level `let` = global, block `let` = block-local, function body shares the parameter scope). It shares only `semantics.py` with the VM, so agreement between the two is real evidence the compiler is correct.
6. **Semantics** (`semantics.py`) is the single source of truth for value behaviour: strict int/bool separation, truncating division/modulo, type-checked comparisons, `print` formatting (`true`/`false`, decimal ints).

## Honest limitations

Tiny is a teaching language, not a production one: only two types (int and bool) — no strings, floats, arrays, heap or garbage collection; no first-class functions, closures or modules; no optimiser (the compiler emits straightforward bytecode, e.g. `x * 1` is not folded); the interpreter's call-depth cap (200, bounded by Python recursion) is lower than the VM's (1,000), so extremely deep recursion is VM-only. What it proves is the pipeline — lexing, parsing, compiling with jump patching, and executing on a stack VM — correct and deterministic, cross-checked against an independent interpreter on every bundled program.

## Project structure

```text
tiny-compiler-bytecode-vm/
├── examples/
│   ├── benchmark.py      # VM step counts vs interpreter agreement
│   └── demo.py           # all bundled programs on both engines
├── src/tinyvm/
│   ├── __init__.py       # public API
│   ├── __main__.py       # python -m tinyvm
│   ├── bytecode.py       # opcodes, Code/CompiledProgram, disassembler
│   ├── cli.py            # tinyvm demo|benchmark|run|dis|check
│   ├── compiler.py       # AST -> bytecode (constant pool, slots, patching)
│   ├── errors.py         # CompileError (spans), runtime/step/depth errors
│   ├── interpreter.py    # tree-walking oracle over the same AST
│   ├── lexer.py          # hand-written lexer with source spans
│   ├── nodes.py          # AST node definitions
│   ├── parser.py         # recursive-descent parser
│   ├── programs.py       # bundled programs + hand-checked outputs
│   ├── semantics.py      # shared int/bool value semantics
│   └── vm.py             # stack-machine VM with frames + step limit
├── tests/                # 64 tests (lexer, parser, compiler/VM, agreement, CLI)
├── LICENSE
├── pyproject.toml
├── README.md
└── requirements.txt
```

## Tech stack

Python 3.10+ standard library only (`dataclasses`, `argparse`, `pathlib`). Tests use pytest 9.2.0. Fully offline, deterministic, no model or API key.

## License

MIT — see [LICENSE](LICENSE).
