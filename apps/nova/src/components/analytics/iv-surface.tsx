import React, { Suspense, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { useAnalyticsStore } from "@/stores/analytics-store";
import type { IVSurfaceResponse, IVSmileResponse } from "@/lib/types";

// Lazy-load Plotly to avoid bundle bloat
const Plot = React.lazy(() => import("react-plotly.js"));

const EXPIRY_OPTIONS = ["28MAR26", "03APR26", "10APR26", "17APR26"];

type ViewMode = "surface" | "smile";

function PlotSkeleton() {
  return (
    <div className="h-96 cosmic-card flex items-center justify-center animate-pulse">
      <p className="text-moonlight text-sm">Loading chart...</p>
    </div>
  );
}

function IVSurfacePlot({ data }: { data: IVSurfaceResponse }) {
  // Build 3D surface data: unique strikes × expiries matrix
  const strikes = data.strikes;
  const expiries = data.expiries;

  const zCE: number[][] = expiries.map((exp) =>
    strikes.map((strike) => {
      const pt = data.points.find(
        (p) => p.strike === strike && p.expiry === exp && p.optionType === "CE",
      );
      return pt ? pt.iv * 100 : 0;
    }),
  );

  const layout = {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: "#a0aec0", family: "monospace" },
    scene: {
      xaxis: {
        title: { text: "Strike" },
        gridcolor: "#2d3748",
        zerolinecolor: "#2d3748",
        color: "#a0aec0",
      },
      yaxis: {
        title: { text: "Expiry" },
        gridcolor: "#2d3748",
        zerolinecolor: "#2d3748",
        color: "#a0aec0",
        tickvals: expiries.map((_, i) => i),
        ticktext: expiries,
      },
      zaxis: {
        title: { text: "IV (%)" },
        gridcolor: "#2d3748",
        zerolinecolor: "#2d3748",
        color: "#a0aec0",
      },
      bgcolor: "rgba(8,12,24,0.95)",
    },
    margin: { l: 0, r: 0, t: 20, b: 0 },
    height: 420,
  } as Partial<import("plotly.js").Layout>;

  const traceData = [
    {
      type: "surface" as const,
      x: strikes,
      y: expiries.map((_, i) => i),
      z: zCE,
      colorscale: "Viridis",
      showscale: true,
      colorbar: {
        title: { text: "IV %" },
        tickfont: { color: "#a0aec0" },
      },
      name: "CE IV Surface",
    },
  ] as import("plotly.js").Data[];

  return (
    <Suspense fallback={<PlotSkeleton />}>
      <Plot
        data={traceData}
        layout={layout}
        config={{ displayModeBar: false, responsive: true }}
        style={{ width: "100%", height: "420px" }}
        className="rounded-lg overflow-hidden"
      />
    </Suspense>
  );
}

function IVSmilePlot({ data }: { data: IVSmileResponse }) {
  const layout = {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(8,12,24,0.95)",
    font: { color: "#a0aec0", family: "monospace" },
    xaxis: {
      title: { text: "Strike" },
      gridcolor: "#2d3748",
      zerolinecolor: "#2d3748",
      color: "#a0aec0",
    },
    yaxis: {
      title: { text: "IV (%)" },
      gridcolor: "#2d3748",
      zerolinecolor: "#2d3748",
      color: "#a0aec0",
    },
    legend: { font: { color: "#a0aec0" } },
    margin: { l: 50, r: 20, t: 20, b: 50 },
    height: 420,
  } as Partial<import("plotly.js").Layout>;

  const traceData = [
    {
      type: "scatter" as const,
      x: data.strikes,
      y: data.ce_ivs.map((v) => v * 100),
      mode: "lines+markers" as const,
      name: "CE IV",
      line: { color: "#00e5ff", width: 2 },
      marker: { size: 5, color: "#00e5ff" },
    },
    {
      type: "scatter" as const,
      x: data.strikes,
      y: data.pe_ivs.map((v) => v * 100),
      mode: "lines+markers" as const,
      name: "PE IV",
      line: { color: "#ff6b6b", width: 2 },
      marker: { size: 5, color: "#ff6b6b" },
    },
  ];

  return (
    <Suspense fallback={<PlotSkeleton />}>
      <Plot
        data={traceData}
        layout={layout}
        config={{ displayModeBar: false, responsive: true }}
        style={{ width: "100%", height: "420px" }}
        className="rounded-lg overflow-hidden"
      />
    </Suspense>
  );
}

