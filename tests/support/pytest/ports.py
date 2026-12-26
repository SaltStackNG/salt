"""
    tests.support.pytest.ports
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    Collision-free localhost port allocation for the test suite.

    The stock ``get_unused_localhost_port()`` helpers (``pytestshellutils`` and
    ``pytestskipmarkers``, the latter used by ``saltfactories``) bind to port 0,
    close the socket and return the port. That has two problems when many test
    processes run at once (pytest-xdist workers, several pytest sessions):

    * The kernel hands out port 0 binds from the *ephemeral* range, the same
      range used for the source port of every outgoing TCP connection on the
      host. Between "port picked" and "daemon binds it" any outgoing
      connection, from any process, may take it.
    * The "already handed out" cache is per process, so two processes can be
      given the same port and the second daemon fails with ``EADDRINUSE``.

    This module hands out ports from a range *below* the ephemeral range and
    records every port it hands out in a registry shared by all test processes
    of the current user (guarded by a file lock). A port is only handed out if
    it is not reserved by a live process and can actually be bound.

    Environment variables:

    ``SALT_TEST_PORT_RANGE``
        ``<low>-<high>`` (inclusive) to override the port range.
    ``SALT_TEST_PORT_REGISTRY_DIR``
        Directory holding the shared registry. Defaults to a per-user
        directory in the system temporary directory.
    ``SALT_TEST_PORT_RESERVATION_TTL``
        Seconds a reservation is kept while its owner is alive. Defaults to
        1800. Expired reservations are only reused if the port can be bound.
"""

import contextlib
import getpass
import json
import logging
import os
import pathlib
import socket
import sys
import tempfile
import time

import filelock
import psutil

log = logging.getLogger(__name__)

DEFAULT_LOW_PORT = 20000
# Lowest ephemeral port on Linux by default; macOS and Windows start at 49152.
DEFAULT_EPHEMERAL_LOW_PORT = 32768
DEFAULT_RESERVATION_TTL = 1800
LOCK_TIMEOUT = 60

_installed = False


def _ephemeral_low_port():
    if sys.platform.startswith("linux"):
        try:
            with open(
                "/proc/sys/net/ipv4/ip_local_port_range", encoding="utf-8"
            ) as rfh:
                return int(rfh.read().split()[0])
        except (OSError, ValueError, IndexError):
            pass
    elif sys.platform in ("darwin", "win32"):
        return 49152
    return DEFAULT_EPHEMERAL_LOW_PORT


def port_range():
    """
    Return the inclusive ``(low, high)`` range ports are allocated from.
    """
    override = os.environ.get("SALT_TEST_PORT_RANGE")
    if override:
        try:
            low, high = (int(part) for part in override.split("-", 1))
        except ValueError:
            raise ValueError(
                f"SALT_TEST_PORT_RANGE must look like '<low>-<high>', got {override!r}"
            ) from None
    else:
        low = DEFAULT_LOW_PORT
        high = _ephemeral_low_port() - 1
    if not 1024 <= low < high <= 65535:
        raise ValueError(f"Invalid test port range {low}-{high}")
    return low, high


def _registry_dir():
    override = os.environ.get("SALT_TEST_PORT_REGISTRY_DIR")
    if override:
        return pathlib.Path(override)
    try:
        user = getpass.getuser()
    except Exception:  # pylint: disable=broad-except
        user = str(os.getpid())
    return pathlib.Path(tempfile.gettempdir()) / f"salt-test-ports-{user}"


def _reservation_ttl():
    try:
        return int(
            os.environ.get("SALT_TEST_PORT_RESERVATION_TTL", DEFAULT_RESERVATION_TTL)
        )
    except ValueError:
        return DEFAULT_RESERVATION_TTL


def _can_bind(port):
    with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _load(registry_file):
    try:
        data = json.loads(registry_file.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("reserved"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"cursor": None, "reserved": {}}


def _save(registry_file, data):
    tmp_file = registry_file.with_name(f"{registry_file.name}.{os.getpid()}.tmp")
    tmp_file.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp_file, registry_file)


def _owner_alive(pid, create_time):
    try:
        return psutil.Process(pid).create_time() == create_time
    except (psutil.Error, ValueError):
        return False


def get_unused_localhost_port(use_cache=False):  # pylint: disable=unused-argument
    """
    Return a localhost TCP port that no other test process has been given.

    Drop-in replacement for ``pytestshellutils.utils.ports`` and
    ``pytestskipmarkers.utils.ports`` ``get_unused_localhost_port``. Every
    port is unique across all test processes, so ``use_cache`` is implied.
    """
    low, high = port_range()
    size = high - low + 1
    registry = _registry_dir()
    registry.mkdir(parents=True, exist_ok=True)
    registry_file = registry / "reservations.json"
    lock = filelock.FileLock(str(registry / "reservations.lock"), timeout=LOCK_TIMEOUT)

    me = psutil.Process()
    now = time.time()
    ttl = _reservation_ttl()

    with lock:
        data = _load(registry_file)
        reserved = data["reserved"]
        owners = {}
        # Drop reservations of processes that are gone. The create time guards
        # against PID reuse.
        for port, entry in list(reserved.items()):
            try:
                pid, create_time, reserved_at = entry
            except (TypeError, ValueError):
                del reserved[port]
                continue
            key = (pid, create_time)
            if key not in owners:
                owners[key] = _owner_alive(pid, create_time)
            if not owners[key]:
                del reserved[port]

        cursor = data.get("cursor")
        if not isinstance(cursor, int) or not low <= cursor <= high:
            # Start at a different spot per process so that the first
            # allocations do not all probe the same ports.
            cursor = low + (os.getpid() % size)

        def _pick(accept_expired):
            for offset in range(size):
                port = low + (cursor - low + offset) % size
                entry = reserved.get(str(port))
                if entry is not None:
                    if not accept_expired or now - entry[2] < ttl:
                        continue
                if _can_bind(port):
                    return port
            return None

        # Prefer never-handed-out ports; only fall back to reservations whose
        # TTL expired (their daemons are usually long gone; the bind check
        # protects the ones still listening).
        port = _pick(accept_expired=False)
        if port is None:
            port = _pick(accept_expired=True)
        if port is None:
            raise RuntimeError(
                f"No free localhost port left in the test port range {low}-{high}"
            )

        reserved[str(port)] = [me.pid, me.create_time(), now]
        data["cursor"] = low + (port - low + 1) % size
        _save(registry_file, data)

    log.debug("Allocated test port %s", port)
    return port


def install():
    """
    Replace the port helpers used by the test suite and saltfactories.

    Must run before modules doing ``from ... import get_unused_localhost_port``
    are imported; modules doing ``ports.get_unused_localhost_port()`` pick the
    replacement up at call time.
    """
    global _installed  # pylint: disable=global-statement
    if _installed:
        return
    # pylint: disable=import-outside-toplevel
    import pytestshellutils.utils.ports
    import pytestskipmarkers.utils.ports

    # pylint: enable=import-outside-toplevel

    pytestshellutils.utils.ports.get_unused_localhost_port = get_unused_localhost_port
    pytestskipmarkers.utils.ports.get_unused_localhost_port = get_unused_localhost_port
    _installed = True
