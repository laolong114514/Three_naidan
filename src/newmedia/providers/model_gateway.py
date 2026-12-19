"""Unified model access layer (DeepSeek / OpenAI-compatible / pluggable adapters).

All online model calls in the project go through :class:`ModelGateway`.  It
resolves the configured provider without leaking keys, keeps request/response
handling in one place, and exposes a small adapter protocol so additional
model APIs (e.g. Anthropic, Gemini, Ollama) can be registered later without
touching skills or the pipeline.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol


class ModelError(RuntimeError):
    """Normalized error raised by the model layer (safe to log / show)."""

    def __init__(
        self,
        message: str,
        *,
        provider: str = "",
        model: str = "",
        code: str = "model_error",
        status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.model = model
        self.code = code
        self.status = status


@dataclass
class ModelRequest:
    messages: list[dict[str, str]]
    temperature: float | None = None
    max_tokens: int | None = None
    response_format: str | None = "json"
    timeout_seconds: float | None = None


@dataclass
class ModelResponse:
    content: str
    provider: str
    model: str
    latency_ms: float
    usage: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] | None = None


class ModelAdapter(Protocol):
    """Adapter protocol for providers.

    Implementations receive the merged request plus the full app config and
    return a :class:`ModelResponse` or raise :class:`ModelError`.
    """

    def complete(self, request: ModelRequest, config: dict[str, Any]) -> ModelResponse:  # pragma: no cover - protocol
        ...


def _provider_section(config: dict[str, Any], provider: str) -> dict[str, Any]:
    llm = config.get("llm", {}) or {}
    providers = llm.get("providers", {}) or {}
    section = dict(providers.get(provider, {}) or {})
    # Backward compatibility with the original single-provider config keys.
    if provider == "openai":
        if not section.get("api_key") and llm.get("api_key"):
            section.setdefault("api_key", llm.get("api_key", ""))
        if not section.get("base_url") and llm.get("base_url"):
            section.setdefault("base_url", llm.get("base_url", ""))
        if not section.get("model") and llm.get("model"):
            section.setdefault("model", llm.get("model", ""))
    if provider == "deepseek":
        # Explicitly selecting DeepSeek with a generic key should still work in
        # custom deployments / tests; auto mode keeps keys provider-specific.
        if not section.get("api_key") and llm.get("api_key") and str(llm.get("provider", "")).lower() == "deepseek":
            section["api_key"] = llm.get("api_key", "")
    return section


class OpenAICompatibleAdapter:
    """Works with DeepSeek, OpenAI and any OpenAI-compatible chat endpoint."""

    def __init__(self, provider_id: str, default_base_url: str, default_model: str):
        self.provider_id = provider_id
        self.default_base_url = default_base_url
        self.default_model = default_model

    def options(self, config: dict[str, Any]) -> dict[str, Any]:
        llm = config.get("llm", {}) or {}
        section = _provider_section(config, self.provider_id)
        return {
            "api_key": str(section.get("api_key", "") or "").strip(),
            "base_url": str(section.get("base_url") or self.default_base_url).strip().rstrip("/"),
            "model": str(section.get("model") or self.default_model).strip(),
            "supports_json_mode": bool(section.get("supports_json_mode", True)),
            "timeout_seconds": float(section.get("timeout_seconds", llm.get("timeout_seconds", 35))),
        }

    def complete(self, request: ModelRequest, config: dict[str, Any]) -> ModelResponse:
        opts = self.options(config)
        if not opts["api_key"]:
            raise ModelError(
                f"{self.provider_id} 未配置 API Key",
                provider=self.provider_id,
                model=opts["model"],
                code="missing_api_key",
            )
        llm = config.get("llm", {}) or {}
        payload: dict[str, Any] = {
            "model": opts["model"],
            "messages": request.messages,
            "temperature": float(request.temperature if request.temperature is not None else llm.get("temperature", 0.5)),
            "max_tokens": int(request.max_tokens if request.max_tokens is not None else llm.get("max_tokens", 1800)),
            "stream": False,
        }
        if request.response_format == "json" and opts["supports_json_mode"]:
            payload["response_format"] = {"type": "json_object"}
        timeout = float(request.timeout_seconds or opts["timeout_seconds"])
        url = f"{opts['base_url']}/chat/completions"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {opts['api_key']}",
            },
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            body = json.loads(raw)
            content = body["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise TypeError("content is not str")
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:240]
            except Exception:  # noqa: BLE001
                pass
            detail = re.sub(r"\s+", " ", detail).strip()
            raise ModelError(
                f"{self.provider_id} HTTP {exc.code}" + (f"：{detail}" if detail else ""),
                provider=self.provider_id,
                model=opts["model"],
                code="http_error",
                status=int(exc.code),
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ModelError(
                f"{self.provider_id} 网络错误：{type(exc).__name__}",
                provider=self.provider_id,
                model=opts["model"],
                code="network_error",
            ) from exc
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise ModelError(
                f"{self.provider_id} 响应格式异常",
                provider=self.provider_id,
                model=opts["model"],
                code="bad_response",
            ) from exc
        latency_ms = round((time.perf_counter() - started) * 1000.0, 1)
        usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        return ModelResponse(
            content=content,
            provider=self.provider_id,
            model=str(body.get("model") or opts["model"]),
            latency_ms=latency_ms,
            usage=usage,
            raw={"id": body.get("id", ""), "finish_reason": (body.get("choices") or [{}])[0].get("finish_reason", "")},
        )


def extract_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object from a model reply (tolerates code fences)."""
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise ModelError("模型未返回 JSON", code="invalid_json")
        try:
            data = json.loads(raw[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ModelError(f"模型返回的 JSON 无法解析：{exc}", code="invalid_json") from exc
    if not isinstance(data, dict):
        raise ModelError("模型返回的 JSON 顶层不是对象", code="invalid_json")
    return data


class ModelGateway:
    """Provider-agnostic entry point with registry-based extensibility."""

    def __init__(self, config: dict[str, Any], adapters: dict[str, ModelAdapter] | None = None):
        self.config = config or {}
        self._adapters: dict[str, ModelAdapter] = {
            "deepseek": OpenAICompatibleAdapter("deepseek", "https://api.deepseek.com/v1", "deepseek-chat"),
            "openai": OpenAICompatibleAdapter("openai", "https://api.openai.com/v1", "gpt-4o-mini"),
            "custom": OpenAICompatibleAdapter("custom", "https://api.openai.com/v1", "custom-model"),
        }
        if adapters:
            self._adapters.update(adapters)

    def register_adapter(self, name: str, adapter: ModelAdapter) -> None:
        """Register a new model API adapter (future providers)."""
        self._adapters[name] = adapter

    def _adapter_options(self, provider: str) -> dict[str, Any]:
        adapter = self._adapters.get(provider)
        if adapter is None:
            return {"api_key": "", "model": ""}
        if isinstance(adapter, OpenAICompatibleAdapter):
            return adapter.options(self.config)
        if hasattr(adapter, "options"):
            return adapter.options(self.config)  # type: ignore[no-any-return]
        section = _provider_section(self.config, provider)
        return {
            "api_key": section.get("api_key", "") or ("custom-adapter" if getattr(adapter, "keyless", False) else ""),
            "model": section.get("model", provider),
        }

    def resolve_provider(self) -> dict[str, Any]:
        """Resolve effective provider without exposing credentials."""
        llm = self.config.get("llm", {}) or {}
        mode = str(llm.get("mode", "auto")).lower()
        requested = str(llm.get("provider", "auto") or "auto").lower()
        available: list[str] = []
        for name in self._adapters:
            opts = self._adapter_options(name)
            if opts.get("api_key"):
                available.append(name)
        if mode == "demo":
            return {"provider": "", "model": "", "configured": False, "reason": "llm_mode_demo", "available": available, "mode": mode}
        if requested != "auto":
            if requested not in self._adapters:
                return {"provider": requested, "model": "", "configured": False, "reason": "unknown_provider", "available": available, "mode": mode}
            opts = self._adapter_options(requested)
            if not opts.get("api_key"):
                return {"provider": requested, "model": opts.get("model", ""), "configured": False, "reason": "missing_api_key", "available": available, "mode": mode}
            return {"provider": requested, "model": opts.get("model", ""), "configured": True, "reason": "", "available": available, "mode": mode}
        # auto priority: DeepSeek first, then OpenAI, then custom.
        for name in ["deepseek", "openai", "custom", *[n for n in self._adapters if n not in {"deepseek", "openai", "custom"}]]:
            if name not in self._adapters:
                continue
            opts = self._adapter_options(name)
            if opts.get("api_key"):
                return {"provider": name, "model": opts.get("model", ""), "configured": True, "reason": "", "available": available, "mode": mode}
        return {"provider": "", "model": "", "configured": False, "reason": "missing_api_key", "available": available, "mode": mode}

    @property
    def configured(self) -> bool:
        return bool(self.resolve_provider()["configured"])

    def status(self) -> dict[str, Any]:
        resolved = self.resolve_provider()
        return {
            "configured": resolved["configured"],
            "provider": resolved["provider"],
            "model": resolved["model"],
            "reason": resolved["reason"],
            "available": resolved["available"],
            "mode": resolved["mode"],
        }

    def complete(self, request: ModelRequest, provider: str | None = None) -> ModelResponse:
        resolved = self.resolve_provider()
        chosen = provider or resolved["provider"]
        if not chosen:
            raise ModelError("未配置可用的模型 API Key", code=resolved["reason"] or "missing_api_key")
        adapter = self._adapters.get(chosen)
        if adapter is None:
            raise ModelError(f"不支持的模型提供方：{chosen}", provider=chosen, code="unknown_provider")
        opts = self._adapter_options(chosen)
        if not opts.get("api_key"):
            raise ModelError(f"{chosen} 未配置 API Key", provider=chosen, code="missing_api_key")
        try:
            return adapter.complete(request, self.config)
        except ModelError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize third-party adapter failures
            raise ModelError(f"{chosen} 调用失败：{type(exc).__name__}", provider=chosen, code="adapter_error") from exc
