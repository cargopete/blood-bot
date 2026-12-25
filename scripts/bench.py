#!/usr/bin/env python3
"""M2 measurements for the blood-bot binary. Loopback only."""
import os
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request

BOT, ROOT = sys.argv[1], sys.argv[2]
MOCK_PORT, PORT = 18766, 17778
RUNS = 50


def percentile(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p / 100))]


def run_ms(args):
    start = time.perf_counter()
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, cwd=ROOT)
    return (time.perf_counter() - start) * 1000


def rss_kib(pid):
    with open(f"/proc/{pid}/status") as f:
        return next(int(line.split()[1]) for line in f if line.startswith("VmRSS:"))


def get(path, data=None):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read()


def wait_health():
    for _ in range(2000):
        try:
            return get("/health")
        except OSError:
            time.sleep(0.001)
    raise SystemExit("daemon did not start")


with tempfile.TemporaryDirectory() as tmp:
    config = os.path.join(tmp, "bot.toml")
    with open(config, "w") as f:
        f.write(f'[providers.a]\ncap_eur = 100\nbase_url = "http://127.0.0.1:{MOCK_PORT}/ok/v1"\nmodel = "mock"\n')
    daemon_cmd = [BOT, "daemon", "--config", config, "--listen", f"127.0.0.1:{PORT}"]
    mock = subprocess.Popen([sys.executable, "-I", os.path.join(ROOT, "scripts/mock_llm.py"),
                             str(MOCK_PORT), os.path.join(tmp, "log")])
    try:
        print(f"binary_bytes {os.path.getsize(BOT)}")
        print(f"cold_start_ms_median {statistics.median(run_ms([BOT, 'version']) for _ in range(RUNS)):.2f}")
        batch = [BOT, "run-tools", "--script", "examples/tools_10.jsonl"]
        print(f"tools_10_ms_median {statistics.median(run_ms(batch) for _ in range(RUNS)):.2f}")
        starts = []
        for _ in range(20):
            start = time.perf_counter()
            d = subprocess.Popen(daemon_cmd, stderr=subprocess.DEVNULL)
            try:
                wait_health()
                starts.append((time.perf_counter() - start) * 1000)
            finally:
                d.terminate()
                d.wait()
        print(f"daemon_start_to_health_ms_median {statistics.median(starts):.2f}")
        d = subprocess.Popen(daemon_cmd, stderr=subprocess.DEVNULL)
        try:
            wait_health()
            time.sleep(0.5)
            print(f"daemon_idle_rss_kib {rss_kib(d.pid)}")
            for _ in range(20):
                assert b'"ok":true' in get("/v1/chat", b'{"prompt":"use a tool"}')
            print(f"daemon_rss_after_20_chats_kib {rss_kib(d.pid)}")
            times = []
            for _ in range(500):
                start = time.perf_counter()
                get("/health")
                times.append((time.perf_counter() - start) * 1000)
            print(f"health_ms_p50 {percentile(times, 50):.3f}")
            print(f"health_ms_p95 {percentile(times, 95):.3f}")
        finally:
            d.terminate()
            d.wait()
    finally:
        mock.terminate()
        mock.wait()
