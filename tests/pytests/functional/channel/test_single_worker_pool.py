import pytest
from saltfactories.utils import random_string

from tests.conftest import FIPS_TESTRUN


@pytest.mark.slow_test
def test_minion_authenticates_without_worker_pools(salt_factories):
    """The legacy worker queue must receive requests on its unsuffixed socket."""
    master = salt_factories.salt_master_daemon(
        random_string("single-pool-"),
        overrides={
            "transport": "zeromq",
            "worker_pools_enabled": False,
            "client_event_port": 0,
            "auto_accept": True,
            "fips_mode": FIPS_TESTRUN,
            "publish_signing_algorithm": (
                "PKCS1v15-SHA224" if FIPS_TESTRUN else "PKCS1v15-SHA1"
            ),
        },
    )
    minion = master.salt_minion_daemon(
        random_string("single-pool-minion-"),
        overrides={
            "fips_mode": FIPS_TESTRUN,
            "encryption_algorithm": "OAEP-SHA224" if FIPS_TESTRUN else "OAEP-SHA1",
            "signing_algorithm": "PKCS1v15-SHA224" if FIPS_TESTRUN else "PKCS1v15-SHA1",
        },
    )
    with master.started(), minion.started(start_timeout=25, max_start_attempts=1):
        result = master.salt_cli().run("test.ping", minion_tgt=minion.id)
        assert result.returncode == 0, result
        assert result.data is True
