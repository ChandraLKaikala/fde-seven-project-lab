# Upstream gosu 1.20, rebuilt from its exact release commit with a fixed Go runtime.
FROM golang:1.27.5-alpine@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa AS helper
WORKDIR /src
ADD --checksum=sha256:2b70da8a5480fafedc16bb1fc91b572f064d03df736cbd91a616af2f1b66ab51 https://codeload.github.com/tianon/gosu/tar.gz/29b939aa5bd4dc588af765b8248f6e39150d2565 /tmp/gosu.tar.gz
RUN tar -xzf /tmp/gosu.tar.gz --strip-components=1 \
 && go mod download && go mod verify \
 && CGO_ENABLED=0 go build -mod=readonly -trimpath -buildvcs=false -o /out/gosu . \
 && /out/gosu --version | grep -F '1.20 (go1.27.5 '

# Use the same Ubuntu libraries as the runtime for CGO and Kerberos.
FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS compiler
FROM mongo:7@sha256:2e7d41a1f44c2298ee549ab9be485f1e09fc80864b39d55b2a738d7bd8651208 AS mongo-tools
COPY --from=compiler /usr/local/go /usr/local/go
ENV PATH=/usr/local/go/bin:${PATH} GOTOOLCHAIN=local CGO_ENABLED=1
WORKDIR /build
RUN apt-get -o Dir::Etc::sourceparts=- -o APT::Update::Error-Mode=any update \
 && DEBIAN_FRONTEND=noninteractive apt-get -o Dir::Etc::sourceparts=- install -y --no-install-recommends gcc libc6-dev libkrb5-dev diffutils
ADD --checksum=sha256:f7cf82a58c73bbf5ebe80a1fba787dc0b75d481c6e8b31a81e30cce10efc4086 https://codeload.github.com/mongodb/mongo-tools/tar.gz/99fd6bc7140e31e0287a9b4ef7e03194d834c7f0 /tmp/tools.tar.gz
RUN tar -xzf /tmp/tools.tar.gz --strip-components=1
COPY mongo-tools.sum build-tools.sh ./
RUN sh build-tools.sh

FROM mongo:7@sha256:2e7d41a1f44c2298ee549ab9be485f1e09fc80864b39d55b2a738d7bd8651208 AS db-mongo
COPY --from=mongo-tools /out/bin/ /usr/bin/
COPY --from=mongo-tools /out/docs/ /usr/share/doc/mongo-tools-lab/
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

# Match the server ABI exactly. Keep build tools out of the runtime image.
FROM db-postgres AS vector-build
ADD --checksum=sha256:da29e434fa3eca443878bd6f7995b1ed9479130185a83d5e8dd7214e940dc247 https://codeload.github.com/pgvector/pgvector/tar.gz/5ffa949c3f286ec8fe3b37ec4c17dd24d2522afc /tmp/vector.tar.gz
WORKDIR /src
RUN apk add --no-cache build-base \
 && tar -xzf /tmp/vector.tar.gz --strip-components=1 \
 && make OPTFLAGS= with_llvm=no \
 && make OPTFLAGS= with_llvm=no DESTDIR=/out install \
 && test -s "/out$(pg_config --pkglibdir)/vector.so" \
 && test -s "/out$(pg_config --sharedir)/extension/vector--1.0.0.sql" \
 && cp LICENSE /out/usr/local/share/pgvector-LICENSE

FROM db-postgres AS db-vector
COPY --from=vector-build /out/ /
