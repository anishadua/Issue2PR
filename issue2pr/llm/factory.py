from __future__ import annotations

import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

from .anthropic_client import AnthropicClient
from .mock_client import MockClient
from .openai_compat import OpenAICompatClient

_OPENAI_COMPAT = {
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", "GROQ_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai",
               "gemini-2.5-pro", "GEMINI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1",
                   "openai/gpt-oss-120b:free", "OPENROUTER_API_KEY"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini", "OPENAI_API_KEY"),
    "ollama": ("http://localhost:11434/v1", "qwen2.5-coder", None),
}


def build_client(force_mock: bool = False, mock_recording=None):
    if force_mock:
        return MockClient(mock_recording)

    provider = (os.environ.get("LLM_PROVIDER") or "groq").lower()

    if provider == "mock":
        return MockClient(mock_recording)

    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")
        model = os.environ.get("LLM_MODEL") or "claude-sonnet-4-6"
        return AnthropicClient(model=model, api_key=key)

    if provider not in _OPENAI_COMPAT:
        raise RuntimeError(
            f"Unknown LLM_PROVIDER '{provider}'. Use groq|openai|anthropic|ollama|mock."
        )
    default_base, default_model, key_env = _OPENAI_COMPAT[provider]
    base_url = os.environ.get("LLM_BASE_URL") or default_base
    model = os.environ.get("LLM_MODEL") or default_model
    api_key = os.environ.get(key_env) if key_env else None
    if provider == "gemini" and not api_key:
        api_key = os.environ.get("GOOGLE_API_KEY")
    if key_env and not api_key:
        raise RuntimeError(
            f"LLM_PROVIDER={provider} but {key_env} is not set. "
            f"Get a free Groq key at https://console.groq.com/keys, or run with --mock."
        )
    return OpenAICompatClient(provider=provider, base_url=base_url, model=model, api_key=api_key)
