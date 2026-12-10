import random

import networkx as nx
import pytest

from drcs.algorithms.connectivity import bfs_reachable, components, isolated_zones
from drcs.structures.graph import RoadGraph


def build(nodes, roads):
    g = RoadGraph()
    for n in nodes:
        g.add_node(n)
    for u, v in roads:
        g.add_road(u, v, 1.0)
    return g


def test_bfs_order_on_known_graph():
    g = build("ABCDEF", [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D"), ("D", "E")])
    assert bfs_reachable(g, ["A"]) == ["A", "B", "C", "D", "E"]
    assert bfs_reachable(g, ["F", "E"]) == ["F", "E", "D", "B", "C", "A"]


def test_bfs_unknown_source_and_blocked():
    g = build("ABC", [("A", "B"), ("B", "C")])
    with pytest.raises(KeyError):
        bfs_reachable(g, ["Z"])
    g.block("B", "C")
    assert bfs_reachable(g, ["A"]) == ["A", "B"]
    assert bfs_reachable(g, []) == []


def test_split_and_rejoin():
    g = build("ABCD", [("A", "B"), ("B", "C"), ("C", "D")])
    assert components(g) == [["A", "B", "C", "D"]]
    g.block("B", "C")
    assert components(g) == [["A", "B"], ["C", "D"]]
    g.unblock("B", "C")
    assert components(g) == [["A", "B", "C", "D"]]


def test_isolated_zones():
    g = build("ABCDEF", [("A", "B"), ("B", "C"), ("D", "E")])
    assert isolated_zones(g, ["A"]) == [["D", "E"], ["F"]]
    g.block("B", "C")
    assert isolated_zones(g, ["A", "D"]) == [["C"], ["F"]]
    assert isolated_zones(g, []) == components(g)


@pytest.mark.parametrize("seed", range(20))
def test_components_match_networkx(seed):
    rng = random.Random(seed)
    n = 30
    g = build(range(n), [])
    nxg = nx.Graph()
    nxg.add_nodes_from(range(n))
    for _ in range(rng.randrange(10, 40)):
        u, v = rng.randrange(n), rng.randrange(n)
        if u == v or g.has_road(u, v):
            continue
        g.add_road(u, v, 1.0)
        if rng.random() < 0.3:
            g.block(u, v)
        else:
            nxg.add_edge(u, v)
    got = components(g)
    want = sorted(sorted(c) for c in nx.connected_components(nxg))
    assert sorted(sorted(c) for c in got) == want
    reach = bfs_reachable(g, [0])
    assert sorted(reach) == sorted(nx.node_connected_component(nxg, 0))
