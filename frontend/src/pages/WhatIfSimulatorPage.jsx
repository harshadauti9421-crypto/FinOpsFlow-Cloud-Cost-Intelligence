import React, { useEffect, useState } from "react";
import PlotlyChart from "../components/PlotlyChart";
import { api } from "../services/api";
import { KpiCard, Panel, formatUsd } from "../components/UiCards";

export default function WhatIfSimulatorPage({
  dataset,
  simulatorOptions,
  presetTarget,
}) {
  const [targetType, setTargetType] = useState(presetTarget?.target_type || "service");
  const [targetName, setTargetName] = useState(presetTarget?.target_name || "");
  const [reductionPct, setReductionPct] = useState(20);
  const [costBasis, setCostBasis] = useState("billed_cost");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState("");

  const optionsList =
    targetType === "service"
      ? simulatorOptions?.services || []
      : simulatorOptions?.resources || [];

  useEffect(() => {
    if (presetTarget?.target_type) {
      setTargetType(presetTarget.target_type);
      setTargetName(presetTarget.target_name || "");
    }
  }, [presetTarget]);

  useEffect(() => {
    if (optionsList.length > 0 && !optionsList.some((o) => o.target_name === targetName)) {
      setTargetName(optionsList[0].target_name);
    }
  }, [targetType, optionsList, targetName]);

  const handleSimulate = async (e) => {
    e?.preventDefault();
    if (!targetName) return;
    setBusy(true);
    setErrMsg("");
    try {
      const res = await api.runWhatIf({
        dataset,
        target_type: targetType,
        target_name: targetName,
        reduction_pct: Number(reductionPct),
        cost_basis: costBasis,
      });
      setResult(res);
    } catch (err) {
      setErrMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (targetName) {
      handleSimulate();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dataset, targetName, targetType, costBasis]);

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
        <strong>Hypothetical Scenario Simulator:</strong> Calculations below model hypothetical
        percentage cost reductions on real DuckDB totals. Original billing records are{" "}
        <strong>never modified</strong> and modeled savings are not guaranteed.
      </div>

      <Panel
        title="Configure What-If Cost Reduction Scenario"
        subtitle="Select a genuine service or attributed resource from the active dataset"
      >
        <form onSubmit={handleSimulate} className="grid grid-cols-1 gap-4 md:grid-cols-5">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Target Level</label>
            <select
              value={targetType}
              onChange={(e) => setTargetType(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            >
              <option value="service">Cloud Service</option>
              <option value="resource">Individual Resource</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="mb-1 block text-xs text-slate-400">
              Select {targetType === "service" ? "Service" : "Resource"}
            </label>
            <select
              value={targetName}
              onChange={(e) => setTargetName(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            >
              {optionsList.map((o) => (
                <option key={`${o.provider_name}-${o.target_name}`} value={o.target_name}>
                  {o.target_name} ({formatUsd(o[costBasis], 2)})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Cost Basis</label>
            <select
              value={costBasis}
              onChange={(e) => setCostBasis(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            >
              <option value="billed_cost">BilledCost</option>
              <option value="effective_cost">EffectiveCost</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">
              Hypothetical Reduction: <span className="font-semibold text-teal-300">{reductionPct}%</span>
            </label>
            <div className="flex items-center gap-2">
              <input
                type="range"
                min="0"
                max="100"
                step="1"
                value={reductionPct}
                onChange={(e) => setReductionPct(Number(e.target.value))}
                className="w-full accent-teal-400"
              />
              <button
                type="submit"
                disabled={busy}
                className="shrink-0 rounded-lg bg-teal-500 px-3 py-2 text-xs font-semibold text-navy-950 hover:bg-teal-400"
              >
                Apply
              </button>
            </div>
          </div>
        </form>
        {errMsg && <p className="mt-3 text-sm text-rose-400">{errMsg}</p>}
      </Panel>

      {result && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              title="Original Expenditure"
              value={formatUsd(result.original_expenditure, 4)}
              subtitle={`Target (${result.target_type}): ${result.target_name}`}
              badge="Actual"
              badgeTone="blue"
            />
            <KpiCard
              title="Hypothetical Reduced Cost"
              value={formatUsd(result.hypothetical_reduced_expenditure, 4)}
              subtitle={`After hypothetical -${result.reduction_pct}% reduction`}
              badge="Hypothetical"
              badgeTone="amber"
            />
            <KpiCard
              title="Estimated Difference"
              value={formatUsd(result.estimated_difference, 4)}
              subtitle={`Target Change: ${result.target_percentage_change}%`}
              badge="Scenario Delta"
            />
            <KpiCard
              title="Total Scope Impact"
              value={`${result.total_scope_percentage_change}%`}
              subtitle={`Total Spend: ${formatUsd(result.original_total_scope_expenditure)} → ${formatUsd(result.hypothetical_total_scope_expenditure)}`}
              badge={result.cost_basis}
              badgeTone="slate"
            />
          </div>

          <Panel
            title="Hypothetical Before vs After Comparison"
            subtitle={result.disclaimer}
          >
            <PlotlyChart
              height={320}
              data={[
                {
                  x: ["Target Original", "Target Hypothetical", "Scope Original", "Scope Hypothetical"],
                  y: [
                    result.original_expenditure,
                    result.hypothetical_reduced_expenditure,
                    result.original_total_scope_expenditure,
                    result.hypothetical_total_scope_expenditure,
                  ],
                  type: "bar",
                  marker: {
                    color: ["#3b82f6", "#f59e0b", "#14b8a6", "#2dd4bf"],
                  },
                },
              ]}
              layout={{ showlegend: false, yaxis: { title: "USD" } }}
            />
          </Panel>
        </>
      )}
    </div>
  );
}
