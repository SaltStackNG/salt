import os
import pathlib
import shutil

import pytest

import salt.version
from tests.support.helpers import VirtualEnv
from tests.support.runtests import RUNTIME_VARS


@pytest.fixture(scope="package")
def setup_tests_path(tmp_path_factory):
    if os.environ.get("CI_RUN", "0") == "0":
        directory = tmp_path_factory.mktemp("setup-tests")
    else:
        # Under CI, on some platforms, Arch, Fedora 33, FreeBSD 12, we run out of disk space on /tmp
        # Use a subdirectory in the current user's home directory
        directory = pathlib.Path.home() / "setup-tests"
    directory.mkdir(parents=True, exist_ok=True)
    try:
        yield directory
    finally:
        shutil.rmtree(str(directory), ignore_errors=True)


@pytest.fixture
def virtualenv(setup_tests_path, pip_temp_dir):
    venv_dir = setup_tests_path / ".venv"
    pip_req = "pip>=22.3"
    setuptools_req = "setuptools>=64.0"
    venv_env = {"TMPDIR": str(pip_temp_dir)}
    try:
        yield VirtualEnv(
            venv_dir=venv_dir,
            env=venv_env,
            pip_requirement=pip_req,
            setuptools_requirement=setuptools_req,
        )
    finally:
        shutil.rmtree(str(venv_dir), ignore_errors=True)


@pytest.fixture
def cache_dir(setup_tests_path):
    _cache_dir = setup_tests_path / ".cache"
    _cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        yield _cache_dir
    finally:
        shutil.rmtree(str(_cache_dir), ignore_errors=True)


@pytest.fixture(scope="package")
def pip_temp_dir(setup_tests_path):
    temp_dir_path = setup_tests_path / "temp-dir"
    temp_dir_path.mkdir()
    return temp_dir_path


_SRC_COPY_IGNORE_ANYWHERE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".coverage.*",
    ".nox",
    ".venvs",
    ".tools-venvs",
    "artifacts",
    ".git",
    ".pytest_cache",
    ".mypy_cache",
)
# Build outputs and local virtualenvs are only skipped at the top level of the
# checkout, so source directories that happen to share these names are kept.
_SRC_COPY_IGNORE_TOP_LEVEL = shutil.ignore_patterns(
    "build",
    "dist",
    "*.egg-info",
    "venv*",
    ".venv*",
)


@pytest.fixture(scope="package")
def src_dir(setup_tests_path):
    """
    A private copy of the source tree.

    The tests in this package run ``setup.py clean/sdist/bdist_*/install``
    with the source tree as the working directory. Those commands write to
    ``build/``, ``dist/``, ``salt.egg-info/`` and ``salt-<version>/`` inside
    it, so running them against the real checkout races with any other test
    process doing the same (e.g. other pytest-xdist workers) and leaves build
    artifacts in the checkout. ``setup_tests_path`` is unique per test
    process, so every process gets its own copy.
    """
    code_dir = pathlib.Path(RUNTIME_VARS.CODE_DIR)
    _src_dir = setup_tests_path / "src"

    def _ignore(directory, names):
        ignored = set(_SRC_COPY_IGNORE_ANYWHERE(directory, names))
        if pathlib.Path(directory) == code_dir:
            ignored.update(_SRC_COPY_IGNORE_TOP_LEVEL(directory, names))
        return ignored

    shutil.copytree(
        str(code_dir),
        str(_src_dir),
        ignore=_ignore,
        ignore_dangling_symlinks=True,
    )

    # Without .git the copy cannot derive the full version (e.g.
    # "3009.0+0na.88ce22a" would become "3009.0"). Pin the version of the
    # original checkout the same way release tarballs do, so the packages
    # built from the copy carry exactly the same version.
    version_file = _src_dir / "salt" / "_version.txt"
    if not version_file.exists():
        version_file.write_text(salt.version.__version__, encoding="utf-8")
    return str(_src_dir)
