"""Optional configurable webhook alert & notification system for FinOps anomalies.

Design guarantees:
- Webhook URL is read exclusively from environment variables (`FINOPSFLOW_WEBHOOK_URL`)
  or an explicit runtime argument; secrets are NEVER hardcoded or committed.
- Fully optional: FinOpsFlow operates normally when no webhook URL is configured.
- Prevents duplicate alerts for identical anomaly events using a persistent JSONL ledger.
- Handles HTTP/network failures gracefully and logs every notification status.
- Supports `test_mode=True` for safe dry-run verification without external delivery.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ALERT_LOG_PATH = PROJECT_ROOT / "logs" / "alert_notifications.jsonl"


def get_configured_webhook_url(explicit_url: Optional[str] = None) -> Optional[str]:
    """Resolve webhook URL from explicit argument or FINOPSFLOW_WEBHOOK_URL env var."""
    url = (explicit_url if explicit_url is not None else os.getenv("FINOPSFLOW_WEBHOOK_URL", "")).strip()
    return url or None


def compute_alert_event_key(
    dataset_scope: str,
    charge_date: str,
    service_name: Optional[str] = None,
    resource_id: Optional[str] = None,
    detection_method: str = "IsolationForest",
) -> str:
    """Create a deterministic deduplication key for an anomaly alert event."""
    raw = "|".join(
        [
            dataset_scope or "",
            charge_date or "",
            service_name or "ALL_SERVICES",
            resource_id or "ACCOUNT_LEVEL",
            detection_method or "",
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _load_sent_event_keys(log_path: Path) -> set[str]:
    if not log_path.exists():
        return set()
    sent: set[str] = set()
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if rec.get("status") == "sent" and rec.get("event_key"):
                sent.add(str(rec["event_key"]))
        except json.JSONDecodeError:
            continue
    return sent


def _append_alert_log(entry: Dict[str, Any], log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


def read_alert_history(log_path: Path = DEFAULT_ALERT_LOG_PATH, limit: int = 50) -> List[Dict[str, Any]]:
    """Read recent alert notification log records."""
    if not log_path.exists():
        return []
    entries: List[Dict[str, Any]] = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return list(reversed(entries[-limit:]))


def build_anomaly_alert_payload(
    dataset_scope: str,
    anomaly_record: Dict[str, Any],
    test_mode: bool = False,
) -> Dict[str, Any]:
    """Format a structured FinOps anomaly alert payload suitable for Slack/Teams/generic webhooks."""
    dt = str(anomaly_record.get("charge_date", ""))
    svc = anomaly_record.get("affected_service") or anomaly_record.get("service_name") or "N/A"
    prov = anomaly_record.get("affected_provider") or anomaly_record.get("provider_name") or "N/A"
    res = anomaly_record.get("affected_resource") or anomaly_record.get("resource_id") or "Account-level"
    actual = anomaly_record.get("actual_expenditure", anomaly_record.get("observed_cost"))
    baseline = anomaly_record.get("expected_baseline", anomaly_record.get("historical_average"))
    score = anomaly_record.get("anomaly_score", anomaly_record.get("z_score"))
    method = anomaly_record.get("detection_method", "IsolationForest")
    note = anomaly_record.get("explanation") or anomaly_record.get("suggestion") or "Statistical spend deviation detected."

    prefix = "[TEST MODE] " if test_mode else ""
    return {
        "source": "FinOpsFlow",
        "event_type": "cloud_cost_anomaly_alert",
        "is_test": test_mode,
        "dataset_scope": dataset_scope,
        "charge_date": dt,
        "provider": prov,
        "service": svc,
        "resource": res,
        "actual_cost_usd": actual,
        "expected_baseline_usd": baseline,
        "anomaly_score": score,
        "detection_method": method,
        "text": (
            f"{prefix}FinOpsFlow Anomaly Signal ({dataset_scope}) on {dt}: "
            f"{prov} / {svc} ({res}) | Actual=${actual} vs Baseline=${baseline} | "
            f"Method={method}. {note}"
        ),
        "disclaimer": "Signal indicates statistical deviation requiring investigation, not proof of waste or fraud.",
    }


def dispatch_anomaly_alerts(
    dataset_scope: str,
    anomaly_records: List[Dict[str, Any]],
    webhook_url: Optional[str] = None,
    test_mode: bool = False,
    min_severity: float = 0.0,
    max_alerts: int = 5,
    log_path: Path = DEFAULT_ALERT_LOG_PATH,
    timeout_seconds: float = 5.0,
) -> Dict[str, Any]:
    """Send or dry-run webhook alerts for detected anomaly records with deduplication."""
    resolved_url = get_configured_webhook_url(webhook_url)
    sent_keys = _load_sent_event_keys(log_path)

    candidates = [
        r
        for r in anomaly_records
        if r.get("is_anomaly", True)
        and float(r.get("anomaly_score") or r.get("anomaly_severity") or 0.0) >= min_severity
    ][:max_alerts]

    results: List[Dict[str, Any]] = []
    sent_count = 0
    skipped_dupe_count = 0
    failed_count = 0
    dry_run_count = 0
    unconfigured_count = 0

    for rec in candidates:
        dt = str(rec.get("charge_date", ""))
        svc = rec.get("affected_service") or rec.get("service_name")
        res = rec.get("affected_resource") or rec.get("resource_id")
        method = str(rec.get("detection_method", "IsolationForest"))
        event_key = compute_alert_event_key(dataset_scope, dt, svc, res, method)
        payload = build_anomaly_alert_payload(dataset_scope, rec, test_mode=test_mode)

        if not test_mode and event_key in sent_keys:
            skipped_dupe_count += 1
            entry = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "event_key": event_key,
                "dataset_scope": dataset_scope,
                "charge_date": dt,
                "status": "skipped_duplicate",
                "test_mode": False,
                "http_status": None,
                "error": None,
            }
            _append_alert_log(entry, log_path)
            results.append({**entry, "payload": payload})
            continue

        if test_mode:
            dry_run_count += 1
            entry = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "event_key": event_key,
                "dataset_scope": dataset_scope,
                "charge_date": dt,
                "status": "test_mode_dry_run",
                "test_mode": True,
                "http_status": None,
                "error": None,
                "webhook_configured": bool(resolved_url),
            }
            _append_alert_log(entry, log_path)
            results.append({**entry, "payload": payload})
            continue

        if not resolved_url:
            unconfigured_count += 1
            entry = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "event_key": event_key,
                "dataset_scope": dataset_scope,
                "charge_date": dt,
                "status": "skipped_unconfigured",
                "test_mode": False,
                "http_status": None,
                "error": "FINOPSFLOW_WEBHOOK_URL is not configured.",
            }
            _append_alert_log(entry, log_path)
            results.append({**entry, "payload": payload})
            continue

        try:
            resp = httpx.post(resolved_url, json=payload, timeout=timeout_seconds)
            resp.raise_for_status()
            sent_count += 1
            sent_keys.add(event_key)
            entry = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "event_key": event_key,
                "dataset_scope": dataset_scope,
                "charge_date": dt,
                "status": "sent",
                "test_mode": False,
                "http_status": resp.status_code,
                "error": None,
            }
        except Exception as exc:
            failed_count += 1
            entry = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "event_key": event_key,
                "dataset_scope": dataset_scope,
                "charge_date": dt,
                "status": "failed",
                "test_mode": False,
                "http_status": getattr(getattr(exc, "response", None), "status_code", None),
                "error": str(exc),
            }

        _append_alert_log(entry, log_path)
        results.append({**entry, "payload": payload})

    return {
        "dataset_scope": dataset_scope,
        "webhook_configured": bool(resolved_url),
        "test_mode": test_mode,
        "evaluated_candidates": len(candidates),
        "sent_count": sent_count,
        "dry_run_count": dry_run_count,
        "skipped_duplicate_count": skipped_dupe_count,
        "skipped_unconfigured_count": unconfigured_count,
        "failed_count": failed_count,
        "results": results,
    }
