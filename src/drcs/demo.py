"""A small hand-built city and disaster used by ``python -m drcs demo``."""

from __future__ import annotations

from drcs.domain import Incident, Unit
from drcs.structures.graph import RoadGraph

# name: (x km, y km)
PLACES = {
    "CityHospital": (0, 0),
    "Market": (2, 0),
    "OldTown": (4, 0),
    "Riverside": (6, 0),
    "FireStation": (0, 2),
    "School": (2, 2),
    "Stadium": (4, 2),
    "Harbour": (6, 2),
    "Hillview": (0, 4),
    "TechPark": (2, 4),
    "Airport": (4, 4),
    "Suburb": (6, 4),
}

# (a, b, minutes)
ROADS = [
    ("CityHospital", "Market", 4),
    ("Market", "OldTown", 5),
    ("OldTown", "Riverside", 4),
    ("FireStation", "School", 4),
    ("School", "Stadium", 3),
    ("Stadium", "Harbour", 6),
    ("Hillview", "TechPark", 5),
    ("TechPark", "Airport", 4),
    ("Airport", "Suburb", 7),
    ("CityHospital", "FireStation", 3),
    ("FireStation", "Hillview", 6),
    ("Market", "School", 3),
    ("School", "TechPark", 4),
    ("OldTown", "Stadium", 2),
    ("Stadium", "Airport", 5),
    ("Riverside", "Harbour", 3),
    ("Harbour", "Suburb", 4),
]


def demo_city() -> RoadGraph:
    g = RoadGraph()
    for name, (x, y) in PLACES.items():
        g.add_node(name, x, y)
    for a, b, minutes in ROADS:
        g.add_road(a, b, minutes)
    return g


def demo_units() -> list[Unit]:
    return [
        Unit("AMB-1", "medical", "CityHospital"),
        Unit("AMB-2", "medical", "CityHospital"),
        Unit("FIRE-1", "fire", "FireStation"),
        Unit("RES-1", "rescue", "FireStation"),
    ]


def demo_incidents() -> list[Incident]:
    return [
        Incident("INC-01", "fire", 4, "OldTown", reported_at=0),
        Incident("INC-02", "medical", 5, "Riverside", reported_at=0),
        Incident("INC-03", "medical", 2, "School", reported_at=2),
        Incident("INC-04", "rescue", 5, "Harbour", reported_at=5),
        Incident("INC-05", "medical", 3, "Airport", reported_at=6),
        Incident("INC-06", "medical", 4, "Suburb", reported_at=8),
        Incident("INC-07", "fire", 2, "TechPark", reported_at=12),
        Incident("INC-08", "rescue", 3, "Hillview", reported_at=20),
    ]


DEPOTS = ["CityHospital", "FireStation"]


def demo_scenario():
    """The demo disaster: incidents plus road damage, an escalation and a false alarm.

    - t=6: the OldTown-Riverside bridge collapses under AMB-1's planned route.
    - t=7: both roads into Suburb flood, so Suburb becomes an isolated zone and
      INC-06 there is cut off until the Harbour road is cleared at t=30.
    - t=10: INC-05 at the Airport gets worse (severity 3 -> 5).
    - t=15: INC-07 turns out to be a false alarm.
    """
    from drcs.scenario_io import City, IncidentEvent, RoadEvent, Scenario

    city = City(demo_city(), list(DEPOTS), demo_units())
    scenario = Scenario(
        demo_incidents(),
        [
            RoadEvent(6, "blocked", "OldTown", "Riverside"),
            RoadEvent(7, "blocked", "Airport", "Suburb"),
            RoadEvent(7, "blocked", "Harbour", "Suburb"),
            RoadEvent(30, "cleared", "Harbour", "Suburb"),
        ],
        [
            IncidentEvent(10, "escalated", "INC-05", 5),
            IncidentEvent(15, "cancelled", "INC-07"),
        ],
    )
    return city, scenario
