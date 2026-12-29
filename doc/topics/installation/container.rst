.. _container-images:

================
Container images
================

SaltStack NG publishes container images to the GitHub Container Registry,
``ghcr.io/saltstackng/salt``. Every image ships all the Salt components
(``salt-call``, ``salt-master``, ``salt-minion``, ``salt-ssh``, ``salt-api``,
``salt-cloud``, ``salt-key``, ``salt-run``, ``salt-pip``, ...) from the Salt
onedir, the same build the OS packages install, in ``/opt/saltstack/salt``.
The images also include ``ca-certificates``, ``git``, the OpenSSH client and
``procps``.

Tags
====

Each tag is a multi-arch image for ``linux/amd64`` and ``linux/arm64``:

``ghcr.io/saltstackng/salt:<version>-<os>``
    SaltStack NG ``<version>`` on the base image of ``<os>``.

``ghcr.io/saltstackng/salt:<version>``
    The same as ``<version>-debian-13``.

``ghcr.io/saltstackng/salt:latest``
    The latest published ``<version>-debian-13``.

Development versions such as ``4009.0.0+12.gabcdef0`` are tagged with a
``-`` instead of the ``+``: ``4009.0.0-12.gabcdef0``.

The available operating systems and their base images:

=====================  ==========================================
``<os>``               Base image
=====================  ==========================================
``almalinux-9``        ``almalinux:9``
``amazonlinux-2023``   ``amazonlinux:2023``
``centos-stream-9``    ``quay.io/centos/centos:stream9``
``debian-12``          ``debian:12-slim``
``debian-13``          ``debian:13-slim``
``opensuse-leap-16``   ``registry.opensuse.org/opensuse/leap:16.0``
``rockylinux-9``       ``rockylinux/rockylinux:9``
``ubuntu-2204``        ``ubuntu:22.04``
``ubuntu-2404``        ``ubuntu:24.04``
``ubuntu-2604``        ``ubuntu:26.04``
=====================  ==========================================

Since the onedir ships its own Python, the Salt version and Python
dependencies are the same in every image; the base image only matters for
the OS tools that states and execution modules call.

Running the container
=====================

The command chooses the role. Without one, the image prints the versions
report.

Apply states with a masterless minion, the states being mounted from the
host:

.. code-block:: bash

    docker run --rm -v "$PWD/states:/srv/salt:ro" -v "$PWD/pillar:/srv/pillar:ro" \
        ghcr.io/saltstackng/salt:latest salt-call --local state.apply

Run a master, publishing its ports and keeping its keys and configuration
on the host:

.. code-block:: bash

    docker run -d --name salt-master -p 4505:4505 -p 4506:4506 \
        -v "$PWD/master.d:/etc/salt/master.d:ro" \
        -v salt-master-pki:/etc/salt/pki \
        -v "$PWD/states:/srv/salt:ro" \
        ghcr.io/saltstackng/salt:latest salt-master

    docker exec salt-master salt-key -L

Run a minion of that master:

.. code-block:: bash

    mkdir -p minion.d
    printf 'master: salt.example.com\nid: web1\n' > minion.d/master.conf
    docker run -d --name salt-minion \
        -v "$PWD/minion.d:/etc/salt/minion.d:ro" \
        -v salt-minion-pki:/etc/salt/pki \
        ghcr.io/saltstackng/salt:latest salt-minion

Run ``salt-ssh`` with a roster and the SSH key from the host:

.. code-block:: bash

    docker run --rm -v "$PWD/roster:/etc/salt/roster:ro" -v "$HOME/.ssh:/root/.ssh:ro" \
        ghcr.io/saltstackng/salt:latest salt-ssh '*' test.ping

Install the Python dependencies of optional modules with ``salt-pip`` in a
derived image:

.. code-block:: dockerfile

    FROM ghcr.io/saltstackng/salt:latest
    RUN salt-pip install python-gnupg

Configuration lives in ``/etc/salt`` (``master.d`` and ``minion.d`` are
created empty), states in ``/srv/salt`` and pillar in ``/srv/pillar``.

Building the images
===================

The images are described by ``pkg/images/images.yml`` and built from a Salt
onedir tarball, ``salt-<salt version>-onedir-linux-<arch>.tar.xz``, as
produced by the ``build-salt-onedir.yml`` workflow, with the ``tools``
commands:

.. code-block:: bash

    # The build matrix of the selected operating systems and architectures
    tools images matrix --os debian-13,ubuntu-2604 --arch all

    # Build one image for the local architecture and load it into Docker as
    # ghcr.io/saltstackng/salt:<version>-<os>-<arch>
    tools images build --os debian-13 --arch x86_64 \
        --onedir salt-3009.0-onedir-linux-x86_64.tar.xz

    # Check that every binary runs and a state applies
    tools images smoke-test ghcr.io/saltstackng/salt:4009.0.0-debian-13-x86_64

To publish, ``tools images build --push-by-digest`` pushes the image of one
architecture untagged, and ``tools images merge`` then tags the digests of
every architecture as one multi-arch manifest list per tag.

In the repository, the manually triggered *Docker Image* workflow
(``.github/workflows/docker-image.yml``) builds the onedir and the selected
images, on native ``x86_64`` and ``arm64`` runners, smoke tests them and,
with ``push``, publishes them to ``ghcr.io/<owner>/salt``; ``latest`` also
moves the ``latest`` tag.

Adding an operating system takes one ``os`` entry in
``pkg/images/images.yml``, with a multi-arch, glibc based ``base_image``
that has ``apt-get``, ``dnf`` or ``zypper``.
