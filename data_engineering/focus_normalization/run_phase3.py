"""CLI runner for Phase 3: normalize datasets to FOCUS 1.0 Parquet and emit reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from data_engineering.focus_normalization.mapping_config import AWS_CUR_TO_FOCUS_SPEC
from data_engineering.focus_normalization.normalizer import (
    normalize_aws_cur_to_focus,
    normalize_azure_ea_to_focus,
    normalize_focus_sample,
)
from data_engineering.ingestion.dataset_registry import (
    NORMALIZED_DATA_DIR,
    RAW_DATA_DIR,
    REPORTS_DIR,
)


def run_phase3_pipeline(
    raw_dir: Path = RAW_DATA_DIR,
    normalized_dir: Path = NORMALIZED_DATA_DIR,
    reports_dir: Path = REPORTS_DIR,
) -> Dict[str, Any]:
    """Execute Phase 3 FOCUS 1.0 normalization for primary scopes + demo AWS CUR fixture audit."""
    focus_out = normalize_focus_sample(
        raw_dir=raw_dir, normalized_dir=normalized_dir, reports_dir=reports_dir
    )
    azure_out = normalize_azure_ea_to_focus(
        raw_dir=raw_dir,
        normalized_dir=normalized_dir,
        reports_dir=reports_dir,
        reconcile_with_official_focus=True,
    )

    aws_demo_summary: Dict[str, Any] = {"status": "not_present"}
    aws_fixture_path = raw_dir / "aws" / "demo_aws_cur_fixture.csv"
    if aws_fixture_path.exists():
        cur_df = pd.read_csv(aws_fixture_path)
        aws_demo_out = normalize_aws_cur_to_focus(
            cur_df,
            dataset_key="demo_aws_cur_fixture",
            normalized_dir=normalized_dir,
            reports_dir=reports_dir,
        )
        aws_demo_summary = {
            "status": "demonstration_normalized",
            "is_demonstration_fixture": True,
            "disclosure": (
                "Small clearly labelled demonstration fixture illustrating raw AWS CUR -> FOCUS 1.0 "
                "normalization; excluded from primary analytics totals."
            ),
            "parquet_path": str(aws_demo_out.parquet_path.name),
            "row_count": aws_demo_out.row_count,
            "column_count": aws_demo_out.column_count,
            "is_structurally_valid": aws_demo_out.validation_report.is_structurally_valid,
            "flagged_invalid_rows": aws_demo_out.validation_report.flagged_invalid_row_count,
            "unsupported_source_columns": aws_demo_out.mapping_report.get("unsupported_source_columns", []),
            "unmapped_optional_focus_columns_count": len(
                aws_demo_out.mapping_report.get("unmapped_optional_focus_columns", [])
            ),
            "cost_reconciliation": aws_demo_out.mapping_report["cost_reconciliation"],
        }

    normalization_audit = {
        "focus_version": "1.0",
        "primary_dataset_validation": {
            "dataset_key": "focus_sample_100k",
            "note": "Already FOCUS 1.0 formatted upstream; validated for schema and domain conformance.",
            "row_count": focus_out.row_count,
            "is_structurally_valid": focus_out.validation_report.is_structurally_valid,
            "flagged_invalid_rows": focus_out.validation_report.flagged_invalid_row_count,
            "cost_reconciliation": focus_out.mapping_report["cost_reconciliation"],
        },
        "raw_format_normalization_demonstrations": {
            "azure_ea_demo": {
                "source_type": "Official Microsoft EA Demo Exports (Actual + Amortized + Reference CSVs)",
                "row_count": azure_out.row_count,
                "is_structurally_valid": azure_out.validation_report.is_structurally_valid,
                "cost_reconciliation": azure_out.mapping_report["cost_reconciliation"],
            },
            "aws_cur_demo_fixture": aws_demo_summary,
        },
    }
    (reports_dir / "normalization_audit.json").write_text(
        json.dumps(normalization_audit, indent=2), encoding="utf-8"
    )

    summary = {
        "focus_version": "1.0",
        "aws_cur_reference_mapping": AWS_CUR_TO_FOCUS_SPEC,
        "datasets": {
            "focus_sample_100k": {
                "parquet_path": str(focus_out.parquet_path),
                "parquet_size_bytes": focus_out.parquet_size_bytes,
                "row_count": focus_out.row_count,
                "column_count": focus_out.column_count,
                "normalization_seconds": focus_out.normalization_seconds,
                "is_structurally_valid": focus_out.validation_report.is_structurally_valid,
                "flagged_invalid_rows": focus_out.validation_report.flagged_invalid_row_count,
                "cost_reconciliation": focus_out.mapping_report["cost_reconciliation"],
            },
            "azure_ea_demo": {
                "parquet_path": str(azure_out.parquet_path),
                "parquet_size_bytes": azure_out.parquet_size_bytes,
                "row_count": azure_out.row_count,
                "column_count": azure_out.column_count,
                "normalization_seconds": azure_out.normalization_seconds,
                "is_structurally_valid": azure_out.validation_report.is_structurally_valid,
                "flagged_invalid_rows": azure_out.validation_report.flagged_invalid_row_count,
                "cost_reconciliation": azure_out.mapping_report["cost_reconciliation"],
            },
        },
        "aws_cur_demo_fixture": aws_demo_summary,
    }
    (reports_dir / "phase3_normalization_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    res = run_phase3_pipeline()
    print("Phase 3 FOCUS 1.0 Normalization Complete:")
    for key, info in res["datasets"].items():
        print(
            f"  - {key}: rows={info['row_count']:,}, cols={info['column_count']}, "
            f"parquet={info['parquet_size_bytes']:,} bytes, "
            f"valid={info['is_structurally_valid']}, flagged_rows={info['flagged_invalid_rows']:,}, "
            f"time={info['normalization_seconds']}s"
        )
        print(f"    reconciliation: {info['cost_reconciliation']}")
