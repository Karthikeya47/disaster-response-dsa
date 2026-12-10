"""The movement trace the visualizer replays.

H(0,0) --5-- A(1,0) --5-- X(2,0)
"""

from drcs.domain import Incident, Unit
from drcs.simulation import Simulation
from drcs.strategies import PriorityGreedy
from drcs.structures.graph import RoadGraph


def city() -> RoadGraph:
    g = RoadGraph()
    for i, n in enumerate("HAX"):
        g.add_node(n, i, 0)
    g.add_road("H", "A", 5)
    g.add_road("A", "X", 5)
    return g


def sim() -> Simulation:
    s = Simulation(city(), [Unit("amb", "medical", "H")], PriorityGreedy())
    s.report(Incident("i1", "medical", 3, "X", reported_at=0))
    return s


def test_unit_keyframes_follow_its_route():
    trace = sim().run().trace
    assert trace.keyframes["amb"] == [(0, 0.0, 0.0), (5, 1.0, 0.0), (10, 2.0, 0.0)]


def test_turning_back_mid_road_records_the_turning_point():
    s = sim()
    s.block_road(2, "H", "A")
    trace = s.run().trace
    # 2 minutes into a 5-minute road: 40% of the way to A, then back to H at 4
    assert trace.keyframes["amb"] == [(0, 0.0, 0.0), (2, 0.4, 0.0), (4, 0.0, 0.0)]


def test_road_and_zone_changes_are_recorded():
    s = sim()
    s.block_road(1, "A", "X")
    s.clear_road(9, "A", "X")
    trace = s.run().trace
    assert trace.road_changes == [(1, "blocked", "A", "X", None), (9, "cleared", "A", "X", None)]
    assert trace.zone_changes == [(0, []), (1, [["X"]]), (9, [])]


def test_keyframes_never_go_back_in_time_on_generated_disasters():
    from drcs.algorithms.dijkstra import dijkstra
    from drcs.generate import generate_city, generate_scenario
    from drcs.scenario_io import build_simulation

    for seed in range(12):
        city = generate_city(8, seed)
        scen = generate_scenario(
            city, seed, incidents=30, road_events=15, escalations=3, cancellations=3
        )
        policy = "return" if seed % 2 else "stay"
        trace = build_simulation(city, scen, PriorityGreedy(), dijkstra, policy=policy).run().trace
        for frames in trace.keyframes.values():
            times = [t for t, _, _ in frames]
            assert times == sorted(times), seed
