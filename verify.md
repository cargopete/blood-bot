# Verification Checklist

Run from repo root with `$HOME/.blood/bin` on `PATH`:

1. `blood check`
2. `blood test`
3. `blood lint`
4. Hygiene check:
   - Zero em dashes in tracked files.
   - Zero AI attribution strings in git log.
5. Benchmark check (M1+): run `bench/compare.sh` and confirm cold-start, RSS, and tool-dispatch numbers match the reported table.
