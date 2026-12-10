"""City and scenario model plus their JSON file format.

City file::

    {"nodes": [{"id": "N0-0", "x": 0, "y": 0}, ...],
     "roads": [{"a": "N0-0", "b": "N0-1", "minutes": 1.4}, ...],
     "depots": ["N2-2", ...],
     "units": [{"id": "AMB-1", "kind": "medical", "location": "N2-2"}, ...]}

Scenario file::

    {"incidents": [{"id": "INC-001", "kind": "fire", "severity": 4,
                    "location": "N3-5", "reported_at": 2.5}, ...],
     "road_events": [{"time": 10, "action": "blocked", "a": "N0-0", "b": "N0-1"},
                     {"time": 30, "action": "reweighted", "a": "...", "b": "...",
                      "minutes": 6.0}, ...],
     "incident_events": [{"time": 12, "action": "escalated", "incident": "INC-004",
                          "severity": 5},
                         {"time": 20, "action": "cancelled", "incident": "INC-009"}]}

Files are written with a fixed key order and indentation so the same input
always gives byte-identical output.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from drcs.domain import Incident, Unit
from drcs.simulation import RouterFn, Simulation
from drcs.structures.graph import Node, RoadGraph

ROAD_ACTIONS = ("blocked", "cleared", "reweighted")


@dataclass
class City:
    graph: RoadGraph
    depots: list[Node]
    units: list[Unit]


@dataclass
class RoadEvent:
    time: float
    action: str
    a: Node
    b: Node
    minutes: float | None = None

    def __post_init__(self) -> None:
        if self.action not in ROAD_ACTIONS:
            raise ValueError(f"unknown road action: {self.action!r}")
        if self.action == "reweighted" and self.minutes is None:
            raise ValueError("a reweighted event needs minutes")


INCIDENT_ACTIONS = ("escalated", "cancelled")


@dataclass
class IncidentEvent:
    time: float
    action: str
    incident: str
    severity: int | None = None

    def __post_init__(self) -> None:
        if self.action not in INCIDENT_ACTIONS:
            raise ValueError(f"unknown incident action: {self.action!r}")
        if self.action == "escalated" and self.severity is None:
            raise ValueError("an escalated event needs a severity")


@dataclass
class Scenario:
    incidents: list[Incident] = field(default_factory=list)
    road_events: list[RoadEvent] = field(default_factory=list)
    incident_events: list[IncidentEvent] = field(default_factory=list)


# -- simulation wiring ---------------------------------------------------


def build_simulation(
    city: City, scenario: Scenario, strategy, router: RouterFn, **options
) -> Simulation:
    """Create a simulation with every incident and road event scheduled.

    ``options`` go to ``Simulation`` (``policy``, ``aging_minutes``).
    """
    sim = Simulation(city.graph, city.units, strategy, router=router, depots=city.depots, **options)
    for incident in scenario.incidents:
        sim.report(incident)
    for ev in scenario.road_events:
        if ev.action == "blocked":
            sim.block_road(ev.time, ev.a, ev.b)
        elif ev.action == "cleared":
            sim.clear_road(ev.time, ev.a, ev.b)
        else:
            sim.reweight_road(ev.time, ev.a, ev.b, ev.minutes)
    for ev in scenario.incident_events:
        if ev.action == "escalated":
            sim.escalate(ev.time, ev.incident, ev.severity)
        else:
            sim.cancel(ev.time, ev.incident)
    return sim


# -- city ------------------------------------------------------------------


def city_to_dict(city: City) -> dict:
    g = city.graph
    return {
        "nodes": [{"id": n, "x": g.coords(n)[0], "y": g.coords(n)[1]} for n in g.nodes()],
        "roads": [{"a": a, "b": b, "minutes": m} for a, b, m in g.roads()],
        "depots": list(city.depots),
        "units": [{"id": u.id, "kind": u.kind, "location": u.home} for u in city.units],
    }


def city_from_dict(data: dict) -> City:
    g = RoadGraph()
    for node in data["nodes"]:
        g.add_node(node["id"], node["x"], node["y"])
    for road in data["roads"]:
        g.add_road(road["a"], road["b"], road["minutes"])
    depots = list(data["depots"])
    for depot in depots:
        if depot not in g:
            raise KeyError(f"depot at unknown node: {depot!r}")
    units = [Unit(u["id"], u["kind"], u["location"]) for u in data["units"]]
    return City(g, depots, units)


def save_city(city: City, path: str | Path) -> None:
    _write(path, city_to_dict(city))


def load_city(path: str | Path) -> City:
    return city_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


# -- scenario ----------------------------------------------------------------


def scenario_to_dict(scenario: Scenario) -> dict:
    return {
        "incidents": [
            {
                "id": i.id,
                "kind": i.kind,
                "severity": i.severity,
                "location": i.location,
                "reported_at": i.reported_at,
            }
            for i in scenario.incidents
        ],
        "road_events": [
            {"time": e.time, "action": e.action, "a": e.a, "b": e.b}
            | ({"minutes": e.minutes} if e.minutes is not None else {})
            for e in scenario.road_events
        ],
        "incident_events": [
            {"time": e.time, "action": e.action, "incident": e.incident}
            | ({"severity": e.severity} if e.severity is not None else {})
            for e in scenario.incident_events
        ],
    }


def scenario_from_dict(data: dict) -> Scenario:
    incidents = [
        Incident(i["id"], i["kind"], i["severity"], i["location"], i["reported_at"])
        for i in data.get("incidents", [])
    ]
    events = [
        RoadEvent(e["time"], e["action"], e["a"], e["b"], e.get("minutes"))
        for e in data.get("road_events", [])
    ]
    incident_events = [
        IncidentEvent(e["time"], e["action"], e["incident"], e.get("severity"))
        for e in data.get("incident_events", [])
    ]
    return Scenario(incidents, events, incident_events)


def save_scenario(scenario: Scenario, path: str | Path) -> None:
    _write(path, scenario_to_dict(scenario))


def load_scenario(path: str | Path) -> Scenario:
    return scenario_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def _write(path: str | Path, data: dict) -> None:
    text = json.dumps(data, indent=2) + "\n"
    Path(path).write_text(text, encoding="utf-8", newline="\n")
