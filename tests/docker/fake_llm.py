"""Stand-in OpenAI-compatible model for the Docker smoke test: calls FAKE_TOOL (default list_tables) once, then echoes the result."""
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG = []
import os
WANT_TOOL = os.environ.get("FAKE_TOOL", sys.argv[2] if len(sys.argv) > 2 else "list_tables")
FAKE_ARGS = os.environ.get("FAKE_ARGS", "{}")

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.rstrip("/").endswith("/models"):
            return self._json({"object": "list", "data": [{"id": "fake-model", "object": "model"}]})
        if self.path.endswith("/health"): return self._json({})
        self._json({"error": "nf"}, 404)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        msgs = body.get("messages", []); tools = [t["function"]["name"] for t in body.get("tools", []) or []]
        sys.stderr.write(f"[fake] {len(msgs)} msgs, {len(tools)} tools: {tools[:40]}\n"); sys.stderr.flush()
        tool_results = [m for m in msgs if m.get("role") == "tool"]
        match = [t for t in tools if t.endswith(WANT_TOOL) or t.startswith(WANT_TOOL + "_mcp_")]
        if tool_results:
            text = "TOOL RESULT: " + str(tool_results[-1].get("content"))[:300]
            delta = {"role": "assistant", "content": text}; finish = "stop"
        elif match:
            delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                     "function": {"name": match[0], "arguments": FAKE_ARGS}}]}; finish = "tool_calls"
        else:
            delta = {"role": "assistant", "content": "hello from fake model (no matching tool)"}; finish = "stop"
        if not body.get("stream"):
            msg = {"role": "assistant", "content": delta.get("content"), **({"tool_calls": delta["tool_calls"]} if "tool_calls" in delta else {})}
            return self._json({"id": "x", "object": "chat.completion", "created": int(time.time()), "model": "fake-model",
                               "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                               "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        def ev(o): self.wfile.write(b"data: " + json.dumps(o).encode() + b"\n\n"); self.wfile.flush()
        base = {"id": "x", "object": "chat.completion.chunk", "created": int(time.time()), "model": "fake-model"}
        ev({**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]})
        ev({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
        self.wfile.write(b"data: [DONE]\n\n"); self.wfile.flush()

ThreadingHTTPServer(("0.0.0.0", int(sys.argv[1]) if len(sys.argv) > 1 else 9999), H).serve_forever()
