import React, { useState } from "react";
import { Download, FileCheck2, UploadCloud } from "lucide-react";
import { api } from "../services/api";
import { KpiCard, Panel, formatUsd } from "../components/UiCards";

export default function FocusStandardizationPage({ focusData }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const [normalizeResult, setNormalizeResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState("");

  if (!focusData) return null;
  const val = focusData.schema_validation || {};
  const mapRep = focusData.mapping_report || {};
  const inv = focusData.invalid_records || {};
  const recon = mapRep.cost_reconciliation || {};
  const rules = mapRep.rules_applied || [];

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) return;
    setBusy(true);
    setErrMsg("");
    setNormalizeResult(null);
    try {
      const res = await api.uploadBillingFile(selectedFile);
      setUploadResult(res);
    } catch (err) {
      setErrMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleNormalize = async () => {
    if (!uploadResult?.upload_id) return;
    setBusy(true);
    setErrMsg("");
    try {
      const res = await api.normalizeUpload(uploadResult.upload_id);
      setNormalizeResult(res);
    } catch (err) {
      setErrMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          title="Active Schema Standard"
          value={`FOCUS v${focusData.focus_version}`}
          subtitle={focusData.dataset_scope}
          badge={val.is_structurally_valid ? "Structurally Valid" : "Issues Found"}
        />
        <KpiCard
          title="Normalized Records"
          value={Number(val.row_count || 0).toLocaleString()}
          subtitle={`${val.column_count || 0} standardized columns (Snappy Parquet)`}
          badgeTone="blue"
        />
        <KpiCard
          title="Flagged Audit Rows"
          value={Number(inv.flagged_count || 0).toLocaleString()}
          subtitle="Preserved in Parquet (never dropped)"
          badgeTone="amber"
          badge="Audit Log"
        />
        <KpiCard
          title="Reconciled Billed Total"
          value={formatUsd(recon.billed_cost_sum ?? recon.mapped_billed_cost_sum, 4)}
          subtitle={`Effective: ${formatUsd(
            recon.effective_cost_sum ?? recon.mapped_effective_cost_sum,
            4
          )}`}
        />
      </div>

      {/* Interactive Data Management & Validation Center */}
      <Panel
        title="Data Upload, Profiling & FOCUS Compatibility Center"
        subtitle="Upload .csv or .csv.gz billing files — raw uploads are preserved read-only and profiled automatically"
      >
        <form onSubmit={handleUpload} className="flex flex-wrap items-center gap-3">
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-300 hover:border-teal-500/50">
            <UploadCloud className="h-4 w-4 text-teal-400" />
            <span>{selectedFile ? selectedFile.name : "Choose .csv or .csv.gz file..."}</span>
            <input
              type="file"
              accept=".csv,.gz"
              onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              className="hidden"
            />
          </label>
          <button
            type="submit"
            disabled={!selectedFile || busy}
            className="rounded-lg bg-teal-500 px-4 py-2 text-sm font-semibold text-navy-950 hover:bg-teal-400 disabled:opacity-50"
          >
            {busy ? "Validating..." : "Upload & Profile File"}
          </button>
          {uploadResult?.is_valid && (
            <button
              type="button"
              onClick={handleNormalize}
              disabled={busy}
              className="flex items-center gap-1.5 rounded-lg border border-blue-500/50 bg-blue-500/15 px-4 py-2 text-sm font-medium text-blue-300 hover:bg-blue-500/25"
            >
              <FileCheck2 className="h-4 w-4" />
              Normalize to Parquet
            </button>
          )}
          {uploadResult?.upload_id && (
            <div className="ml-auto flex gap-2">
              <a
                href={api.uploadReportUrl(uploadResult.upload_id, "json")}
                download
                className="flex items-center gap-1 rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs font-medium text-slate-200 hover:border-teal-500/50"
              >
                <Download className="h-3.5 w-3.5 text-teal-400" />
                Report (.json)
              </a>
              <a
                href={api.uploadReportUrl(uploadResult.upload_id, "markdown")}
                download
                className="flex items-center gap-1 rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs font-medium text-slate-200 hover:border-teal-500/50"
              >
                <Download className="h-3.5 w-3.5 text-teal-400" />
                Report (.md)
              </a>
            </div>
          )}
        </form>

        {errMsg && (
          <div className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">
            Upload Error: {errMsg}
          </div>
        )}

        {uploadResult && (
          <div className="mt-5 space-y-4">
            {/* Upload Summary Metrics */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <div className="text-slate-400">Status</div>
                <div className="mt-1 font-semibold text-teal-300">
                  {uploadResult.processing_status}
                </div>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <div className="text-slate-400">Detected Schema</div>
                <div className="mt-1 font-semibold text-white">{uploadResult.detected_format}</div>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <div className="text-slate-400">Shape</div>
                <div className="mt-1 font-semibold text-white">
                  {uploadResult.row_count.toLocaleString()} × {uploadResult.column_count}
                </div>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <div className="text-slate-400">Full-Row Dupes</div>
                <div className="mt-1 font-semibold text-white">
                  {uploadResult.full_row_duplicates}
                </div>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <div className="text-slate-400">PK Duplicates</div>
                <div className="mt-1 font-semibold text-white">
                  {uploadResult.primary_key_duplicates ?? "N/A"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <div className="text-slate-400">FOCUS 1.0 Compatible</div>
                <div className="mt-1 font-semibold text-teal-300">
                  {uploadResult.focus_compatibility?.is_directly_focus_compatible ? "Yes" : "No"}
                </div>
              </div>
            </div>

            {/* Column Data Types & Missing Values Table */}
            <div className="max-h-64 overflow-auto rounded-lg border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-navy-950 uppercase text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Column Name</th>
                    <th className="px-3 py-2">Detected Type</th>
                    <th className="px-3 py-2 text-right">Missing Count</th>
                    <th className="px-3 py-2 text-right">Missing %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {uploadResult.columns.map((col) => {
                    const miss = uploadResult.missing_values?.[col] ?? 0;
                    const pct = uploadResult.missing_percentages?.[col] ?? 0;
                    return (
                      <tr key={col} className="hover:bg-navy-800/40">
                        <td className="px-3 py-1.5 font-mono text-slate-200">{col}</td>
                        <td className="px-3 py-1.5 text-slate-400">
                          {uploadResult.dtypes?.[col] || "unknown"}
                        </td>
                        <td className="px-3 py-1.5 text-right text-slate-200">
                          {miss.toLocaleString()}
                        </td>
                        <td
                          className={`px-3 py-1.5 text-right font-medium ${
                            pct > 50 ? "text-amber-300" : "text-teal-300"
                          }`}
                        >
                          {pct}%
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {normalizeResult && (
          <div className="mt-4 rounded-lg border border-teal-500/40 bg-teal-500/10 p-4 text-xs text-teal-200">
            <div className="font-semibold text-white">
              Normalization Complete → {normalizeResult.artifact_name}
            </div>
            <p className="mt-1">
              Rows: {normalizeResult.row_count.toLocaleString()} | Columns:{" "}
              {normalizeResult.column_count} | Structural Valid:{" "}
              {String(normalizeResult.is_structurally_valid)} | Flagged Audit Rows:{" "}
              {normalizeResult.flagged_invalid_rows} | Billed Sum:{" "}
              {formatUsd(normalizeResult.cost_reconciliation?.billed_cost_sum, 4)}
            </p>
          </div>
        )}
      </Panel>

      {/* Azure EA Ground Truth Reconciliation banner if present */}
      {recon.official_billed_cost_sum !== undefined && (
        <Panel
          title="Azure EA Ground-Truth Reconciliation vs Official Microsoft FOCUS 1.0 Export"
          subtitle="Mathematical comparison of mapped native EA Actual+Amortized against EA-Cost-FOCUS_1.0.csv"
        >
          <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
            <div>
              <div className="text-xs text-slate-400">Mapped Rows / Official</div>
              <div className="font-semibold text-white">
                {recon.mapped_row_count?.toLocaleString()} /{" "}
                {recon.official_microsoft_focus_row_count?.toLocaleString()}
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400">BilledCost Diff</div>
              <div className="font-semibold text-teal-300">
                {formatUsd(recon.billed_cost_diff, 4)}
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400">EffectiveCost Diff</div>
              <div className="font-semibold text-teal-300">
                {formatUsd(recon.effective_cost_diff, 4)}
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Mapped ContractedCost</div>
              <div className="font-semibold text-blue-300">
                {formatUsd(recon.mapped_contracted_cost_sum, 4)}
              </div>
            </div>
          </div>
        </Panel>
      )}

      {/* Mapping Rules + Invalid Records */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Panel title="Applied FOCUS 1.0 Transformation Rules" subtitle="Documented field & cost mappings">
          <div className="space-y-2.5 text-xs">
            {rules.map((r, i) => (
              <div key={i} className="rounded-lg border border-slate-800 bg-navy-950/70 p-3">
                <div className="font-semibold text-teal-300">
                  {r.source_column} → {r.target_column}
                </div>
                <p className="mt-1 text-slate-300">{r.rule}</p>
              </div>
            ))}
          </div>
        </Panel>

        <Panel
          title="Flagged Audit Records Summary"
          subtitle="Breakdown of flagged rows preserved in Parquet"
        >
          <div className="space-y-3">
            {Object.entries(inv.reason_counts || {}).map(([reason, cnt]) => (
              <div
                key={reason}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-950/70 px-3 py-2 text-sm"
              >
                <span className="font-mono text-amber-300">{reason}</span>
                <span className="font-semibold text-white">{Number(cnt).toLocaleString()} rows</span>
              </div>
            ))}
            {(val.conformance_notes || []).map((note, idx) => (
              <p key={idx} className="text-xs text-slate-400">
                • {note}
              </p>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
