/**
 * API client connecting FinOpsFlow React dashboard to FastAPI (/api/*).
 * Never returns hardcoded metrics; propagates server errors transparently.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function requestJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return res.json();
}

function qs(params) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "") {
      sp.set(k, String(v));
    }
  });
  const str = sp.toString();
  return str ? `?${str}` : "";
}

export const api = {
  getHealth: () => requestJson("/api/health"),
  getDatasets: () => requestJson("/api/datasets"),
  getOverview: (params) => requestJson(`/api/analytics/overview${qs(params)}`),
  getCloudSpend: (params) => requestJson(`/api/analytics/cloud-spend${qs(params)}`),
  getUnitEconomics: (dataset) => requestJson(`/api/analytics/unit-economics${qs({ dataset })}`),
  getAnomalies: (dataset) => requestJson(`/api/anomalies${qs({ dataset })}`),
  getForecast: (dataset) => requestJson(`/api/forecast${qs({ dataset })}`),
  getRecommendations: (dataset) => requestJson(`/api/recommendations${qs({ dataset })}`),
  getDataQuality: () => requestJson("/api/data-quality"),
  getFocusStandardization: (dataset) =>
    requestJson(`/api/focus/standardization${qs({ dataset })}`),
  getSimulatorOptions: (dataset) => requestJson(`/api/simulator/options${qs({ dataset })}`),
  runWhatIf: (payload) =>
    requestJson("/api/simulator/what-if", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getReportPreview: (dataset) => requestJson(`/api/reports/preview${qs({ dataset })}`),
  exportReportUrl: (dataset, format) =>
    `${API_BASE}/api/reports/export${qs({ dataset, format })}`,
  uploadBillingFile: async (file) => {
    const form = new FormData();
    form.append("file", file);
    return requestJson("/api/upload/billing", { method: "POST", body: form });
  },
  uploadReportUrl: (uploadId, format) =>
    `${API_BASE}/api/upload/${encodeURIComponent(uploadId)}/report${qs({ format })}`,
  normalizeUpload: (uploadId) =>
    requestJson("/api/process/normalize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ upload_id: uploadId }),
    }),
};
