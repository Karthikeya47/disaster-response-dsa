from drcs.demo import demo_city, demo_incidents, demo_units
from drcs.simulation import Simulation
from drcs.strategies import PriorityGreedy
from drcs.structures.hash_map import HashMap


def test_simulation_registries_are_hand_written_hash_maps():
    sim = Simulation(demo_city(), demo_units(), PriorityGreedy())
    for inc in demo_incidents():
        sim.report(inc)
    result = sim.run()
    assert isinstance(result.units, HashMap)
    assert isinstance(result.incidents, HashMap)
    assert list(result.incidents) == [i.id for i in demo_incidents()]
    assert result.units["AMB-1"].kind == "medical"
