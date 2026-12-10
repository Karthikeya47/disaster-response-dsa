"""Connectivity of the open road network.

Blocked roads are invisible here, so these answer "who can still reach whom
by road right now". ``bfs_reachable`` explores from given sources with a
queue; ``components`` labels the whole network with union-find in one pass
over the roads; ``isolated_zones`` is the project's disaster notion: a
component with no depot, where incidents cannot be reached.
"""

from __future__ import annotations

from collections.abc import Iterable

from drcs.structures.graph import Node, RoadGraph
from drcs.structures.ring_queue import RingQueue
from drcs.structures.union_find import UnionFind


def bfs_reachable(graph: RoadGraph, sources: Iterable[Node]) -> list[Node]:
    """Nodes reachable from any source over open roads, in BFS discovery order.

    Sources come first in the order given (duplicates ignored), then nodes by
    increasing hop count. O(V + E). Raises KeyError for an unknown source.
    """
    seen: set[Node] = set()
    order: list[Node] = []
    queue = RingQueue()
    for s in sources:
        if s not in graph:
            raise KeyError(f"unknown node: {s!r}")
        if s not in seen:
            seen.add(s)
            order.append(s)
            queue.enqueue(s)
    while queue:
        u = queue.dequeue()
        for v, _ in graph.neighbors(u):
            if v not in seen:
                seen.add(v)
                order.append(v)
                queue.enqueue(v)
    return order


def components(graph: RoadGraph) -> list[list[Node]]:
    """Connected components of the open road network. O(V + E alpha(V)).

    Each component lists nodes in graph insertion order; components are
    ordered by their first node.
    """
    uf = UnionFind()
    for n in graph.nodes():
        uf.add(n)
    for u, v, _ in graph.roads():
        if not graph.is_blocked(u, v):
            uf.union(u, v)
    return uf.groups()


def isolated_zones(graph: RoadGraph, depots: Iterable[Node]) -> list[list[Node]]:
    """Components that contain none of the ``depots``. O(V + E alpha(V)).

    Raises KeyError for a depot that is not in the graph.
    """
    depot_list = list(depots)
    for d in depot_list:
        if d not in graph:
            raise KeyError(f"unknown node: {d!r}")
    depot_set = set(depot_list)
    return [c for c in components(graph) if not any(n in depot_set for n in c)]
