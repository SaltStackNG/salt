"""
Contract for external job cache returners that support the cluster topology.

:func:`salt.utils.job.store_job` passes ``cluster_path`` to the configured
job cache. Returners outside the core depend on the exact format:
``saltext-postgres`` (``postgres``, ``postgres_local_cache`` and ``pgjsonb``)
stores ``load["cluster_path"]`` in a ``cluster_path`` column and keys returns
by ``load["id"]``. Changing anything pinned here breaks those returners, so
update them together with this test. The extension has a matching test that
drives this code against a real database.
"""

import pytest

import salt.utils.job
import salt.utils.json


class _JobCache:
    """Records what ``_store_job`` passes to a job cache returner."""

    def __init__(self):
        self.returned = []
        self.saved = []

    def returner(self, load):
        self.returned.append(dict(load))

    def save_load(self, jid, load):
        self.saved.append((jid, dict(load)))

    def get_load(self, jid):
        return {}

    def prep_jid(self, nocache=False, passed_jid=None):
        return passed_jid


class _MMinion:
    def __init__(self, cache):
        self.returners = {
            f"extcache.{name}": getattr(cache, name)
            for name in ("returner", "save_load", "get_load", "prep_jid")
        }


@pytest.fixture
def cache():
    return _JobCache()


def _store(cache, cluster_path):
    opts = {
        "master_job_cache": "extcache",
        "job_cache": True,
        "ext_job_cache": "",
        "hash_type": "sha256",
    }
    load = {
        "id": "web-01",
        "jid": "20270102000000000001",
        "fun": "test.ping",
        "return": True,
        "success": True,
    }
    salt.utils.job._store_job(
        opts, load, event=None, mminion=_MMinion(cache), cluster_path=cluster_path
    )
    return load


def test_save_load_gets_cluster_path_as_list_of_str(cache):
    _store(cache, ("east", "sub1"))
    (jid, load), *_ = cache.saved
    assert jid == "20270102000000000001"
    assert load["cluster_path"] == ["east", "sub1"]
    assert isinstance(load["cluster_path"], list)
    assert load["id"] == "web-01"
    # Stored as JSON by the returners.
    assert salt.utils.json.loads(salt.utils.json.dumps(load["cluster_path"])) == [
        "east",
        "sub1",
    ]


def test_returner_gets_cluster_path_and_prefixed_id(cache):
    load = _store(cache, ("east", "sub1"))
    (ret,) = cache.returned
    assert ret["cluster_path"] == ["east", "sub1"]
    assert ret["id"] == "east/sub1/web-01"
    # The caller's load keeps the native minion id.
    assert load["id"] == "web-01"


@pytest.mark.parametrize("cluster_path", [None, (), []])
def test_no_cluster_path_leaves_the_load_unchanged(cache, cluster_path):
    _store(cache, cluster_path)
    (ret,) = cache.returned
    (_, saved), *_ = cache.saved
    assert "cluster_path" not in ret
    assert "cluster_path" not in saved
    assert ret["id"] == "web-01"
