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

## Docs

- `docs/PRODUCT.md`: scope, target users, and milestones.
- `docs/DESIGN.md`: module layout, routing state machine, and benchmark methodology.
- `docs/SECURITY.md`: secret handling, tool sandboxing, and budget cap enforcement.
- `verify.md`: end-to-end verification commands run before every push.
