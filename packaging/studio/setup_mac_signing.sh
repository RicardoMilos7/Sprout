#!/usr/bin/env bash
# Executed only in the ephemeral protected signing job. No certificates,
# credentials, keychains or notary inputs are archived or placed in the tree.
set -euo pipefail
umask 077
: "${MAC_P12_B64:?Missing protected Developer ID certificate}" "${MAC_P12_PASSWORD:?}" "${MAC_NOTARY_P8_B64:?}" "${MAC_NOTARY_KEY_ID:?}" "${MAC_NOTARY_ISSUER:?}"
dir=$(mktemp -d "$RUNNER_TEMP/sprout-sign.XXXX")
p12="$dir/id.p12"; key="$dir/AuthKey.p8"; chain="$dir/sprout.keychain-db"
printf '%s' "$MAC_P12_B64" | base64 -D > "$p12"
printf '%s' "$MAC_NOTARY_P8_B64" | base64 -D > "$key"
password=$(openssl rand -hex 32)
security create-keychain -p "$password" "$chain"
security set-keychain-settings -lut 7200 "$chain"
security unlock-keychain -p "$password" "$chain"
security import "$p12" -k "$chain" -P "$MAC_P12_PASSWORD" -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$password" "$chain" >/dev/null
# Retain the existing search list (including Apple's trust/keychain state).
chains=()
while IFS= read -r line; do chains+=("$(printf %s "$line" | sed -E 's/^[[:space:]]*"//; s/"[[:space:]]*$//')"); done < <(security list-keychains -d user)
security list-keychains -d user -s "$chain" "${chains[@]}"
security default-keychain -d user -s "$chain"
xcrun notarytool store-credentials sprout-notary --key "$key" --key-id "$MAC_NOTARY_KEY_ID" --issuer "$MAC_NOTARY_ISSUER" --keychain "$chain"
printf 'SPROUT_NOTARY_PROFILE=sprout-notary\n' >> "$GITHUB_ENV"
# The temporary runner holds the keychain only for this job; delete import
# inputs immediately. The next step uses credentials by profile name only.
rm -f -- "$p12" "$key"
