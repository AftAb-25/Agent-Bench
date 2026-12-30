"""Normalized SQLAlchemy 2.0 ORM models for all 11 AgentBench tables."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UpdatedTimestampMixin, UUIDStr, new_uuid


class ModelConfig(UpdatedTimestampMixin, Base):
    __tablename__ = "models"
    __table_args__ = (
        UniqueConstraint("provider", "model_identifier", name="uq_provider_model_id"),
        Index("ix_models_provider", "provider"),
        Index("ix_models_enabled", "is_enabled"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # openai | anthropic | google
    model_identifier: Mapped[str] = mapped_column(String(120), nullable=False)
    encrypted_api_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    env_var_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    connection_status: Mapped[str] = mapped_column(
        String(40), default="unconfigured", nullable=False
    )  # unconfigured | configured | verified | error
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_cost_per_1k: Mapped[float] = mapped_column(Float, default=0.0025, nullable=False)
    output_cost_per_1k: Mapped[float] = mapped_column(Float, default=0.01, nullable=False)
    config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    executions: Mapped[List["TaskExecution"]] = relationship(back_populates="model")


class BenchmarkTask(UpdatedTimestampMixin, Base):
    __tablename__ = "benchmark_tasks"
    __table_args__ = (
        Index("ix_benchmark_tasks_category", "category"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_template: Mapped[str] = mapped_column(Text, nullable=False)
    required_tools: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    expected_schema: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ground_truth: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    grading_weights: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)
    numeric_tolerance: Mapped[float] = mapped_column(Float, default=0.02, nullable=False)
    is_predefined: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    executions: Mapped[List["TaskExecution"]] = relationship(back_populates="task")


class UploadedDocument(TimestampMixin, Base):
    __tablename__ = "uploaded_documents"
    __table_args__ = (
        Index("ix_uploaded_documents_sha256", "sha256_hash"),
        Index("ix_uploaded_documents_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), default="application/pdf", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    is_scanned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ocr_warning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    extractions: Mapped[List["DocumentExtraction"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class DocumentExtraction(TimestampMixin, Base):
    __tablename__ = "document_extractions"
    __table_args__ = (
        UniqueConstraint("document_id", "page_number", name="uq_doc_page_number"),
        Index("ix_document_extractions_doc_id", "document_id"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    document_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("uploaded_documents.id", ondelete="CASCADE"), nullable=False
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    has_ocr_warning: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extracted_tables: Mapped[List[Any]] = mapped_column(JSON, default=list, nullable=False)

    document: Mapped["UploadedDocument"] = relationship(back_populates="extractions")


class BenchmarkRun(TimestampMixin, Base):
    __tablename__ = "benchmark_runs"
    __table_args__ = (
        Index("ix_benchmark_runs_status", "status"),
        Index("ix_benchmark_runs_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False
    )  # pending | running | completed | failed | cancelled
    execution_mode: Mapped[str] = mapped_column(
        String(20), default="concurrent", nullable=False
    )  # sequential | concurrent
    selected_model_ids: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    selected_task_ids: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    document_ids: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    run_config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    total_executions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_executions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_executions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    executions: Mapped[List["TaskExecution"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    reports: Mapped[List["BenchmarkReport"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class TaskExecution(TimestampMixin, Base):
    __tablename__ = "task_executions"
    __table_args__ = (
        Index("ix_task_executions_run_id", "run_id"),
        Index("ix_task_executions_model_id", "model_id"),
        Index("ix_task_executions_task_id", "task_id"),
        Index("ix_task_executions_status", "status"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("benchmark_runs.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("benchmark_tasks.id", ondelete="CASCADE"), nullable=False
    )
    model_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("models.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False
    )  # pending | running | completed | failed | cancelled | timeout
    step_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tool_call_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    final_output_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    final_output_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    run: Mapped["BenchmarkRun"] = relationship(back_populates="executions")
    task: Mapped["BenchmarkTask"] = relationship(back_populates="executions")
    model: Mapped["ModelConfig"] = relationship(back_populates="executions")
    events: Mapped[List["ExecutionEvent"]] = relationship(
        back_populates="execution", cascade="all, delete-orphan", order_by="ExecutionEvent.sequence_number"
    )
    tool_calls: Mapped[List["ToolCallRecord"]] = relationship(
        back_populates="execution", cascade="all, delete-orphan"
    )
    evaluation: Mapped[Optional["EvaluationResult"]] = relationship(
        back_populates="execution", uselist=False, cascade="all, delete-orphan"
    )
    failures: Mapped[List["FailureRecord"]] = relationship(
        back_populates="execution", cascade="all, delete-orphan"
    )


class ExecutionEvent(TimestampMixin, Base):
    __tablename__ = "execution_events"
    __table_args__ = (
        Index("ix_execution_events_exec_seq", "execution_id", "sequence_number"),
        Index("ix_execution_events_event_type", "event_type"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    execution_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("task_executions.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("benchmark_tasks.id", ondelete="CASCADE"), nullable=False
    )
    model_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("models.id", ondelete="CASCADE"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ok", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    input_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    execution: Mapped["TaskExecution"] = relationship(back_populates="events")


class ToolCallRecord(TimestampMixin, Base):
    __tablename__ = "tool_calls"
    __table_args__ = (
        Index("ix_tool_calls_execution_id", "execution_id"),
        Index("ix_tool_calls_tool_name", "tool_name"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    execution_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("task_executions.id", ondelete="CASCADE"), nullable=False
    )
    tool_name: Mapped[str] = mapped_column(String(80), nullable=False)
    call_identifier: Mapped[str] = mapped_column(String(120), nullable=False)
    arguments: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    result_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="success", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    step_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    execution: Mapped["TaskExecution"] = relationship(back_populates="tool_calls")


class EvaluationResult(TimestampMixin, Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (
        UniqueConstraint("execution_id", name="uq_eval_execution_id"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    execution_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("task_executions.id", ondelete="CASCADE"), nullable=False
    )
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    accuracy_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    calculation_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tool_use_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    citation_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    completeness_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    format_compliance_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    efficiency_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    grading_weights: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)
    detailed_breakdown: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    execution: Mapped["TaskExecution"] = relationship(back_populates="evaluation")


class FailureRecord(TimestampMixin, Base):
    __tablename__ = "failure_records"
    __table_args__ = (
        Index("ix_failure_records_category", "category"),
        Index("ix_failure_records_run_id", "run_id"),
        Index("ix_failure_records_model_id", "model_id"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    execution_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("task_executions.id", ondelete="CASCADE"), nullable=False
    )
    run_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("benchmark_runs.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("benchmark_tasks.id", ondelete="CASCADE"), nullable=False
    )
    model_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("models.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    suggested_fix: Mapped[str] = mapped_column(Text, default="", nullable=False)

    execution: Mapped["TaskExecution"] = relationship(back_populates="failures")


class BenchmarkReport(TimestampMixin, Base):
    __tablename__ = "benchmark_reports"
    __table_args__ = (
        Index("ix_benchmark_reports_run_id", "run_id"),
    )

    id: Mapped[str] = mapped_column(UUIDStr, primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(
        UUIDStr, ForeignKey("benchmark_runs.id", ondelete="CASCADE"), nullable=False
    )
    report_format: Mapped[str] = mapped_column(String(20), nullable=False)  # csv | json | pdf
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    run: Mapped["BenchmarkRun"] = relationship(back_populates="reports")
