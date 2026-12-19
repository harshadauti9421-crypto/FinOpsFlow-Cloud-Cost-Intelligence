import React, { useState } from "react";
import PlotlyChart from "../components/PlotlyChart";
import { EmptyState, KpiCard, Panel, formatUsd } from "../components/UiCards";

export default function UnitEconomicsPage({ unitEconomicsData }) {
  const [selectedMetric, setSelectedMetric] = useState(null);
  if (!unitEconomicsData) return null;

  const metrics = unitEconomicsData.metrics || [];
  const breakdown = unitEconomicsData.unit_breakdown || [];
  const gbTrends = unitEconomicsData.daily_trends?.gb_month || [];
  const inspected = selectedMetric || metrics[0];

  const breakdownEntries = Object.entries(inspected?.calculation_breakdown || {});

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {metrics.map((m) => {
          const isUnavailable = m.status === "unavailable";
          const isSelected = inspected?.metric_id === m.metric_id;
          const formattedVal = isUnavailable
            ? "Unavailable"
            : m.unit === "%"
            ? `${m.value > 0 ? "+" : ""}${m.value}%`
            : formatUsd(m.value, 6);
          return (
            <button
              key={m.metric_id}
              type="button"
              onClick={() => setSelectedMetric(m)}
              className={`rounded-xl text-left transition ${
                isSelected ? "ring-2 ring-teal-400" : "hover:opacity-95"
              }`}
            >
              <KpiCard
                title={m.label}
                value={formattedVal}
                subtitle={
                  isUnavailable
                    ? "Requires matching user telemetry (click to view)"
                    : `${m.unit} (click to inspect math)`
                }
                badge={m.status}
                badgeTone={
                  m.status === "available" ? "teal" : m.status === "partial" ? "amber" : "rose"
                }
              />
            </button>
          );
        })}
      </div>

      {inspected && (
        <Panel
          title={`Formula & Calculation Inspector: ${inspected.label}`}
          subtitle="Structured numerator, denominator, excluded rows, and source columns"
        >
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <div className="space-y-3 text-xs">
              <div>
                <div className="mb-1 text-slate-400">Formula</div>
                <code className="block rounded-lg border border-slate-800 bg-navy-950 px-3 py-2 text-teal-300">
                  {inspected.formula}
                </code>
              </div>
              <div>
                <div className="mb-1 text-slate-400">Source Columns</div>
                <div className="text-slate-200">
                  {(inspected.source_columns || []).join(", ") ||
                    "None — requires external organization user telemetry"}
                </div>
              </div>
              <p className="leading-relaxed text-slate-300">{inspected.methodology_notes}</p>
            </div>

            {breakdownEntries.length === 0 ? (
              <EmptyState
                title="No calculation inputs available"
                message="This metric is unavailable in the selected secondary dataset."
              />
            ) : (
              <div className="overflow-hidden rounded-lg border border-slate-800">
                <table className="w-full text-left text-xs">
                  <thead className="bg-navy-950 uppercase text-slate-400">
                    <tr>
                      <th className="px-3 py-2">Component</th>
                      <th className="px-3 py-2 text-right">Observed Value</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {breakdownEntries.map(([k, v]) => (
                      <tr key={k} className="hover:bg-navy-800/40">
                        <td className="px-3 py-2 font-mono text-slate-300">{k}</td>
                        <td className="px-3 py-2 text-right font-medium text-white">
                          {Array.isArray(v)
                            ? v.join(", ")
                            : typeof v === "number"
                            ? v.toLocaleString("en-US", { maximumFractionDigits: 4 })
                            : String(v)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </Panel>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Panel
          title="Daily Cost per GB-Month Trend"
          subtitle="Computed strictly on positive-quantity GB-Month storage records"
        >
          {gbTrends.length > 0 ? (
            <PlotlyChart
              height={320}
              data={[
                {
                  x: gbTrends.map((r) => r.charge_date),
                  y: gbTrends.map((r) => r.billed_cost_per_unit),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "USD / GB-Month",
                  line: { color: "#14b8a6", width: 2 },
                },
              ]}
              layout={{ yaxis: { title: "USD / GB-Month" } }}
            />
          ) : (
            <EmptyState
              title="No daily GB-Month trend"
              message="No positive-quantity GB-Month storage rows found."
            />
          )}
        </Panel>

        <Panel
          title="Cost per Consumed Unit Breakdown"
          subtitle="Grouped strictly by matching ConsumedUnit (no cross-unit summing)"
        >
          <div className="max-h-80 overflow-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 uppercase text-slate-400">
                  <th className="py-2 pr-2">Unit</th>
                  <th className="py-2 pr-2 text-right">Pos. Qty Rows</th>
                  <th className="py-2 pr-2 text-right">Total Qty</th>
                  <th className="py-2 pr-2 text-right">Billed Sum</th>
                  <th className="py-2 text-right">Billed / Unit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {breakdown.map((row) => (
                  <tr key={row.consumed_unit} className="hover:bg-navy-800/40">
                    <td className="py-2 pr-2 font-medium text-white">{row.consumed_unit}</td>
                    <td className="py-2 pr-2 text-right text-slate-300">
                      {Number(row.positive_qty_rows).toLocaleString()}
                    </td>
                    <td className="py-2 pr-2 text-right text-slate-300">
                      {Number(row.total_positive_quantity).toLocaleString()}
                    </td>
                    <td className="py-2 pr-2 text-right text-teal-300">
                      {formatUsd(row.billed_cost_positive_qty, 4)}
                    </td>
                    <td className="py-2 text-right font-mono text-blue-300">
                      {formatUsd(row.billed_cost_per_unit, 6)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </div>
  );
}
