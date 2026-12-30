# Contributing to AgentBench

Thank you for contributing to **AgentBench**.

## Development Workflow

1. Fork and clone the repository.
2. Copy `.env.example` to `.env` and configure local settings.
3. Follow separation of concerns:
   - **Adapters** (`backend/app/adapters/`): Provider API translation only.
   - **Tools** (`backend/app/tools/`): Sandboxed, side-effect-safe tool implementations.
   - **Engine** (`backend/app/engine/`): Multi-step loop, retries, timeouts, and trajectory logging.
   - **Evaluation** (`backend/app/evaluation/`): Deterministic grading and failure mode classification.
4. Never commit `.env` files, API keys, or hardcoded benchmark data.

## Running Checks Before Opening a PR

Backend tests:
```bash
cd backend
pytest -v
```

Frontend typecheck and build:
```bash
cd frontend
npm run typecheck
npm run build
```

## Adding a New Tool

1. Subclass `BaseTool` in `backend/app/tools/`.
2. Define a strict JSON Schema for `parameters_schema`.
3. Register it in `ToolRegistry._default_tools()`.
4. Add unit tests covering both valid execution and security/error cases.
