#!/usr/bin/env python3
"""Tiny OpenAI-compatible mock. The first path segment picks the behaviour:
/ok streams or answers, /down answers 503. Each request is logged to the log file."""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG = sys.argv[2]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, kind, body=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.end_headers()
        if body is not None:
            self.wfile.write(json.dumps(body).encode())

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        name = self.path.split("/")[1]
        with open(LOG, "a") as log:
            log.write(name + "\n")
        if name == "down":
            return self.send(503, "application/json", {"error": "unavailable"})
        last = req["messages"][-1]
        calls = None
        text = "hello from " + name
        if last["role"] == "tool":
            text = "tool said " + last["content"].split('"result":')[1].rstrip("}")
        elif "use a tool" in last["content"]:
            text = ""
            calls = [{"index": 0, "id": "call_1", "type": "function",
                      "function": {"name": "echo_tool", "arguments": '{"value":"pong"}'}}]
        finish = "tool_calls" if calls else "stop"
        if not req["stream"]:
            message = {"role": "assistant", "content": text}
            if calls:
                message["tool_calls"] = calls
            return self.send(200, "application/json", {
                "choices": [{"message": message, "finish_reason": finish}],
                "usage": {"total_tokens": 100}})
        self.send(200, "text/event-stream")
        deltas = [{"tool_calls": calls}] if calls else [{"content": w + " "} for w in text.split()]
        for delta in deltas:
            self.event({"choices": [{"delta": delta}]})
            time.sleep(0.2)
        self.event({"choices": [{"delta": {}, "finish_reason": finish}], "usage": {"total_tokens": 100}})
        self.wfile.write(b"data: [DONE]\n\n")

    def event(self, body):
        self.wfile.write(b"data: " + json.dumps(body).encode() + b"\n\n")
        self.wfile.flush()


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
