#!/bin/sh
# Checks for a Linux host or CI: ShellCheck, a smoke test of bin/factory, and
# systemd-analyze verify on the rendered units. Unit tests are `mise run test`.
# Usage, from anywhere: ./scripts/check.sh
set -eu

script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || exit
root=$(CDPATH='' cd -- "$script_dir/.." && pwd) || exit
cd "$root" || exit

for tool in shellcheck python3; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    printf '%s\n' "$tool is required." >&2
    exit 1
  fi
done

printf '%s\n' "shellcheck"
shellcheck bin/factory scripts/check.sh scripts/install.sh scripts/render-unit.sh scripts/uninstall.sh

printf '%s\n' "smoke test"
# The entry point must start from any directory and describe its commands.
(CDPATH='' cd / && "$root/bin/factory" --help) | grep -q "dispatch"
# With no configuration it must fail in one line, not with a traceback.
if output=$(FACTORY_CONFIG=/nonexistent/factory.toml "$root/bin/factory" check 2>&1); then
  printf '%s\n' "factory check succeeded without a configuration." >&2
  exit 1
fi
printf '%s\n' "$output" | grep -q "no factory configuration"
if printf '%s\n' "$output" | grep -q "Traceback"; then
  printf '%s\n' "factory check printed a traceback." >&2
  exit 1
fi

printf '%s\n' "render units"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for unit in factory.service factory-run@.service factory-sandboxd.service; do
  SBX=/usr/bin/sbx scripts/render-unit.sh "$root" "$unit.in" "$tmp/$unit"
done
cp systemd/factory.timer "$tmp/factory.timer"

if command -v systemd-analyze >/dev/null 2>&1; then
  printf '%s\n' "systemd-analyze verify"
  # The run unit is a template; verify one instance of it.
  cp "$tmp/factory-run@.service" "$tmp/factory-run@example--project.service"
  systemd-analyze verify "$tmp/factory.service" "$tmp/factory.timer" \
    "$tmp/factory-sandboxd.service" "$tmp/factory-run@example--project.service"
else
  printf '%s\n' "systemd-analyze not found; skipped unit verification (run this on Linux)."
fi

printf '%s\n' "ok"
