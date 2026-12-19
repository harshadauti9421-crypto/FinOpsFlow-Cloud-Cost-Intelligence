import React, { useMemo } from "react";
import PlotlyChart from "../components/PlotlyChart";
import { EmptyState, Panel, formatUsd } from "../components/UiCards";

export default function CostExplorerPage({
  cloudSpendData,
  overviewData,
  filters,
  onFilterChange,
  filterLoading,
}) {
  if (!cloudSpendData) return null;

  const services = cloudSpendData.by_service || [];
  const resources = cloudSpendData.by_resource || [];
  const regions = cloudSpendData.by_region || [];
  const envs = cloudSpendData.by_environment || [];
  const bus = cloudSpendData.by_business_unit || [];
  const chargeCats = cloudSpendData.by_charge_category || [];

  const availableProviders = overviewData?.available_filters?.providers || [];
  const availableEnvs = overviewData?.available_filters?.environments || [];

  const hasRealEnvTags = envs.some((e) => e.environment && e.environment !== "Untagged");
  const sankeyData = useMemo(() => {
    if (!hasRealEnvTags || services.length === 0) return null;
    const topSvcs = services.filter((s) => Number(s.billed_cost) > 0).slice(0, 8);
    if (topSvcs.length === 0) return null;

    const nodes = [];
    const nodeIndex = new Map();
    const addNode = (label) => {
      if (!nodeIndex.has(label)) {
        nodeIndex.set(label, nodes.length);
        nodes.push(label);
      }
      return nodeIndex.get(label);
    };

    const links = { source: [], target: [], value: [] };
    topSvcs.forEach((s) => {
      const pIdx = addNode(`Provider: ${s.provider_name}`);
      const sIdx = addNode(s.service_name);
      links.source.push(pIdx);
      links.target.push(sIdx);
      links.value.push(Number(s.billed_cost));
    });
    return { nodes, links };
  }, [hasRealEnvTags, services]);

  const noData = services.length === 0 && resources.length === 0;

  return (
    <div className="space-y-6">
      <Panel
        title="Interactive Cost Explorer Filters"
        subtitle="All charts and tables below filter consistently via DuckDB mart_cloud_spend"
        rightSlot={
          filterLoading && (
            <span className="rounded-full bg-teal-500/15 px-3 py-1 text-xs font-medium text-teal-300">
              Updating...
            </span>
          )
        }
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Cloud Provider</label>
            <select
              value={filters.provider}
              onChange={(e) => onFilterChange({ ...filters, provider: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            >
              <option value="">All Providers</option>
              {availableProviders.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Environment Tag</label>
            <select
              value={filters.environment}
              onChange={(e) => onFilterChange({ ...filters, environment: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            >
              <option value="">All Environments</option>
              {availableEnvs.map((env) => (
                <option key={env} value={env}>
                  {env}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Start Date</label>
            <input
              type="date"
              value={filters.date_from}
              onChange={(e) => onFilterChange({ ...filters, date_from: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">End Date</label>
            <input
              type="date"
              value={filters.date_to}
              onChange={(e) => onFilterChange({ ...filters, date_to: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={() =>
                onFilterChange({ provider: "", environment: "", date_from: "", date_to: "" })
              }
              className="w-full rounded-lg border border-teal-500/40 bg-teal-500/15 px-3 py-2 text-sm font-medium text-teal-300 hover:bg-teal-500/25"
            >
              Reset Filters
            </button>
          </div>
        </div>
      </Panel>

      {noData ? (
        <EmptyState
          title="No matching billing records for these filters"
          message="Try clearing the Environment, Provider, or Date Range filters to see expenditure."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Panel title="Top Services by Billed Expenditure" subtitle="Grouped by ServiceName & ProviderName">
              <PlotlyChart
                height={360}
                data={[
                  {
                    y: services.slice(0, 12).map((s) => s.service_name).reverse(),
                    x: services.slice(0, 12).map((s) => s.billed_cost).reverse(),
                    type: "bar",
                    orientation: "h",
                    marker: { color: "#14b8a6" },
                    name: "BilledCost",
                  },
                ]}
                layout={{ margin: { l: 190, r: 20, t: 20, b: 40 }, xaxis: { title: "USD" } }}
              />
            </Panel>

            <Panel title="Top Regions by Expenditure" subtitle="Grouped by RegionName & ProviderName">
              <PlotlyChart
                height={360}
                data={[
                  {
                    y: regions.slice(0, 12).map((r) => `${r.region_name} (${r.provider_name})`).reverse(),
                    x: regions.slice(0, 12).map((r) => r.billed_cost).reverse(),
                    type: "bar",
                    orientation: "h",
                    marker: { color: "#3b82f6" },
                    name: "BilledCost",
                  },
                ]}
                layout={{ margin: { l: 190, r: 20, t: 20, b: 40 }, xaxis: { title: "USD" } }}
              />
            </Panel>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Panel
              title="Environment & Charge Category Allocation"
              subtitle="Extracted strictly from genuine Tags JSON (Untagged preserved separately)"
            >
              <PlotlyChart
                height={290}
                data={[
                  {
                    x: envs.slice(0, 8).map((e) => e.environment),
                    y: envs.slice(0, 8).map((e) => e.billed_cost),
                    type: "bar",
                    name: "Environment BilledCost",
                    marker: { color: "#2dd4bf" },
                  },
                ]}
                layout={{ yaxis: { title: "USD" } }}
              />
              <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-300">
                {chargeCats.map((c) => (
                  <span
                    key={c.charge_category}
                    className="rounded-md border border-slate-800 bg-navy-950 px-2.5 py-1"
                  >
                    {c.charge_category}: {formatUsd(c.billed_cost)}
                  </span>
                ))}
              </div>
              <div className="mt-2 text-xs text-slate-400">
                Top Business Units:{" "}
                {bus
                  .slice(0, 5)
                  .map((b) => `${b.business_unit} (${formatUsd(b.billed_cost)})`)
                  .join(" · ")}
              </div>
            </Panel>

            <Panel
              title="Provider to Service Cost Allocation Flow"
              subtitle="Sankey rendered only when underlying positive allocation tags support it"
            >
              {sankeyData ? (
                <PlotlyChart
                  height={330}
                  data={[
                    {
                      type: "sankey",
                      orientation: "h",
                      node: {
                        pad: 14,
                        thickness: 18,
                        line: { color: "#0f172a", width: 0.5 },
                        label: sankeyData.nodes,
                        color: "#14b8a6",
                      },
                      link: {
                        source: sankeyData.links.source,
                        target: sankeyData.links.target,
                        value: sankeyData.links.value,
                        color: "rgba(59, 130, 246, 0.35)",
                      },
                    },
                  ]}
                  layout={{ margin: { t: 10, b: 10, l: 10, r: 10 } }}
                />
              ) : (
                <EmptyState
                  title="Sankey allocation flow unavailable for current filter"
                  message="Requires positive spend across tagged environment rows."
                />
              )}
            </Panel>
          </div>

          <Panel
            title="Top Attributed Cloud Resources"
            subtitle="Filtered by active provider and environment tags; unattributed rows excluded"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 uppercase text-slate-400">
                    <th className="py-2 pr-3">Resource ID</th>
                    <th className="py-2 pr-3">Provider</th>
                    <th className="py-2 pr-3">Service</th>
                    <th className="py-2 pr-3">Env</th>
                    <th className="py-2 pr-3 text-right">Billed Cost</th>
                    <th className="py-2 text-right">Effective Cost</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {resources.slice(0, 12).map((r) => (
                    <tr key={r.resource_id} className="hover:bg-navy-800/40">
                      <td className="max-w-xs truncate py-2 pr-3 font-mono text-slate-200" title={r.resource_id}>
                        {r.resource_id}
                      </td>
                      <td className="py-2 pr-3 text-slate-300">{r.provider_name}</td>
                      <td className="py-2 pr-3 text-slate-300">{r.service_name}</td>
                      <td className="py-2 pr-3 text-slate-400">{r.environment}</td>
                      <td className="py-2 pr-3 text-right font-medium text-teal-300">
                        {formatUsd(r.billed_cost, 4)}
                      </td>
                      <td className="py-2 text-right text-blue-300">{formatUsd(r.effective_cost, 4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}
