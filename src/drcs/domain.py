"""Domain objects: incidents, units and the urgency order."""

from __future__ import annotations

from dataclasses import dataclass, field

from drcs.structures.graph import Node

KINDS = ("medical", "fire", "rescue")
MIN_SEVERITY, MAX_SEVERITY = 1, 5


@dataclass
class Incident:
    """A reported emergency. Times are minutes since the start of the run."""

    id: str
    kind: str
    severity: int
    location: Node
    reported_at: float
    service_minutes: float | None = None
    status: str = "pending"  # pending -> waiting -> dispatched -> on_scene -> resolved
    unit_id: str | None = None
    dispatched_at: float | None = None
    arrived_at: float | None = None
    resolved_at: float | None = None
    route: list[Node] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown incident kind: {self.kind!r}")
        if not MIN_SEVERITY <= self.severity <= MAX_SEVERITY:
            raise ValueError(f"severity must be {MIN_SEVERITY}-{MAX_SEVERITY}")
        if self.service_minutes is None:
            self.service_minutes = 10 + 5 * self.severity

    @property
    def response_time(self) -> float | None:
        if self.arrived_at is None:
            return None
        return self.arrived_at - self.reported_at


def urgency_key(incident: Incident) -> tuple:
    """Heap key for the incident queue: smallest key is the most urgent.

    Higher severity first, then earlier report, then lower id so that ties
    are broken deterministically.
    """
    return (-incident.severity, incident.reported_at, incident.id)


@dataclass
class Unit:
    """A response vehicle or team based at a depot node."""

    id: str
    kind: str
    location: Node
    status: str = "idle"  # idle -> en_route -> on_scene -> idle
    incident_id: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown unit kind: {self.kind!r}")
        self.home = self.location
