"""Same input, byte-identical output, whatever Python's string hash seed is.

Each command runs in a fresh interpreter, twice under each of two different
``PYTHONHASHSEED`` values. Any iteration over a ``set`` or a hash-ordered
``dict`` of strings would reorder the output between hash seeds and fail here.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
CITY = str(EXAMPLES / "city-10.json")
SCENARIO = str(EXAMPLES / "flood-10.json")

COMMANDS = {
    "demo": ["demo"],
    "demo-return-astar": ["demo", "--policy", "return", "--router", "astar"],
    "simulate": ["simulate", "--city", CITY, "--scenario", SCENARIO],
    "simulate-return": ["simulate", "--city", CITY, "--scenario", SCENARIO, "--policy", "return"],
    "simulate-batched-astar": [
        "simulate",
        *("--city", CITY, "--scenario", SCENARIO),
        *("--strategy", "batched-optimal", "--router", "astar"),
    ],
}


def run_cli(args: list[str], hash_seed: str) -> bytes:
    env = {**os.environ, "PYTHONHASHSEED": hash_seed, "PYTHONPATH": str(ROOT / "src")}
    proc = subprocess.run(
        [sys.executable, "-m", "drcs", *args],
        capture_output=True,
        check=False,
        cwd=ROOT,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr.decode()
    return proc.stdout


@pytest.mark.parametrize("name", COMMANDS)
def test_output_is_byte_identical_across_runs_and_hash_seeds(name):
    runs = [run_cli(COMMANDS[name], seed) for seed in ("1", "2", "1", "2")]
    assert runs[0], "the command printed nothing"
    assert all(out == runs[0] for out in runs[1:])
