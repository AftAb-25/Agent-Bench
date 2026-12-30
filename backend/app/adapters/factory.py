"""Provider factory resolving unified model adapters."""

from typing import Any, Callable, Dict, Optional

from app.adapters.anthropic_adapter import AnthropicAdapter
from app.adapters.base import BaseModelAdapter
from app.adapters.gemini_adapter import GeminiAdapter
from app.adapters.openai_adapter import OpenAIAdapter
from app.core.config import get_settings
from app.core.security import resolve_provider_api_key
from app.db.models import ModelConfig

PROVIDER_MAP = {
    "openai": OpenAIAdapter,
    "anthropic": AnthropicAdapter,
    "google": GeminiAdapter,
}

# Optional test-only hook so automated tests can inject mock adapters without polluting production providers.
_TEST_ADAPTER_OVERRIDE: Optional[Callable[[ModelConfig], BaseModelAdapter]] = None


def set_test_adapter_override(
    override: Optional[Callable[[ModelConfig], BaseModelAdapter]]
) -> None:
    global _TEST_ADAPTER_OVERRIDE
    _TEST_ADAPTER_OVERRIDE = override


def create_adapter_for_model(
    model: ModelConfig,
    *,
    request_timeout: Optional[float] = None,
) -> BaseModelAdapter:
    if _TEST_ADAPTER_OVERRIDE is not None:
        return _TEST_ADAPTER_OVERRIDE(model)

    adapter_cls = PROVIDER_MAP.get(model.provider.lower())
    if not adapter_cls:
        raise ValueError(f"Unsupported model provider: {model.provider}")

    settings = get_settings()
    api_key = resolve_provider_api_key(model.encrypted_api_key, model.env_var_name)
    return adapter_cls(
        model_identifier=model.model_identifier,
        api_key=api_key,
        input_cost_per_1k=model.input_cost_per_1k,
        output_cost_per_1k=model.output_cost_per_1k,
        request_timeout=request_timeout or float(settings.DEFAULT_REQUEST_TIMEOUT_SECONDS),
        config=model.config or {},
    )
