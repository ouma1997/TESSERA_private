"""Minimal OpenAI-compatible HTTP client for local single-GPU Qwen4."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from config import LLM_BASE_URL, LLM_MAX_TOKENS, LLM_MODEL, LLM_TEMPERATURE

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_LOCAL_MARKERS = ("02.wgs", "hpap_pdfs", "pancdb_clinical_pdfs", "fastq", "cram", "bam")
_PHI_KEYS = ('"unos_id"', '"ssn"', '"mrn"', '"date_of_birth"', '"patient_name"')


class PrivacyEgressError(RuntimeError):
    """Raised when local-only markers or PHI attempt outbound egress."""


@dataclass(frozen=True)
class LLMResponse:
    model: str
    content: str
    truncated_think: bool
    raw_usage: dict[str, Any]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _strip_think(text: str) -> tuple[str, bool]:
    raw = text or ""
    if "<think>" in raw.lower() and "</think>" not in raw.lower():
        return "", True
    return _THINK_RE.sub("", raw).strip(), False


def _assert_safe_egress(payload: Any, *, allow_local: bool) -> None:
    if allow_local:
        return
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True).lower()
    for marker in _LOCAL_MARKERS:
        if marker in blob:
            raise PrivacyEgressError(f"Blocked local-only marker: {marker}")
    for key in _PHI_KEYS:
        if key in blob:
            raise PrivacyEgressError(f"Blocked PHI field: {key}")


class LocalQwenClient:
    """Thin stdlib client targeting local OpenAI-compatible server."""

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
        self._http = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)

    def is_available(self) -> bool:
        req = urllib.request.Request(f"{self.base_url}/models", method="GET")
        try:
            with self._http.open(req, timeout=3) as resp:
                return any(m.get("id") == self.model for m in json.load(resp)["data"])
        except (urllib.error.URLError, TimeoutError, OSError):
            return False

    def chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = LLM_TEMPERATURE,
        max_tokens: int = LLM_MAX_TOKENS,
    ) -> LLMResponse:
        if not self.is_available():
            raise RuntimeError("Configured model unavailable")
        is_local = self.base_url.startswith(("http://127.0.0.1", "http://localhost"))
        _assert_safe_egress(messages, allow_local=is_local)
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
        with self._http.open(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        cleaned, truncated = _strip_think(data["choices"][0]["message"].get("content", ""))
        return LLMResponse(
            model=data.get("model", self.model),
            content=cleaned,
            truncated_think=truncated,
            raw_usage=data.get("usage", {}),
        )
