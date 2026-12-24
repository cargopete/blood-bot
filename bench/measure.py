#!/usr/bin/env python3
"""Times blood-bot against Python and Node. Run through bench/compare.sh."""
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time

RUNS = 30
WARMUP = 3
SCRIPT = "examples/tools_10.jsonl"


def run(argv):
    return subprocess.run(argv, capture_output=True, check=True)


def calls(argv):
    """The batch output without timings; fails unless all ten calls succeeded."""
    rows = [json.loads(line) for line in run(argv).stdout.decode().splitlines()]
    for row in rows:
        del row["elapsed_us"]
    if len(rows) != 10 or not all(row["ok"] for row in rows):
        sys.exit(f"batch did not run ten successful calls: {argv}")
    return rows


def timings(cases):
    """Wall-clock milliseconds per case, interleaved so host noise hits every case alike."""
    samples = {name: [] for name in cases}
    for round_no in range(WARMUP + RUNS):
        for name, argv in cases.items():
            start = time.perf_counter_ns()
            run(argv)
            if round_no >= WARMUP:
                samples[name].append((time.perf_counter_ns() - start) / 1e6)
    return samples


def p95(values):
    """Nearest-rank 95th percentile."""
    ordered = sorted(values)
    return ordered[(95 * len(ordered) + 99) // 100 - 1]


def rss_kib(time_bin, argv):
    mac = platform.system() == "Darwin"
    err = run([time_bin, "-l" if mac else "-v", *argv]).stderr.decode()
    pattern = r"(\d+)\s+maximum resident set size" if mac else r"Maximum resident set size \(kbytes\): (\d+)"
    found = int(re.search(pattern, err).group(1))
    return found // 1024 if mac else found


def table(title, cases, time_bin):
    ms = timings(cases)
    print(f"\n{title} (n={RUNS}, {WARMUP} warm-up runs discarded)")
    print(f"{'runtime':<10} {'median ms':>10} {'p95 ms':>10} {'peak RSS KiB (median)':>22}")
    for name, argv in cases.items():
        rss = statistics.median(rss_kib(time_bin, argv) for _ in range(RUNS))
        print(f"{name:<10} {statistics.median(ms[name]):>10.2f} {p95(ms[name]):>10.2f} {rss:>22.0f}")


def cpu_name():
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as info:
            for line in info:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    if platform.system() == "Darwin":
        return run(["sysctl", "-n", "machdep.cpu.brand_string"]).stdout.decode().strip()
    return platform.processor() or "unknown"


def main():
    blood, time_bin = sys.argv[1], sys.argv[2]
    python, node = shutil.which("python3"), shutil.which("node")
    cold = {
        "blood-bot": [blood, "version"],
        "python3": [python, "-c", 'import json, tomllib, urllib.request, subprocess; print("ok")'],
    }
    batch = {
        "blood-bot": [blood, "run-tools", "--script", SCRIPT],
        "python3": [python, "bench/tools_10.py", SCRIPT],
    }
    if node:
        cold["node"] = [node, "-e", 'console.log("ok")']
        batch["node"] = [node, "bench/tools_10.js", SCRIPT]

    expected = calls(batch["blood-bot"])
    for name, argv in batch.items():
        if calls(argv) != expected:
            sys.exit(f"{name} results differ from blood-bot; not a like-for-like comparison")

    version = lambda argv: run(argv).stdout.decode().strip()
    print(f"host: {platform.system()} {platform.release()} {platform.machine()}")
    print(f"cpu: {cpu_name()} ({os.cpu_count()} logical CPUs)")
    print(f"load average at start: {', '.join(f'{x:.2f}' for x in os.getloadavg())}")
    print(f"python: {version([python, '--version'])}; node: {version([node, '--version']) if node else 'not installed'}")
    print(f"blood-bot binary: {os.path.getsize(blood)} bytes")
    print(f"parity: all runtimes returned identical results for the 10 calls")
    table("Cold start", cold, time_bin)
    table("10-tool-call batch, end to end", batch, time_bin)


if __name__ == "__main__":
    main()
