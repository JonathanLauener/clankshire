#!/bin/sh
# Path of the hook before the rename to Clankshire, still named in settings files of older installs.
# tools/clankshire hooks install replaces such entries with hooks/clankshire-hook.sh.
exec "$(dirname "$0")/clankshire-hook.sh"
