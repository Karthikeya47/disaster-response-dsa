"""Domain objects: incidents, units and the urgency order."""

from __future__ import annotations

from dataclasses import dataclass, field

from drcs.structures.graph import Node

KINDS = ("medical", "fire", "rescue")
MIN_SEVERITY, MAX_SEVERITY = 1, 5


def check_severity(severity: int) -> None:
    """Raise ValueError unless ``severity`` is an integer from 1 to 5. O(1)."""
    if isinstance(severity, bool) or not isinstance(severity, int):
        raise ValueError(f"severity must be an integer {MIN_SEVERITY}-{MAX_SEVERITY}")
    if not MIN_SEVERITY <= severity <= MAX_SEVERITY:
        raise ValueError(f"severity must be {MIN_SEVERITY}-{MAX_SEVERITY}")


@dataclass
class Incident:
    """A reported emergency. Times are minutes since the start of the run."""

    id: str
    kind: str
    severity: int
    location: Node
    reported_at: float
    service_minutes: float | None = None
    status: str = "pending"  # pending, waiting, cut_off, dispatched, on_scene, resolved, cancelled
    unit_id: str | None = None
    dispatched_at: float | None = None
    arrived_at: float | None = None
    resolved_at: float | None = None
    cancelled_at: float | None = None
    route: list[Node] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown incident kind: {self.kind!r}")
        check_severity(self.severity)
        if self.service_minutes is None:
            self.service_minutes = 10 + 5 * self.severity

    @property
    def response_time(self) -> float | None:
        if self.arrived_at is None:
            return None
        return self.arrived_at - self.reported_at


DEFAULT_AGING_MINUTES = 20.0


def urgency_key(incident: Incident, aging_minutes: float | None = DEFAULT_AGING_MINUTES) -> tuple:
    """Heap key for the incident queue: smallest key is the most urgent.

    With aging, effective severity is ``severity + waited / aging_minutes``:
    every ``aging_minutes`` of waiting counts as one more severity level, so
    a minor incident cannot be starved by a stream of worse ones. Comparing
    two incidents at the same moment ``now``, the ``now`` term cancels, so
    the order is fixed by ``reported_at - severity * aging_minutes`` and the
    key never has to be refreshed while the incident waits. Ties break by
    report time, then id. Without aging (``None``) the order is severity,
    then report time, then id. O(1).
    """
    if aging_minutes is None:
        return (-incident.severity, incident.reported_at, incident.id)
    return (
        incident.reported_at - incident.severity * aging_minutes,
        incident.reported_at,
        incident.id,
    )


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
