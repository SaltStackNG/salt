"""
Tests for tools/utils/images.py, the SaltStack NG container images catalog
(pkg/images/images.yml) used by ``tools images`` and the Docker Image workflow.
"""

import importlib.util
import pathlib

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
MODULE_PATH = REPO_ROOT / "tools" / "utils" / "images.py"

# Loaded by path: importing ``tools.utils`` pulls in ptscripts, which is not
# part of the test environment.
_spec = importlib.util.spec_from_file_location("images_catalog", MODULE_PATH)
images = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(images)

OSES = [
    "almalinux-9",
    "amazonlinux-2023",
    "centos-stream-9",
    "debian-12",
    "debian-13",
    "opensuse-leap-16",
    "rockylinux-9",
    "ubuntu-2204",
    "ubuntu-2404",
    "ubuntu-2604",
]


@pytest.fixture
def catalog():
    return images.load_catalog()


def test_catalog_lists_the_supported_images(catalog):
    assert list(catalog["os"]) == OSES
    assert list(catalog["archs"]) == ["x86_64", "arm64"]
    assert catalog["default_os"] == "debian-13"
    assert catalog["image"] == "ghcr.io/saltstackng/salt"


def test_arch_names_match_the_onedir_artifacts(catalog):
    # build-salt-onedir.yml names the tarballs ...-onedir-linux-<arch>.tar.xz
    assert catalog["archs"]["x86_64"]["platform"] == "linux/amd64"
    assert catalog["archs"]["arm64"]["platform"] == "linux/arm64"


def test_arm64_is_built_on_a_native_runner(catalog):
    assert catalog["archs"]["arm64"]["runner"].endswith("-arm")
    assert not catalog["archs"]["x86_64"]["runner"].endswith("-arm")


@pytest.mark.parametrize(
    "contents,error",
    [
        ("- not a mapping\n", "expected a mapping"),
        (
            "image: i\ndefault_os: d\narchs: {a: {platform: p}}\nos: {d: {base_image: b}}\n",
            "archs.a.runner is required",
        ),
        (
            "image: i\ndefault_os: d\narchs: {a: {platform: p, runner: r}}\nos: {d: {}}\n",
            "os.d.base_image is required",
        ),
        (
            "image: i\ndefault_os: x\narchs: {a: {platform: p, runner: r}}\nos: {d: {base_image: b}}\n",
            "default_os 'x' is not in 'os'",
        ),
        ("image: i\narchs: {}\nos: {}\n", "'default_os' is required"),
    ],
)
def test_invalid_catalog(tmp_path, contents, error):
    path = tmp_path / "images.yml"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(images.CatalogError, match=error):
        images.load_catalog(path)


def test_matrix_all(catalog):
    matrix = images.build_matrix(catalog)
    assert len(matrix) == len(OSES) * 2
    assert matrix[0] == {
        "os": "almalinux-9",
        "arch": "x86_64",
        "platform": "linux/amd64",
        "runner": "ubuntu-24.04",
        "base_image": "almalinux:9",
    }
    assert [entry["os"] for entry in matrix[::2]] == OSES


def test_matrix_selection_keeps_the_catalog_order(catalog):
    matrix = images.build_matrix(catalog, " ubuntu-2604, debian-12 ", "arm64")
    assert [(entry["os"], entry["arch"]) for entry in matrix] == [
        ("debian-12", "arm64"),
        ("ubuntu-2604", "arm64"),
    ]


@pytest.mark.parametrize(
    "os_choice,arch_choice,error",
    [
        ("fedora-43", "all", "Unknown os: fedora-43"),
        ("all", "amd64", "Unknown arch: amd64"),
        (" , ", "all", "No os selected"),
    ],
)
def test_matrix_invalid_selection(catalog, os_choice, arch_choice, error):
    with pytest.raises(images.CatalogError, match=error):
        images.build_matrix(catalog, os_choice, arch_choice)


@pytest.mark.parametrize(
    "name,expected",
    [
        (
            "salt-3009.0+12.gabcdef0-onedir-linux-x86_64.tar.xz",
            ("3009.0+12.gabcdef0", "x86_64"),
        ),
        ("salt-3009.1-onedir-linux-arm64.tar.xz", ("3009.1", "arm64")),
        ("salt-3009.1-1-onedir-linux-arm64.tar.xz", ("3009.1-1", "arm64")),
    ],
)
def test_parse_onedir_tarball(name, expected):
    assert images.parse_onedir_tarball(pathlib.Path("/a") / name) == expected


@pytest.mark.parametrize(
    "name",
    [
        "salt-3009.1-onedir-windows-amd64.zip",
        "salt-3009.1-onedir-darwin-arm64.tar.xz",
        "salt-3009.1.tar.gz",
    ],
)
def test_parse_onedir_tarball_rejects_other_files(name):
    with pytest.raises(images.CatalogError, match="not named like a Linux onedir"):
        images.parse_onedir_tarball(pathlib.Path(name))


def test_image_tag_replaces_the_local_version_separator():
    assert images.image_tag("4009.0.0+12.gabcdef0") == "4009.0.0-12.gabcdef0"
    assert images.image_tag("4009.0.0") == "4009.0.0"


def test_image_tags_of_a_non_default_os(catalog):
    assert images.image_tags(
        catalog, "ghcr.io/o/salt", "4009.0.0+1.gabc", "ubuntu-2404", latest=True
    ) == ["ghcr.io/o/salt:4009.0.0-1.gabc-ubuntu-2404"]


@pytest.mark.parametrize(
    "latest,expected",
    [
        (False, ["ghcr.io/o/salt:4009.0.0-debian-13", "ghcr.io/o/salt:4009.0.0"]),
        (
            True,
            [
                "ghcr.io/o/salt:4009.0.0-debian-13",
                "ghcr.io/o/salt:4009.0.0",
                "ghcr.io/o/salt:latest",
            ],
        ),
    ],
)
def test_image_tags_of_the_default_os(catalog, latest, expected):
    assert (
        images.image_tags(catalog, "ghcr.io/o/salt", "4009.0.0", "debian-13", latest)
        == expected
    )


def test_image_tags_unknown_os(catalog):
    with pytest.raises(images.CatalogError, match="Unknown os: fedora-43"):
        images.image_tags(catalog, "i", "4009.0.0", "fedora-43")


def test_local_image_ref():
    assert (
        images.local_image_ref(
            "ghcr.io/o/salt", "4009.0.0+1.gabc", "debian-13", "arm64"
        )
        == "ghcr.io/o/salt:4009.0.0-1.gabc-debian-13-arm64"
    )
