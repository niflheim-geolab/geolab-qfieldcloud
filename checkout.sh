#!/usr/bin/env bash
set -euo pipefail
pin=2539535c9d3a73b76d41eea3594dc277f9ea360b
base="$HOME/geolab-qfield"
mkdir -p -m 700 "$base"
cd "$base"
# Root-owned files copied into images must be readable by the runtime user.
umask 022
if [[ ! -e QFieldCloud ]]; then
  git clone --no-checkout https://github.com/opengisch/QFieldCloud.git QFieldCloud
  git -C QFieldCloud checkout --detach "$pin"
  git -C QFieldCloud submodule update --init --recursive
fi
cd QFieldCloud
[[ $(git rev-parse HEAD) == "$pin" ]] || { echo "Existing checkout differs. No switch performed."; exit 1; }
git submodule status --recursive | awk '/^[-+U]/ {print; bad=1} END {exit bad}'
