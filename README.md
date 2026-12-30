# AgentBench — Multi-Step AI Agent Evaluation Harness

**AgentBench** is an end-to-end, production-quality benchmark platform for evaluating and comparing frontier LLMs (**OpenAI GPT**, **Anthropic Claude**, and **Google Gemini**) on complex, multi-step financial and analytical tool-use workflows.

---

## Problem Statement

Evaluating frontier models on single-turn prompts fails to capture real-world agent reliability. Production AI agents must read multi-page financial PDFs, search across documents, run exact Python calculations, cite verifiable page-level evidence, handle tool errors, and emit schema-compliant outputs within latency and cost budgets.

AgentBench provides a transparent, repeatable, instrumented harness that measures **accuracy, calculation correctness, tool-use efficiency, citation fidelity, completeness, format compliance, reliability, token consumption, latency, and API cost** — backed by PostgreSQL persistence and automatic 7-category failure mode classification.

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js Dashboard (11 Pages, Recharts, SSE)"] <--> API["FastAPI Async API"]
    API --> Orch["Benchmark Runner (Sequential / Concurrent)"]
    Orch --> Engine["Multi-Step Agent Execution Engine"]
    Engine <--> Adapters["Unified Adapters (GPT, Claude, Gemini)"]
    Engine <--> Tools["Sandboxed Tools (PDF, Python Calc, Search, Citation, Output)"]
    Engine --> Traj["Trajectory Logger + SSE Event Bus"]
    Orch --> Grader["Weighted Grading Engine (0-100)"]
    Grader --> Fail["7-Category Failure Analyzer"]
    API & Traj & Grader & Fail --> PG[("PostgreSQL + Alembic")]
```

See [ARCHITECTURE.md](./ARCHITECTURE.md) and [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) for detailed sequence diagrams and ER schema.

---

## Tech Stack

- **Frontend:** Next.js 15 (App Router, TypeScript), Tailwind CSS v4, shadcn/ui-inspired primitives, Recharts, Lucide icons, Dark & Light themes.
- **Backend:** Python, FastAPI, Pydantic v2, Asyncio, httpx, pypdf, ReportLab.
- **Database:** PostgreSQL 16, SQLAlchemy 2.0 (async), Alembic migrations (with isolated SQLite async support for local dev/testing).
- **Testing & Deployment:** Pytest, pytest-asyncio, Docker, Docker Compose.

---

## Core Features

- **Model Management:** Configure OpenAI GPT, Anthropic Claude, and Google Gemini; store API keys encrypted at rest (Fernet) or via `.env`; toggle models; run live connection validation. Unconfigured providers are clearly labeled `unconfigured`.
- **Predefined & Custom Benchmark Tasks:**
  1. *Task 1: Financial Information Extraction* (revenue, expenses, net income, assets, liabilities, reporting period, page citations)
  2. *Task 2: Financial Ratio Calculation* (current ratio, debt-to-equity, gross margin, net profit margin via `python_calculator`)
  3. *Task 3: Multi-Document Analysis* (YoY comparison across multiple PDFs + discrepancy table)
  4. *Task 4: Research and Structured Memo* (grounded executive analytical memo)
  - Plus custom task authoring with configurable ground truth and grading weights.
- **Multi-Step Agent Execution Engine:** Controlled tool-calling loop with max tool-call limits, per-request & execution timeouts, exponential backoff retries, cooperative cancellation, token/cost tracking, and observable trajectory logging (no hidden chain-of-thought).
- **Sandboxed Tool Suite:**
  - `pdf_extractor` (page-preserved extraction + scanned PDF OCR warning detection)
  - `python_calculator` (AST-validated restricted math evaluator — no unrestricted `eval`/`exec`)
  - `file_search` (substring/regex search with doc & page references)
  - `citation_verifier` (verifies quotes/numbers against actual extracted page text)
  - `structured_output` (JSON, Markdown table, and memo schema validator)
- **Automated Grading (0–100):** Weighted deterministic scoring across Accuracy, Calculation, Tool Use, Citation Accuracy, Completeness, Format Compliance, Reliability, and Efficiency.
- **7-Category Failure Mode Analysis:** Automatically categorizes `unit_scale_mismatch`, `calculation_error`, `citation_drift`, `tool_selection_failure`, `tool_execution_failure`, `missing_information`, and `output_formatting_failure` with real percentages, examples, and engineering fixes.
- **Exports:** Downloadable CSV, JSON, and ReportLab PDF benchmark reports.

---

## Quick Start (Docker Compose — Recommended)

```bash
cp .env.example .env
# Optional: add OPENAI_API_KEY, ANTHROPIC_API_KEY, and/or GOOGLE_API_KEY to .env
docker compose up --build
```

- **Frontend Dashboard:** http://localhost:3000
- **Backend API & Swagger Docs:** http://localhost:8000/docs
- **PostgreSQL:** `localhost:5432`

---

## Local Development Setup

### 1. Environment Configuration
```bash
cp .env.example .env
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Run PostgreSQL migrations (when DATABASE_URL points to PostgreSQL):
alembic upgrade head

# Start FastAPI server:
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## Configuring Model API Keys

Set keys in `.env` (or configure them securely in the **Model Management** page, where keys are Fernet-encrypted using `SECRET_KEY`):

- `OPENAI_API_KEY` — OpenAI GPT models (`gpt-4o`, etc.)
- `ANTHROPIC_API_KEY` — Anthropic Claude models (`claude-3-5-sonnet-20241022`, etc.)
- `GOOGLE_API_KEY` — Google Gemini models (`gemini-2.5-flash`, etc.)

Click **Validate Connection** on any model card to verify live provider connectivity before launching a benchmark run.

---

## Executing Benchmarks & Interpreting Results

1. Go to **Benchmark Tasks** and upload your financial PDFs (or click **Load Sample Financial PDFs** to generate realistic FY2023 & FY2024 filings matching the predefined ground truth).
2. Go to **New Benchmark Run**, select models, tasks, execution mode (`concurrent` or `sequential`), and guardrails.
3. Watch real-time tool calls and grading in **Live Monitor**, inspect every event in **Trajectory Explorer**, compare models in **Model Comparison**, diagnose failure patterns in **Failure Analysis**, and export executive reports in **Reports & Exports**.

---

## Running Tests

The test suite uses deterministic mock adapters and isolated async databases so all tests run without paid API keys:

```bash
cd backend
pytest -v
```

Frontend verification:
```bash
cd frontend
npm run typecheck
npm run build
```

---

## Screenshots

*(Add screenshots of the Overview Dashboard, Live Execution Monitor, Trajectory Explorer, Model Comparison charts, and Failure Analysis views after running locally.)*

---

## Future Improvements

- Optional Tesseract / Cloud Vision OCR pipeline for scanned image-only financial filings.
- Optional LLM-as-a-Judge rubric scoring for open-ended executive memo prose alongside deterministic checks.
- Role-based access control (RBAC) and multi-workspace isolation for team deployments.
- Scheduled regression benchmarks via CI/CD webhooks.
