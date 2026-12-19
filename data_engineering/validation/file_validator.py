"""Source-file schema, type, date, and cost validation rules.

Never silently discards validation errors or replaces invalid values with
fabricated numbers. Every issue is recorded with counts and sample context.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Sequence

import pandas as pd

from data_engineering.ingestion.ingest_datasets import IngestionResult


REQUIRED_COLUMNS_BY_KIND: Dict[str, tuple[str, ...]] = {
    "standardized_focus_1_0": (
        "BilledCost",
        "BillingAccountId",
        "BillingCurrency",
        "BillingPeriodEnd",
        "BillingPeriodStart",
        "ChargeCategory",
        "ChargePeriodEnd",
        "ChargePeriodStart",
        "EffectiveCost",
        "ProviderName",
        "ServiceName",
    ),
    "native_azure_ea_actual": (
        "Date",
        "CostInBillingCurrency",
        "BillingCurrencyCode",
        "Quantity",
        "UnitOfMeasure",
        "MeterCategory",
        "ConsumedService",
        "SubscriptionId",
    ),
    "native_azure_ea_amortized": (
        "Date",
        "CostInBillingCurrency",
        "BillingCurrencyCode",
        "Quantity",
        "UnitOfMeasure",
        "MeterCategory",
        "ConsumedService",
        "SubscriptionId",
    ),
    "reference_lookup": (),
}


@dataclass
class ValidationIssue:
    """Single validation finding (error or warning) for a source dataset."""

    severity: str  # "error" | "warning"
    code: str
    column: str | None
    message: str
    affected_rows: int = 0


@dataclass
class ValidationResult:
    """Structured validation outcome for an ingested dataset."""

    dataset_key: str
    is_valid: bool
    row_count: int
    column_count: int
    missing_required_columns: List[str] = field(default_factory=list)
    issues: List[ValidationIssue] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "dataset_key": self.dataset_key,
            "is_valid": self.is_valid,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "missing_required_columns": self.missing_required_columns,
            "issues": [asdict(item) for item in self.issues],
        }


def _check_date_columns(
    df: pd.DataFrame, date_columns: Sequence[str], issues: List[ValidationIssue]
) -> None:
    """Verify date columns can be parsed cleanly without unparseable non-null strings."""
    for col in date_columns:
        if col not in df.columns:
            continue
        non_null = df[col].dropna()
        if non_null.empty:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="ALL_NULL_DATE",
                    column=col,
                    message=f"Date column '{col}' contains only null values.",
                    affected_rows=len(df),
                )
            )
            continue
        parsed = pd.to_datetime(non_null, errors="coerce")
        invalid_count = int(parsed.isna().sum())
        if invalid_count > 0:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="INVALID_DATE_FORMAT",
                    column=col,
                    message=f"Column '{col}' has {invalid_count} unparseable non-null date values.",
                    affected_rows=invalid_count,
                )
            )


def _check_numeric_columns(
    df: pd.DataFrame,
    numeric_columns: Sequence[str],
    issues: List[ValidationIssue],
    allow_negative: bool = True,
) -> None:
    """Verify numeric cost/quantity columns parse cleanly and flag non-numeric entries."""
    for col in numeric_columns:
        if col not in df.columns:
            continue
        non_null = df[col].dropna()
        if non_null.empty:
            continue
        parsed = pd.to_numeric(non_null, errors="coerce")
        invalid_count = int(parsed.isna().sum())
        if invalid_count > 0:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="NON_NUMERIC_VALUE",
                    column=col,
                    message=f"Column '{col}' has {invalid_count} non-numeric values.",
                    affected_rows=invalid_count,
                )
            )
            continue
        neg_count = int((parsed < 0).sum())
        if neg_count > 0:
            severity = "warning" if allow_negative else "error"
            issues.append(
                ValidationIssue(
                    severity=severity,
                    code="NEGATIVE_VALUES_PRESENT",
                    column=col,
                    message=(
                        f"Column '{col}' has {neg_count} negative rows "
                        "(expected only for credits/adjustments/refunds; inspect ChargeCategory)."
                    ),
                    affected_rows=neg_count,
                )
            )


def validate_ingested_dataset(ingestion: IngestionResult) -> ValidationResult:
    """Run structural, date, numeric, and primary-key checks on an ingested dataset."""
    spec = ingestion.spec
    df = ingestion.df
    issues: List[ValidationIssue] = []

    if df.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                code="EMPTY_DATASET",
                column=None,
                message="Dataset contains 0 data rows.",
                affected_rows=0,
            )
        )

    required = list(REQUIRED_COLUMNS_BY_KIND.get(spec.input_kind, ()))
    if spec.primary_key_columns:
        for pk in spec.primary_key_columns:
            if pk not in required:
                required.append(pk)

    missing_required = [col for col in required if col not in df.columns]
    for col in missing_required:
        issues.append(
            ValidationIssue(
                severity="error",
                code="MISSING_REQUIRED_COLUMN",
                column=col,
                message=f"Required column '{col}' is missing from source file.",
                affected_rows=len(df),
            )
        )

    _check_date_columns(df, spec.date_columns, issues)
    _check_numeric_columns(df, spec.cost_columns, issues, allow_negative=True)
    _check_numeric_columns(df, spec.usage_columns, issues, allow_negative=True)

    # Check primary key uniqueness when single-column or composite PK is declared
    pk_cols = [c for c in spec.primary_key_columns if c in df.columns]
    if pk_cols and len(pk_cols) == len(spec.primary_key_columns):
        dup_pk_count = int(df.duplicated(subset=pk_cols, keep=False).sum())
        if dup_pk_count > 0:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="DUPLICATE_PRIMARY_KEY",
                    column=",".join(pk_cols),
                    message=f"Primary key ({', '.join(pk_cols)}) has {dup_pk_count} duplicate rows.",
                    affected_rows=dup_pk_count,
                )
            )

    has_error = any(issue.severity == "error" for issue in issues)
    return ValidationResult(
        dataset_key=spec.key,
        is_valid=not has_error,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        missing_required_columns=missing_required,
        issues=issues,
    )
