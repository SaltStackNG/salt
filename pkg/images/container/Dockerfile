# syntax=docker/dockerfile:1
#
# SaltStack NG container image: every Salt component (salt-call, salt-master,
# salt-minion, salt-ssh, salt-api, salt-cloud, ...) from the Salt onedir, the
# same build the OS packages ship. The command chooses the role, e.g.:
#
#   docker run --rm -v ./states:/srv/salt IMAGE salt-call --local state.apply
#   docker run -d -p 4505:4505 -p 4506:4506 IMAGE salt-master
#   docker run -d IMAGE salt-minion
#
# Built by `tools images build` (see pkg/images/images.yml), which puts the
# onedir tarball into the build context as onedir.tar.xz:
#
#   tools images build --os debian-13 --arch x86_64 \
#     --onedir salt-<version>-onedir-linux-x86_64.tar.xz

ARG BASE_IMAGE=debian:13-slim

FROM ${BASE_IMAGE}

ARG BASE_IMAGE
ARG OS
ARG SALT_VERSION
ARG NG_VERSION

LABEL org.opencontainers.image.title="SaltStack NG" \
      org.opencontainers.image.description="SaltStack NG, an independent fork of Salt: event-driven automation and configuration management" \
      org.opencontainers.image.version="${NG_VERSION}" \
      org.opencontainers.image.base.name="${BASE_IMAGE}" \
      org.opencontainers.image.source="https://github.com/SaltStackNG/salt" \
      org.opencontainers.image.url="https://github.com/SaltStackNG/salt" \
      org.opencontainers.image.vendor="SaltStack NG" \
      org.opencontainers.image.authors="SaltStack NG <saltng-maintainers@someblackmagic.com>" \
      org.opencontainers.image.licenses="Apache-2.0" \
      io.saltstackng.os="${OS}" \
      io.saltstackng.salt-version="${SALT_VERSION}"

# Tools commonly needed by states and salt-ssh
RUN set -eu; \
    if command -v apt-get >/dev/null; then \
        apt-get update; \
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
            ca-certificates git openssh-client procps; \
        rm -rf /var/lib/apt/lists/*; \
    elif command -v dnf >/dev/null; then \
        dnf install -y --setopt=install_weak_deps=False \
            ca-certificates git-core openssh-clients procps-ng; \
        dnf clean all; \
        rm -rf /var/cache/dnf; \
    elif command -v zypper >/dev/null; then \
        zypper --non-interactive install --no-recommends \
            ca-certificates git-core openssh-clients procps; \
        zypper clean --all; \
    else \
        echo "${BASE_IMAGE} has none of apt-get, dnf or zypper" >&2; \
        exit 1; \
    fi

# ADD unpacks the local tarball: its top level directory is salt/
ADD onedir.tar.xz /opt/saltstack/
ENV PATH=/opt/saltstack/salt:${PATH}

# Default configuration, state and pillar locations, usually mounted from the host
RUN mkdir -p /etc/salt/master.d /etc/salt/minion.d /srv/salt /srv/pillar

# salt-master publish and return ports
EXPOSE 4505 4506

CMD ["salt-call", "--local", "--versions-report"]
