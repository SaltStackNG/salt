import json

import pytest

from salt.returners import postgres
from tests.support.mock import patch


def test_returner_with_bytes():
    ret = {
        "success": True,
        "return": b"bytes",
        "retcode": 0,
        "jid": "20221101172203459989",
        "fun": "file.read",
        "fun_args": ["/fake/path", {"binary": True}],
        "id": "minion-1",
    }
    with patch.object(postgres, "_get_serv"):
        try:
            postgres.returner(ret)
        except TypeError:
            pytest.fail("Data not decoded properly")


def test_save_load_with_bytes():
    load = {
        "return": b"bytes",
        "jid": "20221101172203459989",
    }
    decoded_load = {
        "return": "bytes",
        "jid": "20221101172203459989",
    }
    with patch.object(postgres, "_get_serv"):
        try:
            postgres.save_load(load["jid"], load)
        except TypeError:
            pytest.fail("Data not decoded properly")


def test_returner_strips_cluster_path_without_column():
    """On a pre-migration schema (no ``cluster_path`` column) the
    cluster_path must not leak into ``full_ret``."""
    ret = {
        "success": True,
        "return": True,
        "retcode": 0,
        "jid": "20261225000000000001",
        "fun": "test.ping",
        "id": "minion-1",
        "cluster_path": ["east"],
    }
    with patch.object(postgres, "_get_serv") as serv, patch.object(
        postgres, "_has_cluster_path_column", return_value=False
    ):
        postgres.returner(ret)
    cur = serv.return_value.__enter__.return_value
    sql, params = cur.execute.call_args.args
    assert "cluster_path" not in sql
    full_ret = json.loads(params[5])
    assert full_ret["id"] == "minion-1"
    assert "cluster_path" not in full_ret
