"""Pydantic request and response models for FinOpsFlow REST endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    service: str
    focus_version: str
    duckdb_ready: bool
    available_datasets: List[str]


class DatasetMetadataItem(BaseModel):
    dataset_key: str
    display_name: str
    dataset_scope: str
    publisher: str
    source_url: str
    license: str
    classification: str
    date_range: str
    row_count: int


class UploadBillingResponse(BaseModel):
    upload_id: str
    original_filename: str
    detected_format: str
    processing_status: str
    file_size_bytes: int
    row_count: int
    column_count: int
    columns: List[str]
    dtypes: Dict[str, str] = Field(default_factory=dict)
    missing_values: Dict[str, int] = Field(default_factory=dict)
    missing_percentages: Dict[str, float] = Field(default_factory=dict)
    full_row_duplicates: int = 0
    primary_key_duplicates: Optional[int] = None
    date_coverage: Dict[str, Any] = Field(default_factory=dict)
    focus_compatibility: Dict[str, Any] = Field(default_factory=dict)
    is_valid: bool
    validation_issues: List[Dict[str, Any]] = Field(default_factory=list)


class NormalizeRequest(BaseModel):
    upload_id: Optional[str] = None
    dataset: Optional[str] = "focus_sample_100k"


class NormalizeResponse(BaseModel):
    status: str
    target_scope: str
    focus_version: str
    row_count: int
    column_count: int
    is_structurally_valid: bool
    flagged_invalid_rows: int
    cost_reconciliation: Dict[str, Any]
    artifact_name: str


class WhatIfRequest(BaseModel):
    dataset: str = "focus_sample_100k"
    target_type: Literal["service", "resource"]
    target_name: str = Field(min_length=1, max_length=512)
    reduction_pct: float = Field(ge=0.0, le=100.0)
    cost_basis: Literal["billed_cost", "effective_cost"] = "billed_cost"


class WhatIfResponse(BaseModel):
    dataset_scope: str
    target_type: str
    target_name: str
    cost_basis: str
    reduction_pct: float
    original_expenditure: float
    hypothetical_reduced_expenditure: float
    estimated_difference: float
    target_percentage_change: float
    original_total_scope_expenditure: float
    hypothetical_total_scope_expenditure: float
    total_scope_percentage_change: float
    is_hypothetical: bool
    disclaimer: str
