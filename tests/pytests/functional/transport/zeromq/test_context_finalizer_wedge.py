"""
Reproducer for the pyzmq ``Context.__del__`` wedge observed on the salt-minion.

Symptom
-------
A live salt-minion, still holding an ESTABLISHED TCP session to its master on
tcp://master:4505 and :4506, stops responding to ``manage.up`` and never
executes another job. ``systemctl is-active salt-minion`` reports ``active``,
``/proc/<pid>/status`` reports ``State: S (sleeping)`` and non-zero RSS, but the
process makes ~0 syscalls/second at the kernel level (empirical baseline: a
healthy minion runs ~130 syscalls/s; a wedged minion runs ~2 syscalls/s).
The wedge lasts until the minion is restarted; a production instance ran for
30+ hours before manual intervention.

Root cause
----------
pyzmq 24+ changed ``zmq.sugar.context.Context.__del__`` from calling
thread-safe (but hang-prone) ``term()`` to calling the "less safe"
``destroy()``. ``destroy()`` iterates the context's open sockets and calls
``socket.close()`` on each. With the pyzmq default ``LINGER = -1`` and any
queued-but-undelivered message in a socket's outbound buffer,
``socket.close()`` blocks in libzmq's ``zmq_ctx_term()`` waiting for that
message to drain. When ``Context.__del__`` fires from a callback inside an
active asyncio ioloop -- exactly the case observed in production when the
minion's main ioloop ran a callback that triggered GC of a leaked context --
the loop freezes for the duration of ``zmq_ctx_term()``.

Salt-side invariant
-------------------
Both 3006.x and 3008.x pin ``pyzmq >= 27.1.0``, so the buggy finalizer path
is active in both branches. Neither branch defines ``__del__`` on any class
in ``salt/transport/zeromq.py`` (``grep '^ def __del__'`` returns nothing).
Every ``zmq.Context()`` / ``zmq.asyncio.Context()`` created inside the
transport layer must be paired with an explicit ``context.destroy(linger=0)``
(or an equivalent ``close(0)`` + ``term()`` pair) on the shutdown path -- so
that no ``Context`` reaches Python GC while still owning open sockets with
queued sends. The tests below document what breaks when that discipline
lapses.

The tests exercise Salt's bounded context finalizer both directly and
inside an asyncio callback. Explicit destruction with zero linger is
the control case. Static checks guard the transport shutdown paths.

References
----------
- pyzmq #1003 "PyZMQ polls forever on garbage collection at exit"
- pyzmq #1757 "zmq.Context as a context manager hangs if sockets are left open"
- pyzmq #1761 "Call ctx.destroy() in Context.__exit__" (24.0)
- Production incident:, mgmt-vc minion, 30+ h wedge,
  pid 2058306, salt 3008.2, pyzmq 27.1.0. Diagnosed by gdb-injecting
  ``sys._current_frames()`` -- MainThread stuck at
  ``zmq.sugar.context.__del__ -> destroy -> term -> libzmq zmq_ctx_term``.
- pyzmq 24.0 changelog:

    Using a zmq.Context as a context manager or deleting a context
    without closing it now calls zmq.Context.destroy at exit instead
    of zmq.Context.term. In almost all cases, this will turn what
    used to be a hang into a warning. However, there may be some
    cases where sockets are actively used in threads, which could
    result in a crash. To use sockets across threads, it is critical
    to properly and explicitly close your contexts and sockets, which
    will always avoid this issue.

  Our case is one of the "some cases": the fix is on the caller's side,
  in salt.
"""

from __future__ import annotations

import asyncio
import gc
import inspect
import sys
import threading
import time
import weakref

import pytest
import zmq

import salt.transport.zeromq

pytestmark = [
    pytest.mark.slow_test,
    pytest.mark.skipif(
        sys.platform != "linux",
        reason="Timing-sensitive; run only on Linux where GC/finalizer "
        "scheduling is deterministic enough for the wedge threshold.",
    ),
]

# If a "should-be-instant" operation takes longer than this, the wedge
# has reproduced. In production the wedge was effectively infinite.
WEDGE_TIMEOUT_S = 4.0

