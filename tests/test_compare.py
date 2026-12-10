from pathlib import Path

from drcs.cli import main
from drcs.strategies import STRATEGIES

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
SMALL = ["compare", "--size", "6", "--seeds", "1", "--incidents", "12", "--road-events", "4"]


def run(capsys, argv):
    assert main(argv) == 0
    return capsys.readouterr().out


def test_compare_lists_every_strategy(capsys):
    out = run(capsys, SMALL)
    for name in STRATEGIES:
        assert name in out
    assert "mean" in out
    assert "served" in out


def test_compare_is_deterministic(capsys):
    assert run(capsys, SMALL) == run(capsys, SMALL)


def test_compare_table_rows_have_one_line_per_strategy(capsys):
    out = run(capsys, SMALL)
    named = [line for line in out.splitlines() if line.split()[0] in STRATEGIES]
    assert len(named) == len(STRATEGIES)


def test_compare_on_given_city_and_scenario_files(capsys):
    argv = [
        "compare",
        "--city",
        str(EXAMPLES / "city-10.json"),
        "--scenario",
        str(EXAMPLES / "flood-10.json"),
    ]
    out = run(capsys, argv)
    for name in STRATEGIES:
        assert name in out
    assert run(capsys, argv) == out


def test_simulate_accepts_every_strategy(capsys):
    for name in STRATEGIES:
        out = run(
            capsys,
            [
                "simulate",
                "--city",
                str(EXAMPLES / "city-10.json"),
                "--scenario",
                str(EXAMPLES / "flood-10.json"),
                "--strategy",
                name,
            ],
        )
        assert "Served" in out


def test_compare_with_default_arguments_runs(capsys):
    # default sizes once hit a unit already standing at its incident node
    assert main(["compare"]) == 0
    assert "batched-optimal" in capsys.readouterr().out
