# Decisions made without the team

Judgement calls taken while nobody was available to ask. Review and overrule any of them.

- 2026-12-11: Python 3.11+ chosen as the language (AIML branch, fastest to demo). Core is stdlib-only; structures are hand-written.
- 2026-12-11: Package name `drcs` (Disaster Response Coordination System).
- 2026-12-11: GitHub repo created **private**. Make it public yourself if you want to share it.
- 2026-12-11: Issue tracker is GitHub Issues; single-context domain docs (`GLOSSARY.md`, `docs/adr/`).
- 2026-12-11: Report templates from the department moved to `docs/report-template/`.
- 2026-12-11: CLI and plots first; a web front end only after core, edge cases and benchmarks are done.
- 2026-12-11: A cancelled incident is counted only as cancelled, even if a unit had already reached it, so served + unserved + cancelled always equals the number of incidents. An incident cancelled before its report time is never queued. Severity must be an integer 1-5 (strings, floats and bools are rejected with ValueError).
- 2026-12-11: Under the `return` policy every unit that becomes free away from a depot heads back, not only after resolving: also after an on-scene cancellation and after a stop (taken off a cancelled or unreachable incident). A unit that cannot reach any depot waits where it is.
- 2026-12-11: A returning unit is offered to the dispatcher from the next node it will reach, and strategies rank it by route time from that node, ignoring the remaining minutes to get there (at most one road). Fixing it would mean strategies route per unit instead of per node; judged not worth the interface change. The trip itself is timed correctly: `_start_trip` starts the new legs at the waypoint arrival time.
