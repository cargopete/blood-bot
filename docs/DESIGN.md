# Design

## Modules (M1+)

- `src/config.blood`: minimal TOML/JSON config loader for provider budgets, stop fractions, holds, and routing order.
- `src/router.blood`: deterministic provider selection, headroom scoring, budget cap enforcement, forbidden-pattern guards, and breaker state (`closed`, `open`, `half-open`).
- `src/tools.blood`: local tool dispatcher (file read/list, shell command with timeout, JSON-RPC MCP stdio framing) with structured JSONL output.
- `src/bench.blood` / `bench/`: repeatable cold-start, peak RSS, and parallel tool-dispatch benchmarks comparing `blood-bot` against Python 3 and Node.js.
- `src/protocol.blood`: pure chat request builder, JSON/SSE/tool-call parser and HTTP/1.1 framing.
- `src/llm.blood`: live provider calls through `curl`, failover and the model tool loop.
- `src/daemon.blood`: loopback HTTP server holding router state in memory.
- `src/main.blood`: CLI entry point (`version`, `status`, `route`, `run-tools`, `chat`, `daemon`).

## Verification Philosophy

Every routing invariant (budget stop, in-flight holds, forbidden repo patterns, breaker cooldown/half-open transitions) is covered by offline unit and adversarial tests. Benchmark claims are measured directly on the host with sample count, median, p95, and RSS reported verbatim.
