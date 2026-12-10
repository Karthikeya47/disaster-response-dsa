import heapq
import random

import pytest

from drcs.structures.heap import IndexedMinHeap


def test_pop_returns_items_in_priority_order():
    h = IndexedMinHeap()
    for item, key in [("a", 5), ("b", 1), ("c", 3)]:
        h.push(item, key)
    assert [h.pop() for _ in range(3)] == [("b", 1), ("c", 3), ("a", 5)]


def test_update_moves_an_item_to_its_new_place():
    h = IndexedMinHeap()
    for item, key in [("a", 5), ("b", 1), ("c", 3)]:
        h.push(item, key)
    h.update("a", 0)  # decrease-key
    h.update("b", 9)  # increase-key
    assert [h.pop()[0] for _ in range(3)] == ["a", "c", "b"]


def test_remove_deletes_an_arbitrary_item():
    h = IndexedMinHeap()
    for item, key in [("a", 5), ("b", 1), ("c", 3)]:
        h.push(item, key)
    h.remove("b")
    assert "b" not in h
    assert len(h) == 2
    assert h.peek() == ("c", 3)


def test_empty_heap_raises_on_pop_and_peek():
    h = IndexedMinHeap()
    with pytest.raises(IndexError):
        h.pop()
    with pytest.raises(IndexError):
        h.peek()


def test_duplicate_push_is_rejected():
    h = IndexedMinHeap()
    h.push("a", 1)
    with pytest.raises(KeyError):
        h.push("a", 2)


def test_operations_on_missing_item_raise_key_error():
    h = IndexedMinHeap()
    with pytest.raises(KeyError):
        h.update("ghost", 1)
    with pytest.raises(KeyError):
        h.remove("ghost")


def test_key_of_returns_current_key():
    h = IndexedMinHeap()
    h.push("a", 4)
    h.update("a", 2)
    assert h.key_of("a") == 2


@pytest.mark.parametrize("seed", range(20))
def test_matches_heapq_oracle_under_random_operations(seed):
    rng = random.Random(seed)
    h = IndexedMinHeap()
    live: dict[int, tuple[int, int]] = {}
    next_id = 0
    for _ in range(400):
        op = rng.random()
        if op < 0.45 or not live:
            key = (rng.randint(0, 50), next_id)
            h.push(next_id, key)
            live[next_id] = key
            next_id += 1
        elif op < 0.65:
            item = rng.choice(sorted(live))
            key = (rng.randint(0, 50), item)
            h.update(item, key)
            live[item] = key
        elif op < 0.8:
            item = rng.choice(sorted(live))
            h.remove(item)
            del live[item]
        else:
            oracle = [(k, i) for i, k in live.items()]
            heapq.heapify(oracle)
            expected_key, expected_item = oracle[0]
            assert h.pop() == (expected_item, expected_key)
            del live[expected_item]
        assert len(h) == len(live)
    drained = [h.pop() for _ in range(len(h))]
    assert drained == sorted(((i, k) for i, k in live.items()), key=lambda p: p[1])
