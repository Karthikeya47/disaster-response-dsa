"""FIFO queue on a circular buffer.

A fixed-size Python list of slots, a ``head`` index and a ``size``. The tail is
``(head + size) % capacity``, so enqueue and dequeue never shift elements.
When the buffer is full it doubles, copying elements back to index 0 in queue
order, which makes enqueue amortised O(1).

A plain list used with ``pop(0)`` would cost O(n) per dequeue, which turns a
breadth-first search quadratic. ``collections.deque`` is not used because the
structure is the thing being demonstrated.
"""

from __future__ import annotations

from typing import Any

_MIN_CAPACITY = 4


class RingQueue:
    """First-in first-out queue."""

    def __init__(self) -> None:
        self._slots: list[Any] = [None] * _MIN_CAPACITY
        self._head = 0
        self._size = 0

    def __len__(self) -> int:
        """O(1)."""
        return self._size

    def __bool__(self) -> bool:
        return self._size > 0

    def enqueue(self, item: Any) -> None:
        """Add ``item`` at the back. O(1) amortised."""
        if self._size == len(self._slots):
            self._grow()
        self._slots[(self._head + self._size) % len(self._slots)] = item
        self._size += 1

    def dequeue(self) -> Any:
        """Remove and return the front item. O(1). Raises IndexError when empty."""
        if self._size == 0:
            raise IndexError("dequeue from empty queue")
        item = self._slots[self._head]
        self._slots[self._head] = None
        self._head = (self._head + 1) % len(self._slots)
        self._size -= 1
        return item

    def peek(self) -> Any:
        """Front item without removing it. O(1). Raises IndexError when empty."""
        if self._size == 0:
            raise IndexError("peek at empty queue")
        return self._slots[self._head]

    def _grow(self) -> None:
        """Double the buffer, unwrapping it to start at index 0. O(n)."""
        old = self._slots
        new: list[Any] = [None] * (2 * len(old))
        for i in range(self._size):
            new[i] = old[(self._head + i) % len(old)]
        self._slots = new
        self._head = 0
