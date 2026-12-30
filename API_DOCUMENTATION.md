# AgentBench — REST & SSE API Documentation

Base URL: `http://localhost:8000/api/v1`  
Interactive OpenAPI / Swagger UI: `http://localhost:8000/docs`

## 1. Health & Settings

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Returns service health, environment, and active database dialect. |
| `GET` | `/settings` | Returns runtime guardrails, registered sandboxed tools, and env key presence flags. |

## 2. Model Management

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/models` | List all configured models (API keys are masked; never returned in plaintext). |
| `POST` | `/models` | Add a new OpenAI, Anthropic, or Google Gemini model configuration. |
| `PATCH` | `/models/{model_id}` | Update model parameters, enable/disable toggle, or encrypted API key. |
| `DELETE` | `/models/{model_id}` | Remove a model configuration. |
| `POST` | `/models/{model_id}/validate` | Actively validate API key and connectivity against the provider API. |

## 3. Benchmark Tasks

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/tasks` | List all predefined and custom benchmark tasks. |
| `GET` | `/tasks/{task_id}` | Retrieve full task specification, schema, and ground truth. |
| `POST` | `/tasks` | Create a custom benchmark task with ground truth and grading weights. |
| `PATCH` | `/tasks/{task_id}` | Update task configuration. |
| `DELETE` | `/tasks/{task_id}` | Delete a benchmark task. |

## 4. Document Uploads

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/documents` | List uploaded PDF documents and extraction status. |
| `POST` | `/documents/upload` | Upload and extract a PDF (`multipart/form-data`, validated `%PDF-` header & size limit). |
| `POST` | `/documents/load-samples` | Generate and ingest realistic FY2023 & FY2024 sample financial PDFs. |
| `GET` | `/documents/{document_id}/pages` | Inspect page-by-page extracted text previews and OCR warnings. |
| `DELETE` | `/documents/{document_id}` | Delete a document record and stored file. |

## 5. Benchmark Runs & Live Stream

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/benchmarks` | List benchmark runs ordered by creation time. |
| `POST` | `/benchmarks` | Create and launch a sequential or concurrent benchmark run. |
| `GET` | `/benchmarks/{run_id}` | Fetch run progress, executions, automated grades, and failures. |
| `POST` | `/benchmarks/{run_id}/stop` | Cooperatively cancel an active benchmark run. |
| `GET` | `/benchmarks/{run_id}/stream` | Server-Sent Events (`text/event-stream`) live feed of trajectory & grading events. |

## 6. Trajectories

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/trajectories` | List task executions (filterable by `run_id`, `model_id`, `task_id`). |
| `GET` | `/trajectories/{execution_id}` | Retrieve ordered execution events, tool calls, and evaluation details. |

## 7. Analytics & Failure Analysis

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/analytics/overview` | Dashboard KPIs, best-performing model from actual data, and recent runs. |
| `GET` | `/analytics/comparison` | Model comparison metrics and task-wise heatmap (filterable by `model_id`, `task_id`, `run_id`, `date_from`, `date_to`). |
| `GET` | `/analytics/failures` | 7-category failure distribution, percentages, representative examples, and engineering recommendations. |

## 8. Reports & Exports

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/reports` | List generated export artifacts. |
| `POST` | `/reports/runs/{run_id}/generate?report_format=pdf\|csv\|json` | Generate a CSV, JSON, or PDF benchmark report. |
| `GET` | `/reports/{report_id}/download` | Download the generated report file. |
