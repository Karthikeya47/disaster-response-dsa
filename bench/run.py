"""Benchmarks for the report's comparative assessment (Chapter 4).

Four experiments, each written as a CSV plus a PNG into ``docs/results``:

1. ``dijkstra_sparse``: indexed-heap vs lazy-heap vs array Dijkstra on
   generated grid cities (sparse, E about 1.7V) of growing size.
2. ``dijkstra_dense``: the same three on dense random graphs (edge
   probability 0.5), where the O(V^2) array version is expected to compete.
3. ``astar_vs_dijkstra``: nodes expanded and time for point-to-point
   queries on grid cities.
4. ``strategies``: response metrics of every dispatch strategy on seeded
   disaster scenarios, for both deployment policies.

Graphs and scenarios are seeded, so every count column is reproducible;
only the millisecond columns depend on the machine. Timings are the median
of several repeats.
"""

from __future__ import annotations

import csv
import random
import statistics
import time
from collections.abc import Callable
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from drcs.algorithms.astar import astar, max_speed  # noqa: E402
from drcs.algorithms.dijkstra import dijkstra, dijkstra_array, dijkstra_lazy  # noqa: E402
from drcs.generate import generate_city, generate_scenario  # noqa: E402
from drcs.scenario_io import build_simulation  # noqa: E402
from drcs.simulation import POLICIES  # noqa: E402
from drcs.strategies import STRATEGIES, severity_weight  # noqa: E402
from drcs.structures.graph import RoadGraph  # noqa: E402

# Validated categorical palette (dataviz reference instance), fixed order.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

VARIANTS = {
    "indexed heap": dijkstra,
    "lazy heap": dijkstra_lazy,
    "array O(V^2)": dijkstra_array,
}


def _median_ms(fn: Callable[[], object], repeats: int) -> float:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


def _edges(g: RoadGraph) -> int:
    return sum(1 for _ in g.roads())


def dense_graph(n: int, seed: int, p: float = 0.5) -> RoadGraph:
    rng = random.Random(seed)
    g = RoadGraph()
    for i in range(n):
        g.add_node(i, rng.random() * 10, rng.random() * 10)
    for u in range(n):
        for v in range(u + 1, n):
            if rng.random() < p:
                g.add_road(u, v, rng.randint(1, 30))
    return g


def bench_dijkstra(graphs: list[RoadGraph], repeats: int) -> list[dict]:
    rows = []
    for g in graphs:
        source = g.nodes()[0]
        for name, fn in VARIANTS.items():
            result = fn(g, source)
            rows.append(
                {
                    "vertices": len(g),
                    "edges": _edges(g),
                    "variant": name,
                    "median_ms": round(
                        _median_ms(lambda fn=fn, g=g, source=source: fn(g, source), repeats), 3
                    ),
                    "max_frontier": result.max_frontier,
                    "pushes": result.heap_pushes,
                }
            )
    return rows


def bench_astar(sizes: list[int], pairs: int) -> list[dict]:
    rows = []
    for size in sizes:
        g = generate_city(size, seed=size).graph
        rng = random.Random(size)
        nodes = g.nodes()
        queries = [(rng.choice(nodes), rng.choice(nodes)) for _ in range(pairs)]
        speed = max_speed(g)
        for name, fn in (
            ("dijkstra", lambda s, t, g=g: dijkstra(g, s, t)),
            ("astar", lambda s, t, g=g, speed=speed: astar(g, s, t, speed)),
        ):
            expanded, start = 0, time.perf_counter()
            for s, t in queries:
                expanded += fn(s, t).nodes_expanded
            elapsed = (time.perf_counter() - start) * 1000
            rows.append(
                {
                    "grid": f"{size}x{size}",
                    "vertices": len(g),
                    "router": name,
                    "mean_expanded": round(expanded / pairs, 1),
                    "mean_ms": round(elapsed / pairs, 3),
                }
            )
    return rows


def bench_strategies(seeds: int, size: int, incidents: int, road_events: int) -> list[dict]:
    rows = []
    for policy in POLICIES:
        for name in sorted(STRATEGIES):
            for seed in range(seeds):
                city = generate_city(size, seed)
                scen = generate_scenario(
                    city,
                    seed,
                    incidents=incidents,
                    road_events=road_events,
                    escalations=incidents // 10,
                    cancellations=incidents // 20,
                )
                result = build_simulation(
                    city, scen, STRATEGIES[name](), dijkstra, policy=policy
                ).run()
                m = result.metrics
                served = [
                    i
                    for i in result.incidents.values()
                    if i.arrived_at is not None and i.status != "cancelled"
                ]
                weights = sum(severity_weight(i) for i in served)
                weighted = (
                    sum(severity_weight(i) * i.response_time for i in served) / weights
                    if weights
                    else None
                )
                rows.append(
                    {
                        "policy": policy,
                        "strategy": name,
                        "seed": seed,
                        "mean_response": _round(m.mean_response),
                        "max_response": _round(m.max_response),
                        "sev5_response": _round(m.mean_response_by_severity.get(5)),
                        "weighted_response": _round(weighted),
                        "served": m.served,
                        "unserved": m.unserved,
                    }
                )
    return rows


