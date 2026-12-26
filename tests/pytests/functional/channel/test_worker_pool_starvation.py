"""
Functional tests demonstrating the value of worker pool routing.

These tests prove that without pool routing, slow ext pillar requests can
delay authentication until a worker becomes available.
With pool routing enabled, auth requests are handled in a dedicated pool
and are never blocked by slow pillar work.

Test design:
- A custom ext pillar waits for a release signal, simulating a
  slow database, vault lookup, or expensive pillar computation.
- Several minions kick off pillar refreshes concurrently, saturating every
  worker in the single-pool (no-routing) case.
- A new minion then tries to authenticate.  Without routing it must queue
  behind the blocked workers. With routing its auth request
  lands in a dedicated pool and succeeds immediately.
"""

import asyncio
import pathlib
import shutil
import textwrap
import time
from contextlib import ExitStack

import pytest
from saltfactories.utils import random_string

import salt.crypt
import salt.pillar
from tests.conftest import FIPS_TESTRUN


pytestmark = [
    pytest.mark.slow_test,
    pytest.mark.skip_on_spawning_platform(
        reason="These tests are currently broken on spawning platforms.",
    ),
]

# Verify saturation by worker PID before starting the authentication probe.
WORKER_COUNT = 5

# Time allowed for the authentication reply while pillar is blocked.
AUTH_TIMEOUT = 15


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_ext_pillar(extmods_dir: pathlib.Path):
    pillar_dir = extmods_dir / "pillar"
    pillar_dir.mkdir(parents=True, exist_ok=True)
    (pillar_dir / "slow_pillar.py").write_text(
        textwrap.dedent(
            """
            import os
            import time
            from pathlib import Path

            def ext_pillar(minion_id, pillar, **kwargs):
                gate = Path(__file__).parent / "block"
                if minion_id.startswith("sat-") and gate.exists():
                    marker = gate / str(os.getpid())
                    marker.touch()
                    deadline = time.monotonic() + 60
                    while gate.exists() and time.monotonic() < deadline:
                        time.sleep(0.1)
                return {"slow_pillar_key": "value_for_" + minion_id}
            """
        )
    )


def _minion_defaults() -> dict:
    return {
        "transport": "zeromq",
        "fips_mode": FIPS_TESTRUN,
        "encryption_algorithm": "OAEP-SHA224" if FIPS_TESTRUN else "OAEP-SHA1",
        "signing_algorithm": "PKCS1v15-SHA224" if FIPS_TESTRUN else "PKCS1v15-SHA1",
    }


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def master_without_routing(salt_factories, tmp_path):
    """
    Salt master with worker pools DISABLED (legacy single-pool behaviour).

    All requests share the same pool.
    """
    pillar_dir = tmp_path / "pillar"
    pillar_dir.mkdir(exist_ok=True)

    config_defaults = {
        "transport": "zeromq",
        "client_event_port": 0,
        "auto_accept": True,
        "sign_pub_messages": False,
        "fips_mode": FIPS_TESTRUN,
        "publish_signing_algorithm": (
            "PKCS1v15-SHA224" if FIPS_TESTRUN else "PKCS1v15-SHA1"
        ),
        # Disable pool routing — use the legacy single thread-pool
        "worker_pools_enabled": False,
        "worker_threads": WORKER_COUNT,
        # Slow ext pillar
        "ext_pillar": [{"slow_pillar": {}}],
        "pillar_roots": {"base": [str(pillar_dir)]},
    }
    return salt_factories.salt_master_daemon(
        random_string("no-routing-master-"),
        defaults=config_defaults,
    )