export function IVSurface() {
  const underlying = useAnalyticsStore((s) => s.underlying);
  const [viewMode, setViewMode] = useState<ViewMode>("surface");
  const [selectedExpiries, setSelectedExpiries] = useState<string[]>([
    EXPIRY_OPTIONS[0],
    EXPIRY_OPTIONS[1],
  ]);
  const [smileExpiry, setSmileExpiry] = useState(EXPIRY_OPTIONS[0]);

  const surfaceQuery = useQuery<IVSurfaceResponse>({
    queryKey: ["iv-surface", underlying, selectedExpiries],
    queryFn: () =>
      api.get<IVSurfaceResponse>(
        `/analytics/iv-surface?underlying=${underlying}&expiries=${selectedExpiries.join(",")}&strike_count=20`,
      ),
    enabled: viewMode === "surface",
    staleTime: 60_000,
  });

  const smileQuery = useQuery<IVSmileResponse>({
    queryKey: ["iv-smile", underlying, smileExpiry],
    queryFn: () =>
      api.get<IVSmileResponse>(
        `/analytics/iv-smile?underlying=${underlying}&expiry=${smileExpiry}&strike_count=20`,
      ),
    enabled: viewMode === "smile",
    staleTime: 60_000,
  });

  const toggleExpiry = (exp: string) => {
    setSelectedExpiries((prev) =>
      prev.includes(exp)
        ? prev.length > 1
          ? prev.filter((e) => e !== exp)
          : prev
        : [...prev, exp],
    );
  };

  const isLoading =
    viewMode === "surface" ? surfaceQuery.isLoading : smileQuery.isLoading;
  const hasError =
    viewMode === "surface" ? surfaceQuery.isError : smileQuery.isError;

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="flex flex-wrap items-center gap-4">
        {/* View mode toggle */}
        <div className="flex rounded-lg border border-cosmic-border overflow-hidden">
          {(["surface", "smile"] as const).map((mode) => (
            <button
              key={mode}
              onClick={() => setViewMode(mode)}
              className={`px-4 py-2 text-sm font-medium transition-colors ${
                viewMode === mode
                  ? "bg-nova-cyan/20 text-nova-cyan"
                  : "text-moonlight hover:text-star-white"
              }`}
            >
              {mode === "surface" ? "3D Surface" : "2D Smile"}
            </button>
          ))}
        </div>

        {/* Expiry selectors */}
        {viewMode === "surface" ? (
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-moonlight text-xs">Expiries:</span>
            {EXPIRY_OPTIONS.map((exp) => (
              <button
                key={exp}
                onClick={() => toggleExpiry(exp)}
                className={`px-3 py-1 text-xs rounded border transition-colors ${
                  selectedExpiries.includes(exp)
                    ? "border-nova-cyan/60 bg-nova-cyan/10 text-nova-cyan"
                    : "border-cosmic-border text-moonlight hover:border-nova-cyan/40"
                }`}
              >
                {exp}
              </button>
            ))}
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <span className="text-moonlight text-xs">Expiry:</span>
            <select
              value={smileExpiry}
              onChange={(e) => setSmileExpiry(e.target.value)}
              className="bg-void border border-cosmic-border rounded px-3 py-1 text-sm text-star-white"
            >
              {EXPIRY_OPTIONS.map((exp) => (
                <option key={exp} value={exp}>
                  {exp}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Chart area */}
      <div className="cosmic-card p-4">
        {isLoading ? (
          <PlotSkeleton />
        ) : hasError ? (
          <div className="h-96 flex items-center justify-center">
            <p className="text-loss text-sm">
              Failed to load IV data. Check broker connection.
            </p>
          </div>
        ) : viewMode === "surface" && surfaceQuery.data ? (
          <IVSurfacePlot data={surfaceQuery.data} />
        ) : viewMode === "smile" && smileQuery.data ? (
          <IVSmilePlot data={smileQuery.data} />
        ) : null}
      </div>
    </div>
  );
}
