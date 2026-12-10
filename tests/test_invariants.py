"""Invariants that must hold on every generated scenario, checked from outside.

Twenty-five seeded city + scenario pairs (with road damage, escalations and
cancellations) are run under every combination of strategy, router and
return policy, cycling through the combinations. Only the public result of
``Simulation.run`` is inspected.
"""

import itertools

import pytest

from drcs.algorithms.astar import astar
from drcs.algorithms.dijkstra import dijkstra
from drcs.generate import generate_city, generate_scenario
from drcs.scenario_io import build_simulation
from drcs.simulation import POLICIES
from drcs.strategies import STRATEGIES

ROUTERS = {"dijkstra": dijkstra, "astar": astar}
COMBOS = list(itertools.product(sorted(STRATEGIES), sorted(ROUTERS), POLICIES))
SEEDS = range(25)
EPS = 1e-9


def run_seed(seed: int):
    strategy, router, policy = COMBOS[seed % len(COMBOS)]
    size = 4 + seed % 4
    city = generate_city(size, seed, removal=0.4)
    scenario = generate_scenario(
        city,
        seed,
        incidents=14 + seed % 8,
        road_events=5 + seed % 6,
        duration=90,
        escalations=3,
        cancellations=3,
    )
    sim = build_simulation(city, scenario, STRATEGIES[strategy](), ROUTERS[router], policy=policy)
    return city, scenario, sim.run(), f"seed={seed} {strategy} {router} {policy}"


@pytest.fixture(scope="module")
def runs():
    return [run_seed(seed) for seed in SEEDS]


def test_every_served_incident_was_reached_by_a_unit_of_its_kind(runs):
    for _, _, result, label in runs:
        for inc in result.incidents.values():
            if inc.arrived_at is None:
                continue
            unit = result.units[inc.unit_id]
            assert unit.kind == inc.kind, label
            assert inc.route[-1] == inc.location, label


def test_times_never_run_backwards(runs):
    for _, _, result, label in runs:
        for inc in result.incidents.values():
            if inc.arrived_at is None:
                continue
            assert inc.reported_at <= inc.dispatched_at + EPS, label
            assert inc.dispatched_at <= inc.arrived_at + EPS, label


def test_service_lasts_exactly_service_minutes(runs):
    for _, _, result, label in runs:
        for inc in result.incidents.values():
            if inc.status == "resolved":
                assert inc.resolved_at - inc.arrived_at == pytest.approx(inc.service_minutes), label


def test_no_unit_serves_two_incidents_at_once(runs):
    for _, _, result, label in runs:
        spans: dict[str, list[tuple[float, float, str]]] = {}
        for inc in result.incidents.values():
            if inc.status == "resolved":
                spans.setdefault(inc.unit_id, []).append(
                    (inc.dispatched_at, inc.resolved_at, inc.id)
                )
        for unit_id, unit_spans in spans.items():
            unit_spans.sort()
            for (_, end, first), (start, _, second) in itertools.pairwise(unit_spans):
                assert end <= start + EPS, f"{label}: {unit_id} on {first} and {second}"


def test_consecutive_route_nodes_are_joined_by_a_road(runs):
    checked = 0
    for city, _, result, label in runs:
        for inc in result.incidents.values():
            for a, b in itertools.pairwise(inc.route):
                assert city.graph.has_road(a, b), f"{label}: {inc.id} jumps {a} -> {b}"
                checked += 1
    assert checked > 100


def test_every_incident_is_served_unserved_or_cancelled(runs):
    for _, scenario, result, label in runs:
        m = result.metrics
        assert m.served + m.unserved + m.cancelled == len(scenario.incidents), label
        assert min(m.served, m.unserved, m.cancelled, m.cut_off) >= 0, label
        assert m.cut_off <= m.unserved, label


def test_cut_off_incidents_are_never_served(runs):
    for _, _, result, label in runs:
        for inc in result.incidents.values():
            if inc.status == "cut_off":
                assert inc.arrived_at is None and inc.resolved_at is None, label
                assert inc.unit_id is None, label


def test_the_scenarios_exercise_the_interesting_paths(runs):
    """Guard against the invariants passing only because nothing happens."""
    statuses = {inc.status for _, _, result, _ in runs for inc in result.incidents.values()}
    assert {"resolved", "cancelled"} <= statuses
    kinds = {e.kind for _, _, result, _ in runs for e in result.log}
    assert {"dispatched", "rerouted", "escalated", "returned"} <= kinds