# Port 1 (tcpmux) is virtually never listening on any modern host. ZMQ's
# ``connect()`` succeeds asynchronously, and ``send()`` queues into the
# socket's outbound buffer with no peer to receive it -- the exact state
# that makes ``socket.close()`` block on LINGER.
DEAD_MASTER_URI = "tcp://127.0.0.1:1"


def _finalize_with_queued_send():
    """Drop a context owner with a queued send and no explicit close."""

    class Owner:
        pass

    owner = Owner()
    ctx = zmq.Context()
    sock = ctx.socket(zmq.REQ)
    # -1 is pyzmq's default; explicit here for the reader. With LINGER=0
    # the wedge disappears -- that is exactly the fix pattern the salt
    # transport must apply.
    sock.setsockopt(zmq.LINGER, -1)
    sock.connect(DEAD_MASTER_URI)
    sock.send(b"queued-but-never-delivered", flags=zmq.NOBLOCK)
    weakref.finalize(owner, salt.transport.zeromq._finalize_zmq_context, ctx)
    del owner
    assert ctx.closed
    assert sock.closed


def _run_bounded(thunk, timeout_s: float):
    """Run ``thunk`` in a daemon thread and return ``(completed, elapsed)``.

    ``completed`` is True if the thread finished within ``timeout_s``, False
    if it was still running when we gave up. ``elapsed`` is the wall-clock
    time for the completed run, or ``timeout_s`` when we timed out.

    We must not join the thread on timeout -- the thread is blocked in a
    C-level ``zmq_ctx_term()`` and cannot respond to Python-level signals
    or exceptions. The daemon flag ensures it dies with the interpreter,
    so the wedge does not leak between tests. (The daemon thread does
    hold the zmq context resources until then; each test picks a fresh
    port and its own context, so cross-test interference is negligible.)
    """
    done = threading.Event()
    started_at = None
    errors = []

    def _worker():
        nonlocal started_at
        started_at = time.monotonic()
        try:
            thunk()
            gc.collect()
        except Exception as exc:  # pylint: disable=broad-except
            # Re-raised in the calling thread below
            errors.append(exc)
        finally:
            done.set()

    t = threading.Thread(target=_worker, daemon=True, name="wedge-probe")
    t.start()
    finished = done.wait(timeout_s)
    if errors:
        raise errors[0]
    if finished:
        return True, time.monotonic() - started_at
    return False, timeout_s


# ---------------------------------------------------------------------------
# 1) Salt finalization with a queued send.
# ---------------------------------------------------------------------------


@pytest.mark.timeout(int(WEDGE_TIMEOUT_S * 3))
def test_salt_context_finalizer_completes_with_queued_send():
    completed, elapsed = _run_bounded(_finalize_with_queued_send, WEDGE_TIMEOUT_S)
    assert completed, f"Salt context finalizer blocked for {elapsed:.1f}s"


def _build_ioloop_probe(leak_fn):
    """Return an ``async def`` probe coroutine that runs a heartbeat
    canary, schedules a plain callback which calls ``leak_fn()`` +
    ``gc.collect()``, and records baseline/final tick counts into a
    shared ``heartbeat`` dict.

    The probe is designed to run inside a daemon thread wrapped around
    ``asyncio.run(...)``. When the callback wedges the loop, the probe
    never returns -- but the shared ``heartbeat`` still carries the last
    tick count observed before the freeze, which the main thread reads
    to distinguish "loop frozen inside wedge" from "loop never started".
    """
    heartbeat = {"ticks": 0, "baseline": None, "final": None}

    async def _canary():
        while True:
            heartbeat["ticks"] += 1
            await asyncio.sleep(0.05)

    async def _probe():
        canary_task = asyncio.create_task(_canary())
        try:
            await asyncio.sleep(0.2)  # warm up the canary
            heartbeat["baseline"] = heartbeat["ticks"]

            callback_done = asyncio.Event()

            def _cb():
                try:
                    leak_fn()
                    gc.collect()
                except Exception as exc:  # pylint: disable=broad-except
                    # Re-raised by the probe coroutine below
                    heartbeat["error"] = exc
                finally:
                    callback_done.set()

            # Plain synchronous callback -- exactly the shape the salt-
            # minion's main ioloop was executing when the bug fired in
            # production.
            asyncio.get_running_loop().call_soon(_cb)
            await callback_done.wait()
            if "error" in heartbeat:
                raise heartbeat["error"]
            heartbeat["baseline"] = heartbeat["ticks"]

            # 1 second observation window. Healthy loop = ~20 ticks;
            # wedged loop = 0 ticks (the sleep itself cannot fire
            # because the loop is frozen inside zmq_ctx_term()).
            await asyncio.sleep(1.0)
            heartbeat["final"] = heartbeat["ticks"]
        finally:
            canary_task.cancel()
            try:
                await canary_task
            except asyncio.CancelledError:
                pass

    return _probe, heartbeat


