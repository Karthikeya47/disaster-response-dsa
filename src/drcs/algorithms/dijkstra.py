"""Dijkstra's shortest paths, plus two baselines used in the report.

``dijkstra`` uses the indexed min-heap: each vertex is in the frontier at
most once and a shorter tentative distance is applied with ``update``
(decrease-key), so it runs in O((V + E) log V) and the frontier never
exceeds V entries.

``dijkstra_lazy`` uses a plain binary heap. It cannot find an entry to
lower its key, so it pushes a duplicate and skips stale entries when they
surface: O((V + E) log E) time and up to E heap entries.

``dijkstra_array`` keeps tentative distances in a plain array and scans it
for the minimum: O(V^2) time, no heap at all. On dense graphs, where E is
close to V^2, this is competitive; on sparse road maps it is not.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from drcs.structures.binary_heap import BinaryHeap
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
    max_frontier: int = 0
    heap_pushes: int = 0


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
    pushes, max_frontier = 1, 1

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
                if v not in frontier:
                    pushes += 1
                frontier.push_or_update(v, nd)
                max_frontier = max(max_frontier, len(frontier))

    result = PathResult(
        distances=settled,
        nodes_expanded=len(settled),
        max_frontier=max_frontier,
        heap_pushes=pushes,
    )
    if target is not None and target in settled:
        result.distance = settled[target]
        result.path = reconstruct(parent, target)
    return result


def _check(graph: RoadGraph, source: Node, target: Node | None) -> None:
    if source not in graph:
        raise KeyError(f"unknown node: {source!r}")
    if target is not None and target not in graph:
        raise KeyError(f"unknown node: {target!r}")


def _finish(
    settled: dict, parent: dict, target: Node | None, pushes: int = 0, max_frontier: int = 0
) -> PathResult:
    result = PathResult(
        distances=settled,
        nodes_expanded=len(settled),
        max_frontier=max_frontier,
        heap_pushes=pushes,
    )
    if target is not None and target in settled:
        result.distance = settled[target]
        result.path = reconstruct(parent, target)
    return result


def dijkstra_lazy(graph: RoadGraph, source: Node, target: Node | None = None) -> PathResult:
    """Dijkstra with a plain binary heap and lazy deletion of stale entries.

    O((V + E) log E) time, O(E) heap space. ``heap_pushes`` and
    ``max_frontier`` show the duplicate entries the indexed heap avoids.
    """
    _check(graph, source, target)
    tentative: dict[Node, float] = {source: 0}
    parent: dict[Node, Node | None] = {source: None}
    settled: dict[Node, float] = {}
    frontier = BinaryHeap()
    order = {n: i for i, n in enumerate(graph.nodes())}  # comparable tie-break
    frontier.push((0, order[source], source))
    pushes, max_frontier = 1, 1
    while frontier:
        d, _, u = frontier.pop()
        if u in settled:
            continue  # stale entry left behind by a later, shorter push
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
                frontier.push((nd, order[v], v))
                pushes += 1
                max_frontier = max(max_frontier, len(frontier))
    return _finish(settled, parent, target, pushes, max_frontier)


def dijkstra_array(graph: RoadGraph, source: Node, target: Node | None = None) -> PathResult:
    """Dijkstra with a linear scan for the closest unsettled node. O(V^2) time, O(V) space."""
    _check(graph, source, target)
    nodes = graph.nodes()
    index = {n: i for i, n in enumerate(nodes)}
    dist = [INF] * len(nodes)
    done = [False] * len(nodes)
    parent: dict[Node, Node | None] = {source: None}
    settled: dict[Node, float] = {}
    dist[index[source]] = 0
    for _ in range(len(nodes)):
        best, best_i = INF, -1
        for i, d in enumerate(dist):
            if not done[i] and d < best:
                best, best_i = d, i
        if best_i < 0:
            break  # the rest is unreachable
        done[best_i] = True
        u = nodes[best_i]
        settled[u] = best
        if u == target:
            break
        for v, w in graph.neighbors(u):
            j = index[v]
            if not done[j] and best + w < dist[j]:
                dist[j] = best + w
                parent[v] = u
    return _finish(settled, parent, target)
