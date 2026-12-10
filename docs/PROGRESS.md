# Progress log

One line per loop iteration: date, issue, outcome, test count.

- 2026-12-11 #2 tracer bullet: demo dispatches units on a hand-built city. Done, 59 tests.
- 2026-12-11 #3 dynamic roads with rerouting. Done, 70 tests.
- 2026-12-11 #8 A* router (Sonnet subagent, reviewed) plus CLI router flag. Done, 101 tests.
- 2026-12-11 #7 seeded generators, JSON city/scenario files, generate and simulate commands. Done, 111 tests.
- 2026-12-11 #4 isolated zones via union-find, cut-off incidents skipped by dispatcher; structures (HashMap, RingQueue, UnionFind, BFS) by Sonnet subagent, reviewed. Done, 215 tests.
- 2026-12-11 #6 aging (no starvation), escalation via heap update, cancellation via heap remove; fixed crash when a unit is already at the incident node. Done, 226 tests.
- 2026-12-11 #5 simulator registries (units, incidents, trips, events, zones) moved onto the hand-written HashMap; HashMap.pop added. Done, 229 tests.
- 2026-12-11 #10 nearest-unit and batched-optimal strategies plus compare command (Sonnet subagent, reviewed). batched-optimal 10.0 min mean vs priority-greedy 10.4 on 5 seeds. Done, 247 tests.
- 2026-12-11 #11 deployment policy: stay on scene or return to nearest depot, redirectable mid-return; --policy on demo, simulate, compare. Done, 254 tests.
- 2026-12-11 #9 benchmark harness (bench/, drcs bench): sparse/dense Dijkstra variants, A* vs Dijkstra, strategies x policies; CSV+PNG in docs/results. Fixed served/unserved double counting of incidents cancelled on scene. Done, 284 tests.
- 2026-12-11 demo now shows reroute, isolated zone, cut-off, reconnection, escalation and a false alarm; CLI summary prints cancelled count.
- 2026-12-11 #12 hardening (Sonnet subagent, reviewed): 84 edge-case tests, invariants over 25 seeded runs, determinism under two hash seeds; fixed cancel-before-report, stale waypoint on redirect, severity type check, CLI file errors. Done.
- 2026-12-11: #15 HTML replay visualizer (trace recording, --html on demo/simulate, self-contained replay page checked on desktop and mobile). 392 tests green.
- 2026-12-11: #13 design docs (COMPLEXITY, ARCHITECTURE, FLOWCHART, ADRs 0001-0006, Sonnet subagent, reviewed). Fixed docstring bounds it flagged, bench now excludes on-scene cancellations from response averages, results README rewritten from a fresh run. 392 tests green.
- 2026-12-11: improvement - benchmark CSVs written with LF so reruns are byte-identical on Windows. 392 tests green.
- 2026-12-11: improvement - A* reports heap_pushes and max_frontier like dijkstra; docs timings refreshed to the latest bench run. 393 tests green.
- 2026-12-11: improvement - return policy now also sends home units freed by cancellation or a stop; strategies benchmark rerun (return column moved by under 0.1 min). 396 tests green.
- 2026-12-11: improvement - simulator caches the A* speed bound per road state instead of rescanning every query. 398 tests green.
