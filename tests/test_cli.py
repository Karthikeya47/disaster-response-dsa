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


def summary(out: str) -> str:
    return out[out.index("Summary") :]


def test_demo_with_astar_router_gives_the_same_response_times(capsys):
    main(["demo", "--router", "dijkstra"])
    dijkstra_out = capsys.readouterr().out
    main(["demo", "--router", "astar"])
    astar_out = capsys.readouterr().out
    assert summary(astar_out) == summary(dijkstra_out)


def test_demo_with_return_policy_sends_units_home(capsys):
    assert main(["demo", "--policy", "return"]) == 0
    out = capsys.readouterr().out
    assert "returning" in out
    assert "returned" in out


def test_demo_shows_every_dynamic_feature(capsys):
    main(["demo"])
    out = capsys.readouterr().out
    for kind in (
        "blocked",
        "rerouted",
        "isolated",
        "cut_off",
        "reconnected",
        "escalated",
        "cancelled",
        "cleared",
    ):
        assert kind in out, kind
    assert "Cancelled        1" in out
