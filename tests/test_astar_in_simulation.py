"""The simulator with the A* router: same outcome as Dijkstra, one speed scan per road state."""

import drcs.algorithms.astar as astar_module
from drcs.algorithms.astar import astar
from drcs.algorithms.dijkstra import dijkstra
from drcs.generate import generate_city, generate_scenario
from drcs.scenario_io import build_simulation
from drcs.strategies import PriorityGreedy


def run(router):
    city = generate_city(8, seed=3)
    scenario = generate_scenario(city, seed=3, incidents=20, road_events=10)
    return build_simulation(city, scenario, PriorityGreedy(), router, policy="return").run()


def test_astar_router_gives_the_same_responses_as_dijkstra():
    a, d = run(astar), run(dijkstra)
    for inc_id, inc in d.incidents.items():
        assert a.incidents[inc_id].arrived_at == inc.arrived_at


def test_fastest_road_speed_is_computed_once_per_road_state(monkeypatch):
    calls = []
    real = astar_module.max_speed

    def counting(graph):
        calls.append(1)
        return real(graph)

    monkeypatch.setattr(astar_module, "max_speed", counting)
    city = generate_city(8, seed=3)
    scenario = generate_scenario(city, seed=3, incidents=20, road_events=10)
    build_simulation(city, scenario, PriorityGreedy(), astar, policy="return").run()
    assert 1 <= len(calls) <= 1 + len(scenario.road_events)
