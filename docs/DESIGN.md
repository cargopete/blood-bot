# Design

## Modules (M1+)

- `src/config.blood`: minimal TOML/JSON config loader for provider budgets, stop fractions, holds, and routing order.
- `src/router.blood`: deterministic provider selection, headroom scoring, budget cap enforcement, forbidden-pattern guards, and breaker state (`closed`, `open`, `half-open`).
- `src/tools.blood`: local tool dispatcher (file read/list, shell command with timeout, JSON-RPC MCP stdio framing) with structured JSONL output.
- `src/bench.blood` / `bench/`: repeatable cold-start, peak RSS, and parallel tool-dispatch benchmarks comparing `blood-bot` against Python 3 and Node.js.
- `src/main.blood`: CLI entry point (`route`, `status`, `tools`, `bench`, `version`).

## Verification Philosophy

Every routing invariant (budget stop, in-flight holds, forbidden repo patterns, breaker cooldown/half-open transitions) is covered by offline unit and adversarial tests. Benchmark claims are measured directly on the host with sample count, median, p95, and RSS reported verbatim.
