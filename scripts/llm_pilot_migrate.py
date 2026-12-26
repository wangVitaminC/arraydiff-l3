"""Minimal LLM requirement-migration pilot (5 OpenAI-compatible Chinese models x 16 Octave APIs).

This is a lightweight single-shot approximation of the official RQ1 api_matcher.py
pipeline. It uses the official artifact library_data (NumPy API name/description
catalog and Octave API YAML documents) and asks each model to return one strict
JSON object describing the NumPy match, parameters, and optional-parameter input
requirements.

API keys are read only from environment variables and are never written to disk.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml


PROVIDERS = {
    "deepseek": {
        "key_env": "DEEPSEEK_API_KEY",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-flash",
    },
    "dashscope": {
        "key_env": "DASHSCOPE_API_KEY",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen3.8-flash",
    },
    "zhipu": {
        "key_env": "ZHIPU_API_KEY",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-5.3-flash",
    },
    "ark": {
        "key_env": "ARK_API_KEY",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "model": "doubao-seed-2-2-turbo-261215",
    },
    "moonshot": {
        "key_env": "MOONSHOT_API_KEY",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "kimi-k3",
    },
}

PILOT_APIS = [
    "sum",
    "mean",
    "sort",
    "conv",
    "zeros",
    "ones",
    "diag",
    "reshape",
    "transpose",
    "all",
    "diff",
    "trace",
    "max",
    "eye",
    "inv",
    "sin",
]

# Frozen on 2026-12-25 from the official Octave library_data YAML documents and the
# unanimous corresponding_numpy_api entries across the official RQ1 outputs.
# Requirement names are the value-constrained optional parameters only.
GROUND_TRUTH = {
    "sum": {
        "numpy_api": "sum",
        "requirements": {
            "dim": "dynamic_range",
            "type": "static_range",
        },
    },
    "mean": {
        "numpy_api": "mean",
        "requirements": {
            "dim": "dynamic_range",
            "vecdim": "dynamic_range",
            "all": "static_range",
            "outtype": "static_range",
            "nanflag": "static_range",
        },
    },
    "sort": {
        "numpy_api": "sort",
        "requirements": {
            "dim": "dynamic_range",
            "mode": "static_range",
        },
    },
    "conv": {
        "numpy_api": "convolve",
        "requirements": {
            "shape": "static_range",
        },
    },
    "zeros": {
        "numpy_api": "zeros",
        "requirements": {
            "class": "static_range",
        },
    },
    "ones": {
        "numpy_api": "ones",
        "requirements": {
            "class": "static_range",
        },
    },
    "diag": {
        "numpy_api": "diag",
        "requirements": {},
    },
    "reshape": {
        "numpy_api": "reshape",
        "requirements": {},
    },
    "transpose": {
        "numpy_api": "transpose",
        "requirements": {},
    },
    "all": {
        "numpy_api": "all",
        "requirements": {
            "dim": "dynamic_range",
        },
    },
    "diff": {
        "numpy_api": "diff",
        "requirements": {
            "k": "dynamic_range",
            "dim": "dynamic_range",
        },
    },
    "trace": {
        "numpy_api": "trace",
        "requirements": {},
    },
    "max": {
        "numpy_api": "max",
        "requirements": {
            "dim": "dynamic_range",
        },
    },
    "eye": {
        "numpy_api": "eye",
        "requirements": {
            "class": "static_range",
        },
    },
    "inv": {
        "numpy_api": "linalg.inv",
        "requirements": {},
    },
    "sin": {
        "numpy_api": "sin",
        "requirements": {},
    },
}

SYSTEM_PROMPT = (
    "You are a senior data and numeric programmer. You are familiar with array "
    "programming libraries and languages like NumPy, MATLAB, and Octave. "
    "Follow the requested JSON output format exactly."
)

ALLOWED_REQUIREMENT_TYPES = {"dynamic_range", "static_range", "none"}


def load_catalog(library_data: Path) -> list[dict]:
    csv_path = library_data / "numpy_functions.csv"
    numpy_dir = library_data / "numpy"
    with csv_path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    catalog = []
    for row in rows:
        name = row["Function"]
        yaml_path = numpy_dir / f"{name}.yaml"
        if not yaml_path.exists():
            continue
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        # Match the official api/helper.py truncation (max_length=80).
        catalog.append(
            {
                "name": data["name"],
                "description": data["description"][:80],
            }
        )
    return catalog


def build_prompt(octave_api: str, octave_doc: str, catalog: list[dict]) -> str:
    catalog_text = "\n".join(
        f"{item['name']} ({item['description']})" for item in catalog
    )
    return f"""Task: Migrate the NumPy input requirement for an Octave API.

