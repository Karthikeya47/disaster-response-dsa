# Complexity tables

One table per structure or algorithm, written so the report (Chapter 2) can copy it. Every bound below comes from the docstring of the operation. Where a docstring gives no bound, or gives one that the code does not match, the bound was derived by reading the code and the Notes column says "derived".

## Symbols

| Symbol | Meaning |
|---|---|
| n | number of items in the structure being discussed |
| V, E | nodes and roads of the road graph |
| deg(u) | number of roads at node u |
| alpha(n) | inverse Ackermann function, at most 4 for any realistic n |
| S | cost of one router call, one `dijkstra` or `astar` search: O((V + E) log V) |
| I, U, D | waiting incidents, idle units, depots in one dispatch round |
| N | events waiting in the simulation event heap |
| T | trips in flight (units that are moving) |
| k | incidents waiting in the urgency queue |
| L | nodes on one route |

How to read the columns:

- **Time** is the worst case unless the word "expected" or "amortised" appears. "Expected" means the bound holds for a hash function that spreads keys well. "Amortised" means the bound holds on average over a long sequence of calls, because an occasional call (a resize, a compaction) is expensive.
- **Space** is the extra memory the call needs beyond the structure itself. The size of the structure is given in the sentence above each table.
- A heap `key` is compared with `<`. The tables treat one comparison as O(1). When keys are tuples such as `(time, seq)` a comparison costs a few steps more, which does not change the order of growth.

## IndexedMinHeap (`structures/heap.py`)

Binary min-heap in a list, plus a position map (a built-in `dict`) from item to list index. Space for n items: O(n).

| Operation | Time | Space | Notes |
|---|---|---|---|
| `__len__`, `__bool__` | O(1) | O(1) | `__bool__` has no docstring bound (derived) |
| `__contains__` | O(1) expected | O(1) | Dictionary lookup in the position map |
| `push(item, key)` | O(log n) | O(1) | Sift up. `KeyError` if the item is already present |
| `pop()` | O(log n) | O(1) | Swap root with last, sift down. `IndexError` when empty |
| `peek()` | O(1) | O(1) | `IndexError` when empty |
| `key_of(item)` | O(1) expected | O(1) | `KeyError` if absent |
| `update(item, key)` | O(log n) | O(1) | Decrease-key sifts up, increase-key sifts down. Needs the position map |
| `push_or_update(item, key)` | O(log n) | O(1) | Used by Dijkstra and A* |
| `remove(item)` | O(log n) | O(1) | Removes from any position. Needs the position map |
| `items()` | O(n) | O(n) | Copy of the `(item, key)` pairs in heap-array order, not sorted |

Why this structure. A plain binary heap cannot find an entry that is not on top, so it cannot lower a key or cancel an entry. The simulator needs both: escalating an incident changes a key (`update`), and cancelling an incident or a stale arrival event deletes an arbitrary entry (`remove`). The position map makes both O(log n); without it they cost O(n) to find the entry. Benchmark evidence is mixed and is reported honestly in `docs/results/README.md`: on sparse city maps the plain heap with lazy deletion is faster in CPython (V = 2500: 6.009 ms lazy against 7.76 ms indexed, `dijkstra_sparse.csv`), because keeping the position map up to date costs more than a few duplicate entries. On dense graphs the indexed heap wins (V = 400: 14.118 ms against 15.249 ms, and 400 pushes against 1328, `dijkstra_dense.csv`). The heap is kept because of `update` and `remove`, not because it is faster on sparse maps. See [ADR 0001](adr/0001-indexed-heap-for-queues.md).

## BinaryHeap (`structures/binary_heap.py`)

Plain binary min-heap in a list, with no position map. It exists only as the baseline for `dijkstra_lazy`. Space for n items: O(n).

| Operation | Time | Space | Notes |
|---|---|---|---|
| `__len__`, `__bool__` | O(1) | O(1) | `__bool__` has no docstring bound (derived) |
| `push(value)` | O(log n) | O(1) | Duplicates allowed, no uniqueness check |
| `pop()` | O(log n) | O(1) | `IndexError` when empty |

Why this structure. It is the control in the experiment: it shows what the position map of the indexed heap buys and what it costs. It has no `peek`, `update` or `remove` on purpose. Evidence: `dijkstra_sparse.csv` and `dijkstra_dense.csv` (the "lazy heap" rows).

