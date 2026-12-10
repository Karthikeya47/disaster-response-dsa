"""Roads blocked, cleared and reweighted while units are on the move.

City used by every test (minutes on each road):

    H --5-- A --5-- X
    |               |
    8               8
    |               |
    +-------B-------+
"""

import pytest

from drcs.domain import Incident, Unit
from drcs.simulation import Simulation
from drcs.strategies import PriorityGreedy
from drcs.structures.graph import RoadGraph


def city() -> RoadGraph:
    g = RoadGraph()
    for n, xy in {"H": (0, 0), "A": (1, 1), "X": (2, 0), "B": (1, -1)}.items():
        g.add_node(n, *xy)
    g.add_road("H", "A", 5)
    g.add_road("A", "X", 5)
    g.add_road("H", "B", 8)
    g.add_road("B", "X", 8)
    return g


def sim_with_one_call() -> Simulation:
    sim = Simulation(city(), [Unit("amb", "medical", "H")], PriorityGreedy())
    sim.report(Incident("i1", "medical", 3, "X", reported_at=0))
    return sim


def test_without_road_events_unit_takes_the_short_route():
    result = sim_with_one_call().run()
    assert result.incidents["i1"].arrived_at == 10


def test_road_ahead_blocked_unit_finishes_current_road_then_detours():
    sim = sim_with_one_call()
    sim.block_road(2, "A", "X")
    i1 = sim.run().incidents["i1"]
    # reaches A at 5, then A>H>B>X = 5 + 5 + 8 + 8
    assert i1.arrived_at == 26


def test_road_under_unit_blocked_unit_turns_back():
    sim = sim_with_one_call()
    sim.block_road(2, "H", "A")
    i1 = sim.run().incidents["i1"]
    # 2 minutes back to H at t=4, then H>B>X = 16
    assert i1.arrived_at == 20


def test_slower_road_ahead_triggers_reroute():
    sim = sim_with_one_call()
    sim.reweight_road(2, "A", "X", 100)
    assert sim.run().incidents["i1"].arrived_at == 26


def test_road_blocked_before_dispatch_is_never_used():
    sim = sim_with_one_call()
    sim.block_road(0, "A", "X")
    i1 = sim.run().incidents["i1"]
    assert i1.route == ["H", "B", "X"]
    assert i1.arrived_at == 16


def test_unit_with_no_route_left_stops_and_incident_waits_for_a_road_to_clear():
    sim = sim_with_one_call()
    sim.block_road(2, "A", "X")
    sim.block_road(2, "B", "X")
    sim.clear_road(50, "A", "X")
    result = sim.run()
    i1 = result.incidents["i1"]
    # unit parks at A at t=5; road clears at 50; A>X takes 5
    assert i1.arrived_at == 55
    assert result.units["amb"].location == "X"


def test_incident_cut_off_for_the_whole_run_is_unserved():
    sim = sim_with_one_call()
    sim.block_road(2, "A", "X")
    sim.block_road(2, "B", "X")
    result = sim.run()
    assert result.metrics.unserved == 1
    assert result.units["amb"].location == "A"
    assert result.units["amb"].status == "idle"


def test_clearing_a_road_lets_an_en_route_unit_take_a_shortcut():
    sim = Simulation(city(), [Unit("amb", "medical", "B")], PriorityGreedy())
    sim.report(Incident("i1", "medical", 3, "A", reported_at=0))
    sim.block_road(0, "A", "X")
    sim.block_road(0, "H", "A")
    sim.clear_road(1, "A", "X")
    # dispatched at 0: no route (A cut off), so the unit waits.
    # at t=1 A>X opens: B>X>A = 13, arriving at 14.
    assert sim.run().incidents["i1"].arrived_at == 14


def test_road_events_appear_in_the_log():
    sim = sim_with_one_call()
    sim.block_road(2, "A", "X")
    sim.clear_road(3, "A", "X")
    kinds = [e.kind for e in sim.run().log]
    assert "blocked" in kinds
    assert "cleared" in kinds
    assert "rerouted" in kinds


def test_road_event_on_missing_road_is_rejected_when_scheduled():
    sim = sim_with_one_call()
    with pytest.raises(KeyError):
        sim.block_road(1, "H", "X")
    with pytest.raises(ValueError):
        sim.reweight_road(1, "H", "A", -3)


def test_blocking_twice_is_harmless():
    sim = sim_with_one_call()
    sim.block_road(2, "A", "X")
    sim.block_road(3, "A", "X")
    assert sim.run().incidents["i1"].arrived_at == 26
