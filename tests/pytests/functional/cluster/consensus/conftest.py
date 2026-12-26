"""
Shared fixtures for functional consensus/raft tests.

These tests run entirely in-process: real ``Node`` objects, real asyncio,
real ``salt.utils.event`` framing — but with mock pushers instead of live TCP
connections to other masters.
"""

import asyncio
import collections
import logging
import os
import random
import zlib

import pytest

from salt.cluster.consensus import rpc
from salt.cluster.consensus.peer import RaftDispatcher, SaltPeer
from salt.cluster.consensus.raft import ManualTimeoutScheduler, Node
from salt.cluster.consensus.raft.node import NodeState

log = logging.getLogger(__name__)


@pytest.fixture(autouse=True)
def _deterministic_raft_timeouts(request):
    """
    Seed the RNG behind Raft's randomised election/beacon timeouts per test,
    so a failure caused by an unlucky timeout combination reproduces.

    Set ``SALT_RAFT_TEST_SEED`` to explore other timeout combinations, e.g.
    when stress testing the suite in a loop.
    """
    state = random.getstate()
    extra = int(os.environ.get("SALT_RAFT_TEST_SEED", "0"))
    random.seed(zlib.crc32(request.node.nodeid.encode()) ^ extra)
    try:
        yield
    finally:
        random.setstate(state)


# ---------------------------------------------------------------------------
# Virtual time
# ---------------------------------------------------------------------------


class VirtualClock:
    """
    One virtual clock shared by every node of an in-process cluster.

    Giving each node its own ``ManualTimeoutScheduler`` and advancing each of
    them to *its own* next timeout makes every node fire an event on every
    tick, whatever the relative deadlines are. Randomised election timeouts
    then stop mattering: all nodes time out "together", split the vote and
    the cluster can fail to elect a leader. With a shared clock only the
    globally earliest deadline(s) fire per tick, like on a real cluster.
    """

    def __init__(self):
        self.time = 0.0

    def scheduler(self):
        return SharedClockScheduler(self)

    def tick(self, schedulers):
        """
        Advance the clock to the earliest pending deadline of *schedulers*
        and fire every callback that is due. Returns ``False`` if nothing is
        scheduled.
        """
        schedulers = list(schedulers)
        deadlines = [t for sched in schedulers for t in sched.timeouts]
        if not deadlines:
            return False
        self.time = max(self.time, min(deadlines))
        for sched in schedulers:
            sched.process_timeouts()
        return True


class SharedClockScheduler(ManualTimeoutScheduler):
    """
    ``ManualTimeoutScheduler`` whose ``time`` is a shared ``VirtualClock``.

    ``Node.get_now()`` reads ``scheduler.time``, so all nodes also agree on
    "now" (leases, last-contact bookkeeping). Assigning ``time`` moves the
    shared clock forward only; time never goes backwards.
    """

    def __init__(self, clock):
        self._clock = clock
        super().__init__()

    @property
    def time(self):
        return self._clock.time

    @time.setter
    def time(self, value):
        self._clock.time = max(self._clock.time, value)


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------


class FakePusher:
    """
    Captures every ``publish(raw)`` call and can replay those bytes
    directly into the destination dispatcher — simulating the TCP hop.

    Exposes ``pull_host`` so ``build_peer_pushers`` (which keys by
    ``pusher.pull_host`` to tolerate ``opts["cluster_peers"]`` drift)
    can treat a FakePusher the same way it treats a real
    ``PublishServer``.
    """

    def __init__(self, pull_host=None):
        self.sent = collections.deque()
        self.pull_host = pull_host

    async def publish(self, raw):
        self.sent.append(raw)


class ClusterNode:
    """
    One participant in an in-process Raft cluster.

    Holds:
      • a real ``Node`` (Raft state machine)
      • one ``FakePusher`` per peer (keyed by peer node-id)
      • a ``RaftDispatcher`` wired to those pushers
      • a ``ManualTimeoutScheduler`` (tick-driven, no wall-clock dependency)
    """

    def __init__(self, node_id, peer_ids, clock=None):
        self.node_id = node_id
        self.peer_ids = peer_ids
        self.clock = clock if clock is not None else VirtualClock()
        self.scheduler = self.clock.scheduler()
        self.node = Node(node_id)
        self.node.register_schedule_timeout(self.scheduler.schedule)
        # one outbound pusher per peer; pull_host matches the peer id so
        # production code paths that key by ``pusher.pull_host`` work.
        self.pushers_out = {pid: FakePusher(pull_host=pid) for pid in peer_ids}
        # dispatcher reads inbound RPCs and sends replies via pushers_out
        self.dispatcher = RaftDispatcher(self.node, node_id, self.pushers_out)

    def make_salt_peers(self):
        """Return ``SaltPeer`` objects this node should use."""
        return [
            SaltPeer(pid, self.pushers_out[pid], self.node_id) for pid in self.peer_ids
        ]


