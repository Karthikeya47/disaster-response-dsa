"""Indexed binary min-heap.

A binary heap stored in a Python list, plus a position map from item to its
index in the list. The position map is what makes ``update`` (decrease-key and
increase-key) and ``remove`` run in O(log n) instead of O(n).

Keys are compared with ``<``, so tuples work and give deterministic
tie-breaking, for example ``(-severity, reported_at, incident_id)``.
"""

from __future__ import annotations

from collections.abc import Hashable
from typing import Any


class IndexedMinHeap:
    """Min-heap of unique hashable items, each with a comparable key."""

    def __init__(self) -> None:
        self._items: list[Hashable] = []
        self._keys: list[Any] = []
        self._pos: dict[Hashable, int] = {}

    def __len__(self) -> int:
        """O(1)."""
        return len(self._items)

    def __contains__(self, item: object) -> bool:
        """O(1)."""
        return item in self._pos

    def __bool__(self) -> bool:
        return bool(self._items)

    def items(self) -> list[tuple[Hashable, Any]]:
        """All ``(item, key)`` pairs in heap-array order (not sorted). O(n)."""
        return list(zip(self._items, self._keys, strict=True))

    def push(self, item: Hashable, key: Any) -> None:
        """Insert ``item`` with ``key``. O(log n). Raises KeyError if present."""
        if item in self._pos:
            raise KeyError(f"item already in heap: {item!r}")
        self._items.append(item)
        self._keys.append(key)
        self._pos[item] = len(self._items) - 1
        self._sift_up(len(self._items) - 1)

    def pop(self) -> tuple[Hashable, Any]:
        """Remove and return ``(item, key)`` with the smallest key. O(log n).

        Raises IndexError when empty.
        """
        if not self._items:
            raise IndexError("pop from empty heap")
        item, key = self._items[0], self._keys[0]
        self._delete_at(0)
        return item, key

    def peek(self) -> tuple[Hashable, Any]:
        """Return ``(item, key)`` with the smallest key without removing it. O(1)."""
        if not self._items:
            raise IndexError("peek at empty heap")
        return self._items[0], self._keys[0]

    def key_of(self, item: Hashable) -> Any:
        """Current key of ``item``. O(1). Raises KeyError if absent."""
        return self._keys[self._pos[item]]

    def update(self, item: Hashable, key: Any) -> None:
        """Change the key of ``item`` (decrease-key or increase-key). O(log n).

        Raises KeyError if absent.
        """
        i = self._pos[item]
        old = self._keys[i]
        self._keys[i] = key
        if key < old:
            self._sift_up(i)
        else:
            self._sift_down(i)

    def push_or_update(self, item: Hashable, key: Any) -> None:
        """Insert ``item`` or change its key if already present. O(log n)."""
        if item in self._pos:
            self.update(item, key)
        else:
            self.push(item, key)

    def remove(self, item: Hashable) -> Any:
        """Remove ``item`` wherever it is and return its key. O(log n).

        Raises KeyError if absent.
        """
        i = self._pos[item]
        key = self._keys[i]
        self._delete_at(i)
        return key

    # -- internal ---------------------------------------------------------

    def _delete_at(self, i: int) -> None:
        last = len(self._items) - 1
        self._swap(i, last)
        item = self._items.pop()
        self._keys.pop()
        del self._pos[item]
        if i < len(self._items):
            if self._sift_up(i) == i:
                self._sift_down(i)

    def _swap(self, i: int, j: int) -> None:
        self._items[i], self._items[j] = self._items[j], self._items[i]
        self._keys[i], self._keys[j] = self._keys[j], self._keys[i]
        self._pos[self._items[i]] = i
        self._pos[self._items[j]] = j

    def _sift_up(self, i: int) -> int:
        while i > 0:
            parent = (i - 1) // 2
            if self._keys[i] < self._keys[parent]:
                self._swap(i, parent)
                i = parent
            else:
                break
        return i

    def _sift_down(self, i: int) -> int:
        n = len(self._items)
        while True:
            left, right, smallest = 2 * i + 1, 2 * i + 2, i
            if left < n and self._keys[left] < self._keys[smallest]:
                smallest = left
            if right < n and self._keys[right] < self._keys[smallest]:
                smallest = right
            if smallest == i:
                return i
            self._swap(i, smallest)
            i = smallest
