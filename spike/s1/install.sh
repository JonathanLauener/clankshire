#!/bin/sh
# Copies the S1 spike mods, layouts and generated assets into an instance home.
#   INST=<name> spike/s1/install.sh [mod...]      (default: every mod in spike/s1/mods)
#   LINK=1 ...                                     symlink the mod folder instead of copying it
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
INST=${INST:-s1}
home="$root/.dev/$INST/home"
mkdir -p "$home/mods" "$home/layouts"
mods=${*:-$(ls "$here/mods")}
for m in $mods; do
  rm -rf "$home/mods/$m"
  if [ "${LINK:-0}" = 1 ]; then ln -s "$here/mods/$m" "$home/mods/$m"; else cp -r "$here/mods/$m" "$home/mods/$m"; fi
  [ -f "$here/layouts/$m.json" ] && cp "$here/layouts/$m.json" "$home/layouts/$m.json"
done
echo "install.sh: $mods -> $home"
