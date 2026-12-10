import json

import pytest

from drcs.algorithms.dijkstra import dijkstra
from drcs.cli import main
from drcs.generate import generate_city, generate_scenario
from drcs.scenario_io import load_city, load_scenario, save_city, save_scenario


def test_generated_city_has_grid_nodes_depots_and_units():
    city = generate_city(size=6, seed=1)
    assert len(city.graph) == 36
    assert city.depots
    assert {u.kind for u in city.units} == {"medical", "fire", "rescue"}
    for unit in city.units:
        assert unit.location in city.depots


def test_generated_city_is_connected():
    city = generate_city(size=12, seed=3, removal=0.5)
    first = city.graph.nodes()[0]
    assert len(dijkstra(city.graph, first).distances) == len(city.graph)


def test_same_seed_same_city_different_seed_different_city():
    a = generate_city(size=8, seed=5)
    b = generate_city(size=8, seed=5)
    c = generate_city(size=8, seed=6)
    assert list(a.graph.roads()) == list(b.graph.roads())
    assert list(a.graph.roads()) != list(c.graph.roads())


def test_travel_time_is_never_faster_than_the_speed_limit():
    city = generate_city(size=8, seed=2)
    for u, v, minutes in city.graph.roads():
        (x1, y1), (x2, y2) = city.graph.coords(u), city.graph.coords(v)
        length = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5
        assert minutes >= length  # at most 1 km per minute (60 km/h)


def test_generated_scenario_is_time_ordered_and_valid():
    city = generate_city(size=8, seed=1)
    scen = generate_scenario(city, seed=1, incidents=30, road_events=10, duration=120)
    assert len(scen.incidents) == 30
    times = [i.reported_at for i in scen.incidents]
    assert times == sorted(times)
    assert all(0 <= t <= 120 for t in times)
    assert len({i.id for i in scen.incidents}) == 30
    for event in scen.road_events:
        assert city.graph.has_road(event.a, event.b)
        assert event.action in {"blocked", "cleared", "reweighted"}


def test_city_round_trips_through_json(tmp_path):
    city = generate_city(size=5, seed=9)
    path = tmp_path / "city.json"
    save_city(city, path)
    again = load_city(path)
    assert list(again.graph.roads()) == list(city.graph.roads())
    assert again.depots == city.depots
    assert [(u.id, u.kind, u.location) for u in again.units] == [
        (u.id, u.kind, u.location) for u in city.units
    ]


def test_scenario_round_trips_through_json(tmp_path):
    city = generate_city(size=5, seed=9)
    scen = generate_scenario(city, seed=4, incidents=10, road_events=4)
    path = tmp_path / "scen.json"
    save_scenario(scen, path)
    again = load_scenario(path)
    assert again == scen


def test_saved_files_are_byte_identical_for_the_same_seed(tmp_path):
    for name in ("a", "b"):
        city = generate_city(size=6, seed=11)
        save_city(city, tmp_path / f"{name}.json")
        save_scenario(generate_scenario(city, seed=11), tmp_path / f"{name}-s.json")
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()
    assert (tmp_path / "a-s.json").read_bytes() == (tmp_path / "b-s.json").read_bytes()


def test_loading_a_city_with_a_road_to_an_unknown_node_fails(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "nodes": [{"id": "A", "x": 0, "y": 0}],
                "roads": [{"a": "A", "b": "B", "minutes": 3}],
                "depots": [],
                "units": [],
            }
        )
    )
    with pytest.raises(KeyError):
        load_city(path)


def test_cli_generates_and_simulates_deterministically(tmp_path, capsys):
    city, scen = tmp_path / "c.json", tmp_path / "s.json"
    assert main(["generate-city", "--size", "6", "--seed", "2", "-o", str(city)]) == 0
    assert main(["generate-scenario", "--city", str(city), "--seed", "2", "-o", str(scen)]) == 0
    capsys.readouterr()
    assert main(["simulate", "--city", str(city), "--scenario", str(scen)]) == 0
    first = capsys.readouterr().out
    main(["simulate", "--city", str(city), "--scenario", str(scen), "--router", "astar"])
    second = capsys.readouterr().out
    assert "Served" in first
    assert first[first.index("Summary") :] == second[second.index("Summary") :]


def test_scenario_can_carry_escalations_and_cancellations(tmp_path):
    from drcs.scenario_io import IncidentEvent, Scenario, build_simulation
    from drcs.strategies import PriorityGreedy

    city = generate_city(size=5, seed=3)
    scen = generate_scenario(city, seed=3, incidents=12, escalations=3, cancellations=2)
    actions = [e.action for e in scen.incident_events]
    assert actions.count("escalated") == 3
    assert actions.count("cancelled") == 2
    ids = {i.id for i in scen.incidents}
    reported = {i.id: i.reported_at for i in scen.incidents}
    for e in scen.incident_events:
        assert e.incident in ids
        assert e.time >= reported[e.incident]
    path = tmp_path / "s.json"
    save_scenario(scen, path)
    assert load_scenario(path) == scen
    result = build_simulation(city, scen, PriorityGreedy(), dijkstra).run()
    assert result.metrics.cancelled == 2
    assert isinstance(scen, Scenario) and IncidentEvent


def test_cli_scenario_generator_accepts_incident_events(tmp_path):
    city, scen = tmp_path / "c.json", tmp_path / "s.json"
    main(["generate-city", "--size", "5", "--seed", "1", "-o", str(city)])
    main(
        [
            "generate-scenario",
            "--city",
            str(city),
            "--seed",
            "1",
            "--incidents",
            "20",
            "--escalations",
            "2",
            "--cancellations",
            "1",
            "-o",
            str(scen),
        ]
    )
    data = json.loads(scen.read_text())
    assert len(data["incident_events"]) == 3
