import random

import pytest

from drcs.structures.union_find import UnionFind


def test_add_find_union():
    uf = UnionFind()
    for x in "abcd":
        uf.add(x)
    uf.add("a")
    assert len(uf) == 4 and uf.count == 4
    assert uf.union("a", "b") is True
    assert uf.union("b", "a") is False
    assert uf.connected("a", "b") and not uf.connected("a", "c")
    assert uf.count == 3
    assert uf.find("a") == uf.find("b")


def test_unknown_item_raises():
    uf = UnionFind()
    uf.add(1)
    with pytest.raises(KeyError):
        uf.find(2)
    with pytest.raises(KeyError):
        uf.union(1, 2)
    with pytest.raises(KeyError):
        uf.connected(2, 1)


def test_groups_deterministic():
    uf = UnionFind()
    for x in [5, 3, 9, 1, 7]:
        uf.add(x)
    uf.union(9, 5)
    uf.union(7, 3)
    assert uf.groups() == [[5, 9], [3, 7], [1]]


def test_long_chain_path_compression():
    uf = UnionFind()
    for i in range(2000):
        uf.add(i)
    for i in range(1999):
        uf.union(i, i + 1)
    assert uf.count == 1
    assert uf.connected(0, 1999)


@pytest.mark.parametrize("seed", range(20))
def test_random_against_bfs_labelling(seed):
    rng = random.Random(seed)
    n = 40
    uf = UnionFind()
    for i in range(n):
        uf.add(i)
    adj = {i: [] for i in range(n)}
    for _ in range(rng.randrange(0, 45)):
        a, b = rng.randrange(n), rng.randrange(n)
        adj[a].append(b)
        adj[b].append(a)
        uf.union(a, b)
    expected, seen = [], set()
    for s in range(n):
        if s in seen:
            continue
        comp, stack = [], [s]
        seen.add(s)
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        expected.append(sorted(comp))
    assert uf.groups() == expected
    assert uf.count == len(expected)
