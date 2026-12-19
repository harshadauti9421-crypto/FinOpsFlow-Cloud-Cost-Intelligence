import React, { useMemo, useState } from "react";
import PlotlyChart from "../components/PlotlyChart";
import { KpiCard, Panel, formatUsd } from "../components/UiCards";

export default function AnomalyDetectionPage({ anomaliesData }) {
  const [statusFilter, setStatusFilter] = useState("unusual");
  const [selectedDate, setSelectedDate] = useState(null);

  if (!anomaliesData) return null;

  const records = anomaliesData.records || [];
  const stats = anomaliesData.statistical_baselines || {};
  const unusual = records.filter((r) => r.is_anomaly);

  const filteredRecords = useMemo(() => {
    if (statusFilter === "unusual") return unusual;
    if (statusFilter === "normal") return records.filter((r) => !r.is_anomaly);
    return records;
  }, [statusFilter, records, unusual]);

  const activeRecord =
    records.find((r) => r.charge_date === selectedDate) || unusual[0] || records[0];

  // Calendar-aligned Day-of-Week x Week Heatmap using actual Sunday=0..Saturday=6 alignment
  const dowLabels = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const { weekLabels, zMatrix } = useMemo(() => {
    if (records.length === 0) return { weekLabels: [], zMatrix: [] };
    const firstDate = new Date(`${records[0].charge_date}T00:00:00`);
    const firstSunday = new Date(firstDate);
    firstSunday.setDate(firstDate.getDate() - firstDate.getDay());

    const wLabels = [];
    const matrix = [];
    records.forEach((r) => {
      const d = new Date(`${r.charge_date}T00:00:00`);
      const diffDays = Math.round((d - firstSunday) / 86400000);
      const wIdx = Math.floor(diffDays / 7);
      while (wLabels.length <= wIdx) {
        wLabels.push(`Week ${wLabels.length + 1}`);
        matrix.push([null, null, null, null, null, null, null]);
      }
      matrix[wIdx][d.getDay()] = r.actual_expenditure;
    });
    return { weekLabels: wLabels, zMatrix: matrix };
  }, [records]);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          title="Unusual Spending Days"
          value={anomaliesData.anomaly_count}
          subtitle={`Out of ${anomaliesData.observation_count} contiguous daily observations`}
          badge="Isolation Forest"
          badgeTone="amber"
        />
        <KpiCard
          title="Historical Mean / Median"
          value={`${formatUsd(stats.historical_mean)} / ${formatUsd(stats.median)}`}
          subtitle={`Std Dev: ${formatUsd(stats.historical_std)}`}
          badgeTone="blue"
        />
        <KpiCard
          title="1.5x IQR Bounds"
          value={`${formatUsd(stats.iqr_lower_bound)} to ${formatUsd(stats.iqr_upper_bound)}`}
          subtitle={`${stats.iqr_outlier_count || 0} IQR outlier(s)`}
        />
        <KpiCard
          title="Z-Score Outliers (|Z| ≥ 2)"
          value={stats.z_score_outlier_count || 0}
          subtitle="Statistical baseline comparison"
        />
      </div>

      {/* Anomaly Timeline + Calendar-Aligned Heatmap */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Panel
            title="Cloud Expenditure Anomaly Timeline"
            subtitle="Daily BilledCost vs 7-day rolling mean with Isolation Forest 'Unusual Spending' markers"
          >
            <PlotlyChart
              height={340}
              data={[
                {
                  x: records.map((r) => r.charge_date),
                  y: records.map((r) => r.actual_expenditure),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Actual Daily BilledCost",
                  line: { color: "#3b82f6", width: 2 },
                  marker: { size: 5 },
                },
                {
                  x: records.map((r) => r.charge_date),
                  y: records.map((r) => r.rolling_7d_average),
                  type: "scatter",
                  mode: "lines",
                  name: "7-Day Rolling Mean",
                  line: { color: "#14b8a6", width: 2, dash: "dash" },
                },
                {
                  x: unusual.map((r) => r.charge_date),
                  y: unusual.map((r) => r.actual_expenditure),
                  type: "scatter",
                  mode: "markers",
                  name: "Unusual Spending (Isolation Forest)",
                  marker: { color: "#f59e0b", size: 12, symbol: "diamond" },
                },
              ]}
              layout={{ yaxis: { title: "USD" } }}
            />
          </Panel>
        </div>

        <Panel
          title="Calendar-Aligned Spend Heatmap"
          subtitle="Day-of-week vs calendar week daily BilledCost (USD)"
        >
          <PlotlyChart
            height={340}
            data={[
              {
                z: zMatrix,
                x: dowLabels,
                y: weekLabels,
                type: "heatmap",
                colorscale: "Teal",
                hoverongaps: false,
              },
            ]}
            layout={{ margin: { t: 20, r: 20, b: 40, l: 65 } }}
          />
        </Panel>
      </div>

      {/* Interactive Investigation Panel + Observations Table */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <Panel
            title="Daily Observations & Anomaly Scores"
            subtitle="Click any row to inspect affected service, resource, and investigation steps"
            rightSlot={
              <div className="flex gap-1.5">
                {[
                  { id: "unusual", label: `Unusual (${unusual.length})` },
                  { id: "all", label: `All (${records.length})` },
                  { id: "normal", label: `Normal (${records.length - unusual.length})` },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setStatusFilter(tab.id)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                      statusFilter === tab.id
                        ? "bg-teal-500 text-navy-950"
                        : "border border-slate-700 bg-navy-950 text-slate-300"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            }
          >
            <div className="max-h-96 overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-navy-950 uppercase text-slate-400">
                  <tr>
                    <th className="px-2.5 py-2">Date</th>
                    <th className="px-2.5 py-2">Status</th>
                    <th className="px-2.5 py-2 text-right">Actual</th>
                    <th className="px-2.5 py-2 text-right">Hist. Avg</th>
                    <th className="px-2.5 py-2 text-right">% Change</th>
                    <th className="px-2.5 py-2 text-right">Severity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {filteredRecords.map((r) => {
                    const isSelected = activeRecord?.charge_date === r.charge_date;
                    return (
                      <tr
                        key={r.charge_date}
                        onClick={() => setSelectedDate(r.charge_date)}
                        className={`cursor-pointer transition ${
                          isSelected ? "bg-teal-500/15" : "hover:bg-navy-800/40"
                        }`}
                      >
                        <td className="px-2.5 py-2 font-mono text-white">{r.charge_date}</td>
                        <td className="px-2.5 py-2">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                              r.is_anomaly
                                ? "bg-amber-500/15 text-amber-300"
                                : "bg-slate-700/50 text-slate-300"
                            }`}
                          >
                            {r.classification}
                          </span>
                        </td>
                        <td className="px-2.5 py-2 text-right font-medium text-white">
                          {formatUsd(r.actual_expenditure)}
                        </td>
                        <td className="px-2.5 py-2 text-right text-slate-400">
                          {formatUsd(r.historical_average)}
                        </td>
                        <td className="px-2.5 py-2 text-right text-slate-300">
                          {r.pct_cost_change !== null ? `${r.pct_cost_change > 0 ? "+" : ""}${r.pct_cost_change}%` : "—"}
                        </td>
                        <td className="px-2.5 py-2 text-right font-mono text-teal-300">
                          {r.anomaly_severity}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Panel>
        </div>

        <div className="lg:col-span-2">
          {activeRecord && (
            <Panel
              title={`Investigation: ${activeRecord.charge_date}`}
              subtitle="Statistical deviation evidence — never labeled as fraud"
              rightSlot={
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                    activeRecord.is_anomaly
                      ? "bg-amber-500/15 text-amber-300"
                      : "bg-teal-500/15 text-teal-300"
                  }`}
                >
                  {activeRecord.classification}
                </span>
              }
            >
              <div className="space-y-3 text-xs">
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-lg border border-slate-800 bg-navy-950 p-2.5">
                    <div className="text-slate-400">Actual / Rolling 7d</div>
                    <div className="mt-1 font-semibold text-white">
                      {formatUsd(activeRecord.actual_expenditure)} /{" "}
                      {formatUsd(activeRecord.rolling_7d_average)}
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 bg-navy-950 p-2.5">
                    <div className="text-slate-400">Decision / Z-Score</div>
                    <div className="mt-1 font-semibold text-teal-300">
                      {activeRecord.decision_score} / Z={activeRecord.z_score}
                    </div>
                  </div>
                </div>

                <div className="rounded-lg border border-slate-800 bg-navy-950 p-3">
                  <div className="text-slate-400">Top Contributing Service &amp; Provider</div>
                  <div className="mt-1 font-semibold text-white">
                    {activeRecord.affected_provider} · {activeRecord.affected_service}
                  </div>
                  <div className="mt-2 text-slate-400">Top Contributing Resource ID</div>
                  <div className="mt-0.5 break-all font-mono text-[11px] text-teal-300">
                    {activeRecord.affected_resource || "No attributed ResourceId on top charge"}
                    {activeRecord.affected_resource_cost !== null &&
                    activeRecord.affected_resource_cost !== undefined
                      ? ` (${formatUsd(activeRecord.affected_resource_cost)})`
                      : ""}
                  </div>
                </div>

                <div>
                  <div className="mb-1 font-semibold text-slate-200">Why Flagged</div>
                  <p className="leading-relaxed text-slate-300">{activeRecord.explanation}</p>
                </div>

                <div>
                  <div className="mb-1 font-semibold text-slate-200">Suggested Investigation</div>
                  <ul className="list-disc space-y-1 pl-4 text-slate-300">
                    {(activeRecord.suggested_investigation || []).map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </Panel>
          )}
        </div>
      </div>
    </div>
  );
}
