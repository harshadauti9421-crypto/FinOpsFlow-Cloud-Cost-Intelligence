import React from "react";

export function KpiCard({ title, value, subtitle, badge, badgeTone = "teal" }) {
  const toneClasses = {
    teal: "bg-teal-500/15 text-teal-300 border-teal-500/30",
    amber: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    rose: "bg-rose-500/15 text-rose-300 border-rose-500/30",
    slate: "bg-slate-500/15 text-slate-300 border-slate-500/30",
    blue: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  };
  return (
    <div className="rounded-xl border border-slate-800/90 bg-navy-900/90 p-4 shadow-lg">
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          {title}
        </span>
        {badge && (
          <span
            className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium ${
              toneClasses[badgeTone] || toneClasses.teal
            }`}
          >
            {badge}
          </span>
        )}
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-tight text-white">{value}</div>
      {subtitle && <p className="mt-1 text-xs leading-relaxed text-slate-400">{subtitle}</p>}
    </div>
  );
}

export function Panel({ title, subtitle, rightSlot, children }) {
  return (
    <section className="rounded-xl border border-slate-800/90 bg-navy-900/85 p-5 shadow-lg">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 pb-3">
        <div>
          <h3 className="text-base font-semibold text-white">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
        </div>
        {rightSlot}
      </div>
      {children}
    </section>
  );
}

export function EmptyState({ title = "No matching records", message }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-navy-950/70 px-4 py-8 text-center">
      <div className="text-sm font-medium text-slate-200">{title}</div>
      <p className="mt-1 text-xs text-slate-400">{message}</p>
    </div>
  );
}

export function SectionSkeleton() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className="h-28 animate-pulse rounded-xl border border-slate-800 bg-navy-900/70"
          />
        ))}
      </div>
      <div className="h-72 animate-pulse rounded-xl border border-slate-800 bg-navy-900/70" />
    </div>
  );
}

export function formatUsd(val, decimals = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
  const num = Number(val);
  const abs = Math.abs(num).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return num < 0 ? `-$${abs}` : `$${abs}`;
}
