"""Phase 5 CLI runner: compute unit economics across both dataset scopes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from data_engineering.ingestion.dataset_registry import REPORTS_DIR
from unit_economics.engine import compute_unit_economics_summary


def run_phase5_pipeline(reports_dir: Path = REPORTS_DIR) -> Dict[str, Any]:
    """Compute and persist Unit Economics reports for both dataset scopes."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    results = {
        "focus_sample_100k": compute_unit_economics_summary("focus_sample_100k"),
        "azure_ea_demo": compute_unit_economics_summary("azure_ea_demo"),
    }
    (reports_dir / "phase5_unit_economics.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    return results


if __name__ == "__main__":
    res = run_phase5_pipeline()
    print("Phase 5 Unit Economics Complete:")
    for scope_key, payload in res.items():
        print(f"=== {scope_key} ({payload['dataset_scope']}) ===")
        for m in payload["metrics"]:
            print(f"  - {m['metric_id']} [{m['status']}]: {m['value']} {m['unit']}")
        print(f"  - Distinct consumed_unit groups: {len(payload['unit_breakdown'])}")
