# PRD: Dynamic Disaster Response and Intelligent Emergency Coordination System

Course: Data Structures (CS233AI), Experiential Learning (Lab), RV College of Engineering, 2026-27.
Written with the `to-spec` template (mattpocock/skills).

## Problem Statement

When a disaster hits a city (flood, earthquake, fire), emergency incidents arrive continuously and unpredictably, roads get blocked or reopened while rescue is under way, and a small fleet of ambulances, fire engines and rescue teams has to be sent to the right place by the fastest still-open route. Human coordinators working from radios and paper maps cannot re-plan fast enough: they send the nearest unit instead of the most useful one, they route units into roads that just collapsed, and they lose track of which neighbourhoods have been cut off entirely.

From the student team's perspective, the problem is also academic: the project must show, with code and measured numbers, why each data structure was chosen, how it behaves on edge cases, and how it compares against simpler alternatives, because that is what the report rubric (Chapters 2 to 4) grades.

## Solution

A Python library plus command-line simulator that models the city as a weighted road graph and runs a deterministic, seeded, event-driven simulation of a disaster:

- Incidents arrive over time with a type, a severity and a location. They wait in a priority queue ordered by urgency (severity, then waiting time).
- Roads are blocked and unblocked by events during the run. Routing always uses the current road state.
- A dispatcher assigns free units to waiting incidents using shortest paths (Dijkstra or A*) over the live graph, with pluggable strategies so they can be compared.
- After every road change the system recomputes which parts of the city are still connected to a depot (union-find and BFS) and flags isolated zones.
- A benchmark harness measures the algorithms and strategies and writes CSV files and plots that drop straight into the report.

Every core data structure is written from scratch using only the Python standard library, because demonstrating them is the point of the course.

## User Stories

1. As an emergency coordinator, I want incoming incidents ordered by urgency, so that the most critical victims are served first.
2. As an emergency coordinator, I want an incident's priority to rise the longer it waits, so that low-severity incidents are not starved forever.
3. As an emergency coordinator, I want to escalate an incident's severity after it was reported, so that new information changes its place in the queue immediately.
4. As an emergency coordinator, I want to cancel an incident that turned out to be a false alarm, so that no unit is wasted on it.
5. As an emergency coordinator, I want each incident matched to a unit of the right type (medical, fire, rescue), so that the unit can actually help.
6. As an emergency coordinator, I want units dispatched along the fastest currently open route, so that response time is minimised.
7. As an emergency coordinator, I want routes recomputed when a road on a unit's path is blocked, so that units are not sent into collapsed roads.
8. As an emergency coordinator, I want to block a road and see the effect at once, so that I can model new damage reports.
9. As an emergency coordinator, I want to reopen a road after it is cleared, so that routing can use it again.
10. As an emergency coordinator, I want to change a road's travel time (congestion, debris), so that routing reflects real conditions.
11. As an emergency coordinator, I want to know which neighbourhoods are cut off from every depot, so that I can request air support for them.
12. As an emergency coordinator, I want incidents in unreachable zones reported separately instead of silently waiting, so that nothing is forgotten.
13. As an emergency coordinator, I want units to become available again after they finish an incident, so that the fleet is reused.
14. As an emergency coordinator, I want units to return to a depot or stay on scene according to policy, so that I can compare deployment styles.
15. As an emergency coordinator, I want to look up any unit, incident or location by its id in constant time, so that the console stays responsive under load.
16. As an emergency coordinator, I want a timeline of what happened in the simulation, so that I can review decisions afterwards.
17. As an emergency coordinator, I want summary metrics (mean and worst response time, incidents served, incidents unserved, per-severity breakdown), so that I can judge how well the response went.
18. As a planner, I want to load a city map from a file, so that I can simulate a real area.
19. As a planner, I want to generate a synthetic city of a given size from a seed, so that experiments are repeatable.
20. As a planner, I want to load a disaster scenario (incidents and road events over time) from a file, so that I can replay the same disaster with different strategies.
21. As a planner, I want to generate a random scenario from a seed, so that I can stress-test the system.
22. As a planner, I want to compare dispatch strategies on the same scenario, so that I can choose the best policy.
23. As a planner, I want to choose the number and placement of depots and units, so that I can evaluate fleet size decisions.
24. As a student, I want each data structure implemented from scratch with a clear interface, so that I can explain it in the viva.
25. As a student, I want a complexity table for every operation, so that Chapter 2 can justify each choice.
26. As a student, I want Dijkstra with a binary heap compared against the O(V^2) array version, so that Chapter 4 has a real comparative assessment.
27. As a student, I want A* compared against Dijkstra on nodes expanded and runtime, so that I can show the effect of a heuristic.
28. As a student, I want the indexed heap with decrease-key compared against a lazy-deletion heap, so that I can justify the indexed version.
29. As a student, I want dispatch strategies compared on response-time metrics, so that the "intelligent" part of the title is backed by numbers.
30. As a student, I want benchmark results written as CSV and PNG plots, so that I can paste them into the report.
31. As a student, I want every edge case (empty queue, no free unit, unreachable incident, disconnected graph, zero-weight road, duplicate ids, blocking a missing road) handled with a defined result, so that Chapter 4 can list them.
32. As a student, I want the same seed to always give the same output, so that the numbers in the report can be reproduced by the examiner.
33. As a student, I want a flowchart of the dispatch loop, so that Chapter 2 has its required diagram.
34. As a student, I want a single CLI command that runs a full demo, so that the viva demo is reliable.
35. As a student, I want the core verified against trusted libraries (heapq, networkx) in tests, so that I can claim correctness with evidence.
36. As an examiner, I want to run the tests with one command, so that I can confirm the code works.
37. As an examiner, I want the README to explain the architecture in one page, so that I can follow the design quickly.

