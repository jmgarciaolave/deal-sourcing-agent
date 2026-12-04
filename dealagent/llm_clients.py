"""LLM clients for the Claude scorer.

The scorer talks to one interface, `client.messages.create(model, max_tokens, system, messages)`,
the shape of the Anthropic SDK. Two ways to get one:

  * ANTHROPIC_API_KEY set  -> the Anthropic SDK directly.
  * otherwise              -> MIT Parley (OpenAI-compatible gateway to the same Claude models),
                              key from PARLEY_API_KEY or the file ~/.parley_key.txt.

Replies are cached on disk (.cache/llm/, not in git) so re-running the evaluation is free
and gives the same numbers.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

PARLEY_URL = "https://parley.api.mit.edu/v1"
CACHE = Path(__file__).resolve().parent.parent / ".cache" / "llm"


def _parley_key() -> str | None:
    if os.environ.get("PARLEY_API_KEY"):
        return os.environ["PARLEY_API_KEY"]
    f = Path.home() / ".parley_key.txt"
    return f.read_text(encoding="utf-8-sig").strip() if f.exists() else None


class ParleyMessages:
    """Anthropic-style `messages.create` on top of Parley's OpenAI-compatible API."""

    def __init__(self, key: str):
        from openai import OpenAI  # lazy: offline mode must not require the SDK

        self.client = OpenAI(api_key=key, base_url=PARLEY_URL)

    def create(self, model, max_tokens, system, messages, temperature=0.0):
        r = self.client.chat.completions.create(
            model=model, max_tokens=max_tokens, temperature=temperature,
            messages=[{"role": "system", "content": system}] + messages,
        )
        text = r.choices[0].message.content or ""
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


class CachedMessages:
    """Wraps any `messages` object; same request -> same reply from disk."""

    def __init__(self, inner):
        self.inner = inner

    def create(self, **kw):
        # `_run` (repeat number, for consistency tests) is part of the cache key only; run 0 has no tag.
        h = hashlib.sha256(json.dumps(kw, sort_keys=True).encode()).hexdigest()[:24]
        kw.pop("_run", None)
        f = CACHE / f"{h}.json"
        if f.exists():
            text = json.loads(f.read_text(encoding="utf-8"))["text"]
        else:
            resp = self.inner.create(**kw)
            text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
            CACHE.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps({"model": kw.get("model"), "text": text}), encoding="utf-8")
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


def default_client():
    if os.environ.get("ANTHROPIC_API_KEY"):
        import anthropic

        inner = anthropic.Anthropic().messages
    else:
        key = _parley_key()
        if not key:
            raise RuntimeError("No LLM key: set ANTHROPIC_API_KEY, or PARLEY_API_KEY / ~/.parley_key.txt")
        inner = ParleyMessages(key)
    return SimpleNamespace(messages=CachedMessages(inner))
