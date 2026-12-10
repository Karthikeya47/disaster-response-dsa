"""Command-line interface: ``python -m drcs <command>``."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence

from drcs.algorithms.astar import astar
from drcs.algorithms.dijkstra import dijkstra
from drcs.demo import demo_scenario
from drcs.generate import generate_city, generate_scenario
from drcs.scenario_io import (
    City,
    Scenario,
    build_simulation,
    load_city,
    load_scenario,
    save_city,
    save_scenario,
)
from drcs.simulation import POLICIES, SimResult
from drcs.strategies import STRATEGIES, PriorityGreedy


def format_result(result: SimResult) -> str:
    lines = ["Timeline", "--------"]
    for entry in result.log:
        lines.append(f"t={entry.time:>6.1f}  {entry.kind:<11}  {entry.message}")
    m = result.metrics
    lines += [
        "",
        "Summary",
        "-------",
        f"Served           {m.served}",
        f"Unserved         {m.unserved}",
    ]
    if m.cut_off:
        lines.append(f"  cut off        {m.cut_off}")
    if m.cancelled:
        lines.append(f"Cancelled        {m.cancelled}")
    for zone in result.isolated_zones:
        lines.append(f"Isolated zone    {len(zone)} nodes: {', '.join(map(str, zone[:8]))}")
    if m.mean_response is not None:
        lines.append(f"Mean response    {m.mean_response:.1f} min")
        lines.append(f"Worst response   {m.max_response:.1f} min")
        for sev, mean in sorted(m.mean_response_by_severity.items(), reverse=True):
            lines.append(f"  severity {sev}     {mean:.1f} min")
    return "\n".join(lines)


ROUTERS = {"dijkstra": dijkstra, "astar": astar}


def cmd_demo(args: argparse.Namespace) -> int:
    city, scenario = demo_scenario()
    sim = build_simulation(
        city, scenario, STRATEGIES[args.strategy](), ROUTERS[args.router], policy=args.policy
    )
    result = sim.run()
    print(format_result(result))
    _maybe_html(args, city, result, "Demo disaster replay")
    return 0


def _maybe_html(args: argparse.Namespace, city, result, title: str) -> None:
    if args.html:
        from drcs.visualize import write_html

        write_html(city, result, args.html, f"{title} ({args.strategy}, {args.router})")
        print(f"wrote {args.html}")


def cmd_generate_city(args: argparse.Namespace) -> int:
    city = generate_city(args.size, args.seed, removal=args.removal, depots=args.depots)
    save_city(city, args.output)
    print(f"wrote {args.output}: {len(city.graph)} nodes, {len(city.units)} units")
    return 0


def cmd_generate_scenario(args: argparse.Namespace) -> int:
    city = load_city(args.city)
    scenario = generate_scenario(
        city,
        args.seed,
        incidents=args.incidents,
        road_events=args.road_events,
        duration=args.duration,
        escalations=args.escalations,
        cancellations=args.cancellations,
    )
    save_scenario(scenario, args.output)
    print(
        f"wrote {args.output}: {len(scenario.incidents)} incidents,"
        f" {len(scenario.road_events)} road events,"
        f" {len(scenario.incident_events)} incident events"
    )
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    city = load_city(args.city)
    sim = build_simulation(
        city,
        load_scenario(args.scenario),
        STRATEGIES[args.strategy](),
        ROUTERS[args.router],
        policy=args.policy,
    )
    result = sim.run()
    print(format_result(result))
    _maybe_html(args, city, result, "Disaster replay")
    return 0


COMPARE_COLUMNS = ("mean resp", "worst resp", "mean sev5", "mean sev4", "served", "unserved")


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _cell(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def compare_strategies(
    runs: list[Callable[[], tuple[City, Scenario]]], policy: str = "stay"
) -> str:
    """Run every strategy on each fresh (city, scenario) and tabulate the means.

    ``runs`` holds one factory per seed; a factory is called once per strategy
    because a simulation mutates its graph, units and incidents. Metrics are
    averaged over seeds (response figures over the seeds where they exist).
    O(S * R * sim) for S strategies, R runs and the cost of one simulation.
    """
    header = f"{'strategy':<16}" + "".join(f"{c:>12}" for c in COMPARE_COLUMNS)
    lines = [header, "-" * len(header)]
    for name in sorted(STRATEGIES):
        columns: list[list[float]] = [[] for _ in COMPARE_COLUMNS]
        for make in runs:
            city, scenario = make()
            m = (
                build_simulation(city, scenario, STRATEGIES[name](), dijkstra, policy=policy)
                .run()
                .metrics
            )
            values = (
                m.mean_response,
                m.max_response,
                m.mean_response_by_severity.get(5),
                m.mean_response_by_severity.get(4),
                m.served,
                m.unserved,
            )
            for column, value in zip(columns, values, strict=True):
                if value is not None:
                    column.append(value)
        lines.append(f"{name:<16}" + "".join(f"{_cell(_mean(c)):>12}" for c in columns))
    return "\n".join(lines)


def cmd_compare(args: argparse.Namespace) -> int:
    if (args.city is None) != (args.scenario is None):
        raise SystemExit("compare: --city and --scenario must be given together")
    if args.city is not None:
        runs = [lambda: (load_city(args.city), load_scenario(args.scenario))]
        title = f"{args.city} + {args.scenario}"
    else:

        def factory(seed: int) -> Callable[[], tuple[City, Scenario]]:
            def make() -> tuple[City, Scenario]:
                city = generate_city(args.size, seed)
                scenario = generate_scenario(
                    city, seed, incidents=args.incidents, road_events=args.road_events
                )
                return city, scenario

            return make

        runs = [factory(seed) for seed in range(args.seeds)]
        title = (
            f"{args.seeds} seeds, size {args.size}, {args.incidents} incidents,"
            f" {args.road_events} road events"
        )
    print(f"Strategy comparison ({title}, policy {args.policy}); minutes, averaged over runs")
    print(compare_strategies(runs, args.policy))
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    try:
        from bench.run import run
    except ImportError as exc:  # bench/ lives at the repo root, beside src/
        raise SystemExit(f"bench: run from the repository root ({exc})") from exc
    for path in run(args.out, quick=args.quick):
        print(f"wrote {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="drcs",
        description="Dynamic Disaster Response and Intelligent Emergency Coordination System",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="run the built-in demo disaster")
    demo.add_argument("--router", choices=sorted(ROUTERS), default="dijkstra")
    demo.add_argument("--strategy", choices=sorted(STRATEGIES), default=PriorityGreedy.name)
    demo.add_argument("--policy", choices=POLICIES, default="stay", help="after an incident")
    demo.add_argument("--html", help="also write a replay page to this file")
    demo.set_defaults(func=cmd_demo)

    gc = sub.add_parser("generate-city", help="write a seeded synthetic city")
    gc.add_argument("--size", type=int, default=10, help="grid side length")
    gc.add_argument("--seed", type=int, default=0)
    gc.add_argument("--removal", type=float, default=0.3, help="share of extra roads dropped")
    gc.add_argument("--depots", type=int, default=None)
    gc.add_argument("-o", "--output", required=True)
    gc.set_defaults(func=cmd_generate_city)

    gs = sub.add_parser("generate-scenario", help="write a seeded disaster scenario")
    gs.add_argument("--city", required=True)
    gs.add_argument("--seed", type=int, default=0)
    gs.add_argument("--incidents", type=int, default=40)
    gs.add_argument("--road-events", type=int, default=12)
    gs.add_argument("--duration", type=float, default=180)
    gs.add_argument("--escalations", type=int, default=0, help="incidents that get worse")
    gs.add_argument("--cancellations", type=int, default=0, help="false alarms")
    gs.add_argument("-o", "--output", required=True)
    gs.set_defaults(func=cmd_generate_scenario)

    sm = sub.add_parser("simulate", help="run a city and scenario from files")
    sm.add_argument("--city", required=True)
    sm.add_argument("--scenario", required=True)
    sm.add_argument("--strategy", choices=sorted(STRATEGIES), default=PriorityGreedy.name)
    sm.add_argument("--router", choices=sorted(ROUTERS), default="dijkstra")
    sm.add_argument("--policy", choices=POLICIES, default="stay", help="after an incident")
    sm.add_argument("--html", help="also write a replay page to this file")
    sm.set_defaults(func=cmd_simulate)

    cp = sub.add_parser("compare", help="run every strategy on the same scenarios")
    cp.add_argument("--size", type=int, default=10, help="grid side length")
    cp.add_argument("--seeds", type=int, default=5, help="number of seeded cities to average")
    cp.add_argument("--incidents", type=int, default=40)
    cp.add_argument("--road-events", type=int, default=12)
    cp.add_argument("--city", help="compare on this city file instead of generated ones")
    cp.add_argument("--scenario", help="scenario file used with --city")
    cp.add_argument("--policy", choices=POLICIES, default="stay", help="after an incident")
    cp.set_defaults(func=cmd_compare)

    bn = sub.add_parser("bench", help="run the benchmarks behind the report (needs matplotlib)")
    bn.add_argument("--out", default="docs/results", help="directory for CSV and PNG files")
    bn.add_argument("--quick", action="store_true", help="tiny sizes, for a smoke test")
    bn.set_defaults(func=cmd_bench)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except OSError as exc:  # unreadable or unwritable file: a message, not a traceback
        target = f" {exc.filename}" if exc.filename else ""
        raise SystemExit(f"drcs: cannot access{target}: {exc.strerror or exc}") from exc
