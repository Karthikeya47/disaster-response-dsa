from drcs.domain import Incident, Unit
from drcs.simulation import Simulation
from drcs.strategies import PriorityGreedy
from drcs.structures.graph import RoadGraph


def line_city() -> RoadGraph:
    # H --5-- M --5-- F --10-- X
    g = RoadGraph()
    for i, n in enumerate(["H", "M", "F", "X"]):
        g.add_node(n, i, 0)
    g.add_road("H", "M", 5)
    g.add_road("M", "F", 5)
    g.add_road("F", "X", 10)
    return g


def run(units, incidents):
    sim = Simulation(line_city(), units, PriorityGreedy())
    for inc in incidents:
        sim.report(inc)
    return sim.run()


def test_single_incident_is_served_by_compatible_unit_along_shortest_route():
    result = run(
        [Unit("amb1", "medical", "H"), Unit("fire1", "fire", "F")],
        [Incident("i1", "medical", severity=3, location="X", reported_at=0)],
    )
    i1 = result.incidents["i1"]
    assert i1.unit_id == "amb1"
    assert i1.arrived_at == 20
    assert result.metrics.served == 1
    assert result.metrics.mean_response == 20


def test_more_severe_incident_is_served_first_when_units_are_scarce():
    result = run(
        [Unit("amb1", "medical", "M")],
        [
            Incident("low", "medical", severity=1, location="H", reported_at=0),
            Incident("high", "medical", severity=5, location="X", reported_at=0),
        ],
    )
    assert result.incidents["high"].arrived_at < result.incidents["low"].arrived_at


def test_ties_break_by_report_time_then_id():
    result = run(
        [Unit("amb1", "medical", "M")],
        [
            Incident("b", "medical", severity=2, location="H", reported_at=0),
            Incident("a", "medical", severity=2, location="F", reported_at=0),
        ],
    )
    assert result.incidents["a"].arrived_at < result.incidents["b"].arrived_at


def test_incident_reported_later_waits_for_its_report_time():
    result = run(
        [Unit("amb1", "medical", "H")],
        [Incident("i1", "medical", severity=3, location="M", reported_at=30)],
    )
    assert result.incidents["i1"].dispatched_at == 30
    assert result.incidents["i1"].arrived_at == 35
    assert result.metrics.mean_response == 5


def test_unit_is_reused_after_resolving_an_incident():
    result = run(
        [Unit("amb1", "medical", "H")],
        [
            Incident("i1", "medical", severity=3, location="M", reported_at=0),
            Incident("i2", "medical", severity=3, location="F", reported_at=0),
        ],
    )
    assert result.metrics.served == 2
    i1, i2 = result.incidents["i1"], result.incidents["i2"]
    assert i2.dispatched_at == i1.resolved_at


def test_incident_with_no_compatible_unit_stays_unserved():
    result = run(
        [Unit("amb1", "medical", "H")],
        [Incident("i1", "fire", severity=4, location="M", reported_at=0)],
    )
    assert result.metrics.served == 0
    assert result.metrics.unserved == 1


def test_log_is_ordered_by_time():
    result = run(
        [Unit("amb1", "medical", "H")],
        [
            Incident("i1", "medical", severity=3, location="M", reported_at=0),
            Incident("i2", "medical", severity=3, location="F", reported_at=1),
        ],
    )
    times = [entry.time for entry in result.log]
    assert times == sorted(times)


def test_unit_already_at_the_incident_arrives_immediately():
    result = run(
        [Unit("amb1", "medical", "M")],
        [Incident("i1", "medical", severity=3, location="M", reported_at=4)],
    )
    i1 = result.incidents["i1"]
    assert i1.arrived_at == 4
    assert i1.route == ["M"]
    assert result.metrics.mean_response == 0
