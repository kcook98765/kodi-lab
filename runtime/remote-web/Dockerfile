FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS wheel-build

WORKDIR /build
RUN python -m pip install --no-cache-dir uv==0.11.7 hatchling==1.29.0
COPY pyproject.toml uv.lock README.md LICENSE THIRD_PARTY_NOTICES.md ./
COPY bridge/service.kodi_lab_bridge ./bridge/service.kodi_lab_bridge
COPY bridge/managed_v2/service.py ./bridge/managed_v2/service.py
COPY migrations ./migrations
COPY src ./src
RUN uv export --locked --no-dev --no-emit-project --format requirements-txt --output-file /build/requirements.txt >/dev/null \
    && uv export --locked --no-dev --extra preview --no-emit-project --format requirements-txt --output-file /build/preview-requirements.txt >/dev/null \
    && uv build --wheel --no-build-isolation --out-dir /wheels

FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS installed-runtime

# These security updates postdate the pinned Bookworm base. Keep newer signed
# versions eligible while rejecting a mirror with older packages.
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade \
         libpam0g libpam-modules libpam-modules-bin libpam-runtime libzstd1 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libpam0g)" ge 1.5.2-6+deb12u3 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libzstd1)" ge 1.5.4+dfsg2-5+deb12u1 \
    && rm -rf /var/lib/apt/lists/*

ARG KODI_LAB_SOURCE_TREE=unknown
ARG KODI_LAB_RELEASE_VERSION=unknown
ARG KODI_LAB_MIGRATION_HEAD=unknown
LABEL org.opencontainers.image.revision="$KODI_LAB_SOURCE_TREE" \
      org.opencontainers.image.version="$KODI_LAB_RELEASE_VERSION" \
      io.kodi-lab.migration-head="$KODI_LAB_MIGRATION_HEAD"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KODI_LAB_DATA_ROOT=/var/lib/kodi-lab \
    KODI_LAB_RUNTIME_ROOT=/run/kodi-lab \
    KODI_LAB_RELEASE_BUNDLE=1

COPY --from=wheel-build /build/requirements.txt /tmp/requirements.txt
COPY --from=wheel-build /wheels/*.whl /tmp/wheels/
RUN python -m pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && python -m pip install --no-cache-dir --no-deps /tmp/wheels/*.whl \
    && python -m pip check \
    && rm -rf /usr/local/lib/python3.12/site-packages/kodi_lab/runtime/catalog \
              /usr/local/lib/python3.12/site-packages/kodi_lab/runtime/evidence \
    && rm -rf /tmp/requirements.txt /tmp/wheels \
    && groupadd --gid 10001 kodi-lab \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent kodi-lab \
    && install -d -m 0700 -o kodi-lab -g kodi-lab /var/lib/kodi-lab \
    && install -d -m 0750 -o root -g kodi-lab /run/kodi-lab

FROM installed-runtime AS web

# Only the unprivileged Web target receives the fixed JPEG converter. The
# broker's installed-runtime base deliberately has no Pillow/native codecs.
COPY --from=wheel-build /build/preview-requirements.txt /tmp/preview-requirements.txt
RUN python -m pip install --no-cache-dir --require-hashes -r /tmp/preview-requirements.txt \
    && python -m pip check \
    && rm /tmp/preview-requirements.txt

ENV KODI_LAB_WEB_BIND_HOST=0.0.0.0 \
    KODI_LAB_REMOTE_CONTAINER=1

COPY runtime/remote-web/launch.sh /usr/local/bin/kodi-lab-remote-web
RUN chmod 0755 /usr/local/bin/kodi-lab-remote-web

USER kodi-lab
EXPOSE 8100
ENTRYPOINT ["/usr/local/bin/kodi-lab-remote-web"]

FROM docker:29-dind@sha256:3f3c01aaaebf7cce837356b688b7c059a4749f10bd7660dec7c58fc454a283f0 AS docker-client

FROM installed-runtime AS broker

COPY --from=docker-client /usr/local/bin/docker /usr/local/bin/docker
RUN install -d -m 0700 /var/lib/kodi-lab-managed

# Managed workers use this image for FFmpeg and the private silent audio sink.
LABEL io.kodi-lab.reviewed-ostree-worker="v1"
RUN apt-get update \
    && apt-get install -y --no-install-recommends ostree gpg gpgv ffmpeg pulseaudio \
    && rm -rf /var/lib/apt/lists/*

USER 0:0
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 CMD ["kodi-lab-broker-healthcheck"]
ENTRYPOINT ["kodi-lab-broker"]
