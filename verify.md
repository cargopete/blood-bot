# Verification Checklist

Run from repo root with `$HOME/.blood/bin` on `PATH`:

1. `blood check`
2. `blood test` (M2: 35 tests, none refused or skipped)
3. `blood lint` (0 findings)
4. `blood build -o /tmp/blood-bot`
5. CLI smoke test:
   - `/tmp/blood-bot version` prints `blood-bot 0.2.0`.
   - `/tmp/blood-bot status --config examples/router.toml` prints five providers.
   - `/tmp/blood-bot route --config examples/router.toml --kind code --owner acme --repo web`
     picks `deepseek`, skipping `claude` (`budget`) and `codex` (`breaker_open`).
   - The same route without `--repo` exits 2 with `forbidden_for:repo_unknown` skips.
   - `/tmp/blood-bot run-tools --script examples/tools_10.jsonl` returns ten `"ok":true` lines.
6. Router invariants covered by `tests/router_tests.blood`: fail-closed config, inclusive budget
   boundary, in-flight holds, breaker cooldown to half-open, repo guards, fallback chain.
7. Tool loop covered by `tests/tools_tests.blood`: ten-call batch, per-call errors, allowlist,
   1 MiB read limit.
8. Hygiene check:
   - `git grep -c $'\u2014'` prints nothing.
   - `git log --format=%B | grep -ciE 'co-authored-by|generated with'` prints 0.
9. Benchmark check: run `bash bench/compare.sh` and compare with the table in `README.md`.
10. M2 end to end: `bash scripts/test_m2_e2e.sh` prints `M2 e2e: 6/6 passed` (needs `python3` and `curl`).
11. M2 measurements: `bash scripts/bench.sh`, compare with the table in `README.md`.
12. `grep -rn "needs " src/config.blood src/router.blood src/output.blood src/protocol.blood src/ui.blood` prints nothing.
