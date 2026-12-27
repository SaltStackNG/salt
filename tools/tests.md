# Running the Test Suites in CI

The CI workflow only builds. The test suites run on request through the
manual **Tests** workflow, against the artifacts of a CI run and at that run's
commit. This keeps pushes and pull requests cheap and lets you choose exactly
what to test.

## Overview

| Workflow | Trigger | Builds | Runs the test suites |
|---|---|---|---|
| CI (`ci.yml`) | push, pull request, manual | yes | no |
| Tests (`tests.yml`) | manual | no, reuses a CI run | yes, what you select |
| Nightly, Scheduled, Staging | their own triggers | yes | yes, as before |

CI still builds the CI dependencies (the `nox-*` artifacts). The Tests
workflow needs them.

## The CI Workflow

The CI template (`.github/workflows/templates/ci.yml.jinja`) passes
`--skip-tests --skip-pkg-tests` to `tools ci workflow-config`. The test jobs
then show as skipped, and the build jobs run as before:

- pre-commit and lint
- onedir builds (Linux x86_64 and arm64, Windows, macOS on request)
- DEB and RPM packages
- documentation and source tarball
- CI Deps (`nox-<platform>-<arch>-ci-test-onedir`)

The workflows that extend the CI template set their own skip flags: nightly and
staging take them from their `skip-salt-test-suite` and
`skip-salt-pkg-test-suite` inputs, scheduled always runs the tests.

## The Tests Workflow

`.github/workflows/tests.yml`, generated from
`.github/workflows/templates/tests.yml.jinja`.

### Inputs

| Input | Default | Meaning |
|---|---|---|
| `run-id` | empty | ID of the CI run to test. Empty takes the latest completed CI run of the selected branch that has a Linux onedir artifact. |
| `slugs` | `all` | Comma separated OS slugs from `cicd/shared-gh-workflows-context.yml`. `all` selects every enabled OS. A disabled OS can be requested by its slug. Package test slugs end in `-pkg`. |
| `chunks` | `unit,functional,integration,scenarios` | Test chunks to run. |
| `transports` | `zeromq` | `zeromq`, `tcp` or both. tcp runs on every selected OS when requested here. |
| `split` | `true` | Split the large chunks into parallel groups (unit 4, functional 4, integration 7). |
| `salt-tests` | `true` | Run the Salt test suite. |
| `pkg-tests` | `true` | Run the package install tests. |

### What it does

1. **Prepare Workflow Run**
   - finds the CI run (`run-id`, or the latest suitable one), checks it is a
     run of `ci.yml` and has its artifacts;
   - takes the commit (`head_sha`) and the Salt version (from the onedir
     artifact name) of that run;
   - enables macOS only when that run built macOS;
   - checks out that commit and runs `tools ci workflow-config` with the
     selection to build the test matrices.
2. **Test Salt** and **Test Package** call the usual reusable workflows
   (`test-action.yml`, `test-packages-action.yml`) with
   `artifacts-run-id` and `checkout-ref` set to the CI run and its commit.
   They download the onedir, nox and package artifacts of that run and test
   the code it built.

The workflow files themselves come from the branch the Tests workflow runs on,
the tested code from the CI run's commit.

### Examples

```bash
# Latest completed CI run of master: every enabled OS, zeromq, all chunks
gh workflow run tests.yml --repo SaltStackNG/salt --ref master

# A given CI run, two OSes, unit and integration, both transports, no split
gh workflow run tests.yml --repo SaltStackNG/salt --ref master \
  -f run-id=<CI-RUN-ID> -f slugs=debian-13,ubuntu-26.04 \
  -f chunks=unit,integration -f transports=zeromq,tcp -f split=false

# Only the package install tests
gh workflow run tests.yml --repo SaltStackNG/salt --ref master \
  -f slugs=rockylinux-9-pkg,ubuntu-26.04-pkg -f salt-tests=false

# FIPS: Photon OS 5 Arm64 runs in FIPS mode
gh workflow run tests.yml --repo SaltStackNG/salt --ref master \
  -f slugs=photonos-5-arm64 -f chunks=unit,functional -f pkg-tests=false

# Watch the run
gh run list --repo SaltStackNG/salt --workflow tests.yml --limit 1
gh run watch <RUN-ID> --repo SaltStackNG/salt
```

It can also be started from the GitHub UI: Actions, Tests, Run workflow.

### Limits

- CI artifacts are kept for 7 days. Older runs cannot be tested, rebuild with
  a new CI run (Actions, CI, Run workflow).
- A Windows or macOS test needs the Windows or macOS onedir of the CI run.
  macOS is only built on request (`test:macos` label, `macos` input of a
  manual CI run or the `CI_MACOS` repository variable).
- tcp never runs the unit and functional chunks, they do not depend on the
  transport.
- A GitHub Actions matrix holds at most 256 jobs per platform.

## `tools ci workflow-config` Options

The selection is implemented in `tools/ci.py`. Without these options the
matrices are the same as before.

| Option | Meaning |
|---|---|
| `--test-slugs SLUGS` | Test these comma separated slugs instead of the ones the event and labels select. |
| `--chunks CHUNKS` | Only these chunks: `unit`, `functional`, `integration`, `scenarios`. |
| `--transports TRANSPORTS` | Only these transports: `zeromq`, `tcp`. An explicit `tcp` lifts its OS restriction. |
| `--no-split` | Run every chunk as a single job. |
| `--skip-tests`, `--skip-pkg-tests` | Skip the Salt and the package tests and mark their jobs as skipped. |

The Tests workflow runs it with `GITHUB_WORKFLOW=Tests`; macOS is then
enabled by `TESTS_MACOS_ARTIFACTS=true` only.

Try it locally (no GitHub event, so no arm64 runner and no labels):

```bash
echo '{}' > /tmp/changed-files.json
GITHUB_WORKFLOW=Tests GITHUB_OUTPUT=/tmp/out tools ci workflow-config \
  --test-slugs debian-13 --chunks unit --transports zeromq --no-split \
  3009.0 workflow_dispatch /tmp/changed-files.json
grep '^config=' /tmp/out | cut -d= -f2- | jq '."test-matrix"'
```

## Test Labels

The repository has the labels `tools ci workflow-config` reads from pull
requests:

| Label | Effect |
|---|---|
| `test:full` | Full test run on the OSes of the full test run |
| `test:slow`, `test:core` | Also run the slow or the core tests |
| `test:no-fast` | Do not run the fast tests |
| `test:flaky-jail` | Also run the tests jailed as flaky |
| `test:coverage` | Collect code coverage |
| `test:macos` | Build and test macOS |
| `test:random-cache-seed` | Use a random cache seed |
| `test:os:all` | Every enabled OS |
| `test:os:<slug>` | That OS, one label per slug of the matrix; grey labels are disabled OSes |

Since CI only builds, only `test:macos` has an effect today (it enables the
macOS build). The others will drive the tests of a pull request once the
`/tests` command exists (see below).

## Planned: `/tests` in Merge Requests

Once the work moves to merge requests:

- a `/tests` comment on a merge request runs the Tests workflow for its head
  commit, the labels select what to test, arguments such as
  `/tests unit,integration os=debian-13` override them;
- only users with write access can trigger it;
- the result is reported as a check on the merge request commit;
- new labels: `test:chunk:<chunk>`, `test:transport:tcp`, `test:pkg`.
