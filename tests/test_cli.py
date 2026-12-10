import subprocess
import sys

from drcs.cli import main


def test_demo_prints_timeline_and_summary(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "dispatched" in out
    assert "Served" in out
    assert "Mean response" in out


def test_demo_output_is_deterministic(capsys):
    main(["demo"])
    first = capsys.readouterr().out
    main(["demo"])
    assert capsys.readouterr().out == first


def test_module_entry_point_runs():
    proc = subprocess.run(
        [sys.executable, "-m", "drcs", "demo"], capture_output=True, text=True, check=False
    )
    assert proc.returncode == 0, proc.stderr
    assert "Served" in proc.stdout
