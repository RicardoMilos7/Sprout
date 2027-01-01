#!/usr/bin/env bash
# Replay committed glTF corpus inputs and run bounded coverage-guided sessions.
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$repo"
pkg="$repo/packages/asset_import"
carrot=${CARROT:-${CARROT_BIN:-"$repo/target/ci/carrot"}}
if [[ ! -x "$carrot" ]] && ! command -v "$carrot" >/dev/null 2>&1; then
    echo "Set CARROT or CARROT_BIN to the pinned carrot executable." >&2
    exit 2
fi
seconds=${ASSET_FUZZ_SECONDS:-30}
if [[ ! $seconds =~ ^[1-9][0-9]{0,4}$ ]] || ((seconds > 14400)); then
    echo "ASSET_FUZZ_SECONDS must be between 1 and 14400." >&2
    exit 2
fi
stage=$(mktemp -d)
snapshot() {
    (cd -- "$pkg/fuzz/corpus" && find . -type f -printf '%P\n' | sort)
}
cleanup() {
    if [[ -f "$stage/before" ]]; then
        # Keep the checkout clean: libFuzzer may add generated corpus entries.
        # Crash inputs remain under fuzz/artifacts for the caller/CI to publish.
        while IFS= read -r rel; do
            if [[ -n "$rel" ]] && ! grep -Fxq -- "$rel" "$stage/before"; then
                rm -f -- "$pkg/fuzz/corpus/$rel"
            fi
        done < <(snapshot)
    fi
    rm -rf -- "$stage"
}
trap cleanup EXIT

if [[ -z "${CARROT_HOME:-}" ]]; then
    export CARROT_HOME="$stage/home"
fi
if [[ -z "${CARROT_PACKAGES:-}" && -d "$repo/.toolchain/carrot/packages" ]]; then
    export CARROT_PACKAGES="$repo/.toolchain/carrot/packages"
fi
snapshot > "$stage/before"

# Verify replay dispatch for the committed seeds before starting libFuzzer.
"$carrot" test "$pkg" --fuzz-replay --locked
"$carrot" fuzz "$pkg" gltf_bytes --release --locked --max-time "$seconds" -- \
    -max_len=65536 -rss_limit_mb=2048 -timeout=5 -print_final_stats=1
"$carrot" fuzz "$pkg" gltf_structure --release --locked --max-time "$seconds" -- \
    -max_len=256 -rss_limit_mb=2048 -timeout=5 -print_final_stats=1
