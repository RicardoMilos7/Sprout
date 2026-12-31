#!/usr/bin/env bash
# Independent native runner: no compiler/source tree, never modifies user data.
set -euo pipefail
# --unsigned installs a rehearsal image: ad hoc signatures, no publisher and no ticket.
unsigned=
if [[ "$1" == --unsigned ]]; then unsigned=1; shift; fi
dmg=$1
if [[ -n "$unsigned" ]]; then
  [[ "$dmg" == *-unsigned.dmg ]]
else
  fingerprint=${SPROUT_MAC_TEAM_ID:?Expected notarized publisher Team ID}
  [[ "$fingerprint" =~ ^[A-Z0-9]{10}$ ]]
  xcrun stapler validate "$dmg"
  spctl --assess --type open --context context:primary-signature "$dmg"
  codesign --verify --strict "$dmg"
  test "$(codesign -dv --verbose=4 "$dmg" 2>&1 | sed -n 's/^TeamIdentifier=//p')" = "$fingerprint"
fi
mount=$(mktemp -d)
dest="$HOME/Applications/Sprout Studio.app"
test ! -e "$dest"
mkdir -p "$HOME/Applications"
hdiutil attach -nobrowse -readonly -mountpoint "$mount" "$dmg"
trap 'hdiutil detach "$mount" || true' EXIT
ditto "$mount/Sprout Studio.app" "$dest"
hdiutil detach "$mount"
trap - EXIT
codesign --verify --deep --strict "$dest"
if [[ -z "$unsigned" ]]; then
  spctl --assess --type execute "$dest"
  test "$(codesign -dv --verbose=4 "$dest" 2>&1 | sed -n 's/^TeamIdentifier=//p')" = "$fingerprint"
fi
# Exercise the real .app entry, not only its SDK relative launcher.
"$dest/Contents/MacOS/SproutStudio" --help > /dev/null
python3 "$(dirname "$0")/check_install.py" "$dest/Contents/Resources/engine" --windows --gpu --require-notices --require-archives
# Only the bundle this fresh runner installed; no saved projects or settings.
python3 -c 'import shutil,sys;shutil.rmtree(sys.argv[1])' "$dest"
test ! -e "$dest"
