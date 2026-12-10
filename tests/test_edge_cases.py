"""Edge cases, one named test each, all through public interfaces.

``docs/EDGE_CASES.md`` lists the defined behaviour of every case in this file
and points back to the test that pins it down.
"""

import json

import pytest

from drcs.algorithms.astar import astar
from drcs.algorithms.connectivity import bfs_reachable, components, isolated_zones
from drcs.algorithms.dijkstra import dijkstra
from drcs.cli import main
from drcs.domain import Incident, Unit
from drcs.scenario_io import (
    City,
    IncidentEvent,
    RoadEvent,
    Scenario,
    build_simulation,
    city_from_dict,
    load_city,
    load_scenario,
    save_city,
    save_scenario,
    scenario_from_dict,
)
from drcs.simulation import Simulation
from drcs.strategies import STRATEGIES, PriorityGreedy
from drcs.structures.graph import RoadGraph
from drcs.structures.hash_map import HashMap
from drcs.structures.heap import IndexedMinHeap
from drcs.structures.ring_queue import RingQueue
from drcs.structures.union_find import UnionFind

INF = float("inf")


def line_city(weights=(5, 5, 10)) -> RoadGraph:
    """H --5-- M --5-- F --10-- X, laid out on the x axis."""
    g = RoadGraph()
    for i, n in enumerate("HMFX"):
        g.add_node(n, i, 0)
    for (a, b), w in zip((("H", "M"), ("M", "F"), ("F", "X")), weights, strict=True):
        g.add_road(a, b, w)
    return g


def sim_on(graph, units, **options) -> Simulation:
    return Simulation(graph, units, PriorityGreedy(), **options)


def medic(location="H", uid="amb") -> Unit:
    return Unit(uid, "medical", location)


def incident(iid="i1", location="X", at=0, kind="medical", severity=3) -> Incident:
    return Incident(iid, kind, severity, location, at)


def kinds_in_log(result, kind):
    return [e.message for e in result.log if e.kind == kind]


# -- empty structures ---------------------------------------------------------


def test_empty_heap_pop_and_peek_raise_index_error():
    heap = IndexedMinHeap()
    assert len(heap) == 0
    assert not heap
    with pytest.raises(IndexError):
        heap.pop()
    with pytest.raises(IndexError):
        heap.peek()


def test_empty_heap_remove_update_and_key_of_raise_key_error():
    heap = IndexedMinHeap()
    with pytest.raises(KeyError):
        heap.remove("a")
    with pytest.raises(KeyError):
        heap.update("a", 1)
    with pytest.raises(KeyError):
        heap.key_of("a")
    assert "a" not in heap
    assert heap.items() == []


def test_heap_drained_to_empty_behaves_like_a_new_heap():
    heap = IndexedMinHeap()
    heap.push("a", 1)
    heap.pop()
    assert not heap
    with pytest.raises(IndexError):
        heap.pop()
    heap.push("a", 2)
    assert heap.pop() == ("a", 2)


def test_empty_ring_queue_dequeue_and_peek_raise_index_error():
    q = RingQueue()
    assert len(q) == 0
    assert not q
    with pytest.raises(IndexError):
        q.dequeue()
    with pytest.raises(IndexError):
        q.peek()


def test_empty_hash_map_lookups_have_defined_results():
    m = HashMap()
    assert len(m) == 0
    assert not m
    assert "a" not in m
    assert m.get("a") is None
    assert m.get("a", 7) == 7
    assert m.pop("a", 9) == 9
    assert m.keys() == [] and m.values() == [] and m.items() == []
    assert list(m) == []
    with pytest.raises(KeyError):
        m["a"]
    with pytest.raises(KeyError):
        del m["a"]
    with pytest.raises(KeyError):
        m.pop("a")


def test_empty_union_find_has_no_sets_and_unknown_items_raise_key_error():
    uf = UnionFind()
    assert len(uf) == 0
    assert uf.count == 0
    assert uf.groups() == []
    with pytest.raises(KeyError):
        uf.find("a")
    with pytest.raises(KeyError):
        uf.union("a", "b")
    with pytest.raises(KeyError):
        uf.connected("a", "b")


