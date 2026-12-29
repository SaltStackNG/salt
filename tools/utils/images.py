"""
The SaltStack NG container images catalog (pkg/images/images.yml): loading,
build matrix and tag computation, shared by ``tools images`` and its tests.

Only depends on PyYAML so the tests can load it by path, without ptscripts.
"""

from __future__ import annotations

import pathlib
import re
from typing import Any

import yaml

CATALOG_PATH = (
    pathlib.Path(__file__).resolve().parent.parent.parent
    / "pkg"
    / "images"
    / "images.yml"
)


# Named by .github/actions/build-onedir-salt
ONEDIR_TARBALL_RE = re.compile(
    r"^salt-(?P<salt_version>.+)-onedir-linux-(?P<arch>[^-.]+)\.tar\.xz$"
)


class CatalogError(ValueError):
    """
    Invalid catalog contents or selection.
    """


def load_catalog(path: pathlib.Path = CATALOG_PATH) -> dict[str, Any]:
    """
    Load and validate the images catalog.
    """
    catalog = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(catalog, dict):
        raise CatalogError(f"{path}: expected a mapping")
    for key in ("image", "default_os", "archs", "os"):
        if not catalog.get(key):
            raise CatalogError(f"{path}: {key!r} is required")
    for arch, spec in catalog["archs"].items():
        for key in ("platform", "runner"):
            if not (spec or {}).get(key):
                raise CatalogError(f"{path}: archs.{arch}.{key} is required")
    for name, spec in catalog["os"].items():
        if not (spec or {}).get("base_image"):
            raise CatalogError(f"{path}: os.{name}.base_image is required")
    if catalog["default_os"] not in catalog["os"]:
        raise CatalogError(
            f"{path}: default_os {catalog['default_os']!r} is not in 'os'"
        )
    return catalog


def select(choice: str, available: list[str], what: str) -> list[str]:
    """
    Resolve ``all`` or a comma separated list against the available names,
    keeping the catalog order.
    """
    if choice.strip() == "all":
        return list(available)
    wanted = {item.strip() for item in choice.split(",") if item.strip()}
    if not wanted:
        raise CatalogError(f"No {what} selected")
    unknown = sorted(wanted.difference(available))
    if unknown:
        raise CatalogError(
            f"Unknown {what}: {', '.join(unknown)}; "
            f"choose 'all' or some of: {', '.join(available)}"
        )
    return [item for item in available if item in wanted]


def build_matrix(
    catalog: dict[str, Any], os_choice: str = "all", arch_choice: str = "all"
) -> list[dict[str, str]]:
    """
    One entry per OS and architecture to build.
    """
    oses = select(os_choice, list(catalog["os"]), "os")
    archs = select(arch_choice, list(catalog["archs"]), "arch")
    return [
        {
            "os": os_name,
            "arch": arch,
            "platform": catalog["archs"][arch]["platform"],
            "runner": catalog["archs"][arch]["runner"],
            "base_image": catalog["os"][os_name]["base_image"],
        }
        for os_name in oses
        for arch in archs
    ]


def parse_onedir_tarball(path: pathlib.Path) -> tuple[str, str]:
    """
    Return the Salt version and architecture of a Linux onedir tarball.
    """
    match = ONEDIR_TARBALL_RE.match(path.name)
    if match is None:
        raise CatalogError(
            f"{path.name} is not named like a Linux onedir tarball, "
            "salt-<version>-onedir-linux-<arch>.tar.xz"
        )
    return match.group("salt_version"), match.group("arch")


def image_tag(ng_version: str) -> str:
    """
    Docker tags allow ``[A-Za-z0-9_.-]`` only, so dev versions like
    ``4009.0.0+12.gabcdef0`` become ``4009.0.0-12.gabcdef0``.
    """
    return ng_version.replace("+", "-")


def image_tags(
    catalog: dict[str, Any],
    image: str,
    ng_version: str,
    os_name: str,
    latest: bool = False,
) -> list[str]:
    """
    The tags of the multi-arch image of one OS.
    """
    if os_name not in catalog["os"]:
        raise CatalogError(f"Unknown os: {os_name}")
    tag = image_tag(ng_version)
    tags = [f"{image}:{tag}-{os_name}"]
    if os_name == catalog["default_os"]:
        tags.append(f"{image}:{tag}")
        if latest:
            tags.append(f"{image}:latest")
    return tags


def local_image_ref(image: str, ng_version: str, os_name: str, arch: str) -> str:
    """
    The tag of a single-arch image loaded into the local Docker image store.
    """
    return f"{image}:{image_tag(ng_version)}-{os_name}-{arch}"
