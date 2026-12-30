"""Unified LLM Model Adapter abstraction, normalized message/tool-call types, and pricing."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class ProviderError(Exception):
    """Base error raised by LLM provider adapters."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        status_code: Optional[int] = None,
        provider: str = "",
    ):
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code
        self.provider = provider


class ProviderAuthError(ProviderError):
    """Raised when an API key is missing, invalid, or unauthorized."""


class ProviderRateLimitError(ProviderError):
    """Raised on HTTP 429 or transient quota/throttling errors."""


@dataclass
class ToolCallRequest:
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class ModelMessage:
    role: str  # system | user | assistant | tool
    content: str = ""
    tool_calls: List[ToolCallRequest] = field(default_factory=list)
    tool_call_id: Optional[str] = None
    tool_name: Optional[str] = None


@dataclass
class ModelResponse:
    content: str
    tool_calls: List[ToolCallRequest] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)
    finish_reason: str = "stop"
    latency_ms: int = 0
    raw_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConnectionCheckResult:
    valid: bool
    status: str  # verified | unconfigured | error
    message: str
    latency_ms: Optional[int] = None


class BaseModelAdapter(ABC):
    """Unified interface implemented by every frontier LLM provider adapter."""

    provider_name: str = "base"

    def __init__(
        self,
        model_identifier: str,
        api_key: Optional[str],
        *,
        input_cost_per_1k: float = 0.0025,
        output_cost_per_1k: float = 0.01,
        request_timeout: float = 45.0,
        config: Optional[Dict[str, Any]] = None,
    ):
        self.model_identifier = model_identifier
        self.api_key = api_key.strip() if api_key else None
        self.input_cost_per_1k = input_cost_per_1k
        self.output_cost_per_1k = output_cost_per_1k
        self.request_timeout = request_timeout
        self.config = config or {}

    def estimate_cost(self, usage: TokenUsage) -> float:
        input_cost = (usage.prompt_tokens / 1000.0) * self.input_cost_per_1k
        output_cost = (usage.completion_tokens / 1000.0) * self.output_cost_per_1k
        return round(input_cost + output_cost, 6)

    @abstractmethod
    async def generate(
        self,
        messages: List[ModelMessage],
        tools: List[Dict[str, Any]],
    ) -> ModelResponse:
        """Send conversation history and tool schemas to the model and return a normalized response."""

    @abstractmethod
    async def validate_connection(self) -> ConnectionCheckResult:
        """Actively validate the API key and model connectivity against the provider API."""
