#!/usr/bin/env python3
"""Offline OpenAI-compatible stub for preflight-testing official api_matcher.py.

This server emits deterministic canned responses for the three-stage `sin`
flow. It exists only to exercise the official matcher's request parsing,
NumPy/Octave execution, npy-matlab comparison, and output writing without
making any external LLM API call.
"""

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SIN_PROOF = """```py
a = np.array([[-1, 0, 1]], dtype="int64")
b = np.sin(a)
```

```m
a = [-1, 0, 1];
b = sin(a);
```"""


def canned_response(messages):
    texts = [str(m.get("content", "")) for m in messages]
    joined = "\n".join(texts)
    if "Find the NumPy API corresponding to the Octave API" in joined and "`sin` is the Octave API to be matched" in joined:
        return "sin"
    if "Generate code to prove the match between the Octave API and the NumPy API" in joined and "`sin` of Octave and `sin` of NumPy" in joined:
        return SIN_PROOF
    if "Given an Octave API, extract all its optional parameters" in joined and "Octave API `sin`" in joined:
        return "[]"
    raise ValueError("unexpected prompt; refusing to return a canned response")


class Handler(BaseHTTPRequestHandler):
    log_path = None

    def do_POST(self):
        if self.path.rstrip("/") != "/v1/chat/completions":
            self.send_error(404, "unsupported path")
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
            content = canned_response(payload.get("messages", []))
        except Exception as exc:
            self.send_error(400, f"stub error: {exc}")
            return

        record = {
            "path": self.path,
            "model": payload.get("model"),
            "temperature": payload.get("temperature"),
            "max_tokens": payload.get("max_tokens"),
            "stream": payload.get("stream"),
            "message_roles": [m.get("role") for m in payload.get("messages", [])],
            "message_chars": [len(str(m.get("content", ""))) for m in payload.get("messages", [])],
            "prompt_chars": sum(len(str(m.get("content", ""))) for m in payload.get("messages", [])),
            "response_chars": len(content),
            "response_preview": content[:120],
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        body = {
            "id": f"chatcmpl-stub-{int(time.time() * 1000)}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": payload.get("model") or "stub",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
        }
        data = json.dumps(body).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--log", required=True)
    args = parser.parse_args()
    Handler.log_path = args.log
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