def test_union_find_with_one_item_and_self_union():
    uf = UnionFind()
    uf.add("a")
    assert uf.union("a", "a") is False
    assert uf.count == 1
    assert uf.groups() == [["a"]]


def test_connectivity_on_an_empty_graph_is_empty():
    g = RoadGraph()
    assert components(g) == []
    assert bfs_reachable(g, []) == []
    assert isolated_zones(g, []) == []


# -- empty simulations ----------------------------------------------------------


def test_simulation_with_nothing_in_it_ends_with_zero_metrics():
    result = sim_on(RoadGraph(), []).run()
    m = result.metrics
    assert (m.served, m.unserved, m.cut_off, m.cancelled) == (0, 0, 0, 0)
    assert m.mean_response is None and m.max_response is None
    assert result.log == []


def test_simulation_with_no_incidents_leaves_every_unit_idle_at_home():
    result = sim_on(line_city(), [medic("H")]).run()
    assert result.metrics.served == 0 and result.metrics.unserved == 0
    assert result.units["amb"].status == "idle"
    assert result.units["amb"].location == "H"
    assert result.log == []


def test_simulation_with_no_units_leaves_every_incident_unserved():
    s = sim_on(line_city(), [])
    s.report(incident())
    result = s.run()
    assert result.incidents["i1"].unit_id is None
    assert result.metrics.served == 0
    assert result.metrics.unserved == 1
    assert result.incidents["i1"].status == "cut_off"  # no unit and no depot: nobody can come


def test_incident_with_no_compatible_unit_kind_waits_and_is_unserved():
    s = sim_on(line_city(), [Unit("fire1", "fire", "H")])
    s.report(incident(kind="medical", location="M"))
    result = s.run()
    inc = result.incidents["i1"]
    assert inc.status == "waiting"  # reachable, so not cut off; nobody can take it
    assert inc.unit_id is None
    assert result.metrics.unserved == 1 and result.metrics.cut_off == 0


def test_incident_with_no_compatible_kind_does_not_block_a_compatible_one():
    s = sim_on(line_city(), [Unit("fire1", "fire", "H")])
    s.report(incident("med", location="M", kind="medical", severity=5))
    s.report(incident("fire", location="M", kind="fire", severity=1))
    result = s.run()
    assert result.incidents["fire"].status == "resolved"
    assert result.incidents["med"].status == "waiting"


# -- unreachable and disconnected ----------------------------------------------


def test_unreachable_incident_from_the_start_is_cut_off_and_never_dispatched():
    g = line_city()
    g.block("M", "F")  # F and X are cut off before the run begins
    s = sim_on(g, [medic("H")])
    s.report(incident(location="X"))
    result = s.run()
    inc = result.incidents["i1"]
    assert inc.status == "cut_off"
    assert inc.dispatched_at is None and inc.arrived_at is None
    assert result.metrics.cut_off == 1 and result.metrics.unserved == 1
    assert result.isolated_zones == [["F", "X"]]


def test_unreachable_incident_is_served_by_a_unit_inside_its_own_component():
    g = line_city()
    g.block("M", "F")
    s = sim_on(g, [medic("H", "west"), medic("F", "east")], depots=["H"])
    s.report(incident(location="X"))
    result = s.run()
    assert result.incidents["i1"].unit_id == "east"
    assert result.incidents["i1"].status == "resolved"


def test_graph_with_no_roads_serves_only_incidents_at_a_unit_location():
    g = RoadGraph()
    for n in ("A", "B", "C"):
        g.add_node(n)
    s = sim_on(g, [medic("A")])
    s.report(incident("here", location="A"))
    s.report(incident("there", location="B"))
    result = s.run()
    assert result.incidents["here"].status == "resolved"
    assert result.incidents["here"].response_time == 0
    assert result.incidents["there"].status == "cut_off"


