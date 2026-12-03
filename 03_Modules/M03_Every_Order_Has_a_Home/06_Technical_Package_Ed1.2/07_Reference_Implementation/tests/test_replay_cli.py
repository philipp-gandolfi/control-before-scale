"""The replay command writes and checks the trace the way a developer will use it."""

from __future__ import annotations

from conftest import FIXTURES

from eoh.replay import check, main


def test_check_passes_on_the_trace_and_fails_on_a_changed_copy(tmp_path, capsys):
    assert main(["--check", str(FIXTURES / "MODEL_Order_Trace.csv")]) == 0
    assert "matches" in capsys.readouterr().out
    changed = tmp_path / "trace.csv"
    changed.write_bytes((FIXTURES / "MODEL_Order_Trace.csv").read_bytes().replace(b"8:03 a.m.", b"8:04 a.m."))
    assert main(["--check", str(changed)]) == 1
    assert "row 3" in capsys.readouterr().out


def test_line_endings_matter_for_excel(tmp_path):
    unix = tmp_path / "unix.csv"
    unix.write_bytes((FIXTURES / "MODEL_Order_Trace.csv").read_bytes().replace(b"\r\n", b"\n"))
    assert check(unix) == ["byte difference (line endings or BOM)"]


def test_write_and_print(tmp_path, capsys):
    target = tmp_path / "out.csv"
    assert main(["--write", str(target)]) == 0
    assert target.read_bytes() == (FIXTURES / "MODEL_Order_Trace.csv").read_bytes()
    assert main([]) == 0
    assert capsys.readouterr().out.count("MODEL") >= 28
