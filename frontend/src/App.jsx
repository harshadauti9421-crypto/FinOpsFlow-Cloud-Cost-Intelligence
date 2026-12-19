import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Database,
  FileCheck2,
  FileSpreadsheet,
  Lightbulb,
  Scale,
  SlidersHorizontal,
  TrendingUp,
} from "lucide-react";
import { api } from "./services/api";
import { SectionSkeleton } from "./components/UiCards";
import ExecutiveOverviewPage from "./pages/ExecutiveOverviewPage";
import CostExplorerPage from "./pages/CostExplorerPage";
import FocusStandardizationPage from "./pages/FocusStandardizationPage";
import UnitEconomicsPage from "./pages/UnitEconomicsPage";
import AnomalyDetectionPage from "./pages/AnomalyDetectionPage";
import CostForecastingPage from "./pages/CostForecastingPage";
import RecommendationsPage from "./pages/RecommendationsPage";
import WhatIfSimulatorPage from "./pages/WhatIfSimulatorPage";
import ReportsCenterPage from "./pages/ReportsCenterPage";
import DataQualityPage from "./pages/DataQualityPage";

const NAV_GROUPS = [
  {
    group: "Analytics",
    items: [
      { id: "overview", label: "Executive Overview", icon: BarChart3 },
      { id: "explorer", label: "Cloud Cost Explorer", icon: Activity },
      { id: "unit-economics", label: "Unit Economics", icon: Scale },
    ],
  },
  {
    group: "Intelligence & Simulation",
    items: [
      { id: "anomalies", label: "Anomaly Investigation", icon: AlertTriangle },
      { id: "forecast", label: "Cost Forecasting", icon: TrendingUp },
      { id: "recommendations", label: "Cost Optimization", icon: Lightbulb },
      { id: "simulator", label: "What-If Simulator", icon: SlidersHorizontal },
    ],
  },
  {
    group: "Governance & Reports",
    items: [
      { id: "focus", label: "Data & FOCUS Manager", icon: FileCheck2 },
      { id: "reports", label: "Reports & Insights", icon: FileSpreadsheet },
      { id: "quality", label: "Data Quality & Provenance", icon: Database },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [dataset, setDataset] = useState("focus_sample_100k");
  const [datasetsMeta, setDatasetsMeta] = useState([]);
  const [filters, setFilters] = useState({
    provider: "",
    environment: "",
    date_from: "",
    date_to: "",
  });

  const [overviewData, setOverviewData] = useState(null);
  const [cloudSpendData, setCloudSpendData] = useState(null);
  const [focusData, setFocusData] = useState(null);
  const [unitEconomicsData, setUnitEconomicsData] = useState(null);
  const [anomaliesData, setAnomaliesData] = useState(null);
  const [forecastData, setForecastData] = useState(null);
  const [recommendationsData, setRecommendationsData] = useState(null);
  const [simulatorOptions, setSimulatorOptions] = useState(null);
  const [reportPreview, setReportPreview] = useState(null);
  const [dataQualityData, setDataQualityData] = useState(null);

  const [simulatorPreset, setSimulatorPreset] = useState(null);
  const [datasetLoading, setDatasetLoading] = useState(true);
  const [filterLoading, setFilterLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getDatasets().then(setDatasetsMeta).catch(() => {});
    api.getDataQuality().then(setDataQualityData).catch(() => {});
  }, []);

  // Fetch dataset-scoped static/ML payloads ONLY when `dataset` changes
  useEffect(() => {
    let cancelled = false;
    setDatasetLoading(true);
    setError("");

    Promise.all([
      api.getFocusStandardization(dataset),
      api.getUnitEconomics(dataset),
      api.getAnomalies(dataset),
      api.getForecast(dataset),
      api.getRecommendations(dataset),
      api.getSimulatorOptions(dataset),
      api.getReportPreview(dataset),
    ])
      .then(([fc, ue, an, fcast, rec, simOpts, repPrev]) => {
        if (cancelled) return;
        setFocusData(fc);
        setUnitEconomicsData(ue);
        setAnomaliesData(an);
        setForecastData(fcast);
        setRecommendationsData(rec);
        setSimulatorOptions(simOpts);
        setReportPreview(repPrev);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Failed to load FinOpsFlow dataset modules");
      })
      .finally(() => {
        if (!cancelled) setDatasetLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [dataset]);

  // Fetch filterable DuckDB analytics separately so filter clicks never unmount the page
  useEffect(() => {
    let cancelled = false;
    setFilterLoading(true);
    setError("");

    Promise.all([
      api.getOverview({ dataset, ...filters }),
      api.getCloudSpend({ dataset, ...filters, limit: 20 }),
    ])
      .then(([ov, cs]) => {
        if (cancelled) return;
        setOverviewData(ov);
        setCloudSpendData(cs);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Failed to query filtered cloud spend");
      })
      .finally(() => {
        if (!cancelled) setFilterLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [dataset, filters]);

  const activeMeta = datasetsMeta.find((d) => d.dataset_key === dataset);

  const handleSimulateFromRecommendation = (target) => {
    setSimulatorPreset(target);
    setActiveTab("simulator");
  };

  return (
    <div className="flex min-h-screen bg-navy-950 text-slate-100">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 bg-navy-900/95 p-4 lg:flex lg:flex-col">
        <div className="mb-5 border-b border-slate-800 pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-500 font-bold text-navy-950 shadow">
              FF
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white">FinOpsFlow</h1>
              <p className="text-[11px] font-medium text-teal-300">
                Cloud Cost &amp; Unit Economics
              </p>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto pr-1">
          {NAV_GROUPS.map((grp) => (
            <div key={grp.group}>
              <div className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                {grp.group}
              </div>
              <div className="space-y-1">
                {grp.items.map((item) => {
                  const Icon = item.icon;
                  const active = activeTab === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setActiveTab(item.id)}
                      className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium transition ${
                        active
                          ? "border border-teal-500/40 bg-teal-500/15 text-teal-300"
                          : "text-slate-300 hover:bg-navy-800/70 hover:text-white"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="mt-4 rounded-lg border border-slate-800 bg-navy-950/75 p-3 text-[11px] text-slate-400">
          <div className="font-semibold text-slate-200">Secondary Data Integrity</div>
          <p className="mt-1 leading-relaxed">
            Isolated organization scopes. Anonymized FOCUS 1.0 &amp; Microsoft EA Demo datasets are
            never combined.
          </p>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-slate-800 bg-navy-900/90 px-4 py-3 backdrop-blur md:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-white">
                {ALL_NAV_ITEMS.find((n) => n.id === activeTab)?.label}
              </h2>
              {activeMeta && (
                <p className="text-xs text-slate-400">
                  Source: <span className="text-teal-300">{activeMeta.display_name}</span> ·
                  Coverage: <span className="text-slate-200">{activeMeta.date_range}</span> ·
                  License: {activeMeta.license}
                </p>
              )}
            </div>

            <div className="flex items-center gap-3">
              <label htmlFor="dataset-select" className="text-xs text-slate-400">
                Dataset Scope:
              </label>
              <select
                id="dataset-select"
                value={dataset}
                onChange={(e) => {
                  setDataset(e.target.value);
                  setSimulatorPreset(null);
                  setFilters({ provider: "", environment: "", date_from: "", date_to: "" });
                }}
                className="rounded-lg border border-teal-500/40 bg-navy-950 px-3 py-1.5 text-sm font-medium text-teal-200"
              >
                <option value="focus_sample_100k">
                  FOCUS 1.0 Multi-Cloud Sample (100k rows, Sept 2024)
                </option>
                <option value="azure_ea_demo">
                  Microsoft Azure EA Demo (135k rows, June 2024)
                </option>
              </select>
            </div>
          </div>

          <div className="mt-3 flex gap-2 overflow-x-auto pb-1 lg:hidden">
            {ALL_NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
                  activeTab === item.id
                    ? "bg-teal-500 text-navy-950"
                    : "bg-navy-800 text-slate-300"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </header>

        <main className="flex-1 p-4 md:p-6">
          {error && (
            <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-300">
              Backend API Error: {error}. Ensure FastAPI is running on port 8000.
            </div>
          )}

          {datasetLoading && !overviewData ? (
            <SectionSkeleton />
          ) : (
            <>
              {activeTab === "overview" && (
                <ExecutiveOverviewPage
                  overviewData={overviewData}
                  unitEconomicsData={unitEconomicsData}
                  anomaliesData={anomaliesData}
                  forecastData={forecastData}
                />
              )}
              {activeTab === "explorer" && (
                <CostExplorerPage
                  cloudSpendData={cloudSpendData}
                  overviewData={overviewData}
                  filters={filters}
                  onFilterChange={setFilters}
                  filterLoading={filterLoading}
                />
              )}
              {activeTab === "unit-economics" && (
                <UnitEconomicsPage unitEconomicsData={unitEconomicsData} />
              )}
              {activeTab === "anomalies" && (
                <AnomalyDetectionPage anomaliesData={anomaliesData} />
              )}
              {activeTab === "forecast" && <CostForecastingPage forecastData={forecastData} />}
              {activeTab === "recommendations" && (
                <RecommendationsPage
                  recommendationsData={recommendationsData}
                  onSimulateRecommendation={handleSimulateFromRecommendation}
                />
              )}
              {activeTab === "simulator" && (
                <WhatIfSimulatorPage
                  dataset={dataset}
                  simulatorOptions={simulatorOptions}
                  presetTarget={simulatorPreset}
                />
              )}
              {activeTab === "focus" && <FocusStandardizationPage focusData={focusData} />}
              {activeTab === "reports" && (
                <ReportsCenterPage dataset={dataset} reportPreview={reportPreview} />
              )}
              {activeTab === "quality" && <DataQualityPage dataQualityData={dataQualityData} />}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
