# Dynamic Disaster Response and Intelligent Emergency Coordination System

Data Structures (CS233AI) Experiential Learning project, RV College of Engineering, 2026-27.

A seeded, event-driven simulator that models a city as a weighted road graph, queues emergency incidents by urgency, routes response units over roads that get blocked and reopened during the disaster, and detects neighbourhoods that have been cut off. Every core data structure is written from scratch in Python.

- Spec: [PRD.md](PRD.md)
- Terms: [GLOSSARY.md](GLOSSARY.md)

## Run

```
pip install -e .[dev]
python -m pytest
```
