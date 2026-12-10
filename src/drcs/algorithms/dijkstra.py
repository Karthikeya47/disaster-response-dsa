"""Dijkstra's shortest paths using the indexed min-heap.

With an indexed heap each vertex is in the frontier at most once and a
shorter tentative distance is applied with ``update`` (decrease-key), so the
run time is O((V + E) log V) and the frontier never exceeds V entries.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from drcs.structures.graph import Node, RoadGraph
from drcs.structures.heap import IndexedMinHeap

INF = float("inf")


@dataclass
class PathResult:
    """Outcome of a shortest-path search.

    ``distance`` and ``path`` describe the route to the target (``inf`` and
    ``[]`` when unreachable, or when no target was given). ``distances``
    holds every settled node. ``nodes_expanded`` counts settled nodes and is
    the metric used to compare Dijkstra with A*.
    """

    distance: float = INF
    path: list[Node] = field(default_factory=list)
    distances: dict[Node, float] = field(default_factory=dict)
    nodes_expanded: int = 0


def reconstruct(parent: dict[Node, Node | None], target: Node) -> list[Node]:
    """Walk parent links back from ``target``. O(path length)."""
    path = [target]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])
    path.reverse()
    return path


def dijkstra(graph: RoadGraph, source: Node, target: Node | None = None) -> PathResult:
    """Shortest travel times from ``source`` over open roads.

    Stops early once ``target`` is settled. O((V + E) log V) time, O(V) space.
    Raises KeyError for an unknown source or target.
    """
    if source not in graph:
        raise KeyError(f"unknown node: {source!r}")
    if target is not None and target not in graph:
        raise KeyError(f"unknown node: {target!r}")

    tentative: dict[Node, float] = {source: 0}
    parent: dict[Node, Node | None] = {source: None}
    settled: dict[Node, float] = {}
    frontier = IndexedMinHeap()
    frontier.push(source, 0)

    while frontier:
        u, d = frontier.pop()
        settled[u] = d
        if u == target:
            break
        for v, w in graph.neighbors(u):
            if v in settled:
                continue
            nd = d + w
            if nd < tentative.get(v, INF):
                tentative[v] = nd
                parent[v] = u
                frontier.push_or_update(v, nd)

    result = PathResult(distances=settled, nodes_expanded=len(settled))
    if target is not None and target in settled:
        result.distance = settled[target]
        result.path = reconstruct(parent, target)
    return result
