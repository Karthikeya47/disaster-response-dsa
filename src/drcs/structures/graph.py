"""Road network as a weighted, undirected adjacency-list graph.

Each node has (x, y) coordinates in kilometres, used by the A* heuristic and
the visualizer. Each road has a travel time in minutes. A road can be
*blocked* (still exists, cannot be travelled) and later *cleared*; routing
algorithms only see open roads through ``neighbors``.

Space is O(V + E). Adjacency lists make ``neighbors`` O(deg(u)), which is what
Dijkstra and BFS need; an adjacency matrix would cost O(V^2) space and O(V)
per neighbour scan on a sparse city map.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterator

Node = Hashable


class RoadGraph:
    def __init__(self) -> None:
        self._coords: dict[Node, tuple[float, float]] = {}
        self._adj: dict[Node, dict[Node, float]] = {}
        self._blocked: set[frozenset] = set()

    # -- nodes ------------------------------------------------------------

    def add_node(self, node: Node, x: float = 0.0, y: float = 0.0) -> None:
        """Add an intersection. O(1). Raises KeyError on a duplicate id."""
        if node in self._adj:
            raise KeyError(f"duplicate node: {node!r}")
        self._coords[node] = (float(x), float(y))
        self._adj[node] = {}

    def __contains__(self, node: object) -> bool:
        """O(1)."""
        return node in self._adj

    def __len__(self) -> int:
        """Number of nodes. O(1)."""
        return len(self._adj)

    def nodes(self) -> list[Node]:
        """All nodes in insertion order. O(V)."""
        return list(self._adj)

    def coords(self, node: Node) -> tuple[float, float]:
        """O(1). Raises KeyError for an unknown node."""
        return self._coords[node]

    # -- roads ------------------------------------------------------------

    def add_road(self, u: Node, v: Node, minutes: float) -> None:
        """Add or replace the road u-v. O(1).

        Raises KeyError for unknown nodes and ValueError for a negative time
        or a self-loop.
        """
        self._require(u)
        self._require(v)
        if u == v:
            raise ValueError("a road cannot connect a node to itself")
        if minutes < 0:
            raise ValueError("travel time cannot be negative")
        self._adj[u][v] = minutes
        self._adj[v][u] = minutes

    def has_road(self, u: Node, v: Node) -> bool:
        """O(1)."""
        return u in self._adj and v in self._adj[u]

    def weight(self, u: Node, v: Node) -> float:
        """Travel time of road u-v. O(1). Raises KeyError if there is no road."""
        return self._adj[u][v]

    def set_weight(self, u: Node, v: Node, minutes: float) -> None:
        """Change the travel time of an existing road. O(1)."""
        self._require_road(u, v)
        self.add_road(u, v, minutes)

    def roads(self) -> Iterator[tuple[Node, Node, float]]:
        """Every road once, as (u, v, minutes), in insertion order. O(V + E)."""
        seen: set[frozenset] = set()
        for u, nbrs in self._adj.items():
            for v, w in nbrs.items():
                key = frozenset((u, v))
                if key not in seen:
                    seen.add(key)
                    yield u, v, w

    # -- dynamic state ----------------------------------------------------

    def block(self, u: Node, v: Node) -> None:
        """Mark road u-v impassable. O(1). Blocking twice is a no-op."""
        self._require_road(u, v)
        self._blocked.add(frozenset((u, v)))

    def unblock(self, u: Node, v: Node) -> None:
        """Reopen road u-v. O(1). Clearing an open road is a no-op."""
        self._require_road(u, v)
        self._blocked.discard(frozenset((u, v)))

    def is_blocked(self, u: Node, v: Node) -> bool:
        """O(1)."""
        return frozenset((u, v)) in self._blocked

    def blocked_roads(self) -> list[tuple[Node, Node]]:
        """Blocked roads in road insertion order. O(V + E)."""
        return [(u, v) for u, v, _ in self.roads() if self.is_blocked(u, v)]

    def neighbors(self, u: Node) -> Iterator[tuple[Node, float]]:
        """Open roads out of ``u`` as (neighbour, minutes). O(deg(u))."""
        for v, w in self._adj[u].items():
            if frozenset((u, v)) not in self._blocked:
                yield v, w

    # -- helpers ----------------------------------------------------------

    def _require(self, node: Node) -> None:
        if node not in self._adj:
            raise KeyError(f"unknown node: {node!r}")

    def _require_road(self, u: Node, v: Node) -> None:
        if not self.has_road(u, v):
            raise KeyError(f"no road between {u!r} and {v!r}")
