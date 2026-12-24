#!/usr/bin/env python3
"""Pure-stdlib equivalent of `blood-bot run-tools` for the tools used in examples/tools_10.jsonl."""
import json
import os
import stat
import subprocess
import sys
import time

ALLOWED = {
    "echo": "/bin/echo",
    "pwd": "/bin/pwd",
    "uname": "/usr/bin/uname",
    "true": "/usr/bin/true",
    "false": "/usr/bin/false",
}
MAX_READ = 1 << 20


def dumps(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def kind_of(mode):
    if stat.S_ISREG(mode):
        return "file"
    if stat.S_ISDIR(mode):
        return "dir"
    if stat.S_ISLNK(mode):
        return "symlink"
    return "other"


def read_file(args):
    st = os.stat(args["path"])
    if not stat.S_ISREG(st.st_mode):
        raise ValueError("not a regular file")
    if st.st_size > MAX_READ:
        raise ValueError("file larger than 1 MiB")
    with open(args["path"], "rb") as handle:
        data = handle.read()
    return {"bytes": len(data), "content": data.decode("utf-8")}


def list_dir(args):
    with os.scandir(args["path"]) as entries:
        found = [(e.name, kind_of(e.stat(follow_symlinks=False).st_mode)) for e in entries]
    return {"entries": [{"name": n, "kind": k} for n, k in sorted(found)]}


def stat_file(args):
    st = os.lstat(args["path"])
    return {"kind": kind_of(st.st_mode), "len": st.st_size}


def mcp_frame(args):
    msg = {"jsonrpc": "2.0"}
    if "id" in args:
        msg["id"] = args["id"]
    msg["method"] = args["method"]
    if "params" in args:
        msg["params"] = args["params"]
    return {"frame": dumps(msg) + "\n"}


def shell(args):
    program = ALLOWED.get(args["command"])
    if program is None:
        raise ValueError("command not allowlisted: " + args["command"])
    out = subprocess.run([program, *args.get("args", [])], capture_output=True, text=True, timeout=5)
    return {"exit_code": out.returncode, "stdout": out.stdout, "stderr": out.stderr}


TOOLS = {
    "read_file": read_file,
    "list_dir": list_dir,
    "stat_file": stat_file,
    "echo": lambda args: args["value"],
    "mcp_frame": mcp_frame,
    "shell": shell,
}


def main():
    with open(sys.argv[1], encoding="utf-8") as script:
        for line in script:
            if not line.strip():
                continue
            start = time.monotonic_ns()
            call_id, ok = None, True
            try:
                call = json.loads(line)
                call_id = call.get("id")
                result = TOOLS[call["tool"]](call["args"])
            except Exception as error:
                ok, result = False, {"error": str(error)}
            elapsed = (time.monotonic_ns() - start) // 1000
            sys.stdout.write(dumps({"id": call_id, "ok": ok, "elapsed_us": elapsed, "result": result}) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
