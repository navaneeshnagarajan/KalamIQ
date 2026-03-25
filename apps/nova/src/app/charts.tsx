import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { LineChart, Columns2, Columns3, Grid2x2 } from "lucide-react";
import { MultiChart } from "@/components/charts/multi-chart";
import { cn } from "@/lib/cn";

export const Route = createFileRoute("/charts")({
  component: ChartsPage,
});

type Layout = "single" | "dual" | "triple" | "quad";

const layoutOptions: { value: Layout; icon: typeof LineChart; label: string }[] =
  [
    { value: "single", icon: LineChart, label: "Single" },
    { value: "dual", icon: Columns2, label: "Side by Side" },
    { value: "triple", icon: Columns3, label: "CE | Spot | PE" },
    { value: "quad", icon: Grid2x2, label: "4 Grid" },
  ];

function ChartsPage() {
  const [layout, setLayout] = useState<Layout>("single");

  return (
    <div className="flex flex-col h-[calc(100vh-56px)]">
      {/* Layout selector */}
      <div className="flex items-center gap-2 px-4 py-2 border-b border-cosmic-border">
        <LineChart size={18} className="text-nova-cyan" />
        <span className="text-sm font-semibold text-star-white mr-4">
          Charts
        </span>
        <div className="flex gap-1">
          {layoutOptions.map((opt) => (
            <button
              key={opt.value}
              onClick={() => setLayout(opt.value)}
              title={opt.label}
              className={cn(
                "p-1.5 rounded transition-colors",
                layout === opt.value
                  ? "bg-nova-cyan/20 text-nova-cyan"
                  : "text-moonlight hover:text-star-white hover:bg-stardust"
              )}
            >
              <opt.icon size={16} />
            </button>
          ))}
        </div>
      </div>

      {/* Chart area */}
      <div className="flex-1 cosmic-card m-2 overflow-hidden min-h-0">
        <MultiChart layout={layout} />
      </div>
    </div>
  );
}
