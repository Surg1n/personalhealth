"""Thin wrapper around the Claude API that returns schema-checked JSON."""
from __future__ import annotations

import base64
import json
import mimetypes
import os

_client = None
USAGE = {"input_tokens": 0, "output_tokens": 0, "calls": 0}


def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()  # ANTHROPIC_API_KEY or `ant auth login`
    return _client


def image_block(path: str) -> dict:
    media = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as fh:
        data = base64.standard_b64encode(fh.read()).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": media, "data": data}}


def hipaa_mode() -> bool:
    """HIPAA_MODE=1 uses only features listed as HIPAA-eligible (no beta features).
    Images are always sent inline, never through the Files API."""
    return os.environ.get("HIPAA_MODE") == "1"


def call_json(model: str, system: str, messages: list, schema: dict,
              effort: str = "medium", max_tokens: int = 16000) -> dict:
    args = dict(
        model=model,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=messages,
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    )
    if hipaa_mode():
        resp = client().messages.create(**args)
    else:
        resp = client().beta.messages.create(
            **args,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # retry on another model if a safety classifier declines
        )
    USAGE["calls"] += 1
    USAGE["input_tokens"] += resp.usage.input_tokens
    USAGE["output_tokens"] += resp.usage.output_tokens
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Model declined: {getattr(resp.stop_details, 'category', None)}")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Response hit max_tokens")
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text)
