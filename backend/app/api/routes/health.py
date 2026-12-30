"""Health check and runtime settings endpoints."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.tools.registry import ToolRegistry

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
        "database_dialect": "postgresql" if "postgresql" in settings.DATABASE_URL else "sqlite",
    }


@router.get("/settings")
async def get_runtime_settings():
    settings = get_settings()
    registry = ToolRegistry()
    return {
        "app_name": settings.APP_NAME,
        "app_env": settings.APP_ENV,
        "log_level": settings.LOG_LEVEL,
        "database_dialect": "postgresql" if "postgresql" in settings.DATABASE_URL else "sqlite",
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "default_max_tool_calls": settings.DEFAULT_MAX_TOOL_CALLS,
        "default_execution_timeout_seconds": settings.DEFAULT_EXECUTION_TIMEOUT_SECONDS,
        "default_request_timeout_seconds": settings.DEFAULT_REQUEST_TIMEOUT_SECONDS,
        "default_max_retries": settings.DEFAULT_MAX_RETRIES,
        "default_concurrency_limit": settings.DEFAULT_CONCURRENCY_LIMIT,
        "available_tools": registry.list_names(),
        "env_keys_present": {
            "OPENAI_API_KEY": bool(settings.OPENAI_API_KEY),
            "ANTHROPIC_API_KEY": bool(settings.ANTHROPIC_API_KEY),
            "GOOGLE_API_KEY": bool(settings.GOOGLE_API_KEY),
        },
    }
