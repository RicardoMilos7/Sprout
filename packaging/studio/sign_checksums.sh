#!/usr/bin/env bash
# Run only after all fresh native install/start/remove checks, in a protected
# environment. The trusted public key (not a key fetched from the network)
# must contain exactly the expected primary identity.
set -euo pipefail
umask 077
: "${SPROUT_GPG_PRIVATE_KEY:?}" "${SPROUT_GPG_PASSPHRASE:?}" "${SPROUT_GPG_FINGERPRINT:?}"
[[ "$SPROUT_GPG_FINGERPRINT" =~ ^[0-9A-F]{40}$ ]]
v=$1; dir=$2; public=$3
python3 "$(dirname "$0")/manifest.py" write "$v" "$dir"
export GNUPGHOME
GNUPGHOME=$(mktemp -d)
trap 'gpgconf --kill gpg-agent || true; rm -rf -- "$GNUPGHOME"' EXIT
fp=$(gpg --no-options --batch --show-keys --with-colons "$public" | awk -F: '$1=="pub"{nextf=1; next} nextf&&$1=="fpr"{print $10; nextf=0}')
test "$fp" = "$SPROUT_GPG_FINGERPRINT"
printf '%s\n' "$SPROUT_GPG_PRIVATE_KEY" | gpg --no-options --batch --import >/dev/null
gpg --no-options --batch --pinentry-mode loopback --passphrase-fd 3 \
    --local-user "$fp" --armor --detach-sign --output "$dir/SHA256SUMS.asc" "$dir/SHA256SUMS" 3<<<"$SPROUT_GPG_PASSPHRASE"
gpg --no-options --dearmor --output "$GNUPGHOME/trusted.gpg" "$public"
gpgv --keyring "$GNUPGHOME/trusted.gpg" "$dir/SHA256SUMS.asc" "$dir/SHA256SUMS"
python3 "$(dirname "$0")/manifest.py" check "$v" "$dir"
