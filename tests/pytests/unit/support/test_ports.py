"""
Tests for the collision-free test port allocator in tests.support.pytest.ports.
"""

import json
import multiprocessing
import socket
import time

import psutil
import pytest

from tests.support.pytest import ports


@pytest.fixture
def registry_dir(tmp_path, monkeypatch):
    path = tmp_path / "registry"
    monkeypatch.setenv("SALT_TEST_PORT_REGISTRY_DIR", str(path))
    return path


@pytest.fixture
def small_range(monkeypatch):
    # Find a run of free ports below the ephemeral range to keep the tests
    # independent of whatever else is listening on the host.
    low, high = ports.port_range()
    for start in range(low, high - 20, 20):
        if all(ports._can_bind(port) for port in range(start, start + 10)):
            monkeypatch.setenv("SALT_TEST_PORT_RANGE", f"{start}-{start + 9}")
            return start, start + 9
    pytest.skip("No free run of 10 ports found")


def _allocate_many(registry, port_range, count, queue):
    import os  # pylint: disable=import-outside-toplevel

    os.environ["SALT_TEST_PORT_REGISTRY_DIR"] = registry
    os.environ["SALT_TEST_PORT_RANGE"] = port_range
    queue.put([ports.get_unused_localhost_port() for _ in range(count)])


def test_default_range_is_below_ephemeral_range(monkeypatch):
    monkeypatch.delenv("SALT_TEST_PORT_RANGE", raising=False)
    low, high = ports.port_range()
    assert low == ports.DEFAULT_LOW_PORT
    assert high == ports._ephemeral_low_port() - 1


@pytest.mark.parametrize("value", ["nope", "30000", "30000-20000", "80-1000"])
def test_invalid_range_override(monkeypatch, value):
    monkeypatch.setenv("SALT_TEST_PORT_RANGE", value)
    with pytest.raises(ValueError):
        ports.port_range()


def test_ports_are_unique_and_in_range(registry_dir, small_range):
    low, high = small_range
    allocated = [ports.get_unused_localhost_port() for _ in range(10)]
    assert len(set(allocated)) == 10
    assert all(low <= port <= high for port in allocated)
    # Every port of the range is now reserved by this live process.
    with pytest.raises(RuntimeError, match="No free localhost port"):
        ports.get_unused_localhost_port()


def test_bound_port_is_skipped(registry_dir, small_range):
    low, _ = small_range
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", low))
        allocated = {ports.get_unused_localhost_port() for _ in range(9)}
    assert low not in allocated


def test_reservations_of_dead_processes_are_released(registry_dir, small_range):
    low, high = small_range
    registry_dir.mkdir(parents=True)
    # A process that does not exist anymore reserved the whole range.
    reserved = {str(port): [2**22 + 1, 0.0, 0.0] for port in range(low, high + 1)}
    (registry_dir / "reservations.json").write_text(
        json.dumps({"cursor": low, "reserved": reserved})
    )
    assert low <= ports.get_unused_localhost_port() <= high


def test_expired_reservations_are_reused_last(registry_dir, small_range, monkeypatch):
    low, high = small_range
    monkeypatch.setenv("SALT_TEST_PORT_RESERVATION_TTL", "0")
    allocated = [ports.get_unused_localhost_port() for _ in range(10)]
    assert sorted(allocated) == list(range(low, high + 1))
    # The range is exhausted, but all reservations are expired and the ports
    # are not bound, so allocation keeps working.
    assert low <= ports.get_unused_localhost_port() <= high


def test_unique_across_processes(registry_dir, small_range):
    low, high = small_range
    ctx = multiprocessing.get_context("spawn")
    queue = ctx.Queue()
    procs = [
        ctx.Process(
            target=_allocate_many,
            args=(str(registry_dir), f"{low}-{high}", 2, queue),
        )
        for _ in range(5)
    ]
    for proc in procs:
        proc.start()
    results = [queue.get(timeout=60) for _ in procs]
    for proc in procs:
        proc.join(timeout=60)
    allocated = [port for result in results for port in result]
    assert len(allocated) == 10
    assert len(set(allocated)) == 10


def test_install_replaces_library_helpers():
    import pytestshellutils.utils.ports  # pylint: disable=import-outside-toplevel
    import pytestskipmarkers.utils.ports  # pylint: disable=import-outside-toplevel

    ports.install()
    assert (
        pytestshellutils.utils.ports.get_unused_localhost_port
        is ports.get_unused_localhost_port
    )
    assert (
        pytestskipmarkers.utils.ports.get_unused_localhost_port
        is ports.get_unused_localhost_port
    )


def test_port_block_is_consecutive_and_reserved(registry_dir, small_range):
    low, high = small_range
    start = ports.get_unused_localhost_port_block(3)
    block = set(range(start, start + 3))
    assert low <= start and start + 2 <= high
    # No later allocation lands inside the block.
    allocated = [ports.get_unused_localhost_port() for _ in range(7)]
    assert block.isdisjoint(allocated)
    with pytest.raises(RuntimeError, match="No free localhost port"):
        ports.get_unused_localhost_port()


def _write_registry(registry_dir, cursor, reserved_ports):
    """Reserve *reserved_ports* for this (live) process, starting at *cursor*."""
    me = psutil.Process()
    entry = [me.pid, me.create_time(), time.time()]
    registry_dir.mkdir(parents=True, exist_ok=True)
    (registry_dir / "reservations.json").write_text(
        json.dumps(
            {
                "cursor": cursor,
                "reserved": {str(port): entry for port in reserved_ports},
            }
        )
    )


def test_port_block_skips_bound_and_reserved_ports(registry_dir, small_range):
    low, _ = small_range
    _write_registry(registry_dir, low, [low + 1])
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", low + 3))
        # low+1 is reserved and low+3 is bound: the first free pair is low+4.
        assert ports.get_unused_localhost_port_block(2) == low + 4


def test_port_block_does_not_wrap_around_the_range(registry_dir, small_range):
    low, high = small_range
    # Only ``high`` and ``low`` are left: free, but not consecutive.
    _write_registry(registry_dir, high, range(low + 1, high))
    with pytest.raises(RuntimeError, match="No free localhost port"):
        ports.get_unused_localhost_port_block(2)
    assert low <= ports.get_unused_localhost_port() <= high


def test_port_block_rejects_invalid_count(registry_dir, small_range):
    with pytest.raises(ValueError):
        ports.get_unused_localhost_port_block(0)
