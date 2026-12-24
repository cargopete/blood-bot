# Product

`blood-bot` is a single-binary local AI agent daemon and multi-LLM router written in Blood.

## Target Outcomes

1. Replace slow Python/Node agent wrappers with a native binary that starts in under 5 ms and idles around 2 MB RSS.
2. Route tasks across Claude, Codex, DeepSeek, Kimi, and Grok with hard budget caps, per-provider circuit breakers, and explicit owner/repo policy rules (for example, keeping sensitive repos off external providers).
3. Run local shell and MCP stdio tool calls with deterministic timeouts, structured JSONL logs, and cron/routine scheduling on Linux, macOS, and Raspberry Pi 4.
