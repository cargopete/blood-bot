# blood-bot

Single-binary, sub-5ms cold-start local AI agent daemon and multi-LLM router written in Blood.

## Goals

- Sub-5ms cold start and ~2 MB RSS footprint (Linux, macOS, Raspberry Pi 4).
- Multi-LLM provider router (Claude, Codex, DeepSeek, Kimi, Grok) with monthly budget caps, in-flight holds, and circuit breakers.
- Local tool execution loop (shell + JSON-RPC/MCP stdio tools) and cron/routine runner.
- Verified with unit, property, and head-to-head cold-start, RSS, and tool-dispatch benchmarks against Python and Node agent loops.

## Milestones

- **M0**: Repository scaffold, architecture, security boundaries, and verification checklist.
- **M1**: Pure-Blood `blood-bot` binary: TOML/JSON config parser, multi-LLM router (`route`, `status`, `check`) with budget caps + circuit breakers, local tool dispatcher (`exec`, `run-tools`), and honest cold-start/RSS/tool-dispatch benchmarks vs Python/Node.
- **M2**: Live OpenAI-compatible streaming client with failover, tool-call loop and local HTTP daemon. An MCP stdio client is not included yet.
- **M3**: Cron/routine scheduler daemon + drop-in replacement for fleet `router.py` + Raspberry Pi 4 ARM64 release binary.

## Quick start

```sh
export PATH="$HOME/.blood/bin:$PATH"   # tested with blood 0.0.22
blood build -o /tmp/blood-bot
/tmp/blood-bot version
/tmp/blood-bot status --config examples/router.toml
/tmp/blood-bot route --config examples/router.toml --kind code --owner acme --repo web
/tmp/blood-bot run-tools --script examples/tools_10.jsonl
```

## Router

The config is a small TOML subset (see `examples/router.toml`). Every provider section needs all of
`enabled`, `cap_eur`, `stop_frac`, `hold_eur`, `spent_eur`, `inflight`, `breaker_state`,
`cooldown_until` and `forbidden_for`. Missing, duplicate, unknown or malformed entries reject the
whole file and nothing is routed.

For each provider in `order.<kind>`, the checks run in this order:

1. `forbidden_for`: case-insensitive substring of `owner/repo`. Without `--repo`, every provider
   that has any pattern is skipped (`forbidden_for:repo_unknown`).
2. `enabled`.
3. Breaker: `open` is skipped until `now >= cooldown_until`, then treated as `half-open`, which
   allows a call only when `inflight` is 0.
4. Budget: `cap_eur > 0` and `spent_eur + (inflight + 1) * hold_eur <= cap_eur * stop_frac`,
   computed in integer micro-euros. `headroom` is what remains under the stop line after this hold.

`route` is read-only. The caller owns the ledger: it must record the in-flight hold, the spend and
any breaker change before the next call, and serialise concurrent callers.

Exit codes: 0 routed, 2 usage error or no eligible provider, 1 config, route or I/O error.

## Tool loop

`run-tools` runs one call per line and writes one result line per call. A failed call reports
`"ok":false` and the batch continues; the exit code stays 0.

| Tool | Args | Notes |
|---|---|---|
| `read_file` | `path` | regular UTF-8 files up to 1 MiB |
| `list_dir` | `path` | sorted by name |
| `stat_file` | `path` | does not follow symlinks |
| `echo` | `value` | |
| `mcp_frame` | `method`, optional `id`, `params` | builds a newline-terminated JSON-RPC 2.0 message; does not send it |
| `shell` | `command`, optional `args` | only `echo`, `pwd`, `uname`, `true`, `false`, by absolute path, no shell, 5 s timeout |

M1 limits: `read_file`, `list_dir` and `stat_file` accept any path the process user can access, so
only run scripts you trust. Only `shell` has a wall-clock timeout.

## Live chat and daemon (M2)

```sh
export DEEPSEEK_API_KEY=...   # named by api_key_env in the config
/tmp/blood-bot chat --config examples/blood-bot.toml --prompt "hello" --stream
/tmp/blood-bot daemon --config examples/blood-bot.toml --listen 127.0.0.1:7777
curl -s -H 'Content-Type: application/json' -d '{"prompt":"hello"}' http://127.0.0.1:7777/v1/chat
```

Any OpenAI-compatible Chat Completions endpoint works. A provider with a `base_url` needs only
`cap_eur` and `model`; `api_key_env`, `cost_per_1k_tokens_cents` and `timeout_ms` are optional.
Providers are tried in `order.<kind>` (`--kind`, default `code`), or in file order when there is no
such entry. HTTP 429, 5xx, connection errors, timeouts and malformed answers open that provider's
breaker for 30 s and the same request moves to the next one. Other 4xx answers are returned as
errors. A stream that breaks after text was printed is not retried.

`GET /` (alias `GET /ui`) is a built-in web console compiled into the binary (`src/ui.blood`): chat,
tool calls, failover and budget alerts, breaker cards and live RSS. It loads nothing from outside
the daemon. Open `http://127.0.0.1:7777/` once the daemon is up. Replies appear when complete.

