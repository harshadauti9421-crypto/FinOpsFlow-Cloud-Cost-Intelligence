"""Sankey Cost Allocation Flow and Waterfall Expenditure Bridge Plotly builders."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

import duckdb
import plotly.graph_objects as go

from analytics.duckdb.queries import DUCKDB_PATH, resolve_scope
from unit_economics.engine import compute_telemetry_unit_economics
from utils.currency import convert_usd_amount


def build_cost_waterfall_figure(
    gross_usage_usd: float,
    purchase_and_tax_usd: float,
    credits_and_adjustments_usd: float,
    net_billed_usd: float,
    currency: str = "USD",
    plotly_template: str = "plotly_white",
) -> Tuple[go.Figure, Dict[str, Any]]:
    """Build a reconciled Plotly Waterfall chart bridging Gross Spend -> Credits -> Net Cost."""
    g_disp = float(convert_usd_amount(gross_usage_usd, currency) or 0.0)
    p_disp = float(convert_usd_amount(purchase_and_tax_usd, currency) or 0.0)
    c_disp = float(convert_usd_amount(credits_and_adjustments_usd, currency) or 0.0)
    n_disp = float(convert_usd_amount(net_billed_usd, currency) or 0.0)

    recon_diff = round((gross_usage_usd + purchase_and_tax_usd + credits_and_adjustments_usd) - net_billed_usd, 6)

    fig = go.Figure(
        go.Waterfall(
            name="Cost Bridge",
            orientation="v",
            measure=["absolute", "relative", "relative", "total"],
            x=[
                "Gross Usage Spend",
                "Purchases & Tax",
                "Credits & Adjustments",
                "Net Billed Cost",
            ],
            y=[g_disp, p_disp, c_disp, n_disp],
            text=[
                f"{g_disp:,.2f}",
                f"{p_disp:+,.2f}",
                f"{c_disp:+,.2f}",
                f"{n_disp:,.2f}",
            ],
            textposition="outside",
            connector={"line": {"color": "#A78BFA", "width": 1.5}},
            increasing={"marker": {"color": "#7C3AED"}},
            decreasing={"marker": {"color": "#D946EF"}},
            totals={"marker": {"color": "#C4B5FD"}},
        )
    )
    fig.update_layout(
        title=f"Cloud Expenditure Waterfall Bridge ({currency})",
        template=plotly_template,
        height=380,
        yaxis_title=f"Cost ({currency})",
        showlegend=False,
        margin=dict(t=50, b=30, l=20, r=20),
    )

    reconciliation = {
        "gross_usage_usd": round(gross_usage_usd, 4),
        "purchase_and_tax_usd": round(purchase_and_tax_usd, 4),
        "credits_and_adjustments_usd": round(credits_and_adjustments_usd, 4),
        "net_billed_usd": round(net_billed_usd, 4),
        "reconciliation_diff_usd": recon_diff,
        "is_reconciled": abs(recon_diff) < 0.02,
    }
    return fig, reconciliation


def build_cost_allocation_sankey(
    dataset: str = "focus_sample_100k",
    currency: str = "USD",
    plotly_template: str = "plotly_white",
    allocation_method: str = "usage_based",
    db_path: Path = DUCKDB_PATH,
) -> Tuple[go.Figure, Dict[str, Any]]:
    """Build a Plotly Sankey cost-flow diagram:
    Cloud Provider -> Top Services -> Business Unit -> Allocation Method -> Unit Economics Tier.

    Uses positive gross billed cost flows so every Sankey link is strictly positive and
    balanced; net credits/adjustments are reported separately in the returned summary.
    """
    scope = resolve_scope(dataset)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        rows = con.execute(
            """
            WITH base AS (
                SELECT
                    provider_name,
                    service_name,
                    COALESCE(business_unit, 'Untagged') AS business_unit,
                    CASE
                        WHEN business_unit <> 'Untagged' OR cost_center <> 'Untagged' THEN 'Direct (Tagged Ownership)'
                        WHEN has_resource_id THEN 'Usage-Attributed (ResourceId)'
                        ELSE 'Shared / Unallocated Pool'
                    END AS allocation_method,
                    SUM(CASE WHEN billed_cost > 0 THEN billed_cost ELSE 0.0 END) AS pos_cost
                FROM fact_cloud_cost
                WHERE dataset_scope = ?
                GROUP BY 1, 2, 3, 4
                HAVING SUM(CASE WHEN billed_cost > 0 THEN billed_cost ELSE 0.0 END) > 0
            ),
            top_svc AS (
                SELECT service_name
                FROM base
                GROUP BY 1
                ORDER BY SUM(pos_cost) DESC
                LIMIT 6
            ),
            top_bu AS (
                SELECT business_unit
                FROM base
                GROUP BY 1
                ORDER BY SUM(pos_cost) DESC
                LIMIT 4
            )
            SELECT
                b.provider_name,
                CASE WHEN ts.service_name IS NOT NULL THEN b.service_name ELSE 'Other Services' END AS service_bucket,
                CASE
                    WHEN b.business_unit = 'Untagged' THEN 'Untagged [Demo Allocation Pool]'
                    WHEN tb.business_unit IS NOT NULL THEN b.business_unit
                    ELSE 'Other Business Units'
                END AS bu_bucket,
                b.allocation_method,
                ROUND(SUM(b.pos_cost), 4) AS pos_cost
            FROM base b
            LEFT JOIN top_svc ts ON b.service_name = ts.service_name
            LEFT JOIN top_bu tb ON b.business_unit = tb.business_unit
            GROUP BY 1, 2, 3, 4
            """,
            [scope],
        ).fetchall()

        credit_row = con.execute(
            """
            SELECT
                ROUND(COALESCE(SUM(CASE WHEN billed_cost > 0 THEN billed_cost ELSE 0.0 END), 0.0), 4),
                ROUND(COALESCE(SUM(CASE WHEN billed_cost < 0 THEN billed_cost ELSE 0.0 END), 0.0), 4),
                ROUND(COALESCE(SUM(billed_cost), 0.0), 4)
            FROM fact_cloud_cost
            WHERE dataset_scope = ?
            """,
            [scope],
        ).fetchone()
    finally:
        con.close()

    ue = compute_telemetry_unit_economics(dataset=dataset, allocation_method=allocation_method, db_path=db_path)
    kpis = ue.get("kpis", {})
    prem_cost = float(kpis.get("premium_infrastructure_cost") or 0.0)
    non_prem_cost = float(kpis.get("non_premium_infrastructure_cost") or 0.0)
    denom = abs(prem_cost) + abs(non_prem_cost)
    prem_share = (abs(prem_cost) / denom) if denom > 1e-9 else 0.5
    non_prem_share = 1.0 - prem_share

    # Build indexed nodes and aggregated flows across 5 stages
    labels: List[str] = []
    node_idx: Dict[str, int] = {}

    def _idx(stage: str, name: str) -> int:
        key = f"{stage}::{name}"
        if key not in node_idx:
            node_idx[key] = len(labels)
            labels.append(name)
        return node_idx[key]

    edge_weights: Dict[Tuple[int, int], float] = {}

    def _add_edge(src: int, dst: int, val: float) -> None:
        if val <= 0:
            return
        edge_weights[(src, dst)] = edge_weights.get((src, dst), 0.0) + val

    alloc_totals: Dict[str, float] = {}
    for prov, svc, bu, alloc_m, pos_cost in rows:
        val = float(convert_usd_amount(float(pos_cost), currency) or 0.0)
        if val <= 0:
            continue
        i_p = _idx("1_prov", f"Provider: {prov}")
        i_s = _idx("2_svc", f"Service: {svc}")
        i_b = _idx("3_bu", f"BU: {bu}")
        i_a = _idx("4_alloc", alloc_m)
        _add_edge(i_p, i_s, val)
        _add_edge(i_s, i_b, val)
        _add_edge(i_b, i_a, val)
        alloc_totals[alloc_m] = alloc_totals.get(alloc_m, 0.0) + val

    # Stage 4 -> Stage 5 (Unit Economics Tiers [Demo Telemetry])
    i_prem = _idx("5_ue", "Unit Econ: Premium Users [Demo]")
    i_free = _idx("5_ue", "Unit Econ: Non-Premium / Free [Demo]")
    for alloc_m, val in alloc_totals.items():
        i_a = _idx("4_alloc", alloc_m)
        _add_edge(i_a, i_prem, round(val * prem_share, 4))
        _add_edge(i_a, i_free, round(val * non_prem_share, 4))

    sources = [k[0] for k in edge_weights.keys()]
    targets = [k[1] for k in edge_weights.keys()]
    values = [round(v, 4) for v in edge_weights.values()]

    node_colors = []
    for lbl in labels:
        if lbl.startswith("Provider:"):
            node_colors.append("#7C3AED")
        elif lbl.startswith("Service:"):
            node_colors.append("#8B5CF6")
        elif lbl.startswith("BU:"):
            node_colors.append("#A78BFA")
        elif lbl.startswith("Unit Econ:"):
            node_colors.append("#C4B5FD")
        else:
            node_colors.append("#6D28D9")

    fig = go.Figure(
        data=[
            go.Sankey(
                arrangement="snap",
                node=dict(
                    pad=16,
                    thickness=18,
                    line=dict(color="#30204A", width=0.8),
                    label=labels,
                    color=node_colors,
                ),
                link=dict(
                    source=sources,
                    target=targets,
                    value=values,
                    color="rgba(139, 92, 246, 0.28)",
                ),
            )
        ]
    )
    fig.update_layout(
        title=f"Cloud Cost Allocation Flow ({currency}) — Gross Positive Spend",
        template=plotly_template,
        font=dict(size=12, color="#F8FAFC"),
        height=460,
        margin=dict(t=50, b=20, l=15, r=15),
    )

    summary = {
        "gross_positive_spend_usd": float(credit_row[0] or 0.0),
        "negative_credits_usd": float(credit_row[1] or 0.0),
        "net_billed_cost_usd": float(credit_row[2] or 0.0),
        "node_count": len(labels),
        "link_count": len(values),
        "premium_share_pct": round(prem_share * 100.0, 2),
    }
    return fig, summary
