#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SYSTEMD_DIR="/etc/systemd/system"

install -m 0644 "$ROOT_DIR/deploy/systemd/sbee-backend.service" "$SYSTEMD_DIR/sbee-backend.service"
install -m 0644 "$ROOT_DIR/deploy/systemd/sbee-frontend.service" "$SYSTEMD_DIR/sbee-frontend.service"
install -m 0644 "$ROOT_DIR/deploy/systemd/sbee.target" "$SYSTEMD_DIR/sbee.target"

systemctl daemon-reload
systemctl enable --now sbee.target

echo "Installed and started: sbee.target"
echo "Check status with: systemctl status sbee.target sbee-backend.service sbee-frontend.service"
