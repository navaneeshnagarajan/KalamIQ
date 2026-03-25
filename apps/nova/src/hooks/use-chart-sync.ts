import { useRef, useCallback, useMemo } from "react";
import type { IChartApi, MouseEventParams } from "lightweight-charts";

/**
 * Crosshair sync across multiple TradingView chart instances.
 *
 * Usage:
 *   const { registerChart, unregisterChart, onCrosshairMove } = useChartSync();
 *   // For each chart: registerChart('spot', chartApi);
 *   // Pass onCrosshairMove as the subscribeCrosshairMove callback
 */
export function useChartSync() {
  const chartsRef = useRef<Map<string, IChartApi>>(new Map());
  const isSyncingRef = useRef(false);

  const registerChart = useCallback((id: string, chart: IChartApi) => {
    chartsRef.current.set(id, chart);
  }, []);

  const unregisterChart = useCallback((id: string) => {
    chartsRef.current.delete(id);
  }, []);

  const onCrosshairMove = useCallback(
    (sourceId: string, param: MouseEventParams) => {
      if (isSyncingRef.current) return;
      isSyncingRef.current = true;

      chartsRef.current.forEach((chart, id) => {
        if (id === sourceId) return;

        try {
          if (param.time === undefined) {
            chart.clearCrosshairPosition();
          } else {
            // Sync via the first series in the first pane
            const panes = chart.panes();
            const series = panes[0]?.getSeries();
            if (series && series[0]) {
              chart.setCrosshairPosition(
                NaN,
                param.time,
                series[0]
              );
            }
          }
        } catch {
          // Ignore sync errors (chart may be unmounted)
        }
      });

      // Use microtask to reset flag to avoid missing events
      queueMicrotask(() => {
        isSyncingRef.current = false;
      });
    },
    []
  );

  return useMemo(
    () => ({ registerChart, unregisterChart, onCrosshairMove }),
    [registerChart, unregisterChart, onCrosshairMove]
  );
}
