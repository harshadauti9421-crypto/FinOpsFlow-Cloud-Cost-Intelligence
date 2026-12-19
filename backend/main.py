"""FastAPI application entrypoint for FinOpsFlow."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import router as finops_router


load_dotenv()

raw_origins = os.getenv(
    "FINOPSFLOW_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)
allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

app = FastAPI(
    title="FinOpsFlow: Cloud Cost Intelligence & Unit Economics API",
    description=(
        "REST API serving real-world secondary cloud billing analytics (DuckDB + dbt), "
        "FOCUS 1.0 standardization reports, transparent unit economics, Isolation Forest "
        "anomaly detection, and Linear Regression cost forecasting."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(finops_router)
