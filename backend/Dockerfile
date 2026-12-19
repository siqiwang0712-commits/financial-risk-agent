# FinRisk API image.
#
# Build contract (enforced by .github/workflows/container-release.yml):
#   * No secret is ever passed as a build argument and none is baked into a layer.
#     Runtime secrets are injected at process start through the existing
#     `<NAME>_FILE` mechanism (backend/finrisk/secret_files.py) and are therefore
#     mountable files, not image content and not process environment of the build.
#   * The runtime user is unprivileged and owns /app.
#   * `org.opencontainers.image.*` metadata is supplied by the release workflow so a
#     published image always carries version, revision and creation time.
#
# Base images are pinned "tag + digest". The tag keeps the image identifiable and
# Dependabot-updatable, the digest makes the build byte-reproducible and immune to a
# tag being re-pointed. Drop the `@sha256:` suffix to float on the tag.
ARG PYTHON_BASE=python:3.12-slim@sha256:dddfd7e07f9d15aeeca61529320492139d21cac7f0070c00609243e51e4e0016

# ---------------------------------------------------------------------------
# Stage 1 — dependency resolution. Only the packaging metadata and the package
# source and packaged runtime policy data are copied here. Editing migrations or
# frozen research data still does not invalidate the dependency-install layer.
# ---------------------------------------------------------------------------
FROM ${PYTHON_BASE} AS builder
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
COPY pyproject.toml setup.py MANIFEST.in requirements.lock ./
COPY backend ./backend
COPY rules ./rules
COPY config ./config
RUN --mount=type=secret,id=finrisk_ca_bundle \
    if [ -f /run/secrets/finrisk_ca_bundle ]; then export PIP_CERT=/run/secrets/finrisk_ca_bundle; fi; \
    python -m venv /opt/venv \
    && /opt/venv/bin/python -m pip install --no-cache-dir pip==26.2.0 \
    && /opt/venv/bin/python -m pip install --no-cache-dir -c requirements.lock ".[postgres]"

# ---------------------------------------------------------------------------
# Stage 2 — runtime. Carries the venv and the application data, nothing else:
# no pip cache, no build tooling, no test-only packages (requirements.lock is a
# *constraint* file here, so the dev extra is never installed).
# ---------------------------------------------------------------------------
FROM ${PYTHON_BASE} AS runtime
ARG OCI_VERSION=0.5.1
ARG OCI_REVISION=unknown
ARG OCI_CREATED=1970-01-01T00:00:00Z
LABEL org.opencontainers.image.title="FinRisk API" \
      org.opencontainers.image.description="Evidence-grounded hybrid corporate financial risk assessment API" \
      org.opencontainers.image.source="https://github.com/siqiwang0712-commits/financial-risk-agent" \
      org.opencontainers.image.url="https://github.com/siqiwang0712-commits/financial-risk-agent" \
      org.opencontainers.image.documentation="https://github.com/siqiwang0712-commits/financial-risk-agent/blob/main/README.md" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.vendor="siqiwang0712-commits" \
      org.opencontainers.image.base.name="docker.io/library/python:3.12-slim" \
      org.opencontainers.image.base.digest="sha256:dddfd7e07f9d15aeeca61529320492139d21cac7f0070c00609243e51e4e0016" \
      org.opencontainers.image.version="${OCI_VERSION}" \
      org.opencontainers.image.revision="${OCI_REVISION}" \
      org.opencontainers.image.created="${OCI_CREATED}"
WORKDIR /app
# `PYTHONPATH` keeps the API running from the source tree exactly as it does in
# the repository; the venv on PATH only supplies the dependency closure.
ENV PYTHONPATH=/app/backend \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# Apply Debian 13 runtime fixes, including DSA-6714-1 for both shadow packages.
# Keep the base pinned and fail closed on stale repository mirrors.
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade libpcre2-8-0 apt libapt-pkg7.0 libc-bin libc6 libssl3t64 openssl openssl-provider-legacy libzstd1 zlib1g login.defs passwd \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' login.defs)" ge '1:4.17.5-0+deb13u1' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' passwd)" ge '1:4.17.5-0+deb13u1' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libpcre2-8-0)" ge '10.46-1~deb13u3' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' apt)" ge '3.0.4' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libc6)" ge '2.41-12+deb13u5' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' openssl)" ge '3.5.10-1~deb13u1' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libzstd1)" ge '1.5.7+dfsg-1+deb13u1' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' zlib1g)" ge '1:1.3.dfsg+really1.3.1-1+deb13u1' \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /opt/venv /opt/venv
# Harden the runtime: `pip` is build tooling, and the copy it ships also carries its
# own vendored `msgpack` (GHSA-6v7p-g79w-8964) and `setuptools` (CVE-2025-47273) —
# two HIGH advisories that Trivy reports against this image and that the application
# never executes. Deleting the code removes the finding; suppressing it in
# `.trivyignore` would only have hidden it. Nothing at runtime imports pip.
RUN rm -rf /opt/venv/lib/python3.12/site-packages/pip \
           /opt/venv/lib/python3.12/site-packages/pip-*.dist-info \
           /opt/venv/bin/pip /opt/venv/bin/pip3 /opt/venv/bin/pip3.12 \
           /usr/local/bin/pip /usr/local/bin/pip3 /usr/local/bin/pip3.12 \
           /usr/local/lib/python3.12/site-packages/pip \
           /usr/local/lib/python3.12/site-packages/pip-*.dist-info \
           /usr/local/lib/python3.12/ensurepip
COPY backend ./backend
COPY rules ./rules
COPY config ./config
COPY research/results/public_v1 ./research/results/public_v1
COPY migrations ./migrations
COPY scripts/validate_postgres_migration.py ./scripts/validate_postgres_migration.py
RUN addgroup --system finrisk && adduser --system --ingroup finrisk finrisk \
    && chown -R finrisk:finrisk /app
# Document analysis never mounts filesystems or changes Unix identities. Remove
# the optional mount package without autoremove/essential-package overrides,
# then remove every inherited SUID/SGID bit from the application runtime image.
# Shared/essential base packages remain recorded and scanned, even if their CVE
# is reported against a source package whose vulnerable utility is absent.
RUN apt-get purge -y mount \
    && find / -xdev -type f -perm /6000 -exec chmod a-s {} + \
    && test ! -e /usr/bin/mount && test ! -e /usr/bin/umount \
    && find / -xdev -type f -perm /6000 -print -quit > /tmp/finrisk-privilege-check \
    && test ! -s /tmp/finrisk-privilege-check && rm /tmp/finrisk-privilege-check
USER finrisk
EXPOSE 8000
CMD ["uvicorn", "finrisk.api:app", "--host", "0.0.0.0", "--port", "8000"]