def test_routing_on_a_graph_with_no_roads_finds_no_path_but_does_not_fail():
    g = RoadGraph()
    g.add_node("A")
    g.add_node("B")
    for router in (dijkstra, astar):
        result = router(g, "A", "B")
        assert result.distance == INF
        assert result.path == []
    assert dijkstra(g, "A", "A").path == ["A"]
    assert dijkstra(g, "A", "A").distance == 0
    assert components(g) == [["A"], ["B"]]


def test_blocking_every_road_leaves_every_node_unreachable():
    g = line_city()
    for u, v, _ in list(g.roads()):
        g.block(u, v)
    assert dijkstra(g, "H", "X").distance == INF
    assert bfs_reachable(g, ["H"]) == ["H"]


# -- zero weight ----------------------------------------------------------------


def test_zero_weight_roads_give_zero_distance_in_dijkstra_and_astar():
    g = line_city((0, 0, 0))
    for router in (dijkstra, astar):
        result = router(g, "H", "X")
        assert result.distance == 0
        assert result.path == ["H", "M", "F", "X"]


def test_astar_with_zero_minute_road_of_positive_length_still_matches_dijkstra():
    g = RoadGraph()
    g.add_node("A", 0, 0)
    g.add_node("B", 10, 0)
    g.add_node("C", 20, 0)
    g.add_road("A", "B", 0)  # unbounded speed: heuristic must fall back to zero
    g.add_road("B", "C", 4)
    assert astar(g, "A", "C").distance == dijkstra(g, "A", "C").distance == 4


def test_unit_arrives_instantly_over_zero_weight_roads():
    s = sim_on(line_city((0, 0, 0)), [medic("H")])
    s.report(incident(location="X", at=3))
    inc = s.run().incidents["i1"]
    assert inc.arrived_at == 3
    assert inc.response_time == 0
    assert inc.resolved_at == 3 + inc.service_minutes


def test_incident_at_the_unit_location_is_reached_in_zero_minutes():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="H"))
    inc = s.run().incidents["i1"]
    assert inc.response_time == 0
    assert inc.route == ["H"]


# -- duplicates -----------------------------------------------------------------


def test_duplicate_unit_id_is_rejected():
    with pytest.raises(KeyError, match="duplicate unit"):
        sim_on(line_city(), [medic("H", "u"), Unit("u", "fire", "M")])


def test_duplicate_incident_id_is_rejected():
    s = sim_on(line_city(), [medic()])
    s.report(incident("i1"))
    with pytest.raises(KeyError, match="duplicate incident"):
        s.report(incident("i1", location="M"))


def test_duplicate_node_id_is_rejected_and_keeps_the_original_coordinates():
    g = line_city()
    with pytest.raises(KeyError, match="duplicate node"):
        g.add_node("H", 50, 50)
    assert g.coords("H") == (0.0, 0.0)
    assert len(g) == 4


def test_duplicate_heap_item_is_rejected():
    heap = IndexedMinHeap()
    heap.push("a", 1)
    with pytest.raises(KeyError):
        heap.push("a", 2)
    assert heap.key_of("a") == 1


def test_duplicate_road_replaces_the_travel_time():
    g = line_city()
    g.add_road("H", "M", 9)
    assert g.weight("H", "M") == g.weight("M", "H") == 9
    assert len(list(g.roads())) == 3


def test_duplicate_ids_in_a_city_file_are_rejected():
    node = {"id": "A", "x": 0, "y": 0}
    with pytest.raises(KeyError, match="duplicate node"):
        city_from_dict({"nodes": [node, node], "roads": [], "depots": [], "units": []})
    units = [{"id": "u", "kind": "fire", "location": "A"}] * 2
    city = city_from_dict({"nodes": [node], "roads": [], "depots": ["A"], "units": units})
    with pytest.raises(KeyError, match="duplicate unit"):
        build_simulation(city, Scenario(), PriorityGreedy(), dijkstra)


def test_duplicate_incident_ids_in_a_scenario_file_are_rejected():
    city = City(line_city(), ["H"], [medic()])
    row = {"id": "i1", "kind": "fire", "severity": 2, "location": "M", "reported_at": 0}
    scenario = scenario_from_dict({"incidents": [row, row]})
    with pytest.raises(KeyError, match="duplicate incident"):
        build_simulation(city, scenario, PriorityGreedy(), dijkstra)


