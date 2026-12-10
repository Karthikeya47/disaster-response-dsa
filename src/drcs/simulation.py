"""Discrete-event simulation of a disaster response.

Events live in an indexed min-heap keyed by ``(time, sequence)``: the
sequence number makes simultaneous events run in the order they were
scheduled, so a run is fully deterministic. All events that share a time are
applied before the dispatcher runs, so an incident reported at the same
instant as another is considered together with it.

Waiting incidents live in a second heap keyed by urgency.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from drcs.algorithms.dijkstra import PathResult, dijkstra
from drcs.domain import Incident, Unit, urgency_key
from drcs.structures.graph import Node, RoadGraph
from drcs.structures.heap import IndexedMinHeap

RouterFn = Callable[[RoadGraph, Node, Node], PathResult]


@dataclass
class LogEntry:
    time: float
    kind: str
    message: str


@dataclass
class Metrics:
    served: int = 0
    unserved: int = 0
    mean_response: float | None = None
    max_response: float | None = None
    mean_response_by_severity: dict[int, float] = field(default_factory=dict)


@dataclass
class SimResult:
    incidents: dict[str, Incident]
    units: dict[str, Unit]
    log: list[LogEntry]
    metrics: Metrics


class Simulation:
    def __init__(
        self,
        graph: RoadGraph,
        units: list[Unit],
        strategy: Any,
        router: RouterFn = dijkstra,
    ) -> None:
        self.graph = graph
        self.strategy = strategy
        self.router = router
        self.units: dict[str, Unit] = {}
        for unit in units:
            if unit.id in self.units:
                raise KeyError(f"duplicate unit id: {unit.id!r}")
            if unit.location not in graph:
                raise KeyError(f"unit {unit.id!r} starts at unknown node {unit.location!r}")
            self.units[unit.id] = unit
        self.incidents: dict[str, Incident] = {}
        self.now: float = 0.0
        self.log: list[LogEntry] = []
        self._events = IndexedMinHeap()
        self._payloads: dict[int, tuple[str, Any]] = {}
        self._seq = 0
        self._waiting = IndexedMinHeap()

    # -- scheduling -------------------------------------------------------

    def report(self, incident: Incident) -> None:
        """Schedule an incident to be reported at its ``reported_at`` time."""
        if incident.id in self.incidents:
            raise KeyError(f"duplicate incident id: {incident.id!r}")
        if incident.location not in self.graph:
            raise KeyError(f"incident {incident.id!r} at unknown node {incident.location!r}")
        self.incidents[incident.id] = incident
        self._schedule(incident.reported_at, "reported", incident.id)

    def _schedule(self, time: float, kind: str, payload: Any) -> None:
        self._seq += 1
        self._payloads[self._seq] = (kind, payload)
        self._events.push(self._seq, (time, self._seq))

    # -- main loop --------------------------------------------------------

    def run(self, until: float | None = None) -> SimResult:
        """Process events in time order until none are left (or ``until``)."""
        while self._events:
            _, (time, _) = self._events.peek()
            if until is not None and time > until:
                break
            self.now = time
            while self._events and self._events.peek()[1][0] == time:
                seq, _ = self._events.pop()
                kind, payload = self._payloads.pop(seq)
                getattr(self, f"_on_{kind}")(payload)
            self._dispatch()
        return SimResult(self.incidents, self.units, self.log, self._metrics())

    def _record(self, kind: str, message: str) -> None:
        self.log.append(LogEntry(self.now, kind, message))

    # -- event handlers ---------------------------------------------------

    def _on_reported(self, incident_id: str) -> None:
        inc = self.incidents[incident_id]
        inc.status = "waiting"
        self._waiting.push(inc.id, urgency_key(inc))
        self._record(
            "reported", f"{inc.id} reported: {inc.kind} severity {inc.severity} at {inc.location}"
        )

    def _on_arrived(self, unit_id: str) -> None:
        unit = self.units[unit_id]
        inc = self.incidents[unit.incident_id]
        unit.location = inc.location
        unit.status = "on_scene"
        inc.status = "on_scene"
        inc.arrived_at = self.now
        self._record(
            "arrived", f"{unit.id} arrived at {inc.id} (response {inc.response_time:g} min)"
        )
        self._schedule(self.now + inc.service_minutes, "resolved", unit.id)

    def _on_resolved(self, unit_id: str) -> None:
        unit = self.units[unit_id]
        inc = self.incidents[unit.incident_id]
        inc.status = "resolved"
        inc.resolved_at = self.now
        unit.status = "idle"
        unit.incident_id = None
        self._record("resolved", f"{inc.id} resolved by {unit.id}")

    # -- dispatch ---------------------------------------------------------

    def _dispatch(self) -> None:
        idle = [u for u in self.units.values() if u.status == "idle"]
        if not idle or not self._waiting:
            return
        waiting = [self.incidents[i] for i in self._waiting_in_order()]

        def route(src: Node, dst: Node) -> PathResult:
            return self.router(self.graph, src, dst)

        for a in self.strategy.choose(waiting, idle, route):
            unit, inc = a.unit, a.incident
            self._waiting.remove(inc.id)
            unit.status = "en_route"
            unit.incident_id = inc.id
            inc.status = "dispatched"
            inc.unit_id = unit.id
            inc.dispatched_at = self.now
            inc.route = a.route.path
            self._record(
                "dispatched",
                f"{unit.id} -> {inc.id} via {' > '.join(map(str, a.route.path))}"
                f" ({a.route.distance:g} min)",
            )
            self._schedule(self.now + a.route.distance, "arrived", unit.id)

    def _waiting_in_order(self) -> list[str]:
        """Incident ids in urgency order without disturbing the queue. O(k log k)."""
        snapshot = IndexedMinHeap()
        for item, key in self._waiting.items():
            snapshot.push(item, key)
        return [snapshot.pop()[0] for _ in range(len(snapshot))]

    # -- metrics ----------------------------------------------------------

    def _metrics(self) -> Metrics:
        served = [i for i in self.incidents.values() if i.arrived_at is not None]
        m = Metrics(served=len(served), unserved=len(self.incidents) - len(served))
        if served:
            times = [i.response_time for i in served]
            m.mean_response = sum(times) / len(times)
            m.max_response = max(times)
            by_sev: dict[int, list[float]] = {}
            for i in served:
                by_sev.setdefault(i.severity, []).append(i.response_time)
            m.mean_response_by_severity = {
                s: sum(v) / len(v) for s, v in sorted(by_sev.items())
            }
        return m
