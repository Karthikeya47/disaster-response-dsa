"""Areas cut off from every depot by road damage.

H(depot) --5-- A --5-- X --2-- Y
"""

from drcs.algorithms.dijkstra import dijkstra
from drcs.domain import Incident, Unit
from drcs.simulation import Simulation
from drcs.strategies import PriorityGreedy
from drcs.structures.graph import RoadGraph


def city() -> RoadGraph:
    g = RoadGraph()
    for i, n in enumerate("HAXY"):
        g.add_node(n, i, 0)
    g.add_road("H", "A", 5)
    g.add_road("A", "X", 5)
    g.add_road("X", "Y", 2)
    return g


def make_sim(router=dijkstra) -> Simulation:
    sim = Simulation(city(), [Unit("amb", "medical", "H")], PriorityGreedy(), router=router)
    sim.report(Incident("i1", "medical", 3, "X", reported_at=1))
    return sim


def test_incident_in_cut_off_area_is_flagged_and_unserved():
    sim = make_sim()
    sim.block_road(0, "A", "X")
    result = sim.run()
    assert result.incidents["i1"].status == "cut_off"
    assert result.metrics.cut_off == 1
    assert result.metrics.unserved == 1
    assert result.isolated_zones == [["X", "Y"]]


def test_cut_off_incident_is_served_once_the_road_clears():
    sim = make_sim()
    sim.block_road(0, "A", "X")
    sim.clear_road(20, "A", "X")
    result = sim.run()
    assert result.incidents["i1"].arrived_at == 30
    assert result.metrics.cut_off == 0
    assert result.isolated_zones == []


def test_zone_changes_are_logged():
    sim = make_sim()
    sim.block_road(0, "A", "X")
    sim.clear_road(20, "A", "X")
    log = sim.run().log
    kinds = [e.kind for e in log]
    assert kinds.index("isolated") < kinds.index("cut_off") < kinds.index("reconnected")
    isolated = next(e for e in log if e.kind == "isolated")
    assert "X" in isolated.message and "Y" in isolated.message


def test_dispatcher_does_not_search_routes_into_a_cut_off_area():
    calls = []

    def counting_router(graph, source, target):
        calls.append(target)
        return dijkstra(graph, source, target)

    sim = make_sim(counting_router)
    sim.block_road(0, "A", "X")
    sim.run()
    assert "X" not in calls


def test_depots_default_to_unit_start_locations_and_can_be_given():
    sim = Simulation(city(), [Unit("amb", "medical", "H")], PriorityGreedy(), depots=["Y"])
    sim.report(Incident("i1", "medical", 3, "A", reported_at=1))
    sim.block_road(0, "A", "X")
    result = sim.run()
    # with the only depot at Y, the H-A side is the isolated zone, but the
    # ambulance is idle inside it, so the incident is still served
    assert result.isolated_zones == [["H", "A"]]
    assert result.incidents["i1"].arrived_at == 6


def test_cut_off_is_flagged_even_while_every_unit_is_busy():
    sim = make_sim()
    sim.report(Incident("busy", "medical", 5, "A", reported_at=0))
    sim.block_road(0, "A", "X")
    log = sim.run().log
    cut = next(e for e in log if e.kind == "cut_off")
    assert cut.time == 1
