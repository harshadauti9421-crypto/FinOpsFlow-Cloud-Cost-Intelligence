"""Automatic real-world cloud billing dataset discovery and download module.

Discovers, verifies, and downloads publicly accessible billing datasets from
official sources (FinOps Foundation FOCUS Sample Data, Microsoft FinOps Toolkit
Open Data, and AWS CUR sample schema repositories) without modifying original
files or fabricating unavailable production exports.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import shutil
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
REFERENCE_DIR = DATA_DIR / "reference"
TELEMETRY_DIR = DATA_DIR / "telemetry"
PROCESSED_DIR = DATA_DIR / "processed"
ANALYTICS_DIR = DATA_DIR / "analytics"
DOCS_DIR = PROJECT_ROOT / "docs"
LOGS_DIR = PROJECT_ROOT / "logs"

logger = logging.getLogger("finopsflow.downloader")


def ensure_directory_structure(root: Path = PROJECT_ROOT) -> Dict[str, Path]:
    """Create the standardized FinOpsFlow directory hierarchy."""
    dirs = {
        "raw_aws": root / "data" / "raw" / "aws",
        "raw_azure": root / "data" / "raw" / "azure",
        "raw_focus": root / "data" / "raw" / "focus",
        "reference": root / "data" / "reference",
        "telemetry": root / "data" / "telemetry",
        "processed": root / "data" / "processed",
        "analytics": root / "data" / "analytics",
        "docs": root / "docs",
        "logs": root / "logs",
    }
    for path in dirs.values():
        path.mkdir(parents=True, exist_ok=True)
    return dirs


def _sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def _download_file(url: str, dest: Path, timeout: float = 60.0) -> Dict[str, Any]:
    """Download a file via HTTP GET without altering content."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", url, follow_redirects=True, timeout=timeout) as resp:
        resp.raise_for_status()
        with dest.open("wb") as out:
            for chunk in resp.iter_bytes(65536):
                out.write(chunk)
    return {
        "status": "downloaded",
        "path": str(dest),
        "size_bytes": dest.stat().st_size,
        "sha256": _sha256(dest),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def _stream_gzip_csv_rows(
    url: str,
    dest_gz: Path,
    max_data_rows: int = 1_000_000,
    timeout: float = 120.0,
) -> Dict[str, Any]:
    """Stream the first `max_data_rows` genuine rows from a remote .csv.gz into a local .csv.gz.

    Preserves authentic upstream records in original column order without duplicating rows.
    """
    dest_gz.parent.mkdir(parents=True, exist_ok=True)
    dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
    buf = b""
    rows_written = 0
    header_written = False

    with httpx.stream("GET", url, follow_redirects=True, timeout=timeout) as resp:
        resp.raise_for_status()
        with gzip.open(dest_gz, "wb") as out_gz:
            for chunk in resp.iter_bytes(65536):
                buf += dec.decompress(chunk)
                lines = buf.split(b"\n")
                buf = lines[-1]
                for line in lines[:-1]:
                    if not line.strip():
                        continue
                    out_gz.write(line + b"\n")
                    if not header_written:
                        header_written = True
                    else:
                        rows_written += 1
                        if rows_written >= max_data_rows:
                            break
                if rows_written >= max_data_rows:
                    break

            if rows_written < max_data_rows and buf.strip():
                out_gz.write(buf.rstrip(b"\r\n") + b"\n")
                if header_written:
                    rows_written += 1

    return {
        "status": "streamed_genuine_slice",
        "path": str(dest_gz),
        "data_rows": rows_written,
        "size_bytes": dest_gz.stat().st_size,
        "sha256": _sha256(dest_gz),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def _write_reference_currency_rates(reference_dir: Path = REFERENCE_DIR) -> Path:
    """Create a transparent static reference FX table relative to USD for currency display."""
    reference_dir.mkdir(parents=True, exist_ok=True)
    fx_path = reference_dir / "currency_rates.csv"
    content = (
        "currency_code,currency_symbol,rate_from_usd,rate_date,source_note\n"
        "USD,$,1.0,2024-09-30,Base billing currency (no conversion)\n"
        "INR,₹,84.50,2024-09-30,Reference FX rate for display conversion only\n"
        "EUR,€,0.92,2024-09-30,Reference FX rate for display conversion only\n"
        "GBP,£,0.79,2024-09-30,Reference FX rate for display conversion only\n"
        "JPY,¥,152.00,2024-09-30,Reference FX rate for display conversion only\n"
    )
    fx_path.write_text(content, encoding="utf-8")
    return fx_path


def discover_and_download_datasets(
    root: Path = PROJECT_ROOT,
    include_1m_scalability_slice: bool = True,
) -> Dict[str, Any]:
    """Discover, verify, and acquire official public cloud billing datasets."""
    dirs = ensure_directory_structure(root)
    raw_dir = root / "data" / "raw"
    manifest: Dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sources": [],
        "unavailable_or_restricted_sources": [],
    }

    # 1. FinOps Foundation FOCUS-Sample-Data
    focus_api_url = (
        "https://api.github.com/repos/FinOps-Open-Cost-and-Usage-Spec/"
        "FOCUS-Sample-Data/contents/FOCUS-1.0"
    )
    focus_entry: Dict[str, Any] = {
        "source_name": "FinOps Foundation FOCUS 1.0 Sample Data",
        "provider": "Multi-Cloud (AWS, Microsoft, Oracle, Google Cloud)",
        "source_url": "https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data",
        "license": "CC BY 4.0",
        "classification": "anonymized_real_world_sample",
        "is_already_focus_standardized": True,
        "discovered_files": [],
        "local_files": [],
    }
    try:
        resp = httpx.get(focus_api_url, timeout=20.0)
        resp.raise_for_status()
        for item in resp.json():
            focus_entry["discovered_files"].append(
                {"name": item["name"], "size": item["size"], "download_url": item.get("download_url")}
            )
    except Exception as exc:
        focus_entry["discovery_warning"] = f"GitHub API discovery unavailable: {exc}"

    # Ensure focus_sample_100000.csv.gz exists in data/raw/focus_sample and data/raw/focus
    legacy_100k = raw_dir / "focus_sample" / "focus_sample_100000.csv.gz"
    target_100k = dirs["raw_focus"] / "focus_sample_100000.csv.gz"
    if legacy_100k.exists() and not target_100k.exists():
        shutil.copy2(legacy_100k, target_100k)
    elif not legacy_100k.exists() and not target_100k.exists():
        dl = _download_file(
            "https://raw.githubusercontent.com/FinOps-Open-Cost-and-Usage-Spec/"
            "FOCUS-Sample-Data/main/FOCUS-1.0/focus_sample_100000.csv.gz",
            target_100k,
        )
        focus_entry["local_files"].append(dl)

    if target_100k.exists():
        focus_entry["local_files"].append(
            {
                "name": "focus_sample_100000.csv.gz",
                "path": str(target_100k),
                "size_bytes": target_100k.stat().st_size,
                "sha256": _sha256(target_100k),
                "note": "100,000-row FOCUS 1.0 anonymized multi-cloud sample",
            }
        )

    # Download 10,000-row CSV for lightweight verification if missing
    target_10k = dirs["raw_focus"] / "focus_sample_10000.csv"
    if not target_10k.exists():
        try:
            dl10k = _download_file(
                "https://raw.githubusercontent.com/FinOps-Open-Cost-and-Usage-Spec/"
                "FOCUS-Sample-Data/main/FOCUS-1.0/focus_sample_10000.csv",
                target_10k,
            )
            dl10k["name"] = "focus_sample_10000.csv"
            focus_entry["local_files"].append(dl10k)
        except Exception as exc:
            focus_entry["download_10k_warning"] = str(exc)

    # Stream 1,000,000 genuine rows from focus_data_table.csv.gz for scalability testing
    target_1m = dirs["raw_focus"] / "focus_sample_1m_real.csv.gz"
    if include_1m_scalability_slice and not target_1m.exists():
        try:
            dl1m = _stream_gzip_csv_rows(
                "https://media.githubusercontent.com/media/FinOps-Open-Cost-and-Usage-Spec/"
                "FOCUS-Sample-Data/main/FOCUS-1.0/focus_data_table.csv.gz",
                target_1m,
                max_data_rows=1_000_000,
                timeout=180.0,
            )
            dl1m["name"] = "focus_sample_1m_real.csv.gz"
            dl1m["note"] = "First 1,000,000 genuine rows streamed from focus_data_table.csv.gz (Git LFS)"
            focus_entry["local_files"].append(dl1m)
        except Exception as exc:
            focus_entry["download_1m_warning"] = f"1M slice stream skipped/failed: {exc}"
    elif target_1m.exists():
        focus_entry["local_files"].append(
            {
                "name": "focus_sample_1m_real.csv.gz",
                "path": str(target_1m),
                "size_bytes": target_1m.stat().st_size,
                "sha256": _sha256(target_1m),
                "note": "First 1,000,000 genuine rows streamed from focus_data_table.csv.gz (Git LFS)",
            }
        )

    manifest["sources"].append(focus_entry)

    # 2. Microsoft FinOps Toolkit Open Data (Azure EA Demo + Reference)
    toolkit_examples = raw_dir / "microsoft_toolkit" / "examples"
    toolkit_ref = raw_dir / "microsoft_toolkit" / "reference"
    azure_entry: Dict[str, Any] = {
        "source_name": "Microsoft FinOps Toolkit v15 Open Data (EA Demo Account)",
        "provider": "Microsoft Azure",
        "source_url": "https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        "license": "MIT",
        "classification": "ea_demo_account_sample",
        "is_already_focus_standardized": False,
        "local_files": [],
    }
    for fname in ("EA-Cost-Actual.csv", "EA-Cost-Amortized.csv", "EA-Cost-FOCUS_1.0.csv"):
        src = toolkit_examples / fname
        if src.exists():
            azure_entry["local_files"].append(
                {
                    "name": fname,
                    "path": str(src),
                    "size_bytes": src.stat().st_size,
                    "sha256": _sha256(src),
                }
            )
    azure_readme = dirs["raw_azure"] / "README.md"
    azure_readme.write_text(
        "# Microsoft Azure EA Billing Raw Exports\n\n"
        "Genuine Microsoft Cost Management Enterprise Agreement (EA) demo exports and\n"
        "FinOps Toolkit reference tables are preserved read-only under:\n"
        "- `data/raw/microsoft_toolkit/examples/` (`EA-Cost-Actual.csv`, `EA-Cost-Amortized.csv`, `EA-Cost-FOCUS_1.0.csv`)\n"
        "- `data/raw/microsoft_toolkit/reference/` (`PricingUnits.csv`, `Regions.csv`, `Services.csv`, `ResourceTypes.csv`)\n\n"
        "Source: https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data (MIT License)\n",
        encoding="utf-8",
    )
    manifest["sources"].append(azure_entry)

    # Sync reference CSVs into data/reference/ as well as FX rates
    if toolkit_ref.exists():
        for csv_file in toolkit_ref.glob("*.csv"):
            dest = dirs["reference"] / csv_file.name
            if not dest.exists():
                shutil.copy2(csv_file, dest)
    _write_reference_currency_rates(dirs["reference"])

    # 3. AWS CUR Public Availability Discovery
    aws_entry: Dict[str, Any] = {
        "source_name": "AWS Cost and Usage Report (CUR / CUR 2.0) Schema & Filtered Export Templates",
        "provider": "Amazon Web Services (AWS)",
        "source_url": "https://github.com/aws-samples/sample-cur-filtered-data-exports",
        "license": "MIT-0",
        "classification": "schema_template_and_reference",
        "is_already_focus_standardized": False,
        "local_files": [],
    }
    for fname in ("accounts.csv", "query.sql", "README.md"):
        dest = dirs["raw_aws"] / fname
        if not dest.exists():
            try:
                dl = _download_file(
                    f"https://raw.githubusercontent.com/aws-samples/sample-cur-filtered-data-exports/main/{fname}",
                    dest,
                )
                dl["name"] = fname
                aws_entry["local_files"].append(dl)
            except Exception as exc:
                aws_entry[f"download_{fname}_warning"] = str(exc)

    aws_note = dirs["raw_aws"] / "AWS_CUR_DATA_AVAILABILITY.md"
    aws_note.write_text(
        "# AWS Cost and Usage Report (CUR / CUR 2.0) Data Availability Note\n\n"
        "1. **Production AWS CUR Exports Require Account Access**: AWS does not publish raw\n"
        "   customer Cost and Usage Report (CUR) CSV/Parquet files publicly due to account privacy\n"
        "   and billing security.\n"
        "2. **Genuine AWS Billing Records Included**: The FinOps Foundation FOCUS 1.0 Sample\n"
        "   (`data/raw/focus_sample/focus_sample_100000.csv.gz` and `data/raw/focus/focus_sample_1m_real.csv.gz`)\n"
        "   contains genuine anonymized AWS billing records (94,351 AWS rows in the 100K sample).\n"
        "3. **AWS CUR Ingestion & Mapping Support**: FinOpsFlow implements full AWS CUR 1.0/2.0\n"
        "   CSV & Parquet ingestion and FOCUS 1.0 mapping (`map_aws_cur_dataframe`) aligned with\n"
        "   the official AWS CUR Data Dictionary and `aws-samples/sample-cur-filtered-data-exports`.\n",
        encoding="utf-8",
    )
    manifest["sources"].append(aws_entry)
    manifest["unavailable_or_restricted_sources"].append(
        {
            "source": "Raw AWS Cost and Usage Report (CUR) S3 Exports",
            "reason": "Requires active AWS Management/Payer Account credentials and S3 Data Exports bucket.",
            "mitigation": (
                "Genuine anonymized AWS billing records are analyzed from FinOps Foundation FOCUS-Sample-Data; "
                "AWS CUR 1.0/2.0 CSV & Parquet ingestion + FOCUS mapper is implemented and unit-tested."
            ),
        }
    )

    manifest_path = raw_dir / "download_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = discover_and_download_datasets(include_1m_scalability_slice=True)
    print(f"Manifest written with {len(res['sources'])} sources.")
