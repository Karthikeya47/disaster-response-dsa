# Architecture

The system is a seeded, event-driven simulator. A city (a road graph plus a fleet of units) and a scenario (incidents and road events over time) go in. A timeline and a metrics summary come out. The same inputs always give the same output, byte for byte.

## Layers

Imports point from a layer to the layers listed before it (the diagram below shows every edge). The one exception is the CLI, which loads `bench` lazily when the `bench` command runs. The core package `src/drcs/` uses only the Python standard library.

| Layer | Modules | What it holds |
|---|---|---|
| Structures | `structures/heap.py`, `binary_heap.py`, `hash_map.py`, `ring_queue.py`, `union_find.py`, `graph.py` | The hand-written data structures: `IndexedMinHeap`, `BinaryHeap`, `HashMap`, `RingQueue`, `UnionFind`, `RoadGraph` |
| Algorithms | `algorithms/dijkstra.py`, `astar.py`, `connectivity.py` | Shortest paths (`dijkstra`, `dijkstra_lazy`, `dijkstra_array`, `astar`) and connectivity (`bfs_reachable`, `components`, `isolated_zones`) |
| Domain | `domain.py` | `Incident`, `Unit`, `urgency_key` (the aging rule) |
| Strategies | `strategies.py` | `PriorityGreedy`, `NearestUnit`, `BatchedOptimal`, all with the same `choose(waiting, idle, route)` interface |
| Simulation | `simulation.py` | `Simulation`: the event loop, trips, rerouting, zone relabelling, dispatch rounds, metrics |
| Scenario I/O and generation | `scenario_io.py`, `generate.py` | City and scenario data classes, JSON files, `build_simulation`, seeded city and scenario generators |
| CLI | `cli.py`, `__main__.py`, `demo.py` | `python -m drcs demo / generate-city / generate-scenario / simulate / compare / bench`, and the hand-built demo city |
| Benchmarks | `bench/run.py` (outside `src/`) | Timing and strategy experiments that write `docs/results/*.csv` and `*.png`. The only place `matplotlib` is imported |

## Module dependencies

An arrow `A --> B` means module A imports module B. The graph was produced by listing every `drcs` and `bench` import in the source, not typed by hand. Dotted arrows are imports made inside a function body at run time (the CLI loads `bench` only when the `bench` command runs). Two facts worth noticing: `simulation` imports neither `strategies` nor `astar`, because the strategy and the router are passed in as arguments; and `scenario_io` imports `simulation` (to build one), not the other way round.

```mermaid
flowchart TD
    subgraph STRUCT["structures"]
        S_graph["graph (RoadGraph)"]
        S_heap["heap (IndexedMinHeap)"]
        S_bheap["binary_heap (BinaryHeap)"]
        S_hash["hash_map (HashMap)"]
        S_ring["ring_queue (RingQueue)"]
        S_uf["union_find (UnionFind)"]
    end
    subgraph ALGO["algorithms"]
        A_dij["dijkstra"]
        A_astar["astar"]
        A_conn["connectivity"]
    end
    D_dom["domain"]
    ST_strat["strategies"]
    SIM["simulation"]
    IO["scenario_io"]
    GEN["generate"]
    DEMO["demo"]
    CLI["cli (and __main__)"]
    BENCH["bench.run"]

    A_dij --> S_bheap
    A_dij --> S_graph
    A_dij --> S_heap
    A_astar --> A_dij
    A_astar --> S_graph
    A_astar --> S_heap
    A_conn --> S_graph
    A_conn --> S_ring
    A_conn --> S_uf

    D_dom --> S_graph
    ST_strat --> A_dij
    ST_strat --> D_dom
    ST_strat --> S_graph

    SIM --> A_conn
    SIM --> A_dij
    SIM --> D_dom
    SIM --> S_graph
    SIM --> S_hash
    SIM --> S_heap

    IO --> D_dom
    IO --> SIM
    IO --> S_graph
    GEN --> D_dom
    GEN --> IO
    GEN --> S_graph
    DEMO --> D_dom
    DEMO --> S_graph

    CLI --> A_astar
    CLI --> A_dij
    CLI --> DEMO
    CLI --> GEN
    CLI --> IO
    CLI --> SIM
    CLI --> ST_strat
    CLI -.-> BENCH

    BENCH --> A_astar
    BENCH --> A_dij
    BENCH --> GEN
    BENCH --> IO
    BENCH --> SIM
    BENCH --> ST_strat
    BENCH --> S_graph
```

