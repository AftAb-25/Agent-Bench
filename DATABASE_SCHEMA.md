# AgentBench — Database Schema

AgentBench uses a normalized **PostgreSQL** schema managed via **SQLAlchemy 2.0 (async)** and **Alembic** migrations.

## Entity-Relationship Diagram

```mermaid
erDiagram
    models ||--o{ task_executions : "evaluated in"
    models ||--o{ execution_events : "emits"
    benchmark_tasks ||--o{ task_executions : "defines"
    benchmark_runs ||--o{ task_executions : "contains"
    benchmark_runs ||--o{ benchmark_reports : "exports"
    task_executions ||--o{ execution_events : "logs"
    task_executions ||--o{ tool_calls : "invokes"
    task_executions ||--o| evaluation_results : "graded by"
    task_executions ||--o{ failure_records : "categorizes"
    uploaded_documents ||--o{ document_extractions : "extracted into"

    models {
        uuid id PK
        string name
        string provider
        string model_identifier
        text encrypted_api_key
        string env_var_name
        boolean is_enabled
        boolean is_configured
        string connection_status
        float input_cost_per_1k
        float output_cost_per_1k
        json config
        timestamp created_at
        timestamp updated_at
    }

    benchmark_tasks {
        uuid id PK
        string slug UK
        string name
        string category
        text description
        text prompt_template
        json required_tools
        json expected_schema
        json ground_truth
        json grading_weights
        float numeric_tolerance
        boolean is_predefined
        timestamp created_at
        timestamp updated_at
    }

    uploaded_documents {
        uuid id PK
        string filename
        string original_filename
        string content_type
        integer file_size_bytes
        string sha256_hash
        string storage_path
        integer page_count
        string extraction_status
        boolean is_scanned
        text ocr_warning
        json metadata_json
        timestamp created_at
    }

    document_extractions {
        uuid id PK
        uuid document_id FK
        integer page_number
        text raw_text
        integer char_count
        boolean has_ocr_warning
        json extracted_tables
        timestamp created_at
    }

    benchmark_runs {
        uuid id PK
        string name
        text description
        string status
        string execution_mode
        json selected_model_ids
        json selected_task_ids
        json document_ids
        json run_config
        integer total_executions
        integer completed_executions
        integer failed_executions
        timestamp started_at
        timestamp completed_at
        timestamp created_at
    }

    task_executions {
        uuid id PK
        uuid run_id FK
        uuid task_id FK
        uuid model_id FK
        string status
        integer step_count
        integer tool_call_count
        integer retry_count
        integer prompt_tokens
        integer completion_tokens
        integer total_tokens
        float estimated_cost_usd
        float duration_seconds
        text final_output_text
        json final_output_json
        text error_message
        timestamp started_at
        timestamp completed_at
        timestamp created_at
    }

    execution_events {
        uuid id PK
        uuid execution_id FK
        uuid task_id FK
        uuid model_id FK
        integer sequence_number
        string event_type
        string status
        text summary
        json input_metadata
        json output_metadata
        text error_details
        integer duration_ms
        timestamp created_at
    }

    tool_calls {
        uuid id PK
        uuid execution_id FK
        string tool_name
        string call_identifier
        json arguments
        json result_payload
        string status
        text error_message
        integer duration_ms
        integer step_number
        timestamp created_at
    }

    evaluation_results {
        uuid id PK
        uuid execution_id FK
        float overall_score
        float accuracy_score
        float calculation_score
        float tool_use_score
        float citation_score
        float completeness_score
        float format_compliance_score
        float reliability_score
        float efficiency_score
        json grading_weights
        json detailed_breakdown
        boolean passed
        timestamp created_at
    }

    failure_records {
        uuid id PK
        uuid execution_id FK
        uuid run_id FK
        uuid task_id FK
        uuid model_id FK
        string category
        string severity
        text description
        json evidence
        text suggested_fix
        timestamp created_at
    }

    benchmark_reports {
        uuid id PK
        uuid run_id FK
        string report_format
        string filename
        string storage_path
        integer file_size_bytes
        json summary_metrics
        timestamp created_at
    }
```

## Table Reference & Constraints

1. **`models`** — Stores configured LLM models (`openai`, `anthropic`, `google`). Unique constraint on `(provider, model_identifier)`. Indexed on `provider` and `is_enabled`.
2. **`benchmark_tasks`** — Predefined and custom benchmark task specifications including ground-truth values, required tools, expected output schema, and configurable grading weights. Unique `slug`.
3. **`uploaded_documents`** — Metadata for uploaded financial PDFs, SHA-256 deduplication hash, page count, and scanned/OCR status. Indexed on `sha256_hash` and `created_at`.
4. **`document_extractions`** — Page-by-page extracted text linked to `uploaded_documents` (`ON DELETE CASCADE`). Unique constraint on `(document_id, page_number)`.
5. **`benchmark_runs`** — Top-level benchmark run records tracking execution mode (`sequential` or `concurrent`), progress counts, and run status (`pending`, `running`, `completed`, `failed`, `cancelled`).
6. **`task_executions`** — Individual `(run_id, task_id, model_id)` execution records with token counts, estimated USD cost, latency, retry count, and final structured/text outputs.
7. **`execution_events`** — Immutable ordered trajectory log per execution (`sequence_number`, `event_type`, `status`, metadata, error details). Composite index on `(execution_id, sequence_number)`.
8. **`tool_calls`** — Structured record of every tool invocation, arguments, output payload, status, and duration in milliseconds. Indexed on `execution_id` and `tool_name`.
9. **`evaluation_results`** — One-to-one automated grading breakdown for each `task_execution` across all 8 evaluation dimensions plus weighted score (0–100).
10. **`failure_records`** — Categorized failure diagnostics across the 7 failure modes (`unit_scale_mismatch`, `calculation_error`, `citation_drift`, `tool_selection_failure`, `tool_execution_failure`, `missing_information`, `output_formatting_failure`). Indexed on `category`, `model_id`, and `run_id`.
11. **`benchmark_reports`** — Generated export artifacts (`csv`, `json`, `pdf`) linked to `benchmark_runs`.
