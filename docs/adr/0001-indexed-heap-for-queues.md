# 0001: Indexed heap for the queues

## Status

Accepted.

## Context

The system keeps three priority queues: the event queue (what happens next, by time), the incident queue (who is served next, by urgency) and the frontier of the shortest-path search (which node to settle next). Two of them need more than "push" and "pop the smallest":

- An incident can be **escalated** after it was queued, so its key changes (`update`).
- An incident can be **cancelled** while waiting, and several events become stale and must be cancelled (`remove`): the `arrived` or `returned` event of a trip that is rerouted, stopped or redirected, and the `resolved` event of an incident that is cancelled while a unit is on scene.
- Dijkstra and A* want **decrease-key** when a shorter route to a node is found.

## Decision

Use one structure for all three: `IndexedMinHeap` (`src/drcs/structures/heap.py`), a binary min-heap in a list plus a position map from item to list index. Keys are tuples such as `(time, seq)` or the urgency key, so ties are broken the same way on every run. With the position map, `update` and `remove` cost O(log n).

## Alternatives considered

- **Plain binary heap with lazy deletion** (`BinaryHeap`, kept as the benchmark baseline). Instead of decreasing a key, push a duplicate and skip stale entries when they surface. Simple, and faster on sparse maps in CPython. But it cannot cancel an arbitrary event or re-key an incident without marking entries as dead and carrying that flag everywhere.
- **Sorted list.** Cancel and re-key are O(n) and every insert is O(n).
- **Unsorted list.** Insert is O(1) but finding the minimum is O(n) on every pop.

## Consequences

- One tested structure serves three jobs, and the escalation and cancellation features are direct calls (`update`, `remove`).
- The position map costs memory and time on every swap. On sparse road maps this makes Dijkstra slower than the lazy version. The heap is kept for the features, not for raw speed there.
- The dispatcher needs the whole urgency order, not only the top, so each round copies the waiting heap and pops the copy empty, O(k log k). The live queue stays untouched.
- The position map is a built-in `dict`, not the hand-written `HashMap`. See ADR 0004.

## Evidence

Benchmarks (`docs/results/dijkstra_sparse.csv`, `dijkstra_dense.csv`, one run on the development laptop):

| Graph | indexed heap | lazy heap | pushes (indexed / lazy) |
|---|---|---|---|
| sparse grid city, V = 2500, E = 4177 | 7.64 ms | 5.909 ms | 2500 / 2831 |
| dense random, V = 400, E = 39818 | 14.569 ms | 15.463 ms | 400 / 1328 |

On the dense graph the lazy frontier peaks at 1226 entries against 391 for the indexed heap.

Tests: `tests/test_heap.py` (random operation sequences against `heapq`, plus update, remove, duplicate and missing-item cases), `tests/test_incident_lifecycle.py` (escalation moves an incident ahead, cancellation removes it from the queue), `tests/test_dynamic_roads.py` (rerouting cancels the old arrival event), `tests/test_dijkstra_variants.py` (lazy variant agrees with the indexed one).
