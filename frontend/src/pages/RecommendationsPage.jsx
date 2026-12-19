import React, { useMemo, useState } from "react";
import { SlidersHorizontal } from "lucide-react";
import { KpiCard, Panel, formatUsd } from "../components/UiCards";

export default function RecommendationsPage({ recommendationsData, onSimulateRecommendation }) {
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  if (!recommendationsData) return null;

  const recs = recommendationsData.recommendations || [];
  const unavail = recommendationsData.unavailable_rule_categories || [];
  const categories = ["ALL", ...Array.from(new Set(recs.map((r) => r.category)))];

  const visibleRecs = useMemo(() => {
    if (categoryFilter === "ALL") return recs;
    return recs.filter((r) => r.category === categoryFilter);
  }, [categoryFilter, recs]);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard
          title="Cost Optimization Findings"
          value={recommendationsData.recommendation_count}
          subtitle="Transparent rule-based insights from DuckDB & Isolation Forest"
        />
        <KpiCard
          title="Guaranteed Savings Claims"
          value="Not Fabricated"
          subtitle="Runtime CPU/RAM utilization unavailable in billing exports"
          badge="Honest Guard"
          badgeTone="amber"
        />
        <KpiCard
          title="Unavailable Categories"
          value={unavail.length}
          subtitle={unavail[0]?.category || "None"}
          badgeTone="slate"
          badge="Telemetry Needed"
        />
      </div>

      <div className="flex flex-wrap gap-2">
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            onClick={() => setCategoryFilter(cat)}
            className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${
              categoryFilter === cat
                ? "bg-teal-500 text-navy-950"
                : "border border-slate-700 bg-navy-900 text-slate-300 hover:border-teal-500/40"
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      <div className="space-y-4">
        {visibleRecs.map((rec) => {
          const canSimulateService = rec.id.startsWith("REC-SVC-SPIKE-") && rec.affected_resource_or_service.includes("/");
          const canSimulateRes = rec.id.startsWith("REC-HIGH-RES-");
          const simTarget = canSimulateService
            ? {
                target_type: "service",
                target_name: rec.affected_resource_or_service.split(" / ").slice(1).join(" / "),
              }
            : canSimulateRes
            ? { target_type: "resource", target_name: rec.affected_resource_or_service }
            : null;

          return (
            <Panel
              key={rec.id}
              title={`${rec.id} — ${rec.category}`}
              subtitle={`Affected: ${rec.affected_resource_or_service}`}
              rightSlot={
                <div className="flex items-center gap-2">
                  <span className="rounded-full border border-teal-500/30 bg-teal-500/15 px-3 py-1 text-xs font-medium text-teal-300">
                    Spend: {formatUsd(rec.current_expenditure)}
                  </span>
                  {simTarget && onSimulateRecommendation && (
                    <button
                      type="button"
                      onClick={() => onSimulateRecommendation(simTarget)}
                      className="flex items-center gap-1 rounded-lg border border-blue-500/40 bg-blue-500/15 px-2.5 py-1 text-xs font-medium text-blue-300 hover:bg-blue-500/25"
                    >
                      <SlidersHorizontal className="h-3.5 w-3.5" />
                      Simulate What-If
                    </button>
                  )}
                </div>
              }
            >
              <div className="space-y-2 text-sm">
                <p className="font-medium text-white">{rec.problem_identified}</p>
                <p className="text-xs text-slate-300">
                  <strong className="text-slate-200">Suggested Action:</strong>{" "}
                  {rec.recommended_action}
                </p>
                <div className="grid grid-cols-1 gap-2 pt-2 text-xs text-slate-400 md:grid-cols-3">
                  <div>
                    <strong className="text-slate-300">Evidence:</strong> {rec.supporting_evidence}
                  </div>
                  <div>
                    <strong className="text-slate-300">Methodology:</strong>{" "}
                    {rec.calculation_methodology}
                  </div>
                  <div>
                    <strong className="text-slate-300">Confidence:</strong> {rec.confidence_level}
                  </div>
                </div>
              </div>
            </Panel>
          );
        })}
      </div>
    </div>
  );
}
