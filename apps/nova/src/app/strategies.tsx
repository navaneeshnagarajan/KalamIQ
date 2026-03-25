import { createFileRoute } from "@tanstack/react-router";
import { Brain } from "lucide-react";

export const Route = createFileRoute("/strategies")({
  component: StrategiesPage,
});

function StrategiesPage() {
  return (
    <div>
      <div className="flex items-center gap-3 mb-6">
        <Brain size={22} className="text-nova-cyan" />
        <h1 className="text-2xl font-bold text-star-white">Strategies</h1>
      </div>
      <div className="cosmic-card p-8 text-center">
        <p className="text-moonlight">
          Autonomous strategy manager — coming in Phase 2
        </p>
        <p className="mt-2 text-dim text-sm">
          ATM Straddle · OI Strangle · ORB Scalp · Full auto · Semi-auto
        </p>
      </div>
    </div>
  );
}
