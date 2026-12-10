# 0002: Adjacency-list graph with reversible blocking

## Status

Accepted.

## Context

The city is a road network: a few thousand intersections, each joined to about three others on average. During a disaster roads are **blocked** and later **cleared**, and a road's travel time can change. Routing must always see the current state. A blocked road still exists, so clearing it must bring back the same road with the same travel time.

## Decision

`RoadGraph` (`src/drcs/structures/graph.py`) stores:

- an adjacency list per node: `node -> {neighbour: minutes}`, each road in both endpoint lists;
- a separate set of blocked roads (each a `frozenset` of its two endpoints);
- coordinates per node, for the A* heuristic.

`neighbors(u)` yields only open roads, so every algorithm (Dijkstra, A*, BFS, components) ignores blocked roads without any change to its own code. `block`, `unblock`, `set_weight` and `is_blocked` are O(1). A road is blocked in both directions at once.

## Alternatives considered

- **Adjacency matrix.** O(V^2) memory (6.25 million cells at V = 2500, while the city has only 4177 roads) and O(V) to list one node's neighbours.
- **Edge list.** O(E) to find the roads at one node, which Dijkstra does for every node.
- **Delete the road when blocked, add it back when cleared.** Needs a side table to remember the weight, which is the blocked set under another name, and `add_road` would silently overwrite a changed weight.
- **Set the weight to infinity.** A blocked road would still appear as a neighbour, and the A* speed bound and the connectivity code would each need a special case.

## Consequences

- Memory is O(V + E) and a neighbour scan is O(deg(u)).
- Blocking never loses information: `set_weight` on a blocked road is remembered and takes effect when the road reopens.
- `neighbors` builds one `frozenset` per road visited to test the blocked set. This is a constant-factor cost.
- Roads are undirected, so one-way streets cannot be modelled.
- `blocked_roads()` and `roads()` are O(V + E), because they walk every adjacency list.

## Evidence

- Sparsity: the benchmark cities have 4177 roads for 2500 nodes (E / V is about 1.7, so the average degree is about 3.3; `dijkstra_sparse.csv`). On this graph the O(V^2) array Dijkstra takes 164.469 ms against 7.64 ms for the heap version, which shows what ignoring sparsity costs.
- Tests: `tests/test_dynamic_roads.py` (a road blocked before dispatch is never used, blocking twice is harmless, a cleared road gives a shortcut, an event on a missing road is rejected), `tests/test_astar.py` (blocked roads respected, a blocked fast road does not break the heuristic), `tests/test_connectivity.py` (split and rejoin), `tests/test_routing.py` (negative weight rejected, zero weight allowed).
