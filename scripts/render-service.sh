#!/bin/sh
# Render systemd/factory.service.in with CHECKOUT_ROOT substituted.
# Usage: scripts/render-service.sh CHECKOUT_ROOT DEST
set -eu

if [ "$#" -ne 2 ]; then
  printf '%s\n' "usage: scripts/render-service.sh CHECKOUT_ROOT DEST" >&2
  exit 1
fi

root=$1
dest=$2
template="$root/systemd/factory.service.in"

if [ ! -f "$template" ]; then
  printf '%s\n' "No systemd/factory.service.in under $root" >&2
  exit 1
fi

if ! command -v awk >/dev/null 2>&1; then
  printf '%s\n' "awk is required to render the service unit." >&2
  exit 1
fi

# ENVIRON passes the path through literally. awk -v would interpret backslashes.
FACTORY_ROOT="$root" awk '
  BEGIN {
    root = ENVIRON["FACTORY_ROOT"]
    tag = "@FACTORY_ROOT@"
  }
  {
    line = $0
    out = ""
    while (1) {
      i = index(line, tag)
      if (i == 0) {
        print out line
        break
      }
      out = out substr(line, 1, i - 1) root
      line = substr(line, i + length(tag))
    }
  }
' "$template" > "$dest"

if grep -F '@FACTORY_ROOT@' "$dest" >/dev/null 2>&1; then
  printf '%s\n' "Service template still contains @FACTORY_ROOT@." >&2
  exit 1
fi

if ! grep -F -- "$root" "$dest" >/dev/null 2>&1; then
  printf '%s\n' "Rendered service unit is missing the checkout path." >&2
  exit 1
fi
