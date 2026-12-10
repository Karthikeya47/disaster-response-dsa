# 0003: Union-find for isolated zones

## Status

Accepted.

## Context

After a road is blocked, parts of the city may be cut off from every depot. The system must know which zones those are, so that incidents inside them are reported as cut off instead of being searched for routes that do not exist. The question is asked after every batch of road changes.

## Decision

`components(graph)` (`src/drcs/algorithms/connectivity.py`) builds a `UnionFind` with one set per node, then unions the two ends of every open road. `UnionFind` uses union by rank and path halving, so each operation is O(alpha(n)) amortised. `Simulation._relabel_zones` calls `components`, numbers the components, and calls a component with no depot an **isolated zone**. It runs only when a road changed, and at most once per pass of the event loop, after all events with the same time are applied. The node-to-zone numbers also let the dispatcher check whether an idle unit is inside the same isolated zone as an incident.

## Alternatives considered

- **BFS from the depots** (`bfs_reachable`, which exists and uses `RingQueue`). Also O(V + E), and everything not reached is isolated. It does not give zone numbers, so the dispatcher could not tell whether an idle unit sits in the same depotless zone as an incident.
- **DFS or BFS component labelling.** Same cost as union-find, with an explicit stack or queue and a visited set.
- **Incremental dynamic connectivity.** Handles edge deletion without a rebuild, but the algorithms are far more complex and unjustified at this scale.

## Consequences

- Union-find cannot undo a union, and blocking a road is an edge deletion. So the structure is **rebuilt from scratch on every relabel**: O(V + E alpha(V)), the same order as one BFS. The structure gives simplicity, one pass over the edge list and a deterministic group order (`groups()`), not an incremental update.
- `isolated_zones()` exists as a public function, but the simulation inlines the same logic so it can keep the zone numbers. `bfs_reachable` and `RingQueue` are therefore not on the simulation path.
- Cut-off incidents stay in the urgency queue and are re-tested every dispatch round, so they are served once a road reconnects the zone.

## Evidence

There is no benchmark for connectivity. The evidence is tests: `tests/test_union_find.py` (including random graphs against a BFS labelling and a long chain, which exercises path compression), `tests/test_connectivity.py` (`components` against `networkx` on random graphs, isolated zones, split and rejoin), `tests/test_isolated_zones.py` (a cut-off incident is flagged and unserved, then served once the road clears; zone changes are logged; no route search into a cut-off area).
