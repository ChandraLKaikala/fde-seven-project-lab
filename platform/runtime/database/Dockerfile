# Upstream gosu 1.20, rebuilt from its exact release commit with a fixed Go runtime.
FROM golang:1.27.5-alpine@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa AS helper
WORKDIR /src
ADD --checksum=sha256:2b70da8a5480fafedc16bb1fc91b572f064d03df736cbd91a616af2f1b66ab51 https://codeload.github.com/tianon/gosu/tar.gz/29b939aa5bd4dc588af765b8248f6e39150d2565 /tmp/gosu.tar.gz
RUN tar -xzf /tmp/gosu.tar.gz --strip-components=1 \
 && go mod download && go mod verify \
 && CGO_ENABLED=0 go build -mod=readonly -trimpath -buildvcs=false -o /out/gosu . \
 && /out/gosu --version | grep -F '1.20 (go1.27.5 '

FROM mongo:7@sha256:2e7d41a1f44c2298ee549ab9be485f1e09fc80864b39d55b2a738d7bd8651208 AS db-mongo
COPY --from=helper /out/gosu /usr/local/bin/gosu
ENV GOSU_VERSION=1.20
# Match docker-library/mongo's standalone bundle and /js-yaml.js symlink.
ENV JSYAML_VERSION=3.15.3 \
    JSYAML_CHECKSUM=2935a6dadf0f418f6a681db130799079688b368a2e568ca44fcb55f11c8bd5af
ADD --checksum=sha256:2935a6dadf0f418f6a681db130799079688b368a2e568ca44fcb55f11c8bd5af https://registry.npmjs.org/js-yaml/-/js-yaml-3.15.3.tgz /tmp/js-yaml.tgz
RUN test "$(gosu mongodb id -u)" = "$(id -u mongodb)" \
 && tar -xzf /tmp/js-yaml.tgz --strip-components=1 -C /opt/js-yaml package/dist/js-yaml.js package/package.json \
 && rm /tmp/js-yaml.tgz \
 && test "$(readlink -f /js-yaml.js)" = /opt/js-yaml/dist/js-yaml.js

FROM postgres:16-alpine@sha256:e7642ac3e515e24afb33f63eb6a21f3326e4c0ae6110129f5ef206ee48502c93 AS db-postgres
COPY --from=helper /out/gosu /usr/local/bin/gosu
RUN apk upgrade --no-cache busybox busybox-binsh ssl_client \
 && test "$(gosu postgres id -u)" = "$(id -u postgres)"

FROM pgvector/pgvector:pg16@sha256:e6d8e5e37ceb25639628e11ca011b90ff6f2b7beb9c2698b2575f3b0038a4c30 AS db-vector
COPY --from=helper /out/gosu /usr/local/bin/gosu
# Only update installed OS packages within Trixie. Do not change PostgreSQL or pgvector.
RUN apt-get -o APT::Update::Error-Mode=any update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --only-upgrade --no-install-recommends \
      libc6 libc-bin libc-l10n locales libxml2 libzstd1 zstd passwd login.defs \
 && rm -rf /var/lib/apt/lists/* \
 && test "$(gosu postgres id -u)" = "$(id -u postgres)"
