"""CLI runner for Phase 2: ingest all approved secondary datasets, validate,
and write empirical data-quality reports to data/reports/.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from data_engineering.cleaning.cleaner import clean_billing_dataframe
from data_engineering.ingestion.base_ingestor import (
    check_duplicate_ingestion,
    record_ingestion_event,
)
from data_engineering.ingestion.dataset_registry import (
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    REPORTS_DIR,
    list_dataset_specs,
)
from data_engineering.ingestion.ingest_datasets import ingest_dataset_by_key
from data_engineering.validation.file_validator import validate_ingested_dataset
from data_engineering.validation.quality_profiler import (
    build_compatibility_matrix,
    profile_dataset,
    render_markdown_summary,
)


def run_phase2_pipeline(
    raw_dir: Path = RAW_DATA_DIR,
    reports_dir: Path = REPORTS_DIR,
    processed_dir: Path = PROCESSED_DATA_DIR,
) -> Dict[str, Any]:
    """Execute Phase 2 ingestion, cleaning, provider separation, and quality validation."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)
    aws_dir = processed_dir / "aws"
    azure_dir = processed_dir / "azure"
    aws_dir.mkdir(parents=True, exist_ok=True)
    azure_dir.mkdir(parents=True, exist_ok=True)

    profiles: Dict[str, Dict[str, Any]] = {}
    cleaning_summaries: Dict[str, Dict[str, Any]] = {}
    provider_filter_audit: Dict[str, Any] = {}

    for spec in list_dataset_specs():
        ingestion = ingest_dataset_by_key(spec.key, raw_dir=raw_dir)
        if not check_duplicate_ingestion(ingestion.loaded.sha256, spec.key):
            record_ingestion_event(ingestion.loaded, spec.key)

        validation = validate_ingested_dataset(ingestion)
        profile = profile_dataset(ingestion, validation)
        profiles[spec.key] = profile

        per_dataset_path = reports_dir / f"quality_{spec.key}.json"
        per_dataset_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")

        # Clean primary billing datasets and separate AWS & Azure Parquet outputs
        if spec.key == "focus_sample_100k":
            cleaned_df, _, clean_rep = clean_billing_dataframe(
                ingestion.df,
                dataset_key="focus_sample_100k",
                processed_dir=processed_dir,
                reports_dir=reports_dir,
            )
            cleaning_summaries["focus_sample_100k"] = clean_rep.to_dict()

            provider_counts = {
                str(k): int(v)
                for k, v in cleaned_df["ProviderName"].fillna("MISSING").value_counts().items()
            }
            aws_df = cleaned_df[cleaned_df["ProviderName"] == "AWS"].copy()
            azure_df = cleaned_df[cleaned_df["ProviderName"] == "Microsoft"].copy()
            excluded_df = cleaned_df[~cleaned_df["ProviderName"].isin(["AWS", "Microsoft"])].copy()

            aws_pq = aws_dir / "aws_focus_cleaned.parquet"
            azure_pq = azure_dir / "azure_focus_cleaned.parquet"
            aws_df.to_parquet(aws_pq, engine="pyarrow", compression="snappy", index=False)
            azure_df.to_parquet(azure_pq, engine="pyarrow", compression="snappy", index=False)

            provider_filter_audit = {
                "source_dataset": "focus_sample_100k",
                "source_file": ingestion.loaded.file_path.name,
                "total_rows_before_filter": int(len(cleaned_df)),
                "provider_counts_before_filter": provider_counts,
                "mvp_included_providers": ["AWS", "Microsoft"],
                "aws_rows": int(len(aws_df)),
                "azure_rows": int(len(azure_df)),
                "mvp_filtered_rows_total": int(len(aws_df) + len(azure_df)),
                "excluded_providers": {
                    str(k): int(v)
                    for k, v in excluded_df["ProviderName"].fillna("MISSING").value_counts().items()
                },
                "excluded_rows_total": int(len(excluded_df)),
                "aws_parquet_path": str(aws_pq.name),
                "azure_parquet_path": str(azure_pq.name),
                "note": (
                    "MVP focuses on AWS and Microsoft Azure. Oracle (683 rows) and Google Cloud "
                    "(2 rows) are preserved in raw/full audit scope and excluded from the AWS+Azure MVP subset."
                ),
            }
            (reports_dir / "provider_filter_audit.json").write_text(
                json.dumps(provider_filter_audit, indent=2), encoding="utf-8"
            )
        elif spec.key in {"azure_ea_actual", "azure_ea_amortized"}:
            _, _, clean_rep = clean_billing_dataframe(
                ingestion.df,
                dataset_key=spec.key,
                processed_dir=azure_dir,
                reports_dir=reports_dir,
            )
            cleaning_summaries[spec.key] = clean_rep.to_dict()

    matrix = build_compatibility_matrix(
        profiles["focus_sample_100k"], profiles["azure_ea_actual"]
    )
    matrix_path = reports_dir / "compatibility_matrix.json"
    matrix_path.write_text(json.dumps(matrix, indent=2), encoding="utf-8")

    summary_md = render_markdown_summary(profiles, matrix)
    summary_md_path = reports_dir / "DATA_QUALITY_SUMMARY.md"
    summary_md_path.write_text(summary_md, encoding="utf-8")

    bundle_path = reports_dir / "phase2_quality_bundle.json"
    bundle = {
        "datasets": profiles,
        "compatibility_matrix": matrix,
        "cleaning_summaries": cleaning_summaries,
        "provider_filter_audit": provider_filter_audit,
    }
    bundle_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")

    return bundle


if __name__ == "__main__":
    result = run_phase2_pipeline()
    print("Phase 2 Ingestion & Quality Validation Complete.")
    for key, prof in result["datasets"].items():
        shape = prof["shape"]
        integ = prof["integrity"]
        perf = prof["performance"]
        print(
            f"  - {key}: rows={shape['row_count']:,}, cols={shape['column_count']}, "
            f"valid={integ['validation_passed']}, full_dups={integ['full_row_duplicates']}, "
            f"time={perf['ingestion_seconds']}s, mem={perf['dataframe_memory_mb']}MB"
        )
