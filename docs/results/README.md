# Benchmark results

Regenerate with `python -m drcs bench` (about 10 seconds). Count columns are reproducible; millisecond columns depend on the machine. Numbers below are from one run on the development laptop (Python 3.13, Windows 11).

## Dijkstra variants

| Graph | V | E | indexed heap | lazy heap | array O(V^2) |
|---|---|---|---|---|---|
| grid city 50x50 | 2500 | 4177 | 7.6 ms | 5.9 ms | 164 ms |
| dense random | 400 | 39818 | 14.6 ms | 15.5 ms | 16.9 ms |

- Grid cities are sparse: E is about 1.7V (average degree about 3.3).
- On sparse road maps the array version is about 20x slower at V = 2500 and the gap grows as V^2 / (E log V). Heaps are the right choice for city maps.
- On dense graphs (E close to V^2/4) the three are within about 16%: the O(V^2) scan stops being a handicap, as theory predicts.
- In CPython the lazy-deletion heap beats the indexed heap on sparse graphs because maintaining the position map costs more than the few duplicate entries (about 13% extra pushes). On dense graphs lazy deletion pushes 3.3x more entries and its frontier grows 3x larger, and the indexed heap wins. The indexed heap is kept because the simulator also needs `update` (escalation) and `remove` (cancellation, stale arrival events), which a plain heap cannot do.

## A* versus Dijkstra

A* with the straight-line heuristic settles about half as many nodes per point-to-point query (568 vs 1144 on a 50x50 grid) and runs about 1.8x faster.

## Dispatch strategies

Mean over 10 seeds (12x12 city, 60 incidents, 15 road events), in minutes. Incidents cancelled after a unit arrived are left out, matching `Metrics.served`. Under `return`, a unit freed by a cancellation also heads back to a depot.

| strategy | weighted, stay | weighted, return | plain mean, stay | plain mean, return |
|---|---|---|---|---|
| priority-greedy | 10.52 | 12.00 | 11.41 | 12.84 |
| nearest-unit | 10.60 | 11.83 | 10.81 | 12.14 |
| batched-optimal | 11.52 | 13.12 | 10.97 | 12.21 |

- Under the stay policy priority-greedy gives the best severity-weighted response, which is what it optimises for. Under the return policy nearest-unit edges it out, because units restart from depots and distance dominates. Nearest-unit has the best plain mean in both.
- Batched-optimal is optimal within each dispatch round, but it is myopic: sending every unit to the current batch leaves none for severe incidents that arrive a minute later. Locally optimal is not globally optimal. That is a real result to discuss in Chapter 4, not a bug.
- Returning to the depot costs about 1.4 minutes of weighted response on average in this setting, because incidents are spread across the city and a unit that stays on scene is often closer to the next one.
