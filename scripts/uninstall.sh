#!/bin/sh
# Remove the factory systemd units.
# Run as root: sudo ./scripts/uninstall.sh
# Safe to run more than once. Leaves the factory user, /var/lib/factory,
# and /etc/factory in place.
set -eu

if [ "$(id -u)" -ne 0 ]; then
  printf '%s\n' "uninstall.sh must be run as root: sudo ./scripts/uninstall.sh" >&2
  exit 1
fi

if ! command -v systemctl >/dev/null 2>&1; then
  printf '%s\n' "systemctl is required (Ubuntu 26.04 with systemd)." >&2
  exit 1
fi

# Missing units are a successful no-op. A systemd that is actually down
# still fails at daemon-reload below.
systemctl disable --now factory.timer >/dev/null 2>&1 || true
systemctl stop factory.service >/dev/null 2>&1 || true

rm -f /etc/systemd/system/factory.service /etc/systemd/system/factory.timer
rm -rf /etc/systemd/system/factory.service.d /etc/systemd/system/factory.timer.d

systemctl daemon-reload
systemctl reset-failed factory.service factory.timer >/dev/null 2>&1 || true

printf '%s\n' "Removed factory systemd units."
printf '%s\n' "Left in place: user factory, /var/lib/factory, and /etc/factory."