# -- missing items -------------------------------------------------------------


@pytest.mark.parametrize("router", [dijkstra, astar])
def test_routing_from_or_to_an_unknown_node_raises_key_error(router):
    g = line_city()
    with pytest.raises(KeyError):
        router(g, "ghost", "H")
    with pytest.raises(KeyError):
        router(g, "H", "ghost")


def test_dijkstra_from_an_unknown_node_without_target_raises_key_error():
    with pytest.raises(KeyError):
        dijkstra(RoadGraph(), "ghost")


def test_graph_operations_on_a_missing_road_or_node_raise_key_error():
    g = line_city()
    for operation in (
        lambda: g.block("H", "X"),
        lambda: g.unblock("H", "X"),
        lambda: g.set_weight("H", "X", 1),
        lambda: g.weight("H", "X"),
        lambda: g.add_road("H", "ghost", 1),
        lambda: g.coords("ghost"),
    ):
        with pytest.raises(KeyError):
            operation()
    assert not g.has_road("H", "X") and not g.has_road("ghost", "H")
    assert "ghost" not in g


def test_scheduling_road_changes_on_a_missing_road_raises_key_error():
    s = sim_on(line_city(), [])
    with pytest.raises(KeyError, match="no road"):
        s.block_road(1, "H", "X")
    with pytest.raises(KeyError, match="no road"):
        s.clear_road(1, "H", "X")
    with pytest.raises(KeyError, match="no road"):
        s.reweight_road(1, "ghost", "H", 3)


def test_cancelling_or_escalating_an_unknown_incident_raises_key_error():
    s = sim_on(line_city(), [])
    with pytest.raises(KeyError, match="unknown incident"):
        s.cancel(1, "ghost")
    with pytest.raises(KeyError, match="unknown incident"):
        s.escalate(1, "ghost", 4)


def test_scenario_file_events_for_unknown_incident_or_road_fail_when_built():
    city = City(line_city(), ["H"], [medic()])
    bad_incident = Scenario(incident_events=[IncidentEvent(1, "cancelled", "ghost")])
    with pytest.raises(KeyError, match="unknown incident"):
        build_simulation(city, bad_incident, PriorityGreedy(), dijkstra)
    bad_road = Scenario(road_events=[RoadEvent(1, "blocked", "H", "X")])
    with pytest.raises(KeyError, match="no road"):
        build_simulation(city, bad_road, PriorityGreedy(), dijkstra)


def test_unit_depot_or_incident_at_an_unknown_node_is_rejected():
    with pytest.raises(KeyError, match="unknown node"):
        sim_on(line_city(), [medic("ghost")])
    with pytest.raises(KeyError, match="unknown node"):
        sim_on(line_city(), [], depots=["ghost"])
    s = sim_on(line_city(), [])
    with pytest.raises(KeyError, match="unknown node"):
        s.report(incident(location="ghost"))


def test_city_file_with_a_depot_or_road_at_an_unknown_node_is_rejected():
    node = {"id": "A", "x": 0, "y": 0}
    with pytest.raises(KeyError):
        city_from_dict({"nodes": [node], "roads": [], "depots": ["ghost"], "units": []})
    road = {"a": "A", "b": "ghost", "minutes": 1}
    with pytest.raises(KeyError):
        city_from_dict({"nodes": [node], "roads": [road], "depots": [], "units": []})


# -- out-of-range and unknown values --------------------------------------------


@pytest.mark.parametrize("severity", [0, 6, -1, 100])
def test_severity_out_of_range_is_rejected(severity):
    with pytest.raises(ValueError, match="severity"):
        Incident("i1", "medical", severity, "H", 0)


@pytest.mark.parametrize("severity", ["3", 2.5, None, True])
def test_severity_that_is_not_an_integer_is_rejected_with_value_error(severity):
    with pytest.raises(ValueError, match="severity"):
        Incident("i1", "medical", severity, "H", 0)


