#!/usr/bin/env bash
# End-to-end M2 checks against a local mock provider. No network beyond loopback.
set -euo pipefail
cd "$(dirname "$0")/.."
BLOOD=${BLOOD:-$HOME/.blood/bin/blood}
MOCK_PORT=${MOCK_PORT:-18765}
PORT=${PORT:-17777}
tmp=$(mktemp -d)
pids=()
cleanup() {
    for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done
    rm -rf "$tmp"
}
trap cleanup EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
has() { [[ $1 == *"$2"* ]] || fail "expected '$2' in: $1"; }

"$BLOOD" build -o "$tmp/blood-bot" >/dev/null
bot="$tmp/blood-bot"
python3 -I scripts/mock_llm.py "$MOCK_PORT" "$tmp/upstream.log" & pids+=($!)
touch "$tmp/upstream.log"

provider() { # name path cap_eur
    printf '[providers.%s]\ncap_eur = %s\nbase_url = "http://127.0.0.1:%s/%s/v1"\nmodel = "mock"\ncost_per_1k_tokens_cents = 1\ntimeout_ms = 5000\n' \
        "$1" "$3" "$MOCK_PORT" "$2"
}
provider a ok 1 >"$tmp/ok.toml"
{ provider a down 1; provider b ok 1; } >"$tmp/failover.toml"
provider a ok 0 >"$tmp/broke.toml"
for _ in $(seq 100); do
    (exec 3<>"/dev/tcp/127.0.0.1/$MOCK_PORT") 2>/dev/null && break
    sleep 0.05
done

daemon() { # config
    "$bot" daemon --config "$1" --listen "127.0.0.1:$PORT" 2>"$tmp/daemon.err" & daemon_pid=$!
    pids+=("$daemon_pid")
    for _ in $(seq 100); do
        curl -s "http://127.0.0.1:$PORT/health" >/dev/null && return 0
        sleep 0.02
    done
    fail "daemon did not start: $(cat "$tmp/daemon.err")"
}
stop_daemon() { kill "$daemon_pid"; wait "$daemon_pid" 2>/dev/null || true; }
post() { curl -s -w ' %{http_code}' -H 'Content-Type: application/json' -d "$1" "http://127.0.0.1:$PORT/v1/chat"; }

# 1: health
daemon "$tmp/ok.toml"
health=$(curl -s -w ' %{http_code}' "http://127.0.0.1:$PORT/health")
has "$health" ' 200'
has "$health" '"ok":true'
[[ $health =~ \"rss_kib\":([0-9]+) ]] && ((BASH_REMATCH[1] > 0)) || fail "no rss: $health"
stop_daemon
echo "ok 1 health $health"

# 2: incremental streaming. The mock waits 200 ms between chunks.
start=$(date +%s%N)
first=""
while IFS= read -r -d ' ' word; do
    [[ -n $first ]] || first=$((($(date +%s%N) - start) / 1000000))
done < <("$bot" chat --config "$tmp/ok.toml" --prompt hi --stream)
total=$((($(date +%s%N) - start) / 1000000))
((total - first >= 300)) || fail "not incremental: first=${first}ms total=${total}ms"
out=$("$bot" chat --config "$tmp/ok.toml" --prompt hi --stream)
has "$out" 'hello from ok'
has "$out" '[provider=a failovers=0'
echo "ok 2 stream first=${first}ms total=${total}ms"

# 3: failover and tripped breaker
daemon "$tmp/failover.toml"
: >"$tmp/upstream.log"
r=$(post '{"prompt":"hi"}')
has "$r" '"provider":"b","failovers":1'
has "$r" ' 200'
status=$(curl -s "http://127.0.0.1:$PORT/status")
has "$status" '"breaker_state":"open"'
r=$(post '{"prompt":"hi"}')
has "$r" '"provider":"b","failovers":0'
[[ $(grep -c '^down$' "$tmp/upstream.log") == 1 ]] || fail "open breaker was called again"
stop_daemon
out=$("$bot" chat --config "$tmp/failover.toml" --prompt hi --stream --json)
has "$out" '"provider":"b","failovers":1'
echo "ok 3 failover"

# 4: tool round trip, both modes
daemon "$tmp/ok.toml"
r=$(post '{"prompt":"use a tool"}')
has "$r" 'tool said \"pong\"'
has "$r" '"tool_calls":["echo_tool"]'
stop_daemon
out=$("$bot" chat --config "$tmp/ok.toml" --prompt "use a tool" --stream)
has "$out" 'tool said "pong"'
echo "ok 4 tool loop"

# 5: budget cap fails closed with no upstream call
daemon "$tmp/broke.toml"
: >"$tmp/upstream.log"
r=$(post '{"prompt":"hi"}')
has "$r" ' 402'
has "$r" 'budget exceeded'
stop_daemon
rc=0
"$bot" chat --config "$tmp/broke.toml" --prompt hi >/dev/null 2>&1 || rc=$?
[[ $rc == 2 ]] || fail "over budget chat exit $rc"
[[ ! -s "$tmp/upstream.log" ]] || fail "upstream was called while over budget"
echo "ok 5 budget"

# 6: built-in console and its same-origin rule
daemon "$tmp/ok.toml"
for path in / /ui; do
    code=$(curl -s -o "$tmp/ui.html" -w '%{http_code} %{content_type}' "http://127.0.0.1:$PORT$path")
    has "$code" '200 text/html; charset=utf-8'
    has "$(<"$tmp/ui.html")" 'Blood Bot Console'
done
from() { curl -s -w ' %{http_code}' -H 'Content-Type: application/json' -H "Origin: $1" -d '{"prompt":"hi"}' "http://127.0.0.1:$PORT/v1/chat"; }
has "$(from "http://127.0.0.1:$PORT")" ' 200'
has "$(from "http://evil.example")" ' 403'
stop_daemon
# The console claims these modules declare no effects.
if grep -n "needs " src/config.blood src/router.blood src/output.blood src/protocol.blood src/ui.blood; then
    fail "a pure module declares effects"
fi
echo "ok 6 console"
echo "M2 e2e: 6/6 passed"