You are given:
1. The official NumPy candidate API catalog (name and short description). Only use names from this catalog.
2. The official Octave API document in YAML.

NumPy API catalog:
{catalog_text}

Octave API document:
```yaml
{octave_doc}
```

Instructions:
- Find the NumPy API in the candidate catalog that corresponds to the Octave API. If none corresponds, set corresponding_numpy_api to null.
- List the required parameters (`parameters`) and optional parameters (`optional_parameters`) of the Octave API, using names from the Octave document.
- For every optional parameter, decide whether its value has an input requirement:
  - `dynamic_range`: the value must be selected using the input array's properties (for example, a dimension index in the range of the array's dimensions).
  - `static_range`: the value must be selected from a fixed finite set of allowed values, or must be a fixed literal.
  - `none`: no such value constraint.
- Return exactly one valid JSON object with no Markdown fences and no extra text:
{{
  "octave_api": "{octave_api}",
  "corresponding_numpy_api": "<name from catalog or null>",
  "parameters": ["..."],
  "optional_parameters": ["..."],
  "optional_parameter_requirements": [
    {{"name": "<optional parameter name>", "type": "dynamic_range|static_range|none", "description": "<short explanation>"}}
  ]
}}
Include one entry in optional_parameter_requirements for every name in optional_parameters. Use an empty description for type `none`. Keep descriptions concise.
"""


def build_messages(octave_api: str, octave_doc: str, catalog: list[dict]) -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_prompt(octave_api, octave_doc, catalog)},
    ]


def strip_reasoning_tags(text: str) -> str:
    text = text.strip()
    if text.startswith("<think>"):
        end = text.find("</think>")
        if end != -1:
            text = text[end + len("</think>") :].lstrip()
    return text


def parse_json_output(content: str | None) -> tuple[dict | None, str, str | None]:
    if not content:
        return None, "empty", "empty content"
    text = strip_reasoning_tags(content)
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj, "direct", None
    except Exception:
        pass
    if text.startswith("```"):
        first_newline = text.find("\n")
        if first_newline != -1:
            body = text[first_newline + 1 :]
            if body.rstrip().endswith("```"):
                body = body.rstrip()[:-3].strip()
                try:
                    obj = json.loads(body)
                    if isinstance(obj, dict):
                        return obj, "fence", None
                except Exception:
                    pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                return obj, "extracted", None
        except Exception as exc:
            return None, "fail", f"json parse error: {exc}"
    return None, "fail", "no JSON object found"


def validate_schema(
    obj: dict | None,
    expected_api: str,
    catalog_names: set[str],
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(obj, dict):
        return False, ["output is not a JSON object"]

    required_keys = [
        "octave_api",
        "corresponding_numpy_api",
        "parameters",
        "optional_parameters",
        "optional_parameter_requirements",
    ]
    for key in required_keys:
        if key not in obj:
            errors.append(f"missing key: {key}")
    if errors:
        return False, errors

    if not isinstance(obj["octave_api"], str) or obj["octave_api"] != expected_api:
        errors.append("octave_api mismatch")
    np_api = obj["corresponding_numpy_api"]
    if np_api is not None and (not isinstance(np_api, str) or np_api not in catalog_names):
        errors.append("corresponding_numpy_api not in catalog and not null")
    if not isinstance(obj["parameters"], list) or not all(
        isinstance(x, str) and x for x in obj["parameters"]
    ):
        errors.append("parameters must be a list of non-empty strings")
    if not isinstance(obj["optional_parameters"], list) or not all(
        isinstance(x, str) and x for x in obj["optional_parameters"]
    ):
        errors.append("optional_parameters must be a list of non-empty strings")

    reqs = obj["optional_parameter_requirements"]
    if not isinstance(reqs, list):
        errors.append("optional_parameter_requirements must be a list")
    else:
        optional_names = set(obj["optional_parameters"]) if isinstance(obj["optional_parameters"], list) else set()
        seen = set()
        for idx, req in enumerate(reqs):
            if not isinstance(req, dict):
                errors.append(f"requirement {idx} is not an object")
                continue
            for key in ("name", "type", "description"):
                if key not in req:
                    errors.append(f"requirement {idx} missing {key}")
            if errors:
                continue
            if not isinstance(req["name"], str) or not req["name"]:
                errors.append(f"requirement {idx} invalid name")
            elif req["name"] not in optional_names:
                errors.append(f"requirement name not in optional_parameters: {req['name']}")
            elif req["name"] in seen:
                errors.append(f"duplicate requirement name: {req['name']}")
            else:
                seen.add(req["name"])
            if req["type"] not in ALLOWED_REQUIREMENT_TYPES:
                errors.append(f"requirement {idx} invalid type: {req['type']}")
            if not isinstance(req["description"], str):
                errors.append(f"requirement {idx} description must be a string")
    return len(errors) == 0, errors


def extract_usage(resp: dict) -> dict:
    usage = resp.get("usage") or {}
    details = usage.get("completion_tokens_details") or {}
    reasoning = details.get("reasoning_tokens")
    if reasoning is None:
        reasoning = usage.get("reasoning_tokens")
    return {
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "reasoning_tokens": reasoning,
        "raw": usage,
    }


def extract_message(choice: dict) -> tuple[str | None, str | None]:
    message = choice.get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
            elif isinstance(part, str):
                parts.append(part)
        content = "\n".join(parts)
    if content is not None and not isinstance(content, str):
        content = str(content)
    reasoning = message.get("reasoning_content")
    if reasoning is not None and not isinstance(reasoning, str):
        reasoning = str(reasoning)
    return content, reasoning


def post_chat(base_url: str, api_key: str, body: dict, timeout: int) -> tuple[int, dict, str | None]:
    url = base_url.rstrip("/") + "/chat/completions"
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "arraydiff-l3-llm-pilot/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw), None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw_error": raw[:2000]}
        return exc.code, parsed, f"HTTP {exc.code}"
    except Exception as exc:
        return -1, {}, f"{type(exc).__name__}: {exc}"


def retryable_status(status: int, error_text: str) -> bool:
    if status in (-1, 429, 500, 502, 503, 504):
        return True
    if status == 400 and "temperature" in error_text.lower():
        return False
    return False


def call_once(
    provider: str,
    cfg: dict,
    api_key: str,
    messages: list[dict],
    temperature: float,
    max_tokens: int,
    timeout: int,
    max_attempts: int,
) -> tuple[dict | None, dict, int, float, str | None]:
    body = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    started = time.time()
    last_resp = None
    for attempt in range(1, max_attempts + 1):
        status, resp, err = post_chat(cfg["base_url"], api_key, body, timeout)
        last_resp = resp
        if status == 200 and isinstance(resp, dict) and resp.get("choices"):
            return resp, resp, attempt, time.time() - started, None
        error_text = json.dumps(resp, ensure_ascii=False)[:1000] if resp else str(err)
        if attempt < max_attempts and retryable_status(status, error_text):
            delay = min(30, 5 * attempt)
            retry_after = None
            if isinstance(resp, dict):
                retry_after = resp.get("retry_after")
            if isinstance(retry_after, (int, float)):
                delay = min(30, max(delay, float(retry_after)))
            time.sleep(delay)
            continue
        return None, resp or {}, attempt, time.time() - started, err or f"HTTP {status}"
    return None, last_resp or {}, max_attempts, time.time() - started, "max attempts exceeded"


def evaluate_output(
    api_name: str,
    obj: dict | None,
    parse_mode: str,
    parse_error: str | None,
    schema_valid: bool,
    schema_errors: list[str],
) -> dict:
    gt = GROUND_TRUTH[api_name]
    result = {
        "json_parse_mode": parse_mode,
        "parse_error": parse_error,
        "schema_valid": schema_valid,
        "schema_errors": "; ".join(schema_errors),
        "mapping_gt": gt["numpy_api"],
        "mapping_pred": None,
        "mapping_correct": False,
        "optional_count": 0,
        "req_gt_count": len(gt["requirements"]),
        "req_pred_count": 0,
        "req_tp": 0,
        "req_fp": 0,
        "req_fn": len(gt["requirements"]),
        "req_precision": None,
        "req_recall": None,
        "req_f1": None,
        "type_correct": 0,
        "type_total": 0,
        "type_accuracy": None,
        "optional_requirement_coverage": None,
    }
    if not schema_valid or obj is None:
        return result

    result["mapping_pred"] = obj.get("corresponding_numpy_api")
    result["mapping_correct"] = obj.get("corresponding_numpy_api") == gt["numpy_api"]

    optional = obj.get("optional_parameters", [])
    reqs = obj.get("optional_parameter_requirements", [])
    result["optional_count"] = len(optional)
    if optional:
        covered = sum(1 for req in reqs if req.get("name") in set(optional))
        result["optional_requirement_coverage"] = covered / len(optional)

    pred_reqs = {}
    for req in reqs:
        if req.get("type") in ("dynamic_range", "static_range"):
            pred_reqs[req["name"]] = req.get("type")

    gt_reqs = gt["requirements"]
    tp_names = set(pred_reqs) & set(gt_reqs)
    result["req_pred_count"] = len(pred_reqs)
    result["req_tp"] = len(tp_names)
    result["req_fp"] = len(set(pred_reqs) - set(gt_reqs))
    result["req_fn"] = len(set(gt_reqs) - set(pred_reqs))
    if pred_reqs:
        result["req_precision"] = result["req_tp"] / len(pred_reqs)
    if gt_reqs:
        result["req_recall"] = result["req_tp"] / len(gt_reqs)
    if result["req_precision"] is not None and result["req_recall"] is not None:
        if result["req_precision"] + result["req_recall"] > 0:
            result["req_f1"] = (
                2
                * result["req_precision"]
                * result["req_recall"]
                / (result["req_precision"] + result["req_recall"])
            )
        else:
            result["req_f1"] = 0.0
    result["type_total"] = len(tp_names)
    if tp_names:
        result["type_correct"] = sum(
            1 for name in tp_names if pred_reqs[name] == gt_reqs[name]
        )
        result["type_accuracy"] = result["type_correct"] / result["type_total"]
    return result


def run_one(
    provider: str,
    api_name: str,
    messages: list[dict],
    octave_doc: str,
    catalog_names: set[str],
    temperature: float,
    max_tokens: int,
    timeout: int,
    max_attempts: int,
    raw_dir: Path,
) -> dict:
    cfg = PROVIDERS[provider]
    api_key = os.environ.get(cfg["key_env"], "")
    if not api_key:
        return {
            "provider": provider,
            "model": cfg["model"],
            "api": api_name,
            "http_ok": False,
            "error": f"missing env {cfg['key_env']}",
            "attempts": 0,
            "latency_s": None,
        }
    resp, raw_response, attempts, latency_s, err = call_once(
        provider,
        cfg,
        api_key,
        messages,
        temperature,
        max_tokens,
        timeout,
        max_attempts,
    )
    http_ok = resp is not None
    content = None
    reasoning = None
    finish_reason = None
    if http_ok:
        choice = (resp.get("choices") or [{}])[0]
        finish_reason = choice.get("finish_reason")
        content, reasoning = extract_message(choice)
    usage = extract_usage(resp) if http_ok and isinstance(resp, dict) else extract_usage({})

    obj, parse_mode, parse_error = parse_json_output(content) if http_ok else (None, "skipped", None)
    schema_valid = False
    schema_errors: list[str] = []
    if http_ok:
        schema_valid, schema_errors = validate_schema(obj, api_name, catalog_names)
    else:
        schema_errors = [err or "http failure"]
    metrics = evaluate_output(api_name, obj, parse_mode, parse_error, schema_valid, schema_errors)

    record = {
        "provider": provider,
        "model": cfg["model"],
        "base_url": cfg["base_url"],
        "api": api_name,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "temperature": temperature,
        "max_tokens": max_tokens,
        "attempts": attempts,
        "http_ok": http_ok,
        "error": err,
        "error_response": (
            None
            if http_ok
            else json.dumps(raw_response or {}, ensure_ascii=False)[:1500]
        ),
        "latency_s": round(latency_s, 3),
        "finish_reason": finish_reason,
        "tokens": usage,
        "content": content,
        "reasoning_content": reasoning,
        "parsed": obj,
        "metrics": metrics,
        "request_preview": {
            "model": cfg["model"],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "message_chars": [len(m["content"]) for m in messages],
        },
    }
    out_path = raw_dir / f"{provider}__{api_name}.json"
    out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "provider": provider,
        "model": cfg["model"],
        "api": api_name,
        "attempts": attempts,
        "http_ok": http_ok,
        "error": err,
        "latency_s": round(latency_s, 3),
        "finish_reason": finish_reason,
        "tokens": usage,
        "metrics": metrics,
        "raw_file": str(out_path),
    }


def summarize(records: list[dict], providers: list[str]) -> dict:
    provider_summaries = {}
    for provider in providers:
        rows = [r for r in records if r["provider"] == provider]
        http_rows = [r for r in rows if r.get("http_ok")]
        valid_rows = [r for r in rows if r.get("metrics", {}).get("schema_valid")]
        mapping_correct = sum(
            1 for r in valid_rows if r["metrics"].get("mapping_correct")
        )
        req_tp = sum(r["metrics"].get("req_tp", 0) for r in rows)
        req_fp = sum(r["metrics"].get("req_fp", 0) for r in rows)
        req_fn = sum(r["metrics"].get("req_fn", 0) for r in rows)
        req_pred = sum(r["metrics"].get("req_pred_count", 0) for r in rows)
        req_gt = sum(r["metrics"].get("req_gt_count", 0) for r in rows)
        type_correct = sum(r["metrics"].get("type_correct", 0) for r in valid_rows)
        type_total = sum(r["metrics"].get("type_total", 0) for r in valid_rows)
        prec = req_tp / req_pred if req_pred else None
        rec = req_tp / req_gt if req_gt else None
        f1 = None
        if prec is not None and rec is not None:
            f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0

        def token_sum(key: str) -> int | None:
            vals = [
                r["tokens"].get(key)
                for r in http_rows
                if isinstance(r.get("tokens"), dict)
                and isinstance(r["tokens"].get(key), (int, float))
            ]
            return int(sum(vals)) if vals else None

        latencies = [
            r["latency_s"] for r in rows if isinstance(r.get("latency_s"), (int, float))
        ]
        provider_summaries[provider] = {
            "model": PROVIDERS[provider]["model"],
            "api_count": len(rows),
            "http_ok_count": len(http_rows),
            "schema_valid_count": len(valid_rows),
            "schema_valid_rate": (len(valid_rows) / len(rows)) if rows else None,
            "mapping_correct_count": mapping_correct,
            "mapping_accuracy": (mapping_correct / len(rows)) if rows else None,
            "mapping_accuracy_schema_valid": (
                mapping_correct / len(valid_rows) if valid_rows else None
            ),
            "req_tp": req_tp,
            "req_fp": req_fp,
            "req_fn": req_fn,
            "req_pred_count": req_pred,
            "req_gt_count": req_gt,
            "req_precision": prec,
            "req_recall": rec,
            "req_f1": f1,
            "type_correct": type_correct,
            "type_total": type_total,
            "type_accuracy": (type_correct / type_total) if type_total else None,
            "prompt_tokens": token_sum("prompt_tokens"),
            "completion_tokens": token_sum("completion_tokens"),
            "total_tokens": token_sum("total_tokens"),
            "reasoning_tokens": token_sum("reasoning_tokens"),
            "retry_attempts_total": sum(r.get("attempts", 0) for r in rows),
            "retries_extra": sum(max(0, r.get("attempts", 0) - 1) for r in rows),
            "errors": [r.get("error") for r in rows if r.get("error")],
            "mean_latency_s": (
                round(sum(latencies) / len(latencies), 3) if latencies else None
            ),
            "max_latency_s": max(latencies) if latencies else None,
        }
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "providers": provider_summaries,
        "total_records": len(records),
    }


def load_raw_records(raw_dir: Path) -> list[dict]:
    records = []
    for path in sorted(raw_dir.glob("*.json")):
        records.append(json.loads(path.read_text(encoding="utf-8")))
    return records


def write_reports(output_dir: Path, records: list[dict], summary: dict) -> None:
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    fields = [
        "provider",
        "model",
        "api",
        "attempts",
        "http_ok",
        "error",
        "latency_s",
        "finish_reason",
        "json_parse_mode",
        "parse_error",
        "schema_valid",
        "schema_errors",
        "mapping_pred",
        "mapping_gt",
        "mapping_correct",
        "optional_count",
        "req_pred_count",
        "req_gt_count",
        "req_tp",
        "req_fp",
        "req_fn",
        "req_precision",
        "req_recall",
        "req_f1",
        "type_correct",
        "type_total",
        "type_accuracy",
        "optional_requirement_coverage",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "reasoning_tokens",
    ]
    with (output_dir / "summary.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in records:
            tokens = r.get("tokens") or {}
            m = r.get("metrics") or {}
            row = {k: None for k in fields}
            row.update(
                {
                    "provider": r.get("provider"),
                    "model": r.get("model"),
                    "api": r.get("api"),
                    "attempts": r.get("attempts"),
                    "http_ok": r.get("http_ok"),
                    "error": r.get("error"),
                    "latency_s": r.get("latency_s"),
                    "finish_reason": r.get("finish_reason"),
                    "prompt_tokens": tokens.get("prompt_tokens"),
                    "completion_tokens": tokens.get("completion_tokens"),
                    "total_tokens": tokens.get("total_tokens"),
                    "reasoning_tokens": tokens.get("reasoning_tokens"),
                }
            )
            row.update(m)
            writer.writerow(row)
    with (output_dir / "runs.jsonl").open("w", encoding="utf-8") as f:
        for r in sorted(records, key=lambda x: (x.get("provider", ""), x.get("api", ""))):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def parse_pairs(raw_pairs: list[str] | None) -> list[tuple[str, str]] | None:
    if not raw_pairs:
        return None
    pairs = []
    seen = set()
    for item in raw_pairs:
        if ":" not in item:
            raise ValueError(f"pair must be provider:api, got {item!r}")
        provider, api = item.split(":", 1)
        if provider not in PROVIDERS:
            raise ValueError(f"unknown provider in pair: {provider!r}")
        if api not in PILOT_APIS:
            raise ValueError(f"unknown API in pair: {api!r}")
        if (provider, api) in seen:
            raise ValueError(f"duplicate pair: {item!r}")
        seen.add((provider, api))
        pairs.append((provider, api))
    return pairs


def dry_run(args: argparse.Namespace) -> int:
    library_data = Path(args.library_data)
    catalog = load_catalog(library_data)
    catalog_names = {c["name"] for c in catalog}
    missing_apis = [a for a in PILOT_APIS if a not in GROUND_TRUTH or not (library_data / "octave" / f"{a}.yaml").exists()]
    if missing_apis:
        print(f"missing API docs or ground truth: {missing_apis}", file=sys.stderr)
        return 1
    for api in PILOT_APIS:
        if GROUND_TRUTH[api]["numpy_api"] not in catalog_names:
            print(f"ground truth numpy api not in catalog: {api}", file=sys.stderr)
            return 1
    providers = args.providers or list(PROVIDERS)
    for p in providers:
        if p not in PROVIDERS:
            print(f"unknown provider: {p}", file=sys.stderr)
            return 1
    try:
        selected_pairs = parse_pairs(args.pairs)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    pair_mode = selected_pairs is not None
    if pair_mode:
        providers = list(dict.fromkeys(p for p, _ in selected_pairs))
        selected_apis = list(dict.fromkeys(a for _, a in selected_pairs))
    else:
        selected_pairs = [(p, a) for p in providers for a in PILOT_APIS]
        selected_apis = PILOT_APIS

    prompt_info = []
    max_prompt_chars = 0
    for api in selected_apis:
        doc = (library_data / "octave" / f"{api}.yaml").read_text(encoding="utf-8")
        messages = build_messages(api, doc, catalog)
        prompt_chars = sum(len(m["content"]) for m in messages)
        max_prompt_chars = max(max_prompt_chars, prompt_chars)
        prompt_info.append(
            {
                "api": api,
                "doc_chars": len(doc),
                "prompt_chars": prompt_chars,
                "prompt_sha256": hashlib.sha256(
                    messages[1]["content"].encode("utf-8")
                ).hexdigest(),
            }
        )
    calls = len(selected_pairs)
    max_input_tokens_est = int((max_prompt_chars / 3) + 0.999)
    max_total_input_est = max_input_tokens_est * calls
    max_total_output_est = args.max_tokens * calls
    protocol = {
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "library_data": str(library_data),
        "catalog_count": len(catalog),
        "catalog_sha256": hashlib.sha256(
            json.dumps(catalog, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest(),
        "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        "system_prompt": SYSTEM_PROMPT,
        "pilot_apis": PILOT_APIS,
        "ground_truth": GROUND_TRUTH,
        "providers": {
            p: {
                "key_env": PROVIDERS[p]["key_env"],
                "base_url": PROVIDERS[p]["base_url"],
                "model": PROVIDERS[p]["model"],
            }
            for p in providers
        },
        "selected_pairs": [f"{p}:{a}" for p, a in selected_pairs],
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "max_attempts": args.max_attempts,
        "timeout_s": args.timeout,
        "prompt_info": prompt_info,
        "estimate": {
            "calls": calls,
            "calls_per_provider": (
                {
                    p: sum(1 for pp, _ in selected_pairs if pp == p)
                    for p in providers
                }
                if pair_mode
                else len(PILOT_APIS)
            ),
            "max_prompt_chars": max_prompt_chars,
            "max_input_tokens_upper_est_per_call": max_input_tokens_est,
            "max_total_input_tokens_upper_est": max_total_input_est,
            "max_total_output_tokens": max_total_output_est,
        },
    }
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    protocol_path = output_dir / "protocol.json"
    protocol_path.write_text(json.dumps(protocol, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(protocol["estimate"], ensure_ascii=False, indent=2))
    print(f"providers={providers}")
    print(f"selected_pairs={len(selected_pairs)}")
    print(f"protocol written: {protocol_path}")
    return 0


def run(args: argparse.Namespace) -> int:
    library_data = Path(args.library_data)
    catalog = load_catalog(library_data)
    catalog_names = {c["name"] for c in catalog}
    providers = args.providers or list(PROVIDERS)
    providers = [p for p in providers if p in PROVIDERS]
    try:
        selected_pairs = parse_pairs(args.pairs)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    pair_mode = selected_pairs is not None
    if pair_mode:
        providers_present = list(dict.fromkeys(p for p, _ in selected_pairs))
    else:
        selected_pairs = [(p, a) for p in providers for a in PILOT_APIS]
        providers_present = providers
    missing = [
        p for p in providers_present if not os.environ.get(PROVIDERS[p]["key_env"], "")
    ]
    if missing:
        print(f"missing API key env vars for providers: {missing}", file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir)
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    protocol_path = output_dir / "protocol.json"
    if not protocol_path.exists():
        print("protocol.json missing; run --dry-run first", file=sys.stderr)
        return 1

    jobs = []
    for provider, api in selected_pairs:
        raw_path = raw_dir / f"{provider}__{api}.json"
        if args.only_missing and raw_path.exists():
            existing = json.loads(raw_path.read_text(encoding="utf-8"))
            if existing.get("http_ok"):
                continue
        doc = (library_data / "octave" / f"{api}.yaml").read_text(encoding="utf-8")
        messages = build_messages(api, doc, catalog)
        jobs.append((provider, api, messages, doc))
    if not jobs:
        print("no jobs to run")
        return 0

    records = []
    started = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                run_one,
                provider,
                api,
                messages,
                doc,
                catalog_names,
                args.temperature,
                args.max_tokens,
                args.timeout,
                args.max_attempts,
                raw_dir,
            ): (provider, api)
            for provider, api, messages, doc in jobs
        }
        for future in concurrent.futures.as_completed(futures):
            provider, api = futures[future]
            try:
                record = future.result()
            except Exception as exc:
                record = {
                    "provider": provider,
                    "model": PROVIDERS[provider]["model"],
                    "api": api,
                    "http_ok": False,
                    "error": f"worker exception: {exc}",
                    "attempts": 0,
                    "latency_s": None,
                    "metrics": {},
                    "tokens": {},
                }
            records.append(record)
            m = record.get("metrics") or {}
            print(
                f"[{provider}] {api}: http_ok={record.get('http_ok')} "
                f"schema={m.get('schema_valid')} mapping={m.get('mapping_correct')} "
                f"req_f1={m.get('req_f1')} latency={record.get('latency_s')}s",
                flush=True,
            )
    records = load_raw_records(raw_dir)
    records.sort(key=lambda r: (r.get("provider", ""), r.get("api", "")))
    if pair_mode:
        summary_providers = [
            p for p in PROVIDERS if any(r.get("provider") == p for r in records)
        ]
    else:
        summary_providers = list(PROVIDERS) if args.only_missing else providers
    summary = summarize(records, summary_providers)
    wall = time.time() - started
    summary["wall_time_s"] = round(wall, 3)
    write_reports(output_dir, records, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"completed {len(records)} total records; last batch wall {wall:.1f}s; output: {output_dir}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--library-data",
        default="results/llm_pilot_ref/library_data",
        help="Path to official library_data copied from the Docker image",
    )
    parser.add_argument(
        "--output-dir",
        default="results/llm_pilot_20261225",
        help="Output directory (protocol.json, raw/, summary.json, summary.csv)",
    )
    parser.add_argument("--providers", nargs="*", default=None, help="Subset of providers")
    parser.add_argument(
        "--pairs",
        nargs="*",
        default=None,
        help="Optional explicit provider:api pairs (e.g. deepseek:diag); default runs full provider x API matrix",
    )
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--only-missing", action="store_true")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        return dry_run(args)
    if args.summarize_only:
        output_dir = Path(args.output_dir)
        raw_dir = output_dir / "raw"
        records = load_raw_records(raw_dir)
        present = {r.get("provider") for r in records}
        summary = summarize(records, [p for p in PROVIDERS if p in present])
        write_reports(output_dir, records, summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        print(f"summarized {len(records)} raw records; output: {output_dir}")
        return 0
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