def test_severity_bounds_one_and_five_are_accepted():
    assert Incident("a", "fire", 1, "H", 0).severity == 1
    assert Incident("b", "fire", 5, "H", 0).severity == 5


def test_escalating_to_an_out_of_range_severity_is_rejected_at_scheduling_time():
    s = sim_on(line_city(), [])
    s.report(incident())
    with pytest.raises(ValueError, match="severity"):
        s.escalate(1, "i1", 9)
    with pytest.raises(ValueError, match="severity"):
        s.escalate(1, "i1", 0)


def test_scenario_file_with_out_of_range_severity_is_rejected():
    row = {"id": "i1", "kind": "fire", "severity": 9, "location": "H", "reported_at": 0}
    with pytest.raises(ValueError, match="severity"):
        scenario_from_dict({"incidents": [row]})
    with pytest.raises(ValueError, match="severity"):
        scenario_from_dict(
            {"incident_events": [{"time": 1, "action": "escalated", "incident": "i"}]}
        )


def test_unknown_incident_or_unit_kind_is_rejected():
    with pytest.raises(ValueError, match="unknown incident kind"):
        Incident("i1", "police", 3, "H", 0)
    with pytest.raises(ValueError, match="unknown unit kind"):
        Unit("u1", "police", "H")


def test_unknown_policy_and_unknown_event_actions_are_rejected():
    with pytest.raises(ValueError, match="unknown policy"):
        sim_on(line_city(), [], policy="teleport")
    with pytest.raises(ValueError, match="unknown road action"):
        RoadEvent(1, "melted", "H", "M")
    with pytest.raises(ValueError, match="unknown incident action"):
        IncidentEvent(1, "delayed", "i1")
    with pytest.raises(ValueError, match="needs minutes"):
        RoadEvent(1, "reweighted", "H", "M")
    with pytest.raises(ValueError, match="needs a severity"):
        IncidentEvent(1, "escalated", "i1")


def test_unknown_strategy_name_exits_with_a_usage_error():
    with pytest.raises(SystemExit) as exc:
        main(["demo", "--strategy", "magic"])
    assert exc.value.code == 2


def test_batched_optimal_rejects_a_batch_smaller_than_one():
    with pytest.raises(ValueError, match="batch"):
        STRATEGIES["batched-optimal"](batch=0)


# -- negative times and self-loops ---------------------------------------------


def test_negative_travel_time_is_rejected_everywhere_it_can_enter():
    g = line_city()
    with pytest.raises(ValueError, match="negative"):
        g.add_road("H", "X", -1)
    with pytest.raises(ValueError, match="negative"):
        g.set_weight("H", "M", -2)
    with pytest.raises(ValueError, match="negative"):
        sim_on(g, []).reweight_road(1, "H", "M", -3)
    assert g.weight("H", "M") == 5  # the failed calls changed nothing
    node = {"id": "A", "x": 0, "y": 0}, {"id": "B", "x": 1, "y": 0}
    road = {"a": "A", "b": "B", "minutes": -4}
    with pytest.raises(ValueError, match="negative"):
        city_from_dict({"nodes": list(node), "roads": [road], "depots": [], "units": []})


def test_self_loop_road_is_rejected():
    g = line_city()
    with pytest.raises(ValueError, match="itself"):
        g.add_road("H", "H", 1)
    assert not g.has_road("H", "H")
    node = {"id": "A", "x": 0, "y": 0}
    loop = {"a": "A", "b": "A", "minutes": 1}
    with pytest.raises(ValueError, match="itself"):
        city_from_dict({"nodes": [node], "roads": [loop], "depots": [], "units": []})


# -- simultaneous events --------------------------------------------------------


def test_simultaneous_events_run_in_the_order_they_were_scheduled_not_by_id():
    s = sim_on(line_city(), [])
    for iid in ("z", "m", "a"):
        s.report(incident(iid, location="M", at=2))
    s.block_road(2, "H", "M")
    s.clear_road(2, "H", "M")
    s.escalate(2, "m", 5)
    result = s.run()
    assert [e.kind for e in result.log if e.kind != "isolated"][:6] == [
        "reported",
        "reported",
        "reported",
        "blocked",
        "cleared",
        "escalated",
    ]
    assert [m.split()[0] for m in kinds_in_log(result, "reported")] == ["z", "m", "a"]


