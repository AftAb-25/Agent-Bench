"""Shared pytest fixtures and test-only deterministic MockModelAdapter."""

import asyncio
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.adapters.base import (
    BaseModelAdapter,
    ConnectionCheckResult,
    ModelMessage,
    ModelResponse,
    TokenUsage,
)
from app.adapters.factory import set_test_adapter_override
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import get_db
from app.main import create_app


class ScriptedMockAdapter(BaseModelAdapter):
    """Test-only adapter returning scripted ModelResponse objects in sequence."""

    provider_name = "mock"

    def __init__(
        self,
        model_identifier: str,
        responses: List[ModelResponse | Exception],
        **kwargs: Any,
    ):
        super().__init__(model_identifier=model_identifier, api_key="mock-test-key", **kwargs)
        self._responses = list(responses)
        self.call_history: List[List[ModelMessage]] = []

    async def generate(
        self,
        messages: List[ModelMessage],
        tools: List[Dict[str, Any]],
    ) -> ModelResponse:
        self.call_history.append(list(messages))
        if not self._responses:
            return ModelResponse(
                content="{}",
                usage=TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
            )
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt

    async def validate_connection(self) -> ConnectionCheckResult:
        return ConnectionCheckResult(
            valid=True, status="verified", message="Mock adapter verified.", latency_ms=1
        )


@pytest_asyncio.fixture
async def db_session_factory(
    tmp_path: Path,
) -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    db_file = tmp_path / "test_agentbench.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with factory() as session:
        await seed_database(session)

    yield factory

    await engine.dispose()


@pytest_asyncio.fixture
async def api_client(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[httpx.AsyncClient, None]:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("REPORT_DIR", str(tmp_path / "reports"))
    from app.core.config import get_settings

    get_settings.cache_clear()

    app = create_app()
    app.state.session_factory = db_session_factory

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    set_test_adapter_override(None)
    get_settings.cache_clear()