## HashMap (`structures/hash_map.py`)

Separate chaining: an array of buckets, each a short list of `[key, value, slot]` entries. The bucket is `hash(key) & (capacity - 1)`, so capacity is a power of two (minimum 8). The table doubles when an insert would push entries per bucket above 0.75. A second list keeps entries in insertion order so iteration is deterministic. Space for n entries: O(n), and it is O(peak n) because the table never shrinks.

| Operation | Time | Space | Notes |
|---|---|---|---|
| `__len__`, `__bool__`, `capacity` | O(1) | O(1) | `__bool__` has no docstring bound (derived) |
| `__contains__`, `__getitem__`, `get` | O(1) expected | O(1) | Worst case O(n) if every key lands in one bucket (derived) |
| `__setitem__` | O(1) amortised | O(1) | A resize costs O(n), but the capacity doubles each time, so the total rehash cost over n inserts is O(n). Overwriting keeps the key's iteration position |
| `__delitem__` | O(1) expected, amortised | O(1) | Leaves a `None` tombstone in the order list, compacted now and then in O(n). `KeyError` if absent |
| `pop(key, default)` | O(1) expected | O(1) | `_find` then `del`, two chain walks, still O(1) (derived) |
| `__iter__` | O(n) for a full pass | O(1) | Generator, skips tombstones |
| `keys()`, `values()`, `items()` | O(n) | O(n) | Insertion order, not hash order |

Why this structure. The simulator looks up units, incidents, events, trips and zones by id thousands of times, so it needs constant-time lookup by key. A sorted list or a search tree would cost O(log n) per lookup, and a linear list O(n). Chaining was chosen over open addressing because deletion is a plain list removal with no probe sequence to repair, and a poor hash only slows one chain. The insertion-order list exists because Python randomises string hashes between runs, and the project rule is that the same seed gives the same output byte for byte. There is no benchmark for the hash map. The evidence is `tests/test_hash_map.py` (random operation sequences compared with a built-in `dict`) and `tests/test_registries.py`. See [ADR 0004](adr/0004-hand-written-hash-map-registries.md).

## RingQueue (`structures/ring_queue.py`)

FIFO queue on a circular buffer: a list of slots, a head index and a size, with the tail at `(head + size) % capacity`. The buffer doubles when full. Space: O(peak n), minimum 4 slots, never shrinks.

| Operation | Time | Space | Notes |
|---|---|---|---|
| `__len__`, `__bool__` | O(1) | O(1) | `__bool__` has no docstring bound (derived) |
| `enqueue(item)` | O(1) amortised | O(1) | Growing is O(n), done once per doubling |
| `dequeue()` | O(1) | O(1) | `IndexError` when empty. Clears the slot |
| `peek()` | O(1) | O(1) | `IndexError` when empty |

Why this structure. Breadth-first search dequeues from the front once per node. A list with `pop(0)` shifts every element, which is O(n) per dequeue and makes BFS quadratic. A ring buffer never shifts. `collections.deque` is not used because the structure is the thing being demonstrated. There is no benchmark for it. Evidence: `tests/test_ring_queue.py` (wrap-around, growth, and random operations against `deque`). `bfs_reachable` is the only user, and the simulation does not call it (see `docs/ARCHITECTURE.md`).

## UnionFind (`structures/union_find.py`)

Disjoint-set forest with union by rank and path halving (a form of path compression). Space for n items: O(n), three `dict`s (parent, rank, insertion index).

| Operation | Time | Space | Notes |
|---|---|---|---|
| `__len__`, `count` | O(1) | O(1) | `count` is the number of disjoint sets |
| `add(item)` | O(1) | O(1) | No-op if present |
| `find(item)` | O(alpha(n)) amortised | O(1) | Iterative, so a long chain cannot hit the recursion limit. `KeyError` if unknown |
| `union(a, b)` | O(alpha(n)) amortised | O(1) | Returns `True` if the sets were separate |
| `connected(a, b)` | O(alpha(n)) amortised | O(1) | Two finds |
| `groups()` | O(n alpha(n)) | O(n) | Docstring says O(n). The code calls `find` once per item, so the exact bound is O(n alpha(n)); in practice the same. Deterministic order |