def _round(x: float | None) -> float | str:
    return "" if x is None else round(x, 2)


def write_csv(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


# -- plotting --------------------------------------------------------------


def _style(ax, title: str, xlabel: str, ylabel: str, pad: int = 10) -> None:
    ax.set_title(title, loc="left", color=TEXT, fontsize=11, fontweight="bold", pad=pad)
    ax.set_xlabel(xlabel, color=MUTED, fontsize=9)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bdbdbd")
    ax.tick_params(colors=MUTED, labelsize=8)


def _lines(rows: list[dict], x: str, y: str, series: str, ax) -> None:
    names = list(dict.fromkeys(r[series] for r in rows))
    for color, name in zip(SERIES, names, strict=False):
        pts = [(r[x], r[y]) for r in rows if r[series] == name]
        xs, ys = zip(*pts, strict=True)
        ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=5, label=name)
    ax.legend(frameon=False, fontsize=8, loc="upper left")


def plot_dijkstra(rows: list[dict], path: Path, title: str) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 4), dpi=150)
    _lines(rows, "vertices", "median_ms", "variant", ax)
    ax.set_yscale("log")
    _style(ax, title, "vertices (V)", "median time, ms (log scale)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_astar(rows: list[dict], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 4), dpi=150)
    _lines(rows, "vertices", "mean_expanded", "router", ax)
    _style(ax, "Nodes settled per point-to-point query", "vertices (V)", "mean nodes settled")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_strategies(rows: list[dict], path: Path) -> None:
    strategies = sorted({r["strategy"] for r in rows})
    fig, ax = plt.subplots(figsize=(6.4, 4), dpi=150)
    width = 0.36
    for k, policy in enumerate(POLICIES):
        means = []
        for name in strategies:
            vals = [
                r["weighted_response"]
                for r in rows
                if r["policy"] == policy and r["strategy"] == name and r["weighted_response"] != ""
            ]
            means.append(statistics.mean(vals))
        xs = [i + (k - 0.5) * width for i in range(len(strategies))]
        bars = ax.bar(xs, means, width=width - 0.03, color=SERIES[k], label=f"policy: {policy}")
        for bar, value in zip(bars, means, strict=True):
            ax.annotate(
                f"{value:.1f}",
                (bar.get_x() + bar.get_width() / 2, value),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                fontsize=8,
                color=TEXT,
            )
    ax.set_xticks(range(len(strategies)), strategies)
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, max(bar.get_height() for bar in ax.patches) * 1.15)
    ax.legend(
        frameon=False,
        fontsize=8,
        loc="lower left",
        bbox_to_anchor=(0, 1.0),
        ncol=2,
        borderaxespad=0.2,
    )
    _style(
        ax, "Severity-weighted mean response by strategy", "dispatch strategy", "minutes", pad=22
    )
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def run(out: str | Path = "docs/results", quick: bool = False) -> list[Path]:
    """Run every experiment and return the files written."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if quick:
        sparse_sizes, dense_sizes, astar_sizes = [5, 8], [20, 40], [6, 9]
        repeats, pairs, seeds, size, incidents, events = 1, 5, 1, 6, 10, 3
    else:
        sparse_sizes, dense_sizes, astar_sizes = (
            [10, 20, 30, 40, 50],
            [50, 100, 200, 300, 400],
            [10, 20, 30, 40, 50],
        )
        repeats, pairs, seeds, size, incidents, events = 5, 60, 10, 12, 60, 15

    written: list[Path] = []

    def save(name: str, rows: list[dict], plot) -> None:
        write_csv(rows, out / f"{name}.csv")
        plot(rows, out / f"{name}.png")
        written.extend([out / f"{name}.csv", out / f"{name}.png"])

    sparse = [generate_city(s, seed=s).graph for s in sparse_sizes]
    save(
        "dijkstra_sparse",
        bench_dijkstra(sparse, repeats),
        lambda r, p: plot_dijkstra(r, p, "Dijkstra on grid cities (sparse, E about 1.7V)"),
    )
    dense = [dense_graph(n, seed=n) for n in dense_sizes]
    save(
        "dijkstra_dense",
        bench_dijkstra(dense, repeats),
        lambda r, p: plot_dijkstra(r, p, "Dijkstra on dense random graphs (edge prob. 0.5)"),
    )
    save("astar_vs_dijkstra", bench_astar(astar_sizes, pairs), plot_astar)
    save("strategies", bench_strategies(seeds, size, incidents, events), plot_strategies)
    return written