def _build_cluster(node_ids):
    """
    Build a fully-connected in-process cluster.

    Returns a dict ``{node_id: ClusterNode}``.
    """
    peer_map = {nid: [other for other in node_ids if other != nid] for nid in node_ids}
    clock = VirtualClock()
    members = {nid: ClusterNode(nid, peer_map[nid], clock=clock) for nid in node_ids}

    # Wire SaltPeer instances into each Node
    for nid, cn in members.items():
        cn.node.peers = cn.make_salt_peers()

    return members


async def _flush_tasks():
    """Yield control so that any pending asyncio tasks (from SaltPeer._fire) run."""
    await asyncio.sleep(0)
    await asyncio.sleep(0)


async def _deliver_all(members, rounds=8):
    """
    Drain outbound pushers: flush pending tasks, then for each byte sitting in
    a pusher destined for node B run it through B's dispatcher.  Repeat.
    """
    for _ in range(rounds):
        await _flush_tasks()
        delivered = False
        for src_id, cn in list(members.items()):
            for dst_id, pusher in list(cn.pushers_out.items()):
                if dst_id not in members:
                    continue
                while pusher.sent:
                    raw = pusher.sent.popleft()
                    try:
                        tag, s, rid, group, payload = rpc.unpack(raw)
                        await members[dst_id].dispatcher.dispatch(
                            tag, s, rid, payload, raft_group_id=group
                        )
                        delivered = True
                    except Exception:  # pylint: disable=broad-except
                        log.warning(
                            "Delivering a raft message %s -> %s failed",
                            src_id,
                            dst_id,
                            exc_info=True,
                        )
        if not delivered:
            break


def _tick_all(members, advance=True):
    """
    Advance the shared clock to the earliest pending deadline of *members*
    and fire the callbacks that are due.
    """
    if not members:
        return
    if advance:
        next(iter(members.values())).clock.tick(cn.scheduler for cn in members.values())
    else:
        for cn in members.values():
            cn.scheduler.process_timeouts()


async def _run_for(members, duration, rounds=8):
    """
    Drive the shared clock for *duration* virtual seconds, delivering messages
    after every tick.
    """
    clock = next(iter(members.values())).clock
    deadline = clock.time + duration
    while clock.time < deadline:
        if not clock.tick(cn.scheduler for cn in members.values()):
            break
        await _deliver_all(members, rounds=rounds)


# Virtual seconds an election may take before a test gives up. Election
# timeouts are 150-300ms, so this allows for dozens of split-vote retries.
ELECTION_TIMEOUT = 10.0


async def _elect(members, timeout=ELECTION_TIMEOUT):
    """
    Drive the shared clock and deliver messages until exactly one leader
    emerges. Returns the leader's ``ClusterNode``.
    """
    clock = next(iter(members.values())).clock
    deadline = clock.time + timeout
    while clock.time < deadline:
        if not clock.tick(cn.scheduler for cn in members.values()):
            break
        await _deliver_all(members, rounds=4)
        leaders = [
            cn for cn in members.values() if str(cn.node.state) == NodeState.LEADER
        ]
        if len(leaders) == 1:
            return leaders[0]
    raise AssertionError(
        f"No leader after {timeout}s of virtual time. States: "
        + str({nid: str(cn.node.state) for nid, cn in members.items()})
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def three_node_ids():
    return ["master-1", "master-2", "master-3"]


@pytest.fixture
def cluster(three_node_ids):
    """Three-node in-process cluster, nodes started as followers."""
    members = _build_cluster(three_node_ids)
    for cn in members.values():
        cn.node.become_follower()
        # Expire last_followed so the first timeout fires an election immediately
        cn.node.last_followed = cn.node.get_now() - 10
    return members