def test_same_instant_block_then_clear_leaves_the_road_open():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="M", at=1))
    s.block_road(1, "H", "M")
    s.clear_road(1, "H", "M")
    assert s.run().incidents["i1"].status == "resolved"


def test_same_instant_clear_then_block_leaves_the_road_blocked():
    g = line_city()
    g.block("H", "M")
    s = sim_on(g, [medic("H")])
    s.report(incident(location="M", at=1))
    s.clear_road(1, "H", "M")
    s.block_road(1, "H", "M")
    assert s.run().incidents["i1"].status == "cut_off"


def test_many_incidents_reported_together_are_dispatched_by_urgency_then_id():
    s = sim_on(line_city(), [medic("H")])
    for iid, severity in (("c", 3), ("b", 3), ("a", 1), ("d", 5)):
        s.report(incident(iid, location="M", at=1, severity=severity))
    result = s.run()
    order = [m.split(" -> ")[1].split()[0] for m in kinds_in_log(result, "dispatched")]
    assert order == ["d", "b", "c", "a"]


def test_incident_reported_at_the_instant_a_road_blocks_sees_the_blocked_road():
    for report_first in (True, False):
        s = sim_on(line_city(), [medic("H")])
        if report_first:
            s.report(incident(location="X", at=5))
            s.block_road(5, "F", "X")
        else:
            s.block_road(5, "F", "X")
            s.report(incident(location="X", at=5))
        result = s.run()
        inc = result.incidents["i1"]
        assert inc.status == "cut_off", report_first
        assert inc.dispatched_at is None


# -- cancelling and escalating at awkward moments -------------------------------


def test_cancelling_at_the_exact_moment_the_unit_arrives_frees_the_unit_at_the_node():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="M"))  # dispatched at 0, arrives at 5
    s.cancel(5, "i1")  # scheduled before the arrival event, so it runs first
    result = s.run()
    assert result.incidents["i1"].status == "cancelled"
    assert result.incidents["i1"].resolved_at is None
    unit = result.units["amb"]
    assert unit.status == "idle" and unit.location == "M" and unit.incident_id is None
    assert result.metrics.cancelled == 1
    assert result.metrics.served == 0 and result.metrics.unserved == 0


def test_cancelling_the_instant_after_arrival_frees_the_unit_and_counts_once():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="M"))
    s.run(until=0)  # dispatch happens; the arrival event is now queued
    s.cancel(5, "i1")  # scheduled after the arrival event, so the unit is on scene first
    result = s.run()
    assert result.incidents["i1"].status == "cancelled"
    assert result.units["amb"].status == "idle" and result.units["amb"].location == "M"
    m = result.metrics
    assert (m.served, m.unserved, m.cancelled) == (0, 0, 1)


def test_cancelling_before_the_incident_is_reported_keeps_it_out_of_the_queue():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="M", at=10))
    s.cancel(2, "i1")
    result = s.run()
    assert result.incidents["i1"].status == "cancelled"
    assert result.incidents["i1"].dispatched_at is None
    assert (result.metrics.cancelled, result.metrics.served) == (1, 0)
    assert result.units["amb"].status == "idle"


def test_cancelling_twice_or_after_resolution_changes_nothing():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="M"))
    s.cancel(100, "i1")  # long after it resolved at t=20
    s.cancel(101, "i1")
    result = s.run()
    assert result.incidents["i1"].status == "resolved"
    assert result.metrics.cancelled == 0


def test_cancelling_one_of_two_incidents_reported_at_the_same_time_serves_the_other():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident("keep", location="M", at=4))
    s.report(incident("drop", location="M", at=4))
    s.cancel(4, "drop")
    result = s.run()
    assert result.incidents["keep"].status == "resolved"
    assert result.incidents["drop"].status == "cancelled"
    assert result.incidents["drop"].unit_id is None


