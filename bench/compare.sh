#!/usr/bin/env bash
# Builds the release binary and measures it against Python 3 and Node.js.
# Needs GNU time (Linux) or BSD time (macOS) for peak RSS; override with TIME_BIN=/path/to/time.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"

TIME_BIN="${TIME_BIN:-/usr/bin/time}"
if [ ! -x "$TIME_BIN" ]; then
    echo "error: $TIME_BIN not found; install GNU time or set TIME_BIN" >&2
    exit 1
fi

blood build -o /tmp/blood-bot >&2
python3 -I bench/measure.py /tmp/blood-bot "$TIME_BIN"
