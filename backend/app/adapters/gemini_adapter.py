"""Google Gemini unified adapter using the Generative Language REST API with function calling."""

import json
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


class GeminiAdapter(BaseModelAdapter):
    provider_name = "google"
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def _check_key(self) -> str:
        if not self.api_key:
            raise ProviderAuthError(
                "Google Gemini API key is not configured.", provider=self.provider_name
            )
        return self.api_key

    def _format_messages(
        self, messages: List[ModelMessage]
    ) -> Tuple[str, List[Dict[str, Any]]]:
        system_parts: List[str] = []
        contents: List[Dict[str, Any]] = []
        for msg in messages:
            if msg.role == "system":
                system_parts.append(msg.content)
            elif msg.role == "tool":
                try:
                    parsed = json.loads(msg.content)
                    response_obj = parsed if isinstance(parsed, dict) else {"result": parsed}
                except json.JSONDecodeError:
                    response_obj = {"result": msg.content}
                contents.append(
                    {
                        "role": "user",
                        "parts": [
                            {
                                "functionResponse": {
                                    "name": msg.tool_name or "tool",
                                    "response": response_obj,
                                }
                            }
                        ],
                    }
                )
            elif msg.role == "assistant":
                parts: List[Dict[str, Any]] = []
                if msg.content:
                    parts.append({"text": msg.content})
                for tc in msg.tool_calls:
                    parts.append(
                        {
                            "functionCall": {
                                "name": tc.name,
                                "args": tc.arguments,
                            }
                        }
                    )
                contents.append({"role": "model", "parts": parts or [{"text": ""}]})
            else:
                contents.append({"role": "user", "parts": [{"text": msg.content}]})
        return "\n\n".join(system_parts), contents

    def _format_tools(self, tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            {
                "functionDeclarations": [
                    {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": t["parameters"],
                    }
                    for t in tools
                ]
            }
        ]

    async def generate(
        self,
        messages: List[ModelMessage],
        tools: List[Dict[str, Any]],
    ) -> ModelResponse:
        api_key = self._check_key()
        system_prompt, contents = self._format_messages(messages)
        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": self.config.get("temperature", 0.0),
                "maxOutputTokens": self.config.get("max_tokens", 2048),
            },
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        if tools:
            payload["tools"] = self._format_tools(tools)

        url = f"{self.BASE_URL}/models/{self.model_identifier}:generateContent"
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                resp = await client.post(
                    url,
                    params={"key": api_key},
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Gemini request timed out after {self.request_timeout}s",
                retryable=True,
                provider=self.provider_name,
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Gemini network error: {exc}",
                retryable=True,
                provider=self.provider_name,
            ) from exc

        latency_ms = int((time.perf_counter() - start) * 1000)

        if resp.status_code in (401, 403):
            raise ProviderAuthError(
                f"Gemini authentication failed (HTTP {resp.status_code}).",
                status_code=resp.status_code,
                provider=self.provider_name,
            )
        if resp.status_code == 429 or resp.status_code >= 500:
            raise ProviderRateLimitError(
                f"Gemini transient error (HTTP {resp.status_code}): {resp.text[:300]}",
                retryable=True,
                status_code=resp.status_code,
                provider=self.provider_name,
            )
        if resp.status_code >= 400:
            raise ProviderError(
                f"Gemini API error (HTTP {resp.status_code}): {resp.text[:300]}",
                retryable=False,
                status_code=resp.status_code,
                provider=self.provider_name,
            )

        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise ProviderError(
                "Gemini returned no candidates.", retryable=False, provider=self.provider_name
            )
        candidate = candidates[0]
        parts = candidate.get("content", {}).get("parts", [])
        text_parts: List[str] = []
        tool_calls: List[ToolCallRequest] = []
        for idx, part in enumerate(parts):
            if "text" in part:
                text_parts.append(part["text"])
            elif "functionCall" in part:
                fc = part["functionCall"]
                tool_calls.append(
                    ToolCallRequest(
                        id=f"gemini_call_{idx}",
                        name=fc.get("name", ""),
                        arguments=fc.get("args", {}) if isinstance(fc.get("args"), dict) else {},
                    )
                )

        usage_raw = data.get("usageMetadata", {})
        prompt_tokens = int(usage_raw.get("promptTokenCount", 0))
        completion_tokens = int(usage_raw.get("candidatesTokenCount", 0))
        total_tokens = int(
            usage_raw.get("totalTokenCount", prompt_tokens + completion_tokens)
        )
        return ModelResponse(
            content="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
            finish_reason=candidate.get("finishReason", "STOP"),
            latency_ms=latency_ms,
            raw_metadata={"modelVersion": data.get("modelVersion")},
        )

    async def validate_connection(self) -> ConnectionCheckResult:
        if not self.api_key:
            return ConnectionCheckResult(
                valid=False,
                status="unconfigured",
                message="GOOGLE_API_KEY is not configured.",
            )
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    f"{self.BASE_URL}/models/{self.model_identifier}",
                    params={"key": self.api_key},
                )
            latency_ms = int((time.perf_counter() - start) * 1000)
            if resp.status_code == 200:
                return ConnectionCheckResult(
                    valid=True,
                    status="verified",
                    message=f"Verified Google Gemini model '{self.model_identifier}'.",
                    latency_ms=latency_ms,
                )
            return ConnectionCheckResult(
                valid=False,
                status="error",
                message=f"Gemini returned HTTP {resp.status_code}: {resp.text[:200]}",
                latency_ms=latency_ms,
            )
        except Exception as exc:
            return ConnectionCheckResult(
                valid=False,
                status="error",
                message=f"Gemini connection check failed: {exc}",
            )
