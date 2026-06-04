from __future__ import annotations

import json
from dataclasses import dataclass, field

from ..tools.registry import Registry
from .tool_schemas import openai_tools


@dataclass
class LoopResult:
    summary: str
    finished: bool
    iterations: int
    transcript: list[dict] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


CHAR_BUDGET = 11000  # keep each request well under free-tier tokens-per-minute caps
MAX_TOOL_RESULT = 2400


def _approx_chars(messages: list[dict]) -> int:
    total = 0
    for m in messages:
        total += len(m.get("content") or "")
        for tc in m.get("tool_calls") or []:
            total += len(tc["function"]["arguments"])
    return total


def _trim_history(messages: list[dict]) -> None:
    # Truncate the oldest large tool results first; never touch the task message.
    for m in messages[1:]:
        if _approx_chars(messages) <= CHAR_BUDGET:
            return
        if m["role"] == "tool" and len(m["content"]) > 400:
            m["content"] = m["content"][:400] + "\n...[trimmed to fit context]"


def _assistant_msg(resp) -> dict:
    tool_calls = [
        {
            "id": tc.id,
            "type": "function",
            "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
        }
        for tc in resp.tool_calls
    ]
    msg = {"role": "assistant", "content": resp.text or ""}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return msg


def run_loop(client, registry: Registry, system: str, user: str) -> LoopResult:
    budget = registry.ctx.budget
    messages = [{"role": "user", "content": user}]
    transcript: list[dict] = []
    in_tok = out_tok = 0

    for i in range(1, budget.max_iterations + 1):
        if in_tok + out_tok > budget.max_tokens:
            return LoopResult("token budget exceeded", False, i, transcript, in_tok, out_tok)

        _trim_history(messages)
        resp = client.complete(system, messages, openai_tools())
        in_tok += resp.input_tokens
        out_tok += resp.output_tokens
        messages.append(_assistant_msg(resp))
        transcript.append({
            "step": i,
            "role": "assistant",
            "text": resp.text,
            "tool_calls": [{"name": tc.name, "arguments": tc.arguments} for tc in resp.tool_calls],
        })

        if not resp.tool_calls:
            return LoopResult(resp.text or "(no tool call)", True, i, transcript, in_tok, out_tok)

        finish_calls = [tc for tc in resp.tool_calls if tc.name == "finish"]
        work_calls = [tc for tc in resp.tool_calls if tc.name != "finish"]

        for tc in work_calls:
            result = registry.dispatch(tc.name, tc.arguments)
            capped = result if len(result) <= MAX_TOOL_RESULT else result[:MAX_TOOL_RESULT] + "\n...[truncated]"
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": capped})
            transcript.append({"step": i, "role": "tool", "name": tc.name, "result": result[:2000]})

        # Only honor finish when it stands alone; if batched with work, make the model
        # react to the results first (weak models tend to finish prematurely).
        if finish_calls:
            fc = finish_calls[0]
            if work_calls:
                messages.append({
                    "role": "tool", "tool_call_id": fc.id,
                    "content": "Do not finish in the same turn as other tools. "
                               "Review the results above and continue, or finish in a separate turn.",
                })
                transcript.append({"step": i, "role": "tool", "name": "finish", "result": "deferred"})
            else:
                summary = fc.arguments.get("summary", "")
                transcript.append({"step": i, "role": "tool", "name": "finish", "result": summary})
                return LoopResult(summary, True, i, transcript, in_tok, out_tok)

    return LoopResult("max iterations reached", False, budget.max_iterations,
                      transcript, in_tok, out_tok)
