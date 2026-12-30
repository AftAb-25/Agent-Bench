"""Anthropic Claude unified adapter using the Messages API with tool use."""

import time
from typing import Any, Dict, List, Tuple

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


class AnthropicAdapter(BaseModelAdapter):
    provider_name = "anthropic"
    BASE_URL = "https://api.anthropic.com/v1"
    API_VERSION = "2023-06-01"

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise ProviderAuthError(
                "Anthropic API key is not configured.", provider=self.provider_name
            )
        return {
            "x-api-key": self.api_key,
            "anthropic-version": self.API_VERSION,
            "content-type": "application/json",
        }

    def _format_messages(
        self, messages: List[ModelMessage]
    ) -> Tuple[str, List[Dict[str, Any]]]:
        system_parts: List[str] = []
        formatted: List[Dict[str, Any]] = []
        for msg in messages:
            if msg.role == "system":
                system_parts.append(msg.content)
            elif msg.role == "tool":
                formatted.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": msg.tool_call_id or "tool_0",
                                "content": msg.content,
                            }
                        ],
                    }
                )
            elif msg.role == "assistant" and msg.tool_calls:
                blocks: List[Dict[str, Any]] = []
                if msg.content:
                    blocks.append({"type": "text", "text": msg.content})
                for tc in msg.tool_calls:
                    blocks.append(
                        {
                            "type": "tool_use",
                            "id": tc.id,
                            "name": tc.name,
                            "input": tc.arguments,
                        }
                    )
                formatted.append({"role": "assistant", "content": blocks})
            else:
                formatted.append({"role": msg.role, "content": msg.content})
        return "\n\n".join(system_parts), formatted

    def _format_tools(self, tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in tools
        ]

    async def generate(
        self,
        messages: List[ModelMessage],
        tools: List[Dict[str, Any]],
    ) -> ModelResponse:
        headers = self._headers()
        system_prompt, formatted_messages = self._format_messages(messages)
        payload: Dict[str, Any] = {
            "model": self.model_identifier,
            "messages": formatted_messages,
            "max_tokens": self.config.get("max_tokens", 2048),
            "temperature": self.config.get("temperature", 0.0),
        }
        if system_prompt:
            payload["system"] = system_prompt
        if tools:
            payload["tools"] = self._format_tools(tools)

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                resp = await client.post(
                    f"{self.BASE_URL}/messages",
                    headers=headers,
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Anthropic request timed out after {self.request_timeout}s",
                retryable=True,
                provider=self.provider_name,
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Anthropic network error: {exc}",
                retryable=True,
                provider=self.provider_name,
            ) from exc

        latency_ms = int((time.perf_counter() - start) * 1000)

        if resp.status_code in (401, 403):
            raise ProviderAuthError(
                f"Anthropic authentication failed (HTTP {resp.status_code}).",
                status_code=resp.status_code,
                provider=self.provider_name,
            )
        if resp.status_code in (429, 529) or resp.status_code >= 500:
            raise ProviderRateLimitError(
                f"Anthropic transient error (HTTP {resp.status_code}): {resp.text[:300]}",
                retryable=True,
                status_code=resp.status_code,
                provider=self.provider_name,
            )
        if resp.status_code >= 400:
            raise ProviderError(
                f"Anthropic API error (HTTP {resp.status_code}): {resp.text[:300]}",
                retryable=False,
                status_code=resp.status_code,
                provider=self.provider_name,
            )

        data = resp.json()
        text_parts: List[str] = []
        tool_calls: List[ToolCallRequest] = []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text_parts.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                tool_calls.append(
                    ToolCallRequest(
                        id=block.get("id", "toolu_0"),
                        name=block.get("name", ""),
                        arguments=block.get("input", {}) if isinstance(block.get("input"), dict) else {},
                    )
                )

        usage_raw = data.get("usage", {})
        in_tok = int(usage_raw.get("input_tokens", 0))
        out_tok = int(usage_raw.get("output_tokens", 0))
        return ModelResponse(
            content="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            usage=TokenUsage(
                prompt_tokens=in_tok,
                completion_tokens=out_tok,
                total_tokens=in_tok + out_tok,
            ),
            finish_reason=data.get("stop_reason", "end_turn"),
            latency_ms=latency_ms,
            raw_metadata={"id": data.get("id"), "model": data.get("model")},
        )

    async def validate_connection(self) -> ConnectionCheckResult:
        if not self.api_key:
            return ConnectionCheckResult(
                valid=False,
                status="unconfigured",
                message="ANTHROPIC_API_KEY is not configured.",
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
                    message=f"Verified Anthropic model '{self.model_identifier}'.",
                    latency_ms=latency_ms,
                )
            return ConnectionCheckResult(
                valid=False,
                status="error",
                message=f"Anthropic returned HTTP {resp.status_code}: {resp.text[:200]}",
                latency_ms=latency_ms,
            )
        except Exception as exc:
            return ConnectionCheckResult(
                valid=False,
                status="error",
                message=f"Anthropic connection check failed: {exc}",
            )
