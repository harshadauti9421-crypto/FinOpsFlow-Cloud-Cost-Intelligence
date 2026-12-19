"""FastAPI REST endpoints for FinOpsFlow Cloud Cost Intelligence & Unit Economics."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile

from backend.schemas.models import (
    DatasetMetadataItem,
    HealthResponse,
    NormalizeRequest,
    NormalizeResponse,
    UploadBillingResponse,
    WhatIfRequest,
    WhatIfResponse,
)
from backend.services.finops_service import (
    build_analytical_report_payload,
    export_analytical_report,
    export_upload_validation_report,
    get_anomalies_payload,
    get_cloud_spend_payload,
    get_data_quality_payload,
    get_focus_standardization_payload,
    get_forecast_payload,
    get_health_status,
    get_overview_payload,
    get_recommendations_payload,
    get_simulator_options,
    get_unit_economics_payload,
    handle_billing_upload,
    list_available_datasets,
    process_normalization_request,
    run_what_if_simulation,
)


router = APIRouter(prefix="/api", tags=["FinOpsFlow"])


@router.get("/health", response_model=HealthResponse, tags=["System"])
def api_health() -> Dict[str, Any]:
    """Check API and DuckDB analytical engine readiness."""
    return get_health_status()


@router.get("/datasets", response_model=List[DatasetMetadataItem], tags=["Data & Provenance"])
def api_datasets() -> List[Dict[str, Any]]:
    """List approved secondary datasets with provenance, license, and date coverage."""
    try:
        return list_available_datasets()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Analytical database not initialized.") from exc


@router.post("/upload/billing", response_model=UploadBillingResponse, tags=["Ingestion & FOCUS"])
async def api_upload_billing(file: UploadFile = File(...)) -> Dict[str, Any]:
    """Safely upload, validate, and profile a .csv or .csv.gz billing file (max 50 MB)."""
    try:
        content = await file.read()
        return handle_billing_upload(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/upload/{upload_id}/report", tags=["Ingestion & FOCUS"])
def api_download_upload_report(
    upload_id: str,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> Response:
    """Download validation and data quality report for a staged upload."""
    try:
        content, media_type, fname = export_upload_validation_report(upload_id, fmt=format)
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/process/normalize", response_model=NormalizeResponse, tags=["Ingestion & FOCUS"])
def api_process_normalize(payload: NormalizeRequest) -> Dict[str, Any]:
    """Normalize a staged upload or inspect normalization status for an approved dataset."""
    try:
        return process_normalization_request(
            upload_id=payload.upload_id, dataset=payload.dataset
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/analytics/overview", tags=["Analytics"])
def api_analytics_overview(
    dataset: str = Query(default="focus_sample_100k"),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    provider: Optional[str] = Query(default=None),
    service_category: Optional[str] = Query(default=None),
    environment: Optional[str] = Query(default=None),
    business_unit: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """Filtered executive overview KPIs, top services/resources, daily spend trend, and filters."""
    try:
        return get_overview_payload(
            dataset=dataset,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/analytics/cloud-spend", tags=["Analytics"])
def api_analytics_cloud_spend(
    dataset: str = Query(default="focus_sample_100k"),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    provider: Optional[str] = Query(default=None),
    environment: Optional[str] = Query(default=None),
    business_unit: Optional[str] = Query(default=None),
    service_category: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=200),
) -> Dict[str, Any]:
    """Filtered multi-dimensional spend breakdown across providers, services, resources, and tags."""
    try:
        return get_cloud_spend_payload(
            dataset=dataset,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            environment=environment,
            business_unit=business_unit,
            service_category=service_category,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/analytics/unit-economics", tags=["Unit Economics"])
def api_unit_economics(dataset: str = Query(default="focus_sample_100k")) -> Dict[str, Any]:
    """Transparent unit economics metrics, formulas, breakdowns, and unavailable telemetry flags."""
    try:
        return get_unit_economics_payload(dataset=dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/anomalies", tags=["Machine Learning"])
def api_anomalies(dataset: str = Query(default="focus_sample_100k")) -> Dict[str, Any]:
    """Isolation Forest + statistical baseline anomaly detection results."""
    try:
        return get_anomalies_payload(dataset=dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/forecast", tags=["Machine Learning"])
def api_forecast(dataset: str = Query(default="focus_sample_100k")) -> Dict[str, Any]:
    """Chronological Linear Regression vs Historical Average evaluation and 7-day projection."""
    try:
        return get_forecast_payload(dataset=dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/recommendations", tags=["FinOps Recommendations"])
def api_recommendations(dataset: str = Query(default="focus_sample_100k")) -> Dict[str, Any]:
    """Evidence-based FinOps optimization recommendations."""
    try:
        return get_recommendations_payload(dataset=dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/simulator/options", tags=["What-If Simulator"])
def api_simulator_options(dataset: str = Query(default="focus_sample_100k")) -> Dict[str, Any]:
    """List top services and resources available for hypothetical reduction simulation."""
    try:
        return get_simulator_options(dataset=dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/simulator/what-if", response_model=WhatIfResponse, tags=["What-If Simulator"])
def api_simulator_what_if(payload: WhatIfRequest) -> Dict[str, Any]:
    """Calculate a read-only hypothetical percentage cost reduction scenario."""
    try:
        return run_what_if_simulation(
            dataset=payload.dataset,
            target_type=payload.target_type,
            target_name=payload.target_name,
            reduction_pct=payload.reduction_pct,
            cost_basis=payload.cost_basis,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/reports/preview", tags=["Reports & Insights"])
def api_reports_preview(dataset: str = Query(default="focus_sample_100k")) -> Dict[str, Any]:
    """Preview structured analytical report derived from live DuckDB and ML data."""
    try:
        return build_analytical_report_payload(dataset=dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/reports/export", tags=["Reports & Insights"])
def api_reports_export(
    dataset: str = Query(default="focus_sample_100k"),
    format: str = Query(default="json", pattern="^(json|markdown|csv)$"),
) -> Response:
    """Download an analytical report in JSON, Markdown, or CSV format."""
    try:
        content, media_type, fname = export_analytical_report(dataset=dataset, fmt=format)
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/data-quality", tags=["Data & Provenance"])
def api_data_quality() -> Dict[str, Any]:
    """Data quality reports, Dataset-to-Feature Compatibility Matrix, and SQL benchmarks."""
    try:
        return get_data_quality_payload()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Data quality report not generated yet.") from exc


@router.get("/focus/standardization", tags=["Ingestion & FOCUS"])
def api_focus_standardization(dataset: str = Query(default="focus_sample_100k")) -> Dict[str, Any]:
    """FOCUS 1.0 schema validation, mapping rules, and invalid-record summary."""
    try:
        return get_focus_standardization_payload(dataset=dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="FOCUS standardization report not found.") from exc
