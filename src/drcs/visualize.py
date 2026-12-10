"""Self-contained HTML replay of a simulation run.

``render_html`` returns one HTML file with the run embedded as JSON and a
small script that replays it: units moving along their keyframes, incidents
coloured by severity, blocked and slowed roads, isolated zones, a queue and
a unit roster, and an event tape to scrub through time. It needs no server
and no network (web fonts are optional and fall back to system fonts).
"""

from __future__ import annotations

import json
from pathlib import Path

from drcs.scenario_io import City
from drcs.simulation import SimResult


def replay_payload(city: City, result: SimResult, title: str = "Disaster replay") -> dict:
    """Everything the page needs, as plain JSON-ready data. O(V + E + events)."""
    g = city.graph
    incidents = [
        {
            "id": i.id,
            "kind": i.kind,
            "severity": i.severity,
            "location": i.location,
            "reported_at": i.reported_at,
            "dispatched_at": i.dispatched_at,
            "arrived_at": i.arrived_at,
            "resolved_at": i.resolved_at,
            "cancelled_at": i.cancelled_at,
            "unit_id": i.unit_id,
            "status": i.status,
            "route": list(i.route),
        }
        for i in result.incidents.values()
    ]
    times = [e.time for e in result.log] + [0.0]
    for frames in result.trace.keyframes.values():
        times.append(frames[-1][0])
    m = result.metrics
    return {
        "title": title,
        "nodes": [{"id": n, "x": g.coords(n)[0], "y": g.coords(n)[1]} for n in g.nodes()],
        "roads": [{"a": a, "b": b} for a, b, _ in g.roads()],
        "depots": list(city.depots),
        "units": [{"id": u.id, "kind": u.kind, "home": u.home} for u in result.units.values()],
        "keyframes": {uid: [list(f) for f in fr] for uid, fr in result.trace.keyframes.items()},
        "incidents": incidents,
        "road_changes": [list(c) for c in result.trace.road_changes],
        "zone_changes": [[t, zones] for t, zones in result.trace.zone_changes],
        "log": [{"time": e.time, "kind": e.kind, "message": e.message} for e in result.log],
        "end": max(times),
        "metrics": {
            "served": m.served,
            "unserved": m.unserved,
            "cancelled": m.cancelled,
            "mean_response": m.mean_response,
            "max_response": m.max_response,
        },
    }


def render_html(city: City, result: SimResult, title: str = "Disaster replay") -> str:
    data = json.dumps(replay_payload(city, result, title), separators=(",", ":"))
    # "<" inside a JSON string is legal as < and can never close the script tag
    data = data.replace("<", "\\u003c")
    safe_title = title.replace("&", "&amp;").replace("<", "&lt;")
    return _TEMPLATE.replace("__TITLE__", safe_title).replace("__DATA__", data)


def write_html(city: City, result: SimResult, path: str | Path, title: str) -> None:
    Path(path).write_text(render_html(city, result, title), encoding="utf-8", newline="\n")


_TEMPLATE = (Path(__file__).with_name("replay.html")).read_text(encoding="utf-8")
