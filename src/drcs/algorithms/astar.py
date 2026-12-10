"""A* shortest path with an admissible, consistent straight-line heuristic.

The heuristic for node ``n`` is ``euclid(n, target) / v_max`` where ``v_max``
is the fastest road speed (road length divided by travel minutes) over the
open roads. No road can beat that speed, so the estimate never exceeds the
true remaining time (admissible), and the triangle inequality makes it
consistent, so a settled node is never reopened. When no finite speed bound
exists (no road of positive length, or a positive-length road that takes 0
minutes) the heuristic is 0 and A* behaves exactly like Dijkstra.
"""

from __future__ import annotations

import math

from drcs.algorithms.dijkstra import INF, PathResult, reconstruct
from drcs.structures.graph import Node, RoadGraph
from drcs.structures.heap import IndexedMinHeap


def max_speed(graph: RoadGraph) -> float:
    """Fastest open-road speed in km per minute, or 0 if unbounded or none.

    A road of zero length imposes no speed bound and is skipped. A road of
    positive length with zero minutes has unbounded speed, so 0 is returned
    to signal "no usable heuristic". O(V + E).
    """
    best = 0.0
    for u, v, minutes in graph.roads():
        if graph.is_blocked(u, v):
            continue
        (x1, y1), (x2, y2) = graph.coords(u), graph.coords(v)
        length = math.hypot(x1 - x2, y1 - y2)
        if length == 0:
            continue
        if minutes == 0:
            return 0.0
        best = max(best, length / minutes)
    return best


def astar(graph: RoadGraph, source: Node, target: Node, speed: float | None = None) -> PathResult:
    """Shortest travel time from ``source`` to ``target`` over open roads.

    Same result as Dijkstra, usually with fewer settled nodes. Worst case
    O((V + E) log V) time (same as Dijkstra, plus an O(V + E) scan for the
    heuristic), O(V) space. Raises KeyError for an unknown source or target.
    ``nodes_expanded`` counts settled nodes; ``distances`` holds them;
    ``heap_pushes`` and ``max_frontier`` are filled as in ``dijkstra``.

    ``speed`` is an optional precomputed ``max_speed(graph)``. Callers that
    run many searches on an unchanged graph pass it to skip the O(V + E) scan;
    it must not be lower than the true value or the result may be wrong.
    """
    if source not in graph:
        raise KeyError(f"unknown node: {source!r}")
    if target not in graph:
        raise KeyError(f"unknown node: {target!r}")

    if speed is None:
        speed = max_speed(graph)
    tx, ty = graph.coords(target)

    def h(node: Node) -> float:
        if speed == 0:
            return 0.0
        x, y = graph.coords(node)
        return math.hypot(x - tx, y - ty) / speed

    g_cost: dict[Node, float] = {source: 0}
    parent: dict[Node, Node | None] = {source: None}
    settled: dict[Node, float] = {}
    frontier = IndexedMinHeap()
    frontier.push(source, h(source))
    pushes, max_frontier = 1, 1

    while frontier:
        u, _ = frontier.pop()
        d = g_cost[u]
        settled[u] = d
        if u == target:
            break
        for v, w in graph.neighbors(u):
            if v in settled:
                continue
            nd = d + w
            if nd < g_cost.get(v, INF):
                g_cost[v] = nd
                parent[v] = u
                if v not in frontier:
                    pushes += 1
                frontier.push_or_update(v, nd + h(v))
                max_frontier = max(max_frontier, len(frontier))

    result = PathResult(
        distances=settled,
        nodes_expanded=len(settled),
        max_frontier=max_frontier,
        heap_pushes=pushes,
    )
    if target in settled:
        result.distance = settled[target]
        result.path = reconstruct(parent, target)
    return result
