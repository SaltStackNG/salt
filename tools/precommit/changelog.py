"""
These commands are used to validate changelog entries
"""

# pylint: disable=resource-leakage,broad-except,3rd-party-module-not-gated
from __future__ import annotations

import logging
import pathlib
import re
import sys

from ptscripts import Context, command_group
from ptscripts.models import VirtualEnvPipConfig

import tools.utils

log = logging.getLogger(__name__)

CHANGELOG_LIKE_RE = re.compile(r"([\d]+)\.([a-z]+)$")
CHANGELOG_TYPES = (
    "removed",
    "deprecated",
    "changed",
    "fixed",
    "added",
    "security",
)
CHANGELOG_ENTRY_RE = re.compile(
    r"([\d]+|(CVE|cve)-[\d]{{4}}-[\d]+)\.({})(\.md)?$".format("|".join(CHANGELOG_TYPES))
)
# SaltStack NG entries without an issue in SaltStackNG/salt (e.g. changes
# integrated from upstream pull requests) use towncrier orphan fragments:
# +<name>.<type>.md, linking the source in the entry text.
NG_ORPHAN_ENTRY_RE = re.compile(
    r"\+[A-Za-z0-9][A-Za-z0-9_-]*\.({})\.md$".format("|".join(CHANGELOG_TYPES))
)

# Define the command group
changelog = command_group(
    name="changelog",
    help="Changelog tools",
    description=__doc__,
    venv_config=VirtualEnvPipConfig(
        pip_requirement="pip>=24.2",
        requirements_files=[
            tools.utils.REPO_ROOT
            / "requirements"
            / "static"
            / "ci"
            / "py{}.{}".format(*sys.version_info)
            / "changelog.lock",
        ],
    ),
    parent="pre-commit",
)


def _relative_to_any(path, parents):
    """
    Return ``path`` relative to the first of ``parents`` that contains it.

    Raises ``ValueError`` when none of them does, like ``Path.relative_to``.
    """
    for parent in parents:
        try:
            return path.relative_to(parent)
        except ValueError:
            continue
    raise ValueError(f"'{path}' is not under any of {[str(p) for p in parents]}")


@changelog.command(
    name="pre-commit-checks",
    arguments={
        "files": {
            "nargs": "*",
        }
    },
)
def check_changelog_entries(ctx: Context, files: list[pathlib.Path]):
    """
    Run pre-commit checks on changelog snippets.
    """
    docs_path = tools.utils.REPO_ROOT / "doc"
    tests_integration_files_path = (
        tools.utils.REPO_ROOT / "tests" / "integration" / "files"
    )
    # Upstream Salt entries live in changelog/, SaltStack NG entries in NG-changelog/
    ng_changelog_entries_path = tools.utils.REPO_ROOT / "NG-changelog"
    changelog_entries_paths = (
        tools.utils.REPO_ROOT / "changelog",
        ng_changelog_entries_path,
    )
    exitcode = 0
    for entry in files:
        path = pathlib.Path(entry).resolve()
        # Is it under changelog/ or NG-changelog/
        try:
            _relative_to_any(path, changelog_entries_paths)
            if path.name in (".keep", ".template.jinja"):
                # This is the file we use so git doesn't delete the changelog/ directory
                continue
            if path.parent == ng_changelog_entries_path and NG_ORPHAN_ENTRY_RE.match(
                path.name
            ):
                # A SaltStack NG entry without an issue number
                continue
            # Is it named properly
            if not CHANGELOG_ENTRY_RE.match(path.name):
                ctx.error(
                    "The changelog entry '{}' should have one of the following extensions: {}.".format(
                        path.relative_to(tools.utils.REPO_ROOT),
                        ", ".join(f"{ext}.md" for ext in CHANGELOG_TYPES),
                    ),
                )
                exitcode = 1
                continue
            if path.suffix != ".md":
                ctx.error(
                    f"Please rename '{path.relative_to(tools.utils.REPO_ROOT)}' to "
                    f"'{path.relative_to(tools.utils.REPO_ROOT)}.md'"
                )
                exitcode = 1
                continue
        except ValueError:
            # No, carry on
            pass
        # Does it look like a changelog entry
        if CHANGELOG_LIKE_RE.match(path.name) and not CHANGELOG_ENTRY_RE.match(
            path.name
        ):
            try:
                # Is this under doc/
                path.relative_to(docs_path)
                # Yes, carry on
                continue
            except ValueError:
                # No, resume the check
                pass
            try:
                # Is this under tests/integration/files
                path.relative_to(tests_integration_files_path)
                # Yes, carry on
                continue
            except ValueError:
                # No, resume the check
                pass
            ctx.error(
                "The changelog entry '{}' should have one of the following extensions: {}.".format(
                    path.relative_to(tools.utils.REPO_ROOT),
                    ", ".join(f"{ext}.md" for ext in CHANGELOG_TYPES),
                )
            )
            exitcode = 1
            continue
        # Is it a changelog entry
        if not CHANGELOG_ENTRY_RE.match(path.name):
            # No? Carry on
            continue
        # Is the changelog entry in the right path?
        try:
            _relative_to_any(path, changelog_entries_paths)
        except ValueError:
            exitcode = 1
            ctx.error(
                "The changelog entry '{}' should be placed under {}, not '{}'".format(
                    path.name,
                    " or ".join(
                        f"'{entries_path.relative_to(tools.utils.REPO_ROOT)}/'"
                        for entries_path in changelog_entries_paths
                    ),
                    path.relative_to(tools.utils.REPO_ROOT).parent,
                )
            )
        if path.suffix != ".md":
            ctx.error(
                f"Please rename '{path.relative_to(tools.utils.REPO_ROOT)}' to "
                f"'{path.relative_to(tools.utils.REPO_ROOT)}.md'"
            )
            exitcode = 1
    ctx.exit(exitcode)
