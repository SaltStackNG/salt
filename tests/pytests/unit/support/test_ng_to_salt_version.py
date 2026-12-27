"""
Unit tests for :py:func:`tests.support.pkg.ng_to_salt_version`.
"""

import pytest

import salt.version
from tests.support.pkg import ng_to_salt_version


@pytest.mark.parametrize(
    ("ng_version", "expected"),
    [
        ("4009.0.0", "3009.0"),
        ("4009.0.1", "3009.0"),
        ("4008.8.2", "3008.8"),
        ("4010.1.0", "3010.1"),
        ("4009.0.0rc1", "3009.0rc1"),
        ("4009.0.0+12.gabcdef0", "3009.0+12.gabcdef0"),
        ("4009.0.0rc1+0na.gabcdef0", "3009.0rc1+0na.gabcdef0"),
        # Not SaltStack NG versions, left untouched
        ("3009.0", "3009.0"),
        ("3008.1-1", "3008.1-1"),
        ("3008.0rc1", "3008.0rc1"),
        ("", ""),
    ],
)
def test_ng_to_salt_version(ng_version, expected):
    assert ng_to_salt_version(ng_version) == expected


@pytest.mark.parametrize(
    "salt_version", ["3008.8", "3009.0", "3009.0rc1", "3009.0+12.gabcdef0"]
)
def test_ng_to_salt_version_roundtrip(salt_version):
    """
    The package version built by tools/changelog.py maps back to the
    version ``salt --version`` reports.
    """
    upstream = salt.version.SaltStackVersion.parse(salt_version)
    for revision in (0, 1, 5):
        ng_version = salt.version.ng_version_string(upstream, revision)
        assert ng_to_salt_version(ng_version) == salt_version
