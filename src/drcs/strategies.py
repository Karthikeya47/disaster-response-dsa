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

    def choose(self, waiting: list[Incident], idle: list[Unit], route: Router) -> list[Assignment]:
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


class NearestUnit:
    """Repeatedly dispatch the globally closest compatible (unit, incident) pair.

    Severity is ignored: this is the naive "send whoever is closest" baseline.
    Ties go to the lower distance, then the earlier incident in urgency order,
    then the lower unit id.

    O(I * U) route queries (each pair is routed once) plus O(P log P) to sort
    the P = I * U pairs and scan them once, where I is the number of waiting
    incidents and U the number of idle units.
    """

    name = "nearest-unit"

    def choose(self, waiting: list[Incident], idle: list[Unit], route: Router) -> list[Assignment]:
        candidates: list[tuple[float, int, str, Unit, Incident, PathResult]] = []
        for rank, incident in enumerate(waiting):
            for unit in idle:
                if unit.kind != incident.kind:
                    continue
                result = route(unit.location, incident.location)
                if result.distance == INF:
                    continue
                candidates.append((result.distance, rank, unit.id, unit, incident, result))
        candidates.sort(key=lambda c: c[:3])
        used_units: set[str] = set()
        used_incidents: set[str] = set()
        chosen: list[Assignment] = []
        for _, _, _, unit, incident, result in candidates:
            if unit.id in used_units or incident.id in used_incidents:
                continue
            used_units.add(unit.id)
            used_incidents.add(incident.id)
            chosen.append(Assignment(unit, incident, result))
        return chosen


def severity_weight(incident: Incident) -> int:
    """Cost weight of one minute of delay: doubles with every severity level. O(1)."""
    return 2 ** (incident.severity - 1)


class BatchedOptimal:
    """Optimal assignment for the most urgent ``batch`` incidents, greedy for the rest.

    Looks at the first ``batch`` waiting incidents (urgency order) and finds
    the assignment of compatible, reachable idle units that serves as many of
    them as possible and, among those, minimises the sum of
    ``severity_weight * travel_time``. The search is depth-first branch and
    bound over the incidents: each incident takes one of its candidate units
    (closest first) or is skipped. A branch is cut when it cannot serve as many
    incidents as the best found so far, or when it serves the same number
    and its cost plus the cheapest-unit lower bound of every remaining
    incident cannot beat the best cost. Units still idle afterwards go to the
    incidents beyond the batch with the ``PriorityGreedy`` rule.

    Each (unit, incident) pair is routed once per call: O(batch * U) route
    queries plus O(R * U) for the greedy remainder of R incidents. The search
    is exponential in the batch size, O((U + 1) ** batch) worst case (each incident takes
    one of U units or is skipped), but the batch
    bound keeps that constant; pruning makes it much faster in practice.
    Ties keep the first solution found, so output is deterministic.
    """

    name = "batched-optimal"

    def __init__(self, batch: int = 6) -> None:
        if batch < 1:
            raise ValueError("batch must be at least 1")
        self.batch = batch

    def choose(self, waiting: list[Incident], idle: list[Unit], route: Router) -> list[Assignment]:
        cache: dict[tuple[str, str], PathResult] = {}

        def cached(unit: Unit, incident: Incident) -> PathResult:
            key = (unit.id, incident.id)
            if key not in cache:
                cache[key] = route(unit.location, incident.location)
            return cache[key]

        batch = waiting[: self.batch]
        rest = waiting[self.batch :]
        units = sorted(idle, key=lambda u: u.id)

        # options[i]: (weighted cost, unit) for batch incident i, cheapest first.
        options: list[list[tuple[float, Unit]]] = []
        for incident in batch:
            weight = severity_weight(incident)
            found = []
            for unit in units:
                if unit.kind != incident.kind:
                    continue
                result = cached(unit, incident)
                if result.distance == INF:
                    continue
                found.append((weight * result.distance, unit))
            found.sort(key=lambda o: (o[0], o[1].id))
            options.append(found)

        n = len(batch)
        # Suffix tables: how many later incidents can be served at all, and the
        # sum of their cheapest options. Both are valid bounds for the search.
        can_serve = [0] * (n + 1)
        cheapest = [0.0] * (n + 1)
        for i in range(n - 1, -1, -1):
            can_serve[i] = can_serve[i + 1] + (1 if options[i] else 0)
            cheapest[i] = cheapest[i + 1] + (options[i][0][0] if options[i] else 0.0)

        best_served = -1
        best_cost = INF
        best_plan: list[tuple[int, Unit]] = []
        plan: list[tuple[int, Unit]] = []
        used: set[str] = set()

        def search(i: int, served: int, cost: float) -> None:
            nonlocal best_served, best_cost, best_plan
            if i == n:
                if served > best_served or (served == best_served and cost < best_cost):
                    best_served, best_cost, best_plan = served, cost, list(plan)
                return
            reachable = served + can_serve[i]
            if reachable < best_served:
                return
            if reachable == best_served and cost + cheapest[i] >= best_cost:
                return
            for unit_cost, unit in options[i]:
                if unit.id in used:
                    continue
                used.add(unit.id)
                plan.append((i, unit))
                search(i + 1, served + 1, cost + unit_cost)
                plan.pop()
                used.remove(unit.id)
            search(i + 1, served, cost)

        search(0, 0, 0.0)

        chosen = [Assignment(unit, batch[i], cached(unit, batch[i])) for i, unit in best_plan]
        taken = {a.unit.id for a in chosen}
        leftover = [u for u in idle if u.id not in taken]
        if leftover and rest:
            chosen.extend(PriorityGreedy().choose(rest, leftover, route))
        return chosen


STRATEGIES = {cls.name: cls for cls in (PriorityGreedy, NearestUnit, BatchedOptimal)}