`GET /health` and `GET /status` report uptime, RSS, and the ledger and breaker state.
`POST /v1/chat` answers 402 without any upstream call when the budget is the only thing blocking.

Upstream calls go through `/usr/bin/curl` (Blood 0.0.22 std is used for the local server only).
The URL, key and body are passed on curl's stdin, never on its command line.

Limits:

- Spend and breaker state live in memory. A restart or a new `chat` run starts from the config.
- The budget is checked before each call, so one call can overshoot the cap by its own cost.
  Set `hold_eur` to the largest expected call cost to prevent that.
- Token counts come from the provider's `usage`; without it they are estimated from bytes.
- The daemon has no authentication, binds `127.0.0.1` only, refuses any `Origin` but its own
  console's, and serves one connection at a time, so a running chat pauses the console's polling.
- The model is offered `echo`, `shell` and `mcp_frame`. `chat --allow-fs` also offers `read_file`,
  `list_dir` and `stat_file`, which can send any readable file to the provider. The daemon never
  offers them.
- Providers with `forbidden_for` patterns are skipped, because a chat names no repository.

## M2 measurements

Reproduce with `bash scripts/bench.sh`. Measured 2026-12-25 on the ThinkPad (Linux 6.12.94,
i9-13980HX), against a loopback mock provider. Shared host, so expect variation.

| Measure | Value |
|---|---|
| binary size | 880000 bytes |
| cold start (`version`, n=50, median) | 0.57 ms |
| 10-tool batch (n=50, median) | 2.94 ms |
| daemon start to first `/health` (n=20, median) | 1.75 ms |
| daemon idle `VmRSS` | 2464 KiB |
| daemon `VmRSS` after 20 tool-loop chats | 2564 KiB |
| `/health` latency p50 / p95 (n=500) | 0.210 / 0.306 ms |

RSS covers the daemon only, not the short-lived `curl` child.

## Benchmarks

Reproduce with `bash bench/compare.sh` (set `TIME_BIN` if GNU time is not at `/usr/bin/time`; on the
host below it was unpacked from the Debian `time` 1.9 package without installing it).

Measured 2026-12-24 on Debian GNU/Linux 13. The host was shared and busy, so expect different
absolute numbers elsewhere. "Cold start" means a new process with a warm page cache. The Python
cold-start line imports `json`, `tomllib`, `urllib.request` and `subprocess`, while the Node line
imports nothing, so the two are not equivalent workloads. Three of the ten batch calls spawn a child
process. `bench/tools_10.py` and `bench/tools_10.js` cover the calls in the example script, and the
harness refuses to report if their results differ from blood-bot.

```text
host: Linux 6.12.94+deb13-amd64 x86_64
cpu: 13th Gen Intel(R) Core(TM) i9-13980HX (32 logical CPUs)
load average at start: 8.87, 12.49, 16.51
python: Python 3.13.5; node: v26.7.0
blood-bot binary: 695680 bytes
parity: all runtimes returned identical results for the 10 calls

Cold start (n=30, 3 warm-up runs discarded)
runtime     median ms     p95 ms  peak RSS KiB (median)
blood-bot        0.94       1.05                   1944
python3         53.48      66.90                  20530
node            28.12      33.76                  45150

10-tool-call batch, end to end (n=30, 3 warm-up runs discarded)
runtime     median ms     p95 ms  peak RSS KiB (median)
blood-bot        2.90       3.13                   1966
python3         27.85      32.87                  11286
node            33.11      38.97                  47580
```

## Compiler-enforced sandboxing (`needs`)

Blood enforces OS capabilities at compile time via `needs` clauses:

| Module | `needs` | Role |
|---|---|---|
| `src/config.blood` | none | config parsing |
| `src/router.blood` | none | policy gate, budget caps, circuit breaker, failover selection |
| `src/output.blood` | none | JSON serialization |
| `src/protocol.blood` | none | chat request builder, JSON/SSE/tool-call parsing, HTTP/1.1 framing |
| `src/ui.blood` | none | the console page as one string constant |
| `src/llm.blood` | `Fs`, `Process`, `Clock`, `Env`, `Stdio` | `curl` child process, API key lookup, tool loop |
| `src/daemon.blood` | `Net`, `Fs`, `Process`, `Clock`, `Env`, `Stdio` | loopback TCP server |
| `src/tools.blood` | `Fs`, `Process`, `Clock`, `Stdio` | local tools |
| `src/main.blood` | `Fs`, `Process`, `Clock`, `Env`, `Stdio`, `Net` | CLI wiring |

The first five modules cannot touch the filesystem, network, clock, environment or child processes,
and the compiler checks this. Verify with
`grep -rn "needs " src/config.blood src/router.blood src/output.blood src/protocol.blood src/ui.blood` (no output).

## Docs

- `docs/PRODUCT.md`: scope, target users, and milestones.
- `docs/DESIGN.md`: module layout, routing state machine, and benchmark methodology.
- `docs/SECURITY.md`: secret handling, tool sandboxing, and budget cap enforcement.
- `verify.md`: end-to-end verification commands run before every push.
