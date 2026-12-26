#!/usr/bin/env python3
"""Loopback OpenAI-compatible forwarding proxy with usage logging.

Forwards POST /v1/chat/completions to an upstream OpenAI-compatible base URL
and appends one JSON line per request with request metadata and response usage.
Authorization headers and API keys are never logged or persisted.
"""

import argparse
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def summarize_response(resp):
    if not isinstance(resp, dict):
        return {}
    choices = resp.get("choices") or []
    choice = choices[0] if choices and isinstance(choices[0], dict) else {}
    message = choice.get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "\n".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )
    content = "" if content is None else str(content)
    reasoning = message.get("reasoning_content")
    reasoning = "" if reasoning is None else str(reasoning)
    return {
        "finish_reason": choice.get("finish_reason"),
        "usage": resp.get("usage"),
        "content_chars": len(content),
        "content": content if len(content) <= 4000 else content[:2000] + "...[truncated]",
        "reasoning_chars": len(reasoning),
    }


class Handler(BaseHTTPRequestHandler):
    upstream_base = None
    log_path = None
    max_requests = None
    timeout_s = 900
    request_count = 0
    lock = threading.Lock()

    def _log(self, record):
        with self.lock:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def do_POST(self):
        if self.path.rstrip("/") != "/v1/chat/completions":
            self.send_error(404, "unsupported path")
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        started = time.monotonic()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            self.send_error(400, f"invalid JSON: {exc}")
            return

        messages = payload.get("messages", []) if isinstance(payload, dict) else []
        record = {
            "sequence": None,
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "path": self.path,
            "model": payload.get("model") if isinstance(payload, dict) else None,
            "temperature": payload.get("temperature") if isinstance(payload, dict) else None,
            "max_tokens": payload.get("max_tokens") if isinstance(payload, dict) else None,
            "stream": payload.get("stream") if isinstance(payload, dict) else None,
            "message_roles": [m.get("role") for m in messages if isinstance(m, dict)],
            "message_chars": [
                len(m.get("content")) if isinstance(m.get("content"), str) else len(str(m.get("content", "")))
                for m in messages if isinstance(m, dict)
            ],
            "prompt_chars": sum(
                len(m.get("content")) if isinstance(m.get("content"), str) else len(str(m.get("content", "")))
                for m in messages if isinstance(m, dict)
            ),
        }

        with Handler.lock:
            if Handler.max_requests is not None and Handler.request_count >= Handler.max_requests:
                record["sequence"] = Handler.request_count
                record["blocked_by_max_requests"] = True
                blocked = True
            else:
                Handler.request_count += 1
                record["sequence"] = Handler.request_count
                blocked = False
        if blocked:
            record["latency_s"] = round(time.monotonic() - started, 3)
            self._log(record)
            self.send_error(429, "proxy request cap reached")
            return

        headers = {"Content-Type": "application/json"}
        auth = self.headers.get("Authorization")
        if auth:
            headers["Authorization"] = auth
        url = self.upstream_base.rstrip("/") + "/chat/completions"
        req = urllib.request.Request(url, data=raw, method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                status = resp.status
                body = resp.read()
                content_type = resp.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as exc:
            status = exc.code
            body = exc.read()
            content_type = exc.headers.get("Content-Type", "application/json")
        except Exception as exc:
            status = 502
            body = json.dumps({"error": {"message": f"proxy upstream error: {type(exc).__name__}"}}).encode("utf-8")
            content_type = "application/json"

        try:
            parsed = json.loads(body.decode("utf-8"))
        except Exception:
            parsed = None
        record["upstream_status"] = status
        record["latency_s"] = round(time.monotonic() - started, 3)
        record["response_chars"] = len(body)
        record.update(summarize_response(parsed))
        if status >= 400:
            record["error_body_preview"] = body.decode("utf-8", errors="replace")[:1000]
        self._log(record)

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18083)
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--timeout", type=float, default=900.0)
    parser.add_argument("--max-requests", type=int, default=None)
    args = parser.parse_args()
    Handler.upstream_base = args.upstream
    Handler.log_path = args.log
    Handler.timeout_s = args.timeout
    Handler.max_requests = args.max_requests
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
