# AgentBench — System Architecture

## 1. Overview

**AgentBench** is an end-to-end multi-step AI agent evaluation harness designed to benchmark frontier LLMs (OpenAI GPT, Anthropic Claude, Google Gemini) on complex, multi-step financial and analytical tool-use workflows.

Unlike simple prompt/response evaluators, AgentBench runs each model inside a real, instrumented tool-calling loop with strict safety boundaries, captures every observable execution event in PostgreSQL, streams live updates via Server-Sent Events (SSE), grades outputs deterministically against ground truth, and automatically classifies failure modes.

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend — Next.js (TypeScript, Tailwind, shadcn/ui, Recharts)"]
        UI_Dash["Overview & Model Comparison"]
        UI_Models["Model Management"]
        UI_Tasks["Benchmark Tasks & PDF Upload"]
        UI_Live["Live Execution Monitor (SSE)"]
        UI_Traj["Trajectory Explorer"]
        UI_Fail["Failure Analysis & Reports"]
    end

    subgraph API["Backend — FastAPI (Async Python)"]
        REST["REST API Layer (/api/v1/*)"]
        SSE["SSE Event Stream (/benchmarks/{id}/stream)"]
        Auth["Security & Secret Encryption (Fernet)"]
    end

    subgraph Core["Agent Execution & Evaluation Core"]
        Orch["Benchmark Runner (Sequential / Concurrent)"]
        Engine["Multi-Step Agent Execution Engine"]
        Adapters["Unified Model Adapter Layer"]
        Tools["Sandboxed Tool Registry"]
        TrajLog["Trajectory Logger & Event Bus"]
        Grader["Automated Weighted Grading Engine"]
        FailMod["7-Category Failure Mode Analyzer"]
        RepGen["CSV / JSON / PDF Report Generator"]
    end

    subgraph External["External LLM Providers"]
        OpenAI["OpenAI API (GPT)"]
        Anthropic["Anthropic API (Claude)"]
        Gemini["Google Gemini API"]
    end

    subgraph Storage["Persistence & Files"]
        PG[("PostgreSQL (SQLAlchemy 2.0 + Alembic)")]
        FS["Secure Local Document & Report Storage"]
    end

    Client <-->|JSON / Multipart| REST
    UI_Live <-->|text/event-stream| SSE
    REST --> Orch
    REST --> Auth
    REST --> RepGen
    Orch --> Engine
    Engine <--> Adapters
    Engine <--> Tools
    Engine --> TrajLog
    TrajLog --> SSE
    TrajLog --> PG
    Adapters --> OpenAI
    Adapters --> Anthropic
    Adapters --> Gemini
    Orch --> Grader
    Grader --> FailMod
    Grader --> PG
    FailMod --> PG
    Tools --> FS
    RepGen --> FS
    REST --> PG
```

## 3. Multi-Step Agent Execution Loop

```mermaid
sequenceDiagram
    participant Runner as Benchmark Runner
    participant Engine as Agent Execution Engine
    participant Adapter as Unified Model Adapter
    participant Registry as Tool Registry
    participant Logger as Trajectory Logger
    participant DB as PostgreSQL + SSE

    Runner->>Engine: Start TaskExecution(task, model, documents)
    Engine->>Logger: log(TASK_INITIATED)
    Logger->>DB: Persist event + publish SSE

    loop Until final answer OR max_tool_calls OR timeout
        Engine->>Logger: log(MODEL_REQUEST)
        Engine->>Adapter: generate(messages, tool_schemas)
        alt Transient error / rate limit
            Engine->>Logger: log(RETRY_ATTEMPT)
            Engine->>Adapter: Retry with exponential backoff
        end
        Adapter-->>Engine: ModelResponse(text, tool_calls, usage, cost)
        Engine->>Logger: log(MODEL_RESPONSE, tokens, cost)

        alt Model emitted tool calls
            loop For each tool_call
                Engine->>Logger: log(TOOL_SELECTED, args)
                Engine->>Registry: execute(tool_name, args, context)
                alt Invalid tool or bad args
                    Registry-->>Engine: ToolResult(success=False, error)
                    Engine->>Logger: log(TOOL_ERROR)
                else Valid execution
                    Registry-->>Engine: ToolResult(success=True, data)
                    Engine->>Logger: log(TOOL_RESPONSE)
                end
            end
        else Final answer received
            Engine->>Logger: log(FINAL_ANSWER)
            Engine-->>Runner: ExecutionResult(status=COMPLETED)
        end
    end
