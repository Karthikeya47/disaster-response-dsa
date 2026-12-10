"""Command-line interface: ``python -m drcs <command>``."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from drcs.algorithms.astar import astar
from drcs.algorithms.dijkstra import dijkstra
from drcs.demo import demo_city, demo_incidents, demo_units
from drcs.generate import generate_city, generate_scenario
from drcs.scenario_io import build_simulation, load_city, load_scenario, save_city, save_scenario
from drcs.simulation import SimResult, Simulation
from drcs.strategies import PriorityGreedy


def format_result(result: SimResult) -> str:
    lines = ["Timeline", "--------"]
    for entry in result.log:
        lines.append(f"t={entry.time:>6.1f}  {entry.kind:<10}  {entry.message}")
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
    sim = Simulation(demo_city(), demo_units(), PriorityGreedy(), router=ROUTERS[args.router])
    for incident in demo_incidents():
        sim.report(incident)
    print(format_result(sim.run()))
    return 0


STRATEGIES = {PriorityGreedy.name: PriorityGreedy}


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
    )
    save_scenario(scenario, args.output)
    print(
        f"wrote {args.output}: {len(scenario.incidents)} incidents,"
        f" {len(scenario.road_events)} road events"
    )
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    sim = build_simulation(
        load_city(args.city),
        load_scenario(args.scenario),
        STRATEGIES[args.strategy](),
        ROUTERS[args.router],
    )
    print(format_result(sim.run()))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="drcs",
        description="Dynamic Disaster Response and Intelligent Emergency Coordination System",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="run the built-in demo disaster")
    demo.add_argument("--router", choices=sorted(ROUTERS), default="dijkstra")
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
    gs.add_argument("-o", "--output", required=True)
    gs.set_defaults(func=cmd_generate_scenario)

    sm = sub.add_parser("simulate", help="run a city and scenario from files")
    sm.add_argument("--city", required=True)
    sm.add_argument("--scenario", required=True)
    sm.add_argument("--strategy", choices=sorted(STRATEGIES), default=PriorityGreedy.name)
    sm.add_argument("--router", choices=sorted(ROUTERS), default="dijkstra")
    sm.set_defaults(func=cmd_simulate)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