Why this structure. Labelling the connected components of the open road network means asking "are these two intersections joined?" once per open road. Union-find answers each question in almost constant time and needs one pass over the roads, whereas a BFS or DFS from every unlabelled node needs an adjacency walk and a queue or stack. The honest caveat: blocking a road deletes an edge, and union-find cannot undo a union. So the simulator builds a fresh `UnionFind` on every relabel (`components` does this), which costs O(V + E alpha(V)), the same order as one BFS labelling. The benefit is simplicity, one pass over the edge list, and a deterministic group order, not an incremental update. There is no benchmark for it. Evidence: `tests/test_union_find.py` (including random graphs against a BFS labelling) and `tests/test_connectivity.py` (against `networkx`). See [ADR 0003](adr/0003-union-find-for-isolated-zones.md).

## RoadGraph (`structures/graph.py`)

Weighted undirected adjacency lists: `dict` of node to `dict` of neighbour to minutes, plus a `set` of blocked roads (each a `frozenset` of two nodes) and a coordinate per node. Space: O(V + E), each road stored in both endpoint lists.

| Operation | Time | Space | Notes |
|---|---|---|---|
| `add_node(node, x, y)` | O(1) | O(1) | `KeyError` on a duplicate id |
| `__contains__`, `__len__`, `coords(node)` | O(1) | O(1) | |
| `nodes()` | O(V) | O(V) | Insertion order |
| `add_road(u, v, minutes)` | O(1) | O(1) | Adds or replaces. `ValueError` for a negative time or a self-loop. Zero minutes is allowed |
| `has_road(u, v)`, `weight(u, v)` | O(1) | O(1) | `weight` raises `KeyError` if there is no road |
| `set_weight(u, v, minutes)` | O(1) | O(1) | `KeyError` if no road. Also raises `ValueError` for a negative time (through `add_road`) |
| `block(u, v)`, `unblock(u, v)` | O(1) | O(1) | Reversible. Doing it twice is a no-op. `KeyError` if no road |
| `is_blocked(u, v)` | O(1) | O(1) | |
| `neighbors(u)` | O(deg(u)) | O(1) | Generator over open roads only, so blocked roads are invisible to every algorithm |
| `roads()` | O(V + E) | O(E) | Each road once. The extra space is the `seen` set of road keys (derived) |
| `blocked_roads()` | O(V + E) | O(E + number blocked) | Walks `roads()` (derived) |

Why this structure. A city map is sparse: in the benchmark cities E / V is about 1.7 (4177 roads for 2500 nodes), so each intersection meets about 3.3 roads on average (2E / V). Adjacency lists use O(V + E) memory and let Dijkstra and BFS scan a node's neighbours in O(deg(u)). An adjacency matrix would need O(V^2) memory, 6.25 million cells for V = 2500, and O(V) per neighbour scan. Blocking is stored apart from the weights, so unblocking restores the road with its weight unchanged, whereas deleting the edge would lose it. See [ADR 0002](adr/0002-adjacency-list-graph-with-reversible-blocking.md). The sparse benchmark shows the cost of ignoring sparsity from the algorithm side: the O(V^2) array Dijkstra is 21 times slower than the indexed heap at V = 2500 (165.335 ms against 7.76 ms).

## Shortest paths (`algorithms/dijkstra.py`, `algorithms/astar.py`)

All return a `PathResult` with `distance`, `path`, `distances` (every settled node, so O(V) space), `nodes_expanded`, `max_frontier` and `heap_pushes`. Unreachable gives distance `inf` and an empty path. All raise `KeyError` for an unknown source or target.

| Operation | Time | Space | Notes |
|---|---|---|---|
| `reconstruct(parent, target)` | O(path length) | O(path length) | Walks parent links back |
| `dijkstra(graph, source, target=None)` | O((V + E) log V) | O(V) | Indexed heap with decrease-key, so the frontier never exceeds V entries. Stops early once `target` is settled |
| `dijkstra_lazy(...)` | O((V + E) log E) | O(V + E) | Plain heap with lazy deletion: pushes a duplicate and skips stale entries. Up to E entries in the heap (docstring). Since E < V^2, log E is O(log V), so the order of growth equals `dijkstra`; the cost shows in memory and constants |
| `dijkstra_array(...)` | O(V^2) | O(V) | Linear scan for the closest unsettled node, no heap. `max_frontier` and `heap_pushes` stay 0 |
| `max_speed(graph)` | O(V + E) | O(E) | Fastest open-road speed in km per minute. Returns 0 when no usable bound exists. Space from `roads()` (derived) |
| `astar(graph, source, target, speed=None)` | O((V + E) log V) worst case | O(V) | Same worst case as Dijkstra. When `speed` is not given it first runs `max_speed`, an O(V + E) scan. The docstring says "O(E) scan"; `max_speed` itself documents O(V + E), which is what the code does. `max_frontier` and `heap_pushes` are never filled in (stay 0) |

