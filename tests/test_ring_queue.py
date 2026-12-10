import random
from collections import deque

import pytest

from drcs.structures.ring_queue import RingQueue


def test_fifo_and_peek():
    q = RingQueue()
    assert not q and len(q) == 0
    for i in range(3):
        q.enqueue(i)
    assert q and len(q) == 3
    assert q.peek() == 0
    assert [q.dequeue(), q.dequeue(), q.dequeue()] == [0, 1, 2]


def test_empty_raises():
    q = RingQueue()
    with pytest.raises(IndexError):
        q.dequeue()
    with pytest.raises(IndexError):
        q.peek()


def test_wrap_around_and_growth():
    q = RingQueue()
    for i in range(4):
        q.enqueue(i)
    q.dequeue()
    q.dequeue()
    for i in range(4, 6):
        q.enqueue(i)  # wraps
    for i in range(6, 40):
        q.enqueue(i)  # grows while wrapped
    assert [q.dequeue() for _ in range(len(q))] == list(range(2, 40))


@pytest.mark.parametrize("seed", range(20))
def test_random_against_deque(seed):
    rng = random.Random(seed)
    q, oracle = RingQueue(), deque()
    for i in range(600):
        if oracle and rng.random() < 0.45:
            assert q.dequeue() == oracle.popleft()
        else:
            q.enqueue(i)
            oracle.append(i)
        assert len(q) == len(oracle)
        assert bool(q) == bool(oracle)
        if oracle:
            assert q.peek() == oracle[0]
