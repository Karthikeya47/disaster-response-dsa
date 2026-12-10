import math
import random

import pytest

from drcs.algorithms.astar import astar
from drcs.algorithms.dijkstra import dijkstra
from drcs.structures.graph import RoadGraph

INF = float("inf")


def diamond() -> RoadGraph:
    g = RoadGraph()
    for node, xy in {"A": (0, 0), "B": (1, 1), "C": (1, -1), "D": (2, 0)}.items():
        g.add_node(node, *xy)
    g.add_road("A", "B", 1.5)
    g.add_road("B", "D", 1.5)
    g.add_road("A", "C", 4)
    g.add_road("C", "D", 1.5)
    return g


def test_shortest_path_on_known_graph():
    result = astar(diamond(), "A", "D")
    assert result.distance == 3
    assert result.path == ["A", "B", "D"]


def test_unreachable_target_gives_infinite_distance_and_no_path():
    g = diamond()
    g.add_node("Z", 9, 9)
    result = astar(g, "A", "Z")
    assert result.distance == INF
    assert result.path == []


def test_source_equals_target():
    result = astar(diamond(), "A", "A")
    assert result.distance == 0
    assert result.path == ["A"]
    assert result.nodes_expanded == 1


def test_unknown_nodes_raise_key_error():
    with pytest.raises(KeyError):
        astar(diamond(), "nope", "A")
    with pytest.raises(KeyError):
        astar(diamond(), "A", "nope")


def test_zero_weight_road_over_distance_falls_back_to_dijkstra():
    g = RoadGraph()
    g.add_node("A", 0, 0)
    g.add_node("B", 5, 0)
    g.add_node("C", 10, 0)
    g.add_road("A", "B", 0)
    g.add_road("B", "C", 3)
    result = astar(g, "A", "C")
    assert result.distance == 3
    assert result.path == ["A", "B", "C"]


def test_zero_length_road_is_ignored_by_heuristic():
    g = RoadGraph()
    g.add_node("A", 0, 0)
    g.add_node("B", 0, 0)
    g.add_node("C", 4, 0)
    g.add_road("A", "B", 0)
    g.add_road("B", "C", 4)
    result = astar(g, "A", "C")
    assert result.distance == 4


def test_blocked_roads_are_respected():
    g = diamond()
    g.block("B", "D")
    result = astar(g, "A", "D")
    assert result.distance == 5.5
    assert result.path == ["A", "C", "D"]
    g.block("C", "D")
    assert astar(g, "A", "D").distance == INF


def test_blocked_fast_road_does_not_make_heuristic_inadmissible():
    # The only fast road is blocked, so the heuristic must not assume its speed.
    g = RoadGraph()
    g.add_node("A", 0, 0)
    g.add_node("B", 10, 0)
    g.add_node("C", 20, 0)
    g.add_road("A", "B", 1)
    g.add_road("B", "C", 10)
    g.add_road("A", "C", 40)
    g.block("A", "B")
    assert astar(g, "A", "C").distance == 40


def _road(g: RoadGraph, rng: random.Random, i: int, j: int) -> None:
    (x1, y1), (x2, y2) = g.coords(i), g.coords(j)
    length = math.hypot(x1 - x2, y1 - y2)
    g.add_road(i, j, length * rng.uniform(1.0, 3.0))


def random_geometric_graph(rng: random.Random, n: int = 30) -> RoadGraph:
    g = RoadGraph()
    for i in range(n):
        g.add_node(i, rng.uniform(0, 20), rng.uniform(0, 20))
    for i in range(1, n):
        _road(g, rng, i, rng.randrange(i))
    for _ in range(n):
        i, j = rng.sample(range(n), 2)
        if not g.has_road(i, j):
            _road(g, rng, i, j)
    return g


@pytest.mark.parametrize("seed", range(20))
def test_distance_matches_dijkstra_on_random_graphs(seed):
    rng = random.Random(seed)
    g = random_geometric_graph(rng)
    nodes = g.nodes()
    for _ in range(10):
        s, t = rng.choice(nodes), rng.choice(nodes)
        expected = dijkstra(g, s, t)
        got = astar(g, s, t)
        assert got.distance == pytest.approx(expected.distance)
        if expected.path:
            assert got.path[0] == s
            assert got.path[-1] == t
            cost = sum(g.weight(a, b) for a, b in zip(got.path, got.path[1:], strict=False))
            assert cost == pytest.approx(expected.distance)


def grid_graph(side: int, rng: random.Random) -> RoadGraph:
    g = RoadGraph()
    for r in range(side):
        for c in range(side):
            g.add_node((r, c), c, r)
    for r in range(side):
        for c in range(side):
            if c + 1 < side:
                g.add_road((r, c), (r, c + 1), 1 + rng.random())
            if r + 1 < side:
                g.add_road((r, c), (r + 1, c), 1 + rng.random())
    return g


def test_astar_expands_fewer_nodes_than_dijkstra_on_grids():
    rng = random.Random(7)
    g = grid_graph(15, rng)
    nodes = g.nodes()
    total_astar = total_dijkstra = 0
    for _ in range(60):
        s, t = rng.choice(nodes), rng.choice(nodes)
        a, d = astar(g, s, t), dijkstra(g, s, t)
        assert a.distance == pytest.approx(d.distance)
        total_astar += a.nodes_expanded
        total_dijkstra += d.nodes_expanded
    assert total_astar < total_dijkstra


def test_precomputed_speed_gives_the_same_answer():
    from drcs.algorithms.astar import astar, max_speed
    from drcs.algorithms.dijkstra import dijkstra
    from drcs.demo import demo_city

    g = demo_city()
    speed = max_speed(g)
    for target in g.nodes():
        assert (
            astar(g, "CityHospital", target, speed).distance
            == dijkstra(g, "CityHospital", target).distance
        )


def test_reports_heap_pushes_and_peak_frontier():
    # A is pushed, then B and C; D is pushed after B is settled while C waits.
    result = astar(diamond(), "A", "D")
    assert result.heap_pushes == 4
    assert result.max_frontier == 2
