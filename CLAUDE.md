# CLAUDE.md

Dynamic Disaster Response and Intelligent Emergency Coordination System: a 2nd-year Data Structures course project (CS233AI, RVCE). The product spec is `PRD.md`; domain terms are in `GLOSSARY.md`.

## Ground rules

- The core package `src/drcs/` uses the Python standard library only, and every data structure is hand-written. The course grades the structures themselves, so `heapq`, `networkx`, `collections.deque` and `dict`-as-a-hash-table stand in only as test oracles or as plain bookkeeping that is not the structure being demonstrated.
- `matplotlib` lives only in `bench/`.
- Simulations are seeded and deterministic: same seed, same output, byte for byte. Break ties by id, never by object identity or set order.
- Every public operation has its time complexity in its docstring; `docs/COMPLEXITY.md` is the single table the report copies from.
- Write plain dashes, never the em dash.
- Commit messages carry no co-author trailer.

## Workflow

- Build test-first with the `tdd` skill: one failing test, the code that turns it green, then refactor.
- Test through public interfaces. Algorithms are checked against `networkx`, the heap against `heapq`.
- `python -m pytest` must be green before every commit. `ruff check .` and `ruff format --check .` must be clean. CI runs all three on push.
- Work comes from GitHub issues labelled `ready-for-agent`, lowest issue number first. Close the issue in the commit that finishes it (`Closes #N`).
- Record any judgement call made without the team in `docs/DECISIONS.md`.

## Commands

- Tests: `python -m pytest`
- Lint: `ruff check . && ruff format --check .`
- Demo: `python -m drcs demo`
- Benchmarks (writes `docs/results/`): `python -m drcs bench`

## Agent skills

### Issue tracker

GitHub Issues on this repo, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Defaults: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
