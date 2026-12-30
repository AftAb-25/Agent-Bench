"""OpenAI GPT unified adapter using the Chat Completions API with tool calling."""

import json
import time
from typing import Any, Dict, List

import httpx

from app.adapters.base import (
    BaseModelAdapter,
    ConnectionCheckResult,
    ModelMessage,
    ModelResponse,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    TokenUsage,
    ToolCallRequest,
)


class OpenAIAdapter(BaseModelAdapter):
    provider_name = "openai"
    BASE_URL = "https://api.openai.com/v1"

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise ProviderAuthError(
                "OpenAI API key is not configured.", provider=self.provider_name
            )
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _format_messages(self, messages: List[ModelMessage]) -> List[Dict[str, Any]]:
        formatted: List[Dict[str, Any]] = []
        for msg in messages:
            if msg.role == "tool":
                formatted.append(
                    {
                        "role": "tool",
                        "tool_call_id": msg.tool_call_id or "call_unknown",
                        "content": msg.content,
                    }
                )
            elif msg.role == "assistant" and msg.tool_calls:
                formatted.append(
                    {
                        "role": "assistant",
                        "content": msg.content or None,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.name,
                                    "arguments": json.dumps(tc.arguments),
                                },
                            }
                            for tc in msg.tool_calls
                        ],
                    }
                )
            else:
                formatted.append({"role": msg.role, "content": msg.content})
        return formatted

    def _format_tools(self, tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in tools
        ]

    async def generate(
        self,
        messages: List[ModelMessage],
        tools: List[Dict[str, Any]],
    ) -> ModelResponse:
        headers = self._headers()
        payload: Dict[str, Any] = {
            "model": self.model_identifier,
            "messages": self._format_messages(messages),
            "temperature": self.config.get("temperature", 0.0),
            "max_tokens": self.config.get("max_tokens", 2048),
        }
        if tools:
            payload["tools"] = self._format_tools(tools)
            payload["tool_choice"] = "auto"

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                resp = await client.post(
                    f"{self.BASE_URL}/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"OpenAI request timed out after {self.request_timeout}s",
                retryable=True,
                provider=self.provider_name,
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"OpenAI network error: {exc}",
                retryable=True,
                provider=self.provider_name,
            ) from exc

        latency_ms = int((time.perf_counter() - start) * 1000)

        if resp.status_code in (401, 403):
            raise ProviderAuthError(
                f"OpenAI authentication failed (HTTP {resp.status_code}).",
                status_code=resp.status_code,
                provider=self.provider_name,
            )
        if resp.status_code == 429 or resp.status_code >= 500:
            raise ProviderRateLimitError(
                f"OpenAI transient error (HTTP {resp.status_code}): {resp.text[:300]}",
                retryable=True,
                status_code=resp.status_code,
                provider=self.provider_name,
            )
        if resp.status_code >= 400:
            raise ProviderError(
                f"OpenAI API error (HTTP {resp.status_code}): {resp.text[:300]}",
                retryable=False,
                status_code=resp.status_code,
                provider=self.provider_name,
            )

        data = resp.json()
        choice = data["choices"][0]
        msg = choice.get("message", {})
        parsed_tool_calls: List[ToolCallRequest] = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            raw_args = fn.get("arguments", "{}")
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except json.JSONDecodeError:
                args = {"_raw": raw_args}
            parsed_tool_calls.append(
                ToolCallRequest(
                    id=tc.get("id", "call_0"),
                    name=fn.get("name", ""),
                    arguments=args if isinstance(args, dict) else {"value": args},
                )
            )

        usage_raw = data.get("usage", {})
        usage = TokenUsage(
            prompt_tokens=int(usage_raw.get("prompt_tokens", 0)),
            completion_tokens=int(usage_raw.get("completion_tokens", 0)),
            total_tokens=int(usage_raw.get("total_tokens", 0)),
        )
        return ModelResponse(
            content=msg.get("content") or "",
            tool_calls=parsed_tool_calls,
            usage=usage,
            finish_reason=choice.get("finish_reason", "stop"),
            latency_ms=latency_ms,
            raw_metadata={"id": data.get("id"), "model": data.get("model")},
        )

    async def validate_connection(self) -> ConnectionCheckResult:
        if not self.api_key:
            return ConnectionCheckResult(
                valid=False,
                status="unconfigured",
                message="OPENAI_API_KEY is not configured.",
            )
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    f"{self.BASE_URL}/models/{self.model_identifier}",
                    headers=self._headers(),
                )
            latency_ms = int((time.perf_counter() - start) * 1000)
            if resp.status_code == 200:
                return ConnectionCheckResult(
                    valid=True,
                    status="verified",
                    message=f"Verified OpenAI model '{self.model_identifier}'.",
                    latency_ms=latency_ms,
                )
            return ConnectionCheckResult(
                valid=False,
                status="error",
                message=f"OpenAI returned HTTP {resp.status_code}: {resp.text[:200]}",
                latency_ms=latency_ms,
            )
        except Exception as exc:
            return ConnectionCheckResult(
                valid=False,
                status="error",
                message=f"OpenAI connection check failed: {exc}",
            )
