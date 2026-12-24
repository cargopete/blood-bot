# Security

- Never log, print, or commit API keys, OAuth tokens, or environment secrets.
- Provider policy rules (`forbidden_for`, `fathom_patterns`) are enforced before provider selection and fail closed on parse errors.
- Budget caps fail closed: corrupt or unreadable spend ledgers block paid providers rather than falling through.
- Tool execution enforces explicit allowlists and per-call wall-clock timeouts.
