"""Benchmark: VM instruction counts per bundled program, with the
tree-walking interpreter as the agreement oracle.

Run:  python examples/benchmark.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tinyvm.cli import run_benchmark  # noqa: E402


def main() -> None:
    sys.stdout.write(run_benchmark())


if __name__ == "__main__":
    main()
