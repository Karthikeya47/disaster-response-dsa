import heapq
import random

import pytest
from test_routing import diamond, random_graph

from drcs.algorithms.dijkstra import dijkstra, dijkstra_array, dijkstra_lazy
from drcs.structures.binary_heap import BinaryHeap


@pytest.mark.parametrize("variant", [dijkstra_array, dijkstra_lazy])
def test_variant_finds_the_known_shortest_path(variant):
    result = variant(diamond(), "A", "D")
    assert result.distance == 2
    assert result.path == ["A", "B", "D"]


@pytest.mark.parametrize("variant", [dijkstra_array, dijkstra_lazy])
def test_variant_reports_unreachable_target(variant):
    g = diamond()
    g.add_node("Z", 5, 5)
    result = variant(g, "A", "Z")
    assert result.distance == float("inf")
    assert result.path == []


@pytest.mark.parametrize("variant", [dijkstra_array, dijkstra_lazy])
def test_variant_rejects_unknown_nodes(variant):
    with pytest.raises(KeyError):
        variant(diamond(), "A", "nowhere")


@pytest.mark.parametrize("variant", [dijkstra_array, dijkstra_lazy])
@pytest.mark.parametrize("seed", range(10))
def test_variant_agrees_with_indexed_heap_dijkstra(variant, seed):
    g = random_graph(seed)
    assert variant(g, 0).distances == dijkstra(g, 0).distances


def test_lazy_variant_reports_how_many_stale_entries_it_pushed():
    g = random_graph(3, n=60, p=0.3)
    lazy = dijkstra_lazy(g, 0)
    assert lazy.heap_pushes >= lazy.nodes_expanded
    assert lazy.max_frontier >= dijkstra(g, 0).max_frontier


def test_binary_heap_pops_in_order_and_matches_heapq():
    rng = random.Random(0)
    h, oracle = BinaryHeap(), []
    for _ in range(500):
        if rng.random() < 0.6 or not oracle:
            x = rng.randint(0, 100)
            h.push(x)
            heapq.heappush(oracle, x)
        else:
            assert h.pop() == heapq.heappop(oracle)
        assert len(h) == len(oracle)
    with pytest.raises(IndexError):
        BinaryHeap().pop()
