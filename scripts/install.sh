#!/bin/sh
# Point systemd at this checkout and enable the factory timer.
# Run as root: sudo ./scripts/install.sh
# Safe to run more than once. Takes no arguments.
set -eu

if [ "$(id -u)" -ne 0 ]; then
  printf '%s\n' "install.sh must be run as root: sudo ./scripts/install.sh" >&2
  exit 1
fi

if ! command -v systemctl >/dev/null 2>&1; then
  printf '%s\n' "systemctl is required (Ubuntu 26.04 with systemd)." >&2
  exit 1
fi

script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || exit
root=$(CDPATH='' cd -- "$script_dir/.." && pwd) || exit

timer_src="$root/systemd/factory.timer"
factory_bin="$root/bin/factory"
render="$script_dir/render-service.sh"

if [ ! -f "$factory_bin" ] || [ ! -f "$render" ] || [ ! -f "$timer_src" ]; then
  printf '%s\n' "Checkout is incomplete (need bin/factory, render-service.sh, and the timer): $root" >&2
  exit 1
fi

chmod 0755 "$factory_bin" "$render"

if ! getent group factory >/dev/null 2>&1; then
  groupadd --system factory
fi

if ! getent passwd factory >/dev/null 2>&1; then
  useradd \
    --system \
    --gid factory \
    --home-dir /var/lib/factory \
    --create-home \
    --shell /usr/sbin/nologin \
    --comment "Software factory service account" \
    factory
fi

install -d -o factory -g factory -m 0750 /var/lib/factory
install -d -o root -g factory -m 0750 /etc/factory

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
sh "$render" "$root" "$tmp"

install -m 0644 "$tmp" /etc/systemd/system/factory.service
install -m 0644 "$timer_src" /etc/systemd/system/factory.timer

systemctl daemon-reload
systemctl enable --now factory.timer

printf '%s\n' "Enabled factory.timer for ${root}."
printf '%s\n' "Schedule: OnCalendar=*:0/15 (change with: systemctl edit factory.timer)."
printf '%s\n' "Logs: journalctl -u factory.service"