@pytest.mark.timeout(int(WEDGE_TIMEOUT_S * 4))
def test_salt_context_finalizer_keeps_ioloop_responsive():
    probe, heartbeat = _build_ioloop_probe(_finalize_with_queued_send)
    completed, elapsed = _run_bounded(lambda: asyncio.run(probe()), WEDGE_TIMEOUT_S * 2)
    assert completed, f"Loop blocked for {elapsed:.1f}s: {heartbeat!r}"
    assert heartbeat["final"] - heartbeat["baseline"] > 10


# ---------------------------------------------------------------------------
# 3) The fix pattern: explicit context.destroy(linger=0) before drop.
# ---------------------------------------------------------------------------


def _leak_but_destroy_linger_zero() -> None:
    """Same allocation as ``_finalize_with_queued_send``, but with
    the fix applied: ``ctx.destroy(linger=0)`` before drop, which discards
    undelivered messages and terminates the context synchronously. This
    is the pattern every ``zmq.Context()`` / ``zmq.asyncio.Context()``
    allocation inside ``salt/transport/zeromq.py`` should follow.
    """
    ctx = zmq.Context()
    sock = ctx.socket(zmq.REQ)
    sock.connect(DEAD_MASTER_URI)
    sock.send(b"queued-but-never-delivered", flags=zmq.NOBLOCK)
    # THE FIX:
    ctx.destroy(linger=0)


@pytest.mark.timeout(int(WEDGE_TIMEOUT_S * 4))
def test_explicit_destroy_linger_zero_prevents_ioloop_freeze():
    """With ``context.destroy(linger=0)`` called before the context ref
    drops, the ioloop keeps running smoothly through the same callback
    that wedges the loop in the previous test. Documents the fix pattern
    salt-transport must adopt at every ``zmq.Context()`` /
    ``zmq.asyncio.Context()`` allocation site.
    """
    probe, heartbeat = _build_ioloop_probe(_leak_but_destroy_linger_zero)
    done = threading.Event()

    def _run_probe():
        try:
            asyncio.run(probe())
        finally:
            done.set()

    threading.Thread(target=_run_probe, daemon=True, name="fix-ioloop").start()

    assert done.wait(WEDGE_TIMEOUT_S * 2), (
        f"probe did not complete within {WEDGE_TIMEOUT_S * 2}s -- the "
        f"destroy(linger=0) fix does not prevent the wedge, or something "
        f"else is slowing the test host. heartbeat={heartbeat!r}"
    )
    assert (
        heartbeat["final"] is not None
    ), f"probe returned but never set 'final' (heartbeat={heartbeat!r})"
    ticks_after = heartbeat["final"] - heartbeat["baseline"]
    assert ticks_after > 10, (
        f"asyncio loop advanced only {ticks_after} ticks after the "
        f"``destroy(linger=0)`` callback -- either the fix is incomplete "
        f"or the loop is being slowed by something else in this test env."
    )


# ---------------------------------------------------------------------------
# 4) Static regression guard: no __del__ on salt.transport.zeromq classes.
# ---------------------------------------------------------------------------


