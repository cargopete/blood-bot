# Security

- Never log, print, or commit API keys, OAuth tokens, or environment secrets.
- Provider policy rules (`forbidden_for`, `fathom_patterns`) are enforced before provider selection and fail closed on parse errors.
- Budget caps fail closed: corrupt or unreadable spend ledgers block paid providers rather than falling through.
- Tool execution enforces explicit allowlists and per-call wall-clock timeouts.
- API keys are read from the environment at call time and passed to `curl` on stdin, not in argv.
- The daemon is unauthenticated: it binds loopback only, requires `Content-Type: application/json` and refuses any `Origin` other than its own `http://127.0.0.1:<port>` or `http://localhost:<port>` (the built-in console). The console page is static, loads nothing off-origin and cannot be framed. Any local user can still spend the budget.
- File tools are withheld from the model unless `chat --allow-fs` is given.