```

## 4. Automated Evaluation & Failure Analysis Pipeline

```mermaid
flowchart LR
    Exec["Completed/Failed TaskExecution"] --> Det["Deterministic Checks"]
    Det --> Num["Numeric & Tolerance Comparison"]
    Det --> Calc["Financial Ratio Verification"]
    Det --> Cit["Citation Grounding Check"]
    Det --> ToolChk["Required Tool Usage Check"]
    Det --> Schema["JSON / Table / Memo Schema Check"]

    Num & Calc & Cit & ToolChk & Schema --> Scorer["Weighted Scorer (0-100)"]
    Scorer --> EvalDB[("evaluation_results")]

    Num & Calc & Cit & ToolChk & Schema --> Classifier["Failure Mode Classifier"]
    Classifier --> F1["unit_scale_mismatch"]
    Classifier --> F2["calculation_error"]
    Classifier --> F3["citation_drift"]
    Classifier --> F4["tool_selection_failure"]
    Classifier --> F5["tool_execution_failure"]
    Classifier --> F6["missing_information"]
    Classifier --> F7["output_formatting_failure"]
    F1 & F2 & F3 & F4 & F5 & F6 & F7 --> FailDB[("failure_records")]
```

## 5. Modular Folder Structure

```text
agent-bench/
├── backend/
│   ├── alembic/                  # Database migrations
│   ├── app/
│   │   ├── api/routes/           # Modular FastAPI routers
│   │   ├── adapters/             # Unified LLM provider adapters (OpenAI, Anthropic, Gemini, Mock)
│   │   ├── core/                 # Settings, structured JSON logging, encryption & file security
│   │   ├── db/                   # SQLAlchemy 2.0 async engine, ORM models, seeders
│   │   ├── engine/               # Multi-step agent runner, trajectory logger, benchmark orchestrator
│   │   ├── evaluation/           # Weighted deterministic grader & failure mode analyzer
│   │   ├── repositories/         # Data access layer
│   │   ├── schemas/              # Pydantic v2 request/response DTOs
│   │   ├── services/             # Document ingestion, PDF/CSV/JSON report exports, sample PDFs
│   │   └── tools/                # Sandboxed tools (PDF, Python calc, Search, Citation, Structured Output)
│   ├── tests/                    # Unit, integration, and end-to-end pytest suites
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/                  # 11 Next.js App Router pages
│   │   ├── components/           # UI primitives, layout shell, Recharts visualizations
│   │   └── lib/                  # Typed API client, domain types, formatting helpers
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── ARCHITECTURE.md
├── DATABASE_SCHEMA.md
├── API_DOCUMENTATION.md
├── CONTRIBUTING.md
└── README.md
```

## 6. Key Architectural Decisions & Risk Mitigations

| Risk / Decision | Architectural Solution |
| --- | --- |
| **Arbitrary code execution in Python Calculator** | No `eval`/`exec` on raw strings with builtins. Uses Python `ast.parse` with a strict allowlist of mathematical AST nodes, operators, and safe `math`/`statistics`/`decimal` functions, plus operation count and magnitude guards. |
| **API key exposure** | Keys are never hardcoded or logged. Stored encrypted at rest using Fernet symmetric encryption derived from `SECRET_KEY`, or read from environment variables. API responses only return masked previews (e.g., `sk-...4a9f`) and boolean `is_configured` flags. |
| **Missing provider API keys** | Providers without valid keys are explicitly reported as `unconfigured`. Connection tests fail honestly with provider diagnostics. Unit/integration/E2E tests use an explicit `MockModelAdapter` that is never disguised as a real provider. |
| **Scanned or corrupt PDFs** | PDF extractor validates `%PDF` magic bytes, enforces upload size limits, extracts page-indexed text via `pypdf`, detects low-text scanned pages, and returns structured OCR limitation warnings rather than silent empty strings. |
| **Long-running multi-step benchmarks** | Executed via `asyncio` background tasks with cooperative cancellation (`asyncio.Event`), per-request and per-execution timeouts, exponential backoff retries on transient provider errors, and real-time SSE streaming. |
| **Database portability & testing** | Primary target is PostgreSQL 16 (`postgresql+asyncpg`) with Alembic migrations. ORM types avoid dialect lock-in where possible so the automated test suite can run cleanly against isolated SQLite async databases as well as PostgreSQL. |
