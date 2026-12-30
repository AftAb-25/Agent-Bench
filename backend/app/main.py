"""AgentBench FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    analytics,
    benchmarks,
    documents,
    health,
    models,
    reports,
    tasks,
    trajectories,
)
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.seed import seed_database
from app.db.session import AsyncSessionLocal, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    await init_db()
    async with AsyncSessionLocal() as session:
        await seed_database(session)
    app.state.session_factory = AsyncSessionLocal
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AgentBench API",
        description="End-to-End Multi-Step AI Agent Evaluation Harness",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = "/api/v1"
    app.include_router(health.router, prefix=prefix)
    app.include_router(models.router, prefix=prefix)
    app.include_router(tasks.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(benchmarks.router, prefix=prefix)
    app.include_router(trajectories.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    return app


app = create_app()
