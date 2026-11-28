#!/usr/bin/env bash
# Consumer smoke test for a published release: proves the module works the
# way a consumer uses it — resolved through the Go module proxy, not from
# this checkout — by `go get`-ing the version, building a binary against it
# and exercising runtime API (negotiation, SSE framing).
#
# Canonical invocation: scripts/consumer-smoke.sh [<version>]
# (no argument: the newest v* tag of this checkout).
set -euo pipefail

module=github.com/LarsArtmann/go-daemon

version=${1:-}
if [ -z "$version" ]; then
	version=$(git tag --list 'v*' --sort=-v:refname | head -n 1)
fi
if [ -z "$version" ]; then
	echo "consumer-smoke: no version given and no v* tag found in this checkout" >&2
	exit 2
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

fail() {
	echo "consumer-smoke: $1 stage failed: $2" >&2
	exit 1
}

cd "$work"

# GOWORK=off and an empty GOFLAGS keep the consumer side clean: a stray
# -mod=vendor/-mod=mod from the developer's environment could mask a broken
# release (e.g. resolving from a local vendor dir instead of the proxy).
# GOPROXY/GONOSUMDB stay as configured by the environment.
export GOWORK=off GOFLAGS=

if ! (go mod init example.com/go-daemon-smoke && go get "$module@$version"); then
	fail resolve "could not go get $module@$version through the proxy"
fi
resolved=$(go list -m "$module")
# go list -m prints "module version" (space-separated), not "module@version".
if [ "$resolved" != "$module $version" ]; then
	fail version-check "resolved $resolved, wanted $module@$version"
fi
echo "consumer-smoke: resolved $resolved"

cat >main.go <<'EOF'
package main

import (
	"fmt"
	"net/http"
	"os"
	"strings"

	"github.com/LarsArtmann/go-daemon"

	codec "github.com/larsartmann/go-codec"
)

func main() {
	reqCBOR, _ := http.NewRequest("POST", "/", strings.NewReader("x"))
	reqCBOR.Header.Set("Content-Type", "application/cbor")
	if got := daemon.ResolveRequestCodec(reqCBOR).Encoding(); got != codec.EncodingCBOR {
		fatalf("request codec for application/cbor: got %v, want CBOR", got)
	}
	reqAccept, _ := http.NewRequest("GET", "/", nil)
	reqAccept.Header.Set("Accept", "application/json")
	if got := daemon.ResolveResponseCodec(reqAccept, codec.CBORCodec{}).Encoding(); got != codec.EncodingJSON {
		fatalf("response codec for Accept: application/json: got %v, want JSON", got)
	}
	var dispatched []string
	err := daemon.ParseSSEData(strings.NewReader("data: hello\n\n"), 0, func(d string) {
		dispatched = append(dispatched, d)
	})
	if err != nil {
		fatalf("ParseSSEData: %v", err)
	}
	if len(dispatched) != 1 || dispatched[0] != "hello" {
		fatalf("SSE dispatch: got %q, want exactly one payload %q", dispatched, "hello")
	}
}

func fatalf(f string, a ...any) { fmt.Fprintf(os.Stderr, f+"\n", a...); os.Exit(1) }
EOF

build_run_stage() {
	if ! go build -o smoke .; then
		fail build "go build of the consumer module failed"
	fi
	if ! ./smoke; then
		fail run "./smoke exited non-zero"
	fi
}

build_run_stage

echo "consumer-smoke: $module@$version resolves, builds and runs as a consumer would use it."
