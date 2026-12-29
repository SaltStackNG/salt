"""
Build, smoke test and publish the SaltStack NG container images described by
pkg/images/images.yml, locally and in .github/workflows/docker-image.yml.
"""

# pylint: disable=resource-leakage,broad-except,3rd-party-module-not-gated
from __future__ import annotations

import json
import os
import pathlib
import shutil
import sys
import tempfile
from typing import TYPE_CHECKING

from ptscripts import Context, command_group

import tools.utils
from tools.utils import images as catalog_utils

images = command_group(
    name="images",
    help="SaltStack NG Container Images Commands",
    description=__doc__,
)

DOCKERFILE = tools.utils.REPO_ROOT / "pkg" / "images" / "container" / "Dockerfile"

SMOKE_BINARIES = (
    "salt-master",
    "salt-minion",
    "salt-ssh",
    "salt-api",
    "salt-cloud",
    "salt-key",
    "salt-run",
    "salt-pip",
)
SMOKE_STATE = (
    "smoke-file:\n  file.managed:\n    - name: /tmp/smoke\n    - contents: ok\n"
)


def _load_catalog(ctx: Context) -> dict:
    try:
        return catalog_utils.load_catalog()
    except catalog_utils.CatalogError as exc:
        ctx.error(str(exc))
        ctx.exit(1)


def _set_gh_outputs(**outputs: str) -> None:
    github_output = os.environ.get("GITHUB_OUTPUT")
    if not github_output:
        return
    with open(github_output, "a", encoding="utf-8") as wfh:
        for name, value in outputs.items():
            wfh.write(f"{name.replace('_', '-')}={value}\n")


def _ng_version(ctx: Context, salt_version: str) -> str:
    ret = ctx.run(
        sys.executable,
        str(tools.utils.REPO_ROOT / "salt" / "version.py"),
        "--ng",
        "--parse",
        salt_version,
        capture=True,
        check=False,
    )
    ng_version = ret.stdout.decode().strip()
    if ret.returncode != 0 or not ng_version:
        ctx.error(f"Failed to get the SaltStack NG version of {salt_version}")
        ctx.exit(1)
    return ng_version


@images.command(
    name="matrix",
    arguments={
        "os": {
            "help": "Comma separated operating systems from the catalog, or 'all'",
        },
        "arch": {
            "help": "Comma separated architectures from the catalog, or 'all'",
        },
    },
)
def matrix(
    ctx: Context, os: str = "all", arch: str = "all"
):  # pylint: disable=redefined-outer-name
    """
    Generate the image build matrix from pkg/images/images.yml.

    Sets the GitHub Actions outputs ``matrix`` (os x arch), ``os`` (the
    selected operating systems) and, for build-salt-onedir.yml,
    ``onedir-matrix``, ``linux-arm-runner``, ``relenv-version`` and
    ``python-version`` (the last two from
    cicd/shared-gh-workflows-context.yml, like the generated workflows).
    """
    catalog = _load_catalog(ctx)
    try:
        include = catalog_utils.build_matrix(catalog, os, arch)
    except catalog_utils.CatalogError as exc:
        ctx.error(str(exc))
        ctx.exit(1)
    shared_context = tools.utils.get_cicd_shared_context()
    oses = list(dict.fromkeys(entry["os"] for entry in include))
    archs = list(dict.fromkeys(entry["arch"] for entry in include))
    outputs = {
        "matrix": json.dumps({"include": include}),
        "os": json.dumps(oses),
        "onedir_matrix": json.dumps(
            {"linux": [{"arch": name} for name in archs], "macos": [], "windows": []}
        ),
        "linux_arm_runner": catalog["archs"]["arm64"]["runner"],
        "relenv_version": shared_context["relenv_version"],
        "python_version": shared_context["python_version"],
    }
    for name, value in outputs.items():
        ctx.print(f"{name}: {value}", soft_wrap=True)
    _set_gh_outputs(**outputs)


