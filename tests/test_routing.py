import random

import networkx as nx
import pytest

from drcs.algorithms.dijkstra import dijkstra
from drcs.structures.graph import RoadGraph


def diamond() -> RoadGraph:
    # A --1-- B --1-- D
    #  \             /
    #   ---4-- C --1-
    g = RoadGraph()
    for node, xy in {"A": (0, 0), "B": (1, 1), "C": (1, -1), "D": (2, 0)}.items():
        g.add_node(node, *xy)
    g.add_road("A", "B", 1)
    g.add_road("B", "D", 1)
    g.add_road("A", "C", 4)
    g.add_road("C", "D", 1)
    return g


def test_shortest_path_on_known_graph():
    result = dijkstra(diamond(), "A", "D")
    assert result.distance == 2
    assert result.path == ["A", "B", "D"]


def test_unreachable_target_gives_infinite_distance_and_no_path():
    g = diamond()
    g.add_node("Z", 9, 9)
    result = dijkstra(g, "A", "Z")
    assert result.distance == float("inf")
    assert result.path == []


def test_source_equals_target():
    result = dijkstra(diamond(), "A", "A")
    assert result.distance == 0
    assert result.path == ["A"]


def test_unknown_node_raises_key_error():
    with pytest.raises(KeyError):
        dijkstra(diamond(), "A", "nowhere")


def test_negative_weight_is_rejected():
    g = diamond()
    with pytest.raises(ValueError):
        g.add_road("A", "D", -1)


def test_zero_weight_road_is_allowed():
    g = diamond()
    g.add_road("A", "D", 0)
    assert dijkstra(g, "A", "D").distance == 0


def test_single_source_returns_all_distances():
    result = dijkstra(diamond(), "A")
    assert result.distances == {"A": 0, "B": 1, "C": 3, "D": 2}


def random_graph(seed: int, n: int = 40, p: float = 0.12) -> RoadGraph:
    rng = random.Random(seed)
    g = RoadGraph()
    for i in range(n):
        g.add_node(i, rng.random(), rng.random())
    for u in range(n):
        for v in range(u + 1, n):
            if rng.random() < p:
                g.add_road(u, v, rng.randint(1, 20))
    return g


def to_networkx(g: RoadGraph) -> nx.Graph:
    out = nx.Graph()
    out.add_nodes_from(g.nodes())
    for u, v, w in g.roads():
        if not g.is_blocked(u, v):
            out.add_edge(u, v, weight=w)
    return out


@pytest.mark.parametrize("seed", range(15))
def test_matches_networkx_on_random_graphs(seed):
    g = random_graph(seed)
    expected = nx.single_source_dijkstra_path_length(to_networkx(g), 0)
    got = dijkstra(g, 0).distances
    assert got == expected
