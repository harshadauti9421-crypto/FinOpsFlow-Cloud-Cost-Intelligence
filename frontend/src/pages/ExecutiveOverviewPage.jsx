import React from "react";
import PlotlyChart from "../components/PlotlyChart";
import { EmptyState, KpiCard, Panel, formatUsd } from "../components/UiCards";

export default function ExecutiveOverviewPage({
  overviewData,
  unitEconomicsData,
  anomaliesData,
  forecastData,
}) {
  if (!overviewData) return null;
  const ov = overviewData.overview || {};
  const providers = overviewData.providers || [];
  const topServices = overviewData.top_services || [];
  const topResources = overviewData.top_resources || [];
  const daily = overviewData.daily_trend || [];

  const ueMetrics = Object.fromEntries(
    (unitEconomicsData?.metrics || []).map((m) => [m.metric_id, m])
  );
  const growthMetric = ueMetrics.cloud_cost_growth;
  const gbMonthMetric = ueMetrics.cost_per_gb_month;

  const grossUsageSum = daily.reduce((acc, d) => acc + Number(d.gross_usage_billed_cost || 0), 0);
  const purchaseTaxSum = daily.reduce(
    (acc, d) => acc + Number(d.purchase_and_tax_billed_cost || 0),
    0
  );
  const creditsSum = daily.reduce(
    (acc, d) => acc + Number(d.credits_and_adjustments_billed_cost || 0),
    0
  );
  const netBilledSum = Number(ov.total_billed_cost || 0);
  const hasRecords = Number(ov.total_line_items || 0) > 0;

  return (
    <div className="space-y-6">
      {/* Executive KPI Cards — strictly calculated from backend APIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Billed Spend"
          value={hasRecords ? formatUsd(ov.total_billed_cost) : "$0.00"}
          subtitle={`Effective: ${formatUsd(ov.total_effective_cost)} · List: ${formatUsd(ov.total_list_cost)}`}
          badge={`${ov.distinct_days || 0} days`}
        />
        <KpiCard
          title="Attributed Resources"
          value={(ov.distinct_attributed_resources || 0).toLocaleString()}
          subtitle={`${(ov.total_line_items || 0).toLocaleString()} line items across ${ov.provider_count || 0} provider(s)`}
          badge={`${ov.service_count || 0} services`}
          badgeTone="blue"
        />
        <KpiCard
          title="Half-Period Cost Growth"
          value={
            growthMetric?.value !== null && growthMetric?.value !== undefined
              ? `${growthMetric.value > 0 ? "+" : ""}${growthMetric.value}%`
              : "N/A"
          }
          subtitle={
            gbMonthMetric?.value
              ? `Cost/GB-Month: ${formatUsd(gbMonthMetric.value, 4)}`
              : "Unit economics in dedicated tab"
          }
          badge={growthMetric?.status || "unknown"}
          badgeTone={growthMetric?.value > 0 ? "amber" : "teal"}
        />
        <KpiCard
          title="Anomalies & 7d Projection"
          value={`${anomaliesData ? anomaliesData.anomaly_count : "—"} flagged`}
          subtitle={
            forecastData?.primary_net_billed?.expected_7d_total !== undefined
              ? `7d Linear Projection: ${formatUsd(forecastData.primary_net_billed.expected_7d_total)}`
              : "Isolation Forest (contiguous days)"
          }
          badge="ML Active"
          badgeTone={anomaliesData?.anomaly_count > 0 ? "amber" : "teal"}
        />
      </div>

      {!hasRecords ? (
        <EmptyState
          title="No records match the current filter selection"
          message="Adjust or reset your filters in Cloud Cost Explorer to inspect expenditure."
        />
      ) : (
        <>
          {/* Daily Spend Line Chart + Exact Reconciled Waterfall Bridge */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <Panel
                title="Daily Cloud Expenditure Trend"
                subtitle="BilledCost vs EffectiveCost from DuckDB"
              >
                <PlotlyChart
                  height={320}
                  data={[
                    {
                      x: daily.map((d) => d.charge_date),
                      y: daily.map((d) => d.billed_cost),
                      type: "scatter",
                      mode: "lines+markers",
                      name: "BilledCost (USD)",
                      line: { color: "#14b8a6", width: 2.5 },
                      marker: { size: 5 },
                    },
                    {
                      x: daily.map((d) => d.charge_date),
                      y: daily.map((d) => d.effective_cost),
                      type: "scatter",
                      mode: "lines",
                      name: "EffectiveCost (USD)",
                      line: { color: "#60a5fa", width: 2, dash: "dot" },
                    },
                  ]}
                  layout={{ yaxis: { title: "USD" } }}
                />
              </Panel>
            </div>

            <Panel
              title="Gross Usage to Net Billed Bridge"
              subtitle="Exact reconciliation: Usage + Purchase/Tax + Credits = Net Billed"
            >
              <PlotlyChart
                height={320}
                data={[
                  {
                    type: "waterfall",
                    orientation: "v",
                    measure: ["relative", "relative", "relative", "total"],
                    x: ["Gross Usage", "Purchase & Tax", "Credits & Adj.", "Net Billed"],
                    y: [grossUsageSum, purchaseTaxSum, creditsSum, netBilledSum],
                    text: [
                      formatUsd(grossUsageSum),
                      formatUsd(purchaseTaxSum),
                      formatUsd(creditsSum),
                      formatUsd(netBilledSum),
                    ],
                    textposition: "outside",
                    increasing: { marker: { color: "#14b8a6" } },
                    decreasing: { marker: { color: "#f59e0b" } },
                    totals: { marker: { color: "#3b82f6" } },
                  },
                ]}
                layout={{ showlegend: false, yaxis: { title: "USD" } }}
              />
            </Panel>
          </div>

          {/* Provider Comparison + Top Services + Top Resources */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <Panel
              title="Provider-Wise Expenditure"
              subtitle="BilledCost vs EffectiveCost"
            >
              <PlotlyChart
                height={300}
                data={[
                  {
                    x: providers.map((p) => p.provider_name),
                    y: providers.map((p) => p.billed_cost),
                    type: "bar",
                    name: "BilledCost",
                    marker: { color: "#14b8a6" },
                  },
                  {
                    x: providers.map((p) => p.provider_name),
                    y: providers.map((p) => p.effective_cost),
                    type: "bar",
                    name: "EffectiveCost",
                    marker: { color: "#3b82f6" },
                  },
                ]}
                layout={{ barmode: "group", yaxis: { title: "USD" } }}
              />
            </Panel>

            <Panel
              title="Top Services by Spend"
              subtitle="Highest billed cloud services"
            >
              <div className="space-y-2.5">
                {topServices.slice(0, 6).map((s, idx) => (
                  <div
                    key={`${s.provider_name}-${s.service_name}-${idx}`}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-navy-950/60 px-3 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-medium text-white" title={s.service_name}>
                        {s.service_name}
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {s.provider_name} · {s.service_category}
                      </div>
                    </div>
                    <div className="shrink-0 text-right font-semibold text-teal-300">
                      {formatUsd(s.billed_cost, 2)}
                    </div>
                  </div>
                ))}
              </div>
            </Panel>

            <Panel
              title="Top Attributed Resources"
              subtitle="Excludes rows without ResourceId"
            >
              <div className="space-y-2.5">
                {topResources.slice(0, 6).map((r) => (
                  <div
                    key={r.resource_id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-navy-950/60 px-3 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-mono text-slate-200" title={r.resource_id}>
                        {r.resource_name || r.resource_id}
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {r.provider_name} · {r.service_name}
                      </div>
                    </div>
                    <div className="shrink-0 text-right font-semibold text-blue-300">
                      {formatUsd(r.billed_cost, 2)}
                    </div>
                  </div>
                ))}
              </div>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
