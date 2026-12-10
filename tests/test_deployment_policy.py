"""Units staying on scene or returning to a depot after an incident.

H(depot) --5-- A --5-- B
"""

import pytest

from drcs.domain import Incident, Unit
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


def sim(policy: str) -> Simulation:
    s = Simulation(city(), [Unit("amb", "medical", "H")], PriorityGreedy(), policy=policy)
    s.report(Incident("i1", "medical", 3, "A", reported_at=0))  # arrive 5, resolved 30
    return s


def test_stay_policy_leaves_the_unit_on_scene():
    result = sim("stay").run()
    assert result.units["amb"].location == "A"


def test_return_policy_drives_the_unit_back_to_the_nearest_depot():
    result = sim("return").run()
    unit = result.units["amb"]
    assert unit.location == "H"
    assert unit.status == "idle"
    log = [(e.time, e.kind) for e in result.log]
    assert (30, "returning") in log
    assert (35, "returned") in log


def test_returning_unit_can_be_redirected_to_a_new_incident():
    s = sim("return")
    s.report(Incident("i2", "medical", 3, "B", reported_at=32))
    result = s.run()
    i2 = result.incidents["i2"]
    # heading to H, reaches it at 35, then H>A>B = 10
    assert i2.dispatched_at == 32
    assert i2.arrived_at == 45
    assert i2.route == ["A", "H", "A", "B"]


def test_unit_resolving_at_a_depot_does_not_travel():
    s = Simulation(city(), [Unit("amb", "medical", "H")], PriorityGreedy(), policy="return")
    s.report(Incident("i1", "medical", 3, "H", reported_at=0))
    kinds = [e.kind for e in s.run().log]
    assert "returning" not in kinds


def test_return_trip_reacts_to_road_damage():
    s = sim("return")
    s.block_road(31, "H", "A")
    result = s.run()
    # on H-A when it closes: turns back to A at 32 and has no way home
    unit = result.units["amb"]
    assert unit.location == "A"
    assert unit.status == "idle"


def test_unknown_policy_is_rejected():
    with pytest.raises(ValueError):
        Simulation(city(), [], PriorityGreedy(), policy="teleport")


def test_return_policy_sends_a_unit_home_when_its_incident_is_cancelled_on_scene():
    s = sim("return")
    s.cancel(10, "i1")  # unit on scene at A since 5
    result = s.run()
    log = [(e.time, e.kind) for e in result.log]
    assert (10, "returning") in log
    assert (15, "returned") in log
    assert result.units["amb"].location == "H"


def test_return_policy_sends_a_stopped_unit_home():
    s = sim("return")
    s.cancel(2, "i1")  # unit en route H>A, stops on reaching A at 5
    result = s.run()
    log = [(e.time, e.kind) for e in result.log]
    assert (5, "stopped") in log
    assert (5, "returning") in log
    assert (10, "returned") in log
    assert result.units["amb"].location == "H"


def test_stay_policy_leaves_a_stopped_unit_where_it_stopped():
    s = sim("stay")
    s.cancel(2, "i1")
    assert s.run().units["amb"].location == "A"