@pytest.fixture
def master_with_routing(salt_factories, tmp_path):
    """
    Salt master with worker pools ENABLED.

    An 'auth' pool handles ``_auth`` so authentication is never blocked by
    slow pillar work running in the 'default' pool.
    """
    pillar_dir = tmp_path / "pillar"
    pillar_dir.mkdir(exist_ok=True)

    config_defaults = {
        "transport": "zeromq",
        "client_event_port": 0,
        "auto_accept": True,
        "sign_pub_messages": False,
        "fips_mode": FIPS_TESTRUN,
        "publish_signing_algorithm": (
            "PKCS1v15-SHA224" if FIPS_TESTRUN else "PKCS1v15-SHA1"
        ),
        # Enable pool routing with a dedicated auth pool
        "worker_pools_enabled": True,
        "worker_pools": {
            "auth": {
                "worker_count": 2,
                "commands": ["_auth"],
            },
            "default": {
                "worker_count": WORKER_COUNT,
                "commands": ["*"],
            },
        },
        # Slow ext pillar (same load as the no-routing test)
        "ext_pillar": [{"slow_pillar": {}}],
        "pillar_roots": {"base": [str(pillar_dir)]},
    }
    return salt_factories.salt_master_daemon(
        random_string("with-routing-master-"),
        defaults=config_defaults,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.timeout(180, func_only=True)
@pytest.mark.async_timeout(seconds=180)
@pytest.mark.parametrize("routing", [False, True], ids=["single-pool", "auth-pool"])
async def test_auth_under_pillar_load(request, routing):
    """Check authentication while every general worker is busy with pillar."""
    fixture = "master_with_routing" if routing else "master_without_routing"
    master = request.getfixturevalue(fixture)
    extmods_dir = pathlib.Path(master.config["extension_modules"])
    _write_ext_pillar(extmods_dir)
    gate = extmods_dir / "pillar" / "block"
    with master.started(), ExitStack() as cleanup:
        master_uri = f"tcp://127.0.0.1:{master.config['ret_port']}"
        pillars = []
        for index in range(WORKER_COUNT):
            minion = master.salt_minion_daemon(
                random_string(f"sat-{index}-"), defaults=_minion_defaults()
            )
            cleanup.callback(minion.terminate)
            minion.start()
            opts = minion.config.copy()
            opts["master_uri"] = master_uri
            opts["request_channel_timeout"] = 60
            pillars.append(salt.pillar.AsyncRemotePillar(opts, {}, minion.id, "base"))

        auth_minion = master.salt_minion_daemon(
            random_string("auth-probe-"), defaults=_minion_defaults()
        )
        auth_opts = auth_minion.config.copy()
        auth_opts.update(
            master_uri=master_uri, auth_timeout=60, auth_tries=1, auth_retries=1
        )
        auth = salt.crypt.AsyncAuth(auth_opts)
        pending = None
        # Authenticate all channels before the workers are occupied.
        tasks = []
        try:
            await asyncio.gather(*(pillar.compile_pillar() for pillar in pillars))
            gate.mkdir()
            tasks = [asyncio.create_task(pillar.compile_pillar()) for pillar in pillars]
            deadline = time.monotonic() + 25
            while len(list(gate.iterdir())) < WORKER_COUNT:
                for task in tasks:
                    if task.done():
                        task.result()
                        pytest.fail("Pillar returned before the workers were released")
                assert time.monotonic() < deadline, (
                    f"Only {len(list(gate.iterdir()))} of {WORKER_COUNT} workers occupied"
                )
                await asyncio.sleep(0.1)

            # A full minion startup also needs pillar, which is deliberately
            # blocked here. Observe only the authentication request.
            pending = auth.authenticate()
            done, _ = await asyncio.wait({pending}, timeout=AUTH_TIMEOUT)
            if routing:
                assert done, "Dedicated auth pool did not answer in time"
                pending.result()
                assert auth.authenticated
            else:
                assert not done, "Auth completed while all workers were occupied"
        finally:
            if gate.exists():
                shutil.rmtree(gate)
            if pending is not None:
                await asyncio.wait_for(pending, timeout=30)
            results = await asyncio.gather(*tasks, return_exceptions=True)
            await asyncio.gather(*(pillar.aclose() for pillar in pillars))
        assert auth.authenticated
        for result in results:
            assert "slow_pillar_key" in result, result
