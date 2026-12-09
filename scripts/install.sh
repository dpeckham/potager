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

factory_bin="$root/bin/factory"
render="$script_dir/render-unit.sh"
timer_src="$root/systemd/factory.timer"
polkit_src="$root/polkit/50-factory.rules"
units="factory.service factory-run@.service factory-sandboxd.service"

for needed in "$factory_bin" "$render" "$timer_src" "$polkit_src" "$root/src/factory/cli.py"; do
  if [ ! -f "$needed" ]; then
    printf '%s\n' "Checkout is incomplete, missing: $needed" >&2
    exit 1
  fi
done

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

# Docker Sandboxes runs each agent in a microVM, which needs the KVM device.
if getent group kvm >/dev/null 2>&1; then
  usermod -aG kvm factory
else
  printf '%s\n' "Warning: no kvm group. Sandboxes will not start until KVM is installed." >&2
fi

install -d -o factory -g factory -m 0750 /var/lib/factory
install -d -o root -g factory -m 0750 /etc/factory

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for unit in $units; do
  sh "$render" "$root" "$unit.in" "$tmp/$unit"
done
for unit in $units; do
  install -m 0644 "$tmp/$unit" "/etc/systemd/system/$unit"
done
install -m 0644 "$timer_src" /etc/systemd/system/factory.timer

# The dispatcher runs as factory and asks systemd to start a project's run.
# This rule allows exactly that. Without polkit the dispatcher cannot start runs.
if [ -d /etc/polkit-1/rules.d ]; then
  install -m 0644 "$polkit_src" /etc/polkit-1/rules.d/50-factory.rules
else
  printf '%s\n' "Warning: polkit is not installed. The dispatcher will not be able to start runs." >&2
fi

systemctl daemon-reload
systemctl enable --now factory.timer

printf '%s\n' "Enabled factory.timer for ${root}."
printf '%s\n' "Schedule: OnCalendar=*:0/15 (change with: systemctl edit factory.timer)."
printf '%s\n' "Logs: journalctl -u factory.service, and journalctl -u 'factory-run@*' for project runs."
