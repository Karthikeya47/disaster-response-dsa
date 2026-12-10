"""Discrete-event simulation of a disaster response.

Events live in an indexed min-heap keyed by ``(time, sequence)``: the
sequence number makes simultaneous events run in the order they were
scheduled, so a run is fully deterministic. All events that share a time are
applied before the dispatcher runs, so an incident reported at the same
instant as another is considered together with it.

Waiting incidents live in a second heap keyed by urgency.

After every batch of road changes the open network is relabelled into
connected components with union-find. A component with no depot is an
*isolated zone*; waiting incidents inside one that has no idle unit are
marked ``cut_off`` and skipped by the dispatcher, so no route search is
wasted on them, until a road reconnects the zone.

Units in flight are tracked as *trips*: the nodes already reached and the
planned upcoming nodes with their arrival times. When a road changes, every
trip is re-planned from its next safe *waypoint*: the end of the road the
unit is on, or the start of it if that very road was just blocked (the unit
turns back). The old arrival event is cancelled with the heap's O(log n)
``remove``, which is one of the reasons the event queue is an indexed heap.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from drcs.algorithms import astar as astar_module
from drcs.algorithms.connectivity import components
from drcs.algorithms.dijkstra import PathResult, dijkstra
from drcs.domain import DEFAULT_AGING_MINUTES, Incident, Unit, check_severity, urgency_key
from drcs.structures.graph import Node, RoadGraph
from drcs.structures.hash_map import HashMap
from drcs.structures.heap import IndexedMinHeap

POLICIES = ("stay", "return")
RouterFn = Callable[[RoadGraph, Node, Node], PathResult]


@dataclass
class Trip:
    """Movement of one unit along a route.

    ``trail`` holds the nodes already reached, with ``trail_times`` the time
    each was reached. ``legs`` holds the planned upcoming ``(node, time)``
    pairs; the last leg is the destination. ``event`` is the sequence number
    of the pending arrival (or stop) event so it can be cancelled.
    """

    unit_id: str
    incident_id: str | None
    trail: list[Node]
    trail_times: list[float]
    legs: list[tuple[Node, float]]
    event: int = 0
    depot: Node | None = None  # set on a trip back to a depot

    def waypoint(self, now: float) -> tuple[Node, float]:
        """The next node the unit will stand on, and when."""
        return self.legs[0] if self.legs else (self.trail[-1], now)


@dataclass
class Trace:
    """What the visualizer replays.

    ``keyframes`` maps a unit id to ``(time, x, y)`` points; the unit moves in
    a straight line between consecutive points and stands still otherwise.
    ``road_changes`` holds ``(time, action, a, b, minutes)``; ``zone_changes``
    holds ``(time, isolated zones)`` each time the set of zones changes.
    """

    keyframes: dict[str, list[tuple[float, float, float]]] = field(default_factory=dict)
    road_changes: list[tuple] = field(default_factory=list)
    zone_changes: list[tuple[float, list[list[Node]]]] = field(default_factory=list)


@dataclass
class LogEntry:
    time: float
    kind: str
    message: str


@dataclass
class Metrics:
    served: int = 0
    unserved: int = 0
    cut_off: int = 0
    cancelled: int = 0
    mean_response: float | None = None
    max_response: float | None = None
    mean_response_by_severity: dict[int, float] = field(default_factory=dict)


@dataclass
class SimResult:
    incidents: HashMap  # incident id -> Incident
    units: HashMap  # unit id -> Unit
    log: list[LogEntry]
    metrics: Metrics
    isolated_zones: list[list[Node]] = field(default_factory=list)
    trace: Trace = field(default_factory=Trace)


class Simulation:
    def __init__(
        self,
        graph: RoadGraph,
        units: list[Unit],
        strategy: Any,
        router: RouterFn = dijkstra,
        depots: list[Node] | None = None,
        aging_minutes: float | None = DEFAULT_AGING_MINUTES,
        policy: str = "stay",
    ) -> None:
        self.graph = graph
        self.strategy = strategy
        self.router = router
        self._speed: float | None = None  # cached max_speed for the A* router
        self.units = HashMap()  # unit id -> Unit
        for unit in units:
            if unit.id in self.units:
                raise KeyError(f"duplicate unit id: {unit.id!r}")
            if unit.location not in graph:
                raise KeyError(f"unit {unit.id!r} starts at unknown node {unit.location!r}")
            self.units[unit.id] = unit
        self.incidents = HashMap()  # incident id -> Incident
        self.now: float = 0.0
        self.log: list[LogEntry] = []
        self._events = IndexedMinHeap()
        self._payloads = HashMap()  # event seq -> (kind, payload)
        self._seq = 0
        self._waiting = IndexedMinHeap()
        self._trips = HashMap()  # unit id -> Trip
        self._service = HashMap()  # unit id -> pending "resolved" event seq
        self.aging_minutes = aging_minutes
        if policy not in POLICIES:
            raise ValueError(f"unknown policy {policy!r}; choose from {', '.join(POLICIES)}")
        self.policy = policy
        if depots is None:
            depots = []
            for unit in self.units.values():
                if unit.location not in depots:
                    depots.append(unit.location)
        for depot in depots:
            if depot not in graph:
                raise KeyError(f"depot at unknown node {depot!r}")
        self.depots = list(depots)
        self._zone_of = HashMap()  # node -> component index
        self._isolated: list[list[Node]] = []
        self._isolated_ids: set[int] = set()
        self._roads_changed = True
        self.trace = Trace()
        for unit in self.units.values():
            x, y = graph.coords(unit.location)
            self.trace.keyframes[unit.id] = [(0, x, y)]

    # -- scheduling -------------------------------------------------------

    def report(self, incident: Incident) -> None:
        """Schedule an incident to be reported at its ``reported_at`` time."""
        if incident.id in self.incidents:
            raise KeyError(f"duplicate incident id: {incident.id!r}")
        if incident.location not in self.graph:
            raise KeyError(f"incident {incident.id!r} at unknown node {incident.location!r}")
        self.incidents[incident.id] = incident
        self._schedule(incident.reported_at, "reported", incident.id)

    def block_road(self, time: float, u: Node, v: Node) -> None:
        """Schedule road u-v to become impassable at ``time``."""
        self._require_road(u, v)
        self._schedule(time, "road", ("blocked", u, v, None))

    def clear_road(self, time: float, u: Node, v: Node) -> None:
        """Schedule road u-v to reopen at ``time``."""
        self._require_road(u, v)
        self._schedule(time, "road", ("cleared", u, v, None))

    def reweight_road(self, time: float, u: Node, v: Node, minutes: float) -> None:
        """Schedule road u-v to take ``minutes`` to travel from ``time`` on."""
        self._require_road(u, v)
        if minutes < 0:
            raise ValueError("travel time cannot be negative")
        self._schedule(time, "road", ("reweighted", u, v, minutes))

    def escalate(self, time: float, incident_id: str, severity: int) -> None:
        """Schedule a severity change for an incident at ``time``."""
        self._require_incident(incident_id)
        check_severity(severity)
        self._schedule(time, "escalated", (incident_id, severity))

    def cancel(self, time: float, incident_id: str) -> None:
        """Schedule an incident to be called off (false alarm) at ``time``."""
        self._require_incident(incident_id)
        self._schedule(time, "cancelled", incident_id)

    def _require_incident(self, incident_id: str) -> None:
        if incident_id not in self.incidents:
            raise KeyError(f"unknown incident: {incident_id!r}")

    def _key(self, inc: Incident) -> tuple:
        return urgency_key(inc, self.aging_minutes)

    def _require_road(self, u: Node, v: Node) -> None:
        if not self.graph.has_road(u, v):
            raise KeyError(f"no road between {u!r} and {v!r}")

    def _schedule(self, time: float, kind: str, payload: Any) -> int:
        self._seq += 1
        self._payloads[self._seq] = (kind, payload)
        self._events.push(self._seq, (time, self._seq))
        return self._seq

    def _cancel(self, seq: int) -> None:
        self._events.remove(seq)
        del self._payloads[seq]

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
            if self._roads_changed:
                self._relabel_zones()
            self._dispatch()
        if self._roads_changed:
            self._relabel_zones()
        return SimResult(
            self.incidents,
            self.units,
            self.log,
            self._metrics(),
            [list(z) for z in self._isolated],
            self.trace,
        )

    def _record(self, kind: str, message: str) -> None:
        self.log.append(LogEntry(self.now, kind, message))

    # -- event handlers ---------------------------------------------------

    def _on_reported(self, incident_id: str) -> None:
        inc = self.incidents[incident_id]
        if inc.status == "cancelled":  # called off before it was reported
            self._record("cancelled", f"{inc.id} was called off before it was reported")
            return
        inc.status = "waiting"
        self._waiting.push(inc.id, self._key(inc))
        self._record(
            "reported", f"{inc.id} reported: {inc.kind} severity {inc.severity} at {inc.location}"
        )

    def _on_road(self, change: tuple) -> None:
        action, u, v, minutes = change
        self.trace.road_changes.append((self.now, action, u, v, minutes))
        if action == "blocked":
            self.graph.block(u, v)
            self._record("blocked", f"road {u} - {v} blocked")
        elif action == "cleared":
            self.graph.unblock(u, v)
            self._record("cleared", f"road {u} - {v} cleared")
        else:
            self.graph.set_weight(u, v, minutes)
            self._record("reweighted", f"road {u} - {v} now takes {minutes:g} min")
        self._roads_changed = True
        self._speed = None  # a cleared or faster road can raise the A* bound
        for unit_id in list(self._trips):
            self._replan(self._trips[unit_id])

    def _route(self, source: Node, target: Node) -> PathResult:
        """One router call. For A*, the fastest-road scan runs once per road state.

        O(route search); the first A* query after a road change adds O(V + E).
        """
        if self.router is astar_module.astar:
            if self._speed is None:
                self._speed = astar_module.max_speed(self.graph)
            return astar_module.astar(self.graph, source, target, self._speed)
        return self.router(self.graph, source, target)

    # -- isolated zones -----------------------------------------------------

    def _relabel_zones(self) -> None:
        """Recompute components and isolated zones. O(V + E alpha(V))."""
        self._roads_changed = False
        old = {tuple(z) for z in self._isolated}
        depot_set = set(self.depots)
        self._zone_of = HashMap()
        self._isolated, self._isolated_ids = [], set()
        for idx, comp in enumerate(components(self.graph)):
            for node in comp:
                self._zone_of[node] = idx
            if not any(n in depot_set for n in comp):
                self._isolated.append(comp)
                self._isolated_ids.add(idx)
        new = {tuple(z) for z in self._isolated}
        if new != old or not self.trace.zone_changes:
            self.trace.zone_changes.append((self.now, [list(z) for z in self._isolated]))
        for zone in self._isolated:
            if tuple(zone) not in old:
                self._record("isolated", f"cut off from every depot: {_names(zone)}")
        for zone in sorted(old - new, key=lambda z: str(z[0])):
            self._record("reconnected", f"reachable again: {_names(zone)}")

    def _is_cut_off(self, incident: Incident, idle: list[Unit]) -> bool:
        zone = self._zone_of[incident.location]
        if zone not in self._isolated_ids:
            return False
        return not any(self._zone_of[u.location] == zone for u in idle)

    def _on_arrived(self, unit_id: str) -> None:
        unit = self.units[unit_id]
        inc = self.incidents[unit.incident_id]
        trip = self._finish_trip(unit_id)
        inc.route = trip.trail
        unit.location = inc.location
        unit.status = "on_scene"
        inc.status = "on_scene"
        inc.arrived_at = self.now
        self._record(
            "arrived", f"{unit.id} arrived at {inc.id} (response {inc.response_time:g} min)"
        )
        self._service[unit.id] = self._schedule(self.now + inc.service_minutes, "resolved", unit.id)

    def _on_resolved(self, unit_id: str) -> None:
        del self._service[unit_id]
        unit = self.units[unit_id]
        inc = self.incidents[unit.incident_id]
        inc.status = "resolved"
        inc.resolved_at = self.now
        unit.status = "idle"
        unit.incident_id = None
        self._record("resolved", f"{inc.id} resolved by {unit.id}")
        if self.policy == "return":
            self._start_return(unit)

    def _on_returned(self, unit_id: str) -> None:
        unit = self.units[unit_id]
        trip = self._finish_trip(unit_id)
        unit.location = trip.depot
        unit.status = "idle"
        self._record("returned", f"{unit.id} back at depot {trip.depot}")

    def _on_stopped(self, unit_id: str) -> None:
        """A unit taken off its incident has reached the node where it stops."""
        unit = self.units[unit_id]
        trip = self._finish_trip(unit_id)
        unit.location = trip.trail[-1]
        unit.status = "idle"
        self._record("stopped", f"{unit.id} stopped at {unit.location} and is free")
        if self.policy == "return":
            self._start_return(unit)

    def _on_escalated(self, change: tuple[str, int]) -> None:
        incident_id, severity = change
        inc = self.incidents[incident_id]
        if inc.status in ("resolved", "cancelled"):
            return
        old, inc.severity = inc.severity, severity
        if inc.id in self._waiting:
            self._waiting.update(inc.id, self._key(inc))
        self._record("escalated", f"{inc.id} severity {old} -> {severity}")

    def _on_cancelled(self, incident_id: str) -> None:
        inc = self.incidents[incident_id]
        if inc.status in ("resolved", "cancelled", "pending"):
            if inc.status == "pending":
                inc.status = "cancelled"  # called off before it was even reported
                inc.cancelled_at = self.now
            return
        freed: Unit | None = None  # a unit left idle on scene by the call-off
        if inc.id in self._waiting:
            self._waiting.remove(inc.id)
        elif inc.status == "dispatched":
            trip = self._trips[inc.unit_id]
            self._advance(trip)
            waypoint, wp_time = trip.legs[0] if trip.legs else (trip.trail[-1], self.now)
            self._stop_trip(trip, waypoint, wp_time)
        elif inc.status == "on_scene":
            freed = self.units[inc.unit_id]
            self._cancel(self._service.pop(freed.id))
            freed.status = "idle"
            freed.incident_id = None
        inc.status = "cancelled"
        inc.cancelled_at = self.now
        self._record("cancelled", f"{inc.id} called off")
        if freed is not None and self.policy == "return":
            self._start_return(freed)

    # -- trips --------------------------------------------------------------

    def _start_trip(self, unit: Unit, incident: Incident, path: list[Node]) -> float:
        old = self._trips.get(unit.id)
        if old is not None:  # redirected while returning to a depot
            self._advance(old)
            self._cancel(old.event)
            waypoint, start = old.waypoint(self.now)
            legs = [(waypoint, start)] + self._legs(path, start)
            trip = Trip(unit.id, incident.id, old.trail, old.trail_times, legs)
            trip.event = self._schedule(legs[-1][1], "arrived", unit.id)
            self._trips[unit.id] = trip
            return legs[-1][1]
        self._hold(unit)
        legs = self._legs(path, self.now) or [(path[0], self.now)]  # already on scene
        trip = Trip(unit.id, incident.id, [path[0]], [self.now], legs)
        trip.event = self._schedule(trip.legs[-1][1], "arrived", unit.id)
        self._trips[unit.id] = trip
        return trip.legs[-1][1]

    def _legs(self, path: list[Node], start: float) -> list[tuple[Node, float]]:
        legs, t = [], start
        for a, b in zip(path, path[1:], strict=False):
            t += self.graph.weight(a, b)
            legs.append((b, t))
        return legs

    def _advance(self, trip: Trip) -> None:
        """Move legs whose time has passed into the trail."""
        while trip.legs and trip.legs[0][1] <= self.now:
            node, t = trip.legs.pop(0)
            self._keyframe(trip.unit_id, t, *self.graph.coords(node))
            if node == trip.trail[-1]:
                trip.trail_times[-1] = t  # finished turning back
            else:
                trip.trail.append(node)
                trip.trail_times.append(t)

    def _keyframe(self, unit_id: str, t: float, x: float, y: float) -> None:
        frames = self.trace.keyframes[unit_id]
        if frames[-1] != (t, x, y):
            frames.append((t, x, y))

    def _hold(self, unit: Unit) -> None:
        """Pin a unit that has been standing still up to now, before it moves."""
        self._keyframe(unit.id, self.now, *self.graph.coords(unit.location))

    def _finish_trip(self, unit_id: str) -> Trip:
        trip = self._trips.pop(unit_id)
        self._advance(trip)
        return trip

    def _start_return(self, unit: Unit) -> None:
        """Send an idle unit to its nearest reachable depot. O(D route searches)."""
        if unit.location in self.depots:
            return
        best: PathResult | None = None
        for depot in self.depots:
            result = self._route(unit.location, depot)
            if result.distance < (best.distance if best else float("inf")):
                best = result
        if best is None:
            return  # no depot reachable: wait on scene
        self._hold(unit)
        trip = Trip(unit.id, None, [unit.location], [self.now], self._legs(best.path, self.now))
        trip.depot = best.path[-1]
        trip.event = self._schedule(trip.legs[-1][1], "returned", unit.id)
        self._trips[unit.id] = trip
        unit.status = "returning"
        self._record("returning", f"{unit.id} heading to depot {trip.depot}")

    def _stop_trip(self, trip: Trip, waypoint: Node, wp_time: float) -> None:
        """Take a unit off its incident; it becomes free on reaching ``waypoint``."""
        self._cancel(trip.event)
        trip.legs = [(waypoint, wp_time)]
        trip.incident_id = None
        trip.depot = None
        trip.event = self._schedule(wp_time, "stopped", trip.unit_id)
        self.units[trip.unit_id].incident_id = None

    def _replan(self, trip: Trip) -> None:
        """Re-route a trip after a road change. O(route search)."""
        self._advance(trip)
        if not trip.legs or (trip.incident_id is None and trip.depot is None):
            return  # arriving this instant, or already heading to a stop
        here = trip.trail[-1]
        next_node, next_time = trip.legs[0]
        if self.graph.has_road(here, next_node) and self.graph.is_blocked(here, next_node):
            # the road under the unit closed: drive back the way it came
            waypoint, wp_time = here, self.now + (self.now - trip.trail_times[-1])
            share = (self.now - trip.trail_times[-1]) / max(next_time - trip.trail_times[-1], 1e-9)
            (x1, y1), (x2, y2) = self.graph.coords(here), self.graph.coords(next_node)
            self._keyframe(trip.unit_id, self.now, x1 + (x2 - x1) * share, y1 + (y2 - y1) * share)
        else:
            waypoint, wp_time = next_node, next_time
        unit = self.units[trip.unit_id]
        if trip.incident_id is None:
            self._replan_return(trip, unit, waypoint, wp_time)
            return
        inc = self.incidents[trip.incident_id]
        result = self._route(waypoint, inc.location)
        if result.distance == float("inf"):
            self._stop_trip(trip, waypoint, wp_time)
            inc.status = "waiting"
            inc.unit_id = None
            inc.dispatched_at = None
            self._waiting.push(inc.id, self._key(inc))
            self._record("abandoned", f"{unit.id} cannot reach {inc.id}; it returns to the queue")
            return
        new_legs = [(waypoint, wp_time)] + self._legs(result.path, wp_time)
        if new_legs == trip.legs:
            return
        self._cancel(trip.event)
        trip.legs = new_legs
        trip.event = self._schedule(new_legs[-1][1], "arrived", unit.id)
        self._record(
            "rerouted",
            f"{unit.id} -> {inc.id} now via {' > '.join(map(str, result.path))}"
            f", arriving t={new_legs[-1][1]:g}",
        )

    def _replan_return(self, trip: Trip, unit: Unit, waypoint: Node, wp_time: float) -> None:
        result = self._route(waypoint, trip.depot)
        if result.distance == float("inf"):
            self._stop_trip(trip, waypoint, wp_time)
            unit.status = "en_route"  # not free until it reaches the waypoint
            self._record("stopped", f"{unit.id} cannot reach depot; stopping at {waypoint}")
            return
        new_legs = [(waypoint, wp_time)] + self._legs(result.path, wp_time)
        if new_legs != trip.legs:
            self._cancel(trip.event)
            trip.legs = new_legs
            trip.event = self._schedule(new_legs[-1][1], "returned", unit.id)

    # -- dispatch ---------------------------------------------------------

    def _dispatch(self) -> None:
        if not self._waiting:
            return
        idle = []
        for u in self.units.values():
            if u.status == "returning":
                # a returning unit is offered from the next node it reaches; legs
                # already passed must first move into the trail or the waypoint is stale
                trip = self._trips[u.id]
                self._advance(trip)
                u.location = trip.waypoint(self.now)[0]
                idle.append(u)
            elif u.status == "idle":
                idle.append(u)
        waiting = []
        for inc in (self.incidents[i] for i in self._waiting_in_order()):
            if self._is_cut_off(inc, idle):
                if inc.status != "cut_off":
                    inc.status = "cut_off"
                    self._record("cut_off", f"{inc.id} at {inc.location} is cut off by road damage")
                continue
            inc.status = "waiting"
            waiting.append(inc)
        if not idle or not waiting:
            return

        for a in self.strategy.choose(waiting, idle, self._route):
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
            self._start_trip(unit, inc, a.route.path)

    def _waiting_in_order(self) -> list[str]:
        """Incident ids in urgency order without disturbing the queue. O(k log k)."""
        snapshot = IndexedMinHeap()
        for item, key in self._waiting.items():
            snapshot.push(item, key)
        return [snapshot.pop()[0] for _ in range(len(snapshot))]

    # -- metrics ----------------------------------------------------------

    def _metrics(self) -> Metrics:
        served = [
            i
            for i in self.incidents.values()
            if i.arrived_at is not None and i.status != "cancelled"
        ]
        m = Metrics(
            served=len(served),
            unserved=len(self.incidents) - len(served),
            cut_off=sum(1 for i in self.incidents.values() if i.status == "cut_off"),
            cancelled=sum(1 for i in self.incidents.values() if i.status == "cancelled"),
        )
        m.unserved -= m.cancelled
        if served:
            times = [i.response_time for i in served]
            m.mean_response = sum(times) / len(times)
            m.max_response = max(times)
            by_sev: dict[int, list[float]] = {}
            for i in served:
                by_sev.setdefault(i.severity, []).append(i.response_time)
            m.mean_response_by_severity = {s: sum(v) / len(v) for s, v in sorted(by_sev.items())}
        return m


def _names(zone: list[Node], limit: int = 6) -> str:
    shown = ", ".join(map(str, zone[:limit]))
    more = len(zone) - limit
    return f"{shown} (+{more} more)" if more > 0 else shown
