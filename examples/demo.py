"""Demo: run every bundled program on the VM and the interpreter.

Run:  python examples/demo.py
Output is deterministic — no clocks, no randomness — so every run
prints identical results.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tinyvm.cli import run_demo  # noqa: E402


def main() -> None:
    sys.stdout.write(run_demo())


if __name__ == "__main__":
    main()
