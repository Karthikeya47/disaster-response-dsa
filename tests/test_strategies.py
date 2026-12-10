import random

from drcs.algorithms.dijkstra import INF, dijkstra
from drcs.domain import Incident, Unit, urgency_key
from drcs.strategies import STRATEGIES, BatchedOptimal, NearestUnit, PriorityGreedy
from drcs.structures.graph import RoadGraph


def make_graph(roads, extra_nodes=()):
    g = RoadGraph()
    for a, b, _ in roads:
        for n in (a, b):
            if n not in g:
                g.add_node(n)
    for n in extra_nodes:
        if n not in g:
            g.add_node(n)
    for a, b, minutes in roads:
        g.add_road(a, b, minutes)
    return g


def router_for(g):
    return lambda src, dst: dijkstra(g, src, dst)


def pairs(assignments):
    return sorted((a.unit.id, a.incident.id) for a in assignments)


def objective(assignments):
    """(-served, weighted time): smaller is better."""
    cost = sum(2 ** (a.incident.severity - 1) * a.route.distance for a in assignments)
    return (-len(assignments), cost)


def test_registry_lists_all_strategies():
    assert set(STRATEGIES) == {"priority-greedy", "nearest-unit", "batched-optimal"}
    assert STRATEGIES["nearest-unit"] is NearestUnit
    assert STRATEGIES["batched-optimal"] is BatchedOptimal


def test_nearest_unit_ignores_severity_unlike_priority_greedy():
    g = make_graph([("A", "B", 1), ("B", "C", 10)])
    severe = Incident("S", "medical", 5, "C", 0)
    minor = Incident("M", "medical", 1, "B", 0)
    waiting = [severe, minor]  # urgency order
    idle = [Unit("AMB-1", "medical", "A")]
    route = router_for(g)

    assert pairs(PriorityGreedy().choose(waiting, idle, route)) == [("AMB-1", "S")]
    assert pairs(NearestUnit().choose(waiting, idle, route)) == [("AMB-1", "M")]


def test_nearest_unit_picks_globally_closest_pair_first():
    g = make_graph([("A", "I1", 5), ("B", "I1", 2), ("A", "I2", 1), ("B", "I2", 9)])
    waiting = [Incident("I1", "fire", 5, "I1", 0), Incident("I2", "fire", 1, "I2", 0)]
    idle = [Unit("F-A", "fire", "A"), Unit("F-B", "fire", "B")]
    got = NearestUnit().choose(waiting, idle, router_for(g))
    # globally closest pair is (F-A, I2) at 1, then F-B takes I1.
    assert [(a.unit.id, a.incident.id) for a in got] == [("F-A", "I2"), ("F-B", "I1")]


def test_nearest_unit_ties_go_to_urgency_then_unit_id():
    g = make_graph([("A", "X", 3), ("B", "X", 3), ("A", "Y", 3), ("B", "Y", 3)])
    first = Incident("X-inc", "rescue", 4, "X", 0)
    second = Incident("Y-inc", "rescue", 2, "Y", 0)
    idle = [Unit("R-2", "rescue", "B"), Unit("R-1", "rescue", "A")]
    got = NearestUnit().choose([first, second], idle, router_for(g))
    assert [(a.unit.id, a.incident.id) for a in got] == [("R-1", "X-inc"), ("R-2", "Y-inc")]


def test_batched_optimal_beats_priority_greedy_on_weighted_time():
    # I1 (sev 5) is closest to U1, but U1 is the only unit I2 can reach cheaply.
    g = make_graph([("a", "c", 1), ("a", "d", 1), ("b", "c", 2)])
    i1 = Incident("I1", "medical", 5, "c", 0)
    i2 = Incident("I2", "medical", 4, "d", 0)
    idle = [Unit("U1", "medical", "a"), Unit("U2", "medical", "b")]
    route = router_for(g)

    greedy = PriorityGreedy().choose([i1, i2], idle, route)
    best = BatchedOptimal().choose([i1, i2], idle, route)

    assert pairs(greedy) == [("U1", "I1"), ("U2", "I2")]
    assert pairs(best) == [("U1", "I2"), ("U2", "I1")]
    assert objective(best) < objective(greedy)


