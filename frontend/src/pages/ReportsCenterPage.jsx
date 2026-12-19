import React from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { api } from "../services/api";
import { KpiCard, Panel, formatUsd } from "../components/UiCards";

export default function ReportsCenterPage({ dataset, reportPreview }) {
  if (!reportPreview) return null;

  const ov = reportPreview.expenditure_summary || {};
  const providers = reportPreview.provider_analysis || [];
  const services = reportPreview.top_services || [];
  const anomalies = reportPreview.anomaly_findings?.flagged_days || [];
  const recs = reportPreview.optimization_recommendations || [];

  return (
    <div className="space-y-6">
      <Panel
        title="Analytical Reports & Insights Export Center"
        subtitle={`Generated live from DuckDB, Data Quality, Isolation Forest, Linear Regression, and Recommendations for '${dataset}'`}
        rightSlot={
          <div className="flex flex-wrap gap-2">
            <a
              href={api.exportReportUrl(dataset, "json")}
              download
              className="flex items-center gap-1.5 rounded-lg bg-teal-500 px-3 py-2 text-xs font-semibold text-navy-950 hover:bg-teal-400"
            >
              <Download className="h-3.5 w-3.5" />
              Download JSON
            </a>
            <a
              href={api.exportReportUrl(dataset, "markdown")}
              download
              className="flex items-center gap-1.5 rounded-lg border border-blue-500/40 bg-blue-500/15 px-3 py-2 text-xs font-medium text-blue-300 hover:bg-blue-500/25"
            >
              <FileText className="h-3.5 w-3.5" />
              Download Markdown
            </a>
            <a
              href={api.exportReportUrl(dataset, "csv")}
              download
              className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs font-medium text-slate-200 hover:border-teal-500/50"
            >
              <FileSpreadsheet className="h-3.5 w-3.5 text-teal-400" />
              Download CSV
            </a>
          </div>
        }
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            title="Report Scope Spend"
            value={formatUsd(ov.total_billed_cost)}
            subtitle={`${ov.start_date} to ${ov.end_date}`}
          />
          <KpiCard
            title="Providers & Services"
            value={`${providers.length} / ${ov.service_count || 0}`}
            subtitle={`${(ov.total_line_items || 0).toLocaleString()} billing line items`}
            badgeTone="blue"
          />
          <KpiCard
            title="Flagged Anomaly Days"
            value={anomalies.length}
            subtitle="Included with plain-English explanations"
            badgeTone="amber"
          />
          <KpiCard
            title="Recommendations"
            value={recs.length}
            subtitle="Rule-based optimization findings"
          />
        </div>
      </Panel>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Panel title="Provider Summary Preview" subtitle="Included in downloaded report">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="py-2 pr-3">Provider</th>
                <th className="py-2 pr-3 text-right">Line Items</th>
                <th className="py-2 pr-3 text-right">BilledCost</th>
                <th className="py-2 text-right">EffectiveCost</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {providers.map((p) => (
                <tr key={p.provider_name}>
                  <td className="py-2 pr-3 font-medium text-white">{p.provider_name}</td>
                  <td className="py-2 pr-3 text-right text-slate-300">
                    {Number(p.line_items).toLocaleString()}
                  </td>
                  <td className="py-2 pr-3 text-right text-teal-300">
                    {formatUsd(p.billed_cost, 4)}
                  </td>
                  <td className="py-2 text-right text-blue-300">
                    {formatUsd(p.effective_cost, 4)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="Top Services Summary Preview" subtitle="Top 10 billed services included">
          <div className="max-h-64 overflow-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 uppercase text-slate-400">
                  <th className="py-2 pr-3">Service</th>
                  <th className="py-2 pr-3">Provider</th>
                  <th className="py-2 text-right">BilledCost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {services.slice(0, 10).map((s, idx) => (
                  <tr key={`${s.service_name}-${idx}`}>
                    <td className="py-2 pr-3 text-white">{s.service_name}</td>
                    <td className="py-2 pr-3 text-slate-400">{s.provider_name}</td>
                    <td className="py-2 text-right text-teal-300">{formatUsd(s.billed_cost, 4)}</td>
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
