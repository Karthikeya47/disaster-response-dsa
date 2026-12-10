# 0005: Aging as a static heap key

## Status

Accepted.

## Context

Incidents are served by urgency: higher severity first. A strict severity order can starve a minor incident forever if worse ones keep arriving. The glossary defines **effective severity** as severity plus an aging bonus that grows with waiting time. A naive implementation would change every waiting incident's priority as the clock moves and so re-key the whole queue.

## Decision

Define the effective severity as `severity + waited / aging_minutes` (default 20 minutes: every 20 minutes of waiting counts as one more severity level). Compare two incidents at the same moment `now`. Then `waited = now - reported_at`, and the `now` term is the same on both sides, so the order is fixed by `reported_at - severity * aging_minutes` (smaller is more urgent). `urgency_key` in `src/drcs/domain.py` returns exactly that, followed by `reported_at` and the id as tie-breakers:

```
(reported_at - severity * aging_minutes, reported_at, id)
```

The key is computed once when the incident joins the queue and never refreshed while it waits. Passing `aging_minutes=None` switches aging off and gives `(-severity, reported_at, id)`.

## Alternatives considered

- **Recompute every key at every dispatch.** O(k log k) or an O(k) rebuild of the heap each round, and the code must know the current time when building keys.
- **Scan for the largest effective severity when dispatching.** O(k) per pick, with no ordered structure.
- **No aging.** Simple, but a severity-1 incident waits for the whole stream of worse ones.

## Consequences

- No periodic re-keying is needed for aging. A waiting incident's key changes only when its severity changes (escalation), which uses `IndexedMinHeap.update` (ADR 0001).
- With the default 20 minutes, a severity-1 incident that has waited 80 minutes ties with a newly reported severity-5 one on the first key component (`(5 - 1) * 20 = 80`) and wins on the earlier report time. After more than 80 minutes it wins outright.
- The dispatcher does not pop the live queue to learn the order. It copies the heap and pops the copy (`_waiting_in_order`, O(k log k)), because a strategy needs every waiting incident in order, not only the first.
- The trick is exact only for a linear aging bonus. A non-linear one (for example a bonus that doubles) could change the relative order of two incidents over time, and would need re-keying.

## Evidence

No benchmark: the benchmarks use the default aging. Tests in `tests/test_incident_lifecycle.py`: `test_aging_key_lets_a_long_wait_outrank_higher_severity` (an old severity-1 incident beats a new severity-3 one with aging, and loses without it), `test_with_aging_a_minor_incident_is_not_starved`, `test_without_aging_the_minor_incident_waits_for_the_whole_stream`, `test_escalation_moves_an_incident_ahead_in_the_queue`. `tests/test_simulation.py` checks that ties break by report time and then id.
