"""OpenAI-compatible chat clients: shared BaseChatClient + LocalQwenClient & OpenAIClient."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MAX_TOKENS, LLM_MODEL, LLM_TEMPERATURE

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
_LOCAL_MARKERS = ("02.wgs", "hpap_pdfs", "pancdb_clinical_pdfs", "fastq", "cram", "bam")
_PHI_KEYS = ('"unos_id"', '"ssn"', '"mrn"', '"date_of_birth"', '"patient_name"')


class PrivacyEgressError(RuntimeError):
    """Raised when private or local-only content attempts outbound egress to a remote endpoint."""


@dataclass(frozen=True)
class LLMResponse:
    model: str
    content: str
    truncated_think: bool
    raw_usage: dict[str, Any]
    reasoning: str = ""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def is_local_url(base_url: str) -> bool:
    host = (urllib.parse.urlparse(base_url).hostname or "").lower()
    return host in _LOCAL_HOSTS


def _strip_think(text: str) -> tuple[str, bool]:
    raw = text or ""
    if "<think>" in raw.lower() and "</think>" not in raw.lower():
        return "", True
    return _THINK_RE.sub("", raw).strip(), False


class BaseChatClient:
    """Shared stdlib HTTP transport for OpenAI-compatible /v1/chat/completions servers."""

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout: int = 120,
        bypass_proxy: bool = False,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        handlers: list[Any] = [_NoRedirect]
        if bypass_proxy:
            handlers.insert(0, urllib.request.ProxyHandler({}))
        self._http = urllib.request.build_opener(*handlers)

    def _headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json"}

    def _build_payload(
        self,
        messages: list[dict[str, Any]],
        temperature: float,
        max_tokens: int,
    ) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

    def _check_before_send(self, messages: list[dict[str, Any]]) -> None:
        """Hook for subclass availability and privacy guards."""

    def _get_models(self) -> list[dict[str, Any]] | None:
        req = urllib.request.Request(
            f"{self.base_url}/models",
            headers=self._headers(),
            method="GET",
        )
        try:
            with self._http.open(req, timeout=5) as resp:
                if resp.status != 200:
                    return None
                return json.load(resp).get("data", [])
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
            return None

    def is_available(self) -> bool:
        return self._get_models() is not None

    def chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = LLM_TEMPERATURE,
        max_tokens: int = LLM_MAX_TOKENS,
    ) -> LLMResponse:
        self._check_before_send(messages)
        body = json.dumps(self._build_payload(messages, temperature, max_tokens)).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers=self._headers(),
            method="POST",
        )
        with self._http.open(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        msg = data["choices"][0]["message"]
        msg_content = msg.get("content", "")
        if isinstance(msg_content, list):
            msg_content = "".join(
                part.get("text", "") for part in msg_content if isinstance(part, dict)
            )
        reasoning = str(msg.get("reasoning_content") or "").strip()
        cleaned, truncated = _strip_think(str(msg_content or ""))
        if not cleaned and reasoning:
            truncated = True
        return LLMResponse(
            model=data.get("model", self.model),
            content=cleaned,
            truncated_think=truncated,
            raw_usage=data.get("usage", {}),
            reasoning=reasoning,
        )


class LocalQwenClient(BaseChatClient):
    """Loopback-only client for local official Qwen (Seppia / vLLM / llama.cpp)."""

    def __init__(
        self,
        base_url: str = LLM_BASE_URL,
        model: str = LLM_MODEL,
        *,
        timeout: int = 120,
        enable_thinking: bool = False,
        reasoning_effort: str | None = None,
    ) -> None:
        if not is_local_url(base_url):
            raise ValueError(f"LocalQwenClient requires a loopback URL, got: {base_url}")
        if "uncensored" in model.lower() or "heretic" in model.lower():
            raise ValueError(f"Refusing uncensored model per project config: {model}")
        if reasoning_effort is not None and not enable_thinking:
            raise ValueError("reasoning_effort requires enable_thinking=True")
        super().__init__(base_url, model, timeout=timeout, bypass_proxy=True)
        self.enable_thinking = enable_thinking
        self.reasoning_effort = reasoning_effort

    def is_available(self) -> bool:
        models = self._get_models()
        return models is not None and any(m.get("id") == self.model for m in models)

    def _build_payload(
        self,
        messages: list[dict[str, Any]],
        temperature: float,
        max_tokens: int,
    ) -> dict[str, Any]:
        payload = super()._build_payload(messages, temperature, max_tokens)
        kwargs: dict[str, Any] = {"enable_thinking": self.enable_thinking}
        if self.enable_thinking:
            if self.reasoning_effort is not None:
                kwargs["reasoning_effort"] = self.reasoning_effort
            payload.setdefault("top_p", 0.95)
            payload.setdefault("top_k", 20)
        payload["chat_template_kwargs"] = kwargs
        return payload

    def _check_before_send(self, messages: list[dict[str, Any]]) -> None:
        if not self.is_available():
            raise RuntimeError(f"Configured local model unavailable: {self.model} at {self.base_url}")


class OpenAIClient(BaseChatClient):
    """Client for OpenAI or remote OpenAI-compatible endpoints with outbound privacy checks."""

    def __init__(
        self,
        model: str,
        *,
        base_url: str = "https://api.openai.com/v1",
        api_key: str | None = None,
        timeout: int = 120,
        allow_remote: bool = False,
    ) -> None:
        super().__init__(base_url, model, timeout=timeout, bypass_proxy=is_local_url(base_url))
        self.api_key = (
            api_key
            if api_key is not None
            else (LLM_API_KEY or os.environ.get("TESSERA_API_KEY") or os.environ.get("OPENAI_API_KEY") or "")
        )
        self.allow_remote = allow_remote

    def _headers(self) -> dict[str, str]:
        headers = super()._headers()
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def is_available(self) -> bool:
        if not is_local_url(self.base_url) and not self.api_key:
            return False
        return super().is_available()

    def _build_payload(
        self,
        messages: list[dict[str, Any]],
        temperature: float,
        max_tokens: int,
    ) -> dict[str, Any]:
        payload = super()._build_payload(messages, temperature, max_tokens)
        low = self.model.lower()
        if re.match(r"^(o\d|gpt-[56])", low):
            payload["max_completion_tokens"] = payload.pop("max_tokens")
            if re.match(r"^(o\d|gpt-6)", low):
                payload.pop("temperature", None)
        return payload

    def _check_before_send(self, messages: list[dict[str, Any]]) -> None:
        if is_local_url(self.base_url):
            return
        if not self.allow_remote:
            raise PrivacyEgressError(
                "Refusing remote OpenAI egress without allow_remote=True. "
                "Use LocalQwenClient for private clinical data."
            )
        if not self.api_key:
            raise RuntimeError("Missing API key (set OPENAI_API_KEY or TESSERA_API_KEY)")
        blob = json.dumps(messages, sort_keys=True, ensure_ascii=True).lower()
        for marker in _LOCAL_MARKERS:
            if marker in blob:
                raise PrivacyEgressError(f"Blocked local-only marker: {marker}")
        for key in _PHI_KEYS:
            if key in blob:
                raise PrivacyEgressError(f"Blocked PHI field: {key}")


def make_client(
    base_url: str = LLM_BASE_URL,
    model: str = LLM_MODEL,
    *,
    api_key: str | None = None,
    allow_remote: bool = False,
    timeout: int = 120,
    enable_thinking: bool = False,
    reasoning_effort: str | None = None,
) -> BaseChatClient:
    """Return LocalQwenClient for local Qwen endpoints, else OpenAIClient."""
    if is_local_url(base_url) and "qwen" in model.lower():
        return LocalQwenClient(
            base_url=base_url,
            model=model,
            timeout=timeout,
            enable_thinking=enable_thinking,
            reasoning_effort=reasoning_effort,
        )
    return OpenAIClient(
        model=model,
        base_url=base_url,
        api_key=api_key,
        timeout=timeout,
        allow_remote=allow_remote,
    )
