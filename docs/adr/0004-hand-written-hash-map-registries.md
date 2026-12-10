# 0004: Hand-written hash map for the registries

## Status

Accepted.

## Context

The simulator looks things up by id all the time: a unit by its id, an incident by its id, the payload of an event by its sequence number, the trip of a unit, the zone of a node. The course grades the data structures themselves, so a built-in `dict` standing in for the structure would show nothing. The project also demands that the same seed gives the same output byte for byte, and Python randomises the hash of strings between runs, so the order in which a hash table visits its buckets changes from run to run.

## Decision

Write `HashMap` (`src/drcs/structures/hash_map.py`): separate chaining, a power-of-two number of buckets (minimum 8), the bucket chosen by `hash(key) & (capacity - 1)`, and a resize (doubling and rehashing) when an insert would push the load above 0.75 entries per bucket. Every entry is also kept in an insertion-order list. Deleting leaves a `None` tombstone in that list in O(1), and the list is compacted when it grows past `2 * size + 8`. Iteration walks the order list, never the buckets, so it is deterministic.

The simulation registries use it: `Simulation.units`, `incidents`, `_payloads` (event payloads), `_trips`, `_service` (pending `resolved` events) and `_zone_of`. `SimResult.units` and `SimResult.incidents` are the same maps.

## Alternatives considered

- **Built-in `dict`.** Fast and ordered, but it is the structure the course wants demonstrated.
- **Open addressing** (linear probing). Better cache behaviour, but deletion needs tombstones or backward shifting inside the probe sequence, and clustering makes one poor hash damage many lookups. Chaining makes deletion a plain list removal and confines a poor hash to one chain.
- **Balanced search tree.** O(log n) per lookup and sorted order that nothing here needs.

## Consequences

- Lookups, inserts and deletes are O(1) expected. The worst case is O(n) if all keys collide.
- Space is O(peak n): the table never shrinks.
- The boundary is deliberate: the structures and algorithms still use built-in `dict` and `set` as plain bookkeeping where the map is not the point (the heap's position map, `UnionFind`'s parent and rank tables, `RoadGraph`'s adjacency, Dijkstra's distance tables). `CLAUDE.md` allows this. Only the simulation registries run on the hand-written map.
- The hand-written map is slower than the built-in one in CPython. This was not measured.
- A small API is enough: `get`, `pop`, `in`, `[]`, `del`, `keys`, `values`, `items`, `len`.

## Evidence

There is no benchmark. Tests: `tests/test_hash_map.py` (basic operations, overwrite keeps position, delete, resize keeps entries, insertion order after deletes and reinserts, compaction of the order list, colliding keys, and random operation sequences against a built-in `dict`), `tests/test_registries.py` (the result registries are `HashMap` objects in insertion order), and the byte-for-byte determinism tests in `tests/test_cli.py` and `tests/test_generate_and_io.py`.