Why these structures. Road maps are sparse, so a heap-based Dijkstra beats the O(V^2) array version. `dijkstra_sparse.csv`, V = 2500, E = 4177: indexed heap 7.76 ms, lazy heap 6.009 ms, array 165.335 ms. On dense graphs (`dijkstra_dense.csv`, V = 400, E = 39818) the three are close: 14.118, 15.249 and 17.036 ms, so the array version is within about 21 percent of the best, and the lazy heap pushes 1328 entries against 400 for the indexed heap. A* uses the same indexed heap plus a straight-line heuristic scaled by the fastest road speed, so it never overestimates the remaining time. `astar_vs_dijkstra.csv` at 50x50 (V = 2500): 567.6 nodes settled per query against 1143.6, and 2.048 ms against 3.692 ms. The benchmark passes a precomputed `speed`. The simulator and the CLI call the router as `router(graph, source, target)` with no `speed`, so with `--router astar` every route query pays the O(V + E) `max_speed` scan again. Tests: `tests/test_routing.py` and `tests/test_astar.py` (against `networkx`), `tests/test_dijkstra_variants.py`.

## Connectivity (`algorithms/connectivity.py`)

| Operation | Time | Space | Notes |
|---|---|---|---|
| `bfs_reachable(graph, sources)` | O(V + E) | O(V) | Uses `RingQueue`. Nodes in discovery order. `KeyError` for an unknown source |
| `components(graph)` | O(V + E alpha(V)) | O(V) | Builds a new `UnionFind`, one union per open road. This is what the simulation calls |
| `isolated_zones(graph, depots)` | O(V + E alpha(V)) | O(V + D) | Components containing no depot. The docstring bound covers the `components` call; the depot scan adds O(V + D), derived. `KeyError` for an unknown depot |

Notes. Blocked roads are invisible to all three because they read the graph through `neighbors` and `is_blocked`. The simulation calls `components` and does its own depot check in `_relabel_zones`; it does not call `isolated_zones` or `bfs_reachable`.

## Dispatch strategies (`strategies.py`)

A strategy is `choose(waiting, idle, route) -> list[Assignment]`. Here I is the number of waiting incidents passed in, U the idle units, and S the cost of one `route` call. A `PathResult` kept in memory holds a `distances` dict of up to V entries.

| Operation | Time | Space | Notes |
|---|---|---|---|
| `PriorityGreedy.choose` | O(I * U) route queries per round (docstring), so O(I * U * S) | O(U + A * V) | Walks incidents in urgency order and takes the closest compatible unit. Only compatible pairs are routed. `free.remove` is O(U) per assignment. Only the best result per incident is kept, so the memory term is one `PathResult` per assignment A (derived) |
| `NearestUnit.choose` | O(I * U) route queries, plus O(P log P) to sort the P <= I * U candidate pairs and O(P) to pick | O(P * V) | Derived. The docstring says O(min(I, U) * I * U) for picking the pairs; the code sorts once and scans once, so the exact bound is O(P log P). Every candidate keeps its `PathResult`, hence the memory term |
| `BatchedOptimal.choose` | At most batch * U route queries (cached) plus the greedy remainder, plus a search of O((U + 1)^b) nodes in the worst case, b = batch size | O(b * U * V) | The docstring says O(U ** batch); because each incident may also be skipped, the exact worst case is (U + 1)^b (derived). Pruning makes it far smaller in practice. The default batch is 6, so the exponent is bounded. The greedy remainder is `PriorityGreedy` on the leftover units: O(R * U) route queries for R incidents beyond the batch |
| `severity_weight(incident)` | O(1) | O(1) | `2 ** (severity - 1)` |

Why these strategies. They are the comparison the title promises. `strategies.csv` (10 seeds, 12x12 city, 60 incidents, 15 road events), mean over seeds of severity-weighted response in minutes:

