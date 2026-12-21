"""Command-line interface: ``tinyvm demo|run|dis|check``."""

import argparse
import sys
from pathlib import Path

from .bytecode import disassemble
from .compiler import compile_source
from .errors import TinyError
from .interpreter import interpret
from .parser import parse
from .programs import PROGRAMS
from .vm import run_compiled


def run_demo() -> str:
    """Run every bundled program on both engines; return the report."""
    lines = ["=== Tiny Compiler & Bytecode VM — demo ===", ""]
    for name, (source, expected) in PROGRAMS.items():
        vm_output = run_compiled(compile_source(source)).output
        interp_output = interpret(parse(source))
        agree = vm_output == interp_output == expected
        lines.append(f"{name}: VM == interpreter == expected: {agree}")
        lines.append(f"  output: {', '.join(vm_output)}")
    lines.append("")
    lines.append("FizzBuzz encoding: -1 = Fizz, -2 = Buzz, -3 = FizzBuzz (Tiny has no strings).")
    lines.append("")
    lines.append("Disassembly of the factorial program:")
    lines.append(disassemble(compile_source(PROGRAMS["factorial"][0])).rstrip())
    return "\n".join(lines) + "\n"


def run_benchmark() -> str:
    """Compare VM vs interpreter step counts on the bundled programs."""
    lines = ["program      vm_steps  vm_output_lines  agree"]
    for name, (source, expected) in PROGRAMS.items():
        result = run_compiled(compile_source(source))
        interp_output = interpret(parse(source))
        agree = result.output == interp_output == expected
        lines.append(f"{name:<12} {result.steps:>8}  {len(result.output):>15}  {agree}")
    lines.append("")
    lines.append("Step counts are VM instructions executed; outputs must match")
    lines.append("the tree-walking interpreter and the hand-checked answers.")
    return "\n".join(lines) + "\n"


def _read_source(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="tinyvm", description="Tiny compiler & bytecode VM")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="run the bundled programs on both engines")
    sub.add_parser("benchmark", help="VM step counts vs interpreter agreement")
    run_p = sub.add_parser("run", help="compile and run a .tiny file on the VM")
    run_p.add_argument("file")
    dis_p = sub.add_parser("dis", help="print the bytecode disassembly of a .tiny file")
    dis_p.add_argument("file")
    check_p = sub.add_parser("check", help="run a .tiny file on both engines and compare")
    check_p.add_argument("file")
    args = parser.parse_args(argv)

    try:
        if args.command == "demo":
            sys.stdout.write(run_demo())
        elif args.command == "benchmark":
            sys.stdout.write(run_benchmark())
        elif args.command == "run":
            result = run_compiled(compile_source(_read_source(args.file)))
            for line in result.output:
                print(line)
        elif args.command == "dis":
            sys.stdout.write(disassemble(compile_source(_read_source(args.file))))
        elif args.command == "check":
            source = _read_source(args.file)
            vm_output = run_compiled(compile_source(source)).output
            interp_output = interpret(parse(source))
            for line in vm_output:
                print(line)
            print(f"VM == interpreter: {vm_output == interp_output}")
            return 0 if vm_output == interp_output else 1
    except TinyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