@images.command(
    name="build",
    arguments={
        "os": {
            "help": "The operating system from the catalog to build for",
            "required": True,
        },
        "arch": {
            "help": "The architecture from the catalog to build for",
            "required": True,
        },
        "onedir": {
            "help": "Path to salt-<version>-onedir-linux-<arch>.tar.xz",
            "required": True,
        },
        "image": {
            "help": "Image name, defaults to the catalog 'image'",
        },
        "push_by_digest": {
            "help": (
                "Push the image by digest only, untagged, for a later "
                "'tools images merge', instead of loading it into Docker"
            ),
        },
    },
)
def build(
    ctx: Context,
    os: str | None = None,  # pylint: disable=redefined-outer-name
    arch: str | None = None,
    onedir: pathlib.Path | None = None,
    image: str = "",
    push_by_digest: bool = False,
):
    """
    Build the container image of one OS and architecture from a Salt onedir.

    Without --push-by-digest the image is loaded into Docker and tagged
    <image>:<ng-version>-<os>-<arch>.
    """
    if TYPE_CHECKING:
        # Required options, argparse rejects a missing one
        assert os is not None
        assert arch is not None
        assert onedir is not None
    catalog = _load_catalog(ctx)
    if os not in catalog["os"]:
        ctx.error(f"Unknown os {os!r}, choose one of: {', '.join(catalog['os'])}")
        ctx.exit(1)
    if arch not in catalog["archs"]:
        ctx.error(
            f"Unknown arch {arch!r}, choose one of: {', '.join(catalog['archs'])}"
        )
        ctx.exit(1)
    onedir = pathlib.Path(onedir).resolve()
    if not onedir.is_file():
        ctx.error(f"The onedir tarball {onedir} does not exist")
        ctx.exit(1)
    try:
        salt_version, onedir_arch = catalog_utils.parse_onedir_tarball(onedir)
    except catalog_utils.CatalogError as exc:
        ctx.error(str(exc))
        ctx.exit(1)
    if onedir_arch != arch:
        ctx.error(f"{onedir.name} is a {onedir_arch} onedir, not {arch}")
        ctx.exit(1)
    ng_version = _ng_version(ctx, salt_version)
    image = image or catalog["image"]
    platform = catalog["archs"][arch]["platform"]
    ctx.info(
        f"Building {image} for {os} {platform}: Salt {salt_version}, "
        f"SaltStack NG {ng_version}"
    )

    with tempfile.TemporaryDirectory(prefix="salt-image-") as tmpdir:
        context_dir = pathlib.Path(tmpdir)
        try:
            context_dir.joinpath("onedir.tar.xz").hardlink_to(onedir)
        except OSError:
            shutil.copyfile(onedir, context_dir / "onedir.tar.xz")
        cmdline = [
            "docker",
            "buildx",
            "build",
            "--pull",
            "--platform",
            platform,
            "--file",
            str(DOCKERFILE),
            "--build-arg",
            f"BASE_IMAGE={catalog['os'][os]['base_image']}",
            "--build-arg",
            f"OS={os}",
            "--build-arg",
            f"SALT_VERSION={salt_version}",
            "--build-arg",
            f"NG_VERSION={ng_version}",
        ]
        metadata_file = context_dir / "metadata.json"
        if push_by_digest:
            cmdline += [
                "--output",
                f"type=image,name={image},push-by-digest=true,name-canonical=true,push=true",
                "--metadata-file",
                str(metadata_file),
            ]
        else:
            image_ref = catalog_utils.local_image_ref(image, ng_version, os, arch)
            cmdline += ["--load", "--tag", image_ref]
        cmdline.append(str(context_dir))
        ret = ctx.run(*cmdline, check=False)
        if ret.returncode != 0:
            ctx.error(f"Failed to build the {os} {arch} image")
            ctx.exit(1)
        if push_by_digest:
            digest = json.loads(metadata_file.read_text(encoding="utf-8"))[
                "containerimage.digest"
            ]
            ctx.info(f"Pushed {image}@{digest}")
            _set_gh_outputs(
                digest=digest, salt_version=salt_version, ng_version=ng_version
            )
        else:
            ctx.info(f"Built {image_ref}")
            _set_gh_outputs(
                image_ref=image_ref, salt_version=salt_version, ng_version=ng_version
            )


