# Dynamic Disaster Response and Intelligent Emergency Coordination System

Live replays: [demo city](https://karthikeya47.github.io/disaster-response-dsa/) and [10x10 flood scenario](https://karthikeya47.github.io/disaster-response-dsa/flood.html), rebuilt from `main` on every push.

Data Structures (CS233AI) Experiential Learning project, RV College of Engineering, 2026-27.

A seeded, event-driven simulator that models a city as a weighted road graph, queues emergency incidents by urgency, routes response units over roads that get blocked and reopened during the disaster, and detects neighbourhoods that have been cut off. Every core data structure is written from scratch in Python.

- Spec: [PRD.md](PRD.md)
- Terms: [GLOSSARY.md](GLOSSARY.md)

## Run

```
pip install -e .[dev]
python -m pytest
```

## Docs

- [PRD.md](PRD.md): the product spec
- [GLOSSARY.md](GLOSSARY.md): domain terms
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): layers, module dependency diagram, data flow of one run, and which structure does which job
- [docs/COMPLEXITY.md](docs/COMPLEXITY.md): time and space of every operation, with the reason for each structure
- [docs/FLOWCHART.md](docs/FLOWCHART.md): flow chart and description of the dispatch loop and the reroute decision
- Design decisions ([docs/adr/](docs/adr/)):
  - [0001 Indexed heap for the queues](docs/adr/0001-indexed-heap-for-queues.md)
  - [0002 Adjacency-list graph with reversible blocking](docs/adr/0002-adjacency-list-graph-with-reversible-blocking.md)
  - [0003 Union-find for isolated zones](docs/adr/0003-union-find-for-isolated-zones.md)
  - [0004 Hand-written hash map for the registries](docs/adr/0004-hand-written-hash-map-registries.md)
  - [0005 Aging as a static heap key](docs/adr/0005-aging-as-a-static-heap-key.md)
  - [0006 Event-driven simulation](docs/adr/0006-event-driven-simulation.md)
- [docs/results/README.md](docs/results/README.md): benchmark results and how to regenerate them
- [docs/FILE_FORMATS.md](docs/FILE_FORMATS.md): city and scenario JSON files
- [docs/EDGE_CASES.md](docs/EDGE_CASES.md): edge cases and their defined results
