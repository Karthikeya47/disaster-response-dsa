"""Command-line interface: ``python -m drcs <command>``."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from drcs.algorithms.astar import astar
from drcs.algorithms.dijkstra import dijkstra
from drcs.demo import demo_city, demo_incidents, demo_units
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="drcs",
        description="Dynamic Disaster Response and Intelligent Emergency Coordination System",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="run the built-in demo disaster")
    demo.add_argument("--router", choices=sorted(ROUTERS), default="dijkstra")
    demo.set_defaults(func=cmd_demo)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
