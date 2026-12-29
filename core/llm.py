"""Minimal OpenAI-compatible HTTP client for local single-GPU official Qwen4."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from config import LLM_BASE_URL, LLM_MAX_TOKENS, LLM_MODEL, LLM_TEMPERATURE

from .schema import assert_deidentified_egress, strip_think_with_truncation_guard


@dataclass(frozen=True)
class LLMResponse:
    model: str
    content: str
    truncated_think: bool
    raw_usage: dict[str, Any]


class LocalQwenClient:
    """Thin stdlib client targeting official single-GPU Qwen4 on Seppia (:8003)."""

    def __init__(
        self,
        base_url: str = LLM_BASE_URL,
        model: str = LLM_MODEL,
        timeout: int = 120,
    ) -> None:
        if "uncensored" in model.lower() or "heretic" in model.lower():
            raise ValueError(f"Refusing uncensored model per project config: {model}")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def is_available(self) -> bool:
        req = urllib.request.Request(f"{self.base_url}/models", method="GET")
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                return any(m.get("id") == self.model for m in json.load(resp)["data"])
        except (urllib.error.URLError, TimeoutError, OSError):
            return False

    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = LLM_TEMPERATURE,
        max_tokens: int = LLM_MAX_TOKENS,
    ) -> LLMResponse:
        if not self.is_available():
            raise RuntimeError("Configured model unavailable")
        is_local = self.base_url.startswith(("http://127.0.0.1", "http://localhost"))
        assert_deidentified_egress(messages, allow_local_host=is_local)
        body = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "chat_template_kwargs": {"enable_thinking": False},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw_content = data["choices"][0]["message"].get("content", "")
        cleaned, truncated = strip_think_with_truncation_guard(raw_content)
        return LLMResponse(
            model=data.get("model", self.model),
            content=cleaned,
            truncated_think=truncated,
            raw_usage=data.get("usage", {}),
        )