def test_escalating_before_the_report_changes_the_severity_the_incident_arrives_with():
    s = sim_on(line_city(), [])
    s.report(incident(location="M", at=10, severity=1))
    s.escalate(2, "i1", 5)
    result = s.run()
    assert result.incidents["i1"].severity == 5
    assert "severity 5" in kinds_in_log(result, "reported")[0]


def test_escalating_a_resolved_or_cancelled_incident_is_ignored():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident("done", location="M", severity=1))
    s.report(incident("gone", location="M", at=90, severity=1))
    s.cancel(91, "gone")
    s.escalate(100, "done", 5)
    s.escalate(100, "gone", 5)
    result = s.run()
    assert result.incidents["done"].severity == 1
    assert result.incidents["gone"].severity == 1
    assert kinds_in_log(result, "escalated") == []


def test_escalating_a_cut_off_incident_updates_it_and_it_is_served_once_reconnected():
    g = line_city()
    g.block("M", "F")
    s = sim_on(g, [medic("H")])
    s.report(incident("low", location="X", at=0, severity=1))
    s.report(incident("mid", location="F", at=0, severity=3))
    s.escalate(3, "low", 5)
    s.clear_road(10, "M", "F")
    result = s.run()
    assert result.incidents["low"].severity == 5
    low, mid = result.incidents["low"], result.incidents["mid"]
    assert low.dispatched_at == 10  # cut off until the road opened, then first in line
    assert mid.dispatched_at > low.dispatched_at  # escalation put it ahead of "mid"
    assert (low.status, mid.status) == ("resolved", "resolved")
    assert kinds_in_log(result, "escalated") == ["low severity 1 -> 5"]


def test_escalating_a_cut_off_incident_leaves_it_cut_off_while_the_road_stays_blocked():
    g = line_city()
    g.block("M", "F")
    s = sim_on(g, [medic("H")])
    s.report(incident(location="X", severity=1))
    s.escalate(3, "i1", 5)
    result = s.run()
    inc = result.incidents["i1"]
    assert (inc.status, inc.severity) == ("cut_off", 5)


# -- roads changing under a moving unit ------------------------------------------


def test_blocking_a_road_at_the_exact_moment_the_unit_reaches_its_end_node():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="M"))  # arrives at M at t=5
    s.block_road(5, "M", "F")  # the road beyond the destination closes at that instant
    result = s.run()
    inc = result.incidents["i1"]
    assert inc.arrived_at == 5 and inc.status == "resolved"
    s2 = sim_on(line_city(), [medic("H")])
    s2.report(incident(location="M"))
    s2.block_road(5, "H", "M")  # the road it just finished driving closes behind it
    assert s2.run().incidents["i1"].arrived_at == 5


def test_blocking_the_next_road_when_the_unit_is_at_an_intermediate_node_stops_it_there():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="X"))  # H-M 5, M-F 5, so the unit is at F at t=10
    s.block_road(10, "F", "X")
    result = s.run()
    inc = result.incidents["i1"]
    assert inc.status == "cut_off" and inc.unit_id is None and inc.arrived_at is None
    assert result.units["amb"].status == "idle"
    assert result.units["amb"].location == "F"
    assert kinds_in_log(result, "abandoned") != []


def test_block_and_clear_of_the_same_road_at_the_same_instant_under_a_moving_unit():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="X"))
    s.block_road(7, "M", "F")
    s.clear_road(7, "M", "F")
    result = s.run()
    assert result.incidents["i1"].status == "resolved"  # defined: it turned back and tried again


def test_reweighting_a_road_to_zero_under_a_moving_unit_shortens_the_trip():
    s = sim_on(line_city(), [medic("H")])
    s.report(incident(location="X"))
    s.reweight_road(1, "M", "F", 0)
    assert s.run().incidents["i1"].arrived_at == 15


# -- return policy ---------------------------------------------------------------


