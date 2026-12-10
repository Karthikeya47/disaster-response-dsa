import random

import pytest

from drcs.structures.hash_map import HashMap


class Collider:
    """Every instance hashes to the same bucket."""

    def __init__(self, tag: int) -> None:
        self.tag = tag

    def __hash__(self) -> int:
        return 7

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Collider) and other.tag == self.tag


def test_basic_ops():
    m = HashMap()
    assert len(m) == 0
    m["a"] = 1
    m["b"] = 2
    assert m["a"] == 1 and m["b"] == 2
    assert "a" in m and "z" not in m
    assert len(m) == 2
    assert m.get("z") is None
    assert m.get("z", 9) == 9


def test_overwrite_keeps_size_and_position():
    m = HashMap()
    m["a"] = 1
    m["b"] = 2
    m["a"] = 3
    assert m["a"] == 3
    assert len(m) == 2
    assert list(m) == ["a", "b"]


def test_delete_and_missing_key():
    m = HashMap()
    m["a"] = 1
    del m["a"]
    assert "a" not in m and len(m) == 0
    with pytest.raises(KeyError):
        m["a"]
    with pytest.raises(KeyError):
        del m["a"]


def test_resize_keeps_entries():
    m = HashMap()
    for i in range(1000):
        m[i] = i * 2
    assert len(m) == 1000
    assert all(m[i] == i * 2 for i in range(1000))
    assert m.capacity >= 1000 / 0.75
    assert m.capacity & (m.capacity - 1) == 0


def test_insertion_order_after_deletes_and_reinserts():
    m = HashMap()
    for k in "abcde":
        m[k] = k.upper()
    del m["b"]
    del m["d"]
    m["b"] = "again"
    assert list(m) == ["a", "c", "e", "b"]
    assert m.keys() == ["a", "c", "e", "b"]
    assert m.values() == ["A", "C", "E", "again"]
    assert m.items() == [("a", "A"), ("c", "C"), ("e", "E"), ("b", "again")]


def test_many_deletes_compact_order_record():
    m = HashMap()
    for i in range(200):
        m[i] = i
    for i in range(0, 200, 2):
        del m[i]
    assert list(m) == list(range(1, 200, 2))


def test_colliding_keys():
    m = HashMap()
    for i in range(50):
        m[Collider(i)] = i
    assert len(m) == 50
    assert all(m[Collider(i)] == i for i in range(50))
    del m[Collider(10)]
    assert Collider(10) not in m
    assert len(m) == 49
    assert [k.tag for k in m] == [i for i in range(50) if i != 10]


@pytest.mark.parametrize("seed", range(20))
def test_random_ops_against_dict(seed):
    rng = random.Random(seed)
    m, oracle = HashMap(), {}
    for _ in range(500):
        k = rng.randrange(60)
        op = rng.choice(["set", "set", "del", "get", "has"])
        if op == "set":
            v = rng.randrange(1000)
            m[k] = v
            oracle[k] = v
        elif op == "del":
            if k in oracle:
                del m[k]
                del oracle[k]
            else:
                with pytest.raises(KeyError):
                    del m[k]
        elif op == "get":
            assert m.get(k, -1) == oracle.get(k, -1)
        else:
            assert (k in m) == (k in oracle)
        assert len(m) == len(oracle)
    assert list(m) == list(oracle)
    assert m.items() == list(oracle.items())


def test_pop_returns_and_removes_the_value():
    m = HashMap()
    m["a"] = 1
    m["b"] = 2
    assert m.pop("a") == 1
    assert "a" not in m
    assert list(m) == ["b"]


def test_pop_missing_key_raises_or_returns_default():
    m = HashMap()
    with pytest.raises(KeyError):
        m.pop("ghost")
    assert m.pop("ghost", None) is None