## Data flow of one simulation run

This is `python -m drcs simulate --city city.json --scenario scenario.json --strategy priority-greedy`. The `demo` command does the same with the built-in city from `demo.py`, and `compare` repeats it once per strategy.

1. **Load.** `load_city` reads the JSON and builds a `RoadGraph`, the depot list and the `Unit` list. `load_scenario` builds the `Incident` list, the road events and the incident events (escalate, cancel).
2. **Wire up.** `build_simulation` creates a `Simulation` with the graph, the units, the chosen strategy object, the chosen router (`dijkstra` or `astar`) and the deployment policy (`stay` or `return`). Units are stored in a `HashMap` keyed by id.
3. **Schedule.** Every incident (`report`), road event (`block_road`, `clear_road`, `reweight_road`) and incident event (`escalate`, `cancel`) becomes an entry in the event heap, keyed by `(time, sequence number)`. The sequence number makes events at the same time run in the order they were scheduled.
4. **Run.** `run()` repeats: take every event that has the earliest time and apply it; if a road changed, relabel the zones; then run one dispatch round. The loop is drawn in [FLOWCHART.md](FLOWCHART.md).
5. **Events feed back into the heap.** Dispatching schedules `arrived` events. Arriving schedules `resolved`. Resolving with the `return` policy schedules `returned`. A road change can cancel and reschedule these events, which is why the event heap supports `remove`.
6. **Result.** `run()` returns a `SimResult`: the incident and unit registries, the timeline (`LogEntry` list), the `Metrics` (served, unserved, cut off, cancelled, mean and worst response, mean response per severity) and the isolated zones left at the end.
7. **Print.** `format_result` writes the timeline and the summary to the terminal.

## Which structure does which job

| Job in the system | Structure | Where | Why this one |
|---|---|---|---|
| Event queue: pending events in time order | `IndexedMinHeap` keyed `(time, seq)` | `Simulation._events` | Needs `remove` to cancel `arrived` and `returned` events when a trip is rerouted, stopped or redirected, and the `resolved` event when an incident is cancelled on scene |
| Incident queue: waiting incidents by urgency | `IndexedMinHeap` keyed by `urgency_key` | `Simulation._waiting` | Needs `update` for escalation and `remove` for cancellation and dispatch |
| Reading the urgency order without disturbing the queue | A temporary `IndexedMinHeap` copy | `Simulation._waiting_in_order` | Strategies need the whole order, not only the top. The copy is popped empty in O(k log k) |
| Search frontier of Dijkstra and A* | `IndexedMinHeap` | `dijkstra`, `astar` | `push_or_update` gives decrease-key, so each node is in the frontier at most once |
| Frontier of the lazy baseline | `BinaryHeap` | `dijkstra_lazy` (benchmarks and tests only) | Baseline that shows what the position map buys |
| Registries: units, incidents, event payloads, trips, pending service events, node-to-zone map | `HashMap` | `Simulation.units`, `incidents`, `_payloads`, `_trips`, `_service`, `_zone_of` | Constant-time lookup by id, deterministic iteration order |
| City map | `RoadGraph` | everywhere | Sparse adjacency lists, reversible blocking |
| Zone labelling after road changes | `UnionFind` through `components` | `Simulation._relabel_zones` | One pass over the open roads. A component with no depot is an isolated zone |
| BFS queue | `RingQueue` | `bfs_reachable` | O(1) dequeue, no shifting. **Not on the simulation path**: the simulator labels zones with `components`, and `bfs_reachable` is used by tests only |
| Linear scan baseline | plain lists | `dijkstra_array` (benchmarks and tests only) | The O(V^2) comparison |

What is not hand-written. Plain Python `dict` and `set` are used as bookkeeping inside several structures and algorithms: the heap's position map, `UnionFind`'s parent and rank maps, `RoadGraph`'s adjacency and blocked set, and the distance and parent tables of the shortest-path code. `CLAUDE.md` allows this where the `dict` is not the structure being demonstrated. The hand-written `HashMap` is used for the simulation registries listed above.

## Where to read next

- Operation costs: [COMPLEXITY.md](COMPLEXITY.md)
- The dispatch loop and the reroute decision: [FLOWCHART.md](FLOWCHART.md)
- Why each structure was chosen: [adr/](adr/)
- Measured numbers: [results/README.md](results/README.md)
