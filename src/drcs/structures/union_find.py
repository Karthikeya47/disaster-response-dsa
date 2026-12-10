"""Disjoint-set forest (union-find).

Every item points to a parent; a root points to itself and names its set.
Two optimisations make the operations nearly constant time:

- union by rank attaches the shallower tree under the deeper one, so trees
  stay O(log n) deep;
- path compression (here path halving, done iteratively so long chains cannot
  hit the recursion limit) flattens the path on every ``find``.

Together they give O(alpha(n)) amortised per operation, where alpha is the
inverse Ackermann function (at most 4 for any realistic n). Union-find only
merges, so a blocked road (an edge deletion) means rebuilding from scratch:
O(V + E alpha(V)) per relabel, the same order as BFS labelling. Its win here is
the near-constant ``find`` used to answer "same zone?" queries.

Parent, rank and insertion index are plain dicts: they are bookkeeping keyed
by item, not the structure being demonstrated.
"""

from __future__ import annotations

from collections.abc import Hashable


class UnionFind:
    """Partition of hashable items into disjoint sets."""

    def __init__(self) -> None:
        self._parent: dict[Hashable, Hashable] = {}
        self._rank: dict[Hashable, int] = {}
        self._index: dict[Hashable, int] = {}
        self._count = 0

    def __len__(self) -> int:
        """Number of items. O(1)."""
        return len(self._parent)

    @property
    def count(self) -> int:
        """Number of disjoint sets. O(1)."""
        return self._count

    def add(self, item: Hashable) -> None:
        """Add ``item`` as its own set; no-op if present. O(1)."""
        if item in self._parent:
            return
        self._index[item] = len(self._parent)
        self._parent[item] = item
        self._rank[item] = 0
        self._count += 1

    def find(self, item: Hashable) -> Hashable:
        """Representative of the set holding ``item``. O(alpha(n)) amortised.

        Raises KeyError if ``item`` is unknown.
        """
        if item not in self._parent:
            raise KeyError(f"unknown item: {item!r}")
        parent = self._parent
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(self, a: Hashable, b: Hashable) -> bool:
        """Merge the sets of ``a`` and ``b``. O(alpha(n)) amortised.

        Returns True if they were separate, False if already together.
        Raises KeyError if either item is unknown.
        """
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self._rank[ra] < self._rank[rb]:
            ra, rb = rb, ra
        self._parent[rb] = ra
        if self._rank[ra] == self._rank[rb]:
            self._rank[ra] += 1
        self._count -= 1
        return True

    def connected(self, a: Hashable, b: Hashable) -> bool:
        """Whether ``a`` and ``b`` share a set. O(alpha(n)) amortised."""
        return self.find(a) == self.find(b)

    def groups(self) -> list[list[Hashable]]:
        """All sets. O(n alpha(n)): one ``find`` per item.

        Items inside a group are in insertion order and groups are ordered by
        their first-inserted member, so the result is deterministic.
        """
        by_root: dict[Hashable, list[Hashable]] = {}
        for item in self._parent:  # dict preserves insertion order
            by_root.setdefault(self.find(item), []).append(item)
        return list(by_root.values())
