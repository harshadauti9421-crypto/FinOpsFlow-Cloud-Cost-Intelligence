import React from "react";
import PlotlyChart from "../components/PlotlyChart";
import { Panel } from "../components/UiCards";

export default function DataQualityPage({ dataQualityData }) {
  if (!dataQualityData) return null;

  const datasets = Object.values(dataQualityData.datasets || {});
  const matrix = dataQualityData.compatibility_matrix || [];
  const bench = dataQualityData.sql_benchmarks?.benchmarks || {};
  const focusLat = bench.focus_sample_100k?.query_latencies_ms || {};
  const azLat = bench.azure_ea_demo?.query_latencies_ms || {};
  const queryKeys = Object.keys(focusLat);

  return (
    <div className="space-y-6">
      {/* Dataset Provenance & Integrity Table */}
      <Panel
        title="Dataset Provenance & Data Quality Summary"
        subtitle="Verified SHA-256 checksums, classification, duplicates, and ingestion timings (all raw files read-only)"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="py-2 pr-3">Dataset</th>
                <th className="py-2 pr-3">Publisher &amp; License</th>
                <th className="py-2 pr-3">Classification</th>
                <th className="py-2 pr-3 text-right">Rows</th>
                <th className="py-2 pr-3 text-right">Cols</th>
                <th className="py-2 pr-3 text-right">Full Dupes</th>
                <th className="py-2 pr-3 text-right">Load (s)</th>
                <th className="py-2 text-center">Valid</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {datasets.map((d) => (
                <tr key={d.provenance.dataset_key} className="hover:bg-navy-800/40">
                  <td className="py-2 pr-3 font-mono text-teal-300">{d.provenance.dataset_key}</td>
                  <td className="py-2 pr-3 text-slate-300">
                    {d.provenance.publisher} ({d.provenance.license})
                  </td>
                  <td className="py-2 pr-3 text-slate-300">{d.provenance.classification}</td>
                  <td className="py-2 pr-3 text-right text-white">
                    {Number(d.shape.row_count).toLocaleString()}
                  </td>
                  <td className="py-2 pr-3 text-right text-slate-300">{d.shape.column_count}</td>
                  <td className="py-2 pr-3 text-right text-slate-300">
                    {d.integrity.full_row_duplicates}
                  </td>
                  <td className="py-2 pr-3 text-right text-slate-300">
                    {d.performance.ingestion_seconds}
                  </td>
                  <td className="py-2 text-center">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        d.integrity.validation_passed
                          ? "bg-teal-500/15 text-teal-300"
                          : "bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {d.integrity.validation_passed ? "PASS" : "FAIL"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      {/* Dataset-to-Feature Compatibility Matrix */}
      <Panel
        title="Dataset-to-Feature Compatibility Matrix"
        subtitle="Empirical feature feasibility verified before modeling"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 uppercase text-slate-400">
                <th className="py-2 pr-3">Feature</th>
                <th className="py-2 pr-3">Required Columns</th>
                <th className="py-2 pr-3">Available Columns</th>
                <th className="py-2">Feasibility</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {matrix.map((row) => (
                <tr key={row.feature} className="hover:bg-navy-800/40">
                  <td className="py-2.5 pr-3 font-medium text-white">{row.feature}</td>
                  <td className="py-2.5 pr-3 text-slate-300">{row.required_columns}</td>
                  <td className="py-2.5 pr-3 text-slate-400">{row.available_columns}</td>
                  <td className="py-2.5 font-semibold text-teal-300">{row.feasibility}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      {/* Measured DuckDB SQL Benchmark */}
      <Panel
        title="Measured DuckDB SQL Query Latency Benchmark (ms)"
        subtitle={`dbt run: ${dataQualityData.sql_benchmarks?.dbt?.dbt_run_seconds}s | dbt test: ${dataQualityData.sql_benchmarks?.dbt?.dbt_test_seconds}s`}
      >
        <PlotlyChart
          height={320}
          data={[
            {
              x: queryKeys,
              y: queryKeys.map((k) => focusLat[k]),
              type: "bar",
              name: "focus_sample_100k (ms)",
              marker: { color: "#14b8a6" },
            },
            {
              x: queryKeys,
              y: queryKeys.map((k) => azLat[k]),
              type: "bar",
              name: "azure_ea_demo (ms)",
              marker: { color: "#3b82f6" },
            },
          ]}
          layout={{ barmode: "group", yaxis: { title: "Milliseconds (ms)" } }}
        />
      </Panel>
    </div>
  );
}
