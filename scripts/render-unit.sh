#!/bin/sh
# Render one systemd unit template from systemd/, filling in host paths.
# Usage: scripts/render-unit.sh CHECKOUT_ROOT TEMPLATE DEST
#   TEMPLATE is a file name under CHECKOUT_ROOT/systemd, such as factory.service.in.
# Placeholders: @FACTORY_ROOT@ is the checkout. @SBX@ is the Docker Sandboxes
# program: $SBX if set, else the sbx on PATH, else /usr/bin/sbx.
set -eu

if [ "$#" -ne 3 ]; then
  printf '%s\n' "usage: scripts/render-unit.sh CHECKOUT_ROOT TEMPLATE DEST" >&2
  exit 1
fi

root=$1
template="$root/systemd/$2"
dest=$3

case $2 in
  */* | "") printf '%s\n' "TEMPLATE is a file name, not a path: $2" >&2; exit 1 ;;
esac

if [ ! -f "$template" ]; then
  printf '%s\n' "No systemd/$2 under $root" >&2
  exit 1
fi

if ! command -v awk >/dev/null 2>&1; then
  printf '%s\n' "awk is required to render the units." >&2
  exit 1
fi

sbx=${SBX:-$(command -v sbx 2>/dev/null || printf '%s' /usr/bin/sbx)}

# systemd reads these values inside unit files, where spaces, quotes, percent
# signs and backslashes have meanings. Refuse paths that contain them.
for value in "$root" "$sbx"; do
  case $value in
    /*) ;;
    *) printf '%s\n' "Not an absolute path: $value" >&2; exit 1 ;;
  esac
  case $value in
    *[!A-Za-z0-9/._+@-]*) printf '%s\n' "Path has characters a unit file cannot carry safely: $value" >&2; exit 1 ;;
  esac
done

# ENVIRON passes the values through literally. awk -v would interpret backslashes.
FACTORY_ROOT="$root" SBX_PATH="$sbx" awk '
  function fill(line, tag, value,    out, i) {
    out = ""
    while ((i = index(line, tag)) > 0) {
      out = out substr(line, 1, i - 1) value
      line = substr(line, i + length(tag))
    }
    return out line
  }
  { print fill(fill($0, "@FACTORY_ROOT@", ENVIRON["FACTORY_ROOT"]), "@SBX@", ENVIRON["SBX_PATH"]) }
' "$template" > "$dest"

if grep -E '@[A-Z_]+@' "$dest" >/dev/null 2>&1; then
  printf '%s\n' "Rendered unit still contains a placeholder: $2" >&2
  exit 1
fi
