"""Seeded generators for synthetic cities and disaster scenarios.

Everything is driven by one ``random.Random(seed)`` so the same arguments
always produce the same city and scenario.
"""

from __future__ import annotations

import math
import random

from drcs.domain import Incident, Unit
from drcs.scenario_io import City, IncidentEvent, RoadEvent, Scenario
from drcs.structures.graph import Node, RoadGraph

KIND_WEIGHTS = {"medical": 0.5, "fire": 0.3, "rescue": 0.2}
SEVERITY_WEIGHTS = {1: 0.15, 2: 0.25, 3: 0.3, 4: 0.2, 5: 0.1}
FLEET_PER_DEPOT = (("AMB", "medical"), ("AMB", "medical"), ("FIRE", "fire"), ("RES", "rescue"))


def node_id(row: int, col: int) -> str:
    return f"N{row}-{col}"


def generate_city(size: int, seed: int, removal: float = 0.3, depots: int | None = None) -> City:
    """A ``size`` x ``size`` grid city, 1 km between neighbours.

    A random spanning tree keeps the city connected; every other grid road
    is dropped with probability ``removal``. Road speeds vary between 24 and
    60 km/h, so travel time is never below the distance in km. Depots are
    spread out by farthest-point sampling and each gets two ambulances, a
    fire engine and a rescue team. O(V log V) for the
    spanning tree plus O(k^2 V) for placing k depots.
    """
    if size < 2:
        raise ValueError("city size must be at least 2")
    rng = random.Random(seed)
    g = RoadGraph()
    for r in range(size):
        for c in range(size):
            g.add_node(node_id(r, c), c, r)

    grid_roads = []
    for r in range(size):
        for c in range(size):
            if c + 1 < size:
                grid_roads.append((node_id(r, c), node_id(r, c + 1)))
            if r + 1 < size:
                grid_roads.append((node_id(r, c), node_id(r + 1, c)))

    keep = _spanning_tree(size, rng)
    for a, b in grid_roads:
        if frozenset((a, b)) in keep or rng.random() >= removal:
            speed = rng.uniform(0.4, 1.0)  # km per minute
            g.add_road(a, b, round(1.0 / speed, 1))

    k = depots if depots is not None else max(2, size // 3)
    depot_nodes = _spread(g, k)
    units = []
    counters: dict[str, int] = {}
    for depot in depot_nodes:
        for prefix, kind in FLEET_PER_DEPOT:
            counters[prefix] = counters.get(prefix, 0) + 1
            units.append(Unit(f"{prefix}-{counters[prefix]}", kind, depot))
    return City(g, depot_nodes, units)


def _spanning_tree(size: int, rng: random.Random) -> set[frozenset]:
    """Edges of a random spanning tree of the grid (randomised DFS)."""
    start = (rng.randrange(size), rng.randrange(size))
    seen = {start}
    stack = [start]
    edges: set[frozenset] = set()
    while stack:
        r, c = stack[-1]
        options = [
            (r + dr, c + dc)
            for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0))
            if 0 <= r + dr < size and 0 <= c + dc < size and (r + dr, c + dc) not in seen
        ]
        if not options:
            stack.pop()
            continue
        nxt = rng.choice(options)
        seen.add(nxt)
        edges.add(frozenset((node_id(r, c), node_id(*nxt))))
        stack.append(nxt)
    return edges


def _spread(g: RoadGraph, k: int) -> list[Node]:
    """Pick ``k`` nodes far apart: start near the centre, then farthest-point."""
    nodes = g.nodes()
    xs = [g.coords(n)[0] for n in nodes]
    ys = [g.coords(n)[1] for n in nodes]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)

    def dist(a: Node, b: tuple[float, float]) -> float:
        x, y = g.coords(a)
        return math.hypot(x - b[0], y - b[1])

    chosen = [min(nodes, key=lambda n: (dist(n, (cx, cy)), n))]
    while len(chosen) < min(k, len(nodes)):
        best = max(
            (n for n in nodes if n not in chosen),
            key=lambda n: (min(dist(n, g.coords(c)) for c in chosen), n),
        )
        chosen.append(best)
    return chosen


def _weighted(rng: random.Random, weights: dict):
    keys = list(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


def generate_scenario(
    city: City,
    seed: int,
    incidents: int = 40,
    road_events: int = 12,
    duration: float = 180,
    escalations: int = 0,
    cancellations: int = 0,
) -> Scenario:
    """A disaster: incidents spread over ``duration`` minutes plus road damage.

    Each damaged road is blocked at a random time; half of them are cleared
    10 to 60 minutes later, and some others are slowed down instead of
    blocked. Incidents never occur at depots. ``escalations`` incidents get
    worse 5 to 30 minutes after being reported; ``cancellations`` others turn
    out to be false alarms 2 to 20 minutes after being reported.
    """
    rng = random.Random(seed)
    sites = [n for n in city.graph.nodes() if n not in city.depots]
    times = sorted(round(rng.uniform(0, duration), 1) for _ in range(incidents))
    incident_list = [
        Incident(
            f"INC-{i + 1:03d}",
            _weighted(rng, KIND_WEIGHTS),
            _weighted(rng, SEVERITY_WEIGHTS),
            rng.choice(sites),
            t,
        )
        for i, t in enumerate(times)
    ]

    roads = list(city.graph.roads())
    damaged = rng.sample(roads, min(road_events, len(roads)))
    events: list[RoadEvent] = []
    for a, b, minutes in damaged:
        t = round(rng.uniform(0, duration), 1)
        roll = rng.random()
        if roll < 0.25:
            events.append(RoadEvent(t, "reweighted", a, b, round(minutes * rng.uniform(2, 4), 1)))
        else:
            events.append(RoadEvent(t, "blocked", a, b))
            if roll < 0.625:
                events.append(RoadEvent(round(t + rng.uniform(10, 60), 1), "cleared", a, b))
    events.sort(key=lambda e: e.time)

    picked = rng.sample(incident_list, min(escalations + cancellations, len(incident_list)))
    incident_events: list[IncidentEvent] = []
    for k, inc in enumerate(picked):
        if k < escalations:
            worse = min(5, inc.severity + rng.randint(1, 2))
            t = round(inc.reported_at + rng.uniform(5, 30), 1)
            incident_events.append(IncidentEvent(t, "escalated", inc.id, worse))
        else:
            t = round(inc.reported_at + rng.uniform(2, 20), 1)
            incident_events.append(IncidentEvent(t, "cancelled", inc.id))
    incident_events.sort(key=lambda e: (e.time, e.incident))
    return Scenario(incident_list, events, incident_events)
