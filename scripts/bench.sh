#!/usr/bin/env bash
# Builds the binary and prints the M2 measurements with the host they were taken on.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
"${BLOOD:-$HOME/.blood/bin/blood}" build -o "$tmp/blood-bot" >/dev/null
echo "host $(uname -srm)"
echo "cpu $(awk -F': ' '/model name/ {print $2; exit}' /proc/cpuinfo)"
python3 -I scripts/bench.py "$tmp/blood-bot" "$PWD"
