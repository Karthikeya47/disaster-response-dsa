"""Hash map with separate chaining and deterministic iteration order.

The table is an array of buckets, each bucket a short list of entries. The
bucket index is ``hash(key) & (capacity - 1)``, so capacity is always a power
of two and the modulo is a single AND. When the load factor (entries per
bucket) would exceed 0.75 the table doubles and every entry is rehashed, which
keeps chains short and gives amortised O(1) insertion.

Python randomises ``hash`` of strings between runs, so bucket order cannot be
used for iteration without breaking the project's determinism rule. Each
entry therefore also sits in an insertion-order list. Deleting writes a
tombstone (``None``) into that list in O(1) instead of shifting it; the list
is compacted when it grows past twice the live count plus 8, and on resize, so the
amortised cost stays O(1) and iteration stays O(n).

Chaining was chosen over open addressing because deletion is trivial (no
probe-sequence repair) and a poor hash only degrades one chain.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterator
from typing import Any

_MIN_CAPACITY = 8
_MAX_LOAD = 0.75

# An entry is [key, value, slot] where slot is its index in the order list.
_KEY, _VALUE, _SLOT = 0, 1, 2


class HashMap:
    """Map from hashable keys to values, iterating in insertion order."""

    def __init__(self) -> None:
        self._buckets: list[list[list[Any]]] = [[] for _ in range(_MIN_CAPACITY)]
        self._order: list[list[Any] | None] = []
        self._size = 0

    @property
    def capacity(self) -> int:
        """Number of buckets (a power of two). O(1)."""
        return len(self._buckets)

    def __len__(self) -> int:
        """O(1)."""
        return self._size

    def __bool__(self) -> bool:
        return self._size > 0

    def __contains__(self, key: object) -> bool:
        """O(1) expected."""
        return self._find(key) is not None

    def __getitem__(self, key: Hashable) -> Any:
        """Value for ``key``. O(1) expected. Raises KeyError if absent."""
        entry = self._find(key)
        if entry is None:
            raise KeyError(key)
        return entry[_VALUE]

    def get(self, key: Hashable, default: Any = None) -> Any:
        """Value for ``key`` or ``default``. O(1) expected."""
        entry = self._find(key)
        return default if entry is None else entry[_VALUE]

    def __setitem__(self, key: Hashable, value: Any) -> None:
        """Insert or overwrite. O(1) amortised.

        Overwriting keeps the key's original iteration position.
        """
        entry = self._find(key)
        if entry is not None:
            entry[_VALUE] = value
            return
        if (self._size + 1) > _MAX_LOAD * len(self._buckets):
            self._resize(len(self._buckets) * 2)
        entry = [key, value, len(self._order)]
        self._order.append(entry)
        self._bucket(key).append(entry)
        self._size += 1

    def __delitem__(self, key: Hashable) -> None:
        """Remove ``key``. O(1) expected, amortised. Raises KeyError if absent."""
        bucket = self._bucket(key)
        for i, entry in enumerate(bucket):
            if entry[_KEY] == key:
                bucket[i] = bucket[-1]
                bucket.pop()
                self._order[entry[_SLOT]] = None
                self._size -= 1
                if len(self._order) > 2 * self._size + _MIN_CAPACITY:
                    self._compact()
                return
        raise KeyError(key)

    def pop(self, key: Hashable, *default: Any) -> Any:
        """Remove ``key`` and return its value. O(1) expected.

        With a ``default``, return it when the key is absent; otherwise raise
        KeyError.
        """
        entry = self._find(key)
        if entry is None:
            if default:
                return default[0]
            raise KeyError(key)
        value = entry[_VALUE]
        del self[key]
        return value

    def __iter__(self) -> Iterator[Hashable]:
        """Keys in insertion order. O(n) for a full pass."""
        for entry in self._order:
            if entry is not None:
                yield entry[_KEY]

    def keys(self) -> list[Hashable]:
        """Keys in insertion order. O(n)."""
        return list(self)

    def values(self) -> list[Any]:
        """Values in key insertion order. O(n)."""
        return [e[_VALUE] for e in self._order if e is not None]

    def items(self) -> list[tuple[Hashable, Any]]:
        """``(key, value)`` pairs in insertion order. O(n)."""
        return [(e[_KEY], e[_VALUE]) for e in self._order if e is not None]

    # -- internal ---------------------------------------------------------

    def _bucket(self, key: object) -> list[list[Any]]:
        return self._buckets[hash(key) & (len(self._buckets) - 1)]

    def _find(self, key: object) -> list[Any] | None:
        for entry in self._bucket(key):
            if entry[_KEY] == key:
                return entry
        return None

    def _compact(self) -> None:
        """Drop tombstones and renumber slots. O(n)."""
        live = [e for e in self._order if e is not None]
        for slot, entry in enumerate(live):
            entry[_SLOT] = slot
        self._order = live

    def _resize(self, capacity: int) -> None:
        """Rehash every entry into ``capacity`` buckets. O(n)."""
        self._compact()
        self._buckets = [[] for _ in range(capacity)]
        for entry in self._order:
            self._buckets[hash(entry[_KEY]) & (capacity - 1)].append(entry)
