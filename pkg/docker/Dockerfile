# syntax=docker/dockerfile:1
#
# SaltStack NG container image: every Salt component (salt-call, salt-master,
# salt-minion, salt-ssh, salt-api, salt-cloud, ...) installed from source.
#
# A development build of the current checkout: the published images are
# built from the Salt onedir instead, see pkg/images/ and
# .github/workflows/docker-image.yml.
# The command chooses the role, e.g.:
#
#   docker run --rm -v ./states:/srv/salt IMAGE salt-call --local state.apply
#   docker run -d -p 4505:4505 -p 4506:4506 IMAGE salt-master
#   docker run -d IMAGE salt-minion
#
# Build from the repository root:
#
#   docker build -f pkg/docker/Dockerfile \
#     --build-arg SALT_VERSION="$(python3 salt/version.py)" \
#     --build-arg NG_VERSION="$(python3 salt/version.py --ng)" .

# Keep in sync with python_version in cicd/shared-gh-workflows-context.yml
ARG PYTHON_VERSION=3.14

FROM python:${PYTHON_VERSION}-slim AS build

ARG SALT_VERSION
RUN test -n "${SALT_VERSION}" || { echo "The SALT_VERSION build argument is required" >&2; exit 1; }

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/saltstack/salt
ENV PATH=/opt/saltstack/salt/bin:${PATH}

# Pinned dependencies, the same ones the Linux packages are built with
COPY requirements/static/pkg/ /src/requirements/static/pkg/
RUN PY_MINOR="$(python -c 'import sys; print("{}.{}".format(*sys.version_info))')" \
    && pip install --no-cache-dir -r "/src/requirements/static/pkg/py${PY_MINOR}/linux.lock"

COPY . /src
RUN cd /src && SALT_VERSION="${SALT_VERSION}" pip install --no-cache-dir --no-deps .


FROM python:${PYTHON_VERSION}-slim

ARG SALT_VERSION
ARG NG_VERSION

LABEL org.opencontainers.image.title="SaltStack NG" \
      org.opencontainers.image.description="SaltStack NG, an independent fork of Salt: event-driven automation and configuration management" \
      org.opencontainers.image.version="${NG_VERSION}" \
      org.opencontainers.image.source="https://github.com/SaltStackNG/salt" \
      org.opencontainers.image.url="https://github.com/SaltStackNG/salt" \
      org.opencontainers.image.vendor="SaltStack NG" \
      org.opencontainers.image.authors="SaltStack NG <saltng-maintainers@someblackmagic.com>" \
      org.opencontainers.image.licenses="Apache-2.0" \
      io.saltstackng.salt-version="${SALT_VERSION}"

# Tools commonly needed by states and salt-ssh
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git openssh-client procps \
    && rm -rf /var/lib/apt/lists/*

COPY --from=build /opt/saltstack/salt /opt/saltstack/salt
ENV PATH=/opt/saltstack/salt/bin:${PATH}

# Default configuration, state and pillar locations, usually mounted from the host
RUN mkdir -p /etc/salt/master.d /etc/salt/minion.d /srv/salt /srv/pillar

# salt-master publish and return ports
EXPOSE 4505 4506

CMD ["salt-call", "--local", "--versions-report"]