def test_batched_optimal_prefers_serving_more_incidents():
    # U1 can reach both incidents, U2 only I1: serving both beats the cheapest single.
    g = make_graph([("a", "i1", 1), ("b", "i1", 4), ("a", "i2", 1)])
    i1 = Incident("I1", "fire", 5, "i1", 0)
    i2 = Incident("I2", "fire", 1, "i2", 0)
    idle = [Unit("U1", "fire", "a"), Unit("U2", "fire", "b")]
    got = BatchedOptimal().choose([i1, i2], idle, router_for(g))
    assert len(got) == 2


def test_batched_optimal_hands_leftover_units_to_incidents_beyond_the_batch():
    g = make_graph([("a", "x", 1), ("b", "y", 1), ("c", "z", 1)])
    waiting = [
        Incident("I1", "medical", 5, "x", 0),
        Incident("I2", "medical", 4, "y", 0),
        Incident("I3", "medical", 3, "z", 0),
    ]
    idle = [Unit("U1", "medical", "a"), Unit("U2", "medical", "b"), Unit("U3", "medical", "c")]
    got = BatchedOptimal(batch=1).choose(waiting, idle, router_for(g))
    assert pairs(got) == [("U1", "I1"), ("U2", "I2"), ("U3", "I3")]


def test_batched_optimal_never_worse_than_priority_greedy_on_random_cases():
    for seed in range(30):
        rng = random.Random(seed)
        nodes = [f"n{i}" for i in range(8)]
        roads = [(nodes[i], nodes[rng.randrange(i)], rng.randint(1, 9)) for i in range(1, 8)]
        for _ in range(rng.randint(0, 4)):
            a, b = rng.sample(nodes, 2)
            if not any({a, b} == {x, y} for x, y, _ in roads):
                roads.append((a, b, rng.randint(1, 9)))
        g = make_graph(roads)
        kinds = ["medical", "fire"]
        units = [
            Unit(f"U{i}", rng.choice(kinds), rng.choice(nodes)) for i in range(rng.randint(2, 4))
        ]
        waiting = sorted(
            (
                Incident(f"I{i}", rng.choice(kinds), rng.randint(1, 5), rng.choice(nodes), i)
                for i in range(rng.randint(1, 5))
            ),
            key=urgency_key,
        )
        route = router_for(g)
        greedy = objective(PriorityGreedy().choose(waiting, units, route))
        best = objective(BatchedOptimal().choose(waiting, units, route))
        assert best <= greedy, f"seed {seed}: {best} vs {greedy}"


def test_incompatible_kinds_are_never_assigned():
    g = make_graph([("a", "b", 1)])
    waiting = [Incident("I1", "fire", 5, "b", 0), Incident("I2", "rescue", 4, "b", 0)]
    idle = [Unit("AMB", "medical", "a")]
    for cls in (PriorityGreedy, NearestUnit, BatchedOptimal):
        assert cls().choose(waiting, idle, router_for(g)) == []


def test_unreachable_pairs_are_never_assigned():
    g = make_graph([("a", "b", 1)], extra_nodes=["island"])
    waiting = [Incident("I1", "medical", 5, "island", 0), Incident("I2", "medical", 1, "b", 0)]
    idle = [Unit("U1", "medical", "a")]
    route = router_for(g)
    assert route("a", "island").distance == INF
    for cls in (PriorityGreedy, NearestUnit, BatchedOptimal):
        got = cls().choose(waiting, idle, route)
        assert pairs(got) == [("U1", "I2")], cls.name


def test_each_unit_and_incident_is_used_at_most_once():
    g = make_graph([("a", "b", 1), ("b", "c", 1), ("c", "d", 1)])
    waiting = [Incident(f"I{i}", "medical", 1 + i % 5, "d", i) for i in range(5)]
    idle = [Unit("U1", "medical", "a"), Unit("U2", "medical", "b")]
    for cls in (NearestUnit, BatchedOptimal):
        got = cls().choose(waiting, idle, router_for(g))
        assert len({a.unit.id for a in got}) == len(got) == 2
        assert len({a.incident.id for a in got}) == len(got)


def test_output_is_deterministic():
    g = make_graph([("a", "x", 2), ("b", "x", 2), ("a", "y", 2), ("b", "y", 2)])
    waiting = [Incident("I1", "fire", 3, "x", 0), Incident("I2", "fire", 3, "y", 1)]
    idle = [Unit("U2", "fire", "b"), Unit("U1", "fire", "a")]
    for cls in (NearestUnit, BatchedOptimal):
        runs = [pairs(cls().choose(waiting, idle, router_for(g))) for _ in range(3)]
        assert runs[0] == runs[1] == runs[2]
