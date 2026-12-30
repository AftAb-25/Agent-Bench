"""Schemas for Model Management."""

from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field

ProviderType = Literal["openai", "anthropic", "google"]


class ModelCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    provider: ProviderType
    model_identifier: str = Field(..., min_length=2, max_length=120)
    api_key: Optional[str] = Field(default=None, description="Optional API key; encrypted at rest.")
    env_var_name: Optional[str] = Field(default=None, max_length=80)
    is_enabled: bool = True
    input_cost_per_1k: float = Field(default=0.0025, ge=0)
    output_cost_per_1k: float = Field(default=0.01, ge=0)
    config: Dict[str, Any] = Field(default_factory=lambda: {"temperature": 0.0, "max_tokens": 2048})


class ModelUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    api_key: Optional[str] = Field(default=None, description="Set new API key; empty string clears stored key.")
    env_var_name: Optional[str] = None
    is_enabled: Optional[bool] = None
    input_cost_per_1k: Optional[float] = Field(default=None, ge=0)
    output_cost_per_1k: Optional[float] = Field(default=None, ge=0)
    config: Optional[Dict[str, Any]] = None


class ModelRead(BaseModel):
    id: str
    name: str
    provider: str
    model_identifier: str
    env_var_name: Optional[str] = None
    is_enabled: bool
    is_configured: bool
    connection_status: str
    last_error: Optional[str] = None
    api_key_masked: Optional[str] = None
    input_cost_per_1k: float
    output_cost_per_1k: float
    config: Dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ModelValidationResult(BaseModel):
    model_id: str
    provider: str
    model_identifier: str
    valid: bool
    status: str
    message: str
    latency_ms: Optional[int] = None
