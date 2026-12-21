"""CLI tests: demo, benchmark, run, dis, check, and error handling."""

from tinyvm.cli import main, run_benchmark, run_demo


def test_demo_reports_agreement_for_every_program():
    text = run_demo()
    assert "VM == interpreter == expected: True" in text
    assert "False" not in text.split("Disassembly")[0].replace("false", "")


def test_benchmark_lists_all_programs():
    text = run_benchmark()
    for name in ("factorial", "fibonacci", "collatz", "fizzbuzz", "gcd", "primes"):
        assert name in text


def test_cli_run_and_check(tmp_path, capsys):
    path = tmp_path / "prog.tiny"
    path.write_text("fn double(x) { return x * 2; } print double(21);", encoding="utf-8")
    assert main(["run", str(path)]) == 0
    assert capsys.readouterr().out == "42\n"
    assert main(["check", str(path)]) == 0
    out = capsys.readouterr().out
    assert "42" in out and "VM == interpreter: True" in out


def test_cli_dis(tmp_path, capsys):
    path = tmp_path / "prog.tiny"
    path.write_text("print 1 + 2;", encoding="utf-8")
    assert main(["dis", str(path)]) == 0
    out = capsys.readouterr().out
    assert "LOAD_CONST" in out and "ADD" in out and "HALT" in out


def test_cli_compile_error_returns_1(tmp_path, capsys):
    path = tmp_path / "bad.tiny"
    path.write_text("print missing;", encoding="utf-8")
    assert main(["run", str(path)]) == 1
    assert "undefined variable" in capsys.readouterr().err


def test_cli_missing_file_returns_1(capsys):
    assert main(["run", "no-such-file.tiny"]) == 1
    assert "error:" in capsys.readouterr().err


def test_cli_demo_command(capsys):
    assert main(["demo"]) == 0
    assert "Tiny Compiler & Bytecode VM" in capsys.readouterr().out
