import csv

from drcs.cli import main

EXPECTED = {
    "dijkstra_sparse.csv": ["vertices", "edges", "variant", "median_ms", "max_frontier", "pushes"],
    "dijkstra_dense.csv": ["vertices", "edges", "variant", "median_ms", "max_frontier", "pushes"],
    "astar_vs_dijkstra.csv": ["grid", "vertices", "router", "mean_expanded", "mean_ms"],
    "strategies.csv": [
        "policy",
        "strategy",
        "seed",
        "mean_response",
        "max_response",
        "sev5_response",
        "weighted_response",
        "served",
        "unserved",
    ],
}


def test_quick_bench_writes_every_csv_and_plot(tmp_path, capsys):
    assert main(["bench", "--quick", "--out", str(tmp_path)]) == 0
    for name, header in EXPECTED.items():
        with open(tmp_path / name, newline="") as f:
            rows = list(csv.reader(f))
        assert rows[0] == header
        assert len(rows) > 1
        assert b"\r" not in (tmp_path / name).read_bytes()
    for png in (
        "dijkstra_sparse.png",
        "dijkstra_dense.png",
        "astar_vs_dijkstra.png",
        "strategies.png",
    ):
        assert (tmp_path / png).stat().st_size > 1000
    assert "wrote" in capsys.readouterr().out
