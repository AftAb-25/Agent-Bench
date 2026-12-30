"""Schemas for Benchmark Tasks and Uploaded Documents."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=200)
    slug: Optional[str] = Field(default=None, max_length=120)
    category: str = Field(default="custom", max_length=80)
    description: str = Field(..., min_length=5)
    prompt_template: str = Field(..., min_length=10)
    required_tools: List[str] = Field(default_factory=lambda: ["pdf_extractor", "structured_output"])
    expected_schema: Dict[str, Any] = Field(default_factory=dict)
    ground_truth: Dict[str, Any] = Field(default_factory=dict)
    grading_weights: Dict[str, float] = Field(
        default_factory=lambda: {
            "accuracy": 25.0,
            "calculation": 15.0,
            "tool_use": 12.0,
            "citation": 15.0,
            "completeness": 13.0,
            "format_compliance": 8.0,
            "reliability": 7.0,
            "efficiency": 5.0,
        }
    )
    numeric_tolerance: float = Field(default=0.02, ge=0.0, le=1.0)


class TaskUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=200)
    category: Optional[str] = None
    description: Optional[str] = None
    prompt_template: Optional[str] = None
    required_tools: Optional[List[str]] = None
    expected_schema: Optional[Dict[str, Any]] = None
    ground_truth: Optional[Dict[str, Any]] = None
    grading_weights: Optional[Dict[str, float]] = None
    numeric_tolerance: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class TaskRead(BaseModel):
    id: str
    slug: str
    name: str
    category: str
    description: str
    prompt_template: str
    required_tools: List[str]
    expected_schema: Dict[str, Any]
    ground_truth: Dict[str, Any]
    grading_weights: Dict[str, float]
    numeric_tolerance: float
    is_predefined: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentPageRead(BaseModel):
    id: str
    page_number: int
    char_count: int
    has_ocr_warning: bool
    preview: str


class DocumentRead(BaseModel):
    id: str
    filename: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_hash: str
    page_count: int
    extraction_status: str
    is_scanned: bool
    ocr_warning: Optional[str] = None
    metadata_json: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
