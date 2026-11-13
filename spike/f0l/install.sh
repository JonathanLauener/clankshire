#!/bin/sh
# spike/f0l/install.sh <INST>: copy only the f0lnet and f0ltoast mods and layout into that instance's home (no other spikes).
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
home="$root/.dev/$1/home"
mkdir -p "$home/mods" "$home/layouts"
rm -rf "$home/mods/f0lnet" "$home/mods/f0ltoast"
cp -r "$root/spike/f0l/mods/f0lnet" "$root/spike/f0l/mods/f0ltoast" "$home/mods/"
cp "$root/spike/f0l/layouts/f0lnet.json" "$home/layouts/"
echo "f0l: f0lnet installed into $home"
