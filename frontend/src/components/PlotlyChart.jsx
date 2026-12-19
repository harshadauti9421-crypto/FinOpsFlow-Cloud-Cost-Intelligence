import React, { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";

const BASE_LAYOUT = {
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(10, 19, 40, 0.55)",
  font: { color: "#cbd5e1", family: "Inter, system-ui, sans-serif", size: 12 },
  margin: { t: 36, r: 20, b: 48, l: 60 },
  xaxis: {
    gridcolor: "rgba(148, 163, 184, 0.12)",
    zerolinecolor: "rgba(148, 163, 184, 0.2)",
  },
  yaxis: {
    gridcolor: "rgba(148, 163, 184, 0.12)",
    zerolinecolor: "rgba(148, 163, 184, 0.2)",
  },
  legend: { orientation: "h", y: -0.22, font: { size: 11, color: "#cbd5e1" } },
};

export default function PlotlyChart({ data, layout = {}, height = 340 }) {
  const containerRef = useRef(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const mergedLayout = {
      ...BASE_LAYOUT,
      ...layout,
      xaxis: { ...BASE_LAYOUT.xaxis, ...(layout.xaxis || {}) },
      yaxis: { ...BASE_LAYOUT.yaxis, ...(layout.yaxis || {}) },
      height,
      autosize: true,
    };
    Plotly.newPlot(el, data, mergedLayout, {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ["lasso2d", "select2d"],
    });
    const onResize = () => Plotly.Plots.resize(el);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      Plotly.purge(el);
    };
  }, [data, layout, height]);

  return <div ref={containerRef} className="w-full" style={{ minHeight: height }} />;
}
