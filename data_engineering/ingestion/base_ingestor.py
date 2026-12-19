"""Base ingestion utilities for safely reading raw CSV, GZIP-CSV, and Parquet files.

All raw files are opened in read-only mode and never modified in place.
Includes SHA-256 duplicate-ingestion prevention ledger under logs/ingestion_ledger.jsonl.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
import pyarrow.parquet as pq


ALLOWED_SUFFIXES = (".csv", ".csv.gz", ".parquet")
NULL_SENTINELS = ["NULL", "null", "None", ""]
DEFAULT_LEDGER_PATH = Path(__file__).resolve().parents[2] / "logs" / "ingestion_ledger.jsonl"


@dataclass
class LoadedSourceFile:
    """Container holding a loaded DataFrame plus immutable file provenance metrics."""

    file_path: Path
    file_size_bytes: int
    sha256: str
    compression: Optional[str]
    ingestion_seconds: float
    memory_mb: float
    dataframe: pd.DataFrame


def validate_safe_source_path(file_path: Path, allowed_root: Optional[Path] = None) -> Path:
    """Ensure the source path exists, is a regular file, has an allowed suffix,
    and stays inside allowed_root when provided.
    """
    resolved = file_path.resolve()
    if allowed_root is not None:
        root_resolved = allowed_root.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError as exc:
            raise ValueError(
                f"Path '{resolved}' is outside allowed root '{root_resolved}'."
            ) from exc

    if not resolved.exists():
        raise FileNotFoundError(f"Source file not found: {resolved}")
    if not resolved.is_file():
        raise ValueError(f"Source path is not a file: {resolved}")
    if resolved.stat().st_size == 0:
        raise ValueError(f"Source file is empty (0 bytes): {resolved}")

    lower_name = resolved.name.lower()
    if not any(lower_name.endswith(sfx) for sfx in ALLOWED_SUFFIXES):
        raise ValueError(
            f"Unsupported file format '{resolved.name}'. Allowed formats: .csv, .csv.gz, .parquet"
        )
    return resolved


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of a file without modifying it."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def check_duplicate_ingestion(
    sha256: str,
    dataset_key: str,
    ledger_path: Path = DEFAULT_LEDGER_PATH,
) -> bool:
    """Return True if the exact (sha256, dataset_key) pair was already ingested."""
    if not ledger_path.exists():
        return False
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if rec.get("sha256") == sha256 and rec.get("dataset_key") == dataset_key:
                return True
        except json.JSONDecodeError:
            continue
    return False


def record_ingestion_event(
    loaded: LoadedSourceFile,
    dataset_key: str,
    ledger_path: Path = DEFAULT_LEDGER_PATH,
) -> Dict[str, Any]:
    """Append an immutable audit record to logs/ingestion_ledger.jsonl."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "ingested_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_key": dataset_key,
        "file_name": loaded.file_path.name,
        "file_size_bytes": loaded.file_size_bytes,
        "sha256": loaded.sha256,
        "compression": loaded.compression,
        "row_count": int(len(loaded.dataframe)),
        "column_count": int(len(loaded.dataframe.columns)),
        "ingestion_seconds": loaded.ingestion_seconds,
        "memory_mb": loaded.memory_mb,
    }
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event) + "\n")
    return event


def read_csv_safely(
    file_path: Path,
    allowed_root: Optional[Path] = None,
    dtype_overrides: Optional[Dict[str, Any]] = None,
    nrows: Optional[int] = None,
) -> LoadedSourceFile:
    """Read a .csv, .csv.gz, or .parquet file into a Pandas DataFrame with provenance metrics."""
    resolved = validate_safe_source_path(file_path, allowed_root=allowed_root)
    if resolved.name.lower().endswith(".parquet"):
        return read_parquet_safely(resolved, allowed_root=allowed_root, nrows=nrows)

    file_size_bytes = resolved.stat().st_size
    sha256 = compute_sha256(resolved)
    compression = "gzip" if resolved.name.lower().endswith(".gz") else None

    start = time.perf_counter()
    df = pd.read_csv(
        resolved,
        compression=compression,
        na_values=NULL_SENTINELS,
        keep_default_na=True,
        low_memory=False,
        dtype=dtype_overrides,
        nrows=nrows,
    )
    elapsed = time.perf_counter() - start
    memory_mb = float(df.memory_usage(deep=True).sum() / (1024 * 1024))

    return LoadedSourceFile(
        file_path=resolved,
        file_size_bytes=file_size_bytes,
        sha256=sha256,
        compression=compression,
        ingestion_seconds=round(elapsed, 4),
        memory_mb=round(memory_mb, 3),
        dataframe=df,
    )


def read_parquet_safely(
    file_path: Path,
    allowed_root: Optional[Path] = None,
    nrows: Optional[int] = None,
) -> LoadedSourceFile:
    """Read a .parquet billing file safely into a Pandas DataFrame with provenance metrics."""
    resolved = validate_safe_source_path(file_path, allowed_root=allowed_root)
    file_size_bytes = resolved.stat().st_size
    sha256 = compute_sha256(resolved)

    start = time.perf_counter()
    table = pq.read_table(resolved)
    if nrows is not None:
        table = table.slice(0, nrows)
    df = table.to_pandas()
    elapsed = time.perf_counter() - start
    memory_mb = float(df.memory_usage(deep=True).sum() / (1024 * 1024))

    return LoadedSourceFile(
        file_path=resolved,
        file_size_bytes=file_size_bytes,
        sha256=sha256,
        compression="parquet",
        ingestion_seconds=round(elapsed, 4),
        memory_mb=round(memory_mb, 3),
        dataframe=df,
    )