def test_return_policy_with_every_depot_unreachable_leaves_the_unit_where_it_is():
    s = sim_on(line_city(), [medic("H")], policy="return")
    s.report(incident(location="X"))  # arrives 20, resolved 45
    s.block_road(30, "M", "F")  # the way back to depot H closes while the unit is on scene
    result = s.run()
    assert result.incidents["i1"].status == "resolved"
    assert result.units["amb"].status == "idle" and result.units["amb"].location == "X"
    assert kinds_in_log(result, "returning") == []


def test_return_policy_with_no_depots_at_all_leaves_the_unit_where_it_is():
    s = sim_on(line_city(), [medic("H")], policy="return", depots=[])
    s.report(incident(location="X"))
    result = s.run()
    assert result.units["amb"].location == "X"
    assert kinds_in_log(result, "returning") == []


def test_return_policy_unit_cut_off_on_its_way_home_stops_and_is_free():
    s = sim_on(line_city(), [medic("H")], policy="return")
    s.report(incident(location="M"))  # resolved at 30, heads home to H
    s.block_road(31, "H", "M")
    result = s.run()
    unit = result.units["amb"]
    assert unit.status == "idle" and unit.location == "M"
    assert kinds_in_log(result, "returned") == []


def test_return_policy_does_nothing_for_a_unit_already_at_a_depot():
    s = sim_on(line_city(), [medic("H")], policy="return")
    s.report(incident(location="H"))
    result = s.run()
    assert kinds_in_log(result, "returning") == []
    assert result.units["amb"].location == "H"


def test_redirecting_a_returning_unit_routes_it_from_the_next_node_it_reaches():
    s = sim_on(line_city(), [medic("H")], policy="return")
    s.report(incident("first", location="X"))  # resolved at 45, then heads home via F and M
    s.report(incident("second", location="M", at=57))  # unit is between F (t=55) and M (t=60)
    result = s.run()
    second = result.incidents["second"]
    assert second.unit_id == "amb"
    assert second.arrived_at == 60
    assert second.route == ["X", "F", "M"]


# -- scenario files and the command line ----------------------------------------


def test_empty_scenario_file_runs_to_an_empty_summary(tmp_path, capsys):
    city = City(line_city(), ["H"], [medic()])
    save_city(city, tmp_path / "city.json")
    (tmp_path / "scenario.json").write_text("{}", encoding="utf-8")
    assert load_scenario(tmp_path / "scenario.json").incidents == []
    code = main(["simulate", "--city", str(tmp_path / "city.json")] + _scenario(tmp_path))
    assert code == 0
    out = capsys.readouterr().out
    assert "Served           0" in out and "Unserved         0" in out
    assert "Mean response" not in out


def _scenario(tmp_path):
    return ["--scenario", str(tmp_path / "scenario.json")]


def test_city_file_with_no_units_runs_and_leaves_incidents_unserved(tmp_path, capsys):
    city = City(line_city(), ["H"], [])
    save_city(city, tmp_path / "city.json")
    save_scenario(Scenario([incident(location="M")]), tmp_path / "scenario.json")
    assert load_city(tmp_path / "city.json").units == []
    assert main(["simulate", "--city", str(tmp_path / "city.json")] + _scenario(tmp_path)) == 0
    assert "Unserved         1" in capsys.readouterr().out


def test_simulating_with_a_missing_file_exits_with_a_message_naming_the_file(tmp_path):
    missing = str(tmp_path / "nope.json")
    with pytest.raises(SystemExit) as exc:
        main(["simulate", "--city", missing, "--scenario", "nope2.json"])
    assert exc.value.code not in (0, None)
    assert "nope.json" in str(exc.value.code)


def test_simulating_a_malformed_json_file_raises_value_error(tmp_path):
    (tmp_path / "city.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "scenario.json").write_text("{}", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        main(["simulate", "--city", str(tmp_path / "city.json")] + _scenario(tmp_path))


def test_compare_with_only_one_of_city_and_scenario_exits_with_a_message():
    with pytest.raises(SystemExit):
        main(["compare", "--city", "x.json"])


def test_generating_a_city_smaller_than_two_by_two_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="at least 2"):
        main(["generate-city", "--size", "1", "-o", str(tmp_path / "c.json")])
