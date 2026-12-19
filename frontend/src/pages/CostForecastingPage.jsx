import React, { useState } from "react";
import PlotlyChart from "../components/PlotlyChart";
import { KpiCard, Panel, formatUsd } from "../components/UiCards";

const FEATURE_LABELS = {
  day_index: "Chronological Day Index (trend slope)",
  day_of_week: "Day of Week (0=Sun..6=Sat)",
  lag_1_cost: "Previous-Day Expenditure (lag_1)",
  rolling_7d_avg_cost: "Prior 7-Day Rolling Mean",
};

export default function CostForecastingPage({ forecastData }) {
  const [seriesMode, setSeriesMode] = useState("net");
  if (!forecastData) return null;

  const block =
    seriesMode === "gross"
      ? forecastData.companion_gross_usage
      : forecastData.primary_net_billed;
  const ev = block?.evaluation || {};
  const lr = ev.linear_regression || {};
  const base = ev.historical_average_baseline || {};
  const avp = block?.actual_vs_predicted || [];
  const fwd = block?.forward_7d_projection || [];
  const coefs = block?.coefficients || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setSeriesMode("net")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              seriesMode === "net"
                ? "bg-teal-500 text-navy-950"
                : "border border-slate-700 bg-navy-900 text-slate-300"
            }`}
          >
            Net Billed Cost (Primary)
          </button>
          <button
            type="button"
            onClick={() => setSeriesMode("gross")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              seriesMode === "gross"
                ? "bg-teal-500 text-navy-950"
                : "border border-slate-700 bg-navy-900 text-slate-300"
            }`}
          >
            Gross Positive Usage Cost (Companion)
          </button>
        </div>
        <span className="text-xs text-slate-400">
          Train: {block?.train_window} · Test: {block?.test_window}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          title="Linear Regression MAE"
          value={formatUsd(lr.mae, 4)}
          subtitle={`Baseline MAE: ${formatUsd(base.mae, 4)}`}
          badge={ev.lr_outperforms_baseline_mae ? "Beats Baseline" : "Baseline Better"}
          badgeTone={ev.lr_outperforms_baseline_mae ? "teal" : "amber"}
        />
        <KpiCard
          title="Linear Regression RMSE"
          value={formatUsd(lr.rmse, 4)}
          subtitle={`Baseline RMSE: ${formatUsd(base.rmse, 4)}`}
          badge={ev.lr_outperforms_baseline_rmse ? "Beats Baseline" : "Baseline Better"}
          badgeTone={ev.lr_outperforms_baseline_rmse ? "teal" : "amber"}
        />
        <KpiCard
          title="Linear Regression MAPE"
          value={lr.mape_pct !== null && lr.mape_pct !== undefined ? `${lr.mape_pct}%` : "N/A"}
          subtitle={
            lr.mape_pct === null
              ? "Omitted: negative/zero net daily actuals"
              : `Baseline MAPE: ${base.mape_pct ?? "N/A"}%`
          }
          badge={lr.mape_pct === null ? "Guarded" : "Evaluated"}
          badgeTone="slate"
        />
        <KpiCard
          title="7-Day Forward Projection"
          value={formatUsd(block?.expected_7d_total)}
          subtitle="Exploratory recursive linear estimate"
          badge="30d Unsupported"
          badgeTone="amber"
        />
      </div>

      <Panel
        title="Chronological Actual vs Predicted Expenditure & 7-Day Projection"
        subtitle={ev.evaluation_summary}
      >
        <PlotlyChart
          height={360}
          data={[
            {
              x: avp.map((r) => r.charge_date),
              y: avp.map((r) => r.actual),
              type: "scatter",
              mode: "lines+markers",
              name: "Actual Spend",
              line: { color: "#e2e8f0", width: 2 },
            },
            {
              x: avp.map((r) => r.charge_date),
              y: avp.map((r) => r.predicted_lr),
              type: "scatter",
              mode: "lines",
              name: "Linear Regression (Holdout Eval)",
              line: { color: "#14b8a6", width: 2 },
            },
            {
              x: avp.map((r) => r.charge_date),
              y: avp.map((r) => r.predicted_baseline),
              type: "scatter",
              mode: "lines",
              name: "Historical Average Baseline",
              line: { color: "#94a3b8", width: 1.5, dash: "dot" },
            },
            {
              x: fwd.map((r) => r.charge_date),
              y: fwd.map((r) => r.predicted_cost),
              type: "scatter",
              mode: "lines+markers",
              name: "7-Day Projection",
              line: { color: "#f59e0b", width: 2.5, dash: "dash" },
            },
          ]}
          layout={{ yaxis: { title: "USD" } }}
        />
      </Panel>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Panel
          title="Linear Regression Feature Weights (Explainability)"
          subtitle="OLS coefficients learned strictly on the training split"
        >
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="py-2 pr-3">Model Input Feature</th>
                <th className="py-2 text-right">Weight / Coefficient</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              <tr className="hover:bg-navy-800/40">
                <td className="py-2 pr-3 font-medium text-white">Intercept (Base Constant)</td>
                <td className="py-2 text-right font-mono text-teal-300">{coefs.intercept}</td>
              </tr>
              {Object.entries(FEATURE_LABELS).map(([k, label]) => (
                <tr key={k} className="hover:bg-navy-800/40">
                  <td className="py-2 pr-3 text-slate-300">{label}</td>
                  <td className="py-2 text-right font-mono text-blue-300">
                    {coefs[k] !== undefined ? coefs[k] : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <strong>30-Day Forecast ({forecastData.thirty_day_forecast?.status}):</strong>{" "}
            {forecastData.thirty_day_forecast?.reason}
          </div>
        </Panel>

        <Panel
          title="7-Day Exploratory Projection Table"
          subtitle="Uncertainty bounds shown using out-of-sample test RMSE"
        >
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="py-2 pr-3">Projected Date</th>
                <th className="py-2 pr-3 text-right">Predicted Cost</th>
                <th className="py-2 text-right">± Test RMSE Range</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {fwd.map((row) => (
                <tr key={row.charge_date} className="hover:bg-navy-800/40">
                  <td className="py-2 pr-3 font-mono text-white">{row.charge_date}</td>
                  <td className="py-2 pr-3 text-right font-semibold text-teal-300">
                    {formatUsd(row.predicted_cost)}
                  </td>
                  <td className="py-2 text-right text-slate-400">
                    {formatUsd(row.lower_bound_rmse)} to {formatUsd(row.upper_bound_rmse)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-3 space-y-1 text-xs text-slate-400">
            {(forecastData.limitations || []).map((lim, i) => (
              <p key={i}>• {lim}</p>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