def test_salt_zeromq_transport_defines_no_dunder_del():
    """Salt removed all ``__del__`` methods from ``salt/transport/zeromq.py``
    intentionally; GC ordering during interpreter shutdown and inside
    active ioloops makes finalizers on transport objects unsafe. If a
    future change reintroduces ``__del__`` on any class in this module,
    revert it and use explicit ``close()`` + ``context.destroy(linger=0)``
    on the shutdown path instead. Reintroducing ``__del__`` was the
    ancestor of prior leaked-socketpair storms (see PR history around
    #68637 and the pyzmq >= 24 finalizer audit).
    """
    offenders = []
    for name, obj in inspect.getmembers(salt.transport.zeromq, inspect.isclass):
        if obj.__module__ != salt.transport.zeromq.__name__:
            continue
        if "__del__" in obj.__dict__:
            offenders.append(name)
    assert not offenders, (
        f"salt.transport.zeromq classes reintroduced __del__: {offenders}. "
        f"This was intentionally removed (see the pyzmq >= 24 finalizer audit). Use "
        f"explicit close() + context.destroy(linger=<positive>) instead."
    )


# ---------------------------------------------------------------------------
# 5) Source regression guard: every Context termination in salt/transport/
#    zeromq.py uses a bounded ``destroy(linger=N)`` rather than a naked
#    ``.term()`` call.
# ---------------------------------------------------------------------------


def test_salt_zeromq_terminates_contexts_with_bounded_linger():
    """``Context.term()`` has no timeout parameter -- it blocks in
    ``zmq_ctx_term()`` until all sockets have drained (respecting each
    socket's own LINGER).  A single misconfigured socket with LINGER=-1
    can wedge the caller indefinitely; when the caller is the salt-
    minion or salt-master event loop, "indefinitely" means until the
    daemon is restarted.

    Every ``context.term()`` call in ``salt/transport/zeromq.py`` that
    runs from the shutdown path of a long-lived transport object must
    be a bounded ``context.destroy(linger=<positive>)`` call instead --
    so that libzmq's cleanup cannot outrun any human's patience.

    This test fails on a base 3008.x tree (where
    ``AsyncReqMessageClient._close_zmq_only`` still calls
    ``self.context.term()`` and ``RequestServer.close`` has a
    stubbed-out ``pass  # ... self.context.term()``) and passes once
    those two sites have been switched to ``destroy(linger=N)``.
    """
    import re
    from pathlib import Path

    src = Path(salt.transport.zeromq.__file__).read_text(encoding="utf-8")

    # Bare ``self.context.term()`` / ``ctx.term()`` calls on lines that
    # do not appear inside a ``destroy(...)`` invocation.  We allow
    # ``ctx.term()`` inside forked-worker cleanup where the entire
    # process is about to exit and the local ``context`` variable has
    # no sockets left open (the sockets are all explicitly closed
    # first) -- those show up as ``context.term()`` on their own line
    # with the local name ``context``.
    #
    # The two sites this guard exists for -- both introduced by the
    # pyzmq >= 24 finalizer audit -- are:
    #   ``self.context.term()`` in AsyncReqMessageClient._close_zmq_only
    #   ``pass  # pass # self.context.term()`` in RequestServer.close
    self_term_pat = re.compile(r"^\s*self\.(context|ctx)\.term\(\)\s*$", re.M)
    stub_pat = re.compile(r"^\s*pass\s*#.*self\.(context|ctx)\.term\(\)", re.M)

    offenders = []
    for m in self_term_pat.finditer(src):
        # Compute 1-indexed line number for a friendly failure message.
        line_no = src.count("\n", 0, m.start()) + 1
        offenders.append(f"{line_no}: {m.group(0).strip()!r}")
    for m in stub_pat.finditer(src):
        line_no = src.count("\n", 0, m.start()) + 1
        offenders.append(
            f"{line_no}: {m.group(0).strip()!r} (stub, never actually terminates)"
        )

    assert not offenders, (
        "salt.transport.zeromq has ``self.context.term()`` (or stubbed-out "
        "equivalent) on long-lived-object shutdown paths. Switch each to "
        "``self.context.destroy(linger=<positive>)`` so libzmq cleanup is "
        "bounded instead of open-ended:\n  " + "\n  ".join(offenders)
    )
