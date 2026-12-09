#!/bin/sh
# Local checks: ShellCheck, bin/factory smoke test, systemd-analyze verify.
# Usage, from anywhere: ./scripts/check.sh
set -eu

script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || exit
root=$(CDPATH='' cd -- "$script_dir/.." && pwd) || exit
cd "$root" || exit

if ! command -v shellcheck >/dev/null 2>&1; then
  printf '%s\n' "shellcheck is required (sudo apt install shellcheck)." >&2
  exit 1
fi

if ! command -v systemd-analyze >/dev/null 2>&1; then
  printf '%s\n' "systemd-analyze is required (systemd on Ubuntu 26.04)." >&2
  exit 1
fi

if ! command -v git >/dev/null 2>&1; then
  printf '%s\n' "git is required for the smoke test." >&2
  exit 1
fi

printf '%s\n' "shellcheck"
shellcheck \
  bin/factory \
  scripts/check.sh \
  scripts/install.sh \
  scripts/render-service.sh \
  scripts/uninstall.sh

version=$(sed -n 's/^VERSION=//p' bin/factory)
if ! commit=$(git rev-parse --short=12 HEAD 2>/dev/null); then
  printf '%s\n' "smoke test needs a git checkout." >&2
  exit 1
fi
test -n "$version"
test -n "$commit"

# $1 is one stdout line from bin/factory.
smoke() {
  line=$1
  printf '%s\n' "$line"
  stamp=$(printf '%s\n' "$line" | cut -c1-20)
  rest=$(printf '%s\n' "$line" | cut -c21-)
  printf '%s\n' "$stamp" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$'
  test "$rest" = " factory version=${version} commit=${commit} no work to do"
}

printf '%s\n' "smoke test"
smoke "$("$root/bin/factory")"
smoke "$(CDPATH='' cd /tmp && "$root/bin/factory")"

printf '%s\n' "systemd-analyze verify"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scripts/render-service.sh "$root" "$tmp/factory.service"
cp systemd/factory.timer "$tmp/factory.timer"
systemd-analyze verify "$tmp/factory.service" "$tmp/factory.timer"

printf '%s\n' "ok"