@images.command(
    name="smoke-test",
    arguments={
        "image_ref": {"help": "The local image to test"},
    },
)
def smoke_test(ctx: Context, image_ref: str):
    """
    Check that every Salt binary of an image runs and that it applies a state.
    """
    ret = ctx.run(
        "docker",
        "image",
        "inspect",
        "--format",
        '{{ index .Config.Labels "org.opencontainers.image.version" }}',
        image_ref,
        capture=True,
        check=False,
    )
    ng_version = ret.stdout.decode().strip()
    if ret.returncode != 0 or not ng_version:
        ctx.error(f"{image_ref} has no org.opencontainers.image.version label")
        ctx.exit(1)

    def docker_run(*args: str, capture: bool = False):
        ret = ctx.run("docker", "run", "--rm", *args, capture=capture, check=False)
        if ret.returncode != 0:
            ctx.error(f"Smoke test failed: docker run {' '.join(args)}")
            ctx.exit(1)
        return ret

    version = (
        docker_run(image_ref, "salt-call", "--version", capture=True)
        .stdout.decode()
        .strip()
    )
    ctx.info(version)
    if f"SaltStack NG {ng_version}" not in version:
        ctx.error(f"Expected 'SaltStack NG {ng_version}' in {version!r}")
        ctx.exit(1)
    docker_run(image_ref, "salt-call", "--local", "test.ping")
    for binary in SMOKE_BINARIES:
        docker_run(image_ref, binary, "--version")
    with tempfile.TemporaryDirectory(prefix="salt-image-smoke-") as tmpdir:
        states = pathlib.Path(tmpdir)
        states.chmod(0o755)
        states.joinpath("smoke.sls").write_text(SMOKE_STATE, encoding="utf-8")
        docker_run(
            "-v",
            f"{states}:/srv/salt:ro",
            image_ref,
            "salt-call",
            "--local",
            "--retcode-passthrough",
            "state.apply",
            "smoke",
        )
    ctx.info(f"{image_ref} passed the smoke test")


@images.command(
    name="merge",
    arguments={
        "os": {
            "help": "The operating system from the catalog of the digests",
            "required": True,
        },
        "digests_dir": {
            "help": (
                "Directory with one empty file per pushed digest, named after "
                "the digest without its 'sha256:' prefix"
            ),
            "required": True,
        },
        "ng_version": {
            "help": "The SaltStack NG version of the images",
            "required": True,
        },
        "image": {
            "help": "Image name, defaults to the catalog 'image'",
        },
        "latest": {
            "help": "Also tag the default OS image as latest",
        },
        "dry_run": {
            "help": "Only print the manifest list that would be created",
        },
    },
)
def merge(
    ctx: Context,
    os: str | None = None,  # pylint: disable=redefined-outer-name
    digests_dir: pathlib.Path | None = None,
    ng_version: str | None = None,
    image: str = "",
    latest: bool = False,
    dry_run: bool = False,
):
    """
    Merge the per-architecture images pushed by digest into one multi-arch
    manifest list per tag.
    """
    if TYPE_CHECKING:
        # Required options, argparse rejects a missing one
        assert os is not None
        assert digests_dir is not None
        assert ng_version is not None
    catalog = _load_catalog(ctx)
    image = image or catalog["image"]
    try:
        tags = catalog_utils.image_tags(catalog, image, ng_version, os, latest)
    except catalog_utils.CatalogError as exc:
        ctx.error(str(exc))
        ctx.exit(1)
    digests_dir = pathlib.Path(digests_dir)
    sources = sorted(
        f"{image}@sha256:{path.name}"
        for path in digests_dir.iterdir()
        if path.is_file()
    )
    if not sources:
        ctx.error(f"No digests found in {digests_dir}")
        ctx.exit(1)
    cmdline = ["docker", "buildx", "imagetools", "create"]
    if dry_run:
        cmdline.append("--dry-run")
    for tag in tags:
        cmdline += ["--tag", tag]
    cmdline += sources
    ret = ctx.run(*cmdline, check=False)
    if ret.returncode != 0:
        ctx.error(f"Failed to create the {os} manifest list")
        ctx.exit(1)
    if not dry_run:
        ctx.run("docker", "buildx", "imagetools", "inspect", tags[0], check=False)
    ctx.info(f"Tagged {', '.join(tags)}")
