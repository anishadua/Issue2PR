from __future__ import annotations

import json

import requests

from .base import LLMResponse, ToolCall


class AnthropicClient:
    """Native Claude tool_use, with prompt caching on the (static) system prompt."""

    def __init__(self, model: str, api_key: str, max_tokens: int = 4096, timeout: int = 120):
        self.provider = "anthropic"
        self.model = model
        self.api_key = api_key
        self.max_tokens = max_tokens
        self.timeout = timeout

    @staticmethod
    def _translate(messages: list[dict]) -> list[dict]:
        out: list[dict] = []
        pending_user: list[dict] = []

        def flush_user():
            if pending_user:
                out.append({"role": "user", "content": pending_user.copy()})
                pending_user.clear()

        for m in messages:
            role = m["role"]
            if role == "user":
                pending_user.append({"type": "text", "text": m["content"]})
            elif role == "tool":
                pending_user.append({
                    "type": "tool_result",
                    "tool_use_id": m["tool_call_id"],
                    "content": m["content"],
                })
            elif role == "assistant":
                flush_user()
                blocks = []
                if m.get("content"):
                    blocks.append({"type": "text", "text": m["content"]})
                for tc in m.get("tool_calls") or []:
                    blocks.append({
                        "type": "tool_use",
                        "id": tc["id"],
                        "name": tc["function"]["name"],
                        "input": json.loads(tc["function"]["arguments"] or "{}"),
                    })
                out.append({"role": "assistant", "content": blocks})
        flush_user()
        return out

    def complete(self, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        from ..agent.tool_schemas import anthropic_tools

        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "tools": anthropic_tools(),
            "messages": self._translate(messages),
        }
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers=headers,
            data=json.dumps(payload),
            timeout=self.timeout,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"anthropic API error {resp.status_code}: {resp.text[:500]}")
        data = resp.json()

        text_parts, calls = [], []
        for block in data.get("content", []):
            if block["type"] == "text":
                text_parts.append(block["text"])
            elif block["type"] == "tool_use":
                calls.append(ToolCall(id=block["id"], name=block["name"], arguments=block.get("input", {})))
        usage = data.get("usage", {})
        return LLMResponse(
            text="\n".join(text_parts),
            tool_calls=calls,
            input_tokens=usage.get("input_tokens", 0),
            output_tokens=usage.get("output_tokens", 0),
        )
