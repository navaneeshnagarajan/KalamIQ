import { Palette } from "lucide-react";
import { useSettingsStore } from "@/stores/settings-store";

export function UITab() {
  const {
    animationIntensity,
    performanceMode,
    layoutPreset,
    setAnimationIntensity,
    setPerformanceMode,
    setLayoutPreset,
  } = useSettingsStore();

  return (
    <div className="space-y-6">
      <div className="cosmic-card p-5">
        <h3 className="text-star-white font-semibold mb-4 flex items-center gap-2">
          <Palette size={16} className="text-nova-cyan" />
          Animation Intensity
        </h3>
        <div className="flex gap-3">
          {(["full", "reduced", "none"] as const).map((level) => (
            <button
              key={level}
              onClick={() => setAnimationIntensity(level)}
              className={`flex-1 py-2.5 rounded-lg text-sm font-medium transition-all border ${
                animationIntensity === level
                  ? "bg-nova-cyan/20 text-nova-cyan border-nova-cyan/40"
                  : "bg-cosmic-dark/50 text-moonlight border-cosmic-border hover:border-cosmic-border/80"
              }`}
            >
              {level.charAt(0).toUpperCase() + level.slice(1)}
            </button>
          ))}
        </div>
        <p className="text-dim text-xs mt-2">
          Full = all cosmic effects. Reduced = respects prefers-reduced-motion. None = static UI.
        </p>
      </div>

      <div className="cosmic-card p-5">
        <div className="flex items-center justify-between">
          <div>
            <h4 className="text-star-white font-medium text-sm">Performance Mode</h4>
            <p className="text-dim text-xs mt-1">
              Disables starfield, nebula, and aurora backgrounds
            </p>
          </div>
          <button
            onClick={() => setPerformanceMode(!performanceMode)}
            className={`w-12 h-6 rounded-full transition-colors relative ${
              performanceMode ? "bg-nova-cyan" : "bg-cosmic-border"
            }`}
          >
            <div
              className={`w-5 h-5 bg-star-white rounded-full absolute top-0.5 transition-transform ${
                performanceMode ? "translate-x-6" : "translate-x-0.5"
              }`}
            />
          </button>
        </div>
      </div>

      <div className="cosmic-card p-5">
        <h3 className="text-star-white font-semibold mb-4">Layout Preset</h3>
        <div className="flex gap-3">
          {(["default", "compact", "wide"] as const).map((preset) => (
            <button
              key={preset}
              onClick={() => setLayoutPreset(preset)}
              className={`flex-1 py-2.5 rounded-lg text-sm font-medium transition-all border ${
                layoutPreset === preset
                  ? "bg-nova-cyan/20 text-nova-cyan border-nova-cyan/40"
                  : "bg-cosmic-dark/50 text-moonlight border-cosmic-border hover:border-cosmic-border/80"
              }`}
            >
              {preset.charAt(0).toUpperCase() + preset.slice(1)}
            </button>
          ))}
        </div>
      </div>

      <p className="text-dim text-xs text-center">
        UI preferences are saved locally and applied immediately.
      </p>
    </div>
  );
}
