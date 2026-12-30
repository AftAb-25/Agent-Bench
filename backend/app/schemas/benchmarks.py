"""Schemas for Benchmark Runs, Executions, Trajectories, Analytics, and Reports."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class BenchmarkRunCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    execution_mode: Literal["sequential", "concurrent"] = "concurrent"
    model_ids: List[str] = Field(..., min_length=1)
    task_ids: List[str] = Field(..., min_length=1)
    document_ids: List[str] = Field(default_factory=list)
    max_tool_calls: int = Field(default=12, ge=1, le=50)
    execution_timeout_seconds: int = Field(default=180, ge=15, le=900)
    max_retries: int = Field(default=2, ge=0, le=5)


class EvaluationResultRead(BaseModel):
    id: str
    execution_id: str
    overall_score: float
    accuracy_score: float
    calculation_score: float
    tool_use_score: float
    citation_score: float
    completeness_score: float
    format_compliance_score: float
    reliability_score: float
    efficiency_score: float
    grading_weights: Dict[str, float]
    detailed_breakdown: Dict[str, Any]
    passed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class FailureRecordRead(BaseModel):
    id: str
    execution_id: str
    run_id: str
    task_id: str
    model_id: str
    category: str
    severity: str
    description: str
    evidence: Dict[str, Any]
    suggested_fix: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ToolCallRead(BaseModel):
    id: str
    execution_id: str
    tool_name: str
    call_identifier: str
    arguments: Dict[str, Any]
    result_payload: Dict[str, Any]
    status: str
    error_message: Optional[str] = None
    duration_ms: int
    step_number: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ExecutionEventRead(BaseModel):
    id: str
    execution_id: str
    task_id: str
    model_id: str
    sequence_number: int
    event_type: str
    status: str
    summary: str
    input_metadata: Dict[str, Any]
    output_metadata: Dict[str, Any]
    error_details: Optional[str] = None
    duration_ms: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TaskExecutionRead(BaseModel):
    id: str
    run_id: str
    task_id: str
    task_name: Optional[str] = None
    model_id: str
    model_name: Optional[str] = None
    provider: Optional[str] = None
    status: str
    step_count: int
    tool_call_count: int
    retry_count: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    duration_seconds: float
    final_output_text: Optional[str] = None
    final_output_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    evaluation: Optional[EvaluationResultRead] = None
    failures: List[FailureRecordRead] = Field(default_factory=list)


class BenchmarkRunRead(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    status: str
    execution_mode: str
    selected_model_ids: List[str]
    selected_task_ids: List[str]
    document_ids: List[str]
    run_config: Dict[str, Any]
    total_executions: int
    completed_executions: int
    failed_executions: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class BenchmarkRunDetail(BenchmarkRunRead):
    executions: List[TaskExecutionRead] = Field(default_factory=list)


class TrajectoryRead(BaseModel):
    execution: TaskExecutionRead
    events: List[ExecutionEventRead]
    tool_calls: List[ToolCallRead]


class BenchmarkReportRead(BaseModel):
    id: str
    run_id: str
    report_format: str
    filename: str
    file_size_bytes: int
    summary_metrics: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