| strategy | stay | return |
|---|---|---|
| priority-greedy | 10.42 | 11.82 |
| nearest-unit | 10.49 | 11.62 |
| batched-optimal | 11.40 | 12.89 |

Priority-greedy is best under `stay`; under `return` nearest-unit is slightly better (11.62 against 11.82). Batched-optimal is optimal inside each round but myopic across rounds, so it comes last in both columns. Tests: `tests/test_strategies.py`.

## Domain helper (`domain.py`)

| Operation | Time | Space | Notes |
|---|---|---|---|
| `urgency_key(incident, aging_minutes)` | O(1) | O(1) | `(reported_at - severity * aging_minutes, reported_at, id)`. The key is fixed while the incident waits, so aging never needs a heap refresh. See [ADR 0005](adr/0005-aging-as-a-static-heap-key.md) |

## Simulation (`simulation.py`)

State: the event heap (N entries), the urgency heap (k entries), six `HashMap` registries, the graph. Space: O(V + E + U + I + N + T * L), where I counts all incidents. Bounds in this table are **derived** from the code unless the Notes say "docstring". Expected hash-map costs are folded into the figures.

| Operation | Time | Space | Notes |
|---|---|---|---|
| `Simulation(...)` | O(U + U * D) | O(U + D) | One `HashMap` insert per unit. When no depots are given, the default dedup scans a list, O(U * D) |
| `report(incident)` | O(log N) expected | O(1) | Registers the incident and schedules a `reported` event. `KeyError` on a duplicate id or an unknown node |
| `block_road`, `clear_road`, `reweight_road`, `escalate`, `cancel` | O(log N) expected | O(1) | Each schedules one event. `KeyError` for a missing road or an unknown incident |
| `run(until=None)` | O(Ev * log N) plus the handlers below | O(1) beyond the state | Ev is the number of events processed. Relabelling and dispatching run once per pass of the outer loop, which is once per distinct event time, plus one more pass when an event is scheduled for the instant that is already being processed (a unit that is already on scene) |
| Relabel zones (`_relabel_zones`) | O(V + E alpha(V)) | O(V) | Docstring. Rebuilds the node-to-zone `HashMap` from `components`. Runs only if a road changed since the last relabel |
| Road event, replan (`_on_road`) | O(T * (S + L)) per road event | O(L) | Every trip in flight is replanned, including return trips, once per road event (not once per timestamp). Each replan is one router call plus walking the legs. `_advance` removes legs with `list.pop(0)`, so one call is O(L^2) in the worst case |
| Reroute decision (`_replan`) | O(S + L + log N) | O(L) | Docstring says "O(route search)". Cancels and schedules at most one event |
| Dispatch round (`_dispatch`) | O(U + k log k + k * U + strategy + A * (log k + log N + L)) | O(k + U) | A is the number of assignments. The k * U term is the cut-off check, which scans the idle list only for incidents inside an isolated zone. Returns at once if nothing is waiting |
| Urgency order snapshot (`_waiting_in_order`) | O(k log k) | O(k) | Copies the waiting heap into a temporary heap and pops it empty, so the live queue is untouched. The dispatcher never pops the live queue to read the order |
| Escalate event (`_on_escalated`) | O(log k) | O(1) | `update` on the waiting heap if the incident is waiting |
| Cancel event (`_on_cancelled`) | O(log k) waiting; O(L + log N) dispatched; O(log N) on scene | O(1) | Waiting: heap `remove`. Dispatched: stop the trip. On scene: cancel the `resolved` event |
| Arrival (`_on_arrived`) | O(L + log N) | O(L) | Closes the trip and schedules `resolved` |
| Resolution (`_on_resolved`) | O(1) with policy `stay`; O(D * S + L + log N) with `return` | O(L) | `return` routes to every depot and picks the closest |
| Metrics (`_metrics`) | O(I) | O(I) | One pass for served incidents plus a group by severity |

Why this structure. The event loop is the highest-level design choice: [ADR 0006](adr/0006-event-driven-simulation.md). Time advances from one event to the next instead of in fixed ticks, so cost depends on the number of events, not on the length of simulated time. The urgency queue is an indexed heap for `update` and `remove` (ADR 0001). Registries are hand-written hash maps (ADR 0004).
