"""Dispatch strategies.

A strategy decides which idle unit goes to which waiting incident. Every
strategy has the same interface so they can be swapped and compared on the
same scenario.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from drcs.algorithms.dijkstra import INF, PathResult
from drcs.domain import Incident, Unit
from drcs.structures.graph import Node

Router = Callable[[Node, Node], PathResult]


@dataclass
class Assignment:
    unit: Unit
    incident: Incident
    route: PathResult


class PriorityGreedy:
    """Walk incidents in urgency order; give each the closest compatible unit.

    O(I * U) route queries per dispatch round, where I is the number of
    waiting incidents and U the number of idle units.
    """

    name = "priority-greedy"

    def choose(
        self, waiting: list[Incident], idle: list[Unit], route: Router
    ) -> list[Assignment]:
        free = list(idle)
        chosen: list[Assignment] = []
        for incident in waiting:
            best: tuple[float, str, Unit, PathResult] | None = None
            for unit in free:
                if unit.kind != incident.kind:
                    continue
                result = route(unit.location, incident.location)
                if result.distance == INF:
                    continue
                candidate = (result.distance, unit.id, unit, result)
                if best is None or candidate[:2] < best[:2]:
                    best = candidate
            if best is not None:
                chosen.append(Assignment(best[2], incident, best[3]))
                free.remove(best[2])
        return chosen
