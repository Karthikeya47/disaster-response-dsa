# 0006: Event-driven simulation

## Status

Accepted.

## Context

The disaster unfolds over time: incidents are reported, roads close and open, units arrive, finish and return. Times are real numbers (a road takes 1.4 minutes). A run must be deterministic, and a reroute must be able to undo something already planned, such as an arrival time that is no longer true.

## Decision

`Simulation` (`src/drcs/simulation.py`) is a discrete-event simulation. Every future happening is an event in an `IndexedMinHeap` keyed `(time, sequence number)`. The kinds are `reported`, `road` (blocked, cleared or reweighted), `arrived`, `resolved`, `returned`, `stopped`, `escalated` and `cancelled`. The loop jumps to the earliest time, applies every event with that time, relabels the zones if a road changed, then runs one dispatch round. The sequence number is the order of scheduling, so simultaneous events always run in the same order. A moving unit is a trip with the nodes reached and the planned nodes with arrival times, so a road change can replan it and cancel its old arrival event with the heap's `remove`.

## Alternatives considered

- **Fixed time steps** (advance one minute and check everything). Cost grows with the length of simulated time, not with the number of events, and fractional travel times must be rounded to the tick, which changes the results.
- **Threads or real-time clocks.** Not repeatable. The same seed would not give the same output.
- **Recompute all routes from scratch on every change.** Does not need trips, but re-routes units that are not affected and gives no per-unit history (`trail`) for the log.

## Consequences

- Cost depends on the number of events. Dispatch decisions are only taken at event times, which is enough because the dispatcher's inputs (waiting incidents, idle units, the road graph) change only when an event is handled.
- Determinism comes from `(time, sequence)` keys, tuple keys everywhere, and tie-breaks by id.
- Every road event replans every moving unit once (a router call each), including return trips. This is simple and always correct, but the cost grows with the number of units in flight times the number of road events.
- Stale events must be cancelled when a plan changes. This is a main reason the event queue needs `remove` (ADR 0001).
- Known gap: cancelling an incident before its report time does not cancel the scheduled `reported` event, so the incident is still reported and served later. Generated scenarios cancel 2 to 20 minutes after the report, so they never hit this.

## Evidence

Tests: `tests/test_simulation.py` (log ordered by time, ties by report time then id, a unit reused after resolving), `tests/test_dynamic_roads.py` (road ahead blocked, road under the unit blocked so it turns back, no route left so the unit stops and the incident waits, a cleared road gives a shortcut), `tests/test_deployment_policy.py` (return trips and redirection), `tests/test_cli.py` and `tests/test_generate_and_io.py` (same seed, same bytes). A full benchmark run (about 10 seconds, `python -m drcs bench`) covers 10 seeds x 3 strategies x 2 policies of 60 incidents each in `docs/results/strategies.csv`.
