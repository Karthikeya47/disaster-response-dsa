"""Plain binary min-heap with no position index.

Used only as the baseline for the indexed heap: without a position map an
entry cannot be found to decrease its key, so Dijkstra has to push a new
entry and skip the stale one later ("lazy deletion"). Comparing the two
shows what the index buys.
"""

from __future__ import annotations

from typing import Any


class BinaryHeap:
    """Min-heap of comparable values in an array; parent of i is (i - 1) // 2."""

    def __init__(self) -> None:
        self._a: list[Any] = []

    def __len__(self) -> int:
        """O(1)."""
        return len(self._a)

    def __bool__(self) -> bool:
        return bool(self._a)

    def push(self, value: Any) -> None:
        """Insert ``value``. O(log n)."""
        a = self._a
        a.append(value)
        i = len(a) - 1
        while i > 0:
            parent = (i - 1) // 2
            if a[i] < a[parent]:
                a[i], a[parent] = a[parent], a[i]
                i = parent
            else:
                break

    def pop(self) -> Any:
        """Remove and return the smallest value. O(log n). IndexError when empty."""
        a = self._a
        if not a:
            raise IndexError("pop from empty heap")
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            i, n = 0, len(a)
            while True:
                left, right, smallest = 2 * i + 1, 2 * i + 2, i
                if left < n and a[left] < a[smallest]:
                    smallest = left
                if right < n and a[right] < a[smallest]:
                    smallest = right
                if smallest == i:
                    break
                a[i], a[smallest] = a[smallest], a[i]
                i = smallest
        return top
