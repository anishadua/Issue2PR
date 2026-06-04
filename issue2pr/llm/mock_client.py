from __future__ import annotations

import json
from pathlib import Path

from .base import LLMResponse, ToolCall


class MockClient:
    """Replays a recorded list of assistant turns so the full pipeline runs with no key.

    The recording is a JSON list of steps:
        [{"text": "...", "tool_calls": [{"name": "edit_file", "arguments": {...}}]}, ...]
    Each call to complete() returns the next step; once exhausted it emits `finish`.
    """

    def __init__(self, recording_path: str | Path | None = None, steps: list | None = None):
        self.provider = "mock"
        self.model = "mock-replay"
        if steps is not None:
            self._steps = steps
        elif recording_path and Path(recording_path).exists():
            self._steps = json.loads(Path(recording_path).read_text(encoding="utf-8"))
        else:
            self._steps = []
        self._i = 0

    def complete(self, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        if self._i >= len(self._steps):
            return LLMResponse(
                text="done",
                tool_calls=[ToolCall(id="finish", name="finish",
                                     arguments={"summary": "replay complete"})],
            )
        step = self._steps[self._i]
        self._i += 1
        calls = [
            ToolCall(id=f"call_{self._i}_{j}", name=c["name"], arguments=c.get("arguments", {}))
            for j, c in enumerate(step.get("tool_calls", []))
        ]
        return LLMResponse(text=step.get("text", ""), tool_calls=calls)