## Implementation Decisions

Language and dependencies:

- Python 3.11+. The core package uses the standard library only. `pytest` for tests; `heapq` and `networkx` are allowed only inside tests as oracles; `matplotlib` only inside the benchmark harness.

Modules (deep modules with small interfaces):

- **Structures**
  - `IndexedMinHeap`: binary heap keyed by item id with `push`, `pop`, `peek`, `decrease_key` / `update`, `remove`, `__contains__`, `__len__`. A position map gives O(log n) update and removal. Used for the incident queue, Dijkstra/A* frontiers and the simulation event queue.
  - `HashMap`: separate-chaining hash table with resize at load factor 0.75. Backs the registries of units, incidents and locations.
  - `RingQueue`: circular-buffer FIFO, used by BFS.
  - `UnionFind`: disjoint sets with path compression and union by rank, used to label connected components of the open road network.
  - `RoadGraph`: adjacency-list weighted undirected graph with node coordinates, `block(u, v)`, `unblock(u, v)`, `set_weight(u, v, w)`, `neighbors(u)` that skips blocked edges.
- **Algorithms**
  - `dijkstra(graph, source, target=None)` with the indexed heap; `dijkstra_array` O(V^2) baseline; `astar(graph, source, target)` with a Euclidean heuristic scaled by the fastest speed so it stays admissible; `bfs_reachable(graph, sources)`; `components(graph)` via union-find. All return a common `PathResult` (distance, path, nodes_expanded).
- **Domain**
  - `Incident` (id, kind, severity 1-5, location, reported_at, status), `Unit` (id, kind, depot, location, status), `Depot`.
  - Urgency key: `(-effective_severity, reported_at, id)`, where effective severity grows with waiting time (aging) so nothing starves. Ties break deterministically by id.
- **Dispatch strategies** (pluggable, same interface `choose(waiting, free_units, router) -> list[Assignment]`):
  - `NearestUnit`: serve the most urgent incident with the closest compatible free unit.
  - `PriorityGreedy`: walk the incident queue in urgency order, give each the closest compatible unit.
  - `BatchedOptimal`: for small batches, pick the assignment minimising severity-weighted total travel time (exhaustive / branch-and-bound for small k), to show the cost of optimality.
- **Simulation**
  - Discrete-event loop: an event heap of `IncidentReported`, `RoadBlocked`, `RoadCleared`, `UnitArrived`, `IncidentResolved`, ordered by `(time, sequence)`.
  - After road events: recompute components and reachability, reroute in-flight units whose path uses a blocked edge.
  - Output: event log and a metrics summary.
- **I/O**
  - City and scenario files are JSON. Seeded generators build grid-like cities with random edge removals and travel times.
- **CLI**
  - `python -m drcs demo`, `python -m drcs simulate --city ... --scenario ... --strategy ...`, `python -m drcs compare`, `python -m drcs bench`.
- **Benchmarks**
  - Deterministic harness writing `docs/results/*.csv` and `docs/results/*.png`.

## Testing Decisions

- Test external behaviour through public interfaces only. Each structure is tested through its interface; algorithms are tested on hand-built graphs with known answers and on random graphs against `networkx` as an oracle; the heap is tested against `heapq` with random operation sequences.
- The highest seam is the simulator: scenario in, event log and metrics out. Integration tests run small seeded scenarios and assert on metrics and on invariants (every resolved incident was reached by a compatible unit, no unit is in two places, no route uses a blocked edge).
- Edge cases each get a named test: empty structures, unreachable targets, disconnected graphs, zero-weight edges, duplicate ids, operations on missing items.
- Determinism test: same seed twice gives byte-identical output.
- Work follows red-green-refactor (mattpocock `tdd` skill).

## Out of Scope

- Real GPS feeds, live traffic APIs and real-world map imports (OpenStreetMap) in the first version.
- Machine-learned demand prediction (may come in Future Scope).
- Multi-user networking, authentication and persistence beyond JSON files.
- A web front end until the core, the edge cases and the benchmarks are complete.

## Further Notes

- The report chapters map onto this PRD: Chapter 2 uses the module list, complexity table and flowchart; Chapter 3 the module layout; Chapter 4 the edge-case tests and benchmark plots; Chapter 5 the future scope.
- Decisions made without the team's input are recorded in `docs/DECISIONS.md` for review.
