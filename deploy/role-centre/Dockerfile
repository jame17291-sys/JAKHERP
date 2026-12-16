# syntax=docker/dockerfile:1.7
FROM python:3.12.14-slim-bookworm@sha256:392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e AS runtime-base
ARG TARGETARCH
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/jakh-runtime/vendor \
    PATH="/opt/jakh-rtlcss/node_modules/.bin:${PATH}"
RUN --mount=type=bind,source=debs,target=/packages \
    --mount=type=bind,source=controls,target=/controls \
    python /controls/stage_debian_packages.py --output /packages --arch "$TARGETARCH" --offline \
    && groupadd --gid 101 jakh \
    && useradd --uid 101 --gid 101 --home-dir /var/lib/jakh-odoo --no-create-home jakh \
    && apt-get update && apt-get install -y --no-install-recommends \
       /packages/runtime/"$TARGETARCH"/*.deb libldap-2.5-0 libsasl2-2 libssl3 libmagic1 \
       fonts-dejavu-core fonts-noto-core ca-certificates nodejs \
    && rm -rf /var/lib/apt/lists/* \
    && python /controls/check_packages.py debian "$TARGETARCH"
WORKDIR /opt/jakh
FROM runtime-base AS python-builder
ARG TARGETARCH
RUN --mount=type=bind,source=debs,target=/packages \
    apt-get update && apt-get install -y --no-install-recommends \
    build-essential /packages/builder/"$TARGETARCH"/*.deb libldap2-dev libsasl2-dev libssl-dev npm \
    && rm -rf /var/lib/apt/lists/*
COPY vendor.lock.json ./
COPY scripts/prepare_source.py ./scripts/
COPY deploy/requirements-jakh.lock.txt ./deploy/
COPY controls/constraints.txt ./deploy/
ADD --checksum=sha256:53b2b33a58b9e0f743d2076b01b5a955a867c044de232aed109d838e45018961 \
    https://nightly.odoo.com/20.0/nightly/src/odoo_20.0.20261012.tar.gz /tmp/odoo.tar.gz
RUN python scripts/prepare_source.py --archive /tmp/odoo.tar.gz --destination /opt/odoo-source \
    && pip install --no-cache-dir -c deploy/constraints.txt -r /opt/odoo-source/odoo-20.0.post20261012/requirements.txt \
    && pip install --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r deploy/requirements-jakh.lock.txt \
    && rm -rf /opt/odoo-source

# This stage is independent of target CPU. Always transform source on the build host.
FROM --platform=$BUILDPLATFORM python:3.12.14-slim-bookworm@sha256:392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e AS framework
WORKDIR /src
COPY checks/bootstrap.lock.txt ./
RUN pip install --no-cache-dir --no-deps --require-hashes --only-binary=:all: -r bootstrap.lock.txt
COPY vendor.lock.json LICENSE COPYRIGHT ./
COPY scripts ./scripts
COPY addons ./addons
COPY deploy/runtime-modules.json ./deploy/runtime-modules.json
COPY checks/assemble.py ./scripts/assemble_role_centre.py
COPY records ./records
ADD --checksum=sha256:53b2b33a58b9e0f743d2076b01b5a955a867c044de232aed109d838e45018961 \
    https://nightly.odoo.com/20.0/nightly/src/odoo_20.0.20261012.tar.gz /tmp/odoo.tar.gz
RUN --network=none python -B scripts/assemble_role_centre.py /tmp/odoo.tar.gz /src/records /jakh-runtime

FROM python-builder AS dependencies
COPY scripts/install_rtlcss.py ./scripts/
COPY deploy/rtlcss /opt/jakh-rtlcss
RUN --network=none python scripts/install_rtlcss.py --bundle /opt/jakh-rtlcss --verify-only \
    && npm ci --prefix /opt/jakh-rtlcss --offline --ignore-scripts --omit=dev --no-audit --no-fund \
    && /opt/jakh-rtlcss/node_modules/.bin/rtlcss --version

FROM runtime-base AS complete
ARG TARGETARCH
COPY --from=dependencies /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=dependencies /usr/local/bin /usr/local/bin
COPY --from=dependencies /opt/jakh-rtlcss /opt/jakh-rtlcss
COPY --from=framework /jakh-runtime /opt/jakh-runtime
COPY --chown=0:0 auxiliary/ /opt/
RUN --network=none --mount=type=bind,source=controls,target=/controls \
    --mount=type=bind,source=checks,target=/checks \
    python -m pip --no-cache-dir --disable-pip-version-check check \
    && python /controls/check_packages.py python "$TARGETARCH" \
    && cd /checks && python -B -c 'from pathlib import Path; import prepare_aux; print(prepare_aux.verify(Path("/opt")))' \
    && python -B /checks/metadata.py "$TARGETARCH"

# Only the finished filesystem is included. No prior JAKH image, controller execution or service data.
FROM scratch AS role-centre
COPY --from=complete / /
ENV PATH="/opt/jakh-rtlcss/node_modules/.bin:/usr/local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    LANG=C.UTF-8 GPG_KEY=7169605F62C751356D054A26A821E680E5FA6305 PYTHON_VERSION=3.12.14 \
    PYTHON_SHA256=5c8462af5790baf43a321a1559dbe0db06d1be4300fb85fb53c40060668e548a \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/jakh-runtime/vendor
LABEL jakh.normal-demo-candidate="20261123" jakh.normal-demo-release="jakh-demo-20261123-r47" \
    org.opencontainers.image.revision="ea6c41f41738f29331c0fe416fff4900af089e43"
WORKDIR /opt/jakh
USER 101:101
EXPOSE 8069
ENTRYPOINT ["python", "/opt/jakh/deploy/container_entrypoint.py"]
CMD ["serve"]
