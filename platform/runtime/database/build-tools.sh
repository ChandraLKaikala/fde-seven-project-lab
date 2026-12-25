#!/bin/sh
# Matches mongo-tools 100.20.1 buildscript/build.go on Linux with the
# release's default GSSAPI and failpoint tags and position-independent code.
set -eu
revision=99fd6bc7140e31e0287a9b4ef7e03194d834c7f0
version=100.20.1+lab.1
go version | grep -F ' go1.27.5 '
# Apply only the dependency set required by x/net. The 7 new module
# checksums (module and go.mod each) are pinned separately from upstream.
cat mongo-tools.sum >> go.sum
modules=$(awk '$2 !~ /\// {print $1 "@" $2}' mongo-tools.sum)
for module in $modules; do
    go mod edit -require="$module"
done
# Keep the release's third-party notices valid. Review changed licenses
# before accepting a future dependency bump.
cache=$(go env GOMODCACHE)
for module in $modules; do
    go mod download "$module"
    cmp "vendor/${module%@*}/LICENSE" "$cache/$module/LICENSE"
done
mkdir -p /out/bin /out/docs
for tool in bsondump mongoimport mongoexport mongodump mongorestore mongofiles mongostat mongotop; do
    go build -mod=readonly -trimpath -buildvcs=false -buildmode=pie \
        -tags=gssapi,failpoints -ldflags "-X main.VersionStr=$version -X main.GitCommit=$revision" \
        -o "/out/bin/$tool" "./$tool/main/$tool.go"
    go version -m "/out/bin/$tool" | grep -E 'golang.org/x/net[[:space:]]+v0\.65\.0[[:space:]]'
done
go mod verify
cp LICENSE.md THIRD-PARTY-NOTICES mongo-tools.sum /out/docs/
cp /usr/share/common-licenses/Apache-2.0 /out/docs/
cp /usr/local/go/LICENSE /out/docs/Go-LICENSE
printf '%s\n' "Lab rebuild $version of https://github.com/mongodb/mongo-tools/tree/$revision" \
    'Built with Go 1.27.5 and the updated modules in mongo-tools.sum.' > /out/docs/CHANGES
