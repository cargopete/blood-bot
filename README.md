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
- **M2**: Live LLM provider HTTP clients (Anthropic, OpenAI/Codex, DeepSeek, Kimi, xAI/Grok) + streaming tool-call loop + MCP stdio client.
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

- `src/config.blood`, `src/router.blood`, and `src/output.blood` have **zero `needs` clauses**. The compiler proves that config parsing, policy/forbidden-repo gating, budget cap math, circuit-breaker transitions, and output serialization cannot touch the filesystem, network, clock, environment, or child processes.
- Every OS capability (`std.sys.Fs`, `std.sys.Process`, `std.sys.Clock`, `std.sys.Env`, `std.sys.Stdio`) is isolated to the two edge modules `src/main.blood` and `src/tools.blood` (verify directly with `grep -rn "needs " src/`).

## Docs

- `docs/PRODUCT.md`: scope, target users, and milestones.
- `docs/DESIGN.md`: module layout, routing state machine, and benchmark methodology.
- `docs/SECURITY.md`: secret handling, tool sandboxing, and budget cap enforcement.
- `verify.md`: end-to-end verification commands run before every push.
