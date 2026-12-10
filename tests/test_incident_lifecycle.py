"""Aging, escalation and cancellation of incidents.

H --5-- A --5-- B
"""

import pytest

from drcs.domain import Incident, Unit, urgency_key
from drcs.simulation import Simulation
from drcs.strategies import PriorityGreedy
from drcs.structures.graph import RoadGraph


def city() -> RoadGraph:
    g = RoadGraph()
    for i, n in enumerate("HAB"):
        g.add_node(n, i, 0)
    g.add_road("H", "A", 5)
    g.add_road("A", "B", 5)
    return g


def sim(aging=20) -> Simulation:
    return Simulation(city(), [Unit("amb", "medical", "H")], PriorityGreedy(), aging_minutes=aging)


def test_aging_key_lets_a_long_wait_outrank_higher_severity():
    old_minor = Incident("old", "medical", 1, "A", reported_at=0)
    new_major = Incident("new", "medical", 3, "A", reported_at=50)
    assert urgency_key(old_minor, 20) < urgency_key(new_major, 20)
    assert urgency_key(old_minor, None) > urgency_key(new_major, None)


def stream(s: Simulation) -> None:
    s.report(Incident("minor", "medical", 1, "B", reported_at=0))
    for k in range(8):
        s.report(Incident(f"s{k}", "medical", 3, "A", reported_at=k * 10))


def test_with_aging_a_minor_incident_is_not_starved():
    s = sim(aging=20)
    stream(s)
    result = s.run()
    minor = result.incidents["minor"]
    later = [i for i in result.incidents.values() if i.id != "minor"]
    assert any(i.dispatched_at > minor.dispatched_at for i in later)


def test_without_aging_the_minor_incident_waits_for_the_whole_stream():
    s = sim(aging=None)
    stream(s)
    result = s.run()
    minor = result.incidents["minor"]
    assert all(
        i.dispatched_at < minor.dispatched_at for i in result.incidents.values() if i.id != "minor"
    )


def test_escalation_moves_an_incident_ahead_in_the_queue():
    s = sim(aging=None)
    s.report(Incident("busy", "medical", 5, "A", reported_at=0))
    s.report(Incident("x", "medical", 3, "A", reported_at=1))
    s.report(Incident("y", "medical", 2, "B", reported_at=1))
    s.escalate(2, "y", 5)
    result = s.run()
    assert result.incidents["y"].severity == 5
    assert result.incidents["y"].dispatched_at < result.incidents["x"].dispatched_at
    assert "escalated" in [e.kind for e in result.log]


def test_cancelling_a_waiting_incident_removes_it_from_the_queue():
    s = sim()
    s.report(Incident("busy", "medical", 5, "A", reported_at=0))
    s.report(Incident("false-alarm", "medical", 3, "B", reported_at=1))
    s.cancel(2, "false-alarm")
    result = s.run()
    fa = result.incidents["false-alarm"]
    assert fa.status == "cancelled"
    assert fa.unit_id is None
    assert result.metrics.cancelled == 1
    assert result.metrics.unserved == 0


def test_cancelling_an_incident_en_route_frees_the_unit_at_its_next_node():
    s = sim()
    s.report(Incident("i1", "medical", 3, "B", reported_at=0))
    s.report(Incident("i2", "medical", 2, "H", reported_at=1))
    s.cancel(2, "i1")
    result = s.run()
    assert result.incidents["i1"].status == "cancelled"
    # amb was heading H>A>B; it stops at A at t=5 and then serves i2 at H
    assert result.incidents["i2"].dispatched_at == 5
    assert result.incidents["i2"].arrived_at == 10


def test_cancelling_an_incident_on_scene_frees_the_unit_immediately():
    s = sim()
    s.report(Incident("i1", "medical", 3, "A", reported_at=0))
    s.report(Incident("i2", "medical", 3, "B", reported_at=0))
    s.cancel(7, "i1")
    result = s.run()
    assert result.incidents["i1"].status == "cancelled"
    assert result.incidents["i1"].resolved_at is None
    assert result.incidents["i2"].dispatched_at == 7


def test_cancelling_a_resolved_incident_changes_nothing():
    s = sim()
    s.report(Incident("i1", "medical", 3, "A", reported_at=0))
    s.cancel(100, "i1")
    result = s.run()
    assert result.incidents["i1"].status == "resolved"


def test_incident_events_for_unknown_ids_or_bad_severity_are_rejected():
    s = sim()
    s.report(Incident("i1", "medical", 3, "A", reported_at=0))
    with pytest.raises(KeyError):
        s.cancel(1, "ghost")
    with pytest.raises(KeyError):
        s.escalate(1, "ghost", 4)
    with pytest.raises(ValueError):
        s.escalate(1, "i1", 9)


def test_incident_cancelled_on_scene_counts_as_cancelled_not_served():
    s = sim()
    s.report(Incident("i1", "medical", 3, "A", reported_at=0))
    s.cancel(7, "i1")
    m = s.run().metrics
    assert (m.served, m.unserved, m.cancelled) == (0, 0, 1)


def test_cancelled_incident_records_when_it_was_called_off():
    s = sim()
    s.report(Incident("i1", "medical", 3, "B", reported_at=0))
    s.cancel(2, "i1")
    assert s.run().incidents["i1"].cancelled_at == 2
