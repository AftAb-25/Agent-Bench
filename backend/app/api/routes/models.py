"""Model management endpoints: CRUD, secure API key storage, and live connection validation."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.factory import create_adapter_for_model
from app.core.security import encrypt_api_key, mask_api_key, resolve_provider_api_key
from app.db.models import ModelConfig
from app.db.session import get_db
from app.schemas.models import ModelCreate, ModelRead, ModelUpdate, ModelValidationResult

router = APIRouter(prefix="/models", tags=["models"])

DEFAULT_ENV_VARS = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "google": "GOOGLE_API_KEY",
}


def _to_model_read(model: ModelConfig) -> ModelRead:
    resolved = resolve_provider_api_key(model.encrypted_api_key, model.env_var_name)
    is_configured = bool(resolved)
    conn_status = model.connection_status
    if not is_configured:
        conn_status = "unconfigured"
    elif conn_status == "unconfigured":
        conn_status = "configured"

    return ModelRead(
        id=model.id,
        name=model.name,
        provider=model.provider,
        model_identifier=model.model_identifier,
        env_var_name=model.env_var_name,
        is_enabled=model.is_enabled,
        is_configured=is_configured,
        connection_status=conn_status,
        last_error=model.last_error,
        api_key_masked=mask_api_key(resolved),
        input_cost_per_1k=model.input_cost_per_1k,
        output_cost_per_1k=model.output_cost_per_1k,
        config=model.config or {},
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


@router.get("", response_model=List[ModelRead])
async def list_models(db: AsyncSession = Depends(get_db)):
    models = list((await db.scalars(select(ModelConfig).order_by(ModelConfig.created_at))).all())
    return [_to_model_read(m) for m in models]


@router.post("", response_model=ModelRead, status_code=status.HTTP_201_CREATED)
async def create_model(payload: ModelCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.scalar(
        select(ModelConfig).where(
            ModelConfig.provider == payload.provider,
            ModelConfig.model_identifier == payload.model_identifier,
        )
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Model '{payload.provider}/{payload.model_identifier}' already exists.",
        )

    env_var = payload.env_var_name or DEFAULT_ENV_VARS.get(payload.provider)
    encrypted = encrypt_api_key(payload.api_key.strip()) if payload.api_key else None
    resolved = resolve_provider_api_key(encrypted, env_var)
    is_configured = bool(resolved)

    model = ModelConfig(
        name=payload.name,
        provider=payload.provider,
        model_identifier=payload.model_identifier,
        encrypted_api_key=encrypted,
        env_var_name=env_var,
        is_enabled=payload.is_enabled,
        is_configured=is_configured,
        connection_status="configured" if is_configured else "unconfigured",
        input_cost_per_1k=payload.input_cost_per_1k,
        output_cost_per_1k=payload.output_cost_per_1k,
        config=payload.config,
    )
    db.add(model)
    await db.commit()
    await db.refresh(model)
    return _to_model_read(model)


@router.patch("/{model_id}", response_model=ModelRead)
async def update_model(
    model_id: str, payload: ModelUpdate, db: AsyncSession = Depends(get_db)
):
    model = await db.get(ModelConfig, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")

    if payload.name is not None:
        model.name = payload.name
    if payload.env_var_name is not None:
        model.env_var_name = payload.env_var_name
    if payload.is_enabled is not None:
        model.is_enabled = payload.is_enabled
    if payload.input_cost_per_1k is not None:
        model.input_cost_per_1k = payload.input_cost_per_1k
    if payload.output_cost_per_1k is not None:
        model.output_cost_per_1k = payload.output_cost_per_1k
    if payload.config is not None:
        model.config = payload.config
    if payload.api_key is not None:
        trimmed = payload.api_key.strip()
        model.encrypted_api_key = encrypt_api_key(trimmed) if trimmed else None
        model.last_error = None

    resolved = resolve_provider_api_key(model.encrypted_api_key, model.env_var_name)
    model.is_configured = bool(resolved)
    if not model.is_configured:
        model.connection_status = "unconfigured"
    elif payload.api_key is not None:
        model.connection_status = "configured"

    await db.commit()
    await db.refresh(model)
    return _to_model_read(model)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model(model_id: str, db: AsyncSession = Depends(get_db)):
    model = await db.get(ModelConfig, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")
    await db.delete(model)
    await db.commit()


@router.post("/{model_id}/validate", response_model=ModelValidationResult)
async def validate_model_connection(model_id: str, db: AsyncSession = Depends(get_db)):
    model = await db.get(ModelConfig, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")

    adapter = create_adapter_for_model(model)
    result = await adapter.validate_connection()

    model.is_configured = result.status != "unconfigured"
    model.connection_status = result.status
    model.last_error = None if result.valid else result.message
    await db.commit()

    return ModelValidationResult(
        model_id=model.id,
        provider=model.provider,
        model_identifier=model.model_identifier,
        valid=result.valid,
        status=result.status,
        message=result.message,
        latency_ms=result.latency_ms,
    )
